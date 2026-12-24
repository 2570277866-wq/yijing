# -*- coding: utf-8 -*-
"""八宅排盘引擎。

规则来源
--------
本项目资料《八宅明镜》（文字版，51 页）。原文 p13–15：

    「以坤宫生人主之，游年起坤『天延绝生祸五六』按诀推之已定吉凶」
    「又如……是调坎宫生人主之游年起坎『五天生延绝祸六』是也」
    坤 天 延 絕 生 禍 五 六 —— 兑 乾 坎 艮 震 巽 离
    乾 六 天 五 禍 絕 延 生 —— 坎 艮 震 巽 离 坤 兑

由此可确定排布规则：**以本卦为伏位，其余七卦按后天八卦顺时针
（坎→艮→震→巽→离→坤→兑→乾）依次对应七字星序。**

两种起卦方式
------------
1. 命卦起（以年命定伏位）——原文 p18：
   「现代建筑都是高楼大厦，很多都为不规则建筑，定坐向很难。
     所以用年命定伏位，推出其余七位，选出可用的卧室较为合理。
     那么入门，床头，灶位为阳宅中三要素」
   这条对没有图纸、只知生日的场景最实用。

2. 宅卦起（以坐山定伏位）——需现场罗盘量测坐向。

八星吉凶
--------
吉：伏位、生气、延年、天医
凶：绝命、五鬼、六煞、祸害
"""
GUA = ["乾", "坎", "艮", "震", "巽", "离", "坤", "兑"]

# 后天八卦顺时针序（洛书方位：坎北、艮东北、震东、巽东南、离南、坤西南、兑西、乾西北）
CLOCKWISE = ["坎", "艮", "震", "巽", "离", "坤", "兑", "乾"]

# 八卦数（洛书）：1坎 2坤 3震 4巽 6乾 7兑 8艮 9离
GUA_NUM = {"坎": 1, "坤": 2, "震": 3, "巽": 4, "乾": 6, "兑": 7, "艮": 8, "离": 9}
NUM_GUA = {v: k for k, v in GUA_NUM.items()}
NUM_GUA[5] = None  # 五黄寄宫，男寄坤、女寄艮

# 大游年歌：本卦 → 七字星序（伏位不计）
# 原文已核对：乾、坎、艮、巽、坤 五卦；震、离、兑 依通行歌诀，待后续与资料复核
YOU_NIAN = {
    "乾": "六天五祸绝延生",
    "坎": "五天生延绝祸六",
    "艮": "六绝祸生延天五",
    "震": "延生祸绝五天六",
    "巽": "天五六祸生绝延",
    "离": "六五绝延祸生天",
    "坤": "天延绝生祸五六",
    "兑": "生祸延绝六五天",
}

STAR_NAME = {
    "伏": "伏位", "生": "生气", "延": "延年", "天": "天医",
    "绝": "绝命", "五": "五鬼", "六": "六煞", "祸": "祸害",
}

# 九星对应（生气贪狼木、天医巨门土、延年武曲金、伏位辅弼木、
# 绝命破军金、五鬼廉贞火、六煞文曲水、祸害禄存土）
STAR_NINE = {
    "伏位": ("辅弼", "木"), "生气": ("贪狼", "木"), "延年": ("武曲", "金"),
    "天医": ("巨门", "土"), "绝命": ("破军", "金"), "五鬼": ("廉贞", "火"),
    "六煞": ("文曲", "水"), "祸害": ("禄存", "土"),
}

# 吉凶分级（用于调理建议的优先级）
LUCK = {
    "生气": ("大吉", 1, "旺丁旺财，宜作主卧、书房、大门"),
    "天医": ("吉", 2, "主健康，宜作卧室、老人房"),
    "延年": ("吉", 2, "主和合长寿，宜作卧室、客厅"),
    "伏位": ("平吉", 3, "主平稳，宜作卧室、静室"),
    "祸害": ("小凶", 4, "主口舌，宜作储物、卫浴"),
    "六煞": ("凶", 5, "主桃花是非，宜作卫浴、储物"),
    "五鬼": ("大凶", 6, "主官非疾病，忌卧室，宜卫浴、储物"),
    "绝命": ("大凶", 6, "主损丁破财，忌卧室与大门，宜卫浴、储物"),
}

# 后天八卦方位（用于把卦名转成空间方位）
GUA_DIRECTION = {
    "坎": "正北", "艮": "东北", "震": "正东", "巽": "东南",
    "离": "正南", "坤": "西南", "兑": "正西", "乾": "西北",
}


