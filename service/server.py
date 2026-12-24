# -*- coding: utf-8 -*-
"""
本地审核后台服务（零依赖，标准库 http.server）

提供：
    GET  /                → 订单列表页
    GET  /order?id=xxx    → 订单详情页（排盘 + AI初稿 + 判据出处，可审核）
    POST /api/order       → 创建订单（自动排盘 + 生成初稿，状态→review）
    POST /api/approve     → 提交定稿（状态→approved）

启动：
    python service/server.py
    然后浏览器打开 http://127.0.0.1:8000/
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import order_store
import payment
import notify
from draft_service import generate_draft
from rule_index import build_index

# 端口与监听地址：部署环境注入 PORT，需要对外监听 0.0.0.0
PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "0.0.0.0")

# 判据索引（全局构建一次）
INDEX = build_index()


def _json_body(handler):
    length = int(handler.headers.get("Content-Length", 0))
    if length == 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return {}


def _send_json(handler, data, code=200):
    body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _send_html(handler, html, code=200):
    body = html.encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


INDEX_PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>批命审核后台</title>
<style>
body{font-family:-apple-system,'Microsoft YaHei',sans-serif;margin:0;background:#f5f6f8;color:#222}
.wrap{max-width:960px;margin:0 auto;padding:24px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:#888;font-size:13px;margin-bottom:20px}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.06)}
th,td{padding:12px 14px;text-align:left;border-bottom:1px solid #eee;font-size:14px}
th{background:#fafafa;color:#666;font-weight:600}
tr:hover td{background:#fafbfc}
.tag{display:inline-block;padding:2px 10px;border-radius:12px;font-size:12px;font-weight:600}
.st-pending{background:#fef3e2;color:#b26a00}
.st-review{background:#e8f0fe;color:#1a56db}
.st-approved{background:#e6f6ea;color:#1e7e34}
.st-delivered{background:#eee;color:#666}
a{color:#1a56db;text-decoration:none}
a:hover{text-decoration:underline}
.btn{display:inline-block;padding:8px 16px;background:#1a56db;color:#fff;border-radius:6px;font-size:14px;border:none;cursor:pointer}
.btn:hover{background:#1645a8}
.form-row{margin-bottom:12px}
.form-row label{display:inline-block;width:90px;color:#555;font-size:14px}
.form-row input,.form-row select{width:180px;padding:6px 8px;border:1px solid #ccc;border-radius:4px;font-size:14px}
</style></head><body><div class="wrap">
<h1>批命审核后台</h1>
<div class="sub">本地模式 · 订单列表</div>
<p>
<a class="btn" href="/new">＋ 内部建单（模拟）</a>
<a class="btn" href="/client" target="_blank" style="background:#b8860b;margin-left:8px">📱 客户下单页</a>
<a class="btn" href="/api/export-feedback" target="_blank" style="background:#16a34a;margin-left:8px">⬇ 导出校准数据</a>
</p>
<table>
<tr><th>订单号</th><th>状态</th><th>出生信息</th><th>客户／想了解</th><th>查询码</th><th>操作</th></tr>
__ROWS__
</table>
</div></body></html>"""

