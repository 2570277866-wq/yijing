# -*- coding: utf-8 -*-
"""紫微斗数排盘引擎（飞星紫微 / 石岂彰体系）

规则来源
--------
本项目资料：石岂彰《紫微斗数》第 9、10 节「安星诀」讲义。
所有安星口诀均抄自讲义原文，代码注释标注对应口诀，便于回溯核对。

设计原则
--------
1. 排盘是确定性的，不调用任何大模型。星曜位置错一个，后面断语全废。
2. 农历转换交给 lunar-python（成熟库），其余全部自研，规则可核对。
3. 每个安星函数只做一件事，单元测试可逐条对照讲义案例。

验收样本（讲义第 9 节原例）
--------------------------
公历 2009-06-20 06:00，男 → 农历己丑年五月廿八卯时
命宫卯、身宫酉、命宫丁卯炉中火 → 火六局、紫微在申
左辅申、右弼午、禄存午、擎羊未、陀罗巳、天魁子、天钺申
文昌未、文曲未、火星午、铃星丑、天刑丑、天姚巳、天马申
三台亥、八座卯、恩光酉、天贵酉、天巫巳、天月子、解神子、阴煞午
四化：武曲禄、贪狼权、天梁科、文曲忌
"""
from lunar_python import Solar

# ---------------------------------------------------------------- 基础表

GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
ZHI_INDEX = {z: i for i, z in enumerate(ZHI)}

# 寅宫为 2（子0 丑1 寅2）
YIN = 2

# 六十甲子纳音，每两个干支共用一音（甲子乙丑海中金…）
NAYIN_TABLE = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金",
    "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
    "泉中水", "屋上土", "霹雳火", "松柏木", "长流水",
    "沙中金", "山下火", "平地木", "壁上土", "金箔金",
    "覆灯火", "天河水", "大驿土", "钗钏金", "桑柘木",
    "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]

# 纳音五行 → 局数。水二、木三、金四、土五、火六
WUXING_JU = {"水": 2, "木": 3, "金": 4, "土": 5, "火": 6}
JU_NAME = {2: "水二局", 3: "木三局", 4: "金四局", 5: "土五局", 6: "火六局"}

# 五虎遁：年干 → 寅宫天干索引
# 甲己之年丙作首，乙庚之年戊为头，丙辛岁首庚寅起，丁壬壬寅顺行流，戊癸甲寅行
YIN_GAN_BY_YEAR = {0: 2, 5: 2, 1: 4, 6: 4, 2: 6, 7: 6, 3: 8, 8: 8, 4: 0, 9: 0}

# 年干四化：禄、权、科、忌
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

PALACE_NAMES = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
                "迁移", "交友", "官禄", "田宅", "福德", "父母"]

# 天魁天钺：按年干
TIANKUI = {"甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
           "乙": ("子", "申"), "己": ("子", "申"),
           "辛": ("寅", "午"), "壬": ("卯", "巳"), "癸": ("卯", "巳"),
           "丙": ("亥", "酉"), "丁": ("亥", "酉")}

