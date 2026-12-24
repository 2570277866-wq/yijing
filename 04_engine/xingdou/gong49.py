# -*- coding: utf-8 -*-
"""星斗风水 · 四十九宫分野引擎

唯一依据：万和先生《星斗风水课程通关秘籍（一）》8 页（PDF 图片页，已逐页目视复原）。
出处页码见 08_samples/星斗风水_四十九宫复原.md。

四十九宫的来历（p3–p4 原文链）：
    河图五十五数 + 洛书四十五数 = 一百数
    其中阳数五十、阴数五十，阴阳和合（孤阴不生，独阳不长）
    → 大道之数五十，其用四十有九，而人遁其一（《周易·系辞上》）
    → 7 × 7 = 49 宫

49 宫 = 外围二十四宫 + 四隅十六兼宫 + 中天十字线九宫（p5 原文）

坐标约定（与 p5 图一致，上南下北、左东右西，同传统地图）：
    row 1 → 7：南 → 北
    col 1 → 7：东 → 西

本模块只做几何与定位，不含吉凶判断。
断语在 02_rules/fengshui/四十九宫断语.yaml，由调用方自行取用。
"""

from __future__ import annotations

# 二十四山，按 p5 图的顺时针次序，起于巽（东南角）
# 与罗盘二十四山顺时针次序完全一致：巽巳丙午丁未坤申庚酉辛戌乾亥壬子癸丑艮寅甲卯乙辰
MOUNTAIN24 = [
    "巽", "巳", "丙", "午", "丁", "未", "坤",
    "申", "庚", "酉", "辛", "戌",
    "乾", "亥", "壬", "子", "癸", "丑", "艮",
    "寅", "甲", "卯", "乙", "辰",
]

# 外圈 24 格坐标，顺时针从 (1,1) 巽 起，走一圈回到 (2,1) 辰
RING_POS = [
    (1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7),
    (2, 7), (3, 7), (4, 7), (5, 7), (6, 7),
    (7, 7), (7, 6), (7, 5), (7, 4), (7, 3), (7, 2), (7, 1),
    (6, 1), (5, 1), (4, 1), (3, 1), (2, 1),
]

# 中天十字线九宫：(中心行 5 格) + (中心列 4 格，不含中心)
CENTER_POS = [
    (2, 4), (3, 4),
    (4, 2), (4, 3), (4, 4), (4, 5), (4, 6),
    (5, 4), (6, 4),
]

# 四隅十六兼宫：四个角各 2×2，贴着四个维卦（巽/坤/乾/艮）
JIAN_POS = [
    # 东南角，贴巽
    (2, 2), (2, 3), (3, 2), (3, 3),
    # 西南角，贴坤
    (2, 5), (2, 6), (3, 5), (3, 6),
    # 西北角，贴乾
    (5, 5), (5, 6), (6, 5), (6, 6),
    # 东北角，贴艮
    (5, 2), (5, 3), (6, 2), (6, 3),
]

# 十二地支六冲（用于「择相冲之日清理某宫」，见操作法第五节）
ZHI_CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑",
             "寅": "申", "申": "寅", "卯": "酉", "酉": "卯",
             "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}

KIND_RING = "外围二十四宫"
KIND_CENTER = "中天十字线九宫"
KIND_JIAN = "四隅十六兼宫"

# 四维（维卦），兼宫的归属依据
WEI = {"巽": (1, 1), "坤": (1, 7), "乾": (7, 7), "艮": (7, 1)}

# 四维所辖的地支：顺时针次序中紧邻其后的那一支（戌乾亥 / 未坤申 / 辰巽巳 / 丑艮寅）
# 仅「乾→亥」有秘籍实例佐证（乾宫择巳日＝巳亥冲）；坤申、巽巳、艮寅为同构推算，未验证。
WEI_ZHI = {"乾": "亥", "坤": "申", "巽": "巳", "艮": "寅"}
WEI_ZHI_VERIFIED = {"乾"}


