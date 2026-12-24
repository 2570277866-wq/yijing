"""把文字版 PDF 提取为 Markdown，写入 01_normalized。

对每篇输出带 YAML front matter，记录原始路径、体系、页数、提取器版本，
保证任何一条内容都能回溯到原件和页码。
扫描件不在此处理，留给 OCR 流程。
"""
import csv
import datetime
import os
import re
import sys
import time

import pymupdf

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
PROBE = os.path.join(ROOT, "03_index", "pdf_probe.csv")
OUT_ROOT = os.path.join(ROOT, "01_normalized")

WRAPPER = "机器人用"
ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


def safe_name(rel_path):
    parts = rel_path.split(os.sep)
    if parts and parts[0] == WRAPPER:
        parts = parts[1:]
    joined = "__".join(parts)
    joined = ILLEGAL.sub("_", joined)
    return re.sub(r"\.pdf$", ".md", joined, flags=re.IGNORECASE)


def title_of(rel_path):
    base = os.path.basename(rel_path)
    base = re.sub(r"\.pdf$", "", base, flags=re.IGNORECASE)
    return base.strip()


def main():
    if not os.path.exists(PROBE):
        sys.exit("缺少 pdf_probe.csv，请先运行 probe_pdf.py")

    with open(PROBE, encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["kind"] == "text"]

    print("待提取: %d" % len(rows), flush=True)
    today = datetime.date.today().isoformat()
    ok = 0
    failed = []
    started = time.time()

    for index, row in enumerate(rows, 1):
        src = os.path.join(RAW, row["rel_path"])
        out_dir = os.path.join(OUT_ROOT, row["system"])
        out_path = os.path.join(out_dir, safe_name(row["rel_path"]))

        try:
            doc = pymupdf.open(src)
            chunks = []
            for page_no in range(doc.page_count):
                text = doc[page_no].get_text()
                text = text.replace("\r\n", "\n").strip()
                if not text:
                    continue
                chunks.append("<!-- page %d -->\n%s" % (page_no + 1, text))
            doc.close()

            header = "\n".join(
                [
                    "---",
                    "source: %s" % row["rel_path"].replace("\\", "/"),
                    "system: %s" % row["system"],
                    "pages: %s" % row["pages"],
                    "cjk_per_page: %s" % row["cjk_per_page"],
                    "extracted_at: %s" % today,
                    "extractor: pymupdf-1.26.4",
                    "---",
                    "",
                    "# %s" % title_of(row["rel_path"]),
                    "",
                ]
            )
            os.makedirs(out_dir, exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(header + "\n\n".join(chunks) + "\n")
            ok += 1
        except Exception as exc:
            failed.append((row["rel_path"], str(exc)[:100]))

        if index % 50 == 0 or index == len(rows):
            print("%d/%d  %.1fs" % (index, len(rows), time.time() - started), flush=True)

    print("\n完成 ok=%d failed=%d  %.1fs" % (ok, len(failed), time.time() - started))
    for name, err in failed[:20]:
        print("FAIL %s <- %s" % (name, err))

    total_chars = 0
    files = 0
    for root, _, names in os.walk(OUT_ROOT):
        for name in names:
            if name.endswith(".md"):
                files += 1
                total_chars += os.path.getsize(os.path.join(root, name))
    print("已生成 %d 个 md，合计 %.1f MB" % (files, total_chars / 1024 / 1024))


if __name__ == "__main__":
    main()
