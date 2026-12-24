"""断点续传 OCR —— 逐页落盘，中途被杀可续跑。

解决老 CPU（i3-3240）跑扫描版慢、原 ocr_pdf.py 最后一次性落盘导致
中途失败全白跑的问题。每页识别完立即 append 到输出文件，重跑时
自动跳过已完成的页。

用法：
    python tools/ocr_resumable.py <pdf相对00_raw路径> --system bazi --dpi 150
    python tools/ocr_resumable.py <pdf> --system bazi --dpi 150 --start 100 --max-pages 50

进度记录：输出文件同目录下的 <stem>.ocr.progress.json 记录已完成的页码。
"""
import argparse
import datetime
import json
import os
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
    return img[:, :, ::-1].copy()


def rebuild_text(boxes, vertical=False):
    if not boxes:
        return ""
    items = []
    for box, text, score in boxes:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append({
            "text": text, "x0": min(xs), "x1": max(xs),
            "y0": min(ys), "y1": max(ys),
            "cy": (min(ys) + max(ys)) / 2, "cx": (min(xs) + max(xs)) / 2,
            "h": max(ys) - min(ys),
        })
    if vertical:
        avg_h = sum(i["h"] for i in items) / len(items) or 20
        tol = avg_h * 1.2
        items.sort(key=lambda i: -i["cx"])
        columns = []
        for it in items:
            if columns and abs(columns[-1]["cx"] - it["cx"]) < tol:
                columns[-1]["items"].append(it)
            else:
                columns.append({"cx": it["cx"], "items": [it]})
        lines = []
        for col in columns:
            col["items"].sort(key=lambda i: i["y0"])
            lines.append("".join(i["text"] for i in col["items"]))
        return "\n".join(lines)
    avg_h = sum(i["h"] for i in items) / len(items) or 20
    tol = avg_h * 0.6
    items.sort(key=lambda i: i["cy"])
    rows = []
    for it in items:
        if rows and abs(rows[-1]["cy"] - it["cy"]) < tol:
            rows[-1]["items"].append(it)
            rows[-1]["cy"] = sum(x["cy"] for x in rows[-1]["items"]) / len(rows[-1]["items"])
        else:
            rows.append({"cy": it["cy"], "items": [it]})
    lines = []
    for row in rows:
        row["items"].sort(key=lambda i: i["x0"])
        lines.append("".join(i["text"] for i in row["items"]))
    return "\n".join(lines)


def load_progress(prog_path):
    if os.path.exists(prog_path):
        with open(prog_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"done": [], "pages": 0}


def save_progress(prog_path, prog):
    with open(prog_path, "w", encoding="utf-8") as f:
        json.dump(prog, f)


def ocr_pdf(rel_path, system, dpi=150, vertical=False, max_pages=None, start=0, verbose=True):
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
    prog_path = os.path.join(out_dir, safe + ".ocr.progress.json")

    prog = load_progress(prog_path)
    done = set(prog["done"])

    engine = get_engine()
    doc = pymupdf.open(src)
    total = doc.page_count if max_pages is None else min(max_pages, doc.page_count)
    end = min(total, start + max_pages) if max_pages else total

    # 写文件头（首次）
    if not os.path.exists(out_path):
        header = "\n".join([
            "---",
            "source: %s" % rel_path.replace("\\", "/"),
            "system: %s" % system,
            "pages: %d" % total,
            "extracted_at: %s" % datetime.date.today().isoformat(),
            "extractor: rapidocr-onnxruntime (dpi=%d, resumable)" % dpi,
            "ocr: true",
            "---", "", "# %s" % stem, "",
        ])
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(header)

    empty = 0
    started = time.time()
    batch = []
    for page_no in range(start, end):
        if page_no in done:
            continue
        pix = doc[page_no].get_pixmap(dpi=dpi)
        image = pixmap_to_array(pix)
        result, _ = engine(image)
        if not result:
            empty += 1
            done.add(page_no)
            continue
        text = rebuild_text(result, vertical=vertical).strip()
        block = "<!-- page %d -->\n%s\n" % (page_no + 1, text) if text else ""
        if text:
            batch.append(block)
        # 每 5 页落盘一次，逐页标记进度
        if len(batch) >= 5 or page_no == end - 1:
            with open(out_path, "a", encoding="utf-8") as f:
                f.write("\n".join(batch) + "\n")
            batch = []
        done.add(page_no)
        prog["done"] = sorted(done)
        prog["pages"] = total
        save_progress(prog_path, prog)
        if verbose and (page_no + 1) % 10 == 0:
            el = time.time() - started
            print("  %d/%d  %.0fs (%.2fs/页)" % (page_no + 1, end, el, el / (page_no + 1 - start)), flush=True)

    doc.close()
    print("完成: %s  页[%d-%d]  空页%d  %.0fs" % (out_path, start, end, empty, time.time() - started))
    return out_path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("pdf", nargs="?", help="相对 00_raw 的路径")
    p.add_argument("--system", default="bazi")
    p.add_argument("--dpi", type=int, default=150)
    p.add_argument("--vertical", action="store_true")
    p.add_argument("--max-pages", type=int, default=None)
    p.add_argument("--start", type=int, default=0)
    args = p.parse_args()
    if not args.pdf:
        raise SystemExit("请提供 PDF 路径")
    ocr_pdf(args.pdf, args.system, args.dpi, args.vertical, args.max_pages, args.start)


if __name__ == "__main__":
    main()