def _center_name(r: int, c: int) -> tuple[str, str]:
    """中天九宫的中性编号 + 位置说明。资料未给宫名，此处不臆造。"""
    if (r, c) == (4, 4):
        return "中天·中", "正中一格，七等分后第4行第4列"
    if c == 4 and r < 4:
        tag, near = "南%d" % (r - 1), "贴午宫（南墙内侧）"
    elif c == 4 and r > 4:
        tag, near = "北%d" % (r - 4), "贴子宫（北墙内侧）"
    elif r == 4 and c < 4:
        tag, near = "东%d" % (c - 1), "贴卯宫（东墙内侧）"
    elif r == 4 and c > 4:
        tag, near = "西%d" % (7 - c), "贴酉宫（西墙内侧）"
    else:
        tag, near = "未知", ""
    return "中天·" + tag, near + "；宫名与断语待补"


def _jian_groups() -> dict[str, list[tuple[int, int]]]:
    """把 16 个兼宫按最近的维卦分成四组，组内由近及远编号 1–4。"""
    groups: dict[str, list[tuple[int, int]]] = {}
    for (r, c) in JIAN_POS:
        best, bestd = None, 99
        for w, (wr, wc) in WEI.items():
            d = max(abs(r - wr), abs(c - wc))
            if d < bestd:
                best, bestd = w, d
        groups.setdefault(best, []).append((r, c))
    for w in groups:
        wr, wc = WEI[w]
        groups[w].sort(key=lambda rc: (max(abs(rc[0] - wr), abs(rc[1] - wc)),
                                       rc[0], rc[1]))
    return groups


JIAN_GROUPS = _jian_groups()


def _jian_name(r: int, c: int) -> tuple[str, str]:
    """兼宫：按最近的维卦归属，组内由近及远编号 1–4。"""
    for w, lst in JIAN_GROUPS.items():
        if (r, c) in lst:
            return "%s兼%d" % (w, lst.index((r, c)) + 1), "四隅十六兼宫之一（贴%s），兼向细则待补" % w
    raise ValueError("兼宫坐标异常：%s,%s" % (r, c))


def palace(r: int, c: int) -> dict:
    """取单宫信息。r 1..7 由南向北，c 1..7 由东向西。"""
    if not (1 <= r <= 7 and 1 <= c <= 7):
        raise ValueError("坐标越界：row/col 必须 1..7，收到 %s,%s" % (r, c))
    if (r, c) in RING_POS:
        name = MOUNTAIN24[RING_POS.index((r, c))]
        return {"row": r, "col": c, "kind": KIND_RING, "name": name,
                "label": name + "宫", "note": "二十四山之一（正向）",
                "has_zhi": name in ZHI_CHONG}
    if (r, c) in CENTER_POS:
        name, note = _center_name(r, c)
        return {"row": r, "col": c, "kind": KIND_CENTER, "name": name,
                "label": name, "note": note, "has_zhi": False}
    name, note = _jian_name(r, c)
    return {"row": r, "col": c, "kind": KIND_JIAN, "name": name,
            "label": name, "note": note, "has_zhi": False}


def grid() -> list[list[dict]]:
    """7×7 全盘，grid[r-1][c-1]，共 49 宫。"""
    return [[palace(r, c) for c in range(1, 8)] for r in range(1, 8)]


def flat() -> list[dict]:
    return [p for row in grid() for p in row]


def counts() -> dict:
    out = {KIND_RING: 0, KIND_CENTER: 0, KIND_JIAN: 0}
    for p in flat():
        out[p["kind"]] += 1
    out["合计"] = sum(out.values())
    return out


