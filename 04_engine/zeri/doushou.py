# -*- coding: utf-8 -*-
"""
斗首择日引擎（元辰斗首择日法 · 周锦伦）

规则来源：03_index/门派精华知识库.md「斗首择吉」
         + 02_rules/zeri/山向_斗首五行.yaml（结构化表）
注意：斗首原文 PDF 尚未 OCR，本引擎依知识库提炼实现，无法逐条核对原文。

核心：
  山头五行（体） vs 四柱天干化气五行（客）→ 论生克 → 五星
  五星：元辰(比和·大吉) 武财(我克·大吉) 廉子(我生·次吉)
        贪狼(生我·凶) 破军(克我·大凶)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

GAN_WUXING = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}

# 山头五行（斗首，不用正五行）
SHAN_WUXING = {
    "壬": "土", "子": "土", "巽": "土", "巳": "土", "辛": "土", "戌": "土",
    "癸": "火", "丑": "火", "丙": "火", "午": "火", "乾": "火", "亥": "火",
    "艮": "木", "寅": "木", "丁": "木", "未": "木",
    "甲": "水", "卯": "水", "坤": "水", "申": "水",
    "乙": "金", "辰": "金", "庚": "金", "酉": "金",
}

# 天干化气五行
HUAQI = {"甲": "土", "己": "土", "乙": "金", "庚": "金",
         "丙": "水", "辛": "水", "丁": "木", "壬": "木",
         "戊": "火", "癸": "火"}

# 生克关系
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}  # 我生
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}      # 我克
# 生我、克我
BEI_SHENG = {v: k for k, v in SHENG.items()}   # 生我
BEI_KE = {v: k for k, v in KE.items()}         # 克我

# 五星（山头=我，化气=客）
XING = {
    "元辰": {"rel": "比和", "jixiong": "大吉"},
    "武财": {"rel": "我克（克出）", "jixiong": "大吉"},
    "廉子": {"rel": "我生（生出）", "jixiong": "次吉"},
    "贪狼": {"rel": "生我（生入）", "jixiong": "凶"},
    "破军": {"rel": "克我（克入）", "jixiong": "大凶"},
}


def five_star(shan_wx, huaqi_wx):
    """山头五行 + 日课化气五行 → 五星名。"""
    if huaqi_wx == shan_wx:
        return "元辰"
    if KE[shan_wx] == huaqi_wx:
        return "武财"
    if SHENG[shan_wx] == huaqi_wx:
        return "廉子"
    if BEI_SHENG[shan_wx] == huaqi_wx:
        return "贪狼"
    if BEI_KE[shan_wx] == huaqi_wx:
        return "破军"
    return "?"


# 番化诀
FANHUA = {"元辰": "元辰", "武财": "贪狼", "贪狼": "破军", "破军": "廉子", "廉子": "武财"}

# 六相 / 六替
LIUXIANG = {"长生", "冠带", "临官", "帝旺", "胎", "养"}
LIUTI = {"病", "死", "墓", "绝"}

# 十二长生（按五行，阳干顺/阴干逆的简化：用正五行十二长生）
# 为简化，直接给各五行"长生"起点地支，再按顺序推
CHANGSHENG_START = {
    "木": ("亥", 1), "火": ("寅", 1), "土": ("寅", 1),
    "金": ("巳", 1), "水": ("申", 1),
}
ZHI_ORDER = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
CHANGSHENG_STEPS = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]


def changsheng(wx, zhi):
    """五行在某地支的十二长生状态（阳干顺行，简化版）。"""
    start, _ = CHANGSHENG_START[wx]
    i0 = ZHI_ORDER.index(start)
    i = ZHI_ORDER.index(zhi)
    idx = (i - i0) % 12
    return CHANGSHENG_STEPS[idx]


def analyze_day(shan_zi, day_ganzhi, day_gan_list=None):
    """对某日（以日干为主）算斗首五星。

    斗首择日以「日课四柱天干化气」论，主判用**日干**（也可看年月时）。
    """
    shan_wx = SHAN_WUXING[shan_zi]
    if day_gan_list is None:
        day_gan_list = [day_ganzhi[0]]  # 取日干
    results = []
    for g in day_gan_list:
        hw = HUAQI[g]
        star = five_star(shan_wx, hw)
        results.append({"gan": g, "huaqi": hw, "star": star,
                        "jixiong": XING[star]["jixiong"]})
    return results


if __name__ == "__main__":
    print("山头子 =", SHAN_WUXING["子"])
    for gz in ["甲子", "乙丑", "丙寅", "丁卯", "戊辰"]:
        r = analyze_day("子", gz)
        print(gz, "→ 日干 %s 化气 %s → %s（%s）" % (r[0]["gan"], r[0]["huaqi"], r[0]["star"], r[0]["jixiong"]))
