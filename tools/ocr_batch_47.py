"""批量 OCR「47份易学资料」中缺失的35份扫描版。

串行执行，每份调用 ocr_resumable 的 ocr_pdf()，逐份落盘+断点续传。
用法：
    python tools/ocr_batch_47.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr_resumable import ocr_pdf

BASE = "机器人用/47份易学资料"

# (system, 文件名) 列表，按门类排序：八字/紫微/奇门/六爻/六壬/梅花/风水/相学/符咒占星杂类
FILES = [
    ("bazi", "《八字实战秘法公开》.pdf"),
    ("bazi", "《八字预测》.pdf"),
    ("bazi", "八字泄天机上.pdf"),
    ("ziwei", "-神妙玄微紫微斗数.pdf"),
    ("ziwei", "吴情-紫微斗数精解速成.pdf"),
    ("ziwei", "沉平山-紫微斗数占病断诀实例.pdf"),
    ("meihua", "梅花易数预测学.pdf"),
    ("liuyao", "六爻趋避初探 王虎应.pdf"),
    ("liuyao", "六爻预测学理论全集（吕文艺）.pdf"),
    ("liuyao", "《大六壬金口诀预测学全书》.pdf"),
    ("liuyao", "六壬通天.pdf"),
    ("fengshui", "《望气寻龙诀》.pdf"),
    ("fengshui", "《民间风水一点通》(完整版).pdf"),
    ("fengshui", "《阴宅四大局秘传》（古籍）.pdf"),
    ("fengshui", "中国罗盘四十九层详解上册.pdf"),
    ("fengshui", "住宅风水图解.pdf"),
    ("fengshui", "八卦风水学.pdf"),
    ("fengshui", "堪舆经.pdf"),
    ("fengshui", "奇门堪舆学-.pdf"),
    ("fengshui", "寻龙点穴家传手抄秘本.pdf"),
    ("fengshui", "开运阳宅.pdf"),
    ("fengshui", "风水学的运用与调整.pdf"),
    ("fengshui", "[家居风水植物].pdf"),
    ("xiangxue", "通天神相.pdf"),
    ("misc", "《算命透视》.pdf"),
    ("misc", "《解梦灵书》.pdf"),
    ("misc", "《轻松学占星》.pdf"),
    ("misc", "八         卦.pdf"),
    ("misc", "十五套笔记整理版.pdf"),
    ("misc", "占星术 星相学.pdf"),
    ("misc", "命理天机一掌经.pdf"),
    ("misc", "张天师符咒.pdf"),
    ("misc", "符咒全书.pdf"),
    ("misc", "符箓.pdf"),
    ("misc", "茅山符咒制煞秘芨.pdf"),
]

def main():
    for i, (sys_name, f) in enumerate(FILES, 1):
        rel = os.path.join(BASE, f)
        print("\n===== [%d/%d] %s (%s) =====" % (i, len(FILES), rel, sys_name))
        ocr_pdf(rel, system=sys_name, dpi=150)
    print("\n全部 35 份 OCR 完成。")

if __name__ == "__main__":
    main()
