# -*- coding: utf-8 -*-
"""
判据推理引擎（把判据分支写成可执行代码，输出候选结论 + 置信度）

设计原则（必须遵守）：
    这里【不】做自由推理。每一条判定都严格对应《取用神操作细则》里的
    某一条分支，分支条件是什么，就走什么结论。走不通就标"需人工判断"。

    置信度定义：
        高    —— 判据有明确阈值、事实清晰（如「官杀运 0 步」）
        中高  —— 分支明确，但依赖 1 个可核验的判断点
        中    —— 分支对，但关键点多，需人工确认
        低    —— 只列事实，不下结论

输出统一结构：
    {
      "conclusion": "候选结论",
      "confidence": "高/中高/中/低",
      "branch": "走了哪条判据分支",
      "evidence": ["事实1", "事实2"],
      "need_check": ["需你确认的点"],
      "rule_keywords": ["检索判据用的关键词"],
    }
"""

from wangsai import GAN_WUXING, ZHI_BENQI

# 五行关系
SHENG_ME = {"木": "水", "火": "木", "土": "火", "金": "土", "水": "金"}   # 生我者
WO_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}   # 我生者
WO_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}      # 我克者
KE_ME = {"木": "金", "金": "火", "火": "水", "水": "土", "土": "木"}      # 克我者

# 地支六冲
CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申", "申": "寅",
         "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}
# 三刑（简化）
XING = {"寅": ["巳", "申"], "巳": ["寅", "申"], "申": ["寅", "巳"],
        "丑": ["戌", "未"], "戌": ["丑", "未"], "未": ["丑", "戌"],
        "子": ["卯"], "卯": ["子"]}

ORDER = ["年", "月", "日", "时"]

# 十神取象（第132节）
ZHIYE_XIANG = {
    "正印": "教育、文化、行政、文职、研究（靠资历与文书）",
    "偏印": "专门技术、医疗、玄学、设计、偏门专业",
    "食神": "技艺、餐饮、创作、口才、专业服务（靠才华与表达）",
    "伤官": "技术、艺术、口才、律师、演艺（靠技艺对抗规矩）",
    "正财": "财务、经营、稳定生意、受雇取薪",
    "偏财": "经商、投资、销售、中介、流动财",
    "正官": "体制、公职、管理、名份岗位",
    "七杀": "实权、管理、军警、竞争性行业、压力岗位",
    "比肩": "合伙、同业、技术工、竞争性行业",
    "劫财": "合伙、销售、劳务、需拼搏的行业",
}


def _zhi_wx(zhi):
    """地支本气的五行。"""
    return GAN_WUXING.get(ZHI_BENQI.get(zhi, ""), "")


def liuqin_wx(day_wx):
    """日主五行 → 六亲/十神类别的五行。"""
    return {
        "印": SHENG_ME[day_wx],
        "食伤": WO_SHENG[day_wx],
        "财": WO_KE[day_wx],
        "官杀": KE_ME[day_wx],
        "比劫": day_wx,
    }


def _benqi_hits(bazi, wx):
    """该五行在地支本气中出现的位置（第8节：日主为金时，戌未燥土不算土根）。"""
    hits = []
    day_wx = bazi["day_wuxing"]
    for lb in ORDER:
        zhi = bazi["pillars"][lb]["zhi"]
        bq = ZHI_BENQI.get(zhi)
        if bq and GAN_WUXING.get(bq) == wx:
            if day_wx == "金" and wx == "土" and zhi in ("戌", "未"):
                continue  # 燥土不生金
            hits.append("%s支%s(本气%s)" % (lb, zhi, bq))
    return hits


def _tiangan_hits(bazi, wuxing_names):
    """该五行在天干透出的位置（按十神名过滤）。"""
    hits = []
    for lb in ORDER:
        p = bazi["pillars"][lb]
        if lb == "日":
            continue
        if p["shishen"] in wuxing_names:
            hits.append("%s干%s(%s)" % (lb, p["gan"], p["shishen"]))
    return hits


def has_tou(bazi, shishen_names):
    return bool(_tiangan_hits(bazi, shishen_names))


