# -*- coding: utf-8 -*-
"""
时家奇门（转盘）排盘引擎
依据：01_normalized/qimen/奇门遁甲__【奇门遁甲专题】总讲义.md 第六章「起局」

九步：
 1 定四柱干支
 2 定阴阳遁（冬至→芒种 阳遁；夏至→大雪 阴遁）
 3 定三元 → 定局数（符头法：日干支回溯最近的甲日或己日，其地支定上中下元）
 4 布地盘三奇六仪（布序 戊己庚辛壬癸丁丙乙；阳遁宫号递增、阴遁宫号递减；中5寄坤2）
 5 定值符/值使（时柱旬首 → 对应六仪 → 其地盘宫的原始九星/八门）
 6 天盘：值符星落时干宫，其余按原宫环序随转；天盘干＝该星原宫的地盘干
 7 人盘：从旬首时辰数到用事时辰，阳遁顺数、阴遁逆数，值使门落该宫，其余八门随转
 8 神盘：值符神落值符星宫，阳遁顺排、阴遁逆排
 9 空亡（旬首地支前两位）、马星（时支三合）

验收样例（讲义原文）：2020-07-23 04:00 → 阴遁七局
  戊兑7 己乾6 庚中5(寄坤2) 辛巽4 壬震3 癸坤2 丁坎1 丙离9 乙艮8
  值符天辅、值使杜门；天辅落震3；值使落坤2；空亡辰巳；马星申
"""
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 六仪 ←→ 旬首
XUNSHOU = {"戊": "甲子", "己": "甲戌", "庚": "甲申", "辛": "甲午", "壬": "甲辰", "癸": "甲寅"}
YI_OF_XUN = {v: k for k, v in XUNSHOU.items()}

# 地盘布局顺序（固定）：六仪顺、三奇逆（丁丙乙）
BU_ORDER = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]

# 九星原始宫位
STAR_HOME = {1: "天蓬", 8: "天任", 3: "天冲", 4: "天辅", 9: "天英", 2: "天芮", 7: "天柱", 6: "天心"}
STAR_ORDER = ["天蓬", "天任", "天冲", "天辅", "天英", "天芮", "天柱", "天心"]  # 环序（顺时针）

# 八门原始宫位
DOOR_HOME = {1: "休门", 8: "生门", 3: "伤门", 4: "杜门", 9: "景门", 2: "死门", 7: "惊门", 6: "开门"}
DOOR_ORDER = ["休门", "生门", "伤门", "杜门", "景门", "死门", "惊门", "开门"]

