# -*- coding: utf-8 -*-
"""奇门锁单宫（于城道）回归测试 —— 只测奇门侧，不涉及星斗风水

运行：python 08_samples/test_suodangong.py
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "04_engine"))

from qimen import suodangong as S

ok, fail = 0, 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print("  ✗ %s %s" % (name, detail))


# ── 0. 隔离性：不得依赖星斗四十九宫 ────────
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "..", "04_engine", "qimen", "suodangong.py"), encoding="utf-8").read()
check("不引用 gong49", "gong49" not in src)
check("不引用 xingdou 包", "xingdou" not in src)

# ── 1. 九宫属性（第2课九宫图） ─────────────
DIR_OK = {1: "正北", 8: "东北", 3: "正东", 4: "东南", 9: "正南", 2: "西南", 7: "正西", 6: "西北"}
for g, d in DIR_OK.items():
    check("宫%d 方位=%s" % (g, d), S.GONG_DIR[g] == d, S.GONG_DIR[g])

NAME_OK = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
for g, n in NAME_OK.items():
    check("宫%d 卦=%s" % (g, n), S.GONG_NAME[g] == n, S.GONG_NAME[g])

WX_OK = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}
for g, w in WX_OK.items():
    check("宫%d 五行=%s" % (g, w), S.GONG_WX[g] == w, S.GONG_WX[g])

# ── 2. 一宫三山 ────────────────────────────
SHAN_OK = {1: ("壬", "子", "癸"), 8: ("丑", "艮", "寅"), 3: ("甲", "卯", "乙"),
           4: ("辰", "巽", "巳"), 9: ("丙", "午", "丁"), 2: ("未", "坤", "申"),
           7: ("庚", "酉", "辛"), 6: ("戌", "乾", "亥")}
for g, ss in SHAN_OK.items():
    check("宫%d 三山=%s" % (g, "".join(ss)), S.shan_of_gong(g) == ss, S.shan_of_gong(g))

all_shan = [s for g in SHAN_OK for s in S.shan_of_gong(g)]
check("八宫共 24 山", len(all_shan) == 24, len(all_shan))
check("24 山无重复", len(set(all_shan)) == 24, len(set(all_shan)))
check("中宫无山", S.shan_of_gong(5) == ())
try:
    S.shan_of_gong(10)
    check("越界报错", False)
except ValueError:
    check("越界报错", True)

# ── 3. 十二长生 ────────────────────────────
CS = [("甲", "亥", "长生"), ("甲", "卯", "帝旺"), ("甲", "未", "墓"), ("甲", "午", "死"),
      ("丙", "寅", "长生"), ("戊", "寅", "长生"), ("庚", "巳", "长生"), ("壬", "申", "长生"),
      ("乙", "午", "长生"), ("乙", "亥", "死"), ("丁", "酉", "长生"), ("己", "酉", "长生"),
      ("辛", "子", "长生"), ("癸", "卯", "长生"), ("癸", "午", "绝")]
for gan, zhi, want in CS:
    got = S.changsheng(gan, zhi)
    check("%s在%s → %s" % (gan, zhi, want), got == want, got)

check("乙长生在午而非亥", S.changsheng("乙", "午") == "长生", S.changsheng("乙", "午"))
check("辛长生在子", S.changsheng("辛", "子") == "长生", S.changsheng("辛", "子"))
check("癸长生在卯", S.changsheng("癸", "卯") == "长生", S.changsheng("癸", "卯"))

# ── 4. 年干（第24课五条案例） ──────────────
YG = {1976: "丙", 1978: "戊", 1971: "辛", 1983: "癸", 1988: "戊", 2000: "庚", 1984: "甲", 1985: "乙"}
for y, g in YG.items():
    check("%d 年干=%s" % (y, g), S.year_gan_of(y) == g, S.year_gan_of(y))

# ── 5. 格局（p4 原文四组） ─────────────────
def cell(sky, earth, gong=6):
    return {"gong": gong, "name": "乾", "dir": "西北", "sky": sky, "earth": earth,
            "star": "x", "door": "y", "god": "z", "kong": False, "ma": False}


check("戊+壬 失财不大", "失财不大" in (S.step_geju(cell("戊", "壬")) or ""))
check("戊+癸 失财不大", "失财不大" in (S.step_geju(cell("戊", "癸")) or ""))
check("戊+辛 失财大", "失财大" in (S.step_geju(cell("戊", "辛")) or ""))
check("戊+庚 失财大", "失财大" in (S.step_geju(cell("戊", "庚")) or ""))
check("戊+丁 无定论", S.step_geju(cell("戊", "丁")) is None, S.step_geju(cell("戊", "丁")))

# ── 6. 生克方向 ────────────────────────────
check("木生火", S._sheng("木", "火"))
check("火生土", S._sheng("火", "土"))
check("木克土", S._ke("木", "土"))
check("金克木", S._ke("金", "木"))
check("水克火", S._ke("水", "火"))
check("土克水", S._ke("土", "水"))

# ── 7. 案例1同构校验（戊土在乾宫） ─────────
c = cell("戊", "壬", gong=6)
joined = "\n".join(S.step_relations(c))
check("戊土生乾金 = 我生", "我生，付出多收获少" in joined, joined)
check("戊在戌支为墓并标入墓", "戌支「墓」" in joined and "★入墓" in joined, joined)

# ── 8. 端到端 ──────────────────────────────
r = S.analyze(2000, 1, 1, 10, 0, 1978)
check("analyze 有三要素", all(k in r["三要素"] for k in ("年命宫", "戊宫", "生门宫")))
check("1978 年命=戊", r["年命"].startswith("戊"), r["年命"])
for k in ("年命宫", "戊宫", "生门宫"):
    v = r["三要素"][k]
    if "落宫" in v:
        check("%s 有落宫与三山" % k, bool(v["落宫"]) and bool(v["所辖三山"]), v)

txt = S.render(r)
check("render 输出非空", len(txt) > 200, len(txt))
check("render 标注 pending", "未实现" in txt)
check("render 不含星斗字样", "星斗" not in txt, [l for l in txt.split("\n") if "星斗" in l])

# ── 9. 与奇门排盘一致 ──────────────────────
import qimen.paipan as Q
c1 = Q.paipan(2000, 1, 1, 10, 0)
check("2000-01-01 10:00 阳遁", c1["dun"] == "阳遁", c1["dun"])
check("值符值使存在", bool(c1["zhifu"]) and bool(c1["zhishi"]))
loc = S.locate(c1, 1978)
check("年命宫已定位", loc["年命宫"] is not None, loc)
check("戊宫已定位", loc["戊宫"] is not None, loc)
check("生门宫已定位", loc["生门宫"] is not None, loc)

print("奇门锁单宫：%d 通过，%d 失败" % (ok, fail))
sys.exit(1 if fail else 0)
