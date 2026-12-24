# -*- coding: utf-8 -*-
"""奇门锁单宫 · 分析器（于城道体系）

**独立体系，不与星斗风水混用。**（用户 2026-10-25 明确：两套不是同一体系）
本模块只依赖奇门排盘 `qimen.paipan`，不引用星斗四十九宫的任何东西。

依据：00_raw/机器人用/于城道笔记/课件/ 第24课《奇门遁甲锁单宫三层高级布局秘法财运的预测》
      页图 08_samples/于城道_页图/k24_p01..p07.png
      盘点 docs/13-于城道锁单宫笔记盘点.md

**只实现资料里写明的东西，未讲清的一律标 pending。**

已实现（第24课 p2、p3、p4、p6 有明确交代）：
    三要素      年命（运气）／戊（近期财运）／生门（长期财运）
    五行生克    宫五行 vs 干五行（我生／生我／克出／受克／比和）
    地利        宫状态（空亡、驿马）
    人和        干在该宫的十二长生、入墓
    吉凶        星／门／神（资料只给了零星取象，此处只罗列不判定）
    格局        戊+壬或癸→失财不大；戊+辛或庚→失财大（p4 总结原文）

未实现（资料未讲清，不得臆造）：
    翻宫／引干   第24课两条案例都提到「看地盘干的翻宫」「引干落宫」，
                 但只给结论（壬→震3宫、乙→离9宫），没给推法，两次结论互相矛盾。
                 → 标 pending，应查 12–15 课复盘笔记。
    吉凶判定     星/门/神的吉凶属性，第24课只举了天蓬失财、死门为神佛、腾蛇为假，
                 无完整表。→ 只列不判。
    三层布局     「三层高级布局秘法」的"三层"具体是什么，笔记未写。
"""

from __future__ import annotations

import qimen.paipan as Q

# ── 九宫基本属性（后天八卦，上南下北、左东右西）──
GONG_NAME = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
GONG_DIR = {1: "正北", 2: "西南", 3: "正东", 4: "东南", 5: "中", 6: "西北", 7: "正西", 8: "东北", 9: "正南"}
GONG_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}

# 一宫三山（奇门每宫 45°，每山 15°）。中宫无山。
GONG_SHAN = {
    1: ("壬", "子", "癸"), 8: ("丑", "艮", "寅"), 3: ("甲", "卯", "乙"),
    4: ("辰", "巽", "巳"), 9: ("丙", "午", "丁"), 2: ("未", "坤", "申"),
    7: ("庚", "酉", "辛"), 6: ("戌", "乾", "亥"),
}

ZHI = "子丑寅卯辰巳午未申酉戌亥"

# ── 十二长生 ──────────────────────────────
# 阳干顺行、阴干逆行；且阴阳**起长生位不同**（阴干不是阳干起点逆行）
#   阳：木亥、火寅、土寅、金巳、水申
#   阴：木午、火酉、土酉、金子、水卯
_CHANGSHENG_ORDER = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
_YANG_START = {"木": "亥", "火": "寅", "土": "寅", "金": "巳", "水": "申"}
_YIN_START = {"木": "午", "火": "酉", "土": "酉", "金": "子", "水": "卯"}
GAN_WX = dict(zip("甲乙丙丁戊己庚辛壬癸", "木木火火土土金金水水"))
YANG_GAN = set("甲丙戊庚壬")


def changsheng(gan: str, zhi: str) -> str:
    """干在某支的十二长生状态。

    校验：甲亥长生／甲卯帝旺／甲未墓；乙午长生／乙亥死；
          丙戊寅长生；庚巳长生；辛子长生；癸卯长生；丁酉长生。
    """
    wx = GAN_WX[gan]
    z = ZHI.index(zhi)
    if gan in YANG_GAN:
        step = (z - ZHI.index(_YANG_START[wx])) % 12
    else:
        step = (ZHI.index(_YIN_START[wx]) - z) % 12
    return _CHANGSHENG_ORDER[step]


