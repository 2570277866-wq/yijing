"""飞星紫微 v2 —— 按石岂彰 / 钦天四化体系

设计依据（全部来自本项目资料，非自创）：
- 第 27 节《论命技巧·宫干自化》：
    自化 = 宫位能量的「自我消散」，心性是「无执、得而复失」。
    向心力 = 化入对宫；离心力 = 自化。
    离心权/科为「发用」，离心忌会引动生年忌冲对宫。
    禄忌看物质面，权科看精神面。
- 第 28 节《飞星与大限流年》：
    解释顺序＝四化 → 自化 → 飞宫；飞宫要「时间逢值」才用，不可乱飞。
    对宫生年四化，禄权科为「照」，忌为「冲」。
- 第 35 节《格局与命理实践》：
    来因宫为四化派独有，是「人生的一条脉络主线」，如放风筝的线。
    化忌入六内宫主「得」，入六外宫主「失」。

四化分四类、三层加重：
    第一层 生年四化（果报）→ 第二层 命四化（心力）→ 第三层 宫干自化（变数）
"""

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

WUHU = {"甲": 2, "己": 2, "乙": 4, "庚": 4, "丙": 6, "辛": 6,
        "丁": 8, "壬": 8, "戊": 0, "癸": 0}

SIHUA = {
    "甲": ("廉贞", "破军", "武曲", "太阳"),
    "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"),
    "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"),
    "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"),
    "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"),
    "癸": ("破军", "巨门", "太阴", "贪狼"),
}

NEI = {"命宫", "财帛", "官禄", "田宅", "福德", "疾厄"}   # 六内宫（我）
WAI = {"兄弟", "夫妻", "子女", "迁移", "交友", "父母"}   # 六外宫（他）


def palace_gans(year_gan):
    """五虎遁：寅宫起年干对应天干，顺排十二宫。
    关键：步数须对 12 取模（地支一轮），不是对 10。"""
    yin = WUHU[year_gan]
    out = {}
    for z in ZHI:
        step = (ZHI.index(z) - ZHI.index("寅")) % 12
        out[z] = GAN[(yin + step) % 10]
    return out


def laiyin_gong(year_gan, gans):
    for i in range(12):
        z = ZHI[(ZHI.index("寅") + i) % 12]
        if gans[z] == year_gan:
            return z
    return None


def opp(z):
    return ZHI[(ZHI.index(z) + 6) % 12]


def build(chart):
    ygan = chart["year_ganzhi"][0]
    gans = palace_gans(ygan)
    star_palace, zname = {}, {}
    for z, p in chart["palaces"].items():
        if not p:
            continue
        zname[z] = p["name"]
        for s in p["stars"]:
            star_palace[s] = z
    ly = laiyin_gong(ygan, gans)

    info = {}
    for z, p in chart["palaces"].items():
        if not p:
            continue
        lu, quan, ke, ji = SIHUA[gans[z]]
        d = {"name": p["name"], "gan": gans[z], "fly": {}}
        for lb, st in zip(("禄", "权", "科", "忌"), (lu, quan, ke, ji)):
            t = star_palace.get(st)
            kind = "飞宫"
            if t == z:
                kind = "离心自化"
            elif t == opp(z):
                kind = "向心"
            d["fly"][lb] = {"star": st, "zhi": t, "palace": zname.get(t, "?"), "kind": kind}
        info[z] = d

    ysh = {}
    for lb, st in zip(("禄", "权", "科", "忌"), SIHUA[ygan]):
        t = star_palace.get(st)
        ysh[lb] = {"star": st, "zhi": t, "palace": zname.get(t, "?")}
    return info, ysh, gans, zname, ly


