# -*- coding: utf-8 -*-
"""八字排盘引擎（子平 / 石岂彰体系）。

规则来源
--------
本项目资料：
- 石岂彰《八字笔记》第 14 节「年上起月、日上起时以及起大运的方法」（扫描件，已 OCR）
- 第 12 节「地支十二长生」、第 13 节「六十甲子与空亡」、第 16 节「十神总论」
- 古籍《四柱八字基础知识大全》起运折算

关键规则（均出自讲义原文）
------------------------
1. 月柱以节气为界：立春后为寅月、惊蛰后为卯月…… 不是以农历初一换月。
2. 年柱以立春为界，不是正月初一。
3. 五虎遁起月干：甲己之年丙作首，乙庚之岁戊为头，丙辛之岁寻庚上，
   丁壬壬寅顺水流，戊癸甲寅好追求。
4. 五鼠遁起时干：甲己还生甲，乙庚丙作初，丙辛从戊起，丁壬庚子居，戊癸壬子。
5. 大运以月柱为基点：阳年男、阴年女顺排；阴年男、阳年女逆排。
   讲义以年支论阴阳（「男命生在甲寅年，寅为阳年」），六十甲子中
   干支阴阳必同，故与以年干论等价。
6. 起运折算：顺排算至下一个节，逆排算至上一个节。
   三天折一岁，一天折四月，一时辰折十天（一小时折五天，一分折两小时）。

历法
----
干支历法交给 lunar-python（成熟库），大运与起运自研，规则可逐条核对。
"""
import datetime

from lunar_python import Solar

GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

GAN_WUXING = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}

ZHI_WUXING = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
              "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}

# 地支藏干（本气、中气、余气）
HIDE_GAN = {
    "子": ["癸"],
    "丑": ["己", "癸", "辛"],
    "寅": ["甲", "丙", "戊"],
    "卯": ["乙"],
    "辰": ["戊", "乙", "癸"],
    "巳": ["丙", "庚", "戊"],
    "午": ["丁", "己"],
    "未": ["己", "丁", "乙"],
    "申": ["庚", "壬", "戊"],
    "酉": ["辛"],
    "戌": ["戊", "辛", "丁"],
    "亥": ["壬", "甲"],
}

# 五行生克
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 十神：以日主为我
SHISHEN = {
    ("同", "同"): "比肩", ("同", "异"): "劫财",
    ("生", "同"): "食神", ("生", "异"): "伤官",
    ("克", "同"): "偏财", ("克", "异"): "正财",
    ("被克", "同"): "七杀", ("被克", "异"): "正官",
    ("被生", "同"): "偏印", ("被生", "异"): "正印",
}

# 十二节（定月建用），只取「节」不含「气」
JIE_NAMES = ["立春", "惊蛰", "清明", "立夏", "芒种", "小暑",
             "立秋", "白露", "寒露", "立冬", "大雪", "小寒"]

# 五虎遁：年干 → 寅月天干
YIN_MONTH_GAN = {"甲": "丙", "己": "丙", "乙": "戊", "庚": "戊",
                 "丙": "庚", "辛": "庚", "丁": "壬", "壬": "壬",
                 "戊": "甲", "癸": "甲"}

# 五鼠遁：日干 → 子时天干
ZI_HOUR_GAN = {"甲": "甲", "己": "甲", "乙": "丙", "庚": "丙",
               "丙": "戊", "辛": "戊", "丁": "庚", "壬": "庚",
               "戊": "壬", "癸": "壬"}


def wuxing_relation(me, other):
    """判断 other 相对 me 的五行关系。"""
    if me == other:
        return "同"
    if SHENG[me] == other:
        return "生"      # 我生
    if SHENG[other] == me:
        return "被生"    # 生我
    if KE[me] == other:
        return "克"      # 我克
    return "被克"        # 克我


def shishen(day_gan, target_gan):
    relation = wuxing_relation(GAN_WUXING[day_gan], GAN_WUXING[target_gan])
    same_polarity = (GAN.index(day_gan) % 2) == (GAN.index(target_gan) % 2)
    return SHISHEN[(relation, "同" if same_polarity else "异")]


