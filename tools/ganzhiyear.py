# -*- coding: utf-8 -*-
"""按「年干支」分类的条文索引（六十甲子）

为什么要按干支年、而不按公元年：
    八字、紫微、古籍的条文都是按「甲戌年如何」「丙午年如何」写的，
    同一个干支年每 60 年循环一次。按公元年切，切出来全是案例的出生年；
    按干支年切，才切得到条文本身。

**各体系分节，不合并、不互证。**（见 02_rules/两系分立.md）

用法：
    python tools/ganzhiyear.py --ganzhi 丙午
    python tools/ganzhiyear.py --ganzhi 丙午 --system bazi
    python tools/ganzhiyear.py --year 2026              # 公元年 → 换算干支
    python tools/ganzhiyear.py --index                  # 六十甲子总览（各干支有几条）
    python tools/ganzhiyear.py --ganzhi 丙午 --out 08_samples/丙午年条文.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "03_index", "chunks.jsonl")

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 前面不能紧接天干，避免「…戊 己年」这类跨词误配
GZ_YEAR = re.compile(r"(?<![%s])([%s][%s])\s*年" % (GAN, GAN, ZHI))
SENT_SPLIT = re.compile(r"[。！？；\n]")

SYS_NAME = {
    "bazi": "四柱八字", "ziwei": "紫微斗数", "qimen": "奇门遁甲",
    "liuyao": "六爻", "meihua": "梅花易数", "fengshui": "风水",
    "zeri": "择日", "xiangxue": "相学", "tianji": "天纪/倪海厦",
    "classics": "古籍", "misc": "杂项", "unclassified": "未分类",
}


def ganzhi_of_year(y: int) -> str:
    return GAN[(y - 4) % 10] + ZHI[(y - 4) % 12]


def load(system=None):
    out = []
    with open(INDEX, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if system and d["system"] != system:
                continue
            out.append(d)
    return out


def collect(rows, gz, seen=None):
    """→ [ {system,title,page,sent} ]

    seen：跨体系去重集合。同一本书可能被索引两次（classics 与 tianji 各一份，
    占全库 14.9%），若不去重，天纪里会混进大量古籍条文。
    传入同一个 seen，先出现的体系保留，后来的丢弃。
    """
    hits = []
    if seen is None:
        seen = set()
    for d in rows:
        for sent in SENT_SPLIT.split(d["text"]):
            sent = sent.strip()
            if len(sent) < 6:
                continue
            if not any(m == gz for m in GZ_YEAR.findall(sent)):
                continue
            key = (d["title"], d["page_start"], sent[:40])
            if key in seen:
                continue
            seen.add(key)
            hits.append({"system": d["system"], "title": d["title"],
                         "page": d["page_start"], "sent": sent})
    return hits


def render_gz(gz, rows_by_sys):
    L = ["# %s年 条文索引" % gz, "",
         "> **按体系分节，不合并、不互证。** 每条为原文句子，未加解释。",
         "> 同一干支年每 60 年循环一次；条文本身不带公元年。", ""]
    total = 0
    for s, hits in rows_by_sys:
        if not hits:
            continue
        total += len(hits)
        L.append("## %s（%s）　共 %d 条" % (SYS_NAME.get(s, s), s, len(hits)))
        L.append("")
        for it in hits:
            L.append("- **%s** p%s：%s" % (it["title"], it["page"], it["sent"]))
        L.append("")
    L.append("---")
    L.append("")
    L.append("**合计 %d 条。**" % total)
    return "\n".join(L), total


def index_overview(rows):
    """六十甲子 × 体系 的条数矩阵（按句子去重）"""
    cols = ["bazi", "ziwei", "qimen", "liuyao", "meihua", "fengshui", "classics", "tianji", "misc"]
    per = {gz: {c: 0 for c in cols} for gz in
           [GAN[i % 10] + ZHI[i % 12] for i in range(60)]}
    seen = set()
    order_sys = ["bazi", "ziwei", "qimen", "liuyao", "meihua", "fengshui",
                 "zeri", "classics", "tianji", "misc", "unclassified"]
    rank = {s: i for i, s in enumerate(order_sys)}
    ordered = sorted(rows, key=lambda d: rank.get(d["system"], 99))
    for d in ordered:
        for sent in SENT_SPLIT.split(d["text"]):
            sent = sent.strip()
            if len(sent) < 6:
                continue
            for m in set(GZ_YEAR.findall(sent)):
                key = (m, d["title"], d["page_start"], sent[:40])
                if key in seen or m not in per:
                    continue
                seen.add(key)
                c = d["system"] if d["system"] in cols else None
                if c:
                    per[m][c] += 1
    L = ["| 干支 | " + " | ".join(SYS_NAME[c] for c in cols) + " | 合计 |",
         "|---" * (len(cols) + 2) + "|"]
    for gz, row in per.items():
        tot = sum(row.values())
        L.append("| **%s** | " % gz + " | ".join(str(row[c]) for c in cols) + " | **%d** |" % tot)
    return "\n".join(L), per


def main():
    ap = argparse.ArgumentParser(description="按年干支（六十甲子）分类的条文索引")
    ap.add_argument("--ganzhi", help="干支年，如 丙午")
    ap.add_argument("--year", type=int, help="公元年，自动换算干支")
    ap.add_argument("--system", help="只查一个体系")
    ap.add_argument("--all", action="store_true", help="全体系（默认行为）")
    ap.add_argument("--index", action="store_true", help="六十甲子总览")
    ap.add_argument("--dump-all", action="store_true", help="导出全部六十甲子的条文")
    ap.add_argument("--out", help="写入 md 文件")
    ap.add_argument("--max-per-sys", type=int, default=0, help="每体系最多条数，0=不限")
    args = ap.parse_args()

    if args.index:
        rows = load()
        text, _ = index_overview(rows)
        if args.out:
            p = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
            open(p, "w", encoding="utf-8").write("# 六十甲子条文总览\n\n" + text + "\n")
            print("已写入", p)
        else:
            print(text)
        return

    gz = args.ganzhi or (ganzhi_of_year(args.year) if args.year else None)

    ORDER = [GAN[i % 10] + ZHI[i % 12] for i in range(60)]

    if args.dump_all:
        targets = ["bazi", "ziwei", "qimen", "liuyao", "meihua",
                   "fengshui", "zeri", "classics", "tianji", "misc", "unclassified"]
        cache = {s: load(s) for s in targets}
        L = ["# 六十甲子条文索引（全 60 年干支）", "",
             "> **按干支年分节，节内按体系分小节；各体系不合并、不互证。**",
             "> 同一干支年每 60 年循环一次，条文本身不带公元年。",
             "> 生成：`tools/ganzhiyear.py --dump-all`", ""]
        total = 0
        for g in ORDER:
            sec = ["## %s年" % g, ""]
            n_g = 0
            seen_g = set()          # 每个干支内，跨体系去重
            for s in targets:
                hits = collect(cache[s], g, seen_g)
                if not hits:
                    continue
                n_g += len(hits)
                sec.append("### %s（%d 条）" % (SYS_NAME.get(s, s), len(hits)))
                sec.append("")
                for it in hits:
                    sec.append("- **%s** p%s：%s" % (it["title"], it["page"], it["sent"]))
                sec.append("")
            sec.append("> %s年 合计 %d 条" % (g, n_g))
            sec.append("")
            total += n_g
            L.extend(sec)
        L.append("---")
        L.append("")
        L.append("**全表合计 %d 条。**" % total)
        text = "\n".join(L)
        if args.out:
            p = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
            open(p, "w", encoding="utf-8").write(text)
            print("已写入 %s（60 个干支，%d 条，%.1f 万字）" % (p, total, len(text) / 10000))
        else:
            print(text)
        return

    if not gz:
        ap.error("需要 --ganzhi 或 --year")
    if len(gz) != 2 or gz[0] not in GAN or gz[1] not in ZHI:
        ap.error("干支格式不对：%s" % gz)

    if args.system:
        targets = [args.system]
    else:
        targets = ["bazi", "ziwei", "qimen", "liuyao", "meihua",
                   "fengshui", "zeri", "classics", "tianji", "misc", "unclassified"]

    rows_by_sys = []
    seen_one = set()
    for s in targets:
        hits = collect(load(s), gz, seen_one)
        if args.max_per_sys:
            hits = hits[:args.max_per_sys]
        rows_by_sys.append((s, hits))

    text, total = render_gz(gz, rows_by_sys)
    if args.year:
        text = text.replace("# %s年 条文索引" % gz,
                            "# %s年（公元 %d 年）条文索引" % (gz, args.year))
    if args.out:
        p = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        open(p, "w", encoding="utf-8").write(text)
        print("已写入 %s（%s 年 %d 条）" % (p, gz, total))
    else:
        print(text)


if __name__ == "__main__":
    main()
