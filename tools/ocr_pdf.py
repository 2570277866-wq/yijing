"""扫描版 PDF → 可检索 Markdown（OCR）。

为什么不能直接信 OCR 的输出顺序：RapidOCR 返回的文本框是按检测顺序来的，
在图文混排的页面上经常乱跳，直接拼接会得到前后不搭的句子。这里按坐标
做几何重建：先按 y 聚成行，行内按 x 排，行间按 y 排。

竖排古籍（天纪竖版那类）文字是从右往左、从上往下的，需要 --vertical 开启
按列处理，否则整页会读成乱码。

用法：
    python tools/ocr_pdf.py <pdf相对路径> [--system fengshui] [--dpi 300]
    python tools/ocr_pdf.py --batch list.txt
"""
import argparse
import datetime
import os
import sys
import time

import numpy as np
import pymupdf
from rapidocr_onnxruntime import RapidOCR

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
OUT_ROOT = os.path.join(ROOT, "01_normalized")

ENGINE = None


def get_engine():
    global ENGINE
    if ENGINE is None:
        ENGINE = RapidOCR()
    return ENGINE


def pixmap_to_array(pix):
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        img = img[:, :, :3]
    # RapidOCR 内部走 OpenCV 习惯，BGR 更稳
    return img[:, :, ::-1].copy()


def rebuild_text(boxes, vertical=False):
    """按几何位置重建阅读顺序。

    boxes: [(box, text, score)]，box 为四点坐标。
    """
    if not boxes:
        return ""

    items = []
    for box, text, score in boxes:
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        items.append(
            {
                "text": text,
                "score": score,
                "x0": min(xs),
                "x1": max(xs),
                "y0": min(ys),
                "y1": max(ys),
                "cy": (min(ys) + max(ys)) / 2,
                "cx": (min(xs) + max(xs)) / 2,
                "h": max(ys) - min(ys),
            }
        )

    if vertical:
        # 竖排：先按 x 从大到小分列，列内按 y 从小到大
        avg_h = sum(i["h"] for i in items) / len(items) or 20
        tolerance = avg_h * 1.2
        items.sort(key=lambda i: -i["cx"])
        columns = []
        for item in items:
            if columns and abs(columns[-1]["cx"] - item["cx"]) < tolerance:
                columns[-1]["items"].append(item)
            else:
                columns.append({"cx": item["cx"], "items": [item]})
        lines = []
        for column in columns:
            column["items"].sort(key=lambda i: i["y0"])
            lines.append("".join(i["text"] for i in column["items"]))
        return "\n".join(lines)

    # 横排：按 y 聚行，行内按 x
    avg_h = sum(i["h"] for i in items) / len(items) or 20
    tolerance = avg_h * 0.6
    items.sort(key=lambda i: i["cy"])
    rows = []
    for item in items:
        if rows and abs(rows[-1]["cy"] - item["cy"]) < tolerance:
            rows[-1]["items"].append(item)
            rows[-1]["cy"] = sum(x["cy"] for x in rows[-1]["items"]) / len(rows[-1]["items"])
        else:
            rows.append({"cy": item["cy"], "items": [item]})

    lines = []
    for row in rows:
        row["items"].sort(key=lambda i: i["x0"])
        lines.append("".join(i["text"] for i in row["items"]))
    return "\n".join(lines)


def ocr_pdf(rel_path, system, dpi=300, vertical=False, max_pages=None, verbose=True):
    src = os.path.join(RAW, rel_path)
    if not os.path.exists(src):
        print("不存在: %s" % src)
        return None

    base = os.path.basename(rel_path)
    stem = os.path.splitext(base)[0]
    out_dir = os.path.join(OUT_ROOT, system)
    os.makedirs(out_dir, exist_ok=True)
    safe = "".join(c if c not in r'\/:*?"<>|' else "_" for c in stem)
    out_path = os.path.join(out_dir, safe + ".ocr.md")

    if os.path.exists(out_path) and os.path.getsize(out_path) > 200:
        if verbose:
            print("已存在，跳过: %s" % out_path)
        return out_path

    engine = get_engine()
    doc = pymupdf.open(src)
    pages = doc.page_count if max_pages is None else min(max_pages, doc.page_count)

    chunks = []
    empty_pages = 0
    started = time.time()
    for page_no in range(pages):
        pix = doc[page_no].get_pixmap(dpi=dpi)
        image = pixmap_to_array(pix)
        result, _ = engine(image)
        if not result:
            empty_pages += 1
            continue
        text = rebuild_text(result, vertical=vertical).strip()
        if text:
            chunks.append("<!-- page %d -->\n%s" % (page_no + 1, text))
        if verbose and (page_no + 1) % 20 == 0:
            elapsed = time.time() - started
            print("  %d/%d  %.0fs  (%.2fs/页)" % (
                page_no + 1, pages, elapsed, elapsed / (page_no + 1)), flush=True)
    doc.close()

    header = "\n".join([
        "---",
        "source: %s" % rel_path.replace("\\", "/"),
        "system: %s" % system,
        "pages: %d" % pages,
        "extracted_at: %s" % datetime.date.today().isoformat(),
        "extractor: rapidocr-onnxruntime (dpi=%d)" % dpi,
        "ocr: true",
        "---",
        "",
        "# %s" % stem,
        "",
    ])
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + "\n\n".join(chunks) + "\n")

    print("完成: %s  %d 页  空页 %d  %d 字  %.0fs" % (
        out_path, pages, empty_pages,
        sum(len(c) for c in chunks), time.time() - started))
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", nargs="?", help="相对 00_raw 的路径")
    parser.add_argument("--system", default="fengshui")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--vertical", action="store_true", help="竖排古籍")
    parser.add_argument("--max-pages", type=int, default=None)
    args = parser.parse_args()

    if not args.pdf:
        sys.exit("请提供 PDF 路径")
    ocr_pdf(args.pdf, args.system, args.dpi, args.vertical, args.max_pages)


if __name__ == "__main__":
    main()
