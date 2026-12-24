"""重建知识库总目录（catalog.csv + 汇总统计）。

解决的问题：
1. manifest.csv 的 included 字段大小写混用（y/Y），统计会错
2. topic 分类粗糙：405 个落进 other，其中 369 个其实能按目录判出体系
3. 没有「处理状态」：分不清「已入库 / 有 md 未切片 / 待 OCR / 无文字层」
4. 没有「优先级」：632 个待处理文件一锅端，不知道该先做哪个

输出 03_index/catalog.csv，字段：
    rel_path, filename, ext, size_mb, pages, probe_kind,
    system, topic, status, priority, action
其中
    status   indexed / md_only / todo / broken / skip
    action   done / split / extract / ocr / manual / skip
"""
import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
MANIFEST = os.path.join(ROOT, "03_index", "manifest.csv")
CHUNKS = os.path.join(ROOT, "03_index", "chunks.jsonl")
OUT = os.path.join(ROOT, "03_index", "catalog.csv")

DOC_EXT = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".epub", ".txt", ".md"}

# ── 重新分类规则：先看目录，再看文件名 ──────────────────────
# (匹配串, 体系)　按顺序命中即停
DIR_RULES = [
    ("秘方", "skip"), ("中药", "skip"), ("中医", "skip"),
    ("按摩", "skip"), ("针灸", "skip"),
    ("阳宅风水", "fengshui"), ("阴宅风水", "fengshui"),
    ("阳宅", "fengshui"), ("阴宅", "fengshui"),
    ("风水", "fengshui"), ("堪舆", "fengshui"), ("罗盘", "fengshui"),
    ("紫微斗数", "ziwei"), ("紫微", "ziwei"),
    ("六爻", "liuyao"), ("卜筮", "liuyao"),
    ("梅花易数", "meihua"), ("梅花", "meihua"),
    ("大六壬", "liuren"), ("六壬", "liuren"),
    ("奇门", "qimen"),
    ("八字", "bazi"), ("四柱", "bazi"), ("命理", "bazi"),
    ("面相", "xiangxue"), ("手相", "xiangxue"), ("相法", "xiangxue"),
    ("择日", "zeri"), ("择吉", "zeri"),
    ("易学理论", "yijing"), ("易经", "yijing"), ("周易", "yijing"),
    ("天纪", "tianji"), ("天机道", "tianji"), ("地脉道", "fengshui"),
]

NAME_RULES = [
    ("秘方", "skip"), ("验方", "skip"), ("中医", "skip"),
    ("按摩", "skip"), ("穴位", "skip"), ("药材", "skip"),
    ("星斗", "fengshui"), ("风水", "fengshui"), ("阳宅", "fengshui"),
    ("阴宅", "fengshui"), ("葬", "fengshui"), ("罗盘", "fengshui"),
    ("玄空", "fengshui"), ("八宅", "fengshui"), ("峦头", "fengshui"),
    ("金锁玉关", "fengshui"), ("玉尺", "fengshui"), ("地理", "fengshui"),
    ("紫微", "ziwei"), ("斗数", "ziwei"),
    ("六爻", "liuyao"), ("卜筮", "liuyao"), ("火珠林", "liuyao"),
    ("增删卜易", "liuyao"), ("断易", "liuyao"),
    ("梅花", "meihua"),
    ("六壬", "liuren"), ("壬归", "liuren"),
    ("奇门", "qimen"),
    ("八字", "bazi"), ("四柱", "bazi"), ("子平", "bazi"),
    ("滴天髓", "classics"), ("三命通会", "classics"),
    ("穷通宝鉴", "classics"), ("神峰通考", "classics"),
    ("相法", "xiangxue"), ("面相", "xiangxue"), ("麻衣", "xiangxue"),
    ("择日", "zeri"), ("择吉", "zeri"), ("通书", "zeri"),
    ("周易", "yijing"), ("易经", "yijing"), ("河洛", "yijing"),
    ("天纪", "tianji"), ("人纪", "tianji"),
]

# 优先级：业务直接依赖的排前
PRIORITY = {
    "fengshui": "P0", "qimen": "P0", "zeri": "P0",
    "bazi": "P1", "ziwei": "P1", "liuyao": "P1",
    "xiangxue": "P2", "yijing": "P2", "liuren": "P2", "meihua": "P2",
    "classics": "P2", "tianji": "P2", "misc": "P3", "skip": "—",
}

SKIP_NAME = re.compile(
    r"\.(apk|exe|mp3|mp4|mdb|7z|zip|rar|png|jpg|jpeg|xlsx|pptx?)$", re.I)

