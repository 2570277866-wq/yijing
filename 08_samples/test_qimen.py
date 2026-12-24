# -*- coding: utf-8 -*-
"""
奇门遁甲引擎验收测试
样本来源：01_normalized/qimen/奇门遁甲__【奇门遁甲专题】总讲义.md 第六章「起局举例」

讲义原文（阴遁例）：
  2020 年 7 月 23 日 4 时 → 庚子 癸未 丁卯 壬寅 → 夏至后为阴遁
  大暑上元为阴遁七局
  戊在兑七宫；己在乾六宫；庚在中五宫（寄坤二）；辛在巽四宫；
  壬在震三宫；癸在坤二宫；乙在艮八宫；丙在离九宫；丁在坎一宫
  时柱壬寅 → 旬首甲午 → 甲午辛落巽四 → 值符天辅、值使杜门
  天辅落震三宫；天英落巽四宫
  值使门逆数8次 → 落坤二宫
  空亡辰巳；马星申
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("qm", os.path.join(HERE, "..", "04_engine", "qimen", "paipan.py"))
qm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qm)

PASS = []


def check(name, got, want):
    ok = got == want
    PASS.append(ok)
    print("  %-28s %-16s %-16s %s" % (name, got, want, "OK" if ok else "<<< 错"))


def test_jiangyi_case():
    print("\n[1] 讲义阴遁例：2020-07-23 04:00")
    c = qm.paipan(2020, 7, 23, 4, 0, "讲义例")
    sz = c["sizhu"]
    check("四柱", "%s %s %s %s" % (sz["年"], sz["月"], sz["日"], sz["时"]),
          "庚子 癸未 丁卯 壬寅")
    check("节气", c["jieqi"], "大暑")
    check("阴阳遁", c["dun"], "阴遁")
    check("三元", c["yuan"], "上元")
    check("局数", c["ju"], 7)
    check("旬首", c["xun"], "甲午")
    check("旬首六仪", c["xun_yi"], "辛")
    check("值符", c["zhifu"], "天辅")
    check("值使", c["zhishi"], "杜门")
    check("值符落宫", c["zhifu_gong"], 3)
    check("值使落宫", c["zhishi_gong"], 2)
    check("空亡", "".join(sorted(c["kong"])), "巳辰")
    check("马星", c["ma"], "申")


def test_dipan():
    print("\n[2] 地盘三奇六仪（阴遁七局逆布）")
    c = qm.paipan(2020, 7, 23, 4, 0)
    want = {
        "戊": 7, "己": 6, "庚": 5, "辛": 4, "壬": 3,
        "癸": 2, "乙": 8, "丙": 9, "丁": 1,
    }
    for gan, gong in want.items():
        check("地盘 %s" % gan, c["gong_of_gan"].get(gan), gong)
    # 九宫反查
    check("宫7 地盘干", c["palaces"][7]["earth"], "戊")
    check("宫4 地盘干", c["palaces"][4]["earth"], "辛")
    check("宫5 地盘干", c["palaces"][5]["earth"], "庚")


def test_tianpan():
    print("\n[3] 天盘九星与天盘干")
    c = qm.paipan(2020, 7, 23, 4, 0)
    # 讲义：天辅落震3、天英落巽4
    check("宫3 九星", c["palaces"][3]["star"], "天辅")
    check("宫4 九星", c["palaces"][4]["star"], "天英")
    # 天盘干＝该星原宫的地盘干（讲义：天辅原宫巽4，地盘辛 → 落震3，天盘干辛）
    check("宫3 天盘干", c["palaces"][3]["sky_gan"], "辛")
    check("宫4 天盘干", c["palaces"][4]["sky_gan"], "丙")


def test_doors_gods():
    print("\n[4] 八门与八神")
    c = qm.paipan(2020, 7, 23, 4, 0)
    check("宫2 八门（值使杜门）", c["palaces"][2]["door"], "杜门")
    # 阴遁八神逆排：值符震3 → 螣蛇艮8 → 太阴坎1 → 六合乾6
    check("宫3 八神", c["palaces"][3]["god"], "值符")
    check("宫8 八神", c["palaces"][8]["god"], "螣蛇")
    check("宫1 八神", c["palaces"][1]["god"], "太阴")
    check("宫6 八神", c["palaces"][6]["god"], "六合")


def test_yongshen():
    print("\n[5] 用神落宫")
    c = qm.paipan(2020, 7, 23, 4, 0)
    # 日干丁：地盘在坎1，天盘在乾6（天蓬原宫坎1，地盘丁）
    check("日干丁落宫", c["yong"]["日干"]["gong"], 6)
    # 时干壬：天盘在艮8
    check("时干壬落宫", c["yong"]["时干"]["gong"], 8)
    # 年干庚：中5寄坤2
    check("年干庚落宫(寄坤2)", c["yong"]["年干"]["gong"], 2)


def test_sanyuan_logic():
    print("\n[6] 三元符头规则自检")
    cases = [
        ("甲子", "子", "上元"), ("己巳", "巳", "中元"),
        ("甲戌", "戌", "下元"), ("丁卯", "子", "上元"),
        ("庚午", "午", "上元"), ("乙卯", "巳", "中元"),
    ]
    for day_gz, ft_zhi, want in cases:
        idx = qm.sanyuan(ft_zhi)
        got = ("上元", "中元", "下元")[idx]
        PASS.append(got == want)
        print("  %-10s 符头%s → %-6s 应为 %-6s %s" % (
            day_gz, ft_zhi, got, want, "OK" if got == want else "<<< 错"))
    # 符头回溯本身
    check("丁卯回找符头支", qm.prev_futou("丁卯"), "子")


def test_jieqi_by_moment():
    """★ 回归测试：节气必须按「时刻」判，不能按「日」判。

    案例008 暴露的 bug：1993-08-07 06:22 出生，立秋在当天 20:17，
    却因为用了 lunar.getPrevJieQi(True) 而返回"立秋"（未来的节气），
    导致局数从 阴遁4局 错成 阴遁8局，整盘作废。
    """
    print("\n[7] 节气按时刻判断（防回归）")
    from lunar_python import Solar
    cases = [
        # (年,月,日,时,分, 应为节气, 说明)
        (1993, 8, 7, 6, 22, "大暑", "立秋当天但时刻之前 → 应取大暑"),
        (1993, 8, 7, 21, 0, "立秋", "立秋之后 → 应取立秋"),
        (2020, 7, 23, 4, 0, "大暑", "讲义样例"),
        (1976, 2, 12, 22, 0, "立春", "1976案例"),
    ]
    for y, mo, d, h, mi, want, note in cases:
        l = Solar.fromYmdHms(y, mo, d, h, mi, 0).getLunar()
        got = qm.current_jieqi(l)
        PASS.append(got == want)
        print("  %d-%02d-%02d %02d:%02d → %-4s 应为 %-4s %s  (%s)" % (
            y, mo, d, h, mi, got, want, "OK" if got == want else "<<< 错", note))
    # 局数也应跟着对
    c = qm.paipan(1993, 8, 7, 6, 22)
    check("1993 局数（应阴遁4局）", "%s%d局" % (c["dun"], c["ju"]), "阴遁4局")


def main():
    print("=" * 66)
    print("奇门遁甲引擎验收（样本：讲义第六章起局举例）")
    print("=" * 66)
    test_jiangyi_case()
    test_dipan()
    test_tianpan()
    test_doors_gods()
    test_yongshen()
    test_sanyuan_logic()
    test_jieqi_by_moment()
    n_ok = sum(1 for x in PASS if x)
    print("\n" + "=" * 66)
    print("结果：%d / %d 通过" % (n_ok, len(PASS)))
    print("=" * 66)
    return 0 if n_ok == len(PASS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