def rect(r: int, c: int, width: float, depth: float) -> dict:
    """宫位在平面上的范围。

    width：东西向总宽（含补方后的长方形），depth：南北向总深。
    x 自东墙往西计，y 自南墙往北计，原点在南-东墙角。
    """
    cw, cd = width / 7.0, depth / 7.0
    x0, x1 = (c - 1) * cw, c * cw
    y0, y1 = (r - 1) * cd, r * cd
    return {"row": r, "col": c,
            "x0": round(x0, 3), "x1": round(x1, 3),
            "y0": round(y0, 3), "y1": round(y1, 3),
            "area": round(cw * cd, 3),
            "label": palace(r, c)["label"]}


def locate(x: float, y: float, width: float, depth: float) -> dict:
    """物件坐标 → 宫。x 自东墙往西，y 自南墙往北，单位与 width/depth 一致。"""
    if not (0 <= x <= width and 0 <= y <= depth):
        raise ValueError("坐标超出长方形范围：x∈[0,%s]、y∈[0,%s]，收到 %s,%s"
                         % (width, depth, x, y))
    c = min(7, int(x / (width / 7.0)) + 1)
    r = min(7, int(y / (depth / 7.0)) + 1)
    p = palace(r, c)
    p["pos"] = (x, y)
    return p


def span(x0: float, y0: float, x1: float, y1: float,
         width: float, depth: float) -> dict:
    """物件占地矩形 → 涉及的宫，并标出是否压在两宫交界上。

    星斗风水「移星换斗」的关键就是看物件落在哪个宫、
    以及是否骑在交界（秘籍 p7 例：假山喷泉所在宫位 卯—甲）。
    """
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    cx0 = min(7, int(x0 / (width / 7.0)) + 1)
    cx1 = min(7, int(x1 / (width / 7.0)) + 1)
    ry0 = min(7, int(y0 / (depth / 7.0)) + 1)
    ry1 = min(7, int(y1 / (depth / 7.0)) + 1)
    hit = []
    for r in range(ry0, ry1 + 1):
        for c in range(cx0, cx1 + 1):
            hit.append(palace(r, c))
    return {
        "palaces": hit,
        "on_boundary": len(hit) > 1,
        "primary": hit[0] if hit else None,
        "note": "跨 %d 宫，压交界" % len(hit) if len(hit) > 1 else "单宫内",
    }


def clash_day(mountain: str) -> dict | None:
    """「择相冲之日清理某宫」。

    十二地支山直接取六冲；四维按 WEI_ZHI 取其辖支再取冲；
    八天干山（甲乙丙丁庚辛壬癸）无支可冲，返回 None。

    依据（秘籍 p8 两条实例）：
        未宫（黄泉位）→ 择丑日清理   （丑未冲）        ← 地支山，已验证
        乾宫（乾坤扭转位）→ 择巳日清理（巳亥冲，乾辖亥） ← 四维，仅此一例
    坤/巽/艮为同构推算，未经实例验证；天干山如何处理，资料未给。
    """
    zhi, basis, verified = None, "", False
    if mountain in ZHI_CHONG:
        zhi, basis, verified = mountain, "%s为地支山" % mountain, True
    elif mountain in WEI_ZHI:
        zhi = WEI_ZHI[mountain]
        basis = "四维%s辖%s" % (mountain, zhi)
        verified = mountain in WEI_ZHI_VERIFIED
    if zhi is None:
        return None
    return {"宫": mountain + "宫", "取支": zhi, "清理日支": ZHI_CHONG[zhi],
            "依据": "%s，%s%s相冲" % (basis, zhi, ZHI_CHONG[zhi]),
            "已验证": verified}


def render_text() -> str:
    """文本版全盘（上南下北、左东右西）。"""
    lines = []
    lines.append("　　　　　　　南")
    for row in grid():
        cells = []
        for p in row:
            cells.append(p["label"].replace("中天·", "中").replace("兼·距", "兼")[:4])
        lines.append("　".join("%-4s" % x for x in cells))
    lines.append("　　　　　　　北")
    lines.append("（左东右西）")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render_text())
    print()
    for k, v in counts().items():
        print("%s：%d" % (k, v))
