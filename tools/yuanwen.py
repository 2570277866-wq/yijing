#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""原文检索器（yuanwen.py）—— 只出原文，不做判定。

背景：2026-10-24 用户决定「停止判定，只提供对应原文」。
本工具是那个决定的技术落点：它只做一件事——把知识库里对应的原文段落，
连同出处（书名/节次/页码）原样端出来。不解释、不推断、不打分、不下结论。

与 tools/search.py 的区别：
  search.py  是内部调试用的粗检索（截断 400 字、带相关度分、标题一栏）
  yuanwen.py 是交付用的（全文、带出处、明确声明"以下仅为原文"、可按主题批量）

用法：
    # 单条检索
    python tools/yuanwen.py 学历 印 官杀 食伤

    # 按主题批量（内置关键词包，只是词，不含任何判断）
    python tools/yuanwen.py --domain 学历
    python tools/yuanwen.py --domain 婚姻 --n 6

    # 多条查询，一次出全部原文
    python tools/yuanwen.py --queries "学历 印 官杀" "婚姻 配偶宫 官杀" "子女 食伤 时柱"

    # 存成文档
    python tools/yuanwen.py --domain 学历 --out 08_samples/学历_原文.md

约定：
  · 内建 --domain 的关键词包只是「查什么词」，不预设结论
  · 输出里出现的任何"判断"，都必须是原文自带的，不许我加
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search import load_index, search  # noqa: E402

# ── 主题关键词包（纯词表，不含判断）────────────────────────────────
DOMAINS = {
    "学历": ["学历", "印枭", "正印", "偏印", "官杀", "食伤", "文凭", "读书", "考试", "自考"],
    "婚姻": ["婚姻", "配偶星", "配偶宫", "夫妻宫", "官杀", "财星", "早婚", "晚婚", "离婚"],
    "子女": ["子女", "食伤", "时柱", "子女宫", "子息", "有无子女"],
    "职业": ["职业", "行业", "工作", "官杀", "食伤", "财星", "印星", "事业"],
    "财富": ["财富", "财运", "财星", "正财", "偏财", "富命", "破财"],
    "健康": ["疾病", "健康", "疾厄", "灾", "伤病", "身体"],
    "性格": ["性格", "心性", "十神", "个性", "脾气"],
    "用神": ["用神", "病药", "旺衰", "身强", "身弱", "取用"],
    "六亲": ["父母", "兄弟", "配偶", "子女", "六亲", "克父", "克母"],
    "紫微飞星": ["四化", "飞星", "自化", "离心", "向心", "转忌", "来因宫", "生年忌"],
    "风水": ["风水", "八宅", "命卦", "游年", "坐向", "形煞"],
    "择日": ["择日", "择吉", "日课", "开业", "动土", "开工"],
}


def fmt_source(doc):
    """出处：书名/节次 + 页码。"""
    src = doc.get("source", "")
    # 从 source 路径里取最后两段（节次/文件名），更可读
    parts = [p for p in src.replace("\\", "/").split("/") if p]
    tail = " / ".join(parts[-2:]) if len(parts) >= 2 else src
    page = "p%s" % doc.get("page_start", "?")
    if doc.get("page_end") and doc["page_end"] != doc.get("page_start"):
        page += "-%s" % doc["page_end"]
    return "%s（%s，%s）" % (doc.get("title", "—"), tail, page)


def render(query, hits, full=True, width=100):
    out = []
    out.append("## 查询：%s\n" % query)
    out.append("> 以下仅为知识库原文，**不含任何判定、推断或结论**。\n")
    if not hits:
        out.append("_（未检索到相关原文）_\n")
        return "\n".join(out)
    for i, (doc, score) in enumerate(hits, 1):
        out.append("### 原文 %d\n" % i)
        out.append("**出处：** %s\n" % fmt_source(doc))
        text = doc["text"] if full else doc["text"][:400]
        out.append("```text")
        out.append(text.strip())
        out.append("```\n")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="只出原文，不做判定")
    ap.add_argument("query", nargs="*", help="检索词")
    ap.add_argument("--domain", choices=sorted(DOMAINS), help="按主题取预置关键词包")
    ap.add_argument("--queries", nargs="*", help="多条查询，逐条出原文")
    ap.add_argument("-n", "--topn", type=int, default=5, help="每条查询取几段原文")
    ap.add_argument("--system", default=None, help="bazi / ziwei / fengshui ...")
    ap.add_argument("--topic", default=None, help="mingli / fengshui / zeri ...")
    ap.add_argument("--truncate", action="store_true", help="只出前 400 字（默认全文）")
    ap.add_argument("--out", default=None, help="写入文件")
    args = ap.parse_args()

    queries = []
    if args.queries:
        queries.extend(args.queries)
    if args.domain:
        queries.append(" ".join(DOMAINS[args.domain]))
    if args.query:
        queries.append(" ".join(args.query))
    if not queries:
        ap.error("需要检索词，或 --domain / --queries")

    index = load_index()
    t0 = time.time()
    blocks = ["# 原文检索结果\n",
              "> 本文件只含知识库原文与出处。**全部判断已停止**——不解读、不推断、不下结论。\n"]
    for q in queries:
        hits = search(index, q, args.topn, args.system, args.topic)
        blocks.append(render(q, hits, full=not args.truncate))
        blocks.append("---\n")

    md = "\n".join(blocks)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md)
        print("已写入：%s（%d 条查询，耗时 %.1fs）" % (args.out, len(queries), time.time() - t0))
    else:
        print(md)


if __name__ == "__main__":
    main()
