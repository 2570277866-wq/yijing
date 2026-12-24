# -*- coding: utf-8 -*-
"""
可溯源批命初稿生成器 v2（接入判据推理引擎）

v2 改动：
    从「全部待审核」升级为「AI 按判据分支给候选结论 + 置信度 + 依据」，
    你审核时只需判断对错，不必从零推导。

每条结论结构：
    {
      "领域": ...,
      "结论": "候选结论",
      "置信度": "高/中高/中/低",
      "判据分支": "走了哪条判据",
      "事实": [...],          # 排盘机械事实
      "判据": [...],          # 判据出处（文件+节号+原文）
      "推导": ...,
      "待审核点": [...],      # 需你确认的关键点
    }
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paipan_service import paipan_all
from rule_index import build_index, search
from wangsai import analyze_wangsai
import reasoning as R


def _cite(keywords, index, limit=4):
    return [e.to_dict() for e in search(index, keywords, limit=limit)]


def generate_draft(input_info, index):
    year = input_info["year"]; month = input_info["month"]; day = input_info["day"]
    hour = input_info.get("hour", 0); minute = input_info.get("minute", 0)
    gender = input_info.get("gender", "男")
    longitude = input_info.get("longitude", 120.0)
    use_ts = input_info.get("use_true_solar", False)

    result = paipan_all(year, month, day, hour, minute, gender, longitude, use_ts)
    bazi = result["bazi"]
    ziwei = result["ziwei"]
    feixing = result["feixing"]

    ws = analyze_wangsai(bazi)
    conclusions = []

    # ---------- 0. 旺衰（机械） ----------
    conclusions.append({
        "领域": "旺衰",
        "结论": ws["verdict"],
        "置信度": "高（机械判定，通根表算法）",
        "判据分支": "第27节「通根为主」：本气通根最强、生扶通根次强 + 天平称量",
        "事实": [
            "四柱：%s %s %s %s" % (bazi["pillars"]["年"]["ganzhi"],
                                   bazi["pillars"]["月"]["ganzhi"],
                                   bazi["pillars"]["日"]["ganzhi"],
                                   bazi["pillars"]["时"]["ganzhi"]),
            "本气通根 %d 处、生扶通根 %d 处" % (ws["benqi_root_count"], ws["shengfu_root_count"]),
        ] + ["%s柱 %s：对日主%s" % (r["柱"], r["干支"], r["对日主通根"]) for r in ws["pillars"]],
        "判据": _cite(["通根", "旺衰"], index, 3),
        "推导": ws["reason"],
        "待审核点": ["帮扶星被合冲刑克的复杂关系需人工核验（见 helper_checks）"],
        "helper_checks": ws["helper_checks"],
    })

    # ---------- 1. 用神 ----------
    y = R.judge_yongshen(ws, bazi)
    conclusions.append({
        "领域": "取用神（病药法）",
        "结论": y["conclusion"],
        "置信度": y["confidence"],
        "判据分支": y["branch"],
        "事实": y["evidence"],
        "判据": _cite(y["rule_keywords"], index, 4),
        "推导": "病药法：先识病（最旺/最坏一行）→ 找本气克它 → 无本气才用中气、不用余气。",
        "待审核点": y["need_check"],
    })

    # ---------- 2. 学历 ----------
    x = R.judge_xueli(ws, bazi)
    conclusions.append({
        "领域": "学历",
        "结论": x["conclusion"],
        "置信度": x["confidence"],
        "判据分支": x["branch"],
        "事实": x["evidence"],
        "判据": _cite(x["rule_keywords"], index, 4),
        "推导": "第79/80节三分支：先分强弱 → 身强看官杀食伤、身弱看印 → 走对应高低判据。",
        "待审核点": x["need_check"],
    })

    # ---------- 3. 职业 ----------
    z = R.judge_zhiye(ws, bazi)
    conclusions.append({
        "领域": "职业",
        "结论": z["conclusion"],
        "置信度": z["confidence"],
        "判据分支": z["branch"],
        "事实": z["evidence"],
        "判据": _cite(z["rule_keywords"], index, 3),
        "推导": "第17节：跟「位」走不跟「旺」走——找透干/坐领域宫/有根的那一星取象。",
        "待审核点": z["need_check"],
    })

    # ---------- 4. 婚姻 ----------
    h = R.judge_hunyin(ws, bazi, gender)
    conclusions.append({
        "领域": "婚姻",
        "结论": h["conclusion"],
        "置信度": h["confidence"],
        "判据分支": h["branch"],
        "事实": h["evidence"],
        "判据": _cite(h["rule_keywords"], index, 4),
        "推导": "第13节：先数官杀运（有没有机会）→ 再看该运对夫宫是合是冲（机会能否落地）。",
        "待审核点": h["need_check"],
    })

    # ---------- 5. 子女（女命要传婚姻结果） ----------
    c = R.judge_zinv(ws, bazi, gender, h)
    conclusions.append({
        "领域": "子女",
        "结论": c["conclusion"],
        "置信度": c["confidence"],
        "判据分支": c["branch"],
        "事实": c["evidence"],
        "判据": _cite(c["rule_keywords"], index, 4),
        "推导": "第14节三信号：星宫同宫？宫被冲刑？前提（婚缘）成立？（女命先夫后子）",
        "待审核点": c["need_check"],
    })

    # ---------- 6. 财富 ----------
    f = R.judge_caifu(ws, bazi)
    conclusions.append({
        "领域": "财富",
        "结论": f["conclusion"],
        "置信度": f["confidence"],
        "判据分支": f["branch"],
        "事实": f["evidence"],
        "判据": _cite(f["rule_keywords"], index, 4),
        "推导": "身强比劫旺则比劫夺财、财来财去；身弱难担大财。看财星本气与比劫。",
        "待审核点": f["need_check"],
    })

    # ---------- 7. 父母 ----------
    m = R.judge_fumu(ws, bazi)
    conclusions.append({
        "领域": "父母",
        "结论": m["conclusion"],
        "置信度": m["confidence"],
        "判据分支": m["branch"],
        "事实": m["evidence"],
        "判据": _cite(m["rule_keywords"], index, 3),
        "推导": "父看偏财、母看印，本气层强弱定缘厚薄。",
        "待审核点": m["need_check"],
    })

    # ---------- 8. 大运（机械） ----------
    conclusions.append({
        "领域": "大运走势",
        "结论": "排盘已给出大运序列（机械，无需审核）",
        "置信度": "高（机械）",
        "判据分支": "第59节：大运定十年吉凶、流年引动",
        "事实": ["%d-%d岁 %s（%s）" % (d["age_start"], d["age_end"], d["ganzhi"], d["shishen"])
                 for d in bazi["dayun"]],
        "判据": _cite(["大运", "流年"], index, 3),
        "推导": "各运吉凶需结合用神逐运判（用神得生/得地=吉，被克=凶）。",
        "待审核点": ["各运吉凶需结合上面定的用神判定"],
    })

    # ---------- 9. 紫微飞星（事实） ----------
    conclusions.append({
        "领域": "紫微飞星（定落点）",
        "结论": "待你与八字合参",
        "置信度": "低（仅列事实）",
        "判据分支": "飞星定落点量级，吉凶仍由八字用神定",
        "事实": [
            "命宫 %s、身宫 %s、%s、紫微在 %s" % (ziwei["ming_gong"], ziwei["shen_gong"],
                                                 ziwei["wuxing_ju"], ziwei["ziwei"]),
            "生年四化：%s" % ziwei["sihua"],
            "来因宫：%s（%s）" % (feixing["laiyin_gong"]["name"], feixing["laiyin_gong"]["zhi"]),
        ],
        "判据": _cite(["飞星", "来因", "四化"], index, 3),
        "推导": "飞星定落点与量级，吉凶由八字用神定，需合参。",
        "待审核点": ["飞星吉凶需与八字用神合参"],
    })

    return {
        "meta": {
            "input": result["meta"]["input"],
            "bazi_pillars": {k: v["ganzhi"] for k, v in bazi["pillars"].items()},
            "day_gan": bazi["day_gan"],
            "day_wuxing": bazi["day_wuxing"],
        },
        "wangsai": ws,
        "conclusions": conclusions,
    }


if __name__ == "__main__":
    import json
    idx = build_index()
    d = generate_draft({
        "year": 2005, "month": 5, "day": 30, "hour": 2, "minute": 0,
        "gender": "男", "longitude": 111.2, "use_true_solar": False,
    }, idx)
    for c in d["conclusions"]:
        print("【%s】%s ｜ 置信度：%s" % (c["领域"], c["结论"], c["置信度"]))
        print("   分支:", c["判据分支"])
        for p in c["待审核点"]:
            print("   ⚠", p)
        print()