# 能直接抽取文字的 Office/文本格式（不经过 OCR）
DIRECT_EXT = {".docx", ".pptx", ".txt", ".epub", ".md"}
# 老式二进制格式，需要外部转换（soffice / antiword）
CONVERT_EXT = {".doc", ".ppt"}


def classify(rel_path, filename):
    """→ (system, topic)"""
    p = rel_path.replace("\\", "/")
    for kw, sysname in DIR_RULES:
        if kw in p:
            return sysname
    for kw, sysname in NAME_RULES:
        if kw in filename:
            return sysname
    return "misc"


def main():
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8-sig")))
    titles = set()
    for line in open(CHUNKS, encoding="utf-8"):
        titles.add(json.loads(line)["title"])

    md_stems = set()
    for dirpath, _, files in os.walk(os.path.join(ROOT, "01_normalized")):
        for f in files:
            if f.endswith(".md"):
                md_stems.add(os.path.splitext(f)[0])

    out = []
    for r in rows:
        rel = r["rel_path"]
        p = rel.replace("\\", "/")
        parent = p.split("/")[-2] if len(p.split("/")) >= 2 else ""
        base = os.path.splitext(p.split("/")[-1])[0]
        ext = r["ext"].lower()
        fname = r["filename"]

        system = classify(rel, fname)
        topic = system if system != "skip" else "skip"

        # 状态
        stem_title = os.path.splitext(fname)[0]
        md_key = "%s__%s" % (parent, base)

        if ext not in DOC_EXT:
            status, action = "skip", "skip"
        elif stem_title in titles:
            status, action = "indexed", "done"
        elif md_key in md_stems:
            status, action = "md_only", "split"
        elif r["probe_kind"] == "empty":
            status, action = "broken", "manual"
        elif ext in DIRECT_EXT:
            status, action = "todo", "extract"
        elif ext in CONVERT_EXT:
            status, action = "todo", "convert"
        elif r["probe_kind"] == "text":
            status, action = "todo", "extract"
        elif r["probe_kind"] == "scan":
            status, action = "todo", "ocr"
        else:
            # PDF 但没探测过
            status, action = "todo", "probe"

        if system == "skip":
            status, action = "skip", "skip"

        out.append({
            "rel_path": rel,
            "filename": fname,
            "ext": ext,
            "size_mb": r["size_mb"],
            "pages": r["pages"],
            "probe_kind": r["probe_kind"],
            "system": system,
            "topic": topic,
            "status": status,
            "priority": PRIORITY.get(system, "P3") if action != "skip" else "—",
            "action": action,
            "dup_of": "",
        })

    # ── 去重：同文件名 + 同大小 → 保留路径最短的一份，其余标 duplicate ──
    groups = {}
    for r in out:
        if r["status"] == "skip":
            continue
        groups.setdefault((r["filename"], r["size_mb"]), []).append(r)
    dup_saved = 0
    for (_, _), g in groups.items():
        if len(g) < 2:
            continue
        g.sort(key=lambda x: (len(x["rel_path"]), x["rel_path"]))
        keep = g[0]
        for r in g[1:]:
            r["dup_of"] = keep["rel_path"]
            if r["status"] == "indexed":
                # 已入库的副本：内容已在索引里，标 md_only 以免误导
                r["status"], r["action"] = "duplicate", "skip"
            else:
                r["status"], r["action"] = "duplicate", "skip"
            r["priority"] = "—"
            dup_saved += 1

    out.sort(key=lambda x: (x["priority"], x["action"], -float(x["size_mb"] or 0)))
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)

    print("catalog 已写：%d 条 → %s\n" % (len(out), OUT))
    print("去重：标为 duplicate 的 %d 份（保留路径最短的一份）\n" % dup_saved)

    print("=== 处理状态 ===")
    for k, v in Counter(r["status"] for r in out).most_common():
        print("  %-10s %4d" % (k, v))
    print("\n=== 体系分布 ===")
    for k, v in Counter(r["system"] for r in out).most_common():
        print("  %-10s %4d" % (k, v))
    print("\n=== 待处理（todo/broken）按 体系 × 方式 ===")
    todo = [r for r in out if r["status"] in ("todo", "broken")]
    c = Counter((r["system"], r["action"]) for r in todo)
    for (s, a), v in sorted(c.items(), key=lambda x: (x[0][0], -x[1])):
        print("  %-10s %-8s %3d" % (s, a, v))
    print("  待处理合计 %d" % len(todo))
    print("\n=== 待处理按优先级 × 方式 ===")
    c2 = Counter((r["priority"], r["action"]) for r in todo)
    for (pr, a), v in sorted(c2.items()):
        print("  %-4s %-8s %3d" % (pr, a, v))


if __name__ == "__main__":
    main()
