# -*- coding: utf-8 -*-
"""紫微排盘引擎测试。

核心样本来自石岂彰讲义第 9 节的完整排盘案例，讲义把每一步的结果都写出来了，
因此可以直接当作断言用。这是本项目唯一的"真值来源"——不是我自己推的，
是资料原文给的。

运行：
    python 08_samples/test_paipan.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "04_engine", "ziwei"))

from paipan import paipan  # noqa: E402


def star_palace(chart, star):
    """查某星落在哪个地支。"""
    for zhi, info in chart["palaces"].items():
        if star in info["stars"]:
            return zhi
    return None


def test_nayin_all_sixty():
    """六十甲子纳音全量校验。

    这条测试是补漏得来的：原测试只用了讲义案例（命宫丁卯），而丁卯落在
    六十甲子的前 10 组，旧公式在这 10 组碰巧正确，所以 bug 一直没被发现。
    实际上从甲戌（第 11 组）开始全错，导致五行局错、紫微星位置错、整盘错位。
    以后凡涉及干支索引的改动，必须跑这条。
    """
    from paipan import nayin_of

    truth = [
        "海中金", "海中金", "炉中火", "炉中火", "大林木", "大林木",
        "路旁土", "路旁土", "剑锋金", "剑锋金", "山头火", "山头火",
        "涧下水", "涧下水", "城头土", "城头土", "白蜡金", "白蜡金",
        "杨柳木", "杨柳木", "泉中水", "泉中水", "屋上土", "屋上土",
        "霹雳火", "霹雳火", "松柏木", "松柏木", "长流水", "长流水",
        "沙中金", "沙中金", "山下火", "山下火", "平地木", "平地木",
        "壁上土", "壁上土", "金箔金", "金箔金", "覆灯火", "覆灯火",
        "天河水", "天河水", "大驿土", "大驿土", "钗钏金", "钗钏金",
        "桑柘木", "桑柘木", "大溪水", "大溪水", "沙中土", "沙中土",
        "天上火", "天上火", "石榴木", "石榴木", "大海水", "大海水",
    ]
    gan_set = "甲乙丙丁戊己庚辛壬癸"
    zhi_set = "子丑寅卯辰巳午未申酉戌亥"
    for i in range(60):
        gz = gan_set[i % 10] + zhi_set[i % 12]
        got = nayin_of(gz[0], gz[1])
        assert got == truth[i], "%s 算得 %s，应为 %s" % (gz, got, truth[i])


def test_wuxing_ju_derivation():
    """五行局必须由命宫纳音推出，抽查几个已知组合。"""
    from paipan import nayin_of, wuxing_of_nayin, WUXING_JU

    cases = {
        "庚辰": ("白蜡金", 4),   # 金四局
        "辛卯": ("松柏木", 3),   # 木三局
        "丁卯": ("炉中火", 6),   # 火六局
        "甲子": ("海中金", 4),
        "丙寅": ("炉中火", 6),
        "壬戌": ("大海水", 2),   # 水二局
        "戊辰": ("大林木", 3),
    }
    for gz, (nayin, ju) in cases.items():
        assert nayin_of(gz[0], gz[1]) == nayin, gz
        assert WUXING_JU[wuxing_of_nayin(nayin)] == ju, gz


def test_jiangyi_case():
    """讲义原例：公历 2009-06-20 06:00 男。

    讲义原文可核对之处：
    - 2009 年己丑年，农历五月廿八，6 点为卯时
    - 命宫卯、身宫酉（寅起正月顺至五月得午，午起子时逆数至卯时）
    - 命宫丁卯，丙寅丁卯炉中火 → 火六局
    - 火六局廿八日，紫微在申
    """
    chart = paipan(2009, 6, 20, 6, 0, "男")

    assert chart["year_ganzhi"] == "己丑"
    assert chart["hour_zhi"] == "卯"
    assert chart["ming_gong"] == "卯", chart["ming_gong"]
    assert chart["shen_gong"] == "酉", chart["shen_gong"]
    assert chart["nayin"] == "炉中火", chart["nayin"]
    assert chart["wuxing_ju"] == "火六局", chart["wuxing_ju"]
    assert chart["ziwei"] == "申", chart["ziwei"]
    assert chart["ju_num"] == 6

    # 四化：己武贪梁曲
    assert chart["sihua"] == {"禄": "武曲", "权": "贪狼", "科": "天梁", "忌": "文曲"}, chart["sihua"]

    # 讲义明确给出位置的辅星
    expected = {
        "左辅": "申", "右弼": "午",
        "天魁": "子", "天钺": "申",
        "禄存": "午", "擎羊": "未", "陀罗": "巳",
        "文昌": "未", "文曲": "未",
        "火星": "午", "铃星": "丑",
        "天刑": "丑", "天姚": "巳",
        "天马": "申",
        "三台": "亥", "八座": "卯",
        "恩光": "酉", "天贵": "酉",
        "天巫": "巳", "天月": "未", "解神": "子", "阴煞": "午",
    }
    for star, zhi in expected.items():
        actual = star_palace(chart, star)
        assert actual == zhi, "%s 应在%s，实为%s" % (star, zhi, actual)


def test_fourteen_major_stars():
    """十四主星须齐全且各占一宫。"""
    chart = paipan(2009, 6, 20, 6, 0, "男")
    majors = ["紫微", "天机", "太阳", "武曲", "天同", "廉贞",
              "天府", "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军"]
    found = {}
    for star in majors:
        zhi = star_palace(chart, star)
        assert zhi is not None, "缺主星 %s" % star
        found[star] = zhi
    assert len(found) == 14
    # 紫微天府必在寅申同宫
    assert found["紫微"] == found["天府"] == "申"


def test_palace_names_sequence():
    """十二宫自命宫起逆排。"""
    chart = paipan(2009, 6, 20, 6, 0, "男")
    order = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
             "迁移", "交友", "官禄", "田宅", "福德", "父母"]
    for i, name in enumerate(order):
        zhi = chart["ming_gong"]
        from paipan import zhi_of, step
        expected_zhi = zhi_of(step(zhi, -i))
        assert chart["palaces"][expected_zhi]["name"] == name, (name, expected_zhi)


def test_daxian_direction():
    """阴男逆行：己为阴干，男命，大限应自命宫逆行。"""
    chart = paipan(2009, 6, 20, 6, 0, "男")
    assert chart["yin_yang"] == "阴"
    first = chart["daxian"][0]
    second = chart["daxian"][1]
    assert first["age_start"] == 6
    assert first["zhi"] == chart["ming_gong"]
    from paipan import zhi_of, step
    assert second["zhi"] == zhi_of(step(chart["ming_gong"], -1))


def test_ziwei_position_table():
    """紫微定位覆盖五局若干日期，检查范围与整除分支。"""
    from paipan import ziwei_position, ZHI

    # 整除分支：火六局 24 日 → 商4，寅作1顺行4 → 巳
    assert ziwei_position(24, 6) == "巳"
    # 非整除：火六局 28 日 → 讲义给定申
    assert ziwei_position(28, 6) == "申"
    # 边界：初一，水二局 → 商0余1，借1为奇逆行
    pos = ziwei_position(1, 2)
    assert pos in ZHI


def test_gender_branch():
    """阳男顺行、阳女逆行，对照大限起点宫。"""
    from paipan import zhi_of, step

    male = paipan(2009, 6, 20, 6, 0, "男")
    female = paipan(2009, 6, 20, 6, 0, "女")
    # 同年同月同日同时，命宫相同，性别只影响大限方向
    assert male["ming_gong"] == female["ming_gong"]
    assert male["daxian"][1]["zhi"] == zhi_of(step(male["ming_gong"], -1))
    assert female["daxian"][1]["zhi"] == zhi_of(step(female["ming_gong"], 1))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for func in tests:
        try:
            func()
            print("PASS  %s" % func.__name__)
            passed += 1
        except AssertionError as exc:
            print("FAIL  %s  -> %s" % (func.__name__, exc))
            failed += 1
    print("\n%d passed, %d failed" % (passed, failed))
    sys.exit(1 if failed else 0)