def count_yun(bazi, shishen_names, max_age=59):
    """数大运（婚龄期 0–59 岁）里有几步该十神运。返回 (步数, 明细)。

    注意：细则案例 008c/009 明确「0–59 岁」数官杀运，60 岁后的不算婚缘窗口
    （1993岳阳女若算到 70 岁会多数 2 步，误把未婚判成晚成）。
    """
    steps = []
    for d in bazi["dayun"]:
        if d["age_start"] > max_age:
            break
        if d["shishen"] in shishen_names:
            steps.append("%d-%d岁 %s（%s）" % (d["age_start"], d["age_end"],
                                              d["ganzhi"], d["shishen"]))
    return len(steps), steps


def ri_zhi_po(bazi):
    """日支（婚姻宫）是否被其他三支冲/刑。返回 (被冲, 冲者, 被刑, 刑者)。"""
    rz = bazi["pillars"]["日"]["zhi"]
    foe = CHONG.get(rz)
    xing_foes = XING.get(rz, [])
    chong_hits, xing_hits = [], []
    for lb in ORDER:
        if lb == "日":
            continue
        oz = bazi["pillars"][lb]["zhi"]
        if oz == foe:
            chong_hits.append("%s支%s" % (lb, oz))
        if oz in xing_foes:
            xing_hits.append("%s支%s" % (lb, oz))
    return bool(chong_hits), chong_hits, bool(xing_hits), xing_hits