def next_ganzhi(ganzhi, step):
    """六十甲子顺/逆推 step 位。"""
    index = (GAN.index(ganzhi[0]) * 6 - ZHI.index(ganzhi[1]) * 5) % 60
    new_index = (index + step) % 60
    gan = GAN[new_index % 10]
    zhi = ZHI[new_index % 12]
    return gan + zhi


def _jie_list(lunar):
    """取该农历年前后的所有「节」，返回 [(name, datetime)]。"""
    table = lunar.getJieQiTable()
    result = []
    for name, solar in table.items():
        if name not in JIE_NAMES:
            continue
        result.append((name, solar))
    result.sort(key=lambda item: (item[1].getYear(), item[1].getMonth(), item[1].getDay(),
                                  item[1].getHour(), item[1].getMinute()))
    return result


def _to_datetime(solar):
    return datetime.datetime(solar.getYear(), solar.getMonth(), solar.getDay(),
                             solar.getHour(), solar.getMinute(), solar.getSecond())


def find_jie(lunar, birth_dt, forward):
    """找出生时刻之后（forward）或之前最近的一个「节」。"""
    jies = _jie_list(lunar)
    candidates = []
    for name, solar in jies:
        dt = _to_datetime(solar)
        if forward and dt > birth_dt:
            candidates.append((dt, name))
        if not forward and dt <= birth_dt:
            candidates.append((dt, name))

    if not candidates:
        # 跨年兜底：用 lunar 自带的前后节气接口再取一次
        jq = lunar.getNextJieQi(True) if forward else lunar.getPrevJieQi(True)
        return _to_datetime(jq.getSolar()), jq.getName()

    candidates.sort(key=lambda x: x[0])
    return candidates[0] if forward else candidates[-1]


def qiyun_offset(total_minutes):
    """起运折算：三天一岁、一天四月、一时辰十天。

    换算关系：1 年 = 3 天 = 4320 分钟；1 月 = 360 分钟；1 天 = 1440 分钟 = 4 月；
    因此 1 月 = 360 分钟，1 天（折算） = 12 分钟。
    """
    years, rest = divmod(total_minutes, 4320)
    months, rest = divmod(rest, 360)
    days, rest = divmod(rest, 12)
    hours = rest / 0.5  # 1 分钟 ≈ 2 小时（讲义：1 分折 2 小时）
    return years, months, days, hours


