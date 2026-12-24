"""chunks.jsonl 的关键词检索（BM25）。

中文不用分词器：采用字级二元组（bigram）。玄学术语多是二到四字（化禄、
飞星、甲己合、紫微在子），bigram 能覆盖绝大多数精确匹配需求，且无需
依赖第三方分词库、不会把专有名词切错。

用法：
    python tools/search.py "甲己合化土 条件" [-n 5]
    python tools/search.py --system bazi "用神取法"
"""
import argparse
import json
import math
import os
import pickle
import re
import sys
import time

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
CHUNKS = os.path.join(ROOT, "03_index", "chunks.jsonl")
INDEX_CACHE = os.path.join(ROOT, "03_index", "bm25.pkl")

K1 = 1.5
B = 0.75

CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
ASCII_RE = re.compile(r"[a-zA-Z]{2,}|\d{2,}")


def tokenize(text):
    tokens = []
    for seg in CJK_RE.findall(text):
        if len(seg) == 1:
            tokens.append(seg)
        else:
            for i in range(len(seg) - 1):
                tokens.append(seg[i : i + 2])
    tokens.extend(t.lower() for t in ASCII_RE.findall(text))
    return tokens


def build_index():
    docs = []
    postings = {}
    lengths = []

    with open(CHUNKS, encoding="utf-8") as f:
        for line in f:
            doc = json.loads(line)
            docs.append(doc)
            tokens = tokenize(doc["text"])
            lengths.append(len(tokens))
            tf = {}
            for token in tokens:
                tf[token] = tf.get(token, 0) + 1
            for token, count in tf.items():
                postings.setdefault(token, []).append((len(docs) - 1, count))

    avgdl = sum(lengths) / len(lengths) if lengths else 1.0
    index = {
        "docs": docs,
        "postings": postings,
        "lengths": lengths,
        "avgdl": avgdl,
        "n": len(docs),
    }
    with open(INDEX_CACHE, "wb") as f:
        pickle.dump(index, f)
    return index


def load_index():
    if os.path.exists(INDEX_CACHE):
        with open(INDEX_CACHE, "rb") as f:
            return pickle.load(f)
    print("首次运行，构建索引...", file=sys.stderr)
    return build_index()


def search(index, query, topn=5, system=None, topic=None):
    docs = index["docs"]
    postings = index["postings"]
    lengths = index["lengths"]
    avgdl = index["avgdl"]
    n = index["n"]

    terms = tokenize(query)
    if not terms:
        return []

    scores = {}
    for term in set(terms):
        entry = postings.get(term)
        if not entry:
            continue
        df = len(entry)
        idf = math.log((n - df + 0.5) / (df + 0.5) + 1.0)
        for doc_id, tf in entry:
            if system and docs[doc_id]["system"] != system:
                continue
            if topic and docs[doc_id].get("topic") != topic:
                continue
            denom = tf + K1 * (1 - B + B * lengths[doc_id] / avgdl)
            scores[doc_id] = scores.get(doc_id, 0.0) + idf * tf * (K1 + 1) / denom

    ranked = sorted(scores.items(), key=lambda x: -x[1])[:topn]
    return [(docs[i], s) for i, s in ranked]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="+")
    parser.add_argument("-n", "--topn", type=int, default=5)
    parser.add_argument("--system", default=None)
    parser.add_argument("--topic", default=None, help="fengshui / mingli / zeri / xiangxue ...")
    args = parser.parse_args()

    query = " ".join(args.query)
    started = time.time()
    index = load_index()
    elapsed = time.time() - started

    results = search(index, query, args.topn, args.system, args.topic)
    print("查询: %s   索引 %d 块  耗时 %.2fs\n" % (query, index["n"], elapsed))
    for rank, (doc, score) in enumerate(results, 1):
        print("=" * 70)
        print("[%d] %.3f  %s | %s | %s  (p%s-%s)" % (
            rank, score, doc["system"], doc.get("topic", "-"), doc["title"],
            doc["page_start"], doc["page_end"]))
        print(doc["text"][:400].replace("\n", " "))
        print()


if __name__ == "__main__":
    main()
