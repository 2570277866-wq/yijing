"""批量 OCR 中国绝学目录下 12 份扫描版 PDF。
输出到 01_normalized/tianji/，命名对齐「04.天纪电子书及资料__【01】天纪相关资料__5.倪师推荐书__中国绝学__文件名.md」。
复用 ocr_resumable 的断点续传引擎。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr_resumable import get_engine, pixmap_to_array, rebuild_text, load_progress, save_progress

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
OUT_ROOT = os.path.join(ROOT, "01_normalized")

SUB = "机器人用/04.天纪电子书及资料/【01】天纪相关资料/5.倪师推荐书/中国绝学"
PREFIX = "04.天纪电子书及资料__【01】天纪相关资料__5.倪师推荐书__中国绝学"
SYSTEM = "tianji"

FILES = [
    "中国绝学第01集.pdf",
    "中国绝学第02集.pdf",
    "中国绝学第03集.pdf",
    "中国绝学第04集.pdf",
    "中国绝学第05集.pdf",
    "中国绝学第06集.pdf",
    "中国绝学第07集.pdf",
    "中国绝学第08集.pdf",
    "中国绝学第09集.pdf",
    "中国绝学第10集.pdf",
    "中国绝学第10集续（已去水印版）.pdf",
    "中国绝学第11集.pdf",
]

import pymupdf, datetime, time

def safe(s):
    return "".join(c if c not in r'\/:*?"<>|' else "_" for c in s)

def ocr_one(fn, dpi=150):
    src = os.path.join(RAW, SUB, fn)
    if not os.path.exists(src):
        print("不存在: %s" % src); return None
    stem = os.path.splitext(fn)[0]
    out_dir = os.path.join(OUT_ROOT, SYSTEM)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, PREFIX + "__" + safe(stem) + ".md")
    prog_path = out_path + ".progress.json"
    prog = load_progress(prog_path)
    done = set(prog["done"])
    engine = get_engine()
    doc = pymupdf.open(src)
    total = doc.page_count
    if not os.path.exists(out_path):
        header = "\n".join([
            "---",
            "source: %s" % (SUB + "/" + fn).replace("\\", "/"),
            "system: %s" % SYSTEM,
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
    for page_no in range(total):
        if page_no in done:
            continue
        pix = doc[page_no].get_pixmap(dpi=dpi)
        image = pixmap_to_array(pix)
        result, _ = engine(image)
        if not result:
            empty += 1; done.add(page_no); save_progress(prog_path, prog); continue
        text = rebuild_text(result).strip()
        if text:
            batch.append("<!-- page %d -->\n%s\n" % (page_no + 1, text))
        if len(batch) >= 5 or page_no == total - 1:
            with open(out_path, "a", encoding="utf-8") as f:
                f.write("\n".join(batch) + "\n")
            batch = []
        done.add(page_no)
        prog["done"] = sorted(done); prog["pages"] = total
        save_progress(prog_path, prog)
        if (page_no + 1) % 10 == 0:
            el = time.time() - started
            print("    %d/%d  %.0fs (%.2fs/页)" % (page_no+1, total, el, el/(page_no+1)), flush=True)
    doc.close()
    print("完成: %s  页=%d 空页=%d  %.0fs" % (fn, total, empty, time.time()-started), flush=True)
    return out_path

if __name__ == "__main__":
    for i, fn in enumerate(FILES, 1):
        print("\n===== [%d/%d] %s =====" % (i, len(FILES), fn), flush=True)
        try:
            ocr_one(fn)
        except Exception as e:
            print("ERROR %s: %s" % (fn, str(e)[:120]), flush=True)
    print("\n全部 12 份 OCR 完成。")
