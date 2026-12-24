#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
判分器（score.py）

用途：把一个盲测案例的「预测」与「实际答案」逐条对照，计分，写入记分册。
      严格模式：预测文件一旦存在即视为冻结；答卷指纹必须与生成时一致。

文件约定（均在 08_samples/answers/）：
  {exam_id}.pred.json    我的预测（答卷生成后先写，不可改）
  {exam_id}.actual.json  实际答案（用户提供，后写）

格式：
{
  "_exam": "exam_19760212_2200_1976益阳男_a33df3",   // 对应答卷文件名（不含 .md）
  "学历": "本科（211）",
  "子女数": "2",
  "婚姻": "一婚",
  "职业": "经商",
  "2020": "财运好、发财"
}

用法：
  python tools/score.py --exam exam_19760212_2200_1976益阳男_a33df3
  python tools/score.py --list
  python tools/score.py --board        # 只看累计记分册
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAM_DIR = os.path.join(ROOT, "08_samples", "exams")
ANS_DIR = os.path.join(ROOT, "08_samples", "answers")
BOARD = os.path.join(ROOT, "08_samples", "SCOREBOARD.md")

# 评分权重：完全对=1，部分对=0.5，错=0
PARTIAL_HINTS = ("部分", "沾边", "方向对", "程度不足")