# ============ 用神（病药法） ============
def judge_yongshen(ws, bazi):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)

    # 五行计数（干支各算1，本气加权）
    # 注意第8节铁律：燥土不生金——日主为金时，戌/未的土不算印（不计数）
    dist = {}
    for lb in ORDER:
        p = bazi["pillars"][lb]
        dist[p["gan_wuxing"]] = dist.get(p["gan_wuxing"], 0) + 1
        bq = ZHI_BENQI.get(p["zhi"])
        if bq:
            wx = GAN_WUXING[bq]
            if day_wx == "金" and wx == "土" and p["zhi"] in ("戌", "未"):
                continue  # 燥土不生金，不计入
            dist[wx] = dist.get(wx, 0) + 1

    dist_sorted = sorted(dist.items(), key=lambda x: -x[1])
    strongest = dist_sorted[0] if dist_sorted else ("", 0)
    strong = "强" in ws["verdict"]

    # 月令五行（用于判断「印旺为病」）
    month_zhi = bazi["pillars"]["月"]["zhi"]
    m_wx = GAN_WUXING.get(ZHI_BENQI.get(month_zhi, ""), "")

    ev = ["五行计数（干支+本气）：%s" % "，".join("%s%d" % (k, v) for k, v in dist_sorted)]
    need = []

    if strong:
        yin_cnt = dist.get(lq["印"], 0)
        bijie_cnt = dist.get(lq["比劫"], 0)

        # ★ 印比皆旺 → 病在两可之间（1975用火泄木、2019用金克木，结构极似，
        #   机械无法定点）→ 摆出双候选，交人工定点，绝不硬猜
        if yin_cnt >= 2 and bijie_cnt >= 2:
            cai_h = _benqi_hits(bazi, lq["财"]); cai_t = has_tou(bazi, ["正财", "偏财"])
            ss_h = _benqi_hits(bazi, lq["食伤"]); ss_t = has_tou(bazi, ["食神", "伤官"])
            return {
                "conclusion": "身强、印比皆旺 → 病有两处：①印旺→取财（%s）制印；②比劫旺→取食伤（%s）泄秀。需你据调候/格局二选一"
                              % (lq["财"], lq["食伤"]),
                "confidence": "中（结构两可，需人工定点）",
                "branch": "身强 + 印比皆旺（印%d、比劫%d）→ 病在两可之间" % (yin_cnt, bijie_cnt),
                "evidence": ev + [
                    "印（%s）计数 %d；比劫（%s）计数 %d" % (lq["印"], yin_cnt, lq["比劫"], bijie_cnt),
                    "财（%s）：本气%s；%s" % (lq["财"], "、".join(cai_h) or "无", "透干" if cai_t else "不透"),
                    "食伤（%s）：本气%s；%s" % (lq["食伤"], "、".join(ss_h) or "无", "透干" if ss_t else "不透"),
                ],
                "need_check": ["★核心判断点：病在「印」还是「比劫」？——看月令当令者；若印生比劫、比劫更旺，则病在比劫（用食伤泄）",
                               "再看食伤与财哪一方「有本气根或透干有根」，取真有气者；仅透而无根（坐绝）不算有气",
                               "冬生水冷金寒/夏生火炎土燥时，调候优先（第54节）"],
                "rule_keywords": ["病药", "印", "比劫", "用神"],
            }

        # 印旺为主（印明显多于比劫）→ 病在印，取财制印
        if yin_cnt >= 3 and bijie_cnt < 2:
            cai_h = _benqi_hits(bazi, lq["财"]); cai_t = has_tou(bazi, ["正财", "偏财"])
            if not cai_h and not cai_t:
                return {
                    "conclusion": "身强印旺为病 → 当取财（%s）制印，但财星本气不现、不透 → 用神不现，须等财/金运通关" % lq["财"],
                    "confidence": "中高",
                    "branch": "身强 + 印旺（月令印或印多）→ 病在印 → 本气克印者为财",
                    "evidence": ev + ["印计数 %d，月令%s" % (yin_cnt, m_wx),
                                      "财（%s）本气：%s；%s" % (lq["财"], "、".join(cai_h) or "无",
                                                             "透干" if cai_t else "不透")],
                    "need_check": ["用神不现，需查大运何时走财运（金）引动",
                                   "若财在中气得根，可作次等用神（等运升级）"],
                    "rule_keywords": ["病药", "印旺", "财", "用神"],
                }
            return {
                "conclusion": "身强印旺为病 → 用神：财（%s）制印" % lq["财"],
                "confidence": "中高",
                "branch": "身强 + 印旺 → 病在印 → 财克印为用",
                "evidence": ev + ["财（%s）本气：%s；%s" % (lq["财"], "、".join(cai_h) or "无",
                                                        "透干" if cai_t else "不透")],
                "need_check": ["财是否被比劫夺（身强比劫旺则财易被分）"],
                "rule_keywords": ["病药", "印旺", "财", "用神"],
            }

        ke_candidates = []
        for name, wx in (("食伤", lq["食伤"]), ("财", lq["财"]), ("官杀", lq["官杀"])):
            hits = _benqi_hits(bazi, wx)
            tou = has_tou(bazi, {"食伤": ["食神", "伤官"], "财": ["正财", "偏财"],
                                 "官杀": ["正官", "七杀"]}[name])
            if hits or tou:
                ke_candidates.append((name, wx, hits, tou))
        if ke_candidates:
            # 优先"透干且有本气根"的
            best = sorted(ke_candidates, key=lambda x: (x[3], len(x[2])), reverse=True)[0]
            concl = "用神方向：%s（%s）——泄耗身旺之气" % (best[0], best[1])
            conf = "中高"
            branch = "身强 → 病在比劫/印，取食伤/财/官杀泄耗"
            ev.append("可用方向：%s" % "；".join(
                "%s(%s)%s%s" % (n, w, "，本气在" + "、".join(h) if h else "，无本气根",
                                "，透干" if t else "") for n, w, h, t in ke_candidates))
            need.append("具体取哪一字（食伤/财/官杀三选一）需你据调候与格局定")
        else:
            concl = "身旺无依（食伤/财/官杀俱弱）"
            conf = "中"
            branch = "身强 → 泄耗克三方向皆弱"
    else:
        # 身弱：优先印化杀 → 无印则食伤制杀 → 再则比劫帮身（第48节）
        yin_hits = _benqi_hits(bazi, lq["印"])
        yin_tou = has_tou(bazi, ["正印", "偏印"])
        gs_hits = _benqi_hits(bazi, lq["官杀"])
        gs_tou = has_tou(bazi, ["正官", "七杀"])
        ss_hits = _benqi_hits(bazi, lq["食伤"])
        ss_tou = has_tou(bazi, ["食神", "伤官"])
        bijie_hits = _benqi_hits(bazi, lq["比劫"])

        if yin_hits:
            concl = "用神方向：印（%s）——化杀生身，最上" % lq["印"]
            conf = "中高"
            branch = "身弱 → 印有本气根，为用（第48节：印化杀最美）"
            ev.append("印本气：%s" % "、".join(yin_hits))
            need.append("印是否被合冲克（如被财克、被合化）需你核验")
        elif yin_tou:
            concl = "用神方向：印（%s）——化杀生身（但印仅透干、无本气根，力弱）" % lq["印"]
            conf = "中"
            branch = "身弱 → 印透干但无本气根"
            ev.append("印：透干，本气层无根（仅中气/余气）")
            need.append("★若印弱「化杀无力」，应改取食伤制杀（第48节）——参见1973男：癸印坐丑无本气，实取丙火")
            need.append("印是否被合冲克需你核验")
        elif gs_hits or gs_tou:
            concl = "用神方向：食伤（%s）——制官杀护身（无印，第48节「局中无印，则以食伤制杀」）" % lq["食伤"]
            conf = "中高"
            branch = "身弱 + 无印 + 官杀旺 → 食伤制杀（治本）"
            ev.append("官杀：本气%s、%s" % ("、".join(gs_hits) or "无", "透干" if gs_tou else "不透"))
            ev.append("食伤：本气%s、%s" % ("、".join(ss_hits) or "无", "透干" if ss_tou else "不透"))
            need.append("食伤是否有力制杀（有无根、是否被印克）需你确认")
        elif bijie_hits:
            concl = "用神方向：比劫（%s）——帮身" % lq["比劫"]
            conf = "中"
            branch = "身弱 + 无印 + 无官杀 → 比劫帮身"
            ev.append("比劫本气：%s" % "、".join(bijie_hits))
        else:
            concl = "身弱无靠（印、官杀、比劫俱无力），需看是否成从格"
            conf = "低"
            branch = "身弱 → 各方向皆弱"
            need.append("是否成从格（从财/从杀），不走扶抑，需你判断")

    return {
        "conclusion": concl, "confidence": conf, "branch": branch,
        "evidence": ev, "need_check": need,
        "rule_keywords": ["病药", "本气", "取用神"],
    }


