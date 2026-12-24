"""OCR 文本干支校正与校验。

为什么要单独一层：择日书通篇是干支，RapidOCR 会把
壬→王、干→千、艮→良、卯→卵、戌→戍、巳→已 认错。
这类错不会让后续抽表报错，只会静默算出错的五行。

设计原则：
1. **错字只在干支邻域改**：「王」在「王先生」不动，在「王子」改「壬子」。
2. **语义强于单字**：「已酉丑」优先按三合局判为「巳酉丑」，不被 60 甲子规则改错。
3. **不静默改正文**：报告与修正分离，所有修正可回看。

用法：
    python tools/fix_ganzhi.py <md路径>                  # 只报告，不改文件
    python tools/fix_ganzhi.py <md路径> --fix            # 另存 .fixed.md
    python tools/fix_ganzhi.py <md路径> --report out.txt # 存疑清单落盘
"""
import argparse
import os
import re
import sys

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
SHAN24 = "子癸丑艮寅甲卯乙辰巽巳丙午丁未坤申庚酉辛戌乾亥壬"

JIAZI = {"%s%s" % (GAN[i % 10], ZHI[i % 12]) for i in range(60)}
SHAN_PAIRS = {SHAN24[i] + SHAN24[(i + 1) % 24] for i in range(24)}
SHAN_TRIPLES = {SHAN24[i] + SHAN24[(i + 1) % 24] + SHAN24[(i + 2) % 24] for i in range(24)}
SANHE = {"申子辰", "亥卯未", "寅午戌", "巳酉丑"}
SANHUI = {"寅卯辰", "巳午未", "申酉戌", "亥子丑"}
# 语义组合（三合/三会/24 山三连）——判断三字窗口是否成立
SEMANTIC = SANHE | SANHUI | SHAN_TRIPLES

# 单字误识 → 正确字（只在干支邻域生效）
CHAR_FIX = {"王": "壬", "千": "干", "良": "艮", "卵": "卯", "戍": "戌"}
# 整词误识（安全替换）
WORD_FIX = {"天千": "天干", "地文": "地支", "座山": "坐山", "廿四由": "廿四山"}

GANZHI_CHARS = set(GAN + ZHI + SHAN24)
PAIR_RE = re.compile("([%s])([%s])" % (GAN, ZHI))


def is_valid_pair(pair):
    return pair in JIAZI or pair in SHAN_PAIRS


def fix_chars(line):
    """错字只在邻字属于干支/山名时替换。返回 (新行, 修正列表)。"""
    fixes = []
    out = list(line)
    n = len(line)
    for i, ch in enumerate(line):
        if ch not in CHAR_FIX:
            continue
        a = line[i - 1] if i > 0 else ""
        b = line[i + 1] if i + 1 < n else ""
        if a in GANZHI_CHARS or b in GANZHI_CHARS:
            good = CHAR_FIX[ch]
            out[i] = good
            fixes.append(("%s%s%s" % (a, ch, b), "%s%s%s" % (a, good, b)))
    return "".join(out), fixes


def fix_yi(line):
    """处理「已」的三义（巳 / 己 / 副词）。

    判定顺序（语义优先）：
    1. 三字窗口构成三合、三会、24 山三连 → 取对应字
    2. 否则看 60 甲子 / 24 山对
    3. 右邻不是干支字 → 视为副词"已经"，不动
    """
    fixes = []
    out = []
    n = len(line)
    for i, ch in enumerate(line):
        if ch != "已":
            out.append(ch)
            continue
        a = line[i - 1] if i > 0 else ""
        b = line[i + 1] if i + 1 < n else ""
        if b not in GANZHI_CHARS:
            # 「巳时」的常见误写：右邻是"时"时按巳处理（"已经的时间"不构成"已时"）
            if b == "时" and a not in "已一":
                out.append("巳")
                fixes.append(("%s已时" % a, "%s巳时" % a))
                continue
            out.append(ch)
            continue
        hit = None
        for cand in ("巳", "己"):
            t1 = cand + line[i + 1:i + 3]          # 已酉丑 → 巳酉丑
            t2 = line[i - 2:i] + cand               # 乙已 → 乙巳
            if t1 in SEMANTIC or t2 in SEMANTIC:
                hit = cand
                break
        if not hit:
            for cand in ("巳", "己"):
                if (a + cand) in JIAZI or (a + cand) in SHAN_PAIRS \
                        or (cand + b) in JIAZI or (cand + b) in SHAN_PAIRS:
                    hit = cand
                    break
        if hit:
            out.append(hit)
            fixes.append(("%s已%s" % (a, b), "%s%s%s" % (a, hit, b)))
        else:
            out.append(ch)
    return "".join(out), fixes


def scan_line(line):
    """单行校正。返回 (新行, 修正列表, 残留可疑词列表)。纯函数。"""
    fixes = []
    new = line
    for bad, good in WORD_FIX.items():
        if bad in new:
            new = new.replace(bad, good)
            fixes.append((bad, good))
    new, cf = fix_chars(new)
    fixes.extend(cf)
    new, yf = fix_yi(new)
    fixes.extend(yf)

    unknown = []
    for m in PAIR_RE.finditer(new):
        pair = m.group(0)
        if pair not in JIAZI and pair not in SHAN_PAIRS:
            unknown.append(pair)
    return new, fixes, unknown


def process(path, apply_fix=False, report_path=None):
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    out_lines, fix_total, unknown_rows, ambiguous_rows = [], {}, [], []
    for lineno, raw in enumerate(lines, 1):
        line = raw.rstrip("\n")
        new, fixes, unknown = scan_line(line)
        for b, g in fixes:
            key = "%s→%s" % (b, g)
            fix_total[key] = fix_total.get(key, 0) + 1
        if unknown:
            unknown_rows.append((lineno, unknown, new[:70]))
        for m in re.finditer("已", new):
            nxt = new[m.end()] if m.end() < len(new) else ""
            if nxt in GANZHI_CHARS:
                ambiguous_rows.append((lineno, new[:70]))
                break
        out_lines.append(new + "\n")

    total_fix = sum(fix_total.values())
    print("文件：%s" % os.path.basename(path))
    print("行数：%d   已修正：%d 处   残留非法组合：%d 行" % (len(lines), total_fix, len(unknown_rows)))
    for k, v in sorted(fix_total.items(), key=lambda x: -x[1])[:15]:
        print("  %-14s %d" % (k, v))
    for ln, words, ctx in unknown_rows[:15]:
        print("  行%d  %s  | %s" % (ln, "/".join(words), ctx))
    print("未能判定的「已」：%d 处（右邻是干支字，需人工定巳/己）" % len(ambiguous_rows))
    for ln, ctx in ambiguous_rows[:10]:
        print("  行%d  %s" % (ln, ctx))

    if apply_fix:
        dst = os.path.splitext(path)[0] + ".fixed.md"
        with open(dst, "w", encoding="utf-8") as f:
            f.writelines(out_lines)
        print("已写出：%s" % dst)

    if report_path:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("# 残留非法干支组合\n\n")
            for ln, words, ctx in unknown_rows:
                f.write("行%d\t%s\t%s\n" % (ln, "/".join(words), ctx))
            f.write("\n# 未判定的「已」\n\n")
            for ln, ctx in ambiguous_rows:
                f.write("行%d\t%s\n" % (ln, ctx))
        print("存疑清单：%s" % report_path)

    return not unknown_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--report")
    args = ap.parse_args()
    ok = process(args.path, args.fix, args.report)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
