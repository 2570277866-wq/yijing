"""扫描版 PDF 并行 OCR。

单进程实测约 28 秒/页（瓶颈在文字识别模型推理，与 dpi 关系不大），
6780 页串行要 50 小时以上，因此必须多进程。

任务按【页】粒度分发，每个 worker 缓存已打开的 PDF 与模型实例：

    worker 启动 → 加载模型(2s) → 首次打开某本书 → 反复处理分到的页

输出命名与 extract_text.py 保持一致（目录__文件名.md），保证同一本书
无论文字版还是 OCR 版，在索引里的身份是一致的。
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
OUT_ROOT = os.path.join(ROOT, "01_normalized")
STATUS = os.path.join(ROOT, "03_index", "ocr_status.json")

ILLEGAL = re.compile(r'[\\/:*?"<>|]')
WRAPPER = "机器人用"


@lru_cache(maxsize=3)
def get_doc(path):
    import pymupdf

    return pymupdf.open(path)


@lru_cache(maxsize=1)
def get_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def pixmap_to_array(pix):
    import numpy as np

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
            "text": text,
            "x0": min(xs), "x1": max(xs),
            "y0": min(ys), "y1": max(ys),
            "cy": (min(ys) + max(ys)) / 2,
            "cx": (min(xs) + max(xs)) / 2,
            "h": max(ys) - min(ys),
        })

    avg_h = sum(i["h"] for i in items) / len(items) or 20

    if vertical:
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


def ocr_one_page(task):
    """worker 函数：识别单页，返回 (page_no, text)。"""
    pdf_path, page_no, dpi, vertical = task
    try:
        doc = get_doc(pdf_path)
        engine = get_engine()
        pix = doc[page_no].get_pixmap(dpi=dpi)
        image = pixmap_to_array(pix)
        result, _ = engine(image)
        if not result:
            return page_no, ""
        return page_no, rebuild_text(result, vertical).strip()
    except Exception as exc:
        return page_no, "[OCR_ERROR] %s" % str(exc)[:120]


def safe_name(rel_path):
    parts = rel_path.split(os.sep)
    if parts and parts[0] == WRAPPER:
        parts = parts[1:]
    joined = ILLEGAL.sub("_", "__".join(parts))
    return re.sub(r"\.pdf$", ".md", joined, flags=re.IGNORECASE)


def load_status():
    if os.path.exists(STATUS):
        with open(STATUS, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_status(status):
    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    with open(STATUS, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)


def ocr_book(rel_path, system, jobs, dpi=200, vertical=False, page_limit=None):
    src = os.path.join(RAW, rel_path)
    if not os.path.exists(src):
        print("不存在: %s" % src)
        return False

    out_path = os.path.join(OUT_ROOT, system, safe_name(rel_path))
    if os.path.exists(out_path) and os.path.getsize(out_path) > 2000:
        print("已存在，跳过: %s" % os.path.basename(out_path))
        return True

    import pymupdf

    doc = pymupdf.open(src)
    total = doc.page_count
    doc.close()
    targets = list(range(total if page_limit is None else min(page_limit, total)))

    tasks = [(src, page_no, dpi, vertical) for page_no in targets]
    results = {}
    started = time.time()
    done = 0

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(ocr_one_page, task): task[1] for task in tasks}
        for future in as_completed(futures):
            page_no, text = future.result()
            results[page_no] = text
            done += 1
            if done % 25 == 0 or done == len(tasks):
                elapsed = time.time() - started
                rate = elapsed / done
                remain = rate * (len(tasks) - done)
                print("  %d/%d  %.1fs  %.2fs/页  预计剩余 %.0f 分钟" % (
                    done, len(tasks), elapsed, rate, remain / 60), flush=True)

    chunks = []
    empty = 0
    for page_no in sorted(results):
        text = results[page_no]
        if not text or text.startswith("[OCR_ERROR]"):
            if not text:
                empty += 1
            continue
        chunks.append("<!-- page %d -->\n%s" % (page_no + 1, text))

    stem = os.path.splitext(os.path.basename(rel_path))[0]
    header = "\n".join([
        "---",
        "source: %s" % rel_path.replace(os.sep, "/"),
        "system: %s" % system,
        "pages: %d" % total,
        "ocr_pages: %d" % len(targets),
        "extracted_at: %s" % datetime.date.today().isoformat(),
        "extractor: rapidocr-onnxruntime (dpi=%d)" % dpi,
        "ocr: true",
        "---",
        "",
        "# %s" % stem,
        "",
    ])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + "\n\n".join(chunks) + "\n")

    elapsed = time.time() - started
    print("完成 %s  %d/%d 页  空页 %d  %d 字  %.0f 分钟" % (
        os.path.basename(out_path), len(targets), total, empty,
        sum(len(c) for c in chunks), elapsed / 60))
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", help="相对 00_raw 的路径")
    parser.add_argument("--list", help="任务清单 txt：每行 system|rel_path")
    parser.add_argument("--system", default="fengshui")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--vertical", action="store_true")
    parser.add_argument("--max-pages", type=int, default=None)
    args = parser.parse_args()

    if args.pdf:
        ocr_book(args.pdf, args.system, args.jobs, args.dpi, args.vertical, args.max_pages)
        return

    if not args.list:
        sys.exit("需要 --pdf 或 --list")

    with open(args.list, encoding="utf-8") as f:
        jobs_list = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    total_start = time.time()
    for index, line in enumerate(jobs_list, 1):
        system, rel_path = line.split("|", 1)
        print("\n[%d/%d] %s" % (index, len(jobs_list), os.path.basename(rel_path)))
        ocr_book(rel_path.strip(), system.strip(), args.jobs, args.dpi,
                 args.vertical, args.max_pages)
    print("\n全部完成，用时 %.0f 分钟" % ((time.time() - total_start) / 60))


if __name__ == "__main__":
    main()