# ============ 学历（第79/80节三分支） ============
def judge_xueli(ws, bazi):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)
    strong = "强" in ws["verdict"]

    yin_h = _benqi_hits(bazi, lq["印"])
    gs_h = _benqi_hits(bazi, lq["官杀"])
    ss_h = _benqi_hits(bazi, lq["食伤"])
    yin_t = has_tou(bazi, ["正印", "偏印"])
    gs_t = has_tou(bazi, ["正官", "七杀"])
    ss_t = has_tou(bazi, ["食神", "伤官"])

    ev = [
        "印：本气%s、%s" % ("、".join(yin_h) or "无", "透干" if yin_t else "不透"),
        "官杀：本气%s、%s" % ("、".join(gs_h) or "无", "透干" if gs_t else "不透"),
        "食伤：本气%s、%s" % ("、".join(ss_h) or "无", "透干" if ss_t else "不透"),
    ]
    need = []

    if strong:
        branch = "身强 → 看官杀/食伤（第79节：身强先看官食，印是忌不看印）"
        if (gs_t and gs_h) or (ss_t and ss_h):
            concl = "学历偏高（本科以上）——官杀或食伤透而有根"
            conf = "中高"
        elif not gs_h and not ss_h and not gs_t and not ss_t:
            concl = "学历偏低——身旺无依，官食俱弱（第79节「所学无法表达、考试常发挥失常」）"
            conf = "中高"
        else:
            concl = "学历中等——官食一旺一弱，具体看哪一路先得运"
            conf = "中"
            if (gs_h or gs_t) and (ss_t or ss_h):
                concl += "；但官食两象并见（官有根+食伤透/有根），可上探一档（参2000男：清华本硕博）"
                conf = "中"
        need.append("第一、二步大运是喜用还是忌神（第79节列为高低关键）")
    else:
        branch = "身弱 → 看印（第79节）"
        if yin_h and yin_t:
            concl = "学历偏高——印为用，得根又透干"
            conf = "中高"
            need.append("印是否被克（如被财克）：若被克但有杀来生印，反走「杀印相生」为高")
        elif not yin_h and not yin_t:
            # 无印：先看「官杀透且有本气根」→ 主功名（1989开封女：官己透+戌本气戊土 → 研究生）
            if gs_t and gs_h:
                concl = "学历偏高（研究生档）——无印，但官杀透且有本气根，主功名（参1989开封女：研究生）"
                conf = "中高"
                need.append("官杀是否被食伤制太过（制过则功名打折）")
            else:
                ss_ok = ss_t or bool(ss_h)
                if ss_ok and (gs_t or gs_h):
                    concl = "学历中上（本科以上）——无印，走「食伤制杀」（参2005男：211本科）"
                    conf = "中高"
                    need.append("食伤是否真能制住官杀（需看食伤与官杀的力量对比）")
                elif ss_ok:
                    concl = "学历中等——无印，仅有食伤泄秀，靠才华非功名"
                    conf = "中"
                else:
                    concl = "学历偏低——无印无替代通道"
                    conf = "中"
        else:
            concl = "学历中等——印弱（有而不旺）"
            conf = "中"
        need.append("印的根是否「燥不生」（如土印坐燥土不生金，见第8节）")

    return {
        "conclusion": concl, "confidence": conf, "branch": branch,
        "evidence": ev, "need_check": need,
        "rule_keywords": ["学历", "印", "官杀", "食伤"],
    }


