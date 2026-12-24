"""把 01_normalized 的 Markdown 切分成检索单元 chunks.jsonl。

玄学语料的切分跟普通文档不同：一条口诀、一个星曜组合、一个格局条件
必须完整落在一个块里，被切断就会断章取义（例如"甲己合化土"的条件被
切走一半，检索到就会给出错误判断）。

策略：
1. 以标题行（一、/ 1、/ 【】/ 第X节）作为强边界，优先在此切开。
2. 块目标 550 字，上限 800 字；不足 200 字不单独成块，并入下一块。
3. 越界时保留 80 字重叠，避免边界处语义断裂。
4. 每块记录来源文件与原 PDF 页码，可回溯。
"""
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
SRC = os.path.join(ROOT, "01_normalized")
OUT = os.path.join(ROOT, "03_index", "chunks.jsonl")

TARGET = 550
MAX_LEN = 800
MIN_LEN = 200
OVERLAP = 80

PAGE_RE = re.compile(r"^<!--\s*page\s+(\d+)\s*-->$")
HEADING_PATTERNS = [
    re.compile(r"^[一二三四五六七八九十]{1,3}[、．.]"),
    re.compile(r"^\d{1,2}[、．]\s*\S"),
    re.compile(r"^【.{1,30}】\s*$"),
    re.compile(r"^第[0-9一二三四五六七八九十百]{1,4}[节章讲课]"),
    re.compile(r"^[（(][一二三四五六七八九十]{1,3}[）)]"),
]
# 纯页码、页眉残留
NOISE_RE = re.compile(r"^[\d\s\-—－_]{1,8}$")


def is_heading(line):
    text = line.strip()
    if not text or len(text) > 40:
        return False
    for pattern in HEADING_PATTERNS:
        if pattern.match(text):
            return True
    return False


def parse_file(path):
    """解析为 [(page_no, line), ...]，跳过 front matter。"""
    with open(path, encoding="utf-8") as f:
        raw = f.read()

    body = raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            body = parts[2]

    out = []
    page = 1
    for line in body.split("\n"):
        stripped = line.strip()
        match = PAGE_RE.match(stripped)
        if match:
            page = int(match.group(1))
            continue
        if stripped.startswith("# "):
            continue
        if NOISE_RE.match(stripped):
            continue
        out.append((page, stripped))
    return out


def split_file(lines, meta):
    chunks = []
    buffer = []
    buf_len = 0
    page_start = None
    page_end = None

    def flush(force=False):
        nonlocal buffer, buf_len, page_start, page_end
        text = "\n".join(t for _, t in buffer if t)
        text = re.sub(r"\n{2,}", "\n", text).strip()
        if len(text) >= (MIN_LEN if not force else 60):
            chunks.append(
                {
                    "system": meta["system"],
                    "topic": meta["topic"],
                    "source": meta["source"],
                    "title": meta["title"],
                    "page_start": page_start,
                    "page_end": page_end,
                    "chars": len(text),
                    "text": text,
                }
            )
            tail = text[-OVERLAP:] if len(text) > OVERLAP else ""
            buffer = [(page_end, tail)] if tail else []
            buf_len = len(tail)
            page_start = page_end
        else:
            buffer = []
            buf_len = 0
            page_start = None

    for page, line in lines:
        if not line:
            continue
        if page_start is None:
            page_start = page
        page_end = page

        if is_heading(line) and buf_len >= MIN_LEN:
            flush()

        buffer.append((page, line))
        buf_len += len(line)

        if buf_len >= MAX_LEN:
            flush()

    if buffer and buf_len > 60:
        flush(force=True)

    return chunks


def load_topic_map():
    """从 manifest.csv 取每个源文件的主题标签，供 chunk 继承。"""
    import csv

    path = os.path.join(ROOT, "03_index", "manifest.csv")
    mapping = {}
    if not os.path.exists(path):
        return mapping
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key = row["rel_path"].replace("\\", "/")
            mapping[key] = row.get("topic", "other")
    return mapping


def main():
    if not os.path.isdir(SRC):
        sys.exit("缺少 01_normalized")

    topic_map = load_topic_map()
    total_files = 0
    all_chunks = []
    for system in sorted(os.listdir(SRC)):
        system_dir = os.path.join(SRC, system)
        if not os.path.isdir(system_dir):
            continue
        # 跳过下划线开头的目录（_duplicate / _attic 等隔离区），
        # 否则它们会被当成一个体系切进索引。
        if system.startswith("_"):
            continue
        for name in sorted(os.listdir(system_dir)):
            if not name.endswith(".md"):
                continue
            path = os.path.join(system_dir, name)
            with open(path, encoding="utf-8") as f:
                head = f.read(1200)
            source = ""
            for line in head.split("\n"):
                if line.startswith("source:"):
                    source = line.split(":", 1)[1].strip()
                    break
            meta = {
                "system": system,
                "topic": topic_map.get(source, "other"),
                "source": source or name,
                "title": re.sub(r"\.md$", "", name.split("__")[-1]),
            }
            all_chunks.extend(split_file(parse_file(path), meta))
            total_files += 1

    with open(OUT, "w", encoding="utf-8") as f:
        for index, chunk in enumerate(all_chunks):
            chunk["id"] = "C%06d" % index
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print("源文件 %d 个 -> 切分 %d 块" % (total_files, len(all_chunks)))
    print("写入 %s" % OUT)

    agg = {}
    for chunk in all_chunks:
        slot = agg.setdefault(chunk["system"], [0, 0])
        slot[0] += 1
        slot[1] += chunk["chars"]
    print("\n%-14s %6s %10s %8s" % ("system", "chunks", "total_chars", "avg"))
    for system, (count, chars) in sorted(agg.items(), key=lambda x: -x[1][1]):
        print("%-14s %6d %10d %8d" % (system, count, chars, chars // max(count, 1)))


if __name__ == "__main__":
    main()
