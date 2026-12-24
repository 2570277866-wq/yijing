# -*- coding: utf-8 -*-
"""场景：家居环境调理。

把两套引擎串起来出一份调理建议，验证端到端链路能不能跑通。

分工（重要，不可混用）
--------------------
八宅：定方位吉凶。以年命定伏位，布八星，给出每个方位宜作何用。
紫微：定人事倾向。命盘十二宫看出此人本命关注点（健康、财、事业等）。
两者结论冲突时，方位一律以八宅为准，紫微只用于解释"为什么这个方位
对他特别重要"，不另出一套方位。

合规：本模块输出的是空间使用建议，不涉及医疗诊断、投资收益承诺。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "04_engine")


def _load(name, rel_path):
    """按路径加载模块。

    两个引擎的入口文件都叫 paipan.py，用 sys.path + import 会互相覆盖，
    这里按文件路径显式加载，避免命名冲突。
    """
    path = os.path.abspath(os.path.join(ENGINE, rel_path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_bazhai = _load("bazhai_engine", os.path.join("bazhai", "paipan.py"))
_ziwei = _load("ziwei_engine", os.path.join("ziwei", "paipan.py"))

analyze = _bazhai.analyze
ming_gua = _bazhai.ming_gua
ziwei_paipan = _ziwei.paipan


COMPLIANCE = (
    "【说明】以上为传统空间文化与环境布局参考，属文化咨询范畴，"
    "不构成医疗、投资、法律或工程建议。涉及健康问题请就医，"
    "涉及房屋结构改动请咨询持证设计或施工单位。"
)


def home_adjust(year, month, day, hour, minute, gender, zuoxiang_degree=None):
    """家居调理方案。"""
    lines = []
    lines.append("=" * 66)
    lines.append("家居环境调理方案")
    lines.append("=" * 66)

    # ---------- 八宅：方位 ----------
    info = ming_gua(year, gender)
    report = analyze(info["gua"], base="命卦")

    lines.append("")
    lines.append("一、方位吉凶（八宅法，以年命定伏位）")
    lines.append("-" * 66)
    lines.append("%d 年生%s，命卦【%s】，属%s命，本位在%s" % (
        year, gender, report["ben_gua"], report["group"], report["ben_direction"]))
    lines.append("")
    lines.append("%-6s %-8s %-4s %s" % ("方位", "星", "吉凶", "宜作"))

    for row in report["rows"]:
        lines.append("%-6s %-8s %-4s %s" % (
            row["direction"], row["star"], row["luck"], row["advice"]))

    # 三要素配置（门、主、灶）
    lines.append("")
    lines.append("二、三要素配置（门、主卧、灶）")
    lines.append("-" * 66)
    good = [r for r in report["rows"] if r["star"] in ("生气", "天医", "延年")]
    bad = [r for r in report["rows"] if r["star"] in ("绝命", "五鬼", "六煞", "祸害")]

    lines.append("宜用方位：%s" % "、".join("%s(%s)" % (r["direction"], r["star"]) for r in good))
    lines.append("宜避方位：%s" % "、".join("%s(%s)" % (r["direction"], r["star"]) for r in bad))
    lines.append("")
    lines.append("大门：宜开在%s方位；忌开在%s方位。" % (
        "、".join(r["direction"] for r in good[:2]),
        "、".join(r["direction"] for r in bad[:2])))
    lines.append("主卧：首选%s（%s）。" % (good[0]["direction"], good[0]["star"]))
    lines.append("灶位：宜压%s，火口朝向%s。" % (
        "、".join(r["direction"] for r in bad[:1]),
        "、".join(r["direction"] for r in good[:2])))

    # ---------- 紫微：人事倾向 ----------
    lines.append("")
    lines.append("三、本命关注点（紫微，用于解释重点）")
    lines.append("-" * 66)
    chart = ziwei_paipan(year, month, day, hour, minute, gender)
    lines.append("命宫%s、身宫%s、%s、紫微在%s" % (
        chart["ming_gong"], chart["shen_gong"], chart["wuxing_ju"], chart["ziwei"]))

    ming_stars = chart["palaces"][chart["ming_gong"]]["stars"]
    lines.append("命宫星曜：%s" % ("、".join(ming_stars) if ming_stars else "空宫"))

    # 找出化忌所在宫，提示重点
    ji = chart["sihua"]["忌"]
    ji_palace = None
    for zhi, p in chart["palaces"].items():
        if ji in p["stars"]:
            ji_palace = p["name"]
            break
    if ji_palace:
        lines.append("生年化忌在【%s】宫，此人在该宫代表的事项上易有执念与耗损，" % ji_palace)
        lines.append("空间布局上应优先保证该宫对应方位的整洁与明亮。")

    # ---------- 落地清单 ----------
    lines.append("")
    lines.append("四、可执行清单")
    lines.append("-" * 66)
    seq = 0
    for row in report["rows"]:
        if row["star"] in ("生气", "天医", "延年"):
            seq += 1
            lines.append("%d. %s（%s，%s）：%s" % (
                seq, row["direction"], row["gua"], row["star"], row["advice"]))
    for row in report["rows"]:
        if row["star"] in ("绝命", "五鬼"):
            seq += 1
            lines.append("%d. %s（%s，%s）：保持整洁、光线充足，不放床位，可置储物或卫浴" % (
                seq, row["direction"], row["gua"], row["star"]))

    lines.append("")
    lines.append(COMPLIANCE)
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) >= 5:
        y, mo, d, h = (int(x) for x in sys.argv[1:5])
        g = sys.argv[5] if len(sys.argv) > 5 else "男"
        mi = int(sys.argv[6]) if len(sys.argv) > 6 else 0
        print(home_adjust(y, mo, d, h, mi, g))
    else:
        print(home_adjust(1984, 3, 15, 9, 30, "男"))