# 八神
GOD_ORDER = ["值符", "螣蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]

# 九宫方位（后天八卦）
PALACE_NAME = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
PALACE_DIR = {1: "正北", 2: "西南", 3: "正东", 4: "东南", 5: "中", 6: "西北", 7: "正西", 8: "东北", 9: "正南"}
# 宫位顺时针环（飞布用）
CLOCK_RING = [1, 8, 3, 4, 9, 2, 7, 6]

# 节气 → 三元局数（上元、中元、下元）
JU_TABLE = {
    # 阳遁
    "冬至": (1, 7, 4), "惊蛰": (1, 7, 4),
    "小寒": (2, 8, 5),
    "大寒": (3, 9, 6), "春分": (3, 9, 6),
    "雨水": (9, 6, 3),
    "清明": (4, 1, 7), "立夏": (4, 1, 7),
    "立春": (8, 5, 2),
    "谷雨": (5, 2, 8), "小满": (5, 2, 8),
    "芒种": (6, 3, 9),
    # 阴遁
    "夏至": (9, 3, 6), "白露": (9, 3, 6),
    "小暑": (8, 2, 5),
    "大暑": (7, 1, 4), "秋分": (7, 1, 4),
    "立秋": (2, 5, 8),
    "寒露": (6, 9, 3), "立冬": (6, 9, 3),
    "处暑": (1, 4, 7),
    "霜降": (5, 8, 2), "小雪": (5, 8, 2),
    "大雪": (4, 7, 1),
}

YANG_JIEQI = {"冬至", "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明", "谷雨", "立夏", "小满", "芒种"}

# 马星：时支三合 → 马
MA_XING = {}
for trio, ma in (("寅午戌", "申"), ("申子辰", "寅"), ("亥卯未", "巳"), ("巳酉丑", "亥")):
    for z in trio:
        MA_XING[z] = ma


# ---------------------------------------------------------------
# 四柱
# ---------------------------------------------------------------
def sizhu(y, mo, d, h, mi):
    from lunar_python import Solar
    l = Solar.fromYmdHms(y, mo, d, h, mi, 0).getLunar()
    ec = l.getEightChar()
    return {
        "年": ec.getYear(), "月": ec.getMonth(), "日": ec.getDay(), "时": ec.getTime(),
        "lunar": l,
        "year_gan": ec.getYear()[0], "month_gan": ec.getMonth()[0],
        "day_gan": ec.getDay()[0], "time_gan": ec.getTime()[0],
        "year_zhi": ec.getYear()[1], "month_zhi": ec.getMonth()[1],
        "day_zhi": ec.getDay()[1], "time_zhi": ec.getTime()[1],
    }


def ganzhi_index(gz):
    """六十甲子序号"""
    g, z = gz[0], gz[1]
    return (GAN.index(g) * 6 - ZHI.index(z) * 5) % 60


def xunshou_of(gz):
    """该干支所在旬的旬首"""
    idx = ganzhi_index(gz)
    return gan_ganzhi_of((idx // 10) * 10)


def gan_ganzhi_of(idx):
    idx %= 60
    return GAN[idx % 10] + ZHI[idx % 12]


def prev_futou(day_gz):
    """符头法：从该日往前（含本日）找最近的甲日或己日，返回其地支"""
    idx = ganzhi_index(day_gz)
    for back in range(0, 11):
        i = (idx - back) % 60
        g = GAN[i % 10]
        if g in ("甲", "己"):
            return ZHI[i % 12]
    return None


def sanyuan(futou_zhi):
    """子午卯酉=上元；寅申巳亥=中元；辰戌丑未=下元"""
    if futou_zhi in "子午卯酉":
        return 0
    if futou_zhi in "寅申巳亥":
        return 1
    return 2


def current_jieqi(lunar, birth_dt=None):
    """当前所处节气名：按「时刻」取最近一个已过的节气（含中气）。

    ★ 不能用 lunar.getPrevJieQi(True) —— 实测该接口按"日"算，会返回出生之后的
      节气（案例008：1993-08-07 06:22 生于立秋 20:17 之前，却返回"立秋"）。
      必须遍历节气表逐条比较时刻。
    """
    import datetime as _dt
    if birth_dt is None:
        # 从 lunar 反推公历时刻
        s = lunar.getSolar()
        birth_dt = _dt.datetime(s.getYear(), s.getMonth(), s.getDay(),
                                s.getHour(), s.getMinute(), s.getSecond())
    best = None
    for name, sol in lunar.getJieQiTable().items():
        t = _dt.datetime(sol.getYear(), sol.getMonth(), sol.getDay(),
                         sol.getHour(), sol.getMinute(), sol.getSecond())
        if t <= birth_dt:
            if best is None or t > best[0]:
                best = (t, name)
    if best is None:
        jq = lunar.getPrevJieQi(True)
        return jq.getName()
    return best[1]


def ju_number(jieqi, yuan_idx):
    t = JU_TABLE.get(jieqi)
    if not t:
        return None
    return t[yuan_idx]


# ---------------------------------------------------------------
# 排盘
# ---------------------------------------------------------------
def paipan(y, mo, d, h, mi, label=""):
    sz = sizhu(y, mo, d, h, mi)
    lunar = sz["lunar"]

    jieqi = current_jieqi(lunar)
    is_yang = jieqi in YANG_JIEQI

    futou_zhi = prev_futou(sz["日"])
    yuan_idx = sanyuan(futou_zhi)
    yuan_name = ("上元", "中元", "下元")[yuan_idx]
    ju = ju_number(jieqi, yuan_idx)
    if ju is None:
        raise ValueError("无法定局：节气=%s" % jieqi)

    # ---- 4 地盘三奇六仪 ----
    earth = {}                      # 宫 → 干
    gong_of_gan = {}                # 干 → 宫
    for k, gan in enumerate(BU_ORDER):
        if is_yang:
            gong = (ju - 1 + k) % 9 + 1
        else:
            gong = (ju - 1 - k) % 9 + 1
        earth[gong] = gan
        gong_of_gan[gan] = gong

    # ---- 5 值符 / 值使 ----
    xun = xunshou_of(sz["时"])
    xun_yi = YI_OF_XUN[xun]
    xun_gong = gong_of_gan[xun_yi]
    # 中五宫无星无门，旬首落中五时寄坤二宫（与值使门、值符星的老规矩一致）
    xun_gong_eff = 2 if xun_gong == 5 else xun_gong
    zhifu_star = STAR_HOME[xun_gong_eff]
    zhishi_door = DOOR_HOME[xun_gong_eff]

    # ---- 6 天盘 ----
    # 值符星落"时干"地盘宫（中五无星，时干落中五时寄坤二）
    target_gong = gong_of_gan[sz["time_gan"]]
    if target_gong == 5:
        target_gong = 2
    # 九星随转：以值符星为基准，按 STAR_ORDER 环序依次排入宫位环
    star_at_home_gong = {STAR_HOME[g]: g for g in CLOCK_RING}
    # 值符星原宫 → 新宫 的位移（沿宫位环的步数）
    old_pos = CLOCK_RING.index(star_at_home_gong[zhifu_star])
    new_pos = CLOCK_RING.index(target_gong)
    shift = (new_pos - old_pos) % 8
    sky = {}                        # 宫 → (星, 天盘干)
    for g in CLOCK_RING:
        star = STAR_HOME[g]
        new_gong = CLOCK_RING[(CLOCK_RING.index(g) + shift) % 8]
        sky[new_gong] = {"star": star, "gan": earth[g]}   # 天盘干＝该星原宫地盘干

    # ---- 7 人盘八门 ----
    step = (ganzhi_index(sz["时"]) - ganzhi_index(xun)) % 60
    door_pos = xun_gong
    for _ in range(step):
        if is_yang:
            door_pos = door_pos % 9 + 1
        else:
            door_pos = (door_pos - 2) % 9 + 1
    # 中5寄坤2
    if door_pos == 5:
        door_pos = 2
    old_pos_d = CLOCK_RING.index(xun_gong if xun_gong != 5 else 2)
    new_pos_d = CLOCK_RING.index(door_pos)
    shift_d = (new_pos_d - old_pos_d) % 8
    doors = {}
    door_home_gong = {DOOR_HOME[g]: g for g in CLOCK_RING}
    for g in CLOCK_RING:
        door = DOOR_HOME[g]
        new_gong = CLOCK_RING[(CLOCK_RING.index(g) + shift_d) % 8]
        doors[new_gong] = door

    # ---- 8 神盘 ----
    gods = {}
    zf_gong = target_gong
    start = CLOCK_RING.index(zf_gong)
    for k, god in enumerate(GOD_ORDER):
        g = CLOCK_RING[(start + k) % 8] if is_yang else CLOCK_RING[(start - k) % 8]
        gods[g] = god

    # ---- 9 空亡 / 马星 ----
    xun_idx = ZHI.index(xun[1])
    kong = [ZHI[(xun_idx - 1) % 12], ZHI[(xun_idx - 2) % 12]]
    ma = MA_XING[sz["time_zhi"]]

    # ---- 汇总九宫 ----
    palaces = {}
    for g in range(1, 10):
        if g == 5:
            palaces[g] = {
                "gong": 5, "name": "中", "dir": "中",
                "earth": earth.get(5), "star": None, "sky_gan": None,
                "door": None, "god": None, "kong": False, "ma": False,
                "note": "中五宫寄坤二宫",
            }
            continue
        s = sky.get(g, {})
        palaces[g] = {
            "gong": g, "name": PALACE_NAME[g], "dir": PALACE_DIR[g],
            "earth": earth.get(g), "star": s.get("star"), "sky_gan": s.get("gan"),
            "door": doors.get(g), "god": gods.get(g),
            "kong": any(z in kong for z in GONG_ZHI.get(g, ())),
            "ma": (ma in GONG_ZHI.get(g, ())),
        }

    # 用神落宫（天盘干）
    # 中5宫地盘干寄坤2（讲义：中五宫阳遁寄八宫用生门，阴遁寄二宫用死门）
    sky_gan_map = {}
    for g, p in palaces.items():
        if g == 5:
            continue
        if p["sky_gan"]:
            sky_gan_map.setdefault(p["sky_gan"], []).append(g)
    if earth.get(5):
        sky_gan_map.setdefault(earth[5], []).append(2)   # 寄坤2

    def effective_gan(gz):
        """遁甲：甲不现形，以其旬首六仪代之（甲午日 → 辛）"""
        if gz[0] == "甲":
            return YI_OF_XUN[xunshou_of(gz)], True
        return gz[0], False

    yong = {}
    for label_, gz in (("年干", sz["年"]), ("月干", sz["月"]),
                       ("日干", sz["日"]), ("时干", sz["时"])):
        gan, is_dun = effective_gan(gz)
        loc = sky_gan_map.get(gan, [])
        fallback = [g for g, p in palaces.items() if p["earth"] == gan]
        note = ""
        if is_dun:
            note = "日干为甲，遁于%s（旬首%s）" % (gan, xunshou_of(gz))
        yong[label_] = {
            "raw_gan": gz[0], "gan": gan, "dun": is_dun,
            "gong": loc[0] if loc else None,
            "fallback_gong": (fallback[0] if fallback else None),
            "note": note or ("" if loc else (
                "天盘无，地盘在%d%s宫" % (fallback[0], PALACE_NAME[fallback[0]]) if fallback else "盘上无此干")),
        }

    return {
        "input": {"y": y, "mo": mo, "d": d, "h": h, "mi": mi, "label": label},
        "sizhu": sz,
        "jieqi": jieqi, "dun": "阳遁" if is_yang else "阴遁",
        "futou": futou_zhi, "yuan": yuan_name, "ju": ju,
        "ju_text": "%s%d局" % ("阳遁" if is_yang else "阴遁", ju),
        "xun": xun, "xun_yi": xun_yi, "xun_gong": xun_gong,
        "zhifu": zhifu_star, "zhishi": zhishi_door,
        "zhifu_gong": target_gong, "zhishi_gong": door_pos,
        "earth": earth, "gong_of_gan": gong_of_gan, "palaces": palaces, "yong": yong,
        "kong": kong, "ma": ma,
    }


GONG_ZHI = {
    1: ("子",),
    2: ("未", "申"),
    3: ("卯",),
    4: ("辰", "巳"),
    6: ("戌", "亥"),
    7: ("酉",),
    8: ("丑", "寅"),
    9: ("午",),
}


def render(c):
    L = []
    sz = c["sizhu"]
    L.append("=" * 72)
    L.append("时家奇门 · %s" % (c["input"]["label"] or "排盘"))
    L.append("公历 %d-%02d-%02d %02d:%02d   四柱：%s %s %s %s" % (
        c["input"]["y"], c["input"]["mo"], c["input"]["d"], c["input"]["h"], c["input"]["mi"],
        sz["年"], sz["月"], sz["日"], sz["时"]))
    L.append("节气 %s · 符头 %s日 · %s → %s" % (c["jieqi"], c["futou"], c["yuan"], c["ju_text"]))
    L.append("旬首 %s（%s） 值符【%s】 值使【%s】   空亡 %s  马星 %s" % (
        c["xun"], c["xun_yi"], c["zhifu"], c["zhishi"], "".join(c["kong"]), c["ma"]))
    L.append("-" * 72)
    L.append("%-4s %-4s %-4s %-5s %-6s %-6s %-5s %s" % ("宫", "方位", "地盘", "天盘", "九星", "八门", "八神", "标记"))
    for g in (4, 9, 2, 3, 5, 7, 8, 1, 6):
        p = c["palaces"][g]
        mark = []
        if p["kong"]:
            mark.append("空")
        if p["ma"]:
            mark.append("马")
        L.append("%-4s %-4s %-4s %-5s %-6s %-6s %-5s %s" % (
            "%d%s" % (g, p["name"]), p["dir"], p["earth"] or "-",
            p["sky_gan"] or ("-" if g != 5 else "寄2"), p["star"] or "-",
            p["door"] or "-", p["god"] or "-", "".join(mark) or ""))
    L.append("-" * 72)
    L.append("用神落宫（天盘干）：")
    for k, v in c["yong"].items():
        g = v["gong"]
        if g:
            p = c["palaces"][g]
            L.append("  %s【%s】→ %d%s宫（%s） 星:%s 门:%s 神:%s%s" % (
                k, v["gan"], g, p["name"], p["dir"], p["star"], p["door"], p["god"],
                "  ※空亡" if p["kong"] else ""))
        else:
            L.append("  %s【%s】→ %s" % (k, v["gan"], v.get("note", "天盘无此干")))
        if v.get("dun"):
            L[-1] += "  ※遁甲"
    return "\n".join(L)


def main():
    if len(sys.argv) < 6:
        print("用法: python paipan.py 年 月 日 时 分 [标识]")
        print("例:   python paipan.py 2020 7 23 4 0")
        sys.exit(1)
    a = sys.argv[1:]
    y, mo, d, h, mi = map(int, a[:5])
    label = a[5] if len(a) > 5 else ""
    print(render(paipan(y, mo, d, h, mi, label)))


if __name__ == "__main__":
    main()