# ============ 婚姻（第13节：先数官杀运） ============
def judge_hunyin(ws, bazi, gender):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)

    if gender == "女":
        spouse_wx = lq["官杀"]
        spouse_names = ["正官", "七杀"]
        star_label = "夫星（官杀）"
    else:
        spouse_wx = lq["财"]
        spouse_names = ["正财", "偏财"]
        star_label = "妻星（财）"

    n_yun, yun_detail = count_yun(bazi, spouse_names)
    star_h = _benqi_hits(bazi, spouse_wx)
    star_t = has_tou(bazi, spouse_names)
    chonged, chong_by, xinged, xing_by = ri_zhi_po(bazi)

    palace_note = "未被冲"
    if chonged:
        palace_note = "被%s冲" % "、".join(chong_by)
    if xinged:
        palace_note += ("；并被%s刑" % "、".join(xing_by)) if palace_note != "未被冲" else "被%s刑" % "、".join(xing_by)

    ev = [
        "%s本气：%s；%s" % (star_label, "、".join(star_h) or "无", "透干" if star_t else "不透"),
        "大运中%s运：%d 步%s" % (star_label.split("（")[0], n_yun,
                              ("（" + "；".join(yun_detail) + "）") if yun_detail else ""),
        "婚姻宫（日支%s）：%s" % (bazi["pillars"]["日"]["zhi"], palace_note),
    ]
    need = ["大运/流年是否来「合」解冲（合解冲则婚成，第13.2节）"]
    if gender == "男":
        need.append("★男命「数财星运」的 0/1/2 步阈值，主要据女命官杀运案例归纳，"
                    "可靠性低于女命，务必结合现实判断（如1975男判0步但实际已婚）")

    # 第13.3节：先数官杀运，再看宫
    if n_yun == 0:
        if gender == "男":
            # 男命「数财星运」阈值据女命归纳，可靠性低：0步不判「不成」，判「偏晚」
            concl = "婚缘偏晚（70岁前无一步财星运；男命此判据偏弱，多为晚婚/须主动争取，不宜判「不成」）"
            conf = "中"
            branch = "数财星运=0步 + 男命判据可靠性低 → 判偏晚（不判不成）"
        else:
            concl = "婚缘薄，近于不成（70岁前无一步官杀运）"
            conf = "高"
            branch = "第13节最硬判据：数官杀运=0步 → 判「缘薄近于不成」，不判「晚婚」"
    elif n_yun == 1:
        concl = "晚成（窗口极窄，仅1步%s运，须抓住该运）" % star_label.split("（")[0]
        conf = "高"
        branch = "数%s运=1步 → 窗口极窄，判晚成" % star_label.split("（")[0]
        need.append("该 1 步运对夫宫是合还是冲（决定能不能落地）")
    else:
        if (star_h or star_t) and not chonged and not xinged:
            concl = "婚缘平顺（星有根有源、宫未被冲刑、%s运≥2步）" % star_label.split("（")[0]
            conf = "中高"
            branch = "数%s运≥2步 + 星有根 + 宫安 → 平顺" % star_label.split("（")[0]
        else:
            reasons = []
            if not (star_h or star_t):
                reasons.append("星弱")
            if chonged:
                reasons.append("宫被冲")
            if xinged:
                reasons.append("宫被刑")
            concl = "晚成/需经营（%s运≥2步，但%s）" % (star_label.split("（")[0],
                                                  "、".join(reasons) if reasons else "星宫不美")
            conf = "中高"
            branch = "数%s运≥2步 + 星弱/宫被冲刑 → 晚成、需经营" % star_label.split("（")[0]

    return {
        "conclusion": concl, "confidence": conf, "branch": branch,
        "evidence": ev, "need_check": need,
        "rule_keywords": ["婚姻", "夫星" if gender == "女" else "妻星", "官杀"],
    }


