# -*- coding: utf-8 -*-
"""
三通道交叉验证引擎
  通道一：紫微斗数（飞星）  —— 定领域、定结构（哪宫是破口）
  通道二：四柱八字（病药法）—— 定吉凶方向、定用神强弱
  通道三：奇门遁甲（终身盘）—— 定格局、定量级（讲义有明确量化表）

设计原则（针对本项目此前反复出现的「事后挑判据」问题）：
  1. 三个通道各自独立算分，互不参考
  2. 每个域的打分只允许用「可数的硬指标」，不允许用形容词
  3. 收敛度单独输出，**不修改**任何通道的原始判断
  4. 分歧必须显式列出，禁止取平均、禁止事后调和

用法：
    python crosscheck.py 1976 2 12 22 0 男 益阳
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


zi = load("zi", "04_engine/ziwei/paipan.py")
fx = load("fx", "04_engine/ziwei/feixing.py")
ba = load("ba", "04_engine/bazi/paipan.py")
qm = load("qm", "04_engine/qimen/paipan.py")
ql = load("ql", "04_engine/qimen/qimen_life.py")

GAN = ba.GAN if hasattr(ba, "GAN") else "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
ZI_DIR = {"子": "正北", "丑": "东北", "寅": "东北", "卯": "正东", "辰": "东南", "巳": "东南",
          "午": "正南", "未": "西南", "申": "西南", "酉": "正西", "戌": "西北", "亥": "西北"}


# ===============================================================
# 通道一：紫微（飞星）
# ===============================================================
def channel_ziwei(y, mo, d, h, mi, gender):
    c = zi.paipan(y, mo, d, h, mi, gender)
    info, ysh, gans, zname, ly = fx.build(c)

    # 每宫收忌数（含生年忌）
    ji_count = {z: 0 for z in fx.ZHI}
    ji_src = {z: [] for z in fx.ZHI}
    for z, dd in info.items():
        t = dd["fly"]["忌"]["zhi"]
        if t:
            ji_count[t] += 1
            ji_src[t].append(zname[z])
    if ysh["忌"]["zhi"]:
        ji_count[ysh["忌"]["zhi"]] += 1
        ji_src[ysh["忌"]["zhi"]].append("★生年")

    # 离心自化
    zihua = {}
    for z, dd in info.items():
        for lb in ("禄", "权", "科", "忌"):
            if dd["fly"][lb]["kind"] == "离心自化":
                zihua.setdefault(z, []).append(lb)

    # 生年四化落宫
    shengnian = {}
    for lb in ("禄", "权", "科", "忌"):
        if ysh[lb]["zhi"]:
            shengnian.setdefault(ysh[lb]["zhi"], []).append(lb)

    palace_of = {}
    for z, p in c["palaces"].items():
        if p:
            palace_of[p["name"]] = z

    def zw(name):
        return palace_of.get(name)

    def empty(name):
        z = zw(name)
        return not (c["palaces"][z]["stars"] if z else [])

    def score(name):
        """该宫硬指标：收忌数×2 + 离心忌×2 + 空宫×1 - 生年吉化×1"""
        z = zw(name)
        if not z:
            return {"jishu": 0, "zihua": [], "kong": True, "ji": False, "s": 0}
        jn = ji_count[z]
        zh = zihua.get(z, [])
        zj = 2 if "忌" in zh else 0
        ji_good = len([x for x in shengnian.get(z, []) if x in ("禄", "权", "科")])
        s = jn * 2 + zj + (1 if empty(name) else 0) - ji_good
        return {"jishu": jn, "zihua": zh, "kong": empty(name),
                "ji": bool(ji_count[z]), "s": s, "src": ji_src[z] if z else []}

    chan = {}
    # 财：财帛 + 田宅
    cb, td = score("财帛"), score("田宅")
    s_cai = cb["s"] + td["s"]
    chan["财"] = {
        "score": s_cai,
        "grade": ("散" if s_cai >= 4 else "中" if s_cai >= 2 else "相对能守"),
        "detail": "财帛收%d忌%s、田宅收%d忌%s" % (
            cb["jishu"], ("+离心" + "/".join(cb["zihua"])) if cb["zihua"] else "",
            td["jishu"], ("+离心" + "/".join(td["zihua"])) if td["zihua"] else ""),
    }
    # 事业
    gl = score("官禄")
    chan["事业"] = {
        "score": gl["s"],
        "grade": ("多变受压" if gl["s"] >= 4 else "有起落" if gl["s"] >= 2 else "相对稳"),
        "detail": "官禄收%d忌%s%s" % (gl["jishu"], ("+离心" + "/".join(gl["zihua"])) if gl["zihua"] else "",
                                 "、空宫" if gl["kong"] else ""),
    }
    # 婚姻
    fq = score("夫妻")
    # 转忌链是否落到夫妻
    chain = fx.transtrop(c)
    chain_palaces = [x["palace"] for x in chain]
    hit_fq = "夫妻" in chain_palaces
    chan["婚姻"] = {
        "score": fq["s"] + (2 if hit_fq else 0),
        "grade": ("波折/刑克" if fq["s"] + (2 if hit_fq else 0) >= 4 else
                  "有波折" if fq["s"] + (2 if hit_fq else 0) >= 2 else "相对顺"),
        "detail": "夫妻收%d忌%s%s%s" % (
            fq["jishu"], ("+离心" + "/".join(fq["zihua"])) if fq["zihua"] else "",
            "、空宫" if fq["kong"] else "", "、转忌落到夫妻" if hit_fq else ""),
        "chain": chain_palaces,
    }
    # 子女
    zn = score("子女")
    chan["子女"] = {
        "score": zn["s"],
        "grade": ("缘薄" if zn["s"] >= 4 else "1–2个" if zn["s"] >= 2 else "2个以上"),
        "n_hint": 0 if zn["s"] >= 4 else 1 if zn["s"] >= 2 else 2,
        "detail": "子女收%d忌%s%s" % (zn["jishu"], ("+离心" + "/".join(zn["zihua"])) if zn["zihua"] else "",
                                 "、空宫" if zn["kong"] else ""),
    }
    # 健康
    je = score("疾厄")
    chan["健康"] = {
        "score": je["s"],
        "grade": ("弱" if je["s"] >= 4 else "中" if je["s"] >= 2 else "较强"),
        "detail": "疾厄收%d忌%s%s" % (je["jishu"], ("+离心" + "/".join(je["zihua"])) if je["zihua"] else "",
                                 "、空宫" if je["kong"] else ""),
    }
    # 格局
    nei_ji = len([1 for lb in ("禄", "权", "科") if ysh[lb]["palace"] in fx.NEI])
    ji6wai = ysh["忌"]["palace"] not in fx.NEI
    chan["格局"] = {
        "nei_good": nei_ji, "ji_in_wai": ji6wai,
        "grade": ("先天有根" if nei_ji >= 2 else "中等" if nei_ji == 1 else "先天薄"),
        "detail": "三吉化入六内%d颗；忌入六外%s" % (nei_ji, "是" if ji6wai else "否"),
        "laiyin": zname[ly],
    }
    return {"raw": c, "chan": chan, "chain": chain, "info": info, "ysh": ysh,
            "zname": zname, "gans": gans, "laiyin": zname[ly],
            "ji_count": ji_count, "zihua": zihua}


# ===============================================================
# 通道二：八字（病药法）
# ===============================================================
CANG = {
    "子": [("癸", "本")], "丑": [("己", "本"), ("癸", "中"), ("辛", "余")],
    "寅": [("甲", "本"), ("丙", "中"), ("戊", "余")], "卯": [("乙", "本")],
    "辰": [("戊", "本"), ("乙", "中"), ("癸", "余")], "巳": [("丙", "本"), ("庚", "中"), ("戊", "余")],
    "午": [("丁", "本"), ("己", "中")], "未": [("己", "本"), ("丁", "中"), ("乙", "余")],
    "申": [("庚", "本"), ("壬", "中"), ("戊", "余")], "酉": [("辛", "本")],
    "戌": [("戊", "本"), ("辛", "中"), ("丁", "余")], "亥": [("壬", "本"), ("甲", "中")],
}
GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
XING = {"寅": "巳", "巳": "申", "申": "寅", "丑": "戌", "戌": "未", "未": "丑",
        "子": "卯", "卯": "子", "辰": "辰", "午": "午", "酉": "酉", "亥": "亥"}
CHONG = {z: ZHI[(ZHI.index(z) + 6) % 12] for z in ZHI}
HE6 = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
       "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}


def channel_bazi(y, mo, d, h, mi, gender):
    b = ba.paipan(y, mo, d, h, mi, gender)
    pil = [b["pillars"][k]["ganzhi"] for k in ("年", "月", "日", "时")]
    gans = [p[0] for p in pil]
    zhis = [p[1] for p in pil]
    day_gan = b["day_gan"]
    d_wx = GAN_WX[day_gan]

    # ---------- 旺衰：按石老师「帮扶星有效性」逐项检验 ----------
    # 关键原则（取自 144/145 实战案例）：
    #   「寅木被申冲克，又被庚金盖头，故难以生身」
    #   「时干甲木坐戌土无气，帮身无力」
    #   → 数几项帮扶是错的，要检验每一项还算不算数

    def gen_root(gan, pos):
        """天干是否得根：坐支藏干同五行（本/中气）优先，其次他支通根"""
        sit = zhis[pos]
        for g2, lvl in CANG[sit]:
            if GAN_WX[g2] == GAN_WX[gan]:
                return True, "坐%s藏%s(%s)" % (sit, g2, lvl)
        for j, z in enumerate(zhis):
            if j == pos:
                continue
            for g2, lvl in CANG[z]:
                if GAN_WX[g2] == GAN_WX[gan] and lvl in ("本", "中"):
                    return True, "通根%s(%s%s)" % (z, g2, lvl)
        return False, "无根"

    def damage(z, pos):
        """该支是否被冲/刑（减力）"""
        dmg = []
        for j, other in enumerate(zhis):
            if j == pos:
                continue
            if CHONG[z] == other:
                dmg.append("冲" + other)
            if XING.get(z) == other or XING.get(other) == z:
                dmg.append("刑" + other)
            if HE6.get(z) == other:
                dmg.append("合" + other)
        return dmg

    def classify(wx):
        if wx == d_wx:
            return "比劫"
        if SHENG[wx] == d_wx:
            return "印"
        if SHENG[d_wx] == wx:
            return "食伤"
        if KE[d_wx] == wx:
            return "财"
        return "官杀"

    # 逐项评估（天干按坐支判根；地支按本气判力，被冲刑减半）
    items = []
    for i in range(4):
        g, z = gans[i], zhis[i]
        if i != 2:
            wx = GAN_WX[g]
            rooted, how = gen_root(g, i)
            dmg = damage(z, i)
            power = 1.0 if rooted else 0.3
            if dmg:
                power *= 0.6
            items.append({"pos": "年月日时"[i] + "干", "gan": g, "rel": classify(wx),
                          "rooted": rooted, "root_how": how, "damage": dmg,
                          "power": round(power, 2), "is_day": False})
        # 地支本气
        zwx = ZHI_WX[z]
        dmg = damage(z, i)
        power = 1.0
        if dmg:
            power *= 0.5
        items.append({"pos": "年月日时"[i] + "支", "gan": z, "rel": classify(zwx),
                      "rooted": True, "root_how": "本气", "damage": dmg,
                      "power": round(power, 2), "is_day": False})

    # 月令单列加权（提纲，占 40-50%）
    m_wx = ZHI_WX[zhis[1]]
    m_rel = classify(m_wx)
    de_ling = (m_rel in ("比劫", "印"))

    sup = sum(x["power"] for x in items if x["rel"] in ("比劫", "印"))
    drn = sum(x["power"] for x in items if x["rel"] in ("食伤", "财", "官杀"))
    # 有根帮扶个数 / 有根克泄耗个数
    n_sup_root = sum(1 for x in items if x["rel"] in ("比劫", "印") and x["rooted"] and not x["damage"])
    n_drn_root = sum(1 for x in items if x["rel"] in ("食伤", "财", "官杀") and x["rooted"] and not x["damage"])

    if de_ling:
        wangshuai = "身旺" if n_sup_root >= 2 else "中和偏旺"
    else:
        if n_drn_root >= 3 or (n_drn_root >= 2 and sup < drn * 0.7):
            wangshuai = "身弱"
        elif n_sup_root >= 2:
            wangshuai = "中和偏旺"
        else:
            wangshuai = "中和偏弱"

    # 各十神强度（本气/中气/余气计权 1.0/0.5/0.25，天干透出 1.0）
    def strength_of(rel_names, wx_target):
        s = 0.0
        for g in gans:
            if GAN_WX[g] == wx_target:
                s += 1.0
        for z in zhis:
            for g2, lvl in CANG[z]:
                if GAN_WX[g2] == wx_target:
                    s += {"本": 1.0, "中": 0.5, "余": 0.25}[lvl]
        return s

    WX_OF = {"比劫": d_wx, "印": None, "食伤": SHENG[d_wx], "财": KE[d_wx],
             "官杀": [k for k, v in KE.items() if v == d_wx][0]}
    # 印的五行 = 生日主的
    WX_OF["印"] = [k for k, v in SHENG.items() if v == d_wx][0]

    st = {k: strength_of(k, v) for k, v in WX_OF.items()}

    # ---------- 病药法（石老师口径）----------
    # 「先看最坏的那一个字，再找本气克制这个字的；没有才找中气，余气不能用」
    # 最坏的字 = 堵住多条出路的那个
    if "旺" in wangshuai:
        # 身旺之病：比劫/印太旺 → 堵住财、官、食伤三条路
        worst = "印" if st["印"] > st["比劫"] else "比劫"
        worst_wx = WX_OF[worst]
        yong_wx = [k for k, v in KE.items() if v == worst_wx][0]   # 克它者
    else:
        # 身弱之病：官杀/财太旺 → 压住日主
        worst = "官杀" if st["官杀"] >= st["财"] else "财"
        worst_wx = WX_OF[worst]
        # 身弱用印比生扶（克官杀的是食伤，但身弱不宜再泄）
        yong_wx = WX_OF["印"] if st["印"] >= st["比劫"] else d_wx

    # 用神四条件
    def condition(wx):
        de_time = (m_wx == wx)
        de_di = any(ZHI_WX[z] == wx for z in zhis)
        de_shi = any(GAN_WX[g] == wx for g in gans)
        # 不受伤：该五行未被强力克
        ke_wx = [k for k, v in KE.items() if v == wx][0]
        hurt = any(GAN_WX[g] == ke_wx for g in gans) or any(ZHI_WX[z] == ke_wx for z in zhis)
        return {"得时": de_time, "得地": de_di, "得势": de_shi, "不受伤": not hurt}, \
               sum([de_time, de_di, de_shi, not hurt])

    cond, n_cond = condition(yong_wx)

    # 位阶：本气 / 中气 / 余气 / 无
    def weijie(wx):
        for g in gans:
            if GAN_WX[g] == wx:
                return "本气(透干)"
        for z in zhis:
            for g2, lvl in CANG[z]:
                if GAN_WX[g2] == wx and lvl == "本":
                    return "本气(支本)"
        for z in zhis:
            for g2, lvl in CANG[z]:
                if GAN_WX[g2] == wx and lvl == "中":
                    return "中气"
        for z in zhis:
            for g2, lvl in CANG[z]:
                if GAN_WX[g2] == wx and lvl == "余":
                    return "余气"
        return "无"

    yong_wj = weijie(yong_wx)

    chan = {}
    # 财
    cai_s = st["财"]
    cai_jie = st["比劫"]
    cai = "散" if (cai_s < 1.5 or cai_jie >= 2.0) else "中" if cai_s < 2.5 else "能守"
    chan["财"] = {"score": round(cai_s - cai_jie * 0.5, 2), "grade": cai,
                  "detail": "财星强度%.2f、比劫%.2f、用神为%s(%s)" % (cai_s, cai_jie, yong_wx, yong_wj)}
    # 事业
    guan_s = st["官杀"]
    chan["事业"] = {"score": round(guan_s, 2),
                    "grade": ("有位置/压力大" if guan_s >= 2 else "无位置/靠自身" if guan_s < 1.5 else "中等"),
                    "detail": "官杀强度%.2f；用神%s" % (guan_s, yong_wx)}
    # 婚姻：男看财、女看官
    sp_target = "财" if gender == "男" else "官杀"
    sp_s = st[sp_target]
    chan["婚姻"] = {"score": round(sp_s, 2),
                    "grade": ("配偶星弱/缘薄" if sp_s < 1.2 else "中等" if sp_s < 2.2 else "配偶星强"),
                    "detail": "%s强度%.2f、位阶%s" % (sp_target, sp_s, weijie(WX_OF[sp_target]))}
    # 子女：男看官杀、女看食伤
    zn_target = "官杀" if gender == "男" else "食伤"
    zn_s = st[zn_target]
    chan["子女"] = {"score": round(zn_s, 2),
                    "grade": ("缘薄" if zn_s < 1.2 else "1–2个" if zn_s < 2.0 else "2个以上"),
                    "n_hint": (0 if zn_s < 1.2 else 1 if zn_s < 2.0 else 2),
                    "detail": "%s强度%.2f" % (zn_target, zn_s)}
    # 健康：日主受克 + 忌神强度
    ke_day = [k for k, v in KE.items() if v == d_wx][0]
    ke_s = strength_of("官杀", ke_day)
    chan["健康"] = {"score": round(ke_s, 2),
                    "grade": ("弱" if ke_s >= 2.0 else "中" if ke_s >= 1.0 else "较强"),
                    "detail": "克日主之%s强度%.2f" % (ke_day, ke_s)}
    # 格局
    chan["格局"] = {"score": n_cond, "grade": ("用神有力" if n_cond >= 3 else "用神弱" if n_cond == 2 else "用神无力"),
                    "detail": "用神%s(%s)，四条件满足%d/4" % (yong_wx, yong_wj, n_cond),
                    "yong": yong_wx, "yong_wj": yong_wj, "cond": cond,
                    "wangshuai": wangshuai, "worst": worst}

    # 大运评（用神得力与否）
    dayun = []
    for dy in b["dayun"][:9]:
        g, z = dy["ganzhi"][0], dy["ganzhi"][1]
        gw, zw = GAN_WX[g], ZHI_WX[z]
        sc = 0
        for w in (gw, zw):
            if w == yong_wx or SHENG[w] == yong_wx:
                sc += 1
            elif KE[w] == yong_wx or KE[yong_wx] == w:
                sc -= 1
        dayun.append({"ganzhi": dy["ganzhi"], "ages": "%d–%d" % (dy["age_start"], dy["age_end"]),
                      "years": "%d–%d" % (dy["year_start"], dy["year_start"] + 9),
                      "score": sc, "grade": "助用" if sc >= 1 else "平" if sc == 0 else "伤用"})

    return {"raw": b, "chan": chan, "yong_wx": yong_wx, "yong_wj": yong_wj,
            "cond": cond, "wangshuai": wangshuai, "worst": worst,
            "st": {k: round(v, 2) for k, v in st.items()}, "dayun": dayun,
            "pillars": pil}


# ===============================================================
# 通道三：奇门（终身盘）
# ===============================================================
def channel_qimen(y, mo, d, h, mi, gender):
    a = ql.analyze(y, mo, d, h, mi, gender)
    chan = {}
    # 财：生门量级 + 是否空 + 与日干宫关系
    cai = a["cai"]
    lv = cai.get("level", "a")
    kong = cai.get("kong", False)
    chan["财"] = {
        "score": {"a": 1, "b": 2, "c": 3, "d": 4}.get(lv, 1),
        "level": lv.upper(),
        "grade": ("散" if kong else "能守" if lv in ("c", "d") else "中"),
        "detail": "%s%s" % (cai.get("note", ""), "；生门逢空" if kong else ""),
        "rel": cai.get("rel", ""),
    }
    # 事业
    g = a["guan"]
    chan["事业"] = {
        "score": 1 if (g and "克日干" in g.get("rel", "")) else 2,
        "grade": g.get("rel", "—"),
        "detail": "%s；开门宫%s" % (g.get("note", ""), g.get("star", "")),
    }
    # 婚姻
    mn = a["marriage"]
    bad = sum(1 for x in mn["notes"] if "不顺" in x or "相克" in x or "不会一次" in x or "生离死别" in x)
    chan["婚姻"] = {
        "score": bad,
        "grade": ("波折/刑克" if bad >= 2 else "有波折" if bad == 1 else "相对顺"),
        "detail": "；".join(mn["notes"]) or "—",
    }
    # 子女
    q = a["qin"]["子女"]
    zbad = len(q.get("notes", []))
    chan["子女"] = {"score": zbad,
                    "grade": ("缘薄" if zbad >= 2 else "1–2个" if zbad == 1 else "2个以上"),
                    "n_hint": 0 if zbad >= 2 else 1 if zbad == 1 else 2,
                    "detail": "%s%s" % (q["palace"], "；" + "；".join(q["notes"]) if zbad else "")}
    # 健康
    hb = sum(1 for x in a["health"]["notes"] if "克日干宫" in x or "弱处" in x or "较重" in x)
    chan["健康"] = {"score": hb,
                    "grade": ("弱" if hb >= 2 else "中" if hb == 1 else "较强"),
                    "detail": "；".join(a["health"]["notes"]) or "—"}
    # 格局
    d_ = a["day"]
    chan["格局"] = {
        "score": d_["n_de"],
        "grade": d_["geju"],
        "detail": "日干落%d%s宫，得地%s/天时%s/人和%s/神助%s（%d/4）" % (
            d_["gong"], a["chart"]["palaces"][d_["gong"]]["name"],
            "是" if d_["de_di"] else "否", "是" if d_["de_tianshi"] else "否",
            "是" if d_["de_renhe"] else "否", "是" if d_["de_shenzhu"] else "否", d_["n_de"]),
    }
    return {"raw": a, "chan": chan, "day": a["day"], "dayun": a["dayun"],
            "job": a["job"], "edu": a["edu"]}


# ===============================================================
# 收敛计算
# ===============================================================
def converge(ozw, obz, oqm):
    """三通道对同一域的判断，判是否指向同一结论。
    返回 (收敛度, 一致方向说明, 分歧说明)"""
    out = {}
    domains = ["财", "事业", "婚姻", "子女", "健康", "格局"]

    # 秩序化：把各通道的档位映射到一条「好→坏」的刻度上
    def lvl_cai(ch, v):
        g = v.get("grade", "")
        return {"能守": 3, "相对能守": 3, "中": 2, "散": 1}.get(g, 2)

    def lvl_shi(ch, v):
        g = v.get("grade", "")
        if ch == "ziwei":
            return {"相对稳": 3, "有起落": 2, "多变受压": 1}.get(g, 2)
        if ch == "bazi":
            return {"有位置/压力大": 2, "中等": 2, "无位置/靠自身": 1}.get(g, 2)
        return 2

    def lvl_hun(ch, v):
        g = v.get("grade", "")
        return {"相对顺": 3, "有波折": 2, "波折/刑克": 1, "配偶星强": 3, "中等": 2, "配偶星弱/缘薄": 1}.get(g, 2)

    def lvl_zn(ch, v):
        return v.get("n_hint", 1)

    def lvl_jk(ch, v):
        g = v.get("grade", "")
        return {"较强": 3, "中": 2, "弱": 1}.get(g, 2)

    def lvl_gj(ch, v):
        s = v.get("score", 0)
        if ch == "ziwei":
            return {"先天有根": 3, "中等": 2, "先天薄": 1}.get(v.get("grade", ""), 2)
        if ch == "bazi":
            return {"用神有力": 3, "用神弱": 2, "用神无力": 1}.get(v.get("grade", ""), 2)
        return 3 if s >= 3 else 2 if s >= 2 else 1

    fns = {"财": lvl_cai, "事业": lvl_shi, "婚姻": lvl_hun,
           "子女": lvl_zn, "健康": lvl_jk, "格局": lvl_gj}

    for dm in domains:
        vals = {}
        for ch, o in (("ziwei", ozw), ("bazi", obz), ("qimen", oqm)):
            if dm in o["chan"]:
                vals[ch] = fns[dm](ch, o["chan"][dm])
        if len(vals) < 3:
            continue
        vs = list(vals.values())
        spread = max(vs) - min(vs)
        if spread == 0:
            conv, note = 3, "三通道完全一致"
        elif spread == 1:
            conv, note = 2, "三通道同侧（两两相邻）"
        else:
            conv, note = 1, "三通道分歧"

        # 区分「真矛盾」与「不同层面」：
        # 若各通道说的不是同一维度（如一个说"有资源"、一个说"用不动"），标为互补而非矛盾
        kinds = {}
        for ch, v in (("ziwei", ozw["chan"].get(dm, {})), ("bazi", obz["chan"].get(dm, {})),
                      ("qimen", oqm["chan"].get(dm, {}))):
            kinds[ch] = v.get("grade", "-")
        mer = ""
        if conv == 1:
            # 格局域：紫微看"资源归属"、八字看"用神力量"、奇门看"配置合局"，本来就是三个维度
            if dm == "格局":
                mer = "互补而非矛盾：三者说的是不同维度（资源归属 / 用神力量 / 宫位配置）"
            elif dm == "事业":
                mer = "互补而非矛盾：紫微看宫位吉凶、八字看有无官位、奇门看需否主动"
        out[dm] = {"vals": vals, "spread": spread, "conv": conv, "note": note,
                   "merge": mer, "grades": kinds}
    return out


# ===============================================================
# 渲染
# ===============================================================
def run(y, mo, d, h, mi, gender, place=""):
    ozw = channel_ziwei(y, mo, d, h, mi, gender)
    obz = channel_bazi(y, mo, d, h, mi, gender)
    oqm = channel_qimen(y, mo, d, h, mi, gender)
    conv = converge(ozw, obz, oqm)

    L = []
    L.append("=" * 88)
    L.append("三通道交叉验证   %s  %d-%02d-%02d %02d:%02d  %s  %s" % (
        place, y, mo, d, h, mi, gender, ""))
    L.append("=" * 88)
    L.append("通道一 紫微（飞星）  来因宫：%s   转忌链：%s" % (
        ozw["laiyin"], " → ".join(ozw["chain"][i]["palace"] for i in range(len(ozw["chain"])))))
    L.append("通道二 八字（病药法）%s  最坏的字：%s  用神：%s（%s）  四条件 %d/4" % (
        obz["wangshuai"], obz["worst"], obz["yong_wx"], obz["yong_wj"],
        sum(obz["cond"].values())))
    L.append("通道三 奇门（终身盘）%s  日干落%d%s宫  格局：%s" % (
        oqm["raw"]["chart"]["ju_text"], oqm["day"]["gong"],
        oqm["raw"]["chart"]["palaces"][oqm["day"]["gong"]]["name"], oqm["day"]["geju"]))
    L.append("")

    L.append("%-6s %-30s %-30s %-30s %-6s %s" % ("域", "紫微", "八字", "奇门", "收敛", "判"))
    L.append("-" * 88)
    for dm in ("格局", "财", "事业", "婚姻", "子女", "健康"):
        if dm not in conv:
            continue
        z = ozw["chan"].get(dm, {})
        b = obz["chan"].get(dm, {})
        q = oqm["chan"].get(dm, {})
        cv = conv[dm]
        tag = {3: "★★★", 2: "★★", 1: "★"}[cv["conv"]]
        L.append("%-6s %-30s %-30s %-30s %-6s %s" % (
            dm,
            "%s(%s)" % (z.get("grade", "-"), z.get("detail", "")[:16]),
            "%s(%s)" % (b.get("grade", "-"), b.get("detail", "")[:16]),
            "%s(%s)" % (q.get("grade", "-"), q.get("detail", "")[:16]),
            tag, cv["note"]))
    L.append("-" * 88)
    L.append("")
    L.append("【详细依据】")
    for dm in ("格局", "财", "事业", "婚姻", "子女", "健康"):
        if dm not in conv:
            continue
        L.append("  ── %s（收敛度 %d/3）" % (dm, conv[dm]["conv"]))
        for ch, o in (("紫微", ozw), ("八字", obz), ("奇门", oqm)):
            v = o["chan"].get(dm, {})
            L.append("     %-4s 评分%s  %s ｜ %s" % (
                ch, v.get("score", "-"), v.get("grade", "-"), v.get("detail", "")))
        if conv[dm]["conv"] <= 2:
            L.append("     ⚠ %s：%s" % (conv[dm]["note"],
                                       conv[dm].get("merge") or "需人工判断是真矛盾还是不同层面"))

    # 三套大运并列
    L.append("")
    L.append("【三套大运并列（用于找「同时转向」的年份）】")
    L.append("  %-8s %-16s %-16s %-16s" % ("虚岁", "紫微大限", "八字大运", "奇门大运(一宫15年)"))
    for age in range(1, 91, 5):
        zx = next((d for d in ozw["raw"]["daxian"] if d["age_start"] <= age <= d["age_end"]), None)
        by = next((d for d in obz["raw"]["dayun"] if d["age_start"] <= age <= d["age_end"]), None)
        qy = next((d for d in oqm["dayun"] if
                   int(d["ages"].split("–")[0]) <= age <= int(d["ages"].split("–")[1])), None)
        L.append("  %-8d %-16s %-16s %-16s" % (
            age,
            "%s(%s)" % (zx["palace"], zx["zhi"]) if zx else "-",
            "%s" % by["ganzhi"] if by else "-",
            "%s %s/%s" % (qy["palace"], qy["star"], qy["door"]) if qy else "-"))

    return "\n".join(L), {"ziwei": ozw, "bazi": obz, "qimen": oqm, "conv": conv}


def main():
    if len(sys.argv) < 6:
        print("用法: python crosscheck.py 年 月 日 时 分 性别 [地点]")
        sys.exit(1)
    a = sys.argv[1:]
    y, mo, d, h, mi = map(int, a[:5])
    gender = a[5] if len(a) > 5 else "男"
    place = a[6] if len(a) > 6 else ""
    text, _ = run(y, mo, d, h, mi, gender, place)
    print(text)


if __name__ == "__main__":
    main()
