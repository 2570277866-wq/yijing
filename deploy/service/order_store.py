# -*- coding: utf-8 -*-
"""
订单存储模块（本地 JSON 持久化 + 状态机）

订单状态机：
    待排盘(pending) → 已排盘(排盘完成) → 待审核(review) → 已定稿(approved) → 已回传(delivered)

订单数据结构：
    {
      "id": "20261130-xxxx",
      "created_at": "ISO时间",
      "status": "pending|review|approved|delivered",
      "input": {year,month,day,hour,minute,gender,longitude,use_true_solar},
      "note": "客户备注（最想了解方向）",
      "paipan": {...},      # 排盘结果
      "draft": {...},       # AI 初稿（可溯源结论）
      "final": {...},       # 你审核定稿后的最终版
      "review_log": [...]   # 审核记录
    }
"""

import json
import os
import datetime

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DATA_DIR = os.path.join(ROOT, "data")
ORDER_FILE = os.path.join(DATA_DIR, "orders.json")


def _ensure_dir():
    if not os.path.isdir(DATA_DIR):
        os.makedirs(DATA_DIR)


def _load_all():
    if not os.path.exists(ORDER_FILE):
        return []
    try:
        with open(ORDER_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_all(orders):
    _ensure_dir()
    with open(ORDER_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2, default=str)


def new_id():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]


def new_code():
    """生成 6 位数字查询码（客户凭此查看结果）。"""
    import random
    used = {o.get("code") for o in _load_all() if o.get("code")}
    for _ in range(50):
        c = "%06d" % random.randint(100000, 999999)
        if c not in used:
            return c
    return "%06d" % random.randint(100000, 999999)


def find_by_code(code):
    """按查询码找订单（客户查结果用）。"""
    for o in _load_all():
        if o.get("code") == str(code).strip():
            return o
    return None


def create_order(input_info, note="", name="", want="", plan="", amount=0):
    """新建订单（状态：unpaid 待支付）。"""
    orders = _load_all()
    order = {
        "id": new_id(),
        "code": new_code(),
        "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "unpaid",
        "name": name,
        "want": want,
        "plan": plan,
        "amount": amount,
        "paid": False,
        "paid_at": None,
        "pay_method": None,
        "pay_txn": None,
        "input": input_info,
        "note": note,
        "paipan": None,
        "draft": None,
        "final": None,
        "review_log": [],
        "review_feedback": [],
        "notifications": [],
    }
    orders.append(order)
    _save_all(orders)
    return order


def get_order(order_id):
    for o in _load_all():
        if o["id"] == order_id:
            return o
    return None


def list_orders(status=None):
    orders = _load_all()
    if status:
        orders = [o for o in orders if o["status"] == status]
    return orders


def update_order(order_id, **fields):
    """更新订单字段。status 变化会写入 review_log。"""
    orders = _load_all()
    for o in orders:
        if o["id"] == order_id:
            if "status" in fields and fields["status"] != o["status"]:
                o["review_log"].append({
                    "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "from": o["status"],
                    "to": fields["status"],
                })
            o.update(fields)
            _save_all(orders)
            return o
    return None


def set_paipan_draft(order_id, paipan, draft, status=None):
    """排盘+初稿生成完成后写回。status 不传则不改（保持 unpaid 等待支付）。"""
    fields = {"paipan": paipan, "draft": draft}
    if status:
        fields["status"] = status
    return update_order(order_id, **fields)


def set_paid(order_id, amount, method="mock", txn=""):
    """标记已支付，状态 → review（待审核）。"""
    return update_order(
        order_id,
        paid=True,
        paid_at=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        pay_method=method,
        pay_txn=txn,
        amount=amount,
        status="review",
    )


def set_final(order_id, final):
    """审核定稿，状态 → approved。"""
    return update_order(order_id, final=final, status="approved")


def add_feedback(order_id, field, ai_concl, verdict, actual=""):
    """记录一条审核反馈：AI 判了什么、你判对/错、正确答案是什么。

    这是「人工审核即标注数据」的核心：每条反馈日后可直接转成
    regression 用的 actual.json，解决「没有标准答案」的问题。
    """
    orders = _load_all()
    for o in orders:
        if o["id"] == order_id:
            fb = o.setdefault("review_feedback", [])
            # 同领域重复审核则覆盖（保留最新）
            fb = [x for x in fb if x.get("field") != field]
            fb.append({
                "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "field": field,
                "ai": ai_concl,
                "verdict": verdict,        # "accept" / "reject"
                "actual": actual,          # 否决时填的正确答案；采纳时为空
            })
            o["review_feedback"] = fb
            _save_all(orders)
            return o
    return None


def export_feedback(exam_id=None):
    """把所有订单的审核反馈汇总成「校准数据集」（actual 格式）。

    返回：{"订单号": {"学历": "...", "职业": "...", ...}}
    只导出「否决时填了正确答案」的项——这些才是真正的标准答案。
    """
    out = {}
    for o in _load_all():
        if exam_id and o["id"] != exam_id:
            continue
        fb = o.get("review_feedback") or []
        actual = {}
        for x in fb:
            if x.get("verdict") == "reject" and x.get("actual"):
                actual[x["field"]] = x["actual"]
        if actual:
            out[o["id"]] = {
                "input": o.get("input"),
                "actual": actual,
            }
    return out


if __name__ == "__main__":
    o = create_order({"year": 1975, "month": 11, "day": 14, "hour": 17,
                      "minute": 38, "gender": "男", "longitude": 120.0,
                      "use_true_solar": False}, note="想看事业")
    print("新建订单：", o["id"], o["status"])
    print("订单总数：", len(list_orders()))