def report(chart, title=""):
    info, ysh, gans, zname, ly = build(chart)
    ygan = chart["year_ganzhi"][0]
    L = ["=" * 78, title,
         "生年 %s：禄%s 权%s 科%s 忌%s" % (chart["year_ganzhi"], *SIHUA[ygan]),
         "命宫 %s｜身宫 %s｜%s｜紫微在 %s" % (chart["ming_gong"], chart["shen_gong"],
                                     chart["wuxing_ju"], chart["ziwei"]), ""]

    # 来因宫
    gi = info[ly]
    L.append("【来因宫】%s（%s）— 人生脉络主线「此生为何而来」" % (zname[ly], ly))
    for lb in ("禄", "权", "科", "忌"):
        f = gi["fly"][lb]
        L.append("    %s %-3s → %-5s [%s]" % (lb, f["star"], f["palace"],
                                             "六内·我" if f["palace"] in NEI else "六外·他"))
    L.append("")

    # 生年四化
    L.append("【生年四化｜第一层·果报】")
    for lb in ("禄", "权", "科", "忌"):
        f = ysh[lb]
        note = ""
        if lb == "忌":
            note = "  ← 忌入%s主「%s」" % ("六内" if f["palace"] in NEI else "六外",
                                        "得" if f["palace"] in NEI else "失")
        L.append("    %s %-3s → %-5s(%s)%s" % (lb, f["star"], f["palace"], f["zhi"], note))
    L.append("")

    # 命四化（第二层）
    mi = info[chart["ming_gong"]]
    L.append("【命四化｜第二层·心力】命宫%s干" % mi["gan"])
    for lb in ("禄", "权", "科", "忌"):
        f = mi["fly"][lb]
        L.append("    %s %-3s → %-5s" % (lb, f["star"], f["palace"]))
    L.append("")

    # 十二宫飞化
    L.append("【十二宫宫干飞化｜第三层·自化为变数】")
    order = [chart["ming_gong"]] + [ZHI[(ZHI.index(chart["ming_gong"]) - i) % 12] for i in range(1, 12)]
    for z in order:
        d = info[z]
        L.append("  【%s】%s %s干" % (d["name"], z, d["gan"]))
        for lb in ("禄", "权", "科", "忌"):
            f = d["fly"][lb]
            tag = ""
            if f["kind"] == "离心自化":
                tag = "   ★离心自化%s：能量自我消散、得而复失" % lb
            elif f["kind"] == "向心":
                tag = "   ←向心%s（化入对宫）" % lb
            L.append("      %s %-3s → %-5s%s" % (lb, f["star"], f["palace"], tag))
    L.append("")

    # 重忌
    L.append("【重忌｜多个忌汇入同一宫 = 一生的「债」】")
    ji = {}
    for z, d in info.items():
        ji.setdefault(d["fly"]["忌"]["palace"], []).append("%s(%s干)" % (d["name"], d["gan"]))
    ji.setdefault(ysh["忌"]["palace"], []).append("★生年忌(%s)" % ysh["忌"]["star"])
    for g, src in sorted(ji.items(), key=lambda x: -len(x[1])):
        if len(src) >= 2:
            L.append("  ★ %-5s 收 %d 忌：%s" % (g, len(src), "、".join(src)))
    L.append("")

    # 自化清单
    L.append("【离心自化清单｜能量消散处】")
    for z, d in info.items():
        for lb in ("禄", "权", "科", "忌"):
            if d["fly"][lb]["kind"] == "离心自化":
                L.append("  %s宫 离心自化%s（%s）" % (d["name"], lb, d["fly"][lb]["star"]))
    L.append("")

    # 引破 / 引动
    L.append("【引破·引动（第27节）】")
    for lb in ("权", "科"):
        for z, d in info.items():
            if d["fly"][lb]["kind"] == "离心自化":
                L.append("  %s宫离心%s → 引破生年%s所在的【%s】" % (
                    d["name"], lb, lb, ysh[lb]["palace"]))
    for z, d in info.items():
        if d["fly"]["忌"]["kind"] == "离心自化":
            L.append("  %s宫离心忌 → 引动生年忌【%s】冲【%s】" % (
                d["name"], ysh["忌"]["palace"], zname.get(opp(ysh["忌"]["zhi"]), "?")))
    return "\n".join(L)


