#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""流年条文对照表（yearmap.py）—— 只列客观关系，不判吉凶。

用途：给定四柱与年份区间，逐年列出
  ① 流年干支   ② 流年天干对日主的十神   ③ 流年支与原局四支的客观关系
  ④ 流年支与大运支的客观关系   ⑤ 触发的特殊组合（岁运并临／天克地冲／伏吟）
并把"落在哪一类条文"的编号标出来。

它不做的事：不说吉凶、不说会发生什么。
条文原文另见 docs/09-流年条文索引.md。

用法：
    python tools/yearmap.py 1976 1983 2026 --pillars 丙辰 庚寅 甲午 乙亥
    python tools/yearmap.py 1989 2023 2035 --pillars 己巳 甲戌 癸亥 丁巳 \
        --dayun 辛卯:1983 壬辰:1993 癸巳:2003 甲午:2013 乙未:2023
"""
import argparse
import sys

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN_WX = dict(zip(GAN, "木木火火土土金金水水"))
ZHI_WX = dict(zip(ZHI, "水土木木土火火土金金土水"))

CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申", "申": "寅",
         "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}
LIUHE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
         "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}
HAI = {"子": "未", "未": "子", "丑": "午", "午": "丑", "寅": "巳", "巳": "寅",
       "卯": "辰", "辰": "卯", "申": "亥", "亥": "申", "酉": "戌", "戌": "酉"}
SANHE = {"申子辰": "水", "亥卯未": "木", "寅午戌": "火", "巳酉丑": "金"}
SANHUI = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}
XING3 = ["寅巳申", "丑戌未", "寅巳申"]
ZIXING = set("辰午酉亥")

# 十神（以"我"为日主）
def shishen(day_gan, gan):
    me, other = GAN_WX[day_gan], GAN_WX[gan]
    same = (GAN.index(day_gan) % 2) == (GAN.index(gan) % 2)
    order = "木火土金水"
    if other == me:
        return "比肩" if same else "劫财"
    if order[(order.index(me) + 1) % 5] == other:
        return "食神" if same else "伤官"
    if order[(order.index(me) + 2) % 5] == other:
        return "偏财" if same else "正财"
    if order[(order.index(me) + 3) % 5] == other:
        return "七杀" if same else "正官"
    return "偏印" if same else "正印"


# 地支本气（第十九节口径：断事只看本气）
ZHI_BENQI = dict(zip(ZHI, "癸己甲乙戊丙丁己庚辛戊壬"))

CAT = {"正印": "印枭", "偏印": "印枭", "比肩": "比劫", "劫财": "比劫",
       "食神": "食伤", "伤官": "食伤", "正财": "财星", "偏财": "财星",
       "正官": "官杀", "七杀": "官杀"}

# 60 节「干支的组合取象」十七条
COMBOS = {
    ("印枭", "财星"): "T01 印枭+财星",
    ("比劫", "印枭"): "T02 比劫+印星",
    ("比劫", "财星"): "T03 比劫+财星",
    ("食伤", "官杀"): "T04 食伤+官杀",
    ("比劫", "食伤"): "T12 比劫+食伤",
    ("比劫", "官杀"): "T13 比劫+官杀",
    ("食伤", "财星"): "T11 食伤+财星",
    ("印枭", "官杀"): "T16 印星+官杀",
    ("官杀", "财星"): "T17 官杀+财星",
}
SPECIFIC = {
    ("伤官", "伤官"): "T05 伤官+伤官",
    ("伤官", "财星"): "T06 伤官+财星",
    ("伤官", "印枭"): "T07 伤官+印星",
    ("食神", "偏印"): "T14 食神+偏印",
    ("食伤", "印枭"): "T15 食伤+印星",
    ("财星", "正官"): "T09 财星+正官",
    ("财星", "七杀"): "T10 财星+七杀",
}


def rel(a, b):
    """a、b 两支的关系（不含原局已有合冲的组合判定）"""
    out = []
    if CHONG.get(a) == b:
        out.append("冲")
    if LIUHE.get(a) == b:
        out.append("六合")
    if HAI.get(a) == b:
        out.append("害")
    if a == b:
        out.append("伏吟")
    if a != b and a in ZIXING and b in ZIXING and ZHI.index(a) % 2 == ZHI.index(b) % 2:
        pass
    if {a, b} == {"子", "卯"}:
        out.append("相刑")
    for tri, wx in SANHE.items():
        if a in tri and b in tri and a != b:
            out.append("半三合%s" % wx)
            break
    for tri, wx in SANHUI.items():
        if a in tri and b in tri and a != b:
            out.append("半会%s" % wx)
            break
    # 三刑（两支）
    for tri in ("寅巳申", "丑戌未"):
        if a in tri and b in tri and a != b:
            out.append("三刑之二")
            break
    return out


def ganzhi_of_year(y):
    return GAN[(y - 4) % 10] + ZHI[(y - 4) % 12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("birth_year", type=int, help="出生年（仅用于标题）")
    ap.add_argument("y0", type=int)
    ap.add_argument("y1", type=int)
    ap.add_argument("--pillars", nargs=4, required=True, help="年 月 日 时 四柱")
    ap.add_argument("--dayun", nargs="*", default=[],
                    help="干支:起始年，如 辛卯:1983 壬辰:1993")
    args = ap.parse_args()

    pillars = args.pillars
    day_gan = pillars[2][0]
    zhis = [p[1] for p in pillars]
    labels = ["年", "月", "日", "时"]

    dy = []
    for item in args.dayun:
        gz, yr = item.split(":")
        dy.append((gz, int(yr)))
    dy.sort(key=lambda x: x[1])

    def cur_dayun(y):
        pick = None
        for gz, yr in dy:
            if y >= yr:
                pick = (gz, yr)
        return pick

    print("| 年 | 流年 | 干支十神 | 与原局四支的关系 | 与大运的关系 | 特殊组合 | 三支成局 | 对应条文 |")
    print("|---|---|---|---|---|---|---|")
    prev = None
    for y in range(args.y0, args.y1 + 1):
        gz = ganzhi_of_year(y)
        g, z = gz[0], gz[1]
        ss_g = shishen(day_gan, g)
        ss_z = shishen(day_gan, ZHI_BENQI[z])
        rels = []
        tags = []
        for lb, zz in zip(labels, zhis):
            r = rel(z, zz)
            if r:
                rels.append("%s%s%s" % (z, "/".join(r), zz))
                for k in r:
                    if k == "冲":
                        tags.append("T20 冲")
                    elif k == "六合":
                        tags.append("T21 合")
                    elif "刑" in k:
                        tags.append("T22 刑")
                    elif k == "害":
                        tags.append("T23 害")
                    elif k == "伏吟":
                        tags.append("T24 伏吟")
        # 干支组合取象
        cat = (CAT[ss_g], CAT[ss_z])
        combo = SPECIFIC.get(cat) or COMBOS.get(cat)
        if combo:
            tags.append(combo)
        # 吉神凶神（60 节）
        JI, XIONG = {"正财", "正印", "正官", "食神"}, {"伤官", "七杀", "劫财", "偏印"}
        if ss_g in JI:
            tags.append("T28 吉神年")
        elif ss_g in XIONG:
            tags.append("T28 凶神年")
        d = cur_dayun(y)
        drel, special = "—", []
        if d:
            dgz, dyr = d
            dg, dz = dgz[0], dgz[1]
            if y == dyr:
                special.append("交运")
            r = rel(z, dz)
            if r:
                drel = "大运%s：%s%s%s" % (dgz, z, "/".join(r), dz)
            if gz == dgz:
                special.append("岁运并临")
                tags.append("T25 岁运并临")
            order = "木火土金水"
            ke = order[(order.index(GAN_WX[dg]) + 3) % 5] == GAN_WX[g]
            if ke and CHONG.get(dz) == z:
                special.append("天克地冲")
                tags.append("T26 天克地冲")
        if not drel and d:
            drel = "大运%s：无合冲刑害" % d[0]
        # 三支成局：流年支作为"补齐者"，把 命局四支 + 大运支 凑成 三合／三会／三刑
        pool = zhis + ([d[0][1]] if d else [])
        ju = []
        for tri, wx in list(SANHE.items()) + list(SANHUI.items()):
            if z in tri and all(c in pool for c in tri if c != z):
                ju.append("%s局(%s)" % (wx, tri))
        for tri in ("寅巳申", "丑戌未"):
            if z in tri and all(c in pool for c in tri if c != z):
                ju.append("三刑全(%s)" % tri)
        seen = []
        for t in tags:
            if t not in seen:
                seen.append(t)
        print("| %d | %s | %s+%s | %s | %s | %s | %s | %s |" % (
            y, gz, ss_g, ss_z, "；".join(rels) or "无", drel,
            "、".join(special) or "—", "、".join(ju) or "—", "；".join(seen) or "—"))


if __name__ == "__main__":
    main()
