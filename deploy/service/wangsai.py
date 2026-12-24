# -*- coding: utf-8 -*-
"""
旺衰机械判定 v2（加入「帮扶星有效性 + 月令权重」天平）

v1 的致命缺陷（用 2005 男实测暴露）：
    只数「本气通根几处」就定强弱，导致 2005 男（甲木坐寅禄，但双乙劫财
    坐酉绝地/坐丑无根全部失效）被误判成"中和偏强"，实际身弱。

v2 依据《取用神操作细则》：
    第一步：月令占全局 40–50%
    第二步：逐一检验帮扶星有效性——被克/无根的帮扶星不计入
    天平：生扶 vs 克泄耗 两方计分对比

计分规则（可核验）：
    生扶方：
        地支本气＝日主五行          +3（本气通根，最强）
        地支本气＝生日主五行        +1.5（生扶通根）
        天干比劫/印 且坐支有根      +2
        天干比劫/印 但坐支无根      +0（不计，铁律）
        月令为日主/生我             +3
    克泄耗方：
        地支本气＝克我（官杀）      +2
        地支本气＝我生（食伤）      +1.5
        地支本气＝我克（财）        +1
        天干官杀/食伤/财 有根       +1.5，无根 +1
        月令为克我/我生/我克        +3

    日支（日主坐支）被冲或被刑 → 该处通根打折（×0.5）
"""

# 地支本气
ZHI_BENQI = {
    "子": "癸", "丑": "己", "寅": "甲", "卯": "乙",
    "辰": "戊", "巳": "丙", "午": "丁", "未": "己",
    "申": "庚", "酉": "辛", "戌": "戊", "亥": "壬",
}
# 地支藏干（用于判断天干坐支是否有“藏根”）
ZHI_CANG = {
    "子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"], "卯": ["乙"],
    "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"], "午": ["丁", "己"],
    "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"], "酉": ["辛"],
    "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"],
}

GAN_WUXING = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
    "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
}

SHENG_ME = {"木": "水", "火": "木", "土": "火", "金": "土", "水": "金"}
WO_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
WO_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
KE_ME = {"木": "金", "金": "火", "火": "水", "水": "土", "土": "木"}

BENQI_TONG = {"木": ["寅", "卯"], "火": ["巳", "午"], "土": ["辰", "戌", "丑", "未"],
              "金": ["申", "酉"], "水": ["亥", "子"]}
CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申", "申": "寅",
         "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}
# 三刑（简化：寅巳申、丑戌未、子卯、自刑）
XING = {
    "寅": ["巳", "申"], "巳": ["寅", "申"], "申": ["寅", "巳"],
    "丑": ["戌", "未"], "戌": ["丑", "未"], "未": ["丑", "戌"],
    "子": ["卯"], "卯": ["子"],
}

ORDER = ["年", "月", "日", "时"]


def tong_gen_level(gan_wuxing, zhi):
    if zhi in BENQI_TONG.get(gan_wuxing, []):
        return "本气通根"
    return "无通根"


def _zhi_wx(zhi):
    return GAN_WUXING.get(ZHI_BENQI.get(zhi, ""), "")


def _gan_has_root(gan_wx, zhi):
    """天干在某地支是否有根（本气或藏干同五行/生它）。返回级别。"""
    if _zhi_wx(zhi) == gan_wx:
        return "本气根"
    for cg in ZHI_CANG.get(zhi, []):
        if GAN_WUXING.get(cg) == gan_wx:
            return "藏根"
    # 湿土生金等：土支生金
    if gan_wx == "金" and _zhi_wx(zhi) == "土" and zhi in ("辰", "丑"):
        return "生扶根(湿土)"
    if gan_wx == "木" and _zhi_wx(zhi) == "水":
        return "生扶根(水生)"
    if gan_wx == "火" and _zhi_wx(zhi) == "木":
        return "生扶根(木生)"
    return "无根"


