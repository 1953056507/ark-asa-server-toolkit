#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 tools/xlabb_settings.json + tools/zh_map.json 生成 panel/catalog.json。

数据来源: x-labb/ARK-Settings 的 ASA 设置清单（基于 ark.wiki.gg/wiki/Server_configuration）。
处理: 去掉 file=cmd（命令行启动参数）与被 compose/启动脚本接管的键；补上清单缺失的键；
      中文名/说明来自 tools/zh_map.json。
用法: python3 tools/build_catalog.py
"""
import json
import os
from collections import OrderedDict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "tools", "xlabb_settings.json")
ZH_PATH = os.path.join(BASE, "tools", "zh_map.json")
OUT = os.path.join(BASE, "panel", "catalog.json")

GROUP_MAP = {"general": "通用", "rates": "倍率", "players": "玩家", "dinos": "生物", "breeding": "繁殖",
             "structures": "建筑", "items": "物品与掉落", "pvp": "PvP 与 PvE", "tribes": "部落",
             "world": "世界", "engrams": "印痕与点数", "server": "服务器"}
GROUP_ORDER = ["通用", "倍率", "玩家", "生物", "繁殖", "建筑", "物品与掉落", "PvP 与 PvE", "部落", "世界", "印痕与点数", "服务器"]

# 被启动脚本 / compose 环境变量接管、不应在面板里改的键（改了也会被启动参数覆盖）
EXCLUDE_KEYS = {"sessionname", "serverpassword", "serveradminpassword", "rconenabled", "rconport",
                "message", "duration", "maxplayers", "winlivemaxplayers", "mods", "clusterid",
                "clusterdiroverride", "serverplatform"}


def make_id(key):
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in key).strip("_")


def main():
    raw = json.load(open(SRC, encoding="utf-8"))
    ZH = json.load(open(ZH_PATH, encoding="utf-8"))
    zh_l = {k.lower(): v for k, v in ZH["labels"].items()}
    zh_d = {k.lower(): v for k, v in ZH["descs"].items()}
    settings = []

    for x in raw:
        if x.get("file") == "cmd":
            continue
        key = x["key"]
        if key.lower() in EXCLUDE_KEYS:
            continue
        t = x.get("type", "string")
        typ = "num" if t in ("float", "int") else ("bool" if t == "bool" else ("enum" if t == "enum" else "str"))
        file = x.get("file", "gus")
        section = x.get("section") if file == "gus" else None
        if file == "gus" and not section:
            section = "ServerSettings"
        e = {"id": make_id(key), "keys": [key], "file": file, "section": section,
             "group": GROUP_MAP.get(x.get("category"), "通用"),
             "label": zh_l.get(key.lower()) or x.get("label", key),
             "label_en": x.get("label", key),
             "desc_zh": zh_d.get(key.lower(), ""),
             "type": typ,
             "default": x.get("default", False if typ == "bool" else ("" if typ in ("str", "enum") else 0)),
             "advanced": bool(x.get("advanced", False)),
             "desc": x.get("desc", ""), "orig_type": t}
        if typ == "num":
            e.update(min=x.get("min", 0), max=x.get("max", 1000), step=x.get("step", 1))
        if typ == "enum":
            e["options"] = x.get("options", [])
        settings.append(e)

    def add_custom(keys, file, section, group, label, typ, default, **kw):
        keys = [keys] if isinstance(keys, str) else keys
        e = {"id": make_id(keys[0]), "keys": keys, "file": file, "section": section, "group": group,
             "label": label, "label_en": kw.pop("label_en", keys[0]), "type": typ, "default": default,
             "advanced": kw.pop("advanced", False), "desc": kw.pop("desc", ""),
             "desc_zh": kw.pop("desc_zh", ""), "custom": True}
        e.update(kw)
        settings.append(e)

    # 合并多键：开始时间覆盖（游戏会同时读写这两个键）
    for k in ("StartTimeOverride", "OverrideStartTime"):
        settings = [s for s in settings if s["keys"] != [k]]
    add_custom(["StartTimeOverride", "OverrideStartTime"], "gus", "ServerSettings", "世界", "启用游戏时间覆盖",
               "bool", False, desc="启用后服务器从“覆盖的时间”开始计时。",
               desc_zh="启用后服务器从“覆盖的时间”开始计时（对应 StartTimeOverride / OverrideStartTime）。")
    add_custom("StartTimeHour", "gus", "ServerSettings", "世界", "覆盖的时间", "num", -1, min=-1, max=24, step=0.25,
               desc_zh="启用游戏时间覆盖时生效，0–24 小时。")
    add_custom("MaxDifficulty", "game", None, "通用", "最高难度", "bool", False,
               desc_zh="Game.ini [ShooterGameMode] 键：True 时难度固定为 5.0（野生生物最高 150 级），忽略难度等级设置。")
    add_custom("ForceResetWildDinos", "gus", "ServerSettings", "世界", "重置野生动物", "bool", False,
               desc_zh="开启后下次启动会强制重置野生恐龙（重新刷新）。")
    add_custom("ForceAllowCaveFlyers", "gus", "ServerSettings", "PvP 与 PvE", "允许洞穴飞行", "bool", False,
               desc_zh="允许飞行生物进入洞穴（游戏内高级设置写入 GameUserSettings.ini 的键）。")

    for s in settings:
        if s.get("custom") and not s.get("desc_zh"):
            s["desc_zh"] = s.get("desc", "")

    # 去重 id
    seen = {}
    for s in settings:
        if s["id"] in seen:
            s["id"] = s["id"] + "_" + s["file"]
        seen[s["id"]] = True

    def has_cjk(t):
        return any("\u4e00" <= ch <= "\u9fff" for ch in (t or ""))

    miss_l = [s["keys"][0] for s in settings if not has_cjk(s.get("label"))]
    miss_d = [s["keys"][0] for s in settings if not has_cjk(s.get("desc_zh"))]
    if miss_l or miss_d:
        print("WARN 缺少中文 label:", miss_l)
        print("WARN 缺少中文 desc_zh:", miss_d)

    order = {g: i for i, g in enumerate(GROUP_ORDER)}
    settings.sort(key=lambda s: (order.get(s["group"], 99), s["label"]))

    cats = OrderedDict()
    for g in GROUP_ORDER:
        lst = [s for s in settings if s["group"] == g]
        if lst:
            cats[g] = len(lst)

    cat = {"groups": list(cats.keys()), "group_counts": cats, "settings": settings}
    json.dump(cat, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("settings:", len(settings), "groups:", dict(cats))


if __name__ == "__main__":
    main()
