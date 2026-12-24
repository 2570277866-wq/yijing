# -*- coding: utf-8 -*-
"""八宅引擎测试。

真值来源：《八宅明镜》文字版 p13–15 原文给出的游年排布，以及通用命卦公式。
运行：python 08_samples/test_bazhai.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "04_engine", "bazhai"))

from paipan import (  # noqa: E402
    ming_gua, younian_stars, east_west_group, zaoxiang_to_gua, analyze,
)


def test_ming_gua_known_values():
    """命卦公式核对。"""
    assert ming_gua(1984, "男")["gua"] == "兑"
    assert ming_gua(1984, "女")["gua"] == "艮"
    assert ming_gua(2000, "男")["gua"] == "离"
    assert ming_gua(2000, "女")["gua"] == "乾"
    # 5 寄宫：男寄坤、女寄艮
    for year in range(1900, 2100):
        male = ming_gua(year, "男")
        female = ming_gua(year, "女")
        assert male["gua"] in ("乾", "坎", "艮", "震", "巽", "离", "坤", "兑")
        assert female["gua"] in ("乾", "坎", "艮", "震", "巽", "离", "坤", "兑")


def test_younian_kun():
    """原文：坤 天延绝生祸五六 —— 兑 乾 坎 艮 震 巽 离"""
    stars = younian_stars("坤")
    expected = {
        "坤": "伏位", "兑": "天医", "乾": "延年", "坎": "绝命",
        "艮": "生气", "震": "祸害", "巽": "五鬼", "离": "六煞",
    }
    assert stars == expected, stars


def test_younian_qian():
    """原文：乾 六天五祸绝延生 —— 坎 艮 震 巽 离 坤 兑"""
    stars = younian_stars("乾")
    expected = {
        "乾": "伏位", "坎": "六煞", "艮": "天医", "震": "五鬼",
        "巽": "祸害", "离": "绝命", "坤": "延年", "兑": "生气",
    }
    assert stars == expected, stars


def test_younian_all_eight_stars():
    """每卦八星须齐全且不重复。"""
    valid = {"伏位", "生气", "延年", "天医", "绝命", "五鬼", "六煞", "祸害"}
    for gua in ["乾", "坎", "艮", "震", "巽", "离", "坤", "兑"]:
        stars = younian_stars(gua)
        assert len(stars) == 8, (gua, stars)
        assert set(stars.values()) == valid, (gua, stars)
        assert stars[gua] == "伏位"


def test_east_west_group():
    for gua in ("坎", "离", "震", "巽"):
        assert east_west_group(gua) == "东四"
    for gua in ("乾", "坤", "艮", "兑"):
        assert east_west_group(gua) == "西四"


def test_same_group_gets_good_stars():
    """同组（东四配东四、西四配西四）必得四吉星，异组必得四凶星。

    这是八宅法的核心一致性约束，若破坏说明排布错了。
    """
    good = {"伏位", "生气", "延年", "天医"}
    for gua in ["乾", "坎", "艮", "震", "巽", "离", "坤", "兑"]:
        stars = younian_stars(gua)
        for other, star in stars.items():
            same = east_west_group(gua) == east_west_group(other)
            assert (star in good) == same, (gua, other, star, same)


def test_zaoxiang():
    assert zaoxiang_to_gua(0) == "坎"      # 坐正北
    assert zaoxiang_to_gua(90) == "震"     # 坐正东
    assert zaoxiang_to_gua(180) == "离"    # 坐正南
    assert zaoxiang_to_gua(270) == "兑"    # 坐正西
    assert zaoxiang_to_gua(315) == "乾"    # 坐西北


def test_analyze_ordering():
    report = analyze("兑")
    priorities = [r["priority"] for r in report["rows"]]
    assert priorities == sorted(priorities)
    assert report["rows"][0]["star"] == "生气"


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
