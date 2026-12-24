"""批量 OCR 岂彰八字笔记前50节缺失的10节扫描版。

串行执行，每节调用 ocr_resumable 的 ocr_pdf()，逐节落盘+断点续传。
用法：
    python tools/ocr_batch_10.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr_resumable import ocr_pdf

FILES = [
    "机器人用/岂彰八字笔记完整版150节/001《阴阳与五行总论》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/003《十天干与十二地支》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/004《 天干五合与争合、妒合》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/009《地支三合和三会的区别》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/014《 年上起月、日上起时以及起大运的方法》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/016《 八字十神总论》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/021《 日坐十神详解（二）》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/022《 怎样压制八字中的恶神》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/023《 天干五行论命之木火篇》讲义.pdf",
    "机器人用/岂彰八字笔记完整版150节/024《 天干五行论命之土金水篇》讲义.pdf",
]

def main():
    for i, rel in enumerate(FILES, 1):
        print("\n===== [%d/%d] %s =====" % (i, len(FILES), rel))
        ocr_pdf(rel, system="bazi", dpi=200)
    print("\n全部 10 节 OCR 完成。")

if __name__ == "__main__":
    main()
