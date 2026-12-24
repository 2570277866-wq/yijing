# -*- coding: utf-8 -*-
"""星斗风水四十九宫引擎回归测试

依据：万和先生星斗风水课程通关秘籍（一）p5 图
运行：python 08_samples/test_xingdou.py
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "04_engine"))

from xingdou import gong49 as G

ok, fail = 0, 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print("  ✗ %s %s" % (name, detail))


# ── 1. 分类计数 ─────────────────────────────
c = G.counts()
check("外围二十四宫 = 24", c[G.KIND_RING] == 24, c)
check("中天九宫 = 9", c[G.KIND_CENTER] == 9, c)
check("四隅兼宫 = 16", c[G.KIND_JIAN] == 16, c)
check("合计 = 49", c["合计"] == 49, c)

# ── 2. 外圈顺时针次序与 p5 图逐格一致 ──────
EXPECT_RING = [
    "巽", "巳", "丙", "午", "丁", "未", "坤",      # 南墙，东→西
    "申", "庚", "酉", "辛", "戌",                  # 西墙，南→北
    "乾", "亥", "壬", "子", "癸", "丑", "艮",      # 北墙，西→东
    "寅", "甲", "卯", "乙", "辰",                  # 东墙，北→南
]
got_ring = [G.palace(r, cc)["name"] for (r, cc) in G.RING_POS]
check("外圈次序", got_ring == EXPECT_RING, "\n    期望 %s\n    实际 %s" % (EXPECT_RING, got_ring))

# 顺时针次序 = 罗盘二十四山顺时针次序
LUNPAN = ["艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳", "丙", "午", "丁", "未",
          "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬", "子", "癸", "丑"]
check("外圈 = 罗盘二十四山顺时针",
      got_ring == (LUNPAN * 2)[LUNPAN.index("巽"):LUNPAN.index("巽") + 24],
      got_ring)

# ── 3. 关键宫位坐标（p5 图） ────────────────
KEY = {(1, 1): "巽", (1, 4): "午", (1, 7): "坤", (4, 7): "酉",
       (7, 7): "乾", (7, 4): "子", (7, 1): "艮", (4, 1): "卯",
       (5, 1): "甲", (6, 1): "寅", (2, 1): "辰", (1, 6): "未"}
for (r, cc), name in KEY.items():
    check("宫位 (%d,%d)=%s宫" % (r, cc, name), G.palace(r, cc)["name"] == name,
          G.palace(r, cc))

# ── 4. 24 山不重不漏 ───────────────────────
ring_names = [G.palace(r, cc)["name"] for (r, cc) in G.RING_POS]
check("24 山无重复", len(set(ring_names)) == 24, len(set(ring_names)))
check("24 山覆盖完整", set(ring_names) == set(LUNPAN), set(LUNPAN) - set(ring_names))

# ── 5. 中天九宫位置（p6/p7 图黄色格） ───────
EXPECT_CENTER = {(2, 4), (3, 4), (4, 2), (4, 3), (4, 4), (4, 5), (4, 6), (5, 4), (6, 4)}
check("中天九宫位置", set(G.CENTER_POS) == EXPECT_CENTER, set(G.CENTER_POS) ^ EXPECT_CENTER)
check("中心格为中宫", G.palace(4, 4)["label"] == "中天·中", G.palace(4, 4)["label"])

# ── 6. 兼宫分四组、每组 4 格 ────────────────
groups = G.JIAN_GROUPS
check("兼宫四组", set(groups.keys()) == {"巽", "坤", "乾", "艮"}, groups.keys())
for w, lst in groups.items():
    check("兼宫 %s 组 4 格" % w, len(lst) == 4, lst)
    for (r, cc) in lst:
        check("兼宫 %s(%d,%d) 归属%s" % (w, r, cc, w),
              G.palace(r, cc)["name"] == "%s兼%d" % (w, lst.index((r, cc)) + 1),
              G.palace(r, cc)["name"])

# ── 7. 平面矩形与定位 ──────────────────────
W, D = 10.0, 14.0
TOL = 1e-3                                   # rect() 输出保留 3 位小数
r0 = G.rect(4, 1, W, D)                      # 卯宫，东墙正中
check("卯宫 x 自东往西 0~1.43", abs(r0["x0"]) < TOL and abs(r0["x1"] - W / 7) < TOL, r0)
check("卯宫 y 在 6~8m（第4行）", abs(r0["y0"] - D * 3 / 7) < TOL and abs(r0["y1"] - D * 4 / 7) < TOL, r0)

areas = {round(G.rect(r, cc, W, D)["area"], 3) for r in range(1, 8) for cc in range(1, 8)}
check("49 宫面积相等", len(areas) == 1, areas)
check("单宫面积 = 宽/7 × 深/7", abs(list(areas)[0] - (W / 7) * (D / 7)) < TOL, areas)

p = G.locate(0.2, 7.0, W, D)
check("坐标(0.2,7.0) → 卯宫", p["name"] == "卯", p)
p = G.locate(9.9, 13.9, W, D)
check("坐标(9.9,13.9) → 乾宫", p["name"] == "乾", p)
p = G.locate(4.9, 6.9, W, D)
check("坐标(4.9,6.9) → 中天·中", p["name"] == "中天·中", p)

# ── 8. 跨宫检测（p7 假山喷泉 卯—甲） ────────
# 卯=(4,1) 甲=(5,1)，同一列、row4/row5 相邻，分界线在 y = D*4/7 = 8.0
# x 严格留在第 1 列（0 ~ W/7）内、y 跨过 8.0 → 只应命中卯、甲两宫
s = G.span(0.3, 7.8, 0.8, 8.2, W, D)
names = sorted(x["name"] for x in s["palaces"])
check("卯—甲交界跨 2 宫", s["on_boundary"] and names == ["卯", "甲"], (s["on_boundary"], names))
s = G.span(0.3, 6.1, 0.8, 6.5, W, D)
check("单宫内不报跨界", not s["on_boundary"], s)
s = G.span(0.3, 7.9, 0.8, 8.05, W, D)
check("窄条压线也检出", s["on_boundary"], s)

# ── 9. 择日：相冲日清理 ────────────────────
check("未宫 → 丑日", G.clash_day("未")["清理日支"] == "丑", G.clash_day("未"))
check("乾宫 → 巳日", G.clash_day("乾")["清理日支"] == "巳", G.clash_day("乾"))
check("乾宫取亥", G.clash_day("乾")["取支"] == "亥", G.clash_day("乾"))
check("天干山无冲日", G.clash_day("甲") is None and G.clash_day("丙") is None)
check("子山 → 午日", G.clash_day("子")["清理日支"] == "午", G.clash_day("子"))
check("十二支山全覆盖", all(G.clash_day(z) for z in "子丑寅卯辰巳午未申酉戌亥"))

# ── 10. 越界报错 ───────────────────────────
try:
    G.palace(0, 1)
    check("越界应报错", False)
except ValueError:
    check("越界应报错", True)
try:
    G.locate(-1, 0, W, D)
    check("定位越界应报错", False)
except ValueError:
    check("定位越界应报错", True)

# ── 11. 全盘渲染可输出 ─────────────────────
txt = G.render_text()
check("文本盘 49 格", txt.count("宫") >= 24, txt.count("宫"))

print("星斗风水 49 宫：%d 通过，%d 失败" % (ok, fail))
sys.exit(1 if fail else 0)
