# -*- coding: utf-8 -*-
"""
奇门终身盘解读（依讲义《【终生】奇门遁甲断终生命运怎么分析》）

用法：
    python qimen_life.py 1976 2 12 22 0 男

输出结构化结论，供 crosscheck.py 与紫微、八字做交叉验证。
所有判法均标注讲义出处，不自创。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("qm", os.path.join(HERE, "paipan.py"))
qm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qm)

GAN = qm.GAN
ZHI = qm.ZHI

# 十二长生起点（阳干顺行、阴干逆行）
CHANGSHENG = {
    "甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
    "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯",
}
CS_ORDER = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]

GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
GONG_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}
STAR_WX = {"天蓬": "水", "天任": "土", "天冲": "木", "天辅": "木",
           "天英": "火", "天芮": "土", "天柱": "金", "天心": "金"}
DOOR_WX = {"休门": "水", "生门": "土", "伤门": "木", "杜门": "木",
           "景门": "火", "死门": "土", "惊门": "金", "开门": "金"}
DOOR_JX = {"休门": "吉", "生门": "吉", "开门": "吉",
           "伤门": "凶", "杜门": "中", "景门": "中", "死门": "凶", "惊门": "凶"}
STAR_JX = {"天心": "吉", "天任": "吉", "天禽": "吉", "天辅": "吉",
           "天柱": "凶", "天蓬": "凶", "天芮": "凶", "天冲": "中吉", "天英": "中凶"}
GOD_JX = {"值符": "吉", "太阴": "吉", "六合": "吉", "九天": "吉", "九地": "中",
          "螣蛇": "凶", "白虎": "凶", "玄武": "凶"}

SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 财力量级映射（讲义原表：相相一百万，相旺几百万，旺相上千万，旺旺亿）
CAI_LEVEL = {
    ("旺", "旺"): ("d", "亿以上"),
    ("旺", "相"): ("c", "千万级"),
    ("相", "旺"): ("c", "千万级"),
    ("相", "相"): ("b", "百万级"),
}
CAI_DEFAULT = ("a", "百万以下")


def changsheng(gan, zhi):
    """天干在该地支的十二长生状态"""
    start = CHANGSHENG[gan]
    yang = GAN.index(gan) % 2 == 0
    d = (ZHI.index(zhi) - ZHI.index(start)) % 12
    if not yang:
        d = (-d) % 12
    return CS_ORDER[d]


def wangshuai(wx, month_wx):
    """五行在月令的旺相休囚死"""
    if wx == month_wx:
        return "旺"
    if SHENG[month_wx] == wx:
        return "相"
    if SHENG[wx] == month_wx:
        return "休"
    if KE[wx] == month_wx:
        return "囚"
    return "死"


WS_SCORE = {"旺": 4, "相": 3, "休": 2, "囚": 1, "死": 0}
CS_SCORE = {"长生": 3, "沐浴": 1, "冠带": 2, "临官": 4, "帝旺": 5,
            "衰": 1, "病": 0, "死": 0, "墓": 0, "绝": 0, "胎": 1, "养": 2}


def month_wx_of(sz):
    """月令五行（以月支本气）"""
    return ZHI_WX[sz["month_zhi"]]


def inner_palace(gong, is_yang):
    """内外盘：阳遁1-4内、6-9外；阴遁反之（中5寄）"""
    if gong == 5:
        return None
    if is_yang:
        return gong <= 4
    return gong >= 6


def analyze(y, mo, d, h, mi, gender="男", label=""):
    c = qm.paipan(y, mo, d, h, mi, label)
    sz = c["sizhu"]
    mwx = month_wx_of(sz)
    is_yang = c["dun"] == "阳遁"
    P = c["palaces"]

    def pinfo(g):
        return P[g]

    def wx_of_star(st):
        return STAR_WX.get(st, "土")

    def star_ws(g):
        st = P[g]["star"]
        if not st:
            return None
        return wangshuai(wx_of_star(st), mwx)

    def door_ws(g):
        dr = P[g]["door"]
        if not dr:
            return None
        return wangshuai(DOOR_WX[dr], mwx)

    def gong_ws(g):
        return wangshuai(GONG_WX[g], mwx)

    # ---------- 日干落宫（本人） ----------
    rig = c["yong"]["日干"]
    rg = rig["gong"] or rig["fallback_gong"]
    rp = pinfo(rg)
    rg_zhi_list = qm.GONG_ZHI.get(rg, ())
    # 遁甲：日干为甲时，以其旬首六仪代（甲午日→辛），十二长生按代干算
    pan_gan = sz["day_gan"]
    if pan_gan == "甲":
        pan_gan = qm.YI_OF_XUN[qm.xunshou_of(sz["日"])]
    cs = changsheng(pan_gan, rg_zhi_list[0]) if rg_zhi_list else "?"
    cs2 = changsheng(pan_gan, rg_zhi_list[-1]) if rg_zhi_list else "?"

    day = {
        "gan": sz["day_gan"], "pan_gan": pan_gan, "gong": rg, "palace": "%d%s" % (rg, rp["name"]),
        "dir": rp["dir"], "star": rp["star"], "door": rp["door"], "god": rp["god"],
        "earth": rp["earth"], "sky_gan": rp["sky_gan"],
        "kong": rp["kong"], "ma": rp["ma"],
        "changsheng": cs, "changsheng2": cs2,
        "gong_ws": gong_ws(rg), "star_ws": star_ws(rg), "door_ws": door_ws(rg),
        "inner": inner_palace(rg, is_yang),
    }
    # 得地/得天时/得人和/得神助
    day["de_di"] = CS_SCORE.get(cs, 0) >= 3 or WS_SCORE.get(gong_ws(rg), 0) >= 3
    day["de_tianshi"] = WS_SCORE.get(star_ws(rg) or "死", 0) >= 3
    day["de_renhe"] = WS_SCORE.get(door_ws(rg) or "死", 0) >= 3
    day["de_shenzhu"] = GOD_JX.get(rp["god"], "中") == "吉"
    n_de = sum([day["de_di"], day["de_tianshi"], day["de_renhe"], day["de_shenzhu"]])
    day["n_de"] = n_de
    day["geju"] = ("合局（上等）" if n_de == 4 else
                   "失之一二（中等）" if n_de >= 2 else
                   "完全失局（平民）")

    # ---------- 财（生门） ----------
    sheng_g = [g for g in P if P[g]["door"] == "生门"]
    cai = {}
    if sheng_g:
        sg = sheng_g[0]
        sp = P[sg]
        sw_ws = wangshuai(DOOR_WX["生门"], mwx)     # 生门自身在月令
        sg_ws = gong_ws(sg)                          # 落宫的旺衰
        key = (sg_ws, sw_ws)
        lv = CAI_LEVEL.get(key, CAI_DEFAULT)
        cai = {
            "gong": sg, "palace": "%d%s" % (sg, sp["name"]), "dir": sp["dir"],
            "door_ws": sw_ws, "gong_ws": sg_ws,
            "kong": sp["kong"], "level": lv[0], "level_text": lv[1],
            "tianpan_gan": sp["sky_gan"], "dipan_gan": sp["earth"],
            "inner": inner_palace(sg, is_yang),
            "note": "生门落%s（%s），落宫%s、月令%s → %s" % (
                "%d%s" % (sg, sp["name"]), sp["dir"], sg_ws, sw_ws, lv[1]),
        }
        # 生门与日干宫的生克
        a, b = GONG_WX[sg], GONG_WX[rg]
        if a == b:
            cai["rel"] = "比和（身生同宫或同气）— 一生安享"
        elif SHENG[a] == b:
            cai["rel"] = "生门生日干宫 — 财来找我，吃穿不愁"
        elif SHENG[b] == a:
            cai["rel"] = "日干宫生生门 — 我生财，求财费力"
        elif KE[a] == b:
            cai["rel"] = "生门克日干宫 — 有财难求"
        else:
            cai["rel"] = "日干宫克生门 — 能取财，但需主动"
    # 开休生三吉门方向
    cai["jimen"] = [{"door": P[g]["door"], "palace": "%d%s" % (g, P[g]["name"]),
                     "dir": P[g]["dir"]} for g in sorted(P) if P[g]["door"] in ("开门", "休门", "生门")]

    # ---------- 官（开门） ----------
    kai_g = [g for g in P if P[g]["door"] == "开门"]
    guan = {}
    if kai_g:
        kg = kai_g[0]
        kp = P[kg]
        a, b = GONG_WX[kg], GONG_WX[rg]
        if a == b or SHENG[a] == b:
            rel = "开门比和或生日干宫 — 一生事业发达、官运亨通"
        elif KE[a] == b:
            rel = "开门克日干宫 — 官运受压"
        elif KE[b] == a:
            rel = "日干宫克开门 — 需主动争取，空则填实时发达"
        else:
            rel = "日干宫生开门 — 为事业付出多"
        guan = {"gong": kg, "palace": "%d%s" % (kg, kp["name"]), "dir": kp["dir"],
                "star": kp["star"], "god": kp["god"], "kong": kp["kong"],
                "door_ws": door_ws(kg), "rel": rel,
                "note": "开门为事业，落%s，%s" % ("%d%s" % (kg, kp["name"]), rel)}

    # ---------- 职业（九星 + 八门） ----------
    STAR_JOB = {
        "天辅": "文化教育（合局则文教成名）", "天冲": "军警武职（合局则威镇边疆）",
        "天禽": "百官之首（管理最高位）", "天英": "文教科技（合局则栋梁之材）",
        "天柱": "公检法/外交/律师/演说", "天任": "农林水利/田庄产业",
        "天心": "医疗卫生/策划谋略", "天芮": "位高权重（但性近权谋）",
        "天蓬": "边关大将/风险投机",
    }
    DOOR_JOB = {
        "开门": "文官/开创事业", "伤门": "武官/竞技对抗", "生门": "经营致富",
        "景门": "文化作家教育家科学家", "惊门": "教师律师外交歌唱（口才类）",
        "休门": "办公室主任/秘书长/机关事务", "杜门": "保密机关/军警",
        "死门": "司法法院监狱（掌生杀）",
    }
    job = {
        "by_star": STAR_JOB.get(rp["star"], "—"),
        "by_door": DOOR_JOB.get(rp["door"], "—"),
        "star_ws": day["star_ws"], "door_ws": day["door_ws"],
        "note": "九星定行业性质、旺衰定地位（讲义「官运」节）",
    }

    # ---------- 婚姻（休门 + 六合 + 乙庚） ----------
    xiu_g = [g for g in P if P[g]["door"] == "休门"]
    liuhe_g = [g for g in P if P[g]["god"] == "六合"]
    yi_g = [g for g in P if P[g]["sky_gan"] == "乙" or P[g]["earth"] == "乙"]
    geng_g = [g for g in P if P[g]["sky_gan"] == "庚" or P[g]["earth"] == "庚"]
    mar = {"xiu_gong": xiu_g[0] if xiu_g else None,
           "liuhe_gong": liuhe_g[0] if liuhe_g else None,
           "yi_gong": yi_g[0] if yi_g else None,
           "geng_gong": geng_g[0] if geng_g else None}
    notes = []
    if mar["xiu_gong"] and mar["liuhe_gong"]:
        a, b = GONG_WX[mar["xiu_gong"]], GONG_WX[mar["liuhe_gong"]]
        if a == b or SHENG[a] == b or SHENG[b] == a:
            notes.append("休门与六合相生/比和 — 婚姻不错")
        else:
            notes.append("休门与六合相克 — 婚姻不顺")
    if P[mar["xiu_gong"]]["kong"] if mar["xiu_gong"] else False:
        notes.append("休门落空 — 婚姻不顺")
    if mar["yi_gong"] and mar["geng_gong"]:
        a, b = GONG_WX[mar["yi_gong"]], GONG_WX[mar["geng_gong"]]
        if a == b or SHENG[a] == b or SHENG[b] == a:
            notes.append("乙庚相生比和 — 婚姻家庭不错")
        else:
            notes.append("乙庚相克 — 非自由恋爱，或一方压制另一方")
        ii = (inner_palace(mar["yi_gong"], is_yang), inner_palace(mar["geng_gong"], is_yang))
        if ii[0] and ii[1]:
            notes.append("乙庚同在内盘 — 早婚")
        elif ii[0] or ii[1]:
            notes.append("乙庚一内一外 — 晚婚")
        else:
            notes.append("乙庚俱在外盘 — 晚婚")
    for g, nm in ((mar["yi_gong"], "乙"), (mar["geng_gong"], "庚")):
        if g and P[g]["door"] == "死门":
            notes.append("%s逢死门 — 婚姻不会一次，有生离死别之象" % nm)
    mar["notes"] = notes

    # ---------- 学历（天辅/天蓬/丁奇/景门） ----------
    aux_g = [g for g in P if P[g]["star"] == "天辅"]
    peng_g = [g for g in P if P[g]["star"] == "天蓬"]
    ding_g = [g for g in P if P[g]["sky_gan"] == "丁"]
    jing_g = [g for g in P if P[g]["door"] == "景门"]
    edu_notes = []
    near = []
    for g, nm in ((aux_g[0] if aux_g else None, "天辅"),
                  (peng_g[0] if peng_g else None, "天蓬"),
                  (ding_g[0] if ding_g else None, "丁奇"),
                  (jing_g[0] if jing_g else None, "景门")):
        if g is None:
            continue
        if g == rg:
            near.append(nm + "(临日干)")
        else:
            a, b = GONG_WX[g], GONG_WX[rg]
            if SHENG[a] == b:
                near.append(nm + "(生 日干宫)")
            elif SHENG[b] == a:
                edu_notes.append(nm + "被日干宫生（我生之，不主学历）")
            elif KE[a] == b:
                edu_notes.append(nm + "克日干宫")
            elif KE[b] == a:
                edu_notes.append(nm + "被日干宫克（讲义：克天辅则学历不高但知识丰富）")
    if len([x for x in near if "临日干" in x]) >= 1 or len(near) >= 2:
        edu = "有文化，必有大学学历（讲义标准）"
    elif near:
        edu = "中等偏上，学历可及大专以上"
    else:
        edu = "学历不高，但知识面可能不窄（讲义：不临而不得生）"
    edu_pack = {"level": edu, "near": near, "notes": edu_notes,
                "aux_gong": aux_g[0] if aux_g else None,
                "peng_gong": peng_g[0] if peng_g else None}

    # ---------- 健康（天芮/死门/伤门 与日干宫） ----------
    rui_g = [g for g in P if P[g]["star"] == "天芮"]
    si_g = [g for g in P if P[g]["door"] == "死门"]
    shang_g = [g for g in P if P[g]["door"] == "伤门"]
    health_notes = []
    for g, nm in ((rui_g[0] if rui_g else None, "天芮"),
                  (si_g[0] if si_g else None, "死门"),
                  (shang_g[0] if shang_g else None, "伤门")):
        if g is None:
            continue
        a, b = GONG_WX[g], GONG_WX[rg]
        if a == b or SHENG[a] == b:
            health_notes.append("%s 生/比日干宫 — 身体有弱处" % nm)
        elif KE[a] == b:
            health_notes.append("%s 克日干宫 — 健康是主要隐患" % nm)
        else:
            health_notes.append("%s 不克日干宫" % nm)
    if rui_g and si_g and rui_g[0] == si_g[0]:
        health_notes.append("天芮与死门同宫 — 得病会较重")
    health = {"notes": health_notes,
              "rui_gong": rui_g[0] if rui_g else None,
              "si_gong": si_g[0] if si_g else None,
              "shang_gong": shang_g[0] if shang_g else None}

    # ---------- 六亲 ----------
    def gong_of_gan(g):
        v = c["yong"].get(g)
        return v

    qin = {}
    for key, gname in (("父", "年干"), ("兄弟", "月干"), ("子女", "时干")):
        v = c["yong"][gname]
        g = v["gong"] or v["fallback_gong"]
        P_ = P[g] if g else None
        qin[key] = {"gan": v["gan"], "gong": g,
                    "palace": "%d%s" % (g, P_["name"]) if g else "—",
                    "star": P_["star"] if P_ else None,
                    "door": P_["door"] if P_ else None,
                    "kong": P_["kong"] if P_ else None,
                    "note": v.get("note", "")}
    # 子女特殊断：六庚临时干 或 时干+庚
    shi_g = c["yong"]["时干"]["gong"] or c["yong"]["时干"]["fallback_gong"]
    zi_notes = []
    if shi_g:
        if P[shi_g]["sky_gan"] == "庚" or P[shi_g]["earth"] == "庚":
            zi_notes.append("时干宫见庚 — 子女少而难养；庚加时干主无后代")
        if P[shi_g]["door"] == "杜门":
            zi_notes.append("时干临杜门 — 子女多武职")
        if P[shi_g]["kong"]:
            zi_notes.append("时干落空 — 子女缘薄")
    qin["子女"]["notes"] = zi_notes

    # ---------- 大运（一宫15年，从出生年支所在宫起，顺时针） ----------
    # 出生年支 → 宫
    def zhi_to_gong(z):
        for g, zs in qm.GONG_ZHI.items():
            if z in zs:
                return g
        return None
    start_g = zhi_to_gong(sz["year_zhi"])
    ring = qm.CLOCK_RING
    if start_g == 5:
        start_g = 2
    si = ring.index(start_g)
    dayun = []
    for k in range(8):
        g = ring[(si + k) % 8]
        age0, age1 = 1 + 15 * k, 15 + 15 * k
        p = P[g]
        dayun.append({
            "seg": k + 1, "ages": "%d–%d" % (age0, age1),
            "years": "%d–%d" % (y + age0 - 1, y + age1 - 1),
            "gong": g, "palace": "%d%s" % (g, p["name"]), "dir": p["dir"],
            "star": p["star"], "door": p["door"], "god": p["god"],
            "star_ws": star_ws(g), "door_ws": door_ws(g), "kong": p["kong"],
        })

    # ---------- 天命主线（星门是否伏吟/反吟） ----------
    fuyin_star = all(P[g]["star"] == qm.STAR_HOME[g] for g in ring if P[g]["star"])
    fuyin_door = all(P[g]["door"] == qm.DOOR_HOME[g] for g in ring if P[g]["door"])
    fan = []
    for g in ring:
        if P[g]["star"]:
            home = [k for k, v in qm.STAR_HOME.items() if v == P[g]["star"]][0]
            if (home + 6) % 9 == g % 9 and home != g:
                fan.append("星反吟@%d" % g)

    return {
        "chart": c,
        "sizhu": sz, "month_wx": mwx, "dun": c["dun"],
        "day": day, "cai": cai, "guan": guan, "job": job,
        "marriage": mar, "edu": edu_pack, "health": health,
        "qin": qin, "dayun": dayun,
        "fuyin": {"star": fuyin_star, "door": fuyin_door, "fan": fan},
    }


def render(a):
    c = a["chart"]
    sz = a["sizhu"]
    L = []
    L.append("=" * 74)
    L.append("奇门终身盘  %s" % (c["input"]["label"] or ""))
    L.append("四柱 %s %s %s %s   %s  %s" % (sz["年"], sz["月"], sz["日"], sz["时"], c["ju_text"], c["jieqi"]))
    L.append("-" * 74)
    d = a["day"]
    L.append("【日干落宫】%s → %d%s宫(%s)" % (d["gan"], d["gong"], a["chart"]["palaces"][d["gong"]]["name"], d["dir"]))
    L.append("   星:%s  门:%s  神:%s  天盘:%s 地盘:%s%s%s" % (
        d["star"], d["door"], d["god"], d["sky_gan"], d["earth"],
        "  ※空亡" if d["kong"] else "", "  ※马星" if d["ma"] else ""))
    L.append("   十二长生:%s/%s  宫%s 星%s 门%s" % (d["changsheng"], d["changsheng2"], d["gong_ws"], d["star_ws"], d["door_ws"]))
    L.append("   得地:%s 得天时:%s 得人和:%s 得神助:%s  → 格局：%s" % (
        "是" if d["de_di"] else "否", "是" if d["de_tianshi"] else "否",
        "是" if d["de_renhe"] else "否", "是" if d["de_shenzhu"] else "否", d["geju"]))
    L.append("-" * 74)
    if a["cai"]:
        q = a["cai"]
        L.append("【财】%s  → 量级 %s（%s）" % (q["note"], q["level"].upper(), q["level_text"]))
        L.append("   %s" % q["rel"])
        L.append("   三吉门方位：%s" % "、".join("%s %s(%s)" % (x["door"], x["palace"], x["dir"]) for x in q["jimen"]))
    if a["guan"]:
        L.append("【官】%s" % a["guan"]["note"])
        L.append("   开门宫星:%s 神:%s%s" % (a["guan"]["star"], a["guan"]["god"], "  ※空" if a["guan"]["kong"] else ""))
    L.append("【职业】九星：%s ｜ 八门：%s" % (a["job"]["by_star"], a["job"]["by_door"]))
    L.append("【婚姻】%s" % ("；".join(a["marriage"]["notes"]) or "—"))
    L.append("   休门%s 六合%s 乙%s 庚%s" % (
        a["marriage"]["xiu_gong"], a["marriage"]["liuhe_gong"],
        a["marriage"]["yi_gong"], a["marriage"]["geng_gong"]))
    L.append("【学历】%s" % a["edu"]["level"])
    L.append("   近身：%s ｜ %s" % ("、".join(a["edu"]["near"]) or "无", "；".join(a["edu"]["notes"]) or "—"))
    L.append("【健康】%s" % ("；".join(a["health"]["notes"]) or "—"))
    L.append("-" * 74)
    L.append("【六亲】")
    for k, v in a["qin"].items():
        L.append("   %-3s %s → %s 星:%s 门:%s%s%s" % (
            k, v["gan"], v["palace"], v["star"], v["door"],
            "  ※空" if v["kong"] else "", ("  " + "；".join(v.get("notes", []))) if v.get("notes") else ""))
    L.append("-" * 74)
    L.append("【大运】一宫十五年，从出生年支所在宫顺时针")
    for x in a["dayun"]:
        L.append("   %d. %-9s %-10s %d%s宫(%-4s) 星:%-3s 门:%-3s 神:%-3s%s" % (
            x["seg"], x["ages"], x["years"], x["gong"], x["palace"][-1], x["dir"],
            x["star"], x["door"], x["god"], "  ※空" if x["kong"] else ""))
    L.append("-" * 74)
    L.append("【天命格局】星伏吟:%s 门伏吟:%s %s" % (
        "是" if a["fuyin"]["star"] else "否", "是" if a["fuyin"]["door"] else "否",
        ("反吟:" + "、".join(a["fuyin"]["fan"])) if a["fuyin"]["fan"] else ""))
    return "\n".join(L)


def main():
    if len(sys.argv) < 6:
        print("用法: python qimen_life.py 年 月 日 时 分 [性别] [标识]")
        sys.exit(1)
    a = sys.argv[1:]
    y, mo, d, h, mi = map(int, a[:5])
    gender = a[5] if len(a) > 5 else "男"
    label = a[6] if len(a) > 6 else ""
    print(render(analyze(y, mo, d, h, mi, gender, label)))


if __name__ == "__main__":
    main()
