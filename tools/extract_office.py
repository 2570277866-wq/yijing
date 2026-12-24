"""把 Office / 文本类文件抽取为 Markdown，写入 01_normalized。

只用标准库（zipfile + xml），不依赖 python-docx / python-pptx：
docx、pptx、epub 本质都是 zip + xml，直接解既快又不会因为库版本变化而失败。

处理的格式：
    .docx  word/document.xml
    .pptx  ppt/slides/slide*.xml
    .epub  全部 xhtml/html
    .txt   直接读（自动试 utf-8 / gbk）

不处理的格式：
    .doc / .ppt  老式 OLE 二进制，需 soffice 转换（见 action=convert）
    .pdf         走 extract_text.py（文字层）或 ocr_pdf.py（扫描件）

用法：
    python tools/extract_office.py --dry-run       # 只看会处理哪些
    python tools/extract_office.py --limit 5       # 先试 5 个
    python tools/extract_office.py                 # 全量（仅 action=extract 的）
"""
import argparse
import csv
import datetime
import io
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

ROOT = r"C:\Users\Administrator\WorkBuddy\易经"
RAW = os.path.join(ROOT, "00_raw")
CATALOG = os.path.join(ROOT, "03_index", "catalog.csv")
OUT_ROOT = os.path.join(ROOT, "01_normalized")

WRAPPER = "机器人用"
ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def safe_name(rel_path):
    parts = rel_path.replace("\\", "/").split("/")
    if parts and parts[0] == WRAPPER:
        parts = parts[1:]
    joined = "__".join(parts)
    joined = ILLEGAL.sub("_", joined)
    if len(joined) > 150:
        joined = joined[:150]
    return joined


def read_zip_xml(zf, name):
    try:
        return zf.read(name)
    except KeyError:
        return None


def docx_text(path):
    """按段落取文字。word/document.xml 里 <w:p> 是段落，<w:t> 是文字块。"""
    out = []
    with zipfile.ZipFile(path) as zf:
        raw = read_zip_xml(zf, "word/document.xml")
        if raw is None:
            return ""
        root = ET.fromstring(raw)
        for p in root.iter(W_NS + "p"):
            buf = []
            for t in p.iter(W_NS + "t"):
                buf.append(t.text or "")
            line = "".join(buf).strip()
            if line:
                out.append(line)
    return "\n\n".join(out)


def pptx_text(path):
    out = []
    with zipfile.ZipFile(path) as zf:
        slides = sorted(
            [n for n in zf.namelist()
             if re.match(r"ppt/slides/slide\d+\.xml$", n)],
            key=lambda s: int(re.search(r"(\d+)", s).group(1)))
        for i, s in enumerate(slides, 1):
            root = ET.fromstring(zf.read(s))
            buf = [t.text or "" for t in root.iter(A_NS + "t")]
            body = "\n".join(x.strip() for x in buf if x and x.strip())
            if body:
                out.append("<!-- slide %d -->\n%s" % (i, body))
    return "\n\n".join(out)


def epub_text(path):
    out = []
    with zipfile.ZipFile(path) as zf:
        names = [n for n in zf.namelist()
                 if n.lower().endswith((".xhtml", ".html", ".htm"))]
        for n in sorted(names):
            raw = zf.read(n).decode("utf-8", "ignore")
            txt = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
            txt = re.sub(r"(?i)<br\s*/?>", "\n", txt)
            txt = re.sub(r"(?i)</p>", "\n\n", txt)
            txt = re.sub(r"<[^>]+>", "", txt)
            txt = (txt.replace("&nbsp;", " ").replace("&amp;", "&")
                      .replace("&lt;", "<").replace("&gt;", ">")
                      .replace("&quot;", '"').replace("&#39;", "'"))
            txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
            if len(txt) > 40:
                out.append(txt)
    return "\n\n".join(out)


def txt_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030", "big5"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


EXTRACTORS = {
    ".docx": docx_text,
    ".pptx": pptx_text,
    ".epub": epub_text,
    ".txt": txt_text,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    rows = [r for r in csv.DictReader(open(CATALOG, encoding="utf-8-sig"))
            if r["action"] == "extract"]
    rows.sort(key=lambda r: (r["priority"], r["system"]))
    if args.limit:
        rows = rows[:args.limit]

    today = datetime.date.today().isoformat()
    ok = fail = 0
    for r in rows:
        src = os.path.join(RAW, r["rel_path"].replace("\\", os.sep))
        ext = r["ext"].lower()
        if not os.path.exists(src):
            print("  ✗ 找不到：%s" % r["rel_path"])
            fail += 1
            continue
        if args.dry_run:
            print("  将处理 %-9s %s" % (r["system"], r["filename"]))
            ok += 1
            continue
        try:
            body = EXTRACTORS[ext](src)
        except Exception as e:
            print("  ✗ %s：%s" % (r["filename"], e))
            fail += 1
            continue
        if len(body) < 50:
            print("  ✗ 文字太少（%d 字），跳过：%s" % (len(body), r["filename"]))
            fail += 1
            continue

        out_dir = os.path.join(OUT_ROOT, r["system"])
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, safe_name(r["rel_path"]) + ".md")

        head = (
            "---\n"
            "source: %s\n"
            "system: %s\n"
            "format: %s\n"
            "chars: %d\n"
            "extracted_at: %s\n"
            "extractor: extract_office/stdlib\n"
            "---\n\n" % (r["rel_path"].replace("\\", "/"), r["system"],
                         ext, len(body), today)
        )
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(head + body + "\n")
        print("  ✓ %-9s %-34s %6d 字 → %s"
              % (r["system"], r["filename"][:32], len(body),
                 os.path.basename(out_path)[:40]))
        ok += 1

    print("\n完成：成功 %d，失败 %d" % (ok, fail))
    if not args.dry_run and ok:
        print("下一步：python tools/split_chunks.py 重新切片")


if __name__ == "__main__":
    main()
