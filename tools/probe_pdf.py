"""探测所有 PDF 的文本可提取性，决定哪些需要走 OCR。

判定逻辑：取前 3 页，统计中文字符数与内嵌图片数。
- text  ：每页中文 > 80 字，可直接提取
- scan  ：几乎无文字但页面有图，需要 OCR
- empty ：两者皆无（空白页或损坏）
"""
import csv
import os
import sys
import time

import pymupdf

RAW = r"C:\Users\Administrator\WorkBuddy\易经\00_raw"
MANIFEST = r"C:\Users\Administrator\WorkBuddy\易经\03_index\manifest.csv"
OUT = r"C:\Users\Administrator\WorkBuddy\易经\03_index\pdf_probe.csv"

TEXT_THRESHOLD = 80
SAMPLE_PAGES = 3


def cjk_count(text):
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def probe(path):
    doc = pymupdf.open(path)
    pages = doc.page_count
    sample = min(SAMPLE_PAGES, pages)
    total_cjk = 0
    total_imgs = 0
    for index in range(sample):
        page = doc[index]
        total_cjk += cjk_count(page.get_text())
        total_imgs += len(page.get_images(full=True))
    doc.close()

    per_page = total_cjk / sample if sample else 0.0
    if per_page >= TEXT_THRESHOLD:
        kind = "text"
    elif total_imgs > 0:
        kind = "scan"
    else:
        kind = "empty"
    return pages, sample, total_cjk, round(per_page, 1), total_imgs, kind


def main():
    if not os.path.exists(MANIFEST):
        sys.exit("清单文件不存在，请先运行 build_manifest.py")

    with open(MANIFEST, encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["ext"] == ".pdf"]

    print("PDF 总数: %d" % len(rows), flush=True)
    results = []
    started = time.time()

    for index, row in enumerate(rows, 1):
        path = os.path.join(RAW, row["rel_path"])
        record = {
            "rel_path": row["rel_path"],
            "system": row["system"],
            "size_mb": row["size_mb"],
            "pages": 0,
            "sample": 0,
            "cjk": 0,
            "cjk_per_page": 0,
            "imgs": 0,
            "kind": "error",
            "err": "",
        }
        try:
            pages, sample, cjk, per_page, imgs, kind = probe(path)
            record.update(
                pages=pages,
                sample=sample,
                cjk=cjk,
                cjk_per_page=per_page,
                imgs=imgs,
                kind=kind,
            )
        except Exception as exc:
            record["err"] = str(exc)[:120]
        results.append(record)

        if index % 25 == 0 or index == len(rows):
            elapsed = time.time() - started
            print("%d/%d  %.1fs" % (index, len(rows), elapsed), flush=True)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print("\n写入: %s" % OUT)
    print("\n%-14s %5s %5s %5s %5s" % ("system", "text", "scan", "empty", "error"))
    agg = {}
    for r in results:
        slot = agg.setdefault(r["system"], {"text": 0, "scan": 0, "empty": 0, "error": 0})
        slot[r["kind"]] += 1
    for system in sorted(agg, key=lambda s: -sum(agg[s].values())):
        s = agg[system]
        print("%-14s %5d %5d %5d %5d" % (system, s["text"], s["scan"], s["empty"], s["error"]))

    overall = {"text": 0, "scan": 0, "empty": 0, "error": 0}
    for r in results:
        overall[r["kind"]] += 1
    print("\n合计 text=%d scan=%d empty=%d error=%d" % (
        overall["text"], overall["scan"], overall["empty"], overall["error"]))


if __name__ == "__main__":
    main()