# ============ 职业（第17节：跟位走 + 排忌神） ============
def judge_zhiye(ws, bazi):
    """找「得位且得生」的星，且排除忌神方向。

    第17节原意 + 案例教训：
      - 1989开封女身弱，财旺但「财多身弱」，财是忌神 → 不得取财（实际教师）
      - 1993岳阳女身强，印是忌神（身强不需印生）→ 不得取印（实际销售）
      - 1993取伤官，是因为「透年干 + 坐酉有源」——「有源」是关键
    """
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)
    strong = "强" in ws["verdict"]

    # 排除忌神方向（身强忌印比；身弱忌财杀）
    exclude = {"印", "比劫"} if strong else {"财"}

    palace_rule = {"印": "月", "财": "时", "官杀": "月", "食伤": "时"}

    scores = []
    for name, names in (("印", ["正印", "偏印"]), ("食伤", ["食神", "伤官"]),
                        ("财", ["正财", "偏财"]), ("官杀", ["正官", "七杀"]),
                        ("比劫", ["比肩", "劫财"])):
        if name in exclude:
            continue
        wx = lq[name]
        score = 0
        det = []
        # 1. 透干 +3（有位）
        tou = _tiangan_hits(bazi, names)
        if tou:
            score += 3
            det.append("透干(%s)" % "、".join(tou))
        # 2. 有源（坐支生它）+3（第17节列为「高」）
        for lb in ORDER:
            if lb == "日":
                continue
            p = bazi["pillars"][lb]
            if p["shishen"] in names:
                if _zhi_wx(p["zhi"]) == SHENG_ME[wx]:
                    score += 3
                    det.append("有源(坐%s,%s生%s)" % (p["zhi"], _zhi_wx(p["zhi"]), wx))
                    break
        # 3. 坐领域宫（地支本气）+2
        pg = palace_rule.get(name)
        if pg:
            p = bazi["pillars"][pg]
            bq = ZHI_BENQI.get(p["zhi"])
            if bq and GAN_WUXING.get(bq) == wx:
                score += 2
                det.append("坐%s宫(%s本气%s)" % (pg, p["zhi"], bq))
        if score > 0:
            scores.append((name, score, det, names))

    if not scores:
        return {
            "conclusion": "职业取象需人工判断（各星皆无力/无位）",
            "confidence": "低", "branch": "第17节：找得位且得生之星，排除忌神",
            "evidence": ["各星得分皆0"], "need_check": ["需你据盘面手判"],
            "rule_keywords": ["职业", "取象", "十神"],
        }

    scores.sort(key=lambda x: -x[1])
    top = scores[0]
    cand_names = top[3]
    tou_names = [h.split("(")[1].rstrip(")") for h in _tiangan_hits(bazi, cand_names)]
    show_name = tou_names[0] if tou_names else cand_names[0]

    evidence = [
        "候选排名（已排除忌神方向）：%s" % "；".join("%s 得分%d(%s)" % (n, s, "、".join(d))
                                            for n, s, d, _ in scores[:3]),
        "排除的忌神方向：%s" % ("、".join(exclude) if exclude else "无"),
    ]

    # 食伤 + 财 并见 → 食伤生财，主经商（财有本气根即可，不必透干）
    score_map = {n: s for n, s, _, _ in scores}
    cai_has_root = bool(_benqi_hits(bazi, lq["财"]))
    cai_present = ("财" in score_map and score_map["财"] >= 2) or cai_has_root
    extra = ""
    if "食伤" in score_map and score_map["食伤"] >= 3 and cai_present:
        extra = "；另：食伤与财并见 → 「食伤生财」，主经商/经营/自营事业"
        evidence.append("财（%s）本气根：%s" % (lq["财"], "、".join(_benqi_hits(bazi, lq["财"])) or "无"))
    elif "食伤" in score_map and "官杀" in score_map and score_map["官杀"] >= 3 and score_map["食伤"] >= 2:
        extra = "；另：食伤与官杀同有位 → 第132节「食伤制官」对抗型（律师/技术/专业对抗权威）"

    # 身弱 + 官杀最旺 → 提示可能反走「印化杀」的文教/知识型路（1989开封女实例）
    need_extra = []
    if not strong and "官杀" in score_map and score_map["官杀"] >= 3:
        need_extra.append("★身弱杀旺：官杀分数虽高，但实际常反走「印化杀」→ 文教/知识型/体制内文职（参1989开封女：实为教师）；若印星有中气根，优先考虑文教")

    return {
        "conclusion": "职业主象：%s → %s%s" % (show_name, ZHIYE_XIANG.get(show_name, "综合"), extra),
        "confidence": "中高" if top[1] >= 6 else "中",
        "branch": "第17节：透干/有源/坐领域宫（不数旺）+ 排除忌神方向",
        "evidence": evidence,
        "need_check": ["用神不参与职业定性——用神答「缺什么」，不答「干什么」",
                       "行业细分需结合现实阅历确认"] + need_extra,
        "rule_keywords": ["职业", "取象", "十神", "位"],
    }


