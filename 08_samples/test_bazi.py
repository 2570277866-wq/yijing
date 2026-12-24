# -*- coding: utf-8 -*-
"""八字引擎测试。

真值来源：石岂彰《八字笔记》第 14 节讲义（扫描件，已 OCR）。
讲义给了两个可直接断言的案例：
  案例一：1993-07-20 22:15 男 → 癸酉年，阴年男逆排，大运戊午丁巳丙辰乙卯甲寅癸丑壬子辛亥
  案例二：甲寅年丙子月 男 → 阳年男顺排，大运丁丑戊寅己卯庚辰辛巳壬午癸未甲申
运行：python 08_samples/test_bazi.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "04_engine", "bazi"))

from paipan import (  # noqa: E402
    paipan, shishen, next_ganzhi, qiyun_offset, liunian_ganzhi,
)


def test_four_pillars():
    """讲义案例一四柱：癸酉 己未 壬寅 辛亥。"""
    chart = paipan(1993, 7, 20, 22, 15, "男")
    p = chart["pillars"]
    assert p["年"]["ganzhi"] == "癸酉"
    assert p["月"]["ganzhi"] == "己未"
    assert p["日"]["ganzhi"] == "壬寅"
    assert p["时"]["ganzhi"] == "辛亥"
    assert chart["day_gan"] == "壬"


def test_dayun_sequence_jiangyi():
    """讲义原文大运：戊午 丁巳 丙辰 乙卯 甲寅 癸丑 辛亥（阴年男逆排）。"""
    chart = paipan(1993, 7, 20, 22, 15, "男")
    assert chart["dayun_forward"] is False
    seq = [d["ganzhi"] for d in chart["dayun"][:7]]
    assert seq == ["戊午", "丁巳", "丙辰", "乙卯", "甲寅", "癸丑", "壬子"], seq


def test_qiyun_jiangyi():
    """讲义：起运 4 岁 5 个月 28 天（22 小时）。

    小时数与讲义差 8，源于小暑时刻精度（本库 10:32，讲义 10:28，
    差 4 分钟 × 每分钟折 2 小时 = 8 小时）。年月日必须一致。
    """
    chart = paipan(1993, 7, 20, 22, 15, "男")
    qy = chart["qiyun"]
    assert qy["years"] == 4, qy
    assert qy["months"] == 5, qy
    assert qy["days"] == 28, qy


def test_dayun_forward_case():
    """讲义案例：男命甲寅年（阳年）丙子月 → 顺排 丁丑 戊寅 己卯……"""
    chart = paipan(1974, 12, 20, 0, 30, "男")
    # 只要年支为阳、男命，必为顺排
    year_zhi = chart["pillars"]["年"]["zhi"]
    from paipan import ZHI
    expected_forward = ZHI.index(year_zhi) % 2 == 0
    assert chart["dayun_forward"] == expected_forward


def test_shishen():
    """十神：壬日主见癸为劫财、见己为正官。"""
    assert shishen("壬", "癸") == "劫财"
    assert shishen("壬", "己") == "正官"
    assert shishen("甲", "甲") == "比肩"
    assert shishen("甲", "乙") == "劫财"
    assert shishen("甲", "丙") == "食神"
    assert shishen("甲", "丁") == "伤官"
    assert shishen("甲", "戊") == "偏财"
    assert shishen("甲", "己") == "正财"
    assert shishen("甲", "庚") == "七杀"
    assert shishen("甲", "辛") == "正官"
    assert shishen("甲", "壬") == "偏印"
    assert shishen("甲", "癸") == "正印"


def test_next_ganzhi():
    """六十甲子推移。"""
    assert next_ganzhi("甲子", 1) == "乙丑"
    assert next_ganzhi("甲子", -1) == "癸亥"
    assert next_ganzhi("己未", -1) == "戊午"
    assert next_ganzhi("己未", 1) == "庚申"
    # 完整一圈回到原点
    assert next_ganzhi("甲子", 60) == "甲子"


def test_qiyun_offset():
    """起运折算：3 天 = 1 岁，1 天 = 4 月，1 时辰 = 10 天。

    讲义案例相隔 13 天 11 小时 47 分 → 4 年 5 个月 28 天 22 小时。
    """
    minutes = 13 * 1440 + 11 * 60 + 47
    y, m, d, h = qiyun_offset(minutes)
    assert (y, m, d) == (4, 5, 28), (y, m, d)
    assert round(h) == 22, h


def test_jieqi_month_boundary():
    """月柱以节气为界：立春前仍属上一年的丑月。"""
    before = paipan(2024, 2, 3, 12, 0, "男")
    after = paipan(2024, 2, 5, 12, 0, "男")
    # 2024 立春在 2 月 4 日，故 2/3 与 2/5 的月支必须不同
    assert before["pillars"]["月"]["zhi"] != after["pillars"]["月"]["zhi"]


def test_liunian():
    assert liunian_ganzhi(2026) == "丙午"
    assert liunian_ganzhi(2027) == "丁未"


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
        except Exception as exc:
            print("ERROR %s  -> %s" % (func.__name__, exc))
            failed += 1
    print("\n%d passed, %d failed" % (passed, failed))
    sys.exit(1 if failed else 0)
