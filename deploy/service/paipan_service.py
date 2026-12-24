# -*- coding: utf-8 -*-
"""
排盘统一服务（本地最小闭环）

职责：
    把 04_engine 下的八字、紫微、飞星三个引擎 + 真太阳时换算，
    封装成唯一入口，输入一份「出生信息」，输出一份结构化 JSON 盘面。

输入字段（对应小程序客户填的命例形式）：
    - year / month / day：阳历年月日
    - hour / minute：出生时间（北京时间，24 小时制）
    - gender：男 / 女
    - longitude：出生地经度（用于真太阳时，默认 120.0 = 北京标准）
    - use_true_solar：是否启用真太阳时换算（默认 False，用北京时）

输出：
    {
        "meta": {...},
        "true_solar": {...},      # 真太阳时换算结果（若启用）
        "bazi": {...},            # 八字四柱 + 大运
        "ziwei": {...},           # 紫微十二宫 + 大限
        "feixing": {...},         # 飞星四化 + 来因宫 + 转忌链
    }

设计约束（弱化推理）：
    本模块只做「排盘」，不做任何「论断」。所有输出的字段都来自引擎计算，
    不掺杂主观判断。论断层（初稿生成）单独在 draft_service 里做，且每条
    结论必须挂判据出处。
"""

import importlib.util
import json
import os
import sys

# 引擎目录（绝对路径）
ENGINE_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "04_engine"))

# 各引擎文件的绝对路径
_ENGINE_FILES = {
    "bazi": os.path.join(ENGINE_DIR, "bazi", "paipan.py"),
    "ziwei": os.path.join(ENGINE_DIR, "ziwei", "paipan.py"),
    "feixing": os.path.join(ENGINE_DIR, "ziwei", "feixing.py"),
    "truesolar": os.path.join(ENGINE_DIR, "common", "truesolar.py"),
}


def _import_engine(name):
    """
    按文件路径显式加载引擎模块。

    注意：bazi/paipan.py 与 ziwei/paipan.py 同名，直接 import 会被缓存命中
    而调错模块。这里用 importlib 按路径加载，给每个模块独立名字，避免冲突。
    """
    path = _ENGINE_FILES[name]
    if not os.path.exists(path):
        raise ValueError("引擎文件不存在: %s" % path)
    mod_name = "engine_%s_%d" % (name, abs(hash(path)) % 100000)
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def true_solar_calc(year, month, day, hour, minute, longitude):
    """真太阳时换算。返回结构化结果。"""
    truesolar = _import_engine("truesolar")
    offset = truesolar.longitude_offset(longitude) + truesolar.equation_of_time(month, day)
    th, tm, total = truesolar.true_solar_time(hour, minute, longitude, month, day)
    shichen = truesolar.shichen_of(th, tm)
    return {
        "longitude": longitude,
        "offset_minutes": round(offset, 1),
        "true_hour": th,
        "true_minute": tm,
        "true_time_str": "%02d:%02d" % (th, tm),
        "shichen": shichen,
    }


def paipan_all(year, month, day, hour, minute=0, gender="男",
               longitude=120.0, use_true_solar=False):
    """
    统一排盘入口。

    返回 dict。若 use_true_solar=True，则用真太阳时后的 hour/minute 排盘，
    并在 meta 里记录换算过程，保证「时辰边界」可追溯（客户卡在时辰交界时的关键）。
    """
    meta = {
        "input": {
            "year": year, "month": month, "day": day,
            "hour": hour, "minute": minute, "gender": gender,
            "longitude": longitude, "use_true_solar": use_true_solar,
        }
    }

    true_solar = None
    used_hour, used_minute = hour, minute
    if use_true_solar:
        true_solar = true_solar_calc(year, month, day, hour, minute, longitude)
        used_hour, used_minute = true_solar["true_hour"], true_solar["true_minute"]
        meta["input"]["used_hour"] = used_hour
        meta["input"]["used_minute"] = used_minute
        meta["input"]["shichen"] = true_solar["shichen"]

    # 八字
    bazi_mod = _import_engine("bazi")
    bazi = bazi_mod.paipan(year, month, day, used_hour, used_minute, gender)

    # 紫微
    ziwei_mod = _import_engine("ziwei")
    ziwei = ziwei_mod.paipan(year, month, day, used_hour, used_minute, gender)

    # 飞星：build 返回结构化五元组 (info, ysh, gans, zname, laiyin)；
    # report 内部会再次 build 并生成文本。两者分开取。
    feixing_mod = _import_engine("feixing")
    f_info, f_ysh, f_gans, f_zname, f_laiyin = feixing_mod.build(ziwei)
    feixing_text = feixing_mod.report(ziwei, title="")

    # 把飞星结构化数据整理成可序列化 dict（gans/zname 是 dict，直接存）
    feixing = {
        "laiyin_gong": {
            "zhi": f_laiyin,
            "name": f_zname.get(f_laiyin, "?"),
        },
        "sheng_nian_sihua": f_ysh,   # 生年四化落宫
        "gong_fei": f_info,          # 十二宫宫干飞化（含自化/向心）
        "palace_gans": f_gans,       # 宫干表
        "palace_names": f_zname,     # 地支→宫名
        "text": feixing_text,        # 飞星报告原文（供审核对照）
    }

    return {
        "meta": meta,
        "true_solar": true_solar,
        "bazi": bazi,
        "ziwei": ziwei,
        "feixing": feixing,
    }


def paipan_to_json(result):
    """把排盘结果转成 JSON 字符串（处理可能的非 ASCII / 对象）。"""
    return json.dumps(result, ensure_ascii=False, indent=2, default=str)


if __name__ == "__main__":
    # 命令行测试：python paipan_service.py Y M D H [M] 性别 [经度]
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("month", type=int)
    ap.add_argument("day", type=int)
    ap.add_argument("hour", type=int)
    ap.add_argument("minute", nargs="?", type=int, default=0)
    ap.add_argument("gender", nargs="?", default="男")
    ap.add_argument("--lng", type=float, default=120.0)
    ap.add_argument("--true-solar", action="store_true")
    args = ap.parse_args()

    result = paipan_all(args.year, args.month, args.day, args.hour,
                        args.minute, args.gender, args.lng, args.true_solar)
    print(paipan_to_json(result))