def analyze_wangsai(bazi):
    day_gan = bazi["day_gan"]
    day_wx = bazi["day_wuxing"]
    pillars = bazi["pillars"]

    sheng_items, ke_items = [], []
    sheng = 0.0
    ke = 0.0

    # ---- 月令状态 ----
    month_zhi = pillars["月"]["zhi"]
    m_wx = _zhi_wx(month_zhi)
    if m_wx == day_wx:
        month_state = "得令（比劫当令）"
        sheng += 3; sheng_items.append("月令%s（%s当令）→ 生扶+3" % (month_zhi, m_wx))
    elif m_wx == SHENG_ME[day_wx]:
        month_state = "得令（印当令）"
        sheng += 3; sheng_items.append("月令%s（%s生我）→ 生扶+3" % (month_zhi, m_wx))
    elif m_wx == KE_ME[day_wx]:
        month_state = "失令（官杀当令）"
        ke += 3; ke_items.append("月令%s（%s克我）→ 克泄+3" % (month_zhi, m_wx))
    elif m_wx == WO_SHENG[day_wx]:
        month_state = "失令（食伤当令）"
        ke += 3; ke_items.append("月令%s（%s泄我）→ 泄+3" % (month_zhi, m_wx))
    else:
        month_state = "失令（财当令）"
        ke += 3; ke_items.append("月令%s（%s耗我）→ 耗+3" % (month_zhi, m_wx))

    # ---- 逐柱计分 ----
    root_rows = []
    benqi_cnt = 0
    shengfu_cnt = 0
    helper_checks = []

    for lb in ORDER:
        p = pillars[lb]
        zhi = p["zhi"]
        gan = p["gan"]
        gan_wx = p["gan_wuxing"]

        # 日支是否被冲/刑（禄根打折）
        discount = 1.0
        if lb == "日":
            for other in ORDER:
                if other == "日":
                    continue
                oz = pillars[other]["zhi"]
                if CHONG.get(zhi) == oz:
                    discount = 0.5
                elif oz in XING.get(zhi, []):
                    discount = min(discount, 0.7)

        # 地支本气计分
        bq = ZHI_BENQI.get(zhi)
        bq_wx = GAN_WUXING.get(bq, "")
        if bq_wx == day_wx:
            pts = 3 * discount
            sheng += pts
            benqi_cnt += 1
            sheng_items.append("%s支%s本气%s（%s）→ 本气通根+%.1f%s"
                               % (lb, zhi, bq, bq_wx, pts, "（被冲刑打折）" if discount < 1 else ""))
        elif bq_wx == SHENG_ME[day_wx]:
            pts = 1.5 * discount
            sheng += pts
            shengfu_cnt += 1
            sheng_items.append("%s支%s本气%s（%s）→ 生扶通根+%.1f" % (lb, zhi, bq, bq_wx, pts))
        elif bq_wx == KE_ME[day_wx]:
            ke += 2; ke_items.append("%s支%s本气%s（官杀）→ 克+2" % (lb, zhi, bq))
        elif bq_wx == WO_SHENG[day_wx]:
            ke += 1.5; ke_items.append("%s支%s本气%s（食伤）→ 泄+1.5" % (lb, zhi, bq))
        elif bq_wx == WO_KE[day_wx]:
            ke += 1; ke_items.append("%s支%s本气%s（财）→ 耗+1" % (lb, zhi, bq))

        root_rows.append({
            "柱": lb, "干支": p["ganzhi"], "地支": zhi,
            "本气五行": bq_wx,
            "对日主通根": tong_gen_level(day_wx, zhi),
        })

        # 天干帮/克（日柱天干是日主自己，跳过）
        if lb == "日":
            continue
        is_helper = gan_wx == day_wx or gan_wx == SHENG_ME[day_wx]
        if is_helper:
            lvl = _gan_has_root(gan_wx, zhi)
            if lvl == "无根":
                helper_checks.append({
                    "柱": lb, "天干": gan, "十神": p["shishen"], "坐支": zhi,
                    "坐支通根": lvl, "备注": "坐支无根，帮扶星失效，不计入旺衰",
                })
                sheng_items.append("%s干%s（%s）坐%s无根 → 失效不计" % (lb, gan, p["shishen"], zhi))
            else:
                sheng += 2
                helper_checks.append({
                    "柱": lb, "天干": gan, "十神": p["shishen"], "坐支": zhi,
                    "坐支通根": lvl, "备注": "有效帮扶 +2",
                })
                sheng_items.append("%s干%s（%s）坐%s有%s → +2" % (lb, gan, p["shishen"], zhi, lvl))
        else:
            lvl = _gan_has_root(gan_wx, zhi)
            pts = 1.5 if lvl != "无根" else 1.0
            ke += pts
            ke_items.append("%s干%s（%s）→ 克泄耗+%.1f" % (lb, gan, p["shishen"], pts))

    # ---- 天平 ----
    total = sheng + ke if (sheng + ke) else 1
    ratio = sheng / ke if ke else 999
    if ratio >= 1.25:
        verdict = "身强（偏强）"
    elif ratio <= 0.8:
        verdict = "身弱（偏弱）"
    else:
        verdict = "中和"

    reason = ("生扶分 %.1f ｜ 克泄耗分 %.1f（生扶占比 %.0f%%，比值 %.2f）→ %s"
              % (sheng, ke, sheng / total * 100, ratio, verdict))

    return {
        "day_gan": day_gan,
        "day_wuxing": day_wx,
        "pillars": root_rows,
        "benqi_root_count": benqi_cnt,
        "shengfu_root_count": shengfu_cnt,
        "helper_checks": helper_checks,
        "month_state": month_state,
        "score_sheng": round(sheng, 1),
        "score_ke": round(ke, 1),
        "ratio": round(ratio, 2),
        "sheng_items": sheng_items,
        "ke_items": ke_items,
        "verdict": verdict,
        "reason": reason,
    }


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "service")
    from paipan_service import paipan_all
    import json
    # 用三个已验案例自测
    cases = [
        ("1975男(实际身强)", 1975, 11, 14, 17, 38, "男"),
        ("2005男(实际身弱)", 2005, 5, 30, 2, 0, "男"),
        ("2000男(实际身强)", 2000, 6, 21, 8, 0, "男"),
        ("1973男(实际身弱)", 1973, 9, 16, 10, 0, "男"),
    ]
    for label, y, mo, d, h, mi, g in cases:
        r = paipan_all(y, mo, d, h, mi, g)
        ws = analyze_wangsai(r["bazi"])
        print("=== %s ===" % label)
        print("  判定:", ws["verdict"])
        print("  ", ws["reason"])
        print()