def shan_of_gong(gong: int) -> tuple[str, ...]:
    if gong == 5:
        return ()
    if gong not in GONG_SHAN:
        raise ValueError("宫号须 1–9：%s" % gong)
    return GONG_SHAN[gong]


# ── 三要素定位 ────────────────────────────
def year_gan_of(birth_year: int) -> str:
    """出生年 → 年干（锁单宫的"年命"用年干，第24课五条案例均为年干）。

    校验：1976→丙辰→丙；1978→戊午→戊；1983→癸亥→癸；1988→戊辰→戊；1971→辛亥→辛。
    """
    return "甲乙丙丁戊己庚辛壬癸"[(birth_year - 4) % 10]


def _cell(chart: dict, gong: int) -> dict:
    p = chart["palaces"][gong]
    return {"gong": gong, "name": p["name"], "dir": p["dir"],
            "earth": p.get("earth"), "sky": p.get("sky_gan"),
            "star": p.get("star"), "door": p.get("door"), "god": p.get("god"),
            "kong": p.get("kong"), "ma": p.get("ma")}


def locate(chart: dict, birth_year: int) -> dict:
    """三要素落宫。"""
    yg = year_gan_of(birth_year)
    out = {"年干": yg, "年命宫": None, "戊宫": None, "生门宫": None, "戊来源": None}

    g = chart["gong_of_gan"].get(yg)
    if g == 5:                               # 中五宫寄坤二
        g = 2
    if g:
        out["年命宫"] = _cell(chart, g)

    # 戊：天盘优先，天盘无则取地盘
    for g2, p in chart["palaces"].items():
        if p.get("sky_gan") == "戊":
            out["戊宫"] = _cell(chart, int(g2)); out["戊来源"] = "天盘"; break
    if not out["戊宫"]:
        for g2, p in chart["palaces"].items():
            if p.get("earth") == "戊":
                out["戊宫"] = _cell(chart, int(g2)); out["戊来源"] = "地盘"; break

    for g2, p in chart["palaces"].items():
        if p.get("door") == "生门":
            out["生门宫"] = _cell(chart, int(g2)); break
    return out


# ── 八步中的可机械化部分 ──────────────────
def _sheng(a: str, b: str) -> bool:
    o = "木火土金水"
    return o[(o.index(a) + 1) % 5] == b


def _ke(a: str, b: str) -> bool:
    o = "木火土金水"
    return o[(o.index(a) + 2) % 5] == b


def step_relations(cell: dict) -> list[str]:
    """②五行生克 ＋ ④人和（十二长生/入墓）。"""
    if not cell:
        return []
    lines = []
    gw = GONG_WX[cell["gong"]]
    for label, gan in (("天盘", cell.get("sky")), ("地盘", cell.get("earth"))):
        if not gan:
            continue
        w = GAN_WX[gan]
        if w == gw:
            lines.append("%s%s(%s) 在本宫(%s) 比和" % (label, gan, w, gw))
        elif _ke(w, gw):
            lines.append("%s%s(%s) 克本宫(%s)：克出，费力" % (label, gan, w, gw))
        elif _ke(gw, w):
            lines.append("%s%s(%s) 被本宫(%s) 克：受制，不利" % (label, gan, w, gw))
        elif _sheng(w, gw):
            lines.append("%s%s(%s) 生本宫(%s)：我生，付出多收获少" % (label, gan, w, gw))
        else:
            lines.append("%s%s(%s) 受本宫(%s) 生：得助" % (label, gan, w, gw))

    zhis = [s for s in shan_of_gong(cell["gong"]) if s in ZHI]
    if zhis and cell.get("sky"):
        parts = ["%s支「%s」" % (z, changsheng(cell["sky"], z)) for z in zhis]
        hit = any("墓" in p for p in parts)
        lines.append("天盘%s十二长生：%s%s"
                     % (cell["sky"], "；".join(parts), "　★入墓" if hit else ""))
    return lines


