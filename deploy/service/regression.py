# -*- coding: utf-8 -*-
"""
回归测试：用 answers/ 里的已验案例（actual.json）批量检验推理引擎。

用法：
    python service/regression.py            # 输出对比表
    python service/regression.py --verbose  # 含判据细节
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

from draft_service import generate_draft
from rule_index import build_index

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ANS_DIR = os.path.join(ROOT, "08_samples", "answers")

# 城市经度
CITY_LNG = {
    "益阳": 112.4, "普宁": 116.2, "扬州": 119.4, "开封": 114.3,
    "酒泉": 98.5, "南阳": 112.5, "岳阳": 113.1, "天津": 117.2,
    "安康": 109.0, "温州": 120.7, "河源": 114.7, "安化": 111.2,
}

EXAM_RE = re.compile(r"exam_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})_(\S+?)_([0-9a-f]{6})")


def parse_exam(exam_id, actual):
    m = EXAM_RE.search(exam_id)
    if not m:
        return None
    y, mo, d, h, mi, desc, _ = m.groups()
    gender = "女" if "女" in desc else "男"
    # 城市
    lng = 120.0
    for city, v in CITY_LNG.items():
        if city in desc:
            lng = v
            break
    return {
        "year": int(y), "month": int(mo), "day": int(d),
        "hour": int(h), "minute": int(mi), "gender": gender,
        "longitude": lng, "use_true_solar": False,
        "desc": desc,
    }


def judge_xueli_match(ai_concl, actual):
    """粗比对学历档位。返回 对/错/差一档/不易比。"""
    if not actual:
        return "无答案"
    order = ["博士", "研究生", "硕士", "本科", "大专", "中专", "高中", "初中"]
    def rank(s):
        for i, k in enumerate(order):
            if k in s:
                return i
        return None
    a = rank(actual)
    # AI：优先精确匹配档位词（如"研究生档"就是研究生），再用程度词
    ai = None
    for k in order:
        if k in ai_concl:
            ai = rank(k)
            break
    if ai is None:
        if "本科以上" in ai_concl or "中上" in ai_concl or "偏高" in ai_concl:
            ai = rank("本科")
        elif "中等" in ai_concl:
            ai = rank("大专")
        elif "偏低" in ai_concl:
            ai = rank("高中")
        else:
            return "不易比"
    if a is None or ai is None:
        return "不易比"
    if a == ai:
        return "对"
    if abs(a - ai) == 1:
        return "差一档"
    return "错"


def judge_hunyin_match(ai_concl, actual):
    if not actual:
        return "无答案"
    a = actual
    # 注意排除否定表述："不宜判不成"不应识别为"不成"
    if "近于不成" in ai_concl or ("不成" in ai_concl and "不宜" not in ai_concl):
        ai_type = "未婚"
    elif "偏晚" in ai_concl or "晚成" in ai_concl:
        ai_type = "晚婚"
    else:
        ai_type = "平顺"
    if "未婚" in a:
        return "对" if ai_type == "未婚" else "错"
    if "离婚" in a or "离异" in a:
        return "对" if ai_type == "晚婚" else "错"
    if "婚" in a:  # 一婚等
        return "对" if ai_type in ("平顺", "晚婚") else "错"
    return "不易比"


def judge_zhiye_match(ai_concl, actual):
    """职业只做关键词粗比对。"""
    if not actual:
        return "无答案"
    # 实际行业关键词 → AI 结论里是否沾边
    mapping = {
        "经商": ["经商", "经营", "财", "销售", "投资"],
        "教师": ["教育", "文教", "教师", "文化", "研究"],
        "销售": ["销售", "口才", "技艺", "对抗", "中介"],
        "自由职业": ["技艺", "自由", "技术", "创作"],
        "国有事业单位固定": ["体制", "公职", "管理", "文职", "行政"],
    }
    hits = mapping.get(actual, [])
    for h in hits:
        if h in ai_concl:
            return "沾边"
    return "不沾"


def main():
    verbose = "--verbose" in sys.argv
    idx = build_index()

    rows = []
    for fn in sorted(os.listdir(ANS_DIR)):
        if not fn.endswith(".actual.json"):
            continue
        exam_id = fn.replace(".actual.json", "")
        with open(os.path.join(ANS_DIR, fn), "r", encoding="utf-8") as f:
            actual = json.load(f)
        info = parse_exam(exam_id, actual)
        if not info:
            continue
        draft = generate_draft(info, idx)
        cmap = {c["领域"]: c for c in draft["conclusions"]}

        xl = cmap.get("学历", {}).get("结论", "")
        hy = cmap.get("婚姻", {}).get("结论", "")
        zy = cmap.get("职业", {}).get("结论", "")
        zn = cmap.get("子女", {}).get("结论", "")
        ws = cmap.get("旺衰", {}).get("结论", "")

        actual_xl = actual.get("学历") or actual.get("学历档位") or ""
        actual_hy = actual.get("婚姻") or actual.get("婚姻状态") or ""
        actual_zy = actual.get("职业行业") or actual.get("职业") or ""
        actual_zn = actual.get("子女数") or actual.get("子女个数") or ""

        rows.append({
            "exam": exam_id,
            "desc": info["desc"],
            "四柱": " ".join(draft["meta"]["bazi_pillars"].values()),
            "旺衰": ws,
            "学历_ai": xl, "学历_实": actual_xl,
            "学历_判": judge_xueli_match(xl, actual_xl),
            "婚_ai": hy, "婚_实": actual_hy,
            "婚_判": judge_hunyin_match(hy, actual_hy),
            "职_ai": zy, "职_实": actual_zy,
            "职_判": judge_zhiye_match(zy, actual_zy),
            "子_ai": zn, "子_实": actual_zn,
        })

    # 输出
    for r in rows:
        print("=" * 78)
        print("%s ｜ 四柱 %s" % (r["desc"], r["四柱"]))
        print("  旺衰: %s" % r["旺衰"])
        print("  ── 学历 ──")
        print("    AI: %s" % r["学历_ai"][:60])
        print("    实: %s   → %s" % (r["学历_实"], r["学历_判"]))
        print("  ── 婚姻 ──")
        print("    AI: %s" % r["婚_ai"][:60])
        print("    实: %s   → %s" % (r["婚_实"], r["婚_判"]))
        print("  ── 职业 ──")
        print("    AI: %s" % r["职_ai"][:70])
        print("    实: %s   → %s" % (r["职_实"], r["职_判"]))
        print("  ── 子女 ──")
        print("    AI: %s" % r["子_ai"][:60])
        print("    实: %s" % r["子_实"])
        print()

    # 汇总（只统计有答案的项）
    xl_rows = [r for r in rows if r["学历_判"] in ("对", "差一档", "错")]
    hy_rows = [r for r in rows if r["婚_判"] in ("对", "错")]
    zy_rows = [r for r in rows if r["职_判"] in ("沾边", "不沾")]

    print("=" * 78)
    print("【汇总】（仅统计有实际答案的项）")
    if xl_rows:
        d = sum(1 for r in xl_rows if r["学历_判"] == "对")
        dc = sum(1 for r in xl_rows if r["学历_判"] == "差一档")
        print("  学历：%d 例 → 对 %d ｜ 差一档 %d ｜ 错 %d"
              % (len(xl_rows), d, dc, len(xl_rows) - d - dc))
    if hy_rows:
        h = sum(1 for r in hy_rows if r["婚_判"] == "对")
        print("  婚姻：%d 例 → 对 %d ｜ 错 %d" % (len(hy_rows), h, len(hy_rows) - h))
    if zy_rows:
        z = sum(1 for r in zy_rows if r["职_判"] == "沾边")
        print("  职业：%d 例 → 沾边 %d ｜ 不沾 %d" % (len(zy_rows), z, len(zy_rows) - z))


if __name__ == "__main__":
    main()