def paipan(year, month, day, hour, minute=0, gender="男"):
    """八字排盘，含四柱、十神、藏干、大运、起运。"""
    solar = Solar.fromYmdHms(year, month, day, hour, minute, 0)
    lunar = solar.getLunar()
    ec = lunar.getEightChar()

    pillars = {
        "year": ec.getYear(),
        "month": ec.getMonth(),
        "day": ec.getDay(),
        "time": ec.getTime(),
    }
    day_gan = ec.getDayGan()

    # 十神与藏干
    detail = {}
    for key, label in (("year", "年"), ("month", "月"), ("day", "日"), ("time", "时")):
        gz = pillars[key]
        gan, zhi = gz[0], gz[1]
        detail[label] = {
            "ganzhi": gz,
            "gan": gan,
            "zhi": zhi,
            "gan_wuxing": GAN_WUXING[gan],
            "zhi_wuxing": ZHI_WUXING[zhi],
            "shishen": "日主" if key == "day" else shishen(day_gan, gan),
            "hide_gan": HIDE_GAN[zhi],
            "hide_shishen": [shishen(day_gan, g) for g in HIDE_GAN[zhi]],
            "nayin": ec.getNaYin(
                {"year": "Year", "month": "Month", "day": "Day", "time": "Time"}[key]
            ) if hasattr(ec, "getNaYin") else "",
        }

    # 大运顺逆：以年支阴阳定（讲义原文）
    year_zhi = pillars["year"][1]
    yang_year = ZHI.index(year_zhi) % 2 == 0
    forward = (yang_year and gender == "男") or (not yang_year and gender == "女")

    # 起运：顺排算到下一个节，逆排算到上一个节
    birth_dt = datetime.datetime(year, month, day, hour, minute, 0)
    jie_dt, jie_name = find_jie(lunar, birth_dt, forward)
    total_minutes = abs(int((jie_dt - birth_dt).total_seconds() // 60))
    qy_years, qy_months, qy_days, qy_hours = qiyun_offset(total_minutes)

    # 起运公历日期
    start_date = birth_dt
    try:
        start_date = birth_dt.replace(year=birth_dt.year + int(qy_years))
    except ValueError:  # 2 月 29 日
        start_date = birth_dt.replace(year=birth_dt.year + int(qy_years), day=28)
    start_date = start_date + datetime.timedelta(days=qy_months * 30 + int(qy_days),
                                                 hours=qy_hours)

    # 大运序列：以月柱为基点，顺排取后一位，逆排取前一位
    dayun = []
    month_gz = pillars["month"]
    for i in range(1, 11):
        gz = next_ganzhi(month_gz, i if forward else -i)
        dayun.append({
            "ganzhi": gz,
            "gan": gz[0],
            "zhi": gz[1],
            "shishen": shishen(day_gan, gz[0]),
            "age_start": int(qy_years) + (i - 1) * 10,
            "age_end": int(qy_years) + (i - 1) * 10 + 9,
            "year_start": start_date.year + (i - 1) * 10,
        })

    return {
        "input": {
            "solar": "%04d-%02d-%02d %02d:%02d" % (year, month, day, hour, minute),
            "lunar": "农历%s年%s月%s日%s时" % (
                lunar.getYearInGanZhi(), lunar.getMonthInChinese(),
                lunar.getDayInChinese(), ec.getTimeZhi()),
            "gender": gender,
        },
        "pillars": detail,
        "day_gan": day_gan,
        "day_wuxing": GAN_WUXING[day_gan],
        "dayun_forward": forward,
        "qiyun": {
            "years": int(qy_years), "months": int(qy_months),
            "days": int(qy_days), "hours": round(qy_hours, 1),
            "jie": jie_name, "jie_time": jie_dt.strftime("%Y-%m-%d %H:%M"),
            "start_date": start_date.strftime("%Y-%m-%d"),
            "total_minutes": total_minutes,
        },
        "dayun": dayun,
    }


def liunian_ganzhi(year):
    """流年干支（以立春为界，取该年 7 月 1 日定位）。"""
    lunar = Solar.fromYmd(year, 7, 1).getLunar()
    return lunar.getYearInGanZhi()


def render(chart):
    lines = []
    lines.append("公历 %s   %s   %s命" % (
        chart["input"]["solar"], chart["input"]["lunar"], chart["input"]["gender"]))
    lines.append("日主 %s（%s）" % (chart["day_gan"], chart["day_wuxing"]))
    lines.append("")
    lines.append("%-4s %-6s %-6s %-5s %s" % ("柱", "干支", "十神", "藏干", "藏干十神"))
    for label in ("年", "月", "日", "时"):
        d = chart["pillars"][label]
        lines.append("%-4s %-6s %-6s %-5s %s" % (
            label + "柱", d["ganzhi"], d["shishen"],
            "".join(d["hide_gan"]), " ".join(d["hide_shishen"])))

    qy = chart["qiyun"]
    lines.append("")
    lines.append("大运：%s排（%s）" % (
        "顺" if chart["dayun_forward"] else "逆",
        "阳年男/阴年女" if chart["dayun_forward"] else "阴年男/阳年女"))
    lines.append("起运：出生后 %d 年 %d 月 %d 天 %.0f 小时（参考节令：%s %s），于 %s 交运" % (
        qy["years"], qy["months"], qy["days"], qy["hours"], qy["jie"], qy["jie_time"],
        qy["start_date"]))
    lines.append("")
    for d in chart["dayun"]:
        lines.append("  %2d-%2d岁  %s年  %s（%s）" % (
            d["age_start"], d["age_end"], d["year_start"], d["ganzhi"], d["shishen"]))
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 6:
        chart = paipan(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
                       int(sys.argv[4]), int(sys.argv[5]),
                       sys.argv[6] if len(sys.argv) > 6 else "男")
    else:
        chart = paipan(1993, 7, 20, 22, 15, "男")
    print(render(chart))
