"""解压原始资料包到 00_raw，保留原始目录结构。

处理的坑：
1. Windows 打的 zip 用 GBK 编码文件名，zipfile 默认按 cp437 解，需还原。
2. 跳过 Thumbs.db / __MACOSX / ~$ 开头的 Office 临时锁文件。
3. 文件名含 Windows 非法字符时记录失败，不中断整体流程。
"""
import os
import sys
import time
import zipfile

SRC = r"C:\Users\Administrator\Desktop\机器人用.zip"
DST = r"C:\Users\Administrator\WorkBuddy\易经\00_raw"

SKIP_BASENAMES = {"thumbs.db", "desktop.ini", ".ds_store"}


def decode_name(name):
    try:
        return name.encode("cp437").decode("gbk")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def should_skip(path):
    normalized = path.replace("\\", "/")
    if "__MACOSX" in normalized:
        return True
    base = os.path.basename(normalized).lower()
    if base in SKIP_BASENAMES:
        return True
    if base.startswith("~$"):
        return True
    return False


def main():
    if not os.path.exists(SRC):
        sys.exit("源文件不存在: %s" % SRC)

    archive = zipfile.ZipFile(SRC)
    items = archive.infolist()
    total = len(items)
    ok = skipped = 0
    failed = []
    started = time.time()

    for index, item in enumerate(items, 1):
        raw_name = decode_name(item.filename)
        if should_skip(raw_name):
            skipped += 1
            continue

        target = os.path.join(DST, raw_name.replace("/", os.sep))
        if item.is_dir():
            os.makedirs(target, exist_ok=True)
            continue

        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with archive.open(item) as source, open(target, "wb") as dest:
                while True:
                    chunk = source.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    dest.write(chunk)
            ok += 1
        except Exception as exc:
            failed.append((raw_name, str(exc)))

        if index % 100 == 0 or index == total:
            elapsed = time.time() - started
            print(
                "%d/%d  %.0f%%  %.1fs" % (index, total, index * 100.0 / total, elapsed),
                flush=True,
            )

    elapsed = time.time() - started
    print("\ndone  ok=%d  skipped=%d  failed=%d  %.1fs" % (ok, skipped, len(failed), elapsed))
    for name, err in failed[:30]:
        print("FAIL  %s  <- %s" % (name, err))


if __name__ == "__main__":
    main()
