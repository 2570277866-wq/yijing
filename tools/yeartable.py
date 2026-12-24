# -*- coding: utf-8 -*-
"""逐年对照年表：把各体系的「年份信息」按年排开，各列独立，不合并。

用途：给定年份，一屏看到这一年各体系各说了什么。
      **各体系分列，不互证、不合并**（见 02_rules/两系分立.md）。

列的含义：
    干支      年干支（客观）
    八宅男/女  该年出生者的命卦（八宅派；逐年确定，已与资料表核对 8/8）
    星斗       该年有无年度条文（目前仅 2023）
    八字流年   该年流年干支 + 与某盘的十神关系（需绑盘，此处只给干支）
    奇门       需起局，年份不参与，恒为空

用法：
    python tools/yeartable.py --from 2026 --to 2045
    python tools/yeartable.py --from 1984 --to 2043 --out 08_samples/逐年对照表.md
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "04_engine"))

from bazhai.paipan import ming_gua

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 星斗风水已知的年度条文（唯一来源：秘籍（一）p7–p8）
XINGDOU_YEARS = {
    2023: "卯、未（黄泉位）、乾（乾坤扭转位）三宫，共 15 条",
}


def ganzhi(y: int) -> str:
    return GAN[(y - 4) % 10] + ZHI[(y - 4) % 12]


def row(y: int) -> dict:
    m = ming_gua(y, "男")
    f = ming_gua(y, "女")
    return {
        "年": y,
        "干支": ganzhi(y),
        "男": "%s（%s·%s）" % (m["gua"], m["num"], m["group"]),
        "女": "%s（%s·%s）" % (f["gua"], f["num"], f["group"]),
        "星斗": XINGDOU_YEARS.get(y, "—"),
        "八字流年": ganzhi(y),
        "奇门": "需起局",
    }


def render(y0: int, y1: int) -> str:
    L = []
    L.append("# 逐年对照年表（%d–%d）" % (y0, y1))
    L.append("")
    L.append("> **各体系分列，不合并、不互证。**（见 `02_rules/两系分立.md`）")
    L.append("> 生成：`tools/yeartable.py`")
    L.append("")
    L.append("## 列的含义")
    L.append("")
    L.append("| 列 | 是什么 | 硬度 |")
    L.append("|---|---|---|")
    L.append("| 年 / 干支 | 公元年与年干支 | 客观，可复算 |")
    L.append("| 八宅男 / 女 | **该年出生者**的命卦（卦·数·东西四） | 客观；已与资料表核对 8/8 |")
    L.append("| 星斗 | 该年有无星斗年度条文 | 仅 2023 一年有，其余为空 |")
    L.append("| 八字流年 | 该年流年干支 | 客观；**十神要看具体日主，此列不给** |")
    L.append("| 奇门 | 锁单宫看时刻，不看年 | 恒空 |")
    L.append("")
    L.append("## 年表")
    L.append("")
    L.append("| 年 | 干支 | 八宅男 | 八宅女 | 星斗年度条文 | 八字流年 | 奇门 |")
    L.append("|---|---|---|---|---|---|---|")
    for y in range(y0, y1 + 1):
        r = row(y)
        star = r["星斗"]
        if star != "—":
            star = "**%s**" % star
        L.append("| %d | %s | %s | %s | %s | %s | %s |"
                 % (r["年"], r["干支"], r["男"], r["女"], star, r["八字流年"], r["奇门"]))
    L.append("")
    L.append("## 读法")
    L.append("")
    L.append("1. **八宅两列**是该年**出生者**的命卦，不是该年的吉凶。出生年定命卦，命卦定东四/西四，再配宅。")
    L.append("2. **星斗列**只有 2023 有内容。其余年份空白，不是遗漏，是资料没有。")
    L.append("3. **八字流年列**只给干支。要知道这一年对某人意味着什么，必须绑那张盘（日主、用神、大运），否则同一年对不同人是相反的事。")
    L.append("4. **奇门列**恒空。锁单宫看的是问事那一刻的盘，年份不参与。")
    L.append("")
    L.append("**这张表能回答的：这一年是什么干支、这年出生的人是什么命卦、星斗有没有这一年的条文。**")
    L.append("**不能回答的：这一年某人吉凶如何。** 那需要绑盘，且各体系分开算。")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="逐年对照年表（各体系分列）")
    ap.add_argument("--from", dest="y0", type=int, default=2026)
    ap.add_argument("--to", dest="y1", type=int, default=2045)
    ap.add_argument("--out", help="写入 md 文件")
    args = ap.parse_args()
    if args.y0 > args.y1:
        ap.error("--from 不能大于 --to")
    text = render(args.y0, args.y1)
    if args.out:
        p = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        open(p, "w", encoding="utf-8").write(text)
        print("已写入 %s（%d 行）" % (p, args.y1 - args.y0 + 1))
    else:
        print(text)


if __name__ == "__main__":
    main()
