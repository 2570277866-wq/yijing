# -*- coding: utf-8 -*-
"""场景：年度顾问 —— 紫微定象、八字溯因。

这是本项目最初要解决的问题：
「先用紫微判断哪一个流年流月不好，再用八字分析不好的前因后果。」

两段严格分开，通过结构化数据交接，不靠自然语言传递
------------------------------------------------
第一段 紫微定象：只输出【时间坐标 + 象义标签】，如
    「2026 农历六月，流月落迁移宫，本命化忌在迁移，流年化忌冲之」
第二段 八字溯因：拿这个坐标回原局，输出【干支作用 + 因果解释】，如
    「丙午年，七杀透干，与日支寅成寅午半合，火旺克金」

为什么不合并成一次推理：两套体系的月令基准不同（紫微按农历月、
八字按节气月），混在一起算会让模型自己"脑补"对齐，结论无法复核。
分开之后，每一步都能追溯到出处。

合规：本模块输出为传统文化推演，不构成医疗、投资、法律建议。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "04_engine")


def _load(name, rel_path):
    path = os.path.abspath(os.path.join(ENGINE, rel_path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ziwei = _load("ziwei_engine", os.path.join("ziwei", "paipan.py"))
_bazi = _load("bazi_engine", os.path.join("bazi", "paipan.py"))

ZHI = _bazi.ZHI

# 六冲：子午、丑未、寅申、卯酉、辰戌、巳亥
CHONG = {z: ZHI[(ZHI.index(z) + 6) % 12] for z in ZHI}

# 地支六合
HE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
      "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}

MALEFIC = {"擎羊", "陀罗", "火星", "铃星"}

COMPLIANCE = (
    "【说明】以上为传统命理文化推演与决策参考，不构成医疗、投资、法律、"
    "婚姻等专业建议。凡涉及健康、财务、法律事项，请咨询相应持证专业人士。"
)


def ziwei_scan_year(chart, year):
    """第一段：紫微定象。扫描一年十二个农历月，标出风险等级。"""
    from_paipan = _ziwei.liunian(chart, year)
    ji_star = from_paipan["sihua"]["忌"]

    # 本命化忌所在宫位
    ben_ji_palace = None
    for zhi, info in chart["palaces"].items():
        if chart["sihua"]["忌"] in info["stars"]:
            ben_ji_palace = info["name"]
            break

    months = []
    for month in range(1, 13):
        lm = _ziwei.liuyue(chart, year, month)
        zhi = lm["month_zhi"]
        palace = chart["palaces"][zhi]
        opposite = ZHI[(ZHI.index(zhi) + 6) % 12]
        opposite_palace = chart["palaces"][opposite]

        signals = []
        score = 0

        # 流月宫坐本命化忌
        if chart["sihua"]["忌"] in palace["stars"]:
            signals.append("流月宫坐本命化忌")
            score += 2
        # 流月宫坐流年化忌
        if ji_star in palace["stars"]:
            signals.append("流月宫坐流年化忌(%s)" % ji_star)
            score += 2
        # 对宫有化忌来冲
        if chart["sihua"]["忌"] in opposite_palace["stars"]:
            signals.append("对宫本命化忌冲之")
            score += 1
        # 煞星
        malefic = [s for s in palace["stars"] if s in MALEFIC]
        if malefic:
            signals.append("坐煞星(%s)" % "、".join(malefic))
            score += 1

        if score >= 3:
            level = "高风险"
        elif score == 2:
            level = "偏高"
        elif score == 1:
            level = "注意"
        else:
            level = "平"

        months.append({
            "month": month,
            "zhi": zhi,
            "palace": palace["name"],
            "level": level,
            "score": score,
            "signals": signals,
        })

    return {
        "year": year,
        "ganzhi": from_paipan["ganzhi"],
        "liunian_palace": from_paipan["ming_gong"],
        "sihua": from_paipan["sihua"],
        "ji_falls_in": from_paipan["ji_falls_in"],
        "ben_ji_palace": ben_ji_palace,
        "months": months,
    }


def bazi_trace(chart, year):
    """第二段：八字溯因。给该年干支，回到原局解释作用关系。"""
    gz = _bazi.liunian_ganzhi(year)
    gan, zhi = gz[0], gz[1]
    day_gan = chart["day_gan"]
    day_zhi = chart["pillars"]["日"]["zhi"]

    relations = []
    relations.append("流年天干%s对日主%s为【%s】" % (
        gan, day_gan, _bazi.shishen(day_gan, gan)))

    if zhi == day_zhi:
        relations.append("流年支%s与日支%s伏吟，主原地踏步、旧事重演" % (zhi, day_zhi))
    if CHONG.get(zhi) == day_zhi:
        relations.append("流年支%s冲日支%s，主动摇、变动、身体与住所之扰" % (zhi, day_zhi))
    if HE.get(zhi) == day_zhi:
        relations.append("流年支%s合日支%s，主牵连、合作、人事黏着" % (zhi, day_zhi))

    # 与当前大运
    age = year - int(chart["input"]["solar"][:4])
    current_dayun = None
    for d in chart["dayun"]:
        if d["age_start"] <= age <= d["age_end"]:
            current_dayun = d
            break

    if current_dayun:
        relations.append("当前走%s大运（%s），大运与流年%s并见" % (
            current_dayun["ganzhi"],
            current_dayun["shishen"],
            "天克地冲" if CHONG.get(current_dayun["zhi"]) == zhi else "同气或相生"))

    return {
        "year": year,
        "ganzhi": gz,
        "shishen_on_day": _bazi.shishen(day_gan, gan),
        "relations": relations,
        "dayun": current_dayun["ganzhi"] if current_dayun else None,
    }


def annual_report(year, month, day, hour, minute, gender, target_year):
    """年度顾问报告。"""
    zi = _ziwei.paipan(year, month, day, hour, minute, gender)
    ba = _bazi.paipan(year, month, day, hour, minute, gender)

    scan = ziwei_scan_year(zi, target_year)
    trace = bazi_trace(ba, target_year)

    lines = []
    lines.append("=" * 68)
    lines.append("%d 年度顾问报告" % target_year)
    lines.append("=" * 68)
    lines.append("")
    lines.append("一、当事人")
    lines.append("-" * 68)
    lines.append("紫微：命宫%s、身宫%s、%s、紫微在%s" % (
        zi["ming_gong"], zi["shen_gong"], zi["wuxing_ju"], zi["ziwei"]))
    lines.append("八字：%s（日主%s%s）" % (
        " ".join(ba["pillars"][k]["ganzhi"] for k in ("年", "月", "日", "时")),
        ba["day_gan"], ba["day_wuxing"]))

    lines.append("")
    lines.append("二、紫微定象（时间坐标与象义）")
    lines.append("-" * 68)
    lines.append("%d 年 %s，流年命宫在%s，流年化忌为%s，落【%s】宫" % (
        target_year, scan["ganzhi"], scan["liunian_palace"],
        scan["sihua"]["忌"], scan["ji_falls_in"]))
    lines.append("本命化忌落【%s】宫" % (scan["ben_ji_palace"] or "—"))
    lines.append("")
    lines.append("%-6s %-6s %-8s %-6s %s" % ("农历月", "宫位", "地支", "评级", "征象"))
    for m in scan["months"]:
        signal = "、".join(m["signals"]) if m["signals"] else "—"
        lines.append("%-6s %-6s %-8s %-6s %s" % (
            "%d 月" % m["month"], m["palace"], m["zhi"], m["level"], signal))

    risky = [m for m in scan["months"] if m["score"] >= 2]
    lines.append("")
    if risky:
        lines.append("需重点关注：%s" % "、".join("农历%d月" % m["month"] for m in risky))
    else:
        lines.append("本年十二个月未出现叠加信号，整体平稳。")

    lines.append("")
    lines.append("三、八字溯因（为什么是这几年）")
    lines.append("-" * 68)
    lines.append("%d 年 %s" % (trace["year"], trace["ganzhi"]))
    lines.append("大运：%s" % (trace["dayun"] or "—"))
    for r in trace["relations"]:
        lines.append("· " + r)

    lines.append("")
    lines.append("四、解读原则")
    lines.append("-" * 68)
    lines.append("紫微指出「何时、何宫」，八字解释「为何」。两套月令基准不同：")
    lines.append("紫微流月按农历月（斗君起法），八字月柱按节气。本报告不强行对齐，")
    lines.append("只做年度层面对应，具体月份的判断以紫微为准。")

    lines.append("")
    lines.append(COMPLIANCE)
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) >= 8:
        y, mo, d, h, mi = (int(x) for x in sys.argv[1:6])
        g = sys.argv[6]
        ty = int(sys.argv[7])
        print(annual_report(y, mo, d, h, mi, g, ty))
    else:
        print(annual_report(1990, 8, 12, 14, 0, "女", 2026))