if __name__ == "__main__":
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("zp", "04_engine/ziwei/paipan.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    a = sys.argv[1:]
    if len(a) >= 6:
        c = m.paipan(int(a[0]), int(a[1]), int(a[2]), int(a[3]), int(a[4]), a[5])
        t = " ".join(a[:6])
    else:
        c = m.paipan(1992, 8, 14, 14, 15, "女")
        t = "1992-08-14 14:15 女 河源"
    print(report(c, "飞星盘（石岂彰体系）：" + t))


# ---------------------------------------------------------------
# 转忌（第27节）：生年忌必须转忌
# 「生年忌是一个人与生俱来的债、责任，转忌入何宫，
#   就等于把这个坏处转给了该宫位。」
# 「转忌不以化忌来论，要视为转输工具，
#   将生年忌的力量延伸到下一宫来用。」
# ---------------------------------------------------------------
def transtrop(chart, depth=3):
    """沿宫干连续飞忌，得到生年忌的转移链。"""
    ygan = chart["year_ganzhi"][0]
    gans = palace_gans(ygan)
    star_palace, zname = {}, {}
    for z, p in chart["palaces"].items():
        if not p:
            continue
        zname[z] = p["name"]
        for s in p["stars"]:
            star_palace[s] = z

    ji_star = SIHUA[ygan][3]
    cur_z = star_palace.get(ji_star)
    if cur_z is None:
        return []
    chain = [{
        "step": 0, "palace": zname[cur_z], "zhi": cur_z, "gan": gans[cur_z],
        "note": "生年【%s】化忌坐此 —— 此生的债" % ji_star,
    }]
    for i in range(depth):
        g = gans[cur_z]
        jst = SIHUA[g][3]
        t = star_palace.get(jst)
        if t is None:
            chain.append({"step": i + 1, "palace": "—", "zhi": None, "gan": g,
                          "note": "%s干化%s忌，星不在盘" % (g, jst)})
            break
        if t == cur_z:
            chain.append({"step": i + 1, "palace": zname[t], "zhi": t, "gan": g,
                          "note": "%s干化%s忌，自化于本宫 —— 债转不出去，留在原地" % (g, jst)})
            break
        if t == chain[0]["zhi"]:
            chain.append({"step": i + 1, "palace": zname[t], "zhi": t, "gan": g,
                          "note": "%s干化%s忌回到起点 —— **闭环：债在这几宫之间反复打转，"
                                  "不落在某一件事上，落不出去**" % (g, jst)})
            break
        chain.append({"step": i + 1, "palace": zname[t], "zhi": t, "gan": g,
                      "note": "%s干化%s忌入此 —— 债转给这一宫" % (g, jst)})
        cur_z = t
    return chain


SIX_YANG = ("命宫", "夫妻", "财帛", "迁移", "官禄", "福德")
SIX_YIN = ("兄弟", "子女", "疾厄", "交友", "田宅", "父母")
NEI = ("命宫", "财帛", "官禄", "田宅", "福德", "疾厄")


def yinyang_note(from_palace, to_palace):
    """阳宫化忌入阳宫、阴宫入阴宫为轻；阴阳互入为不吉。"""
    def yy(p):
        if p in SIX_YANG:
            return "阳"
        if p in SIX_YIN:
            return "阴"
        return "?"
    a, b = yy(from_palace), yy(to_palace)
    if a == "?" or b == "?":
        return ""
    return "（%s→%s，%s）" % (a, b, "同阴阳，较轻" if a == b else "阴阳互入，不吉")


def sanhe_note(from_palace, to_palace):
    """我宫为体、他宫为用。忌入对方宫可长久相处，但不宜钱财往来。"""
    if from_palace in NEI and to_palace not in NEI:
        return "（我宫→他宫：可长久相处，忌钱财往来，一涉钱即引忌）"
    if from_palace not in NEI and to_palace in NEI:
        return "（他宫→我宫：对方的气进我身）"
    return ""
