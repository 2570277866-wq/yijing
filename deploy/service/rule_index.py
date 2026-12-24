# -*- coding: utf-8 -*-
"""
判据检索模块（可溯源）

职责：
    把知识库里的「判据」建成可检索索引，支持按关键词/章节号定位，
    返回【文件路径 + 节号 + 标题 + 行号 + 原文】。

判据源分级（决定引用优先级）：
    L1  石岂彰八字150节   01_normalized/bazi/岂彰八字笔记完整版150节__NNN《标题》
        —— 本门正源，可引「第NNN节」。
    L2  判据操作细则       02_rules/mingli/、02_rules/ziwei/
        —— 本门落地细则，可引「文件名 + 章节标题」。
    L3  其他归一化资料     01_normalized/ 下非石岂彰的资料
        —— 仅作参考，引用时标注「非本门」。

设计约束（弱化推理）：
    本模块只做「检索 + 定位出处」，不做任何判断。初稿生成器从这里取原文，
    每条结论的「依据」就是这里返回的原文，保证可点开对照。
"""

import os
import re

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

BAZI_DIR = os.path.join(ROOT, "01_normalized", "bazi")
RULES_MINGLI_DIR = os.path.join(ROOT, "02_rules", "mingli")
RULES_ZIWEI_DIR = os.path.join(ROOT, "02_rules", "ziwei")

# 石岂彰150节文件名模式：岂彰八字笔记完整版150节__NNN《标题》.md
SHI_RE = re.compile(r"岂彰八字笔记完整版150节__(?P<num>\d{1,3})[《 ]?(?P<title>.*?)[》]?\.md$")


class RuleEntry:
    """一条判据。"""
    def __init__(self, source, level, jie=None, title="", lines="", text=""):
        self.source = source        # 文件绝对路径
        self.level = level          # L1/L2/L3
        self.jie = jie              # 节号（仅 L1）
        self.title = title          # 章节标题
        self.lines = lines          # 行号范围，如 "31-43"
        self.text = text            # 原文

    def cite(self):
        """生成引用串。"""
        rel = os.path.relpath(self.source, ROOT).replace("\\", "/")
        if self.jie:
            return "[%s 第%s节《%s》 @%s]" % (rel, self.jie, self.title, self.lines)
        return "[%s §%s @%s]" % (rel, self.title, self.lines)

    def to_dict(self):
        return {
            "source": os.path.relpath(self.source, ROOT).replace("\\", "/"),
            "level": self.level,
            "jie": self.jie,
            "title": self.title,
            "lines": self.lines,
            "text": self.text,
            "cite": self.cite(),
        }


def _load_150jie():
    """加载石岂彰150节（L1），按节号建索引，全文作为一条。"""
    entries = []
    for fn in sorted(os.listdir(BAZI_DIR)):
        if "岂彰八字笔记完整版150节" not in fn:
            continue
        m = SHI_RE.search(fn)
        if not m:
            continue
        jie = m.group("num").lstrip("0")
        title = m.group("title").strip() or fn
        path = os.path.join(BAZI_DIR, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception:
            continue
        entries.append(RuleEntry(path, "L1", jie=jie, title=title,
                                 lines="全文", text=text))
    return entries


def _load_rules():
    """加载判据操作细则（L2），按 ## 章节切分。"""
    entries = []
    for d in (RULES_MINGLI_DIR, RULES_ZIWEI_DIR):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".md"):
                continue
            path = os.path.join(d, fn)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read()
            except Exception:
                continue
            lines = raw.split("\n")
            # 切分 ## 章节
            sections = []  # (title, start_line)
            for i, ln in enumerate(lines):
                if ln.startswith("## "):
                    sections.append((ln[3:].strip(), i))
            if not sections:
                # 无二级标题，整篇作为一条
                entries.append(RuleEntry(path, "L2", title=fn[:-3],
                                         lines="1-%d" % len(lines), text=raw))
                continue
            for idx, (title, start) in enumerate(sections):
                end = sections[idx + 1][1] if idx + 1 < len(sections) else len(lines)
                body = "\n".join(lines[start:end]).strip()
                if not body:
                    continue
                entries.append(RuleEntry(
                    path, "L2", title=title,
                    lines="%d-%d" % (start + 1, end), text=body))
    return entries


def build_index():
    """构建完整判据索引。返回 list[RuleEntry]。"""
    idx = []
    idx.extend(_load_150jie())
    idx.extend(_load_rules())
    return idx


def search(entries, keywords, limit=8):
    """
    关键词检索。keywords 可以是 str 或 list[str]。
    评分：命中节号/标题加分，命中正文加分；按分数排序。
    返回 list[RuleEntry]（已按分数降序）。
    """
    if isinstance(keywords, str):
        keywords = [keywords]
    scored = []
    for e in entries:
        score = 0
        hay_title = (e.title or "")
        hay_text = (e.text or "")
        for kw in keywords:
            if not kw:
                continue
            if kw in hay_title:
                score += 5
            if kw in hay_text:
                score += 1
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: -x[0])
    return [e for _, e in scored[:limit]]


if __name__ == "__main__":
    import sys
    idx = build_index()
    print("索引条数：%d" % len(idx))
    print("L1（150节）：%d 条" % sum(1 for e in idx if e.level == "L1"))
    print("L2（细则）：%d 条" % sum(1 for e in idx if e.level == "L2"))
    if len(sys.argv) > 1:
        kw = sys.argv[1:]
        print("\n检索：%s" % " ".join(kw))
        for e in search(idx, kw, limit=5):
            print("-" * 60)
            print(e.cite())
            print(e.text[:200])
