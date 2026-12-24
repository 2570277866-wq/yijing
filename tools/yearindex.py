# -*- coding: utf-8 -*-
"""按体系 × 按年 的条文索引

用途：把资料里「提到某一年」的原文句子，按体系分开、按年份归集。
      **不做判断，只把原文摆出来。**（与 docs/07 只提供原文模式一致）

不混体系：一次只查一个 system，或 --all 时按体系分节列出，互不合并。

用法：
    python tools/yearindex.py --system bazi --years 2026-2035
    python tools/yearindex.py --system ziwei --years 2026
    python tools/yearindex.py --all --years 2026 --out 08_samples/2026条文.md
    python tools/yearindex.py --list            # 看有哪些 system
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "03_index", "chunks.jsonl")

# 句末切分（中文标点 + 换行）
SENT_SPLIT = re.compile(r"[。！？；\n]")
YEAR_IN_SENT = re.compile(r"(?<!\d)((?:19|20)\d{2})\s*年")

SYS_NAME = {
    "bazi": "四柱八字",
    "ziwei": "紫微斗数",
    "qimen": "奇门遁甲",
    "liuyao": "六爻",
    "meihua": "梅花易数",
    "fengshui": "风水",
    "zeri": "择日",
    "xiangxue": "相学",
    "tianji": "天纪/倪海厦",
    "classics": "古籍",
    "misc": "杂项",
    "unclassified": "未分类",
}


def load(system=None):
    rows = []
    with open(INDEX, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if system and d["system"] != system:
                continue
            rows.append(d)
    return rows


def parse_years(spec: str):
    """『2026-2035』或『2026,2028』或『2026』→ 年份集合"""
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def collect(rows, years):
    """→ {年: [ {system,title,page,sent} ]}"""
    by_year = {}
    seen = set()
    for d in rows:
        for sent in SENT_SPLIT.split(d["text"]):
            sent = sent.strip()
            if len(sent) < 6:
                continue
            for ys in YEAR_IN_SENT.findall(sent):
                y = int(ys)
                if y not in years:
                    continue
                key = (y, d["title"], d["page_start"], sent[:40])
                if key in seen:
                    continue
                seen.add(key)
                by_year.setdefault(y, []).append({
                    "system": d["system"], "title": d["title"],
                    "page": d["page_start"], "sent": sent,
                })
    return by_year


def render(by_year, systems, show_sys=True):
    L = []
    for y in sorted(by_year):
        items = by_year[y]
        L.append("### %d 年　（%d 条）" % (y, len(items)))
        L.append("")
        # 同一句里不同出处合并显示
        for it in items:
            tag = "[%s] " % it["system"] if show_sys else ""
            L.append("- %s**%s** p%s：%s" % (tag, it["title"], it["page"], it["sent"]))
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="按体系 × 按年 抽取原文句子")
    ap.add_argument("--system", help="只查一个体系，如 bazi")
    ap.add_argument("--all", action="store_true", help="全部体系，分节列出（不合并）")
    ap.add_argument("--years", help="年份，如 2026-2035 或 2026,2028")
    ap.add_argument("--out", help="写入 md 文件")
    ap.add_argument("--list", action="store_true", help="列出可用 system")
    ap.add_argument("--max-per-year", type=int, default=0, help="每年最多保留几条，0=不限")
    args = ap.parse_args()

    if args.list:
        rows = load()
        cnt = {}
        for d in rows:
            cnt[d["system"]] = cnt.get(d["system"], 0) + 1
        for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
            print("%-14s %-10s %d 块" % (k, SYS_NAME.get(k, ""), v))
        return

    if not args.years:
        ap.error("需要 --years")
    years = parse_years(args.years)

    if args.all:
        targets = sorted({json.loads(l)["system"] for l in open(INDEX, encoding="utf-8")})
    elif args.system:
        targets = [args.system]
    else:
        ap.error("需要 --system 或 --all")

    L = ["# 按年条文索引（%s）" % args.years, "",
         "> 按体系分开列，**不合并、不互证**。每条为原文句子，未加解释。",
         "> 生成：`tools/yearindex.py`　年份：%s" % args.years, ""]

    total = 0
    for s in targets:
        rows = load(s)
        if not rows:
            continue
        by_year = collect(rows, years)
        if not by_year:
            continue
        n = sum(len(v) for v in by_year.values())
        total += n
        L.append("## %s（%s）　共 %d 条" % (SYS_NAME.get(s, s), s, n))
        L.append("")
        if args.max_per_year:
            for y in by_year:
                by_year[y] = by_year[y][:args.max_per_year]
        L.append(render(by_year, s, show_sys=False))

    L.append("---")
    L.append("")
    L.append("**合计 %d 条。**" % total)

    text = "\n".join(L)
    if args.out:
        path = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        open(path, "w", encoding="utf-8").write(text)
        print("已写入 %s（%d 条）" % (path, total))
    else:
        print(text)


if __name__ == "__main__":
    main()
