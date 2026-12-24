# -*- coding: utf-8 -*-
"""真太阳时换算与时辰判定。

为什么需要
----------
北京时间以东经 120° 为基准，但同一时刻各地的太阳实际位置不同。
出生在益阳（约 112.4°E）的人，按北京时间 22:00 记录，实际太阳时只有 21:15 左右。
这直接影响时柱与紫微命宫，错一个时辰，整张盘就废了。

两部分校正
----------
1. 经度时差：每偏离基准经线 1° 折 4 分钟。
   益阳 112.36°E → (112.36 - 120) × 4 = -30.6 分钟
2. 均时差（Equation of Time）：地球轨道偏心率与黄赤交角造成的季节偏差，
   2 月中旬约 -14.6 分钟（真太阳时比平太阳时慢）。

合计：真太阳时 ≈ 北京时间 - 45 分钟。

何时用真太阳时
--------------
八字：节气与日照直接相关，用真太阳时更合理。
紫微：本项目主线取石岂彰体系（大陆授课），惯例以北京时间定时辰；
      若客户能提供精确出生时刻，建议两种都排，用已发生的事实验证定时辰。
"""
import math

# 十二时辰（以真太阳时的整点小时判定，子时跨日）
SHICHEN = [
    ("子", 23, 1), ("丑", 1, 3), ("寅", 3, 5), ("卯", 5, 7),
    ("辰", 7, 9), ("巳", 9, 11), ("午", 11, 13), ("未", 13, 15),
    ("申", 15, 17), ("酉", 17, 19), ("戌", 19, 21), ("亥", 21, 23),
]

# 常用城市经度（东经为正）
CITY_LONGITUDE = {
    "北京": 116.41, "上海": 121.47, "广州": 113.26, "深圳": 114.06,
    "成都": 104.07, "重庆": 106.55, "长沙": 112.94, "益阳": 112.36,
    "武汉": 114.31, "西安": 108.95, "郑州": 113.62, "南京": 118.80,
    "杭州": 120.15, "福州": 119.30, "济南": 117.00, "沈阳": 123.43,
    "哈尔滨": 126.53, "乌鲁木齐": 87.62, "拉萨": 91.11, "西宁": 101.78,
    "昆明": 102.83, "贵阳": 106.63, "南宁": 108.32, "海口": 110.20,
    "太原": 112.55, "石家庄": 114.51, "合肥": 117.23, "南昌": 115.89,
    "呼和浩特": 111.75, "银川": 106.23, "兰州": 103.83,
    # 湖南（案例集中在湘中北，缺表会静默退回 120°E，时辰判别失真）
    "岳阳": 113.13, "常德": 111.70, "株洲": 113.13, "湘潭": 112.94,
    "衡阳": 112.57, "邵阳": 111.47, "娄底": 112.00, "张家界": 110.48,
    "郴州": 113.03, "怀化": 110.00, "永州": 111.61, "湘西": 109.74,
    "安化": 111.21,
}


def equation_of_time(month, day):
    """均时差（分钟），近似公式 Blair & Baily。

    正值表示真太阳时快于平太阳时，负值表示慢。
    """
    day_of_year = sum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][: month - 1]) + day
    b = 2 * math.pi * (day_of_year - 81) / 364
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def longitude_offset(longitude):
    """经度时差（分钟）：每偏离 120°E 一度折 4 分钟。"""
    return (longitude - 120.0) * 4.0


def true_solar_time(beijing_hour, beijing_minute, longitude, month, day):
    """把北京时间换算为真太阳时。

    返回 (hour, minute, total_offset_minutes)。
    """
    offset = longitude_offset(longitude) + equation_of_time(month, day)
    total = beijing_hour * 60 + beijing_minute + offset
    total = total % (24 * 60)
    return int(total // 60), int(total % 60), offset


def shichen_of(hour, minute=0):
    """按真太阳时的时、分判定时辰。"""
    value = hour + minute / 60.0
    for name, start, end in SHICHEN:
        if start > end:  # 子时 23:00-01:00 跨日
            if value >= start or value < end:
                return name
        else:
            if start <= value < end:
                return name
    return "子"


def shichen_boundary(beijing_hour_start, longitude, month, day):
    """反推出现某个时辰分界的北京时间（用于提醒客户）。

    给定一个真太阳时的整点，返回对应的北京时间。
    """
    offset = longitude_offset(longitude) + equation_of_time(month, day)
    total = beijing_hour_start * 60 - offset
    total = total % (24 * 60)
    return int(total // 60), int(total % 60)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 5:
        city = sys.argv[1]
        month, day = int(sys.argv[2]), int(sys.argv[3])
        bh, bm = int(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else 0
    else:
        city, month, day, bh, bm = "益阳", 2, 12, 22, 0

    lon = CITY_LONGITUDE.get(city)
    if lon is None:
        sys.exit("未收录城市：%s，请提供经度" % city)

    offset = longitude_offset(lon) + equation_of_time(month, day)
    print("%s（东经 %.2f°）%d 月 %d 日" % (city, lon, month, day))
    print("经度时差 %+.1f 分钟，均时差 %+.1f 分钟，合计 %+.1f 分钟" % (
        longitude_offset(lon), equation_of_time(month, day), offset))
    print()

    print("%-12s %-10s %s" % ("北京时间", "真太阳时", "时辰"))
    for h in range(19, 24):
        th, tm, _ = true_solar_time(h, 0, lon, month, day)
        print("%02d:00      %02d:%02d      %s时" % (h, th, tm, shichen_of(th, tm)))

    print()
    for boundary in (19, 21, 23):
        bh2, bm2 = shichen_boundary(boundary, lon, month, day)
        print("真太阳时 %02d:00 对应北京时间 %02d:%02d" % (boundary, bh2, bm2))
