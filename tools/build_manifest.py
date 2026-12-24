"""扫描 00_raw 生成资料清单 manifest.csv。

原始包按"课程/作者"组织，不按知识体系组织（例如星斗风水被放在"奇门遁甲"目录下）。
这里按目录规则映射到知识体系，作为后续清洗、切分、检索路由的依据。
原始文件不动，只建索引。
"""
import csv
import os
import sys

RAW = r"C:\Users\Administrator\WorkBuddy\易经\00_raw"
OUT = r"C:\Users\Administrator\WorkBuddy\易经\03_index\manifest.csv"

# 顺序敏感：先匹配到的规则生效
ROOT_WRAPPER = "机器人用"

# 主题维度：按内容归类，与 system（流派/课程归属）正交。
# 例如「倪海厦地脉道」system=tianji、topic=fengshui；
# 「紫微斗数与住宅办公风水」system=ziwei、topic=fengshui。
TOPIC_RULES = [
    ("fengshui", ["风水", "堪舆", "阳宅", "阴宅", "罗盘", "罗经", "八宅", "玄空",
                  "葬经", "葬书", "寻龙", "点穴", "立向", "二十四山", "宅经",
                  "地理五诀", "金锁玉关", "明堂", "砂水", "种生基", "地脉道",
                  "地理人子须知", "宅", "开运"]),
    ("zeri", ["择吉", "择日", "吉日"]),
    ("xiangxue", ["相学", "面相", "手相", "体相", "观气", "相术", "识人"]),
    ("liuyao", ["六爻", "梅花", "起卦", "断卦"]),
    ("qimen", ["奇门", "遁甲"]),
    ("mingli", ["八字", "紫微", "斗数", "命理", "四柱", "十神", "大运", "流年",
                "子平", "滴天髓", "三命通会", "渊海子平", "穷通宝鉴", "神峰通考",
                "千里命稿", "盲派", "命卦", "推命"]),
    ("yijing", ["易经", "周易", "卦", "河图", "洛书", "爻"]),
]

SYSTEM_RULES = [
    ("石岂彰紫微斗数", "ziwei"),
    ("岂彰八字笔记", "bazi"),
    ("石岂彰六爻", "liuyao"),
    ("梅花易数", "meihua"),
    ("曾申大相学", "xiangxue"),
    ("相学", "xiangxue"),
    ("种生基", "fengshui"),
    ("于城道笔记", "qimen"),
    ("奇门遁甲", "qimen"),
    ("【03】基础学习资料", "classics"),
    ("04.天纪电子书及资料", "tianji"),
    ("47份易学资料", "misc"),
]

# 文件名级覆盖：优先级最高
NAME_OVERRIDES = [
    ("星斗风水", "fengshui"),
    ("风水", "fengshui"),
    ("择吉", "zeri"),
    ("择日", "zeri"),
]

# 不进入知识库的文件
EXCLUDE_EXT = {".db", ".exe", ".apk", ".7z", ".zip", ".mp3", ".mp4"}


def resolve_system(rel_path, filename):
    # 解压后多一层包名目录，去掉后再匹配
    normalized = rel_path.replace(os.sep, "/")
    if normalized.startswith(ROOT_WRAPPER + "/"):
        normalized = normalized[len(ROOT_WRAPPER) + 1:]
    for keyword, system in NAME_OVERRIDES:
        if keyword in filename:
            return system
    for keyword, system in SYSTEM_RULES:
        if keyword in normalized:
            return system
    return "unclassified"


def resolve_topic(filename, rel_path):
    haystack = rel_path.replace(os.sep, "/") + filename
    for topic, keywords in TOPIC_RULES:
        for keyword in keywords:
            if keyword in haystack:
                return topic
    return "other"


def main():
    if not os.path.isdir(RAW):
        sys.exit("原始目录不存在: %s" % RAW)

    rows = []
    for root, dirs, files in os.walk(RAW):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, RAW)
            ext = os.path.splitext(name)[1].lower()
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            rows.append(
                {
                    "rel_path": rel,
                    "filename": name,
                    "ext": ext,
                    "size_mb": round(size / 1024 / 1024, 2),
                    "system": resolve_system(rel, name),
                    "topic": resolve_topic(name, rel),
                    "top_dir": rel.split(os.sep)[0],
                    "probe_kind": "",
                    "pages": 0,
                    "included": "n" if ext in EXCLUDE_EXT else "y",
                }
            )

    # 合并 PDF 探测结果（若已生成）
    probe_path = os.path.join(os.path.dirname(OUT), "pdf_probe.csv")
    if os.path.exists(probe_path):
        with open(probe_path, encoding="utf-8-sig") as f:
            probe = {r["rel_path"]: r for r in csv.DictReader(f)}
        for row in rows:
            info = probe.get(row["rel_path"])
            if info:
                row["probe_kind"] = info["kind"]
                row["pages"] = info["pages"]

    rows.sort(key=lambda r: (r["topic"], r["system"], r["rel_path"]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["rel_path", "filename", "ext", "size_mb", "system",
                        "topic", "top_dir", "probe_kind", "pages", "included"],
        )
        writer.writeheader()
        writer.writerows(rows)

    print("total files: %d" % len(rows))
    print("written: %s" % OUT)
    print()

    print("按主题（topic）统计：")
    print("%-12s %6s %10s %8s %8s" % ("topic", "files", "size_mb", "text", "scan"))
    topic_agg = {}
    for r in rows:
        if r["included"] != "y":
            continue
        slot = topic_agg.setdefault(r["topic"], [0, 0.0, 0, 0])
        slot[0] += 1
        slot[1] += r["size_mb"]
        if r["probe_kind"] == "text":
            slot[2] += 1
        elif r["probe_kind"] == "scan":
            slot[3] += 1
    for topic, (count, size, text, scan) in sorted(
        topic_agg.items(), key=lambda x: -x[1][1]
    ):
        print("%-12s %6d %10.1f %8d %8d" % (topic, count, size, text, scan))

    print()
    print("按体系（system）统计：")
    print("%-14s %6s %10s" % ("system", "files", "size_mb"))
    agg = {}
    for r in rows:
        if r["included"] != "y":
            continue
        agg.setdefault(r["system"], [0, 0.0])
        agg[r["system"]][0] += 1
        agg[r["system"]][1] += r["size_mb"]
    for system, (count, size) in sorted(agg.items(), key=lambda x: -x[1][1]):
        print("%-14s %6d %10.1f" % (system, count, size))


if __name__ == "__main__":
    main()