def _digit_root(n):
    """数字归约到一位数（如 1984 → 22 → 4）。"""
    while n > 9:
        n = sum(int(c) for c in str(n))
    return n


def ming_gua(year, gender):
    """年命卦。

    男：11 - 数字归约(年)   ，得 5 寄坤
    女：4  + 数字归约(年)   ，得 5 寄艮
    结果超 9 减 9，得 0 作 9。
    """
    root = _digit_root(year)
    if gender == "男":
        value = 11 - root
    else:
        value = 4 + root

    while value > 9:
        value -= 9
    while value <= 0:
        value += 9

    if value == 5:
        gua = "坤" if gender == "男" else "艮"
    else:
        gua = NUM_GUA[value]

    return {
        "gua": gua,
        "num": GUA_NUM[gua],
        "group": east_west_group(gua),
        "direction": GUA_DIRECTION[gua],
    }


def east_west_group(gua):
    """东西四宅：坎离震巽为东四，乾坤艮兑为西四。"""
    return "东四" if gua in ("坎", "离", "震", "巽") else "西四"


def younian_stars(ben_gua):
    """以本卦为伏位，按后天八卦顺时针布八星。

    返回 {方位卦: 星名}。
    """
    if ben_gua not in YOU_NIAN:
        raise ValueError("无效卦名: %s" % ben_gua)

    sequence = YOU_NIAN[ben_gua]
    start = CLOCKWISE.index(ben_gua)
    result = {ben_gua: "伏位"}

    for i, key in enumerate(sequence, start=1):
        position = CLOCKWISE[(start + i) % 8]
        result[position] = STAR_NAME[key]

    return result


def analyze(ben_gua, base="命卦"):
    """出一张八宅吉凶表。"""
    stars = younian_stars(ben_gua)
    rows = []
    for gua in CLOCKWISE:
        star = stars[gua]
        luck, priority, advice = LUCK[star]
        rows.append({
            "gua": gua,
            "direction": GUA_DIRECTION[gua],
            "star": star,
            "nine_star": STAR_NINE[star][0],
            "element": STAR_NINE[star][1],
            "luck": luck,
            "priority": priority,
            "advice": advice,
            "same_group": east_west_group(gua) == east_west_group(ben_gua),
        })

    rows.sort(key=lambda r: r["priority"])
    return {
        "base": base,
        "ben_gua": ben_gua,
        "ben_direction": GUA_DIRECTION[ben_gua],
        "group": east_west_group(ben_gua),
        "rows": rows,
    }


def zaoxiang_to_gua(zuoxiang_degree):
    """坐向度数 → 坐山卦。

    八宅用后天八卦，每卦 45°。坐山取该度数所在卦。
    注意：八宅以「坐」定卦（坐北朝南为坎宅），不是以朝向。
    """
    # 后天八卦各卦中心度数（正北 0°，顺时针）
    centers = [
        (337.5, 22.5, "坎"),   # 正北
        (22.5, 67.5, "艮"),    # 东北
        (67.5, 112.5, "震"),   # 正东
        (112.5, 157.5, "巽"),  # 东南
        (157.5, 202.5, "离"),  # 正南
        (202.5, 247.5, "坤"),  # 西南
        (247.5, 292.5, "兑"),  # 正西
        (292.5, 337.5, "乾"),  # 西北
    ]
    degree = zuoxiang_degree % 360
    for low, high, gua in centers:
        if low <= degree < high:
            return gua
    return "坎"


def render(report, title=""):
    """文本渲染。"""
    lines = []
    if title:
        lines.append(title)
    lines.append("%s起卦：本命/本宅属【%s】卦（%s），%s命/宅" % (
        report["base"], report["ben_gua"], report["ben_direction"], report["group"]))
    lines.append("-" * 62)
    lines.append("%-4s %-6s %-6s %-4s %-6s %s" % ("方位", "卦", "星", "吉凶", "九星", "建议"))
    for row in report["rows"]:
        mark = "" if row["same_group"] else " *"
        lines.append("%-4s %-6s %-6s %-4s %-6s %s%s" % (
            row["direction"], row["gua"], row["star"], row["luck"],
            row["nine_star"], row["advice"], mark))
    lines.append("-" * 62)
    lines.append("* 表示与本命不同组（东四/西四相混），吉凶会打折扣")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 3:
        year, gender = int(sys.argv[1]), sys.argv[2]
        info = ming_gua(year, gender)
        print(render(analyze(info["gua"], base="命卦"),
                     "八宅 · %d 年生%s命" % (year, gender)))
    else:
        info = ming_gua(1984, "男")
        print(render(analyze(info["gua"], base="命卦"), "八宅 · 1984 年生男命"))
