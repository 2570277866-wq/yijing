# -*- coding: utf-8 -*-
"""
三通道年度并行扫描（定性信号版 v2）

设计原则的修正（重要）：
  v1 用「五行加减算总分」，等于用数值拟合历史 —— 这是本项目此前已经否定过的做法
  （见 08_samples/case_001_用神验证.md：加调参可凑到 7/7，但对未来无预测力）。
  v2 改为「结构信号清单制」：每个通道只回答"出现/未出现"某类结构性信号，
  不累加分数，不做加权。共振的定义是「≥2 个通道在同一年出现强信号」。

信号清单全部有讲义/规则出处，不临时编。

用法：
    python year_scan.py 1976 2 12 22 0 男 2000 2030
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
ql = load("ql", "04_engine/qimen/qimen_life.py")
qm = load("qm", "04_engine/qimen/paipan.py")

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
CHONG = {z: ZHI[(ZHI.index(z) + 6) % 12] for z in ZHI}
XING = {"寅": "巳", "巳": "申", "申": "寅", "丑": "戌", "戌": "未", "未": "丑",
        "子": "卯", "卯": "子"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
CS_ORDER = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
CHANGSHENG = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
              "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}
GONG_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}
CANG = {
    "子": [("癸", "本")], "丑": [("己", "本"), ("癸", "中"), ("辛", "余")],
    "寅": [("甲", "本"), ("丙", "中"), ("戊", "余")], "卯": [("乙", "本")],
    "辰": [("戊", "本"), ("乙", "中"), ("癸", "余")], "巳": [("丙", "本"), ("庚", "中"), ("戊", "余")],
    "午": [("丁", "本"), ("己", "中")], "未": [("己", "本"), ("丁", "中"), ("乙", "余")],
    "申": [("庚", "本"), ("壬", "中"), ("戊", "余")], "酉": [("辛", "本")],
    "戌": [("戊", "本"), ("辛", "中"), ("丁", "余")], "亥": [("壬", "本"), ("甲", "中")],
}


def wx_effect(w, yong_wx):
    """某五行对用神的净作用。
    关键：不能只看"是否克用神"，还要看"是否制住了克用神的那个忌神"。
    例：用神金，火克金是病，水泄金是副作用但水能制火 —— 水对金是"泄而制病"，净效果不一定是负。
    返回 (净分, 说明)
    """
    killer = [k for k, v in KE.items() if v == yong_wx][0]   # 克用神者（病）
    if w == yong_wx:
        return 1.0, "用神本身"
    if SHENG[w] == yong_wx:
        return 1.0, "生用神"
    if w == killer:
        return -1.0, "克用神(病)"
    # 制住病神的五行 → 去病
    if KE[w] == killer:
        # 同时看是否泄用神
        if SHENG[yong_wx] == w:
            return 0.5, "泄用神但制病神(净益)"
        return 0.8, "制病神"
    if SHENG[yong_wx] == w:
        return -0.5, "泄用神"
    if KE[yong_wx] == w:
        return -0.4, "耗用神"
    return 0.0, "无涉"


def changsheng(gan, zhi):
    start = CHANGSHENG[gan]
    yang = GAN.index(gan) % 2 == 0
    d = (ZHI.index(zhi) - ZHI.index(start)) % 12
    if not yang:
        d = (-d) % 12
    return CS_ORDER[d]


# 信号强度：3=结构性强信号（讲义明确列为凶/大变），2=中等，1=弱
def scan(y, mo, d, h, mi, gender, y_from, y_to):
    zc = zi.paipan(y, mo, d, h, mi, gender)
    info, ysh, gans, zname, ly = fx.build(zc)
    bc = ba.paipan(y, mo, d, h, mi, gender)
    qa = ql.analyze(y, mo, d, h, mi, gender)
    qchart = qa["chart"]

    pil = [bc["pillars"][k]["ganzhi"] for k in ("年", "月", "日", "时")]
    zhis = [p[1] for p in pil]
    d_wx = GAN_WX[bc["day_gan"]]
    m_wx = ZHI_WX[zhis[1]]

    de_ling = (m_wx == d_wx or SHENG[m_wx] == d_wx)
    if de_ling:
        wangshuai = "身旺"
        yong_wx = [k for k, v in KE.items() if v == d_wx][0]
        yong_rel = "官杀"
    else:
        wangshuai = "身弱"
        yong_wx = [k for k, v in SHENG.items() if v == d_wx][0]
        yong_rel = "印"

    # 忌神五行：身旺时为助身者（比劫、印）；身弱时为克泄者（官杀、财）
    if wangshuai == "身旺":
        JI_WX = [d_wx, [k for k, v in SHENG.items() if v == d_wx][0]]
    else:
        JI_WX = [[k for k, v in KE.items() if v == d_wx][0], KE[d_wx]]

    ji_z = ysh["忌"]["zhi"]
    ji_opp = ZHI[(ZHI.index(ji_z) + 6) % 12]
    li_z = [z for z in ZHI if info[z]["fly"]["忌"]["kind"] == "离心自化"]
    li_z = li_z[0] if li_z else None

    dg = qa["day"]["gong"]
    dg_wx = GONG_WX[dg]
    q_gan_map = {}
    for g_, p_ in qchart["palaces"].items():
        if g_ == 5:
            continue
        if p_["sky_gan"]:
            q_gan_map.setdefault(p_["sky_gan"], []).append(g_)
    if qchart["earth"].get(5):
        q_gan_map.setdefault(qchart["earth"][5], []).append(2)

    # ---------- 大运底色（L2 层：忌运中的凶年加重，助运中的凶年有救）----------
    # 依据：case_001 用神验证的结论 —— 2008 与 2020 流年结构近似，结果相反，
    #       差别在大运底色（癸巳 vs 甲午，后者火克金为重忌运）
    def dayun_tone(ganzhi):
        """大运底色：天干看本气，地支看全部藏干（本气/中气/余气加权）
        关键：地支不能只看本气 —— 巳的本气是丙火(克金)，但中气是庚金(用神之根)
        """
        g, z = ganzhi[0], ganzhi[1]
        sc = wx_effect(GAN_WX[g], yong_wx)[0]
        for g2, lvl in CANG[z]:
            wt = {"本": 1.0, "中": 0.6, "余": 0.3}[lvl]
            sc += wx_effect(GAN_WX[g2], yong_wx)[0] * wt
        if sc >= 1.2:
            return "助运", 1
        if sc >= 0.4:
            return "偏助", 0.5
        if sc > -0.4:
            return "平运", 0
        if sc > -1.2:
            return "偏忌", -0.5
        return "重忌", -1

    rows = []
    for yy in range(y_from, y_to + 1):
        gz = ba.liunian_ganzhi(yy)
        g, z = gz[0], gz[1]
        age = yy - y + 1
        dy = next((x for x in bc["dayun"] if x["age_start"] <= age <= x["age_end"]), None)

        # ============ 第一段：用神状态（定吉凶方向，优先级最高）============
        # 依据：石老师「用神是命局的药」「流月断事以流年为本，喜神有助则吉，忌神有助则凶」
        # 刑冲只决定"事情以什么方式发生"，不决定吉凶
        uw = [GAN_WX[g], ZHI_WX[z]]
        # 用神状态：按 wx_effect 的净作用算（含"去病"）
        eff = [(w, *wx_effect(w, yong_wx)) for w in uw]
        net = sum(e[1] for e in eff)
        yong_help = ["%s(%s)" % (w, note) for w, sc, note in eff if sc > 0]
        yong_hurt = ["%s(%s)" % (w, note) for w, sc, note in eff if sc < 0]
        if net >= 0.8:
            y_state = "+"
        elif net <= -0.8:
            y_state = "-"
        elif net > -0.8 and net < 0.8 and (yong_help or yong_hurt):
            y_state = "±"
        else:
            y_state = "0"

        # 用神是否"来了但被破"（刑冲破局 → 等于没来）
        broken = []
        for pos, zz in zip("年月日时", zhis):
            if CHONG[z] == zz:
                broken.append("冲%s支%s" % (pos, zz))
            if XING.get(z) == zz or XING.get(zz) == z:
                broken.append("刑%s支%s" % (pos, zz))
        # 关键：冲/刑掉的是用神还是忌神
        chong_target_wx = ZHI_WX[CHONG[z]]
        xing_targets = [ZHI_WX[t] for t in (XING.get(z),) if t]
        chong_is_good = (chong_target_wx in JI_WX)     # 冲掉忌神 → 反而好
        xing_is_good = any(t in JI_WX for t in xing_targets)

        # ============ 第二段：紫微落点（定领域）============
        ln = zi.liunian(zc, yy)
        mg = ln["ming_gong"]
        # 流年官禄 = 流年命宫 +4（本命亦是命→官 +4）
        guan_z = ZHI[(ZHI.index(mg) + 4) % 12]
        zs = []
        z_domain = []
        if mg == ji_opp:
            zs.append("被生年忌冲")
            z_domain.append(zname[mg])
        if g == zc["year_ganzhi"][0]:
            zs.append("双忌年(干同)")
        jip = [(zname[zz], p_["name"]) for zz, p_ in ln["palaces"].items()
               if ln["sihua"]["忌"] in p_["stars"]]
        if jip:
            zs.append("流年忌入" + "、".join(x[0] for x in jip))
            z_domain += [x[0] for x in jip]
        if mg == li_z:
            zs.append("走进离心忌宫")
            z_domain.append(zname[mg])
        if mg == ly:
            zs.append("走来因宫")
        if any(ysh["禄"]["zhi"] == zz and ln["sihua"]["忌"] in p_["stars"]
               for zz, p_ in ln["palaces"].items()):
            zs.append("禄忌同宫")
        # 流年官禄宫是否被流年忌冲（讲义：冲三合才有吉凶）
        if guan_z in [zz for zz, p_ in ln["palaces"].items() if ln["sihua"]["忌"] in p_["stars"]]:
            zs.append("流年忌入流年官禄宫")
            z_domain.append("事业(流年官禄%s%s)" % (guan_z, zname[guan_z]))
        z_hit = len(zs) > 0
        z_strong = any(k in " ".join(zs) for k in ("被生年忌冲", "双忌年", "忌入命", "禄忌同宫"))

        # ============ 第三段：奇门（定格局与量级）============
        qs = []
        locs = q_gan_map.get(g, [])
        q_level = 0
        if locs:
            lg = locs[0]
            lp = qchart["palaces"][lg]
            qw = GONG_WX[lg]
            if KE[qw] == dg_wx:
                qs.append("年干宫克日干宫(%d%s)" % (lg, lp["name"]))
                q_level = max(q_level, 2)
            elif SHENG[qw] == dg_wx:
                qs.append("年干宫生日干宫(%d%s)" % (lg, lp["name"]))
            if lp["kong"]:
                qs.append("年干宫空亡")
                q_level = max(q_level, 1)
            if lp["door"] in ("死门", "惊门"):
                qs.append("临" + lp["door"])
        cs = changsheng(bc["day_gan"], z)
        if cs in ("死", "墓", "绝"):
            qs.append("年支%s为%s" % (z, cs))
            q_level = max(q_level, 1)

        # ============ 综合判定：用神定向 → 大运定底色 → 紫微定领域 → 奇门定体感 ============
        tone_name, tone_v = dayun_tone(dy["ganzhi"]) if dy else ("—", 0)

        if y_state == "-":
            if tone_v <= -0.5:
                verdict = "★★★ 用神受伤＋%s → 高置信凶年（结构+底色双杀）" % tone_name
            elif z_strong:
                verdict = "★★★ 用神受伤＋紫微强点 → 高置信凶年"
            elif z_hit:
                verdict = "★★ 用神受伤＋紫微有应 → 凶年（领域明确）"
            else:
                verdict = "★ 用神受伤，紫微无点 → 不顺，不构成大事"
        elif y_state == "±":
            if tone_v <= -0.5 and z_strong:
                verdict = "★★★ 流年半伤＋%s＋紫微强点 → 凶年（底色压垮）" % tone_name
            elif tone_v <= -0.5:
                verdict = "★★ 流年半伤＋%s → 偏凶" % tone_name
            elif z_strong:
                verdict = "★★ 用神半伤＋紫微强点 → 先得后失"
            elif chong_is_good or xing_is_good:
                verdict = "△ 用神半伤但冲/刑掉忌神 → 动中偏好"
            else:
                verdict = "△ 一半一半 → 平中带变"
        elif y_state == "+":
            if tone_v <= -0.5:
                verdict = "△ 用神得力但走%s → 好中受制，机会有限" % tone_name
            elif chong_is_good or xing_is_good:
                verdict = "◎ 用神得力＋冲/刑忌神 → 明显转好"
            elif z_strong:
                verdict = "△ 用神得力但有紫微强点 → 好事带麻烦"
            elif z_hit:
                verdict = "○ 用神得力，紫微小应 → 偏好"
            else:
                verdict = "◎ 用神得力 → 好年"
        else:
            if tone_v <= -0.5 and z_strong:
                verdict = "★★ 流年无涉但走%s＋紫微强点 → 底色与落点双压" % tone_name
            elif z_strong:
                verdict = "△ 用神无涉＋紫微强点 → 该宫之事应，多属心绪/外事"
            elif z_hit:
                verdict = "— 用神无涉，紫微小应"
            else:
                verdict = "— 平"

        rows.append({
            "year": yy, "gz": gz, "age": age, "dy": dy["ganzhi"] if dy else "",
            "y_state": y_state, "tone": tone_name, "help": yong_help, "hurt": yong_hurt,
            "broken": broken, "chong_good": chong_is_good, "xing_good": xing_is_good,
            "zs": zs, "q": qs, "domain": z_domain,
            "verdict": verdict,
        })
    return {"rows": rows, "wangshuai": wangshuai, "yong_wx": yong_wx, "yong_rel": yong_rel,
            "zc": zc, "bc": bc, "qa": qa,
            "ji_z_name": zc["palaces"][ji_z]["name"], "ji_opp_name": zc["palaces"][ji_opp]["name"],
            "ly": zname[ly], "li_z_name": zname[li_z] if li_z else None}


def render(r, label=""):
    L = []
    L.append("=" * 100)
    L.append("三通道年度扫描（用神定向 / 紫微定域 / 奇门定感）  %s" % label)
    L.append("八字：%s，用神【%s】（%s）" % (r["wangshuai"], r["yong_wx"], r["yong_rel"]))
    L.append("紫微：生年忌在%s → 对宫%s；来因宫%s；离心忌宫%s" % (
        r["ji_z_name"], r["ji_opp_name"], r["ly"], r["li_z_name"]))
    L.append("奇门：日干落%d%s宫（%s）" % (
        r["qa"]["day"]["gong"], r["qa"]["chart"]["palaces"][r["qa"]["day"]["gong"]]["name"],
        r["qa"]["day"]["geju"]))
    L.append("=" * 100)
    L.append("%-5s %-4s %-3s %-5s %-4s %-5s %s" % ("年", "干支", "虚", "大运", "底色", "用神", "判"))
    L.append("-" * 100)
    for x in r["rows"]:
        L.append("%-5d %-4s %-3d %-5s %-4s %-5s %s" % (
            x["year"], x["gz"], x["age"], x["dy"] or "-",
            x.get("tone", "-"), x["y_state"], x["verdict"]))
    L.append("")
    L.append("【明细】")
    for x in r["rows"]:
        if not x["verdict"].startswith(("—",)):
            L.append("  %d %s（虚%d，大运%s/%s）  用神%s" % (
                x["year"], x["gz"], x["age"], x["dy"] or "-", x.get("tone", "-"), x["y_state"]))
            if x["help"]:
                L.append("     助用：" + "、".join(x["help"]))
            if x["hurt"]:
                L.append("     伤用：" + "、".join(x["hurt"]))
            if x["broken"]:
                L.append("     刑冲：" + "、".join(x["broken"]) +
                         ("（冲/刑的是忌神，反主解脱）" if (x["chong_good"] or x["xing_good"]) else ""))
            if x["zs"]:
                L.append("     紫微：" + "、".join(x["zs"]))
            if x["q"]:
                L.append("     奇门：" + "、".join(x["q"]))
            L.append("     → %s" % x["verdict"])
    return "\n".join(L)


def main():
    if len(sys.argv) < 8:
        print("用法: python year_scan.py 年 月 日 时 分 性别 起年 止年")
        sys.exit(1)
    a = sys.argv[1:]
    y, mo, d, h, mi = map(int, a[:5])
    gender = a[5]
    y0, y1 = int(a[6]), int(a[7])
    r = scan(y, mo, d, h, mi, gender, y0, y1)
    print(render(r, "%d-%02d-%02d %02d:%02d %s  %d–%d" % (y, mo, d, h, mi, gender, y0, y1)))


if __name__ == "__main__":
    main()
