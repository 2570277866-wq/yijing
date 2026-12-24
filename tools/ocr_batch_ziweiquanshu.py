"""批量 OCR 紫微斗数全书目录下 11 份扫描版 PDF。
输出到 01_normalized/ziwei/，命名对齐「04.天纪电子书及资料__【01】天纪相关资料__5.倪师推荐书__紫微斗数全书__文件名.md」。
复用 ocr_resumable 的断点续传引擎。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr_resumable import get_engine, pixmap_to_array, rebuild_text, load_progress, save_progress

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
OUT_ROOT = os.path.join(ROOT, "01_normalized")

SUB = "机器人用/04.天纪电子书及资料/【01】天纪相关资料/5.倪师推荐书/紫微斗数全书"
PREFIX = "04.天纪电子书及资料__【01】天纪相关资料__5.倪师推荐书__紫微斗数全书"
SYSTEM = "ziwei"

FILES = [
    "(好）谢昕润：紫微国宝(1)-1(1).pdf",
    "劝学斋主 紫微进阶.pdf",
    "图解道教天文历算学：紫微斗数  下·推理卷.pdf",
    "康节说易全书 紫微斗数.pdf",
    "新锓希夷陈先生紫微斗数全书.七卷.宋.陈抟撰.明.潘希尹补.明代南阳堂刊本.黑白版.pdf",
    "清晰版紫微斗数全书.pdf",
    "紫微斗数全书(明版今注) - 南北山人.pdf",
    "紫微斗数取象推断-依婷.pdf",
    "紫薇垣星官布局.pdf",
    "蔡明宏-紫微斗数悟我十八年【清晰原版】-1.pdf",
    "陈希夷-紫微斗数全书（进源版）.pdf",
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
    print("\n全部 11 份 OCR 完成。")