# ============ 子女（第14节：女命先夫后子 + 三信号） ============
def judge_zinv(ws, bazi, gender, hunyin_result):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)

    if gender == "女":
        child_wx = lq["食伤"]
        child_names = ["食神", "伤官"]
        label = "子女星（食伤）"
    else:
        child_wx = lq["官杀"]
        child_names = ["正官", "七杀"]
        label = "子女星（官杀）"

    star_h = _benqi_hits(bazi, child_wx)
    star_t = has_tou(bazi, child_names)

    # 时柱（子女宫）
    shi = bazi["pillars"]["时"]
    shi_bq = ZHI_BENQI.get(shi["zhi"])
    star_in_shi = (shi_bq and GAN_WUXING[shi_bq] == child_wx) or shi["shishen"] in child_names
    shi_chonged, _ = (lambda: (lambda foe: (bool([1 for lb in ORDER if lb != "时" and
                                                    bazi["pillars"][lb]["zhi"] == foe]), None))(
        CHONG.get(shi["zhi"])))()

    ev = [
        "%s本气：%s；%s" % (label, "、".join(star_h) or "无", "透干" if star_t else "不透"),
        "子女宫（时柱%s）：星%s" % (shi["ganzhi"], "入宫" if star_in_shi else "不入宫"),
        "时支是否被冲：%s" % ("是" if shi_chonged else "否"),
    ]
    need = []
    conf = "中"
    branch = "第14节三信号：星宫同宫？宫被冲刑？前提（婚缘）成立？"

    # 女命：婚缘不成 → 子女直接判无
    if gender == "女" and hunyin_result and "不成" in hunyin_result.get("conclusion", ""):
        concl = "子女：判「无」——婚缘不成，前提不成立（第14节：先夫后子）"
        conf = "中高"
        need.append("前提是婚缘不成，若婚缘改判则子女须重推")
    elif not star_h and not star_t:
        concl = "子女缘偏薄（星不现）——但按第16节「损伤只降级不取消」，不轻判无"
        conf = "中"
    elif star_h and star_in_shi and not shi_chonged:
        concl = "子女缘厚（星有根、入时柱、宫未冲）"
        conf = "中高"
    else:
        reasons = []
        if not star_in_shi:
            reasons.append("星不入时柱（星宫分离）")
        if shi_chonged:
            reasons.append("子女宫被冲")
        concl = "子女有但缘偏薄/偏晚——%s" % "；".join(reasons) if reasons else "子女缘中等"
        conf = "中"

    return {
        "conclusion": concl, "confidence": conf, "branch": branch,
        "evidence": ev, "need_check": need,
        "rule_keywords": ["子女", "食伤", "官杀", "三信号"],
    }