# p4 原文总结
GEJU = {"戊壬": ("失财不大", "戊+壬或癸，失财不大"),
        "戊癸": ("失财不大", "戊+壬或癸，失财不大"),
        "戊辛": ("失财大", "戊+辛或庚，失财大"),
        "戊庚": ("失财大", "戊+辛或庚，失财大")}


def step_geju(cell: dict) -> str | None:
    """⑥生克：只看 p4 明确总结的四个组合。"""
    if not cell or not cell.get("sky") or not cell.get("earth"):
        return None
    key = cell["sky"] + cell["earth"]
    if key in GEJU:
        return "天盘%s+地盘%s → %s（%s）" % (cell["sky"], cell["earth"], GEJU[key][0], GEJU[key][1])
    return None


# ── 总分析 ────────────────────────────────
def analyze(y, mo, d, h, mi, birth_year: int, label: str = "") -> dict:
    chart = Q.paipan(y, mo, d, h, mi, label)
    loc = locate(chart, birth_year)
    res = {
        "起局": {"时间": "%04d-%02d-%02d %02d:%02d" % (y, mo, d, h, mi),
                 "四柱": chart["sizhu"], "局": chart["ju_text"],
                 "值符": chart["zhifu"], "值使": chart["zhishi"]},
        "年命": loc["年干"] + "（%d 年生）" % birth_year,
        "三要素": {},
    }
    for k in ("年命宫", "戊宫", "生门宫"):
        cell = loc[k]
        if not cell:
            res["三要素"][k] = {"状态": "盘上未找到"}
            continue
        res["三要素"][k] = {
            "落宫": "%d%s宫（%s）" % (cell["gong"], cell["name"], cell["dir"]),
            "所辖三山": "".join(shan_of_gong(cell["gong"])),
            "星门神": "%s / %s / %s" % (cell["star"] or "—", cell["door"] or "—", cell["god"] or "—"),
            "天盘/地盘": "%s / %s" % (cell["sky"] or "—", cell["earth"] or "—"),
            "空亡": cell["kong"], "驿马": cell["ma"],
            "生克与长生": step_relations(cell),
            "格局": step_geju(cell),
        }
    res["pending"] = ["翻宫／引干（资料只给结论，未给推法）",
                      "星门神吉凶判定（无完整属性表）",
                      "三层布局之「三层」（笔记未写）"]
    return res


def render(res: dict) -> str:
    L = []
    q = res["起局"]
    L.append("【起局】%s　%s　%s" % (q["时间"], q["局"],
                                   "／".join(q["四柱"][k] for k in ("年", "月", "日", "时"))))
    L.append("　　　　值符%s　值使%s　年命%s" % (q["值符"], q["值使"], res["年命"]))
    L.append("")
    for k in ("年命宫", "戊宫", "生门宫"):
        v = res["三要素"][k]
        L.append("── %s ──" % k)
        if "状态" in v:
            L.append("  " + v["状态"]); L.append(""); continue
        L.append("  落宫：%s　辖%s" % (v["落宫"], v["所辖三山"]))
        L.append("  星门神：%s　　天盘/地盘：%s" % (v["星门神"], v["天盘/地盘"]))
        flags = [x for x, f in (("空亡", v["空亡"]), ("驿马", v["驿马"])) if f]
        if flags:
            L.append("  标记：" + "、".join(flags))
        for s in v["生克与长生"]:
            L.append("  · " + s)
        if v["格局"]:
            L.append("  ★ " + v["格局"])
        L.append("")
    L.append("未实现：")
    for p in res["pending"]:
        L.append("  · " + p)
    return "\n".join(L)


if __name__ == "__main__":
    print(render(analyze(2000, 1, 1, 10, 0, 1978)))
