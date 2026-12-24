#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
盲测答卷生成器（exam.py）

用途：给定出生信息，一次性生成"紫微定方向 + 八字定问题"的结构化答卷，
      落盘为不可篡改文件（带时间戳与内容哈希），供事后严格计分。

设计原则：
  1. 只做客观提取（排盘、藏干位阶、刑冲合会、飞星落点），不做主观取舍
  2. 用神按石老师「病药法」给出候选与位阶，最终选择标注为"待确认"
  3. 答卷一旦生成即冻结，后续不得修改 —— 这是盲测的前提

用法：
  python tools/exam.py 1976 2 12 22 0 男 益阳
  python tools/exam.py 2019 3 30 9 38 女 益阳 --longitude 112.36
"""
import argparse
import hashlib
import importlib.util
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "08_samples", "exams")

CITY_LON = {
    "益阳": 112.36, "安化": 111.21, "长沙": 112.94, "温州": 120.70,
    "天津": 117.20, "安康": 109.03, "河源": 114.70, "深圳": 114.06,
    "广州": 113.26, "北京": 116.41, "上海": 121.47, "南京": 118.80,
}

# 十二支藏干：本气 / 中气 / 余气（石老师取用神口径的基础数据）
CANG = {
    "子": [("癸", "本"), None, None],
    "丑": [("己", "本"), ("癸", "中"), ("辛", "余")],
    "寅": [("甲", "本"), ("丙", "中"), ("戊", "余")],
    "卯": [("乙", "本"), None, None],
    "辰": [("戊", "本"), ("乙", "中"), ("癸", "余")],
    "巳": [("丙", "本"), ("庚", "中"), ("戊", "余")],
    "午": [("丁", "本"), ("己", "中"), None],
    "未": [("己", "本"), ("丁", "中"), ("乙", "余")],
    "申": [("庚", "本"), ("壬", "中"), ("戊", "余")],
    "酉": [("辛", "本"), None, None],
    "戌": [("戊", "本"), ("辛", "中"), ("丁", "余")],
    "亥": [("壬", "本"), ("甲", "中"), None],
}

WX_GAN = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
WX_ZHI = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土",
          "巳": "火", "午": "火", "未": "土", "申": "金", "酉": "金",
          "戌": "土", "亥": "水"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
ZHI = "子丑寅卯辰巳午未申酉戌亥"
LIUHE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
         "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}
LIUHAI = {"子": "未", "未": "子", "丑": "午", "午": "丑", "寅": "巳", "巳": "寅",
          "卯": "辰", "辰": "卯", "申": "亥", "亥": "申", "酉": "戌", "戌": "酉"}
SANHE = {"寅午戌": "火", "申子辰": "水", "亥卯未": "木", "巳酉丑": "金"}
SANHUI = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}
XING_PAIRS = [("寅", "巳"), ("巳", "申"), ("申", "寅"), ("丑", "戌"),
              ("戌", "未"), ("未", "丑"), ("子", "卯"), ("卯", "子")]


def load(name, rel):
    p = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def chong(z):
    return ZHI[(ZHI.index(z) + 6) % 12]


def relations(zhi_list):
    """返回地支之间的关系清单：冲/合/刑/害/三合/三会/半合/伏吟"""
    from collections import Counter
    out = []
    names = ["年", "月", "日", "时"]
    n = len(zhi_list)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = zhi_list[i], zhi_list[j]
            tag = "%s%s" % (names[i], names[j])
            if chong(a) == b:
                out.append((tag, "%s冲%s" % (a, b), "冲"))
            if LIUHE.get(a) == b:
                out.append((tag, "%s合%s" % (a, b), "六合"))
            if LIUHAI.get(a) == b:
                out.append((tag, "%s害%s" % (a, b), "害"))
            if (a, b) in XING_PAIRS or (b, a) in XING_PAIRS:
                out.append((tag, "%s刑%s" % (a, b), "刑"))
            if a == b:
                out.append((tag, "%s伏吟" % a, "伏吟"))
    # 三合 / 三会 / 半合
    s = set(zhi_list)
    for k, wx in SANHE.items():
        hit = [c for c in k if c in s]
        if len(hit) == 3:
            out.append(("全局", "%s三合%s局" % (k, wx), "三合成局"))
        elif len(hit) == 2:
            out.append(("全局", "%s半合%s局" % ("".join(hit), wx), "半合"))
    for k, wx in SANHUI.items():
        hit = [c for c in k if c in s]
        if len(hit) == 3:
            out.append(("全局", "%s三会%s方" % (k, wx), "三会成局"))
    return out


def shishen(day_gan, other_gan):
    a, b = WX_GAN[day_gan], WX_GAN[other_gan]
    same = (WX_GAN and ("甲乙丙丁戊己庚辛壬癸".index(day_gan) % 2)
            == ("甲乙丙丁戊己庚辛壬癸".index(other_gan) % 2))
    if a == b:
        rel = "同"
    elif SHENG[a] == b:
        rel = "我生"
    elif SHENG[b] == a:
        rel = "生我"
    elif KE[a] == b:
        rel = "我克"
    else:
        rel = "克我"
    table = {
        ("同", True): "比肩", ("同", False): "劫财",
        ("我生", True): "食神", ("我生", False): "伤官",
        ("我克", True): "偏财", ("我克", False): "正财",
        ("克我", True): "七杀", ("克我", False): "正官",
        ("生我", True): "偏印", ("生我", False): "正印",
    }
    return table[(rel, same)]


def wuxing_tally(pillars):
    """统计天干与地支藏干（本/中/余分别计权）的五行分布"""
    tally = {"木": 0.0, "火": 0.0, "土": 0.0, "金": 0.0, "水": 0.0}
    detail = []
    weight = {"本": 1.0, "中": 0.5, "余": 0.25, "干": 1.0}
    for pos in ("年", "月", "日", "时"):
        g, z = pillars[pos][0], pillars[pos][1]
        tally[WX_GAN[g]] += weight["干"]
        detail.append("%s干%s(%s) +1.0" % (pos, g, WX_GAN[g]))
        for item in CANG[z]:
            if item:
                cg, lvl = item
                tally[WX_GAN[cg]] += weight[lvl]
                detail.append("%s支%s藏%s(%s · %s气) +%.2f"
                              % (pos, z, cg, WX_GAN[cg], lvl, weight[lvl]))
    return tally, detail


def build_exam(args):
    zp = load("ziwei_paipan", "04_engine/ziwei/paipan.py")
    fx = load("ziwei_feixing", "04_engine/ziwei/feixing.py")
    ba = load("bazi_paipan", "04_engine/bazi/paipan.py")
    ts = load("truesolar", "04_engine/common/truesolar.py")

    lon = args.longitude or CITY_LON.get(args.city, 120.0)
    y, mo, d, h, mi, sex = args.year, args.month, args.day, args.hour, args.minute, args.sex

    lines = []
    A = lines.append

    A("# 盲测答卷 · %s" % args.name)
    A("")
    A("> 生成时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    A("> 本答卷一次生成，不得修改。计分以本文件为准。")
    A("")

    # ---------- 0 输入与真太阳时 ----------
    off = ts.longitude_offset(lon) + ts.equation_of_time(mo, d)
    th, tm, _ = ts.true_solar_time(h, mi, lon, mo, d)
    A("## 0. 输入")
    A("")
    A("| 项 | 值 |")
    A("|---|---|")
    A("| 公历 | %04d-%02d-%02d %02d:%02d（北京时间） |" % (y, mo, d, h, mi))
    A("| 地点 | %s（东经 %.2f°） |" % (args.city, lon))
    A("| 性别 | %s |" % sex)
    A("| 真太阳时校正 | %.1f 分钟 |" % off)
    A("| 真太阳时 | %02d:%02d → **%s时** |" % (th, tm, ts.shichen_of(th, tm)))
    A("")

    # ---------- 1 紫微 ----------
    c = zp.paipan(y, mo, d, h, mi, sex)
    info, ysh, gans, zname, ly = fx.build(c)
    A("## 1. 紫微（定方向）")
    A("")
    A("```")
    A("%s年  %s  命宫%s  身宫%s  紫微在%s" % (
        c["year_ganzhi"], c["wuxing_ju"], c["ming_gong"], c["shen_gong"], c["ziwei"]))
    A("四化：禄%s  权%s  科%s  忌%s" % tuple(c["sihua"][k] for k in ("禄", "权", "科", "忌")))
    A("```")
    A("")
    A("### 1.1 十二宫")
    A("")
    A("| 宫 | 支 | 宫干 | 星曜 |")
    A("|---|---|---|---|")
    order = [c["ming_gong"]] + [ZHI[(ZHI.index(c["ming_gong"]) - i) % 12] for i in range(1, 12)]
    for z in order:
        p = c["palaces"][z]
        A("| %s | %s | %s | %s |" % (p["name"], z, gans[z],
                                     " ".join(p["stars"]) if p["stars"] else "—（空宫）"))
    A("")

    A("### 1.2 生年四化落宫（定领域）")
    A("")
    A("| 化 | 星 | 落宫 | 内外 |")
    A("|---|---|---|---|")
    for lb in ("禄", "权", "科", "忌"):
        f = ysh[lb]
        A("| %s | %s | %s | %s |" % (lb, f["star"], f["palace"],
                                     "内" if f["palace"] in fx.NEI else "外"))
    A("")

    A("### 1.3 来因宫")
    A("")
    A("**来因宫：%s（%s，宫干%s）**" % (zname[ly], ly, gans[ly]))
    A("")
    for lb in ("禄", "权", "科", "忌"):
        f = info[ly]["fly"][lb]
        A("- %s %s → %s［%s］" % (lb, f["star"], f["palace"],
                                  "内" if f["palace"] in fx.NEI else "外"))
    A("")

    A("### 1.4 转忌链（债的路径）")
    A("")
    for x in fx.transtrop(c):
        A("%d. **%s**（%s干）— %s" % (x["step"], x["palace"], x["gan"], x["note"]))
    A("")

    A("### 1.5 重忌与自化")
    A("")
    ji = {}
    for z, dd in info.items():
        ji.setdefault(dd["fly"]["忌"]["palace"], []).append(zname[z])
    ji.setdefault(ysh["忌"]["palace"], []).append("★生年忌")
    A("**重忌（≥2 条汇入）：**")
    A("")
    for g, src in sorted(ji.items(), key=lambda x: -len(x[1])):
        uniq = [x for x in src]
        self_only = (len(uniq) == 1 and uniq[0] == g)
        if self_only:
            A("- %s 自化忌（自己飞自己）" % g)
            continue
        mark = " ★重忌" if len(uniq) >= 2 else ""
        A("- %s 收 %d：%s%s" % (g, len(uniq), "、".join(uniq), mark))
    A("")
    A("**自化：**")
    A("")
    for z in ZHI:
        for lb in ("禄", "权", "科", "忌"):
            f = info[z]["fly"][lb]
            if f["kind"] == "离心自化":
                note = {"忌": "绝对凶", "权": "多为发用", "科": "能量低", "禄": "言之无物，可忽略"}[lb]
                A("- %s 离心%s（%s）— %s" % (zname[z], lb, f["star"], note))
    A("")

    # ---------- 2 八字 ----------
    b = ba.paipan(y, mo, d, h, mi, sex)
    pillars = {k: b["pillars"][k]["ganzhi"] for k in ("年", "月", "日", "时")}
    day_gan = b["day_gan"]
    A("## 2. 八字（定问题）")
    A("")
    A("```")
    A("       年      月      日      时")
    A("天干   %s      %s      %s      %s" % tuple(pillars[k][0] for k in ("年", "月", "日", "时")))
    A("地支   %s      %s      %s      %s" % tuple(pillars[k][1] for k in ("年", "月", "日", "时")))
    A("十神   %s      %s      日主    %s" % (
        shishen(day_gan, pillars["年"][0]), shishen(day_gan, pillars["月"][0]),
        shishen(day_gan, pillars["时"][0])))
    A("```")
    A("")
    A("**日主 %s（%s）**，起运：%s" % (day_gan, WX_GAN[day_gan], b["qiyun"]))

    A("")
    A("### 2.1 藏干位阶（取用神的基础）")
    A("")
    A("| 柱 | 支 | 本气 | 中气 | 余气 |")
    A("|---|---|---|---|---|")
    for pos in ("年", "月", "日", "时"):
        z = pillars[pos][1]
        cells = []
        for item in CANG[z]:
            cells.append("%s(%s)" % (item[0], WX_GAN[item[0]]) if item else "—")
        A("| %s | %s | %s | %s | %s |" % (pos, z, cells[0], cells[1], cells[2]))
    A("")

    tally, detail = wuxing_tally(pillars)
    A("### 2.2 五行加权分布")
    A("")
    A("| 五行 | 权重 |")
    A("|---|---|")
    for wx in ("木", "火", "土", "金", "水"):
        A("| %s | %.2f |" % (wx, tally[wx]))
    A("")
    A("<details><summary>逐项明细</summary>")
    A("")
    for dline in detail:
        A("- " + dline)
    A("")
    A("</details>")
    A("")

    A("### 2.3 地支关系")
    A("")
    rel = relations([pillars[k][1] for k in ("年", "月", "日", "时")])
    if rel:
        for tag, txt, kind in rel:
            A("- [%s] %s（%s）" % (tag, txt, kind))
    else:
        A("- 无冲合刑害")
    A("")

    A("### 2.4 用神候选（病药法：先找最坏的字，再找本气克它）")
    A("")
    A("> 本段只列**可达路径**，不代替判断。最终用神须人工确认。")
    A("")
    A("| 五行 | 天干有透？ | 地支本气？ | 地支中气？ | 地支余气？ |")
    A("|---|---|---|---|---|")
    GANS = "甲乙丙丁戊己庚辛壬癸"
    for wx in ("木", "火", "土", "金", "水"):
        tg = [g for g in GANS if WX_GAN[g] == wx and g in [pillars[k][0] for k in ("年", "月", "日", "时")]]
        ben, zhong, yu = [], [], []
        for pos in ("年", "月", "日", "时"):
            z = pillars[pos][1]
            for item in CANG[z]:
                if item and WX_GAN[item[0]] == wx:
                    if item[1] == "本":
                        ben.append("%s(%s)" % (item[0], z))
                    elif item[1] == "中":
                        zhong.append("%s(%s)" % (item[0], z))
                    else:
                        yu.append("%s(%s)" % (item[0], z))
        A("| %s | %s | %s | %s | %s |" % (
            wx,
            "、".join(tg) if tg else "—",
            "、".join(ben) if ben else "—",
            "、".join(zhong) if zhong else "—",
            "、".join(yu) if yu else "—"))
    A("")
    A("**取用顺序：本气 → 中气 → 余气不可用。**")
    A("")

    # ---------- 3 运限 ----------
    A("## 3. 运限")
    A("")
    A("### 3.1 大运")
    A("")
    A("| 大运 | 岁 | 起始年 | 干支 | 十神 |")
    A("|---|---|---|---|---|")
    for dy in b["dayun"][:9]:
        A("| %d–%d | %d | %d | %s | %s |" % (
            dy["age_start"], dy["age_end"], dy["age_start"] - 1 + y,
            dy["year_start"], dy["ganzhi"], dy["shishen"]))
    A("")
    A("### 3.2 紫微大限")
    A("")
    A("| 大限 | 岁 | 起始年 | 宫 | 宫内星曜 |")
    A("|---|---|---|---|---|")
    for dx in c["daxian"][:9]:
        z = dx["zhi"]
        A("| %d–%d | %d | %s(%s) | %s |" % (
            dx["age_start"], dx["age_end"], dx["age_start"] - 1 + y,
            dx["palace"], z, " ".join(c["palaces"][z]["stars"]) or "空宫"))
    A("")

    # ---------- 4 周期 ----------
    A("## 4. 关键周期（自动提取）")
    A("")
    ji_z = ysh["忌"]["zhi"]
    li_z = None
    for z in ZHI:
        if info[z]["fly"]["忌"]["kind"] == "离心自化":
            li_z = z
            break
    A("生年忌在 **%s（%s）**，对宫 **%s（%s）**" % (
        zname[ji_z], ji_z, zname[chong(ji_z)], chong(ji_z)))
    if li_z:
        A("；离心忌在 **%s（%s）**" % (zname[li_z], li_z))
    A("；来因宫在 **%s（%s）**" % (zname[ly], ly))
    A("")

    buckets = {"双忌年（年干＝生年干）": [], "被生年忌冲": [], "坐生年忌": [],
               "走来因宫": [], "走进离心忌宫": []}
    for yy in range(y, y + 72):
        ln = zp.liunian(c, yy)
        mg = ln["ming_gong"]
        age = yy - y + 1
        if ln["ganzhi"][0] == c["year_ganzhi"][0]:
            buckets["双忌年（年干＝生年干）"].append("%d(%d岁)" % (yy, age))
        if mg == chong(ji_z):
            buckets["被生年忌冲"].append("%d(%d岁)" % (yy, age))
        if mg == ji_z:
            buckets["坐生年忌"].append("%d(%d岁)" % (yy, age))
        if mg == ly:
            buckets["走来因宫"].append("%d(%d岁)" % (yy, age))
        if li_z and mg == li_z:
            buckets["走进离心忌宫"].append("%d(%d岁)" % (yy, age))
    for k, v in buckets.items():
        A("- **%s**：%s" % (k, "、".join(v) if v else "无"))
    A("")

    body = "\n".join(lines) + "\n"
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    body += "\n---\n\n**答卷指纹（SHA256 前16位）：`%s`**\n" % digest
    body += "> 若本文件此后被修改，指纹将不匹配 —— 用于保证盲测的可信度。\n"

    os.makedirs(OUT_DIR, exist_ok=True)
    fname = "exam_%04d%02d%02d_%02d%02d_%s_%s.md" % (y, mo, d, h, mi, args.name, digest[:6])
    path = os.path.join(OUT_DIR, fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    return path, digest


def main():
    p = argparse.ArgumentParser(description="盲测答卷生成器")
    p.add_argument("year", type=int)
    p.add_argument("month", type=int)
    p.add_argument("day", type=int)
    p.add_argument("hour", type=int)
    p.add_argument("minute", type=int)
    p.add_argument("sex", choices=["男", "女"])
    p.add_argument("city", nargs="?", default="")
    p.add_argument("--longitude", type=float, default=None)
    p.add_argument("--name", default="案例", help="答卷标识，默认「案例」")
    args = p.parse_args()

    if not args.city and args.longitude is None:
        p.error("必须提供城市或 --longitude")

    path, digest = build_exam(args)
    print("答卷已生成：%s" % path)
    print("指纹：%s" % digest)


if __name__ == "__main__":
    main()