def sha_prefix(path):
    """复算答卷正文（去掉末尾指纹行之后）的指纹，用于检测篡改"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    marker = "\n---\n\n**答卷指纹（SHA256 前16位）："
    if marker in text:
        body = text.split(marker)[0]   # 与生成时 body_orig 完全一致，勿再加换行
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    return None


def load_json(path, label):
    if not os.path.exists(path):
        sys.exit("缺少%s：%s" % (label, path))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def norm(s):
    return re.sub(r"[\s，。、；：（）()\[\]【】\"'·\-—/]", "", str(s))


def load_manual(exam_id, variant=""):
    """人工判分覆盖表：{exam_id}.score{variant}.json

    自动比对是关键词级的，会误判两类情况：
      1) 对冲式预测（"若未生育，则无子女"）—— 答案无论怎样都能"命中"，不可证伪；
      2) 长句中顺带提到答案词（"不是销售" 命中 "销售"）。
    这类必须人工定分，写入 {exam_id}.score.json（分卷则为 .score紫微.json）：
      {"学历": {"score": 0, "why": "预测本科，实为大专"}}
    存在该文件时，逐题优先采用人工分；未列出的题仍走自动比对。
    """
    path = os.path.join(ANS_DIR, exam_id + ".score%s.json" % variant)
    if not os.path.exists(path):
        return {}
    raw = load_json(path, "人工判分表")
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def compare(question, pred, actual):
    """返回 (得分, 说明)。1=对，0.5=部分，0=错"""
    p, a = norm(pred), norm(actual)
    if not p or not a:
        return 0.0, "缺项"
    if p == a:
        return 1.0, "一致"
    # 互相包含视为一致（如"本科（211）" vs "本科"）
    if p in a or a in p:
        return 1.0, "包含"
    # 命中关键词的比例
    common = set(re.findall(r"[\u4e00-\u9fa5]{2,}", p)) & set(re.findall(r"[\u4e00-\u9fa5]{2,}", a))
    if common:
        return 0.5, "部分命中：" + "、".join(sorted(common)[:4])
    return 0.0, "不符"


def run_one(exam_id, verbose=True, variant=""):
    """variant：一套答卷跑两种方法时用（如 variant="紫微"）。

    约定：{exam_id}.pred{variant}.json / .score{variant}.json，
    默认 variant="" 即原来的 .pred.json。
    """
    exam_path = None
    for p in glob.glob(os.path.join(EXAM_DIR, "*.md")):
        if os.path.basename(p).startswith(exam_id):
            exam_path = p
            break
    if not exam_path:
        sys.exit("找不到答卷：%s" % exam_id)

    pred = load_json(os.path.join(ANS_DIR, exam_id + ".pred%s.json" % variant), "预测文件")
    actual = load_json(os.path.join(ANS_DIR, exam_id + ".actual.json"), "实际答案")
    pred = {k: v for k, v in pred.items() if not k.startswith("_")}
    actual = {k: v for k, v in actual.items() if not k.startswith("_")}

    # 指纹校验
    digest_now = sha_prefix(exam_path)
    m = re.search(r"答卷指纹（SHA256 前16位）：`(\w+)`", open(exam_path, encoding="utf-8").read())
    digest_orig = m.group(1) if m else None
    integrity = "OK" if (digest_now and digest_orig and digest_now == digest_orig) else "⚠ 指纹不匹配（答卷可能被改过）"

    manual = load_manual(exam_id, variant)
    rows, total, got = [], 0, 0.0
    for q in pred:
        if q in manual:
            s = float(manual[q].get("score", 0))
            why = "人工判定：" + str(manual[q].get("why", ""))
        else:
            s, why = compare(q, pred[q], actual.get(q, ""))
        rows.append((q, pred[q], actual.get(q, "（未提供）"), s, why))
        total += 1
        got += s

    lines = []
    A = lines.append
    A("## %s%s" % (exam_id, ("  ·  " + variant + "卷") if variant else ""))
    A("")
    A("- 判分时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    A("- 答卷指纹校验：%s" % integrity)
    if variant:
        A("- 方法：%s（与另一卷独立计分，不合并）" % variant)
    A("- 得分：**%.1f / %d = %.0f%%**" % (got, total, got / total * 100))
    A("")
    A("| 题 | 我的预测 | 实际 | 得分 | 说明 |")
    A("|---|---|---|---|---|")
    for q, p_, a_, s, why in rows:
        mark = {1.0: "✓ 1", 0.5: "△ 0.5", 0.0: "✗ 0"}[s]
        A("| %s | %s | %s | %s | %s |" % (q, p_, a_, mark, why))
    A("")

    if verbose:
        print("\n".join(lines))
    return got, total, lines, integrity


def append_board(exam_id, got, total, lines):
    os.makedirs(os.path.dirname(BOARD), exist_ok=True)
    first = not os.path.exists(BOARD)
    with open(BOARD, "a", encoding="utf-8") as f:
        if first:
            f.write("# 盲测记分册\n\n")
            f.write("> 规则：预测先落盘、不许改；分数记在第一版；判分后不得申诉改写。\n\n")
        f.write("\n".join(lines))
        f.write("\n")
    print("已写入记分册：%s" % BOARD)


def show_board():
    if not os.path.exists(BOARD):
        print("记分册还是空的。")
        return
    print(open(BOARD, encoding="utf-8").read())


def list_cases():
    exams = sorted(glob.glob(os.path.join(EXAM_DIR, "*.md")))
    if not exams:
        print("还没有答卷。")
        return
    print("%-46s %-8s %-8s" % ("答卷", "预测", "实际"))
    for p in exams:
        eid = os.path.basename(p)[:-3]
        has_p = os.path.exists(os.path.join(ANS_DIR, eid + ".pred.json"))
        has_a = os.path.exists(os.path.join(ANS_DIR, eid + ".actual.json"))
        print("%-46s %-8s %-8s" % (eid, "有" if has_p else "—", "有" if has_a else "—"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="答卷文件名（不含 .md）或前缀")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--no-write", action="store_true", help="只算分，不写记分册")
    ap.add_argument("--variant", default="", help="方法分卷（如 紫微），对应 .pred紫微.json")
    args = ap.parse_args()

    if args.list:
        list_cases()
        return
    if args.board:
        show_board()
        return
    if not args.exam:
        ap.error("需要 --exam 或 --list / --board")

    got, total, lines, integrity = run_one(args.exam, variant=args.variant)
    if "⚠" in integrity:
        print("\n⚠ 警告：答卷指纹不匹配，本次结果不计入记分册。")
        return
    if not args.no_write:
        append_board(args.exam, got, total, lines)


if __name__ == "__main__":
    main()