# 禄存：甲寅 乙卯 丙戊巳 丁己午 庚申 辛酉 壬亥 癸子
LUCUN = {"甲": "寅", "乙": "卯", "丙": "巳", "戊": "巳", "丁": "午",
         "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}

# 天马：按生月支三合局
TIANMA_GROUP = {"寅": "申", "午": "申", "戌": "申",
                "申": "寅", "子": "寅", "辰": "寅",
                "巳": "亥", "酉": "亥", "丑": "亥",
                "亥": "巳", "卯": "巳", "未": "巳"}

# 天巫：寅午戌月在巳，申子辰在寅，亥卯未在申，巳酉丑在亥
TIANWU_GROUP = {"寅": "巳", "午": "巳", "戌": "巳",
                "申": "寅", "子": "寅", "辰": "寅",
                "亥": "申", "卯": "申", "未": "申",
                "巳": "亥", "酉": "亥", "丑": "亥"}

# 天月：正月戌 二月巳 三月辰 四月寅 五月未 六月卯 七月亥 八月未 九月寅 十月午 十一戌 十二寅
TIANYUE = ["戌", "巳", "辰", "寅", "未", "卯", "亥", "未", "寅", "午", "戌", "寅"]

# 解神：正二申 三四戌 五六子 七八寅 九十辰 十一十二午
JIESHEN = ["申", "申", "戌", "戌", "子", "子", "寅", "寅", "辰", "辰", "午", "午"]

# 阴煞：正七寅 二八子 三九戌 四十申 五十一午 六十二辰
YINSHA = ["寅", "子", "戌", "申", "午", "辰", "寅", "子", "戌", "申", "午", "辰"]

# 火星铃星起点：年支三合 → (火星子时宫, 铃星子时宫)
HUOLING_START = {
    "寅": ("丑", "卯"), "午": ("丑", "卯"), "戌": ("丑", "卯"),
    "申": ("寅", "戌"), "子": ("寅", "戌"), "辰": ("寅", "戌"),
    "巳": ("卯", "戌"), "酉": ("卯", "戌"), "丑": ("卯", "戌"),
    "亥": ("酉", "戌"), "卯": ("酉", "戌"), "未": ("酉", "戌"),
}


def step(base, offset):
    """十二地支上顺行 offset 位（可为负）。"""
    return (ZHI_INDEX[base] + offset) % 12 if isinstance(base, str) else (base + offset) % 12


def zhi_of(index):
    return ZHI[index % 12]


def nayin_of(gan, zhi):
    """取干支纳音。六十甲子每两组共用一音。

    求该干支在六十甲子中的序号：序号 mod 10 == 干序，序号 mod 12 == 支序。
    解同余得 index = (6*干 - 5*支) mod 60。

    历史 bug：曾误写为 (支*6 - 干*5)，前十组碰巧正确，自甲戌起全错，
    导致五行局错误、紫微星位置错误、十四主星整盘错位。2026-10-23 修正。
    """
    g = GAN.index(gan)
    z = ZHI.index(zhi)
    idx = (6 * g - 5 * z) % 60
    return NAYIN_TABLE[idx // 2]


def wuxing_of_nayin(nayin):
    for element in ("金", "木", "水", "火", "土"):
        if nayin.endswith(element):
            return element
    raise ValueError("无法解析纳音: %s" % nayin)


def palace_gans(year_gan):
    """五虎遁安十二宫天干，返回 {地支: 天干}。"""
    yin_gan = YIN_GAN_BY_YEAR[GAN.index(year_gan)]
    result = {}
    for i, zhi in enumerate(ZHI):
        offset = (i - YIN) % 12
        result[zhi] = GAN[(yin_gan + offset) % 10]
    return result


def ming_shen_gong(lunar_month, hour_zhi):
    """命宫、身宫。

    讲义口诀：「大抵人命俱从寅上起正月，顺数至本生月止，又自人生月起子时
    逆至本生时安命，顺至本生时安身。」
    """
    month_pos = (YIN + lunar_month - 1) % 12
    hour_index = ZHI_INDEX[hour_zhi]
    ming = (month_pos - hour_index) % 12
    shen = (month_pos + hour_index) % 12
    return zhi_of(ming), zhi_of(shen)


def ziwei_position(day, ju):
    """紫微星定位。

    讲义简易起法：「生日除局若得整，寅宫作一顺行商。日加单数丑作一，
    逆行单数顺行商。日加双数卯作一，顺行双数顺行商。」
    等价算法：整除则自寅起顺数商位；有余数则借数，借数为奇逆行、为偶顺行。
    """
    quotient, remainder = divmod(day, ju)
    if remainder == 0:
        return zhi_of(YIN + quotient - 1)
    base = YIN + quotient
    borrow = ju - remainder
    if borrow % 2 == 1:
        return zhi_of(base - borrow)
    return zhi_of(base + borrow)


def _ziwei_series(ziwei_zhi):
    """紫微星系（逆行）：紫微天机逆行旁，隔一阳武天同当，又隔二位廉贞地。

    紫微 -1 天机、-3 太阳、-4 武曲、-5 天同、-8 廉贞
    """
    base = ZHI_INDEX[ziwei_zhi]
    return {
        "紫微": ziwei_zhi,
        "天机": zhi_of(base - 1),
        "太阳": zhi_of(base - 3),
        "武曲": zhi_of(base - 4),
        "天同": zhi_of(base - 5),
        "廉贞": zhi_of(base - 8),
    }


def _tianfu_series(ziwei_zhi):
    """天府星系（顺行）：天府太阴与贪狼，巨门天相及天梁，七杀空三破军位。

    天府与紫微以寅申为轴对称：天府 = (16 - 紫微) % 12
    顺行：天府0 太阴1 贪狼2 巨门3 天相4 天梁5 七杀6 破军10
    """
    tianfu = (16 - ZHI_INDEX[ziwei_zhi]) % 12
    return {
        "天府": zhi_of(tianfu),
        "太阴": zhi_of(tianfu + 1),
        "贪狼": zhi_of(tianfu + 2),
        "巨门": zhi_of(tianfu + 3),
        "天相": zhi_of(tianfu + 4),
        "天梁": zhi_of(tianfu + 5),
        "七杀": zhi_of(tianfu + 6),
        "破军": zhi_of(tianfu + 10),
    }, zhi_of(tianfu)


def auxiliary_stars(year_gan, year_zhi, lunar_month, day, hour_zhi,
                    ming_zhi, zuofu_zhi, youbi_zhi, wenchang_zhi, wenqu_zhi):
    """辅星与杂曜。每项注明讲义口诀。"""
    hour_index = ZHI_INDEX[hour_zhi]
    stars = {}

    # 文昌：子时戌上起文昌，逆到生时。文曲：文曲数从辰上起，顺到生时
    stars["文昌"] = wenchang_zhi
    stars["文曲"] = wenqu_zhi

    # 左辅：正月起于辰，顺逢生月。右弼：正月宫寻戌，逆至生月
    stars["左辅"] = zuofu_zhi
    stars["右弼"] = youbi_zhi

    # 天魁天钺：甲戊庚牛羊，乙己鼠猴乡，六辛逢虎马，壬癸兔蛇藏，丙丁猪鸡位
    kui, yue = TIANKUI[year_gan]
    stars["天魁"] = kui
    stars["天钺"] = yue

    # 禄存：甲生禄存在寅宫…（按年干）
    lucun = LUCUN[year_gan]
    stars["禄存"] = lucun
    # 禄前擎羊后陀罗
    stars["擎羊"] = zhi_of(step(lucun, 1))
    stars["陀罗"] = zhi_of(step(lucun, -1))

    # 火星铃星：以生年支定子时起点，顺数至生时
    huo_start, ling_start = HUOLING_START[year_zhi]
    stars["火星"] = zhi_of(step(huo_start, hour_index))
    stars["铃星"] = zhi_of(step(ling_start, hour_index))

    # 地空：亥上起子逆安，地劫顺安
    stars["地空"] = zhi_of(step("亥", -hour_index))
    stars["地劫"] = zhi_of(step("亥", hour_index))

    # 天刑：酉上起正月顺至生月。天姚：丑上起正月顺至生月
    stars["天刑"] = zhi_of(step("酉", lunar_month - 1))
    stars["天姚"] = zhi_of(step("丑", lunar_month - 1))

    # 天马：寅午戌人马居申…（讲义以生月为准，另有年支说法，此处依讲义案例用月）
    month_zhi = zhi_of((YIN + lunar_month - 1) % 12)
    stars["天马"] = TIANMA_GROUP[month_zhi]

    # 三台：左辅宫起初一顺数至生日。八座：右弼宫起初一逆数至生日
    stars["三台"] = zhi_of(step(zuofu_zhi, day - 1))
    stars["八座"] = zhi_of(step(youbi_zhi, -(day - 1)))

    # 恩光：文昌顺数至生日退一位。天贵：文曲顺数至生日退一位
    stars["恩光"] = zhi_of(step(wenchang_zhi, day - 2))
    stars["天贵"] = zhi_of(step(wenqu_zhi, day - 2))

    # 天巫、天月、解神、阴煞：皆按生月
    stars["天巫"] = TIANWU_GROUP[month_zhi]
    stars["天月"] = TIANYUE[lunar_month - 1]
    stars["解神"] = JIESHEN[lunar_month - 1]
    stars["阴煞"] = YINSHA[lunar_month - 1]

    return stars


def paipan(solar_year, solar_month, solar_day, hour, minute=0, gender="男"):
    """排一张紫微命盘。

    gender: "男" 或 "女"
    返回 dict，含十二宫、五行局、命身宫、大限、四化。
    """
    solar = Solar.fromYmdHms(solar_year, solar_month, solar_day, hour, minute, 0)
    lunar = solar.getLunar()

    lunar_month = lunar.getMonth()
    lunar_day = lunar.getDay()
    year_gz = lunar.getYearInGanZhi()
    year_gan, year_zhi = year_gz[0], year_gz[1]
    hour_zhi = lunar.getTimeZhi()

    # 命宫、身宫
    ming_zhi, shen_zhi = ming_shen_gong(lunar_month, hour_zhi)

    # 宫干
    gans = palace_gans(year_gan)

    # 五行局：命宫纳音
    ming_gan = gans[ming_zhi]
    nayin = nayin_of(ming_gan, ming_zhi)
    element = wuxing_of_nayin(nayin)
    ju = WUXING_JU[element]

    # 紫微与十四主星
    ziwei = ziwei_position(lunar_day, ju)
    stars = {}
    stars.update(_ziwei_series(ziwei))
    tianfu_map, tianfu_zhi = _tianfu_series(ziwei)
    stars.update(tianfu_map)

    # 辅星
    wenchang = zhi_of(step("戌", -ZHI_INDEX[hour_zhi]))
    wenqu = zhi_of(step("辰", ZHI_INDEX[hour_zhi]))
    zuofu = zhi_of(step("辰", lunar_month - 1))
    youbi = zhi_of(step("戌", -(lunar_month - 1)))
    stars.update(auxiliary_stars(
        year_gan, year_zhi, lunar_month, lunar_day, hour_zhi,
        ming_zhi, zuofu, youbi, wenchang, wenqu,
    ))

    # 天殇永在交友、天使永在疾厄（交友=命宫逆1，疾厄=命宫逆5）
    stars["天殇"] = zhi_of(step(ming_zhi, -7))
    stars["天使"] = zhi_of(step(ming_zhi, -5))

    # 十二宫（命宫起逆排）
    palaces = {}
    for offset, name in enumerate(PALACE_NAMES):
        zhi = zhi_of(step(ming_zhi, -offset))
        palaces[zhi] = {
            "name": name,
            "gan": gans[zhi],
            "ganzhi": gans[zhi] + zhi,
            "stars": [],
            "is_ming": zhi == ming_zhi,
            "is_shen": zhi == shen_zhi,
        }

    for star, zhi in stars.items():
        if zhi in palaces:
            palaces[zhi]["stars"].append(star)

    # 四化
    lu, quan, ke, ji = SIHUA[year_gan]
    sihua = {"禄": lu, "权": quan, "科": ke, "忌": ji}
    for zhi, info in palaces.items():
        info["sihua"] = [k for k, v in sihua.items() if v in info["stars"]]

    # 大限：阳男阴女顺行，阴男阳女逆行
    yang_year = GAN.index(year_gan) % 2 == 0
    forward = (yang_year and gender == "男") or (not yang_year and gender == "女")
    daxian = []
    start_age = ju
    for i in range(12):
        zhi = zhi_of(step(ming_zhi, i if forward else -i))
        daxian.append({
            "palace": palaces[zhi]["name"],
            "zhi": zhi,
            "age_start": start_age + i * 10,
            "age_end": start_age + i * 10 + 9,
        })

    return {
        "input": {
            "solar": "%04d-%02d-%02d %02d:%02d" % (solar_year, solar_month, solar_day, hour, minute),
            "lunar": "农历%s年%s月%s日%s时" % (
                year_gz, lunar.getMonthInChinese(), lunar.getDayInChinese(), hour_zhi),
            "gender": gender,
        },
        "year_ganzhi": year_gz,
        "hour_zhi": hour_zhi,
        "ming_gong": ming_zhi,
        "shen_gong": shen_zhi,
        "nayin": nayin,
        "wuxing_ju": JU_NAME[ju],
        "ju_num": ju,
        "ziwei": ziwei,
        "tianfu": tianfu_zhi,
        "palaces": palaces,
        "sihua": sihua,
        "daxian": daxian,
        "yin_yang": "阳" if yang_year else "阴",
    }


def liunian(chart, year):
    """流年盘。

    流年命宫取该年地支所坐之宫（如丙午年，流年命宫在午宫），
    流年十二宫自流年命宫起逆排，流年四化以流年天干起。

    注意历法：紫微流年按农历年（正月初一换年），不按立春。
    这里取公历 7 月 1 日定位农历年，避开春节前后的边界问题。
    """
    solar = Solar.fromYmd(year, 7, 1)
    lunar = solar.getLunar()
    gz = lunar.getYearInGanZhi()
    gan, zhi = gz[0], gz[1]

    palaces = {}
    for offset, name in enumerate(PALACE_NAMES):
        z = zhi_of(step(zhi, -offset))
        base = chart["palaces"][z]
        palaces[z] = {
            "name": name,
            "gan": base["gan"],
            "ganzhi": base["ganzhi"],
            "stars": base["stars"],
            "sihua": base["sihua"],
        }

    lu, quan, ke, ji = SIHUA[gan]
    ji_palace = next((p["name"] for p in palaces.values() if ji in p["stars"]), None)
    lu_palace = next((p["name"] for p in palaces.values() if lu in p["stars"]), None)

    return {
        "year": year,
        "ganzhi": gz,
        "ming_gong": zhi,
        "palaces": palaces,
        "sihua": {"禄": lu, "权": quan, "科": ke, "忌": ji},
        "ji_falls_in": ji_palace,
        "lu_falls_in": lu_palace,
    }


def liuyue(chart, year, month):
    """流月宫。依据讲义第 29 节「斗君」起法。

    原文：
      所谓「斗君」就是寅宫，每年的「流年斗君」就是每年的农历一月。
      怎么算流月呢？看一下本命盘的「寅宫」是什么宫位，比如寅宫是父母宫。
      然后找对应的流年的「父母宫」，就是流年的一月，专业术语叫作「流年斗君」。
      之后顺时针依序为农历二月、三月……

    即：先取本命寅宫的宫名，再在流年盘中找到同名宫位，该宫为流年正月，
    之后地支顺行。
    """
    ln = liunian(chart, year)
    yin_palace_name = chart["palaces"][zhi_of(YIN)]["name"]
    start_zhi = next(
        z for z, info in ln["palaces"].items() if info["name"] == yin_palace_name
    )
    month_zhi = zhi_of(step(start_zhi, month - 1))
    return {
        "year": year,
        "month": month,
        "doujun_palace": yin_palace_name,
        "zheng_yue_zhi": start_zhi,
        "month_zhi": month_zhi,
        "month_palace": ln["palaces"][month_zhi]["name"],
    }


def render(chart):
    """文本渲染命盘，用于人眼核对。"""
    lines = []
    lines.append("公历 %s   %s   %s命" % (
        chart["input"]["solar"], chart["input"]["lunar"], chart["input"]["gender"]))
    lines.append("%s%s年  %s  %s  命宫%s 身宫%s  紫微在%s" % (
        chart["yin_yang"], chart["year_ganzhi"], chart["wuxing_ju"],
        chart["nayin"], chart["ming_gong"], chart["shen_gong"], chart["ziwei"]))
    lines.append("四化：禄%s 权%s 科%s 忌%s" % (
        chart["sihua"]["禄"], chart["sihua"]["权"], chart["sihua"]["科"], chart["sihua"]["忌"]))
    lines.append("-" * 68)
    for zhi in ZHI:
        info = chart["palaces"][zhi]
        if not info:
            continue
        mark = "*" if info["is_ming"] else ("△" if info["is_shen"] else " ")
        stars = " ".join(info["stars"]) or "—"
        lines.append("%s%s %-4s %s" % (mark, info["ganzhi"], info["name"], stars))
    lines.append("-" * 68)
    lines.append("大限：")
    for d in chart["daxian"]:
        lines.append("  %3d-%3d岁  %s(%s)" % (d["age_start"], d["age_end"], d["palace"], d["zhi"]))
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 6:
        chart = paipan(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
                       int(sys.argv[4]), int(sys.argv[5]),
                       sys.argv[6] if len(sys.argv) > 6 else "男")
    else:
        chart = paipan(2009, 6, 20, 6, 0, "男")
    print(render(chart))