# ============ 财富（第81-86节） ============
def judge_caifu(ws, bazi):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)
    star_h = _benqi_hits(bazi, lq["财"])
    star_t = has_tou(bazi, ["正财", "偏财"])
    strong = "强" in ws["verdict"]
    bijie_h = _benqi_hits(bazi, lq["比劫"])

    ev = [
        "财星本气：%s；%s" % ("、".join(star_h) or "无", "透干" if star_t else "不透"),
        "比劫本气：%s" % ("、".join(bijie_h) or "无"),
        "日主旺衰：%s" % ws["verdict"],
    ]
    need = ["是否走食伤生财的流通（食伤是否有力）需你确认"]

    if strong and not star_h:
        concl = "财偏弱（比劫夺财）——能赚难留，宜过手不过心、忌合伙露财"
        conf = "中高"
        branch = "身强 + 财星无本气根 → 比劫夺财"
    elif strong and star_h:
        concl = "有财但需防分夺（身强财有根，比劫亦旺）"
        conf = "中"
        branch = "身强 + 财有根 → 有财但防比劫"
    elif not strong and star_h:
        concl = "财有根但身弱难担——财来财去，宜稳守"
        conf = "中"
        branch = "身弱 + 财有根 → 财旺身弱难担"
    else:
        concl = "财缘偏薄（身弱且财无根）"
        conf = "中"
        branch = "身弱 + 财无根"

    return {
        "conclusion": concl, "confidence": conf, "branch": branch,
        "evidence": ev, "need_check": need,
        "rule_keywords": ["财富", "财", "比劫"],
    }


# ============ 父母 ============
def judge_fumu(ws, bazi):
    day_wx = bazi["day_wuxing"]
    lq = liuqin_wx(day_wx)
    fu_h = _benqi_hits(bazi, lq["财"])   # 父看偏财
    mu_h = _benqi_hits(bazi, lq["印"])   # 母看印
    fu_t = has_tou(bazi, ["偏财"])
    mu_t = has_tou(bazi, ["正印", "偏印"])

    ev = [
        "父星（偏财）：本气%s；%s" % ("、".join(fu_h) or "无", "透干" if fu_t else "不透"),
        "母星（印）：本气%s；%s" % ("、".join(mu_h) or "无", "透干" if mu_t else "不透"),
    ]
    fu_ok = bool(fu_h or fu_t)
    mu_ok = bool(mu_h or mu_t)
    if fu_ok and mu_ok:
        concl = "父母缘尚可（父星母星皆有气）"
    elif mu_ok and not fu_ok:
        concl = "母缘较厚、父缘偏薄（母星有气、父星不现）"
    elif fu_ok and not mu_ok:
        concl = "父缘较厚、母缘偏薄（父星有气、母星不现）"
    else:
        concl = "父母缘皆偏薄（父星母星俱弱）"
    return {
        "conclusion": concl, "confidence": "中", "branch": "父看偏财、母看印，本气层强弱定缘厚薄",
        "evidence": ev, "need_check": ["父母寿元需另看（本篇不涉）"],
        "rule_keywords": ["父母", "偏财", "印"],
    }