NEW_PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>新建订单</title>
<style>
body{font-family:-apple-system,'Microsoft YaHei',sans-serif;margin:0;background:#f5f6f8;color:#222}
.wrap{max-width:560px;margin:0 auto;padding:24px}
h1{font-size:22px}
label{display:block;margin:12px 0 4px;color:#555;font-size:14px}
input,select,textarea{width:100%;padding:8px;border:1px solid #ccc;border-radius:4px;font-size:15px;box-sizing:border-box}
.btn{display:inline-block;margin-top:16px;padding:10px 20px;background:#1a56db;color:#fff;border-radius:6px;border:none;cursor:pointer;font-size:15px}
</style></head><body><div class="wrap">
<h1>新建订单（模拟客户填写）</h1>
<form id="f">
<label>阳历出生年</label><input name="year" type="number" value="1990">
<label>月</label><input name="month" type="number" value="1">
<label>日</label><input name="day" type="number" value="1">
<label>时（24小时制）</label><input name="hour" type="number" value="12">
<label>分</label><input name="minute" type="number" value="0">
<label>性别</label><select name="gender"><option>男</option><option>女</option></select>
<label>出生地经度（默认120，安化约111.2）</label><input name="longitude" type="number" step="0.1" value="111.2">
<label>是否启用真太阳时</label><select name="use_true_solar"><option value="false">否</option><option value="true">是</option></select>
<label>最想了解（备注）</label><textarea name="note" rows="2">事业</textarea>
<button class="btn" type="submit">下单并自动排盘</button>
</form>
<div id="msg" style="margin-top:12px;color:#1a56db"></div>
<script>
document.getElementById('f').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const fd = new FormData(e.target);
  const data = {};
  for (const [k,v] of fd.entries()) data[k] = v;
  data.year=+data.year; data.month=+data.month; data.day=+data.day;
  data.hour=+data.hour; data.minute=+data.minute;
  data.longitude=+data.longitude;
  data.use_true_solar = data.use_true_solar==='true';
  const res = await fetch('/api/order',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({input:data,note:data.note})});
  const j = await res.json();
  if(j.ok){ location.href='/order?id='+j.id; }
  else{ document.getElementById('msg').textContent = '失败：'+JSON.stringify(j); }
});
</script>
</div></body></html>"""


# 常用城市经度（用于真太阳时换算）
CITIES = {
    "湖南安化": 111.2, "湖南益阳": 112.4, "湖南长沙": 113.0,
    "北京": 116.4, "上海": 121.5, "广州": 113.3, "深圳": 114.1,
    "武汉": 114.3, "成都": 104.1, "西安": 108.9, "杭州": 120.2,
    "南京": 118.8, "重庆": 106.5, "郑州": 113.6, "天津": 117.2,
    "其他（按北京时间）": 120.0,
}

_CITY_OPTIONS = "".join(
    "<option value='%s'%s>%s</option>" % (v, " selected" if k == "湖南安化" else "", k)
    for k, v in CITIES.items()
)

_PLAN_OPTIONS = "".join(
    "<option value='%s'>%s　¥%d</option>" % (k, k, v)
    for k, v in payment.PRICE_PLANS.items()
)

CLIENT_FORM = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>命理咨询</title><style>
*{box-sizing:border-box}
body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;margin:0;
     background:linear-gradient(180deg,#1f2937 0%,#111827 100%);color:#e5e7eb;min-height:100vh}
.wrap{max-width:480px;margin:0 auto;padding:32px 20px 48px}
.hero{text-align:center;margin-bottom:28px}
.hero h1{font-size:24px;margin:0 0 8px;color:#f9fafb;letter-spacing:2px}
.hero p{font-size:13px;color:#9ca3af;margin:0;line-height:1.6}
.card{background:#fff;border-radius:16px;padding:22px 20px;color:#1f2937;
      box-shadow:0 8px 30px rgba(0,0,0,.25)}
label{display:block;font-size:13px;color:#6b7280;margin:16px 0 6px;font-weight:600}
label:first-of-type{margin-top:0}
input,select{width:100%;padding:12px;border:1.5px solid #e5e7eb;border-radius:10px;
             font-size:16px;background:#f9fafb;color:#111827;-webkit-appearance:none}
input:focus,select:focus{outline:none;border-color:#b8860b;background:#fff}
.row2{display:flex;gap:10px}
.row2>div{flex:1}
.btn{width:100%;margin-top:24px;padding:15px;border:none;border-radius:12px;
     background:linear-gradient(135deg,#b8860b,#96690a);color:#fff;font-size:17px;
     font-weight:600;letter-spacing:1px;cursor:pointer;box-shadow:0 4px 14px rgba(184,134,11,.4)}
.btn:active{transform:translateY(1px)}
.tip{font-size:12px;color:#9ca3af;text-align:center;margin-top:16px;line-height:1.6}
.success{display:none;text-align:center;padding:20px 0}
.success .ok{font-size:44px;margin-bottom:12px}
.success h2{font-size:19px;color:#1f2937;margin:0 0 12px}
.code{font-size:32px;font-weight:700;letter-spacing:4px;color:#b8860b;
      background:#fdf8ee;border-radius:12px;padding:14px;margin:14px 0;font-family:monospace}
.success p{font-size:13px;color:#6b7280;line-height:1.8;margin:6px 0}
.linkbtn{display:inline-block;margin-top:16px;padding:12px 28px;background:#b8860b;
         color:#fff;border-radius:10px;text-decoration:none;font-size:15px}
</style></head><body><div class="wrap">
<div class="hero">
  <h1>命 理 咨 询</h1>
  <p>请如实填写出生信息<br>由命理师人工推演，三日内出具结果</p>
</div>
<div class="card">
<form id="f">
  <label>称呼（怎么称呼您）</label>
  <input name="name" placeholder="如：王先生 / 李女士" maxlength="20">

  <label>性别</label>
  <select name="gender"><option value="男">男</option><option value="女">女</option></select>

  <label>出生日期（阳历）</label>
  <input name="date" type="date" value="1990-01-01" required>

  <label>出生时间（尽量精确，影响时辰）</label>
  <div class="row2">
    <div><input name="hour" type="number" min="0" max="23" placeholder="时" value="12" required></div>
    <div><input name="minute" type="number" min="0" max="59" placeholder="分" value="0"></div>
  </div>

  <label>出生地（用于真太阳时校正）</label>
  <select name="lng">__CITY_OPTIONS__</select>

  <label>服务类型</label>
  <select name="plan">__PLAN_OPTIONS__</select>

  <label>最想了解</label>
  <select name="want">
    <option>综合运势</option><option>事业</option><option>财运</option>
    <option>婚姻感情</option><option>健康</option><option>学业</option>
  </select>

  <button class="btn" type="submit">提交并下单</button>
</form>
<div class="success" id="ok">
  <div class="ok">✓</div>
  <h2>下单成功</h2>
  <p>应付金额 <b style="font-size:22px;color:#b8860b" id="amt">--</b> 元</p>
  <a class="linkbtn" id="paylink" href="#">立即支付</a>
  <p style="margin-top:18px">支付后我们立即为您排盘推演</p>
  <p>查询码：<b style="color:#b8860b;letter-spacing:2px" id="code">------</b>（请保存）</p>
</div>
</div>
<div class="tip">命理分析仅供参考，不构成任何决策建议</div>
</div>
<script>
document.getElementById('f').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const fd = new FormData(e.target);
  const d = Object.fromEntries(fd.entries());
  const [y,m,day] = d.date.split('-').map(Number);
  const payload = {
    input: {year:y, month:m, day:day, hour:+d.hour||0, minute:+d.minute||0,
            gender:d.gender, longitude:+d.lng, use_true_solar:true},
    name: d.name, want: d.want, note: d.want, plan: d.plan
  };
  const btn = e.target.querySelector('button');
  btn.disabled = true; btn.textContent = '提交中...';
  try{
    const res = await fetch('/api/client-order',{method:'POST',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    const j = await res.json();
    if(j.ok){
      document.getElementById('f').style.display='none';
      document.getElementById('ok').style.display='block';
      document.getElementById('code').textContent = j.code;
      document.getElementById('amt').textContent = j.amount;
      document.getElementById('paylink').href = '/pay?code=' + j.code;
    }else{
      alert('提交失败：' + (j.err||'未知错误'));
      btn.disabled=false; btn.textContent='提交并下单';
    }
  }catch(err){
    alert('网络错误，请重试'); btn.disabled=false; btn.textContent='提交并下单';
  }
});
</script>
</div></body></html>""".replace("__CITY_OPTIONS__", _CITY_OPTIONS).replace("__PLAN_OPTIONS__", _PLAN_OPTIONS)


_ORDER_HEAD = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>订单 {oid}</title><style>
body{font-family:-apple-system,'Microsoft YaHei',sans-serif;margin:0;background:#f5f6f8;color:#222}
.wrap{max-width:1000px;margin:0 auto;padding:24px}
h1{font-size:20px;margin:0 0 8px}
.meta{color:#888;font-size:13px;margin-bottom:16px}
h2{font-size:16px;margin:24px 0 8px;border-left:4px solid #1a56db;padding-left:8px}
.card{background:#fff;border-radius:8px;padding:16px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.concl{border:1px solid #e3e6eb;border-radius:8px;padding:14px;margin-bottom:12px;background:#fff}
.concl h3{margin:0 0 8px;font-size:15px;color:#1a56db}
.label{font-size:12px;color:#888;margin-top:8px;font-weight:600}
.fact{background:#f8f9fb;padding:8px 10px;border-radius:4px;font-size:13px;margin:4px 0;white-space:pre-wrap}
.cite{font-size:12px;color:#1a56db;font-family:monospace;margin:2px 0}
.orig{font-size:12px;color:#555;background:#fffbe6;border-left:3px solid #f0c040;padding:8px 10px;margin:4px 0;white-space:pre-wrap;max-height:160px;overflow:auto;display:none}
.show{font-size:12px;color:#1a56db;cursor:pointer;text-decoration:underline}
.status-bar{background:#fff;padding:12px 16px;border-radius:8px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
textarea{width:100%;height:200px;font-size:14px;padding:10px;border:1px solid #ccc;border-radius:6px;box-sizing:border-box}
.btn{display:inline-block;padding:10px 20px;background:#1a56db;color:#fff;border-radius:6px;border:none;cursor:pointer;font-size:14px}
.conf{font-size:11px;padding:2px 9px;border-radius:10px;margin-left:8px;vertical-align:middle}
.conf-h{background:#e6f6ea;color:#1e7e34}
.conf-mh{background:#e8f0fe;color:#1a56db}
.conf-m{background:#fef3e2;color:#b26a00}
.conf-l{background:#eee;color:#666}
.conclusion{font-size:14px;font-weight:600;color:#1f2937;margin:6px 0 8px;line-height:1.75}
.branch{font-size:12px;color:#7c5800;background:#fffbe6;padding:6px 10px;border-radius:4px;margin:6px 0;line-height:1.6}
.warn{font-size:12.5px;color:#b26a00;margin:3px 0;line-height:1.6}
.adopt{font-size:12px;padding:5px 14px;background:#1a56db;color:#fff;border:none;border-radius:5px;cursor:pointer;margin-top:8px}
.adopt:hover{background:#1645a8}
.review-btns{margin-top:10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.rv{font-size:12.5px;padding:6px 16px;border:none;border-radius:5px;cursor:pointer;font-weight:600}
.rv.accept{background:#16a34a;color:#fff}
.rv.accept:hover{background:#128a3e}
.rv.reject{background:#fff;color:#dc2626;border:1px solid #dc2626}
.rv.reject:hover{background:#dc2626;color:#fff}
.rv-status{font-size:12px;padding:3px 10px;border-radius:10px;font-weight:600}
.rv-ok{background:#e6f6ea;color:#1e7e34}
.rv-no{background:#fee2e2;color:#b91c1c}
.progress{background:#fff;padding:12px 16px;border-radius:8px;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;font-size:13px}
.progress b{color:#1a56db}
</style></head><body><div class="wrap">"""


def render_index():
    orders = order_store.list_orders()
    orders.sort(key=lambda o: o["created_at"], reverse=True)
    rows = []
    for o in orders:
        st = "st-" + o["status"]
        status_cn = {"pending": "待排盘", "unpaid": "待支付", "review": "待审核",
                     "approved": "已定稿", "delivered": "已回传"}.get(o["status"], o["status"])
        inp = o.get("input", {})
        birth = "%s-%s-%s %s:%s %s" % (inp.get("year"), inp.get("month"), inp.get("day"),
                                       inp.get("hour"), inp.get("minute", 0), inp.get("gender", ""))
        who = "%s%s" % (o.get("name") or "—",
                        ("／" + o.get("want")) if o.get("want") else "")
        rows.append(
            "<tr><td>%s</td><td><span class='tag %s'>%s</span></td>"
            "<td>%s</td><td>%s</td><td>%s</td><td><a href='/order?id=%s'>查看/审核</a></td></tr>"
            % (o["id"], st, status_cn, birth, who, o.get("code", ""), o["id"])
        )
    return INDEX_PAGE.replace("__ROWS__", "".join(rows))


def render_order(order_id):
    o = order_store.get_order(order_id)
    if not o:
        return "<h1>订单不存在</h1>"
    return _order_html(o)


def _order_html(o):
    parts = []
    parts.append(_ORDER_HEAD.replace("{oid}", o["id"]))

    status_cn = {"pending": "待排盘", "unpaid": "待支付", "review": "待审核",
                 "approved": "已定稿", "delivered": "已回传"}.get(o["status"], o["status"])
    inp = o.get("input", {})
    parts.append("<h1>订单 %s</h1>" % o["id"])
    _paid_txt = ("¥%s 已支付" % o.get("amount", 0)) if o.get("paid") else ("¥%s 未支付" % o.get("amount", 0))
    parts.append("<div class='meta'>状态：%s ｜ %s ｜ 出生：%s-%s-%s %s:%s %s ｜ 备注：%s</div>"
                 % (status_cn, _paid_txt, inp.get("year"), inp.get("month"), inp.get("day"),
                    inp.get("hour"), inp.get("minute", 0), inp.get("gender", ""), o.get("note", "")))

    # 审核进度（有初稿时显示）
    _d = o.get("draft")
    if _d:
        _total = len(_d.get("conclusions", []))
        _fb = o.get("review_feedback") or []
        _acc = sum(1 for x in _fb if x.get("verdict") == "accept")
        _rej = sum(1 for x in _fb if x.get("verdict") == "reject")
        _pct = int(len(_fb) / _total * 100) if _total else 0
        parts.append("<div class='progress'><div>审核进度：<b>%d / %d</b> 项（%d%%）"
                     "<span style='margin-left:14px;color:#16a34a'>✓ 采纳 %d</span>"
                     "<span style='margin-left:10px;color:#dc2626'>✗ 否决 %d</span></div>"
                     "<div style='color:#888;font-size:12px'>每条点「采纳」或「否决」，否决时填正确答案会自动记入校准数据</div></div>"
                     % (len(_fb), _total, _pct, _acc, _rej))

    draft = o.get("draft")
    if not draft:
        parts.append("<div class='card'>尚未排盘。请先在列表页或通过下单接口触发排盘。</div>")
    else:
        # 旺衰
        ws = draft.get("wangsai", {})
        parts.append("<h2>一、排盘事实</h2><div class='card'>")
        parts.append("<div>四柱：%s</div>" % " ".join(draft["meta"]["bazi_pillars"].values()))
        parts.append("<div>日主：%s（%s）｜ 机械旺衰：%s</div>" % (ws.get("day_gan"), ws.get("day_wuxing"), ws.get("verdict")))
        parts.append("</div>")

        # 结论逐条（含置信度 + 判据分支 + 采纳）
        parts.append("<h2>二、AI 初稿（按判据分支给候选，请逐条判断对错）</h2>")
        # 领域 → 定稿板块
        block_map = {
            "旺衰": "overview", "取用神（病药法）": "overview", "紫微飞星（定落点）": "overview",
            "学历": "career", "职业": "career", "财富": "career", "大运走势": "career",
            "婚姻": "family", "子女": "family", "父母": "family",
        }
        import html as _html
        for c in draft.get("conclusions", []):
            conf = c.get("置信度", "")
            if conf.startswith("高"):
                cls = "conf-h"
            elif conf.startswith("中高"):
                cls = "conf-mh"
            elif conf.startswith("中"):
                cls = "conf-m"
            else:
                cls = "conf-l"
            parts.append("<div class='concl'>")
            parts.append("<h3>%s<span class='conf %s'>%s</span></h3>"
                         % (c.get("领域"), cls, _html.escape(conf)))
            parts.append("<div class='conclusion'>%s</div>" % _html.escape(c.get("结论", "")))
            if c.get("判据分支"):
                parts.append("<div class='branch'>判据分支：%s</div>" % _html.escape(c.get("判据分支")))
            # 待审核点（可能是 list 或 str）
            need = c.get("待审核点") or []
            if isinstance(need, str):
                need = [need]
            for n in need:
                parts.append("<div class='warn'>⚠ %s</div>" % _html.escape(n))
            # 事实
            facts = c.get("事实") or []
            if facts:
                parts.append("<div class='label'>排盘事实</div>")
                for f in facts:
                    parts.append("<div class='fact'>%s</div>" % _html.escape(str(f)))
            # 判据出处
            parts.append("<div class='label'>判据出处（点开看原文）</div>")
            for j in c.get("判据", []):
                parts.append("<div class='cite'>%s</div>" % _html.escape(j.get("cite", "")))
                parts.append("<span class='show' onclick=\"this.nextElementSibling.style.display='block'\">查看原文</span>")
                parts.append("<div class='orig'>%s</div>" % _html.escape(j.get("text", "")[:800]))
            # 审核按钮：采纳 / 否决并填正确答案
            tgt = block_map.get(c.get("领域"), "overview")
            field_name = c.get("领域")
            atext = "%s：%s" % (field_name, c.get("结论", ""))
            # 已有反馈则显示状态
            fb_map = {x["field"]: x for x in (o.get("review_feedback") or [])}
            fb = fb_map.get(field_name)
            if fb:
                if fb["verdict"] == "accept":
                    parts.append("<span class='rv-status rv-ok'>✓ 已采纳</span>")
                else:
                    parts.append("<span class='rv-status rv-no'>✗ 已否决 → %s</span>"
                                 % _html.escape(fb.get("actual", "")))
            else:
                parts.append("<div class='review-btns'>")
                parts.append("<button class='rv accept' data-target='%s' data-field=\"%s\" data-text=\"%s\">✓ 采纳</button>"
                             % (tgt, _html.escape(field_name, quote=True), _html.escape(atext, quote=True)))
                parts.append("<button class='rv reject' data-field=\"%s\" data-target='%s'>✗ 否决 / 填正确答案</button>"
                             % (_html.escape(field_name, quote=True), tgt))
                parts.append("</div>")
            parts.append("</div>")

    # 审核定稿区
    final = o.get("final")
    if o["status"] == "review":
        # 兼容：final 可能是 str（旧）或 dict（四板块）
        if isinstance(final, dict):
            v = {k: (final.get(k) or "") for k in ("overview", "career", "family", "health")}
        elif isinstance(final, str):
            v = {"overview": final, "career": "", "family": "", "health": ""}
        else:
            v = {"overview": "", "career": "", "family": "", "health": ""}

        parts.append("<h2>三、审核定稿（面向客户的成品，分板块填写）</h2><div class='card'>")
        parts.append("<p style='font-size:14px;color:#666'>按四个板块填写最终文案，客户在结果页会按此分块展示。</p>")

        def _ta(tid, title, val):
            return ("<div class='label'>%s</div>"
                    "<textarea id='%s' style='height:120px'>%s</textarea>"
                    % (title, tid, val))

        parts.append(_ta("f_overview", "① 命局总览", v["overview"]))
        parts.append(_ta("f_career", "② 事业 · 财运", v["career"]))
        parts.append(_ta("f_family", "③ 婚姻 · 家庭", v["family"]))
        parts.append(_ta("f_health", "④ 健康 · 建议", v["health"]))

        parts.append("<p style='margin-top:12px'><button class='btn' onclick='submitFinal()'>提交定稿</button>"
                     "<span style='margin-left:14px;font-size:13px;color:#888'>提交后客户即可凭查询码查看</span></p>")
        parts.append("</div>")
        parts.append(
            "<script>async function submitFinal(){"
            "const g=id=>document.getElementById(id).value;"
            "const fin={overview:g('f_overview'),career:g('f_career'),family:g('f_family'),health:g('f_health')};"
            "const res=await fetch('/api/approve',{method:'POST',headers:{'Content-Type':'application/json'},"
            "body:JSON.stringify({id:'%s',final:fin})});"
            "const j=await res.json();"
            "if(j.ok){alert('已定稿，客户可凭查询码 %s 查看');location.reload();}"
            "else{alert('失败:'+JSON.stringify(j));}}</script>" % (o["id"], o.get("code", ""))
        )
    elif o["status"] in ("approved", "delivered"):
        parts.append("<h2>三、最终定稿（客户已可见）</h2><div class='card'>")
        if isinstance(final, dict):
            for key, title in (("overview", "命局总览"), ("career", "事业·财运"),
                               ("family", "婚姻·家庭"), ("health", "健康·建议")):
                txt = final.get(key) or ""
                if txt.strip():
                    parts.append("<div class='label'>%s</div><div class='fact'>%s</div>" % (title, txt))
        else:
            parts.append("<div class='fact'>%s</div>" % (final or ""))
        parts.append("<p style='margin-top:10px;font-size:13px;color:#888'>客户查看链接："
                     "<a href='/client/result?code=%s' target='_blank'>/client/result?code=%s</a></p>"
                     % (o.get("code", ""), o.get("code", "")))
        parts.append("</div>")

    parts.append("""<script>
var OID = '%s';
function postReview(field, ai, verdict, actual, cb){
  fetch('/api/review',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({id:OID,field:field,ai:ai,verdict:verdict,actual:actual})})
    .then(function(r){return r.json();}).then(function(j){if(cb)cb(j);});
}
function fillBlock(tgt, text){
  var ta=document.getElementById('f_'+tgt);
  if(!ta) return false;
  ta.value += (ta.value?String.fromCharCode(10):'') + text;
  ta.scrollIntoView({behavior:'smooth',block:'center'});
  ta.focus();
  return true;
}
document.querySelectorAll('.rv.accept').forEach(function(b){
  b.onclick=function(){
    var f=b.getAttribute('data-field'), t=b.getAttribute('data-target'), x=b.getAttribute('data-text');
    fillBlock(t, x);
    postReview(f, x, 'accept', '', function(){
      b.parentNode.innerHTML = "<span class='rv-status rv-ok'>✓ 已采纳</span>";
    });
  };
});
document.querySelectorAll('.rv.reject').forEach(function(b){
  b.onclick=function(){
    var f=b.getAttribute('data-field'), t=b.getAttribute('data-target');
    var right=prompt('「'+f+'」的正确答案是什么？（写具体档位或方向，会记入校准数据）');
    if(right===null) return;
    if(!right.trim()) return;
    var ai=b.closest('.concl').querySelector('.conclusion').textContent;
    fillBlock(t, f+'：'+right);
    postReview(f, ai, 'reject', right, function(){
      b.parentNode.innerHTML = "<span class='rv-status rv-no'>✗ 已否决 → "+right.replace(/</g,'&lt;')+"</span>";
    });
  };
});
</script>""" % o["id"])
    parts.append("</div></body></html>")
    return "".join(parts)


_CLIENT_RESULT_HEAD = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>命理结果</title><style>
*{box-sizing:border-box}
body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;margin:0;
     background:#f2f0eb;color:#2c2c2c;min-height:100vh}
.wrap{max-width:560px;margin:0 auto;padding:0 0 60px}
.head{background:linear-gradient(160deg,#1f2937,#111827);color:#f9fafb;
      padding:36px 24px 30px;border-radius:0 0 24px 24px;text-align:center}
.head .name{font-size:22px;font-weight:600;letter-spacing:1px;margin-bottom:6px}
.head .meta{font-size:12px;color:#9ca3af;line-height:1.8}
.seal{display:inline-block;margin-top:14px;padding:5px 16px;border:1px solid #b8860b;
      color:#d4a537;border-radius:20px;font-size:12px;letter-spacing:2px}
.body{padding:20px 18px}
.sec{background:#fff;border-radius:14px;padding:20px 18px;margin-top:14px;
     box-shadow:0 2px 10px rgba(0,0,0,.05)}
.sec h3{font-size:15px;margin:0 0 12px;color:#96690a;display:flex;align-items:center}
.sec h3::before{content:'';width:4px;height:16px;background:#b8860b;
                border-radius:2px;margin-right:8px}
.sec p{font-size:14.5px;line-height:1.9;color:#374151;margin:0 0 10px;text-align:justify}
.sec p:last-child{margin-bottom:0}
.pending{background:#fff;border-radius:16px;padding:44px 24px;margin:20px 18px;
         text-align:center;box-shadow:0 2px 10px rgba(0,0,0,.05)}
.pending .ico{font-size:46px;margin-bottom:16px}
.pending h2{font-size:18px;color:#1f2937;margin:0 0 10px}
.pending p{font-size:13.5px;color:#6b7280;line-height:1.9;margin:4px 0}
.steps{margin:22px 0 6px;text-align:left;display:inline-block}
.step{font-size:13px;color:#9ca3af;margin:8px 0;padding-left:24px;position:relative}
.step.done{color:#16a34a}
.step.done::before{content:'✓';position:absolute;left:0;font-weight:700}
.step.now{color:#b8860b;font-weight:600}
.step.now::before{content:'●';position:absolute;left:2px;animation:blink 1.2s infinite}
@keyframes blink{50%{opacity:.3}}
.foot{text-align:center;font-size:11.5px;color:#9ca3af;margin-top:26px;line-height:1.8;padding:0 20px}
.notfound{background:#fff;border-radius:16px;padding:44px 24px;margin:20px 18px;text-align:center}
</style></head><body>"""


_PAY_PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>订单支付</title><style>
*{box-sizing:border-box}
body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;margin:0;
     background:#f2f0eb;color:#2c2c2c;min-height:100vh}
.wrap{max-width:440px;margin:0 auto;padding:40px 20px}
h2{text-align:center;font-size:19px;margin:0 0 24px;color:#1f2937}
.card{background:#fff;border-radius:16px;padding:26px 22px;box-shadow:0 4px 20px rgba(0,0,0,.07)}
.row{display:flex;justify-content:space-between;font-size:14px;color:#555;margin:10px 0}
.row b{color:#1f2937}
.amount{text-align:center;font-size:42px;font-weight:700;color:#b8860b;margin:22px 0 8px}
.amount small{font-size:18px;margin-right:2px}
.btn{width:100%;margin-top:18px;padding:15px;border:none;border-radius:12px;
     background:linear-gradient(135deg,#b8860b,#96690a);color:#fff;font-size:17px;
     font-weight:600;letter-spacing:1px;cursor:pointer}
.btn:active{transform:translateY(1px)}
.tip{font-size:12px;color:#9ca3af;text-align:center;margin-top:16px;line-height:1.7}
hr{border:none;border-top:1px dashed #e5e7eb;margin:18px 0}
</style></head><body><div class="wrap">
<h2>确认支付</h2>
<div class="card">
  <div class="row"><span>服务类型</span><b>__PLAN__</b></div>
  <div class="row"><span>订单号</span><b style="font-size:12px">__OID__</b></div>
  <div class="row"><span>查询码</span><b style="letter-spacing:2px">__CODE__</b></div>
  <hr>
  <div class="amount"><small>¥</small>__AMOUNT__</div>
  <button class="btn" onclick="doPay()">确认支付</button>
  <div class="tip">当前为演示环境，点击即视为支付成功<br>正式环境将调起微信支付</div>
</div>
</div>
<script>
async function doPay(){
  var b=document.querySelector('.btn'); b.disabled=true; b.textContent='支付中...';
  try{
    var res=await fetch('/api/pay',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code:'__CODE__'})});
    var j=await res.json();
    if(j.ok){ location.href='/client/result?code=__CODE__'; }
    else{ alert('支付失败：'+(j.err||'')); b.disabled=false; b.textContent='确认支付'; }
  }catch(e){ alert('网络错误'); b.disabled=false; b.textContent='确认支付'; }
}
</script>
</body></html>"""


def render_pay_page(order):
    return (_PAY_PAGE
            .replace("__PLAN__", order.get("plan") or "命理咨询")
            .replace("__OID__", order.get("id", ""))
            .replace("__CODE__", order.get("code", ""))
            .replace("__AMOUNT__", str(order.get("amount", 0))))


def render_client_result(code):
    o = order_store.find_by_code(code)
    if not o:
        return (_CLIENT_RESULT_HEAD +
                "<div class='notfound'><div style='font-size:40px'>🔍</div>"
                "<h2>未找到该查询码</h2>"
                "<p style='color:#6b7280;font-size:13px'>请核对查询码是否输入正确</p>"
                "<div style='margin-top:20px'><a href='/client' style='color:#b8860b'>重新填写</a></div>"
                "</div></body></html>")

    name = o.get("name") or "缘主"
    inp = o.get("input", {})
    birth = "%s年%s月%s日 %s:%s" % (inp.get("year"), inp.get("month"), inp.get("day"),
                                   str(inp.get("hour", 0)).zfill(2),
                                   str(inp.get("minute", 0)).zfill(2))
    head = (
        "<div class='wrap'><div class='head'>"
        "<div class='name'>%s</div>"
        "<div class='meta'>%s ｜ %s ｜ 查询码 %s</div>"
        "<div class='seal'>命 理 推 演</div>"
        "</div><div class='body'>"
        % (name, birth, inp.get("gender", ""), o.get("code", ""))
    )

    # 未支付 → 引导支付
    if not o.get("paid"):
        html = (
            "<div class='pending'><div class='ico'>💳</div>"
            "<h2>订单待支付</h2>"
            "<p>服务：%s ｜ 应付 ¥%s</p>"
            "<p style='margin-top:8px'>支付后我们立即为您排盘推演</p>"
            "<div style='margin-top:22px'><a href='/pay?code=%s' "
            "style='display:inline-block;padding:12px 32px;background:#b8860b;color:#fff;"
            "border-radius:10px;text-decoration:none;font-size:15px'>去支付</a></div>"
            "</div>" % (o.get("plan") or "命理咨询", o.get("amount", 0), o.get("code", ""))
        )
        return _CLIENT_RESULT_HEAD + head + html + "</div></div></body></html>"

    if o["status"] != "approved" and o["status"] != "delivered":
        # 未定稿：显示进度
        stage = 2 if o["status"] == "review" else 1
        s1 = "step done" if stage >= 1 else "step now"
        s2 = "step done" if stage >= 2 else ("step now" if stage == 1 else "step")
        s3 = "step now" if stage >= 2 else "step"
        html = (
            "<div class='pending'><div class='ico'>📜</div>"
            "<h2>正在为您推演</h2>"
            "<p>命理师正在结合您的四柱排盘逐项分析</p>"
            "<div class='steps'>"
            "<div class='%s'>已接收资料</div>"
            "<div class='%s'>四柱排盘完成</div>"
            "<div class='%s'>人工审核推演中</div>"
            "</div>"
            "<p style='margin-top:20px'>出具后凭此链接即可查看完整报告</p>"
            "</div>" % (s1, s2, s3)
        )
        return _CLIENT_RESULT_HEAD + head + html + "</div></div></body></html>"

    # 已定稿：渲染成品
    final = o.get("final")
    sections = []
    if isinstance(final, dict):
        label_map = [
            ("overview", "命局总览"), ("career", "事业 · 财运"),
            ("family", "婚姻 · 家庭"), ("health", "健康 · 建议"),
        ]
        for key, title in label_map:
            txt = (final.get(key) or "").strip()
            if not txt:
                continue
            paras = "".join("<p>%s</p>" % p.strip() for p in txt.split("\n") if p.strip())
            sections.append("<div class='sec'><h3>%s</h3>%s</div>" % (title, paras))
    if not sections and isinstance(final, str) and final.strip():
        paras = "".join("<p>%s</p>" % p.strip() for p in final.split("\n") if p.strip())
        sections.append("<div class='sec'><h3>批命结论</h3>%s</div>" % paras)
    if not sections:
        sections.append("<div class='sec'><h3>批命结论</h3><p>内容整理中。</p></div>")

    # 通知记录（只显示给客户的）
    notes = [n for n in (o.get("notifications") or []) if n.get("to") == "customer"]
    if notes:
        rows = "".join("<p style='font-size:12.5px;color:#9ca3af;margin:4px 0'>%s　%s</p>"
                       % ((n.get("time") or "")[5:16], n.get("message", "")) for n in notes)
        sections.append("<div class='sec'><h3>服务进度</h3>%s</div>" % rows)

    foot = ("<div class='foot'>本报告由命理师依据传统四柱八字体系推演<br>"
            "仅供参考，不构成任何决策建议 · 请勿用于迷信或替代专业意见</div>")
    return _CLIENT_RESULT_HEAD + head + "".join(sections) + foot + "</div></div></body></html>"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            _send_html(self, render_index())
        elif parsed.path == "/new":
            _send_html(self, NEW_PAGE)
        elif parsed.path == "/client":
            _send_html(self, CLIENT_FORM)
        elif parsed.path == "/pay":
            q = parse_qs(parsed.query)
            code = q.get("code", [""])[0]
            o = order_store.find_by_code(code)
            if not o:
                _send_html(self, "<h1>订单不存在</h1>", 404)
            elif o.get("paid"):
                _send_html(self, render_client_result(code))
            else:
                _send_html(self, render_pay_page(o))
        elif parsed.path == "/client/result":
            q = parse_qs(parsed.query)
            code = q.get("code", [""])[0]
            _send_html(self, render_client_result(code))
        elif parsed.path == "/order":
            q = parse_qs(parsed.query)
            oid = q.get("id", [""])[0]
            _send_html(self, render_order(oid))
        elif parsed.path == "/api/export-feedback":
            data = order_store.export_feedback()
            _send_json(self, {"ok": True, "count": len(data), "data": data})
        elif parsed.path == "/api/result":
            # 小程序专用：返回 JSON 而非 HTML
            q = parse_qs(parsed.query)
            code = q.get("code", [""])[0]
            o = order_store.find_by_code(code)
            if not o:
                _send_json(self, {"ok": False, "err": "查询码不存在"}, 404)
                return
            status_cn = {"unpaid": "待支付", "pending": "整理中", "review": "分析师整理中",
                         "approved": "已完成", "delivered": "已完成"}.get(o["status"], o["status"])
            sections = []
            if o.get("paid") and o.get("final"):
                f = o["final"]
                if isinstance(f, dict):
                    # 中性化的板块名（小程序审核需要）
                    label = [("overview", "个人特质"), ("career", "发展参考"),
                             ("family", "人际与家庭"), ("health", "身心状态")]
                    for k, t in label:
                        v = (f.get(k) or "").strip()
                        if v:
                            sections.append({"title": t, "text": v})
                elif isinstance(f, str) and f.strip():
                    sections.append({"title": "参考报告", "text": f})
            progress = []
            if o.get("paid"):
                progress = ["已接收资料", "信息已整理", "分析师整理中"]
                if o["status"] in ("approved", "delivered"):
                    progress = ["已接收资料", "信息已整理", "报告已出具"]
            _send_json(self, {
                "ok": True,
                "code": o.get("code"),
                "paid": bool(o.get("paid")),
                "status": status_cn,
                "sections": sections,
                "progress": progress,
                "message": "",
            })
        else:
            _send_html(self, "<h1>404</h1>", 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        body = _json_body(self)
        if parsed.path in ("/api/order", "/api/client-order"):
            inp = body.get("input", {})
            note = body.get("note", "")
            name = body.get("name", "")
            want = body.get("want", "")
            plan = body.get("plan", "")
            amount = payment.get_amount(plan) if plan else 0
            if not inp:
                _send_json(self, {"ok": False, "err": "缺少 input"}, 400)
                return
            order = order_store.create_order(inp, note, name=name, want=want,
                                             plan=plan, amount=amount)
            # 自动排盘 + 生成初稿（不改状态，等支付）
            try:
                from paipan_service import paipan_all
                paipan = paipan_all(inp["year"], inp["month"], inp["day"],
                                    inp.get("hour", 0), inp.get("minute", 0),
                                    inp.get("gender", "男"), inp.get("longitude", 120.0),
                                    inp.get("use_true_solar", False))
                draft = generate_draft(inp, INDEX)
                # 内部建单（无套餐金额）则直接进审核；客户单保持 unpaid 等支付
                st = "review" if (parsed.path == "/api/order" and not plan) else None
                order_store.set_paipan_draft(order["id"], paipan, draft, status=st)
                if st == "review":
                    notify.notify_submitted(order["id"], name)
            except Exception as e:
                _send_json(self, {"ok": False, "err": "排盘失败：%s" % e}, 500)
                return
            resp = {"ok": True, "id": order["id"], "amount": amount, "plan": plan}
            if parsed.path == "/api/client-order":
                resp["code"] = order["code"]
            _send_json(self, resp)
        elif parsed.path == "/api/pay":
            code = body.get("code", "")
            o = order_store.find_by_code(code)
            if not o:
                _send_json(self, {"ok": False, "err": "订单不存在"}, 404)
                return
            if o.get("paid"):
                _send_json(self, {"ok": True, "msg": "已支付"})
                return
            txn = payment.mock_pay(o)
            order_store.set_paid(o["id"], o.get("amount", 0), "mock", txn)
            notify.notify_paid(o["id"], o.get("amount", 0))
            notify.notify_submitted(o["id"], o.get("name", ""))
            _send_json(self, {"ok": True, "txn": txn})
        elif parsed.path == "/api/approve":
            oid = body.get("id", "")
            final = body.get("final", "")
            o = order_store.set_final(oid, final)
            if o:
                # 定稿后通知客户（站内信箱；正式环境可接短信/微信）
                try:
                    notify.notify_delivered(oid, o.get("name", ""))
                except Exception:
                    pass
                _send_json(self, {"ok": True})
            else:
                _send_json(self, {"ok": False, "err": "订单不存在"}, 404)
        elif parsed.path == "/api/review":
            oid = body.get("id", "")
            field = body.get("field", "")
            ai = body.get("ai", "")
            verdict = body.get("verdict", "accept")
            actual = body.get("actual", "")
            if not oid or not field:
                _send_json(self, {"ok": False, "err": "缺少参数"}, 400)
                return
            o = order_store.add_feedback(oid, field, ai, verdict, actual)
            if o:
                _send_json(self, {"ok": True})
            else:
                _send_json(self, {"ok": False, "err": "订单不存在"}, 404)
        else:
            _send_json(self, {"ok": False, "err": "未知接口"}, 404)

    def log_message(self, *args):
        pass  # 静默


class SingleServer(HTTPServer):
    # Windows 下 allow_reuse_address=True 会让多个进程同时绑定同一端口，
    # 造成「旧服务抢答、新代码不生效」的诡异现象。关掉它，端口被占时明确报错。
    allow_reuse_address = False
    daemon_threads = True


def main():
    try:
        server = SingleServer((HOST, PORT), Handler)
    except OSError as e:
        print("启动失败：%s:%d 无法绑定。" % (HOST, PORT))
        print("请先关闭之前打开的服务窗口（或重启电脑），再重新运行本脚本。")
        print("详细信息：%s" % e)
        try:
            input("按回车退出...")
        except Exception:
            pass
        return
    print("服务已启动：http://%s:%d/" % ("127.0.0.1" if HOST == "0.0.0.0" else HOST, PORT))
    print("客户下单页：http://%s:%d/client" % ("127.0.0.1" if HOST == "0.0.0.0" else HOST, PORT))
    print("监听地址 %s，按 Ctrl+C 停止" % HOST)
    server.serve_forever()


if __name__ == "__main__":
    main()
