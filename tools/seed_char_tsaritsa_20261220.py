# -*- coding: utf-8 -*-
"""2026-12-20：原神 · 冰之女皇·安娜丝塔夏（Tsaritsa / Anastasya）接入。

数据来源：
  · 角色 LoRA：`Anima/角色/原神/tsaritsa__genshin_impact-step00000700.safetensors`
    （metadata：model_name "Tsaritsa Anastasya (冰之女皇·冰神·安娜丝塔夏) | Genshin Impact (原神)"，
      base_model Anima，sha256 d31e917d…142）
  · LoRA 元数据核心触发词：`tsaritsa (genshin impact)`，建议权重 0.75–0.90
  · 官方示例：long grey hair and sidelocks / pointed ears / blue eyes /
    bare shoulders+cleavage / blue dress with fur trim and detached sleeves /
    a tiara and a crown / white elbow-length gloves / jewelry including earrings
  · safebooru.org `tsaritsa_(genshin_impact)` 207 帖实测高频（2026-12-20）：
    pointy_ears 166 / earrings 139 / fur_trim 129 / bare_shoulders 105 /
    grey_hair 104 / blue_eyes 135 / dress 118 / white_dress 43 / blue_tiara 58 /
    blue_gem 56 / crystal_earrings 53 / white_gloves 49 / long_hair 121 /
    detached_collar 73 / colored_eyelashes 82 / white_eyelashes 47 /
    strapless 34 / detached_sleeves 26 / blue_sleeves 15 / elbow_gloves 29 /
    fur-trimmed_sleeves 14 / brooch 39 / white_hair 57 / blue_robe 24 /
    royal_robe 19 / fur-trimmed_robe 27。

设计原则（对齐项目纪律）：
  ① **只追加，不重建** —— 只改产物 + 同步手工表，拒绝覆盖已有 tag。
  ② 角色 tag 按 booru 写法 `tsaritsa_(genshin_impact)`；
     trigger 同时带 LoRA 触发词 `tsaritsa (genshin impact)`（逗号前）。
  ③ char_feat：pointy ears / 蓝宝石冠 / 宝石额饰 / 水晶耳坠 / 白睫毛 进 extras；
     hair_len / hair_curl set 锁长卷发；drop hair_acc + hair_tie 防随机发饰/束发。
  ④ 官方服装：蓝白毛领露肩礼服（strapless dress + fur trim + detached sleeves +
     white elbow gloves + detached collar + brooch）。
  ⑤ 改前毫秒备份，改后打印增减。

用法：python tools/seed_char_tsaritsa_20261220.py [--dry]
"""
import argparse
import io
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
PRESET = os.path.join(PLUGIN, "presets")

CHARS = os.path.join(PRESET, "anima_v4_characters.json")
FEATS = os.path.join(PRESET, "char_feat.json")
OUTFITS = os.path.join(PRESET, "character_outfits.json")
MANUAL = os.path.join(HERE, "manual_characters.json")

DROP_ALL_CLOTH = [
    "outfit", "top", "bottom", "socks", "sock_color", "shoes", "accessory",
    "cloth_color", "cloth_mat", "cloth_state_sfw", "cloth_nsfw",
    "n_fabric", "n_shoes_keep",
]

CHAR = {
    "tag": "tsaritsa_(genshin_impact)",
    "name": "tsaritsa (genshin impact)",
    "zh": "冰之女皇·安娜丝塔夏",
    "work": "genshin impact",
    "trigger": "tsaritsa (genshin impact), genshin impact",
    "pop": 0,
    "hair": "grey",
    "eyes": "blue",
    "tags": [
        "1girl", "grey hair", "long hair", "sidelocks", "blue eyes",
        "pointy ears", "blue tiara", "blue gem", "crystal earrings",
        "white eyelashes", "large breasts",
    ],
    "src": "manual",
    "thumb": "tsaritsa_genshin_impact",
    "lora": "Anima/角色/原神/tsaritsa__genshin_impact-step00000700.safetensors",
    "lora_trigger": ["tsaritsa (genshin impact)"],
    "lora_base": "Anima",
}

FEAT = {
    "note": "冰之女皇·安娜丝塔夏（原神·至冬）：灰银长发 + 长鬓发、尖精灵耳、蓝瞳、"
            "蓝宝石冠/额饰、水晶耳坠、白睫毛；官方立绘为蓝白毛领露肩礼服。"
            "⚠️ 尖耳是绝对特征（safebooru 207 帖 166 次 / 80%），必须写 `pointy ears`。"
            "⚠️ 头饰已由 extras 固定（blue tiara + blue gem + crystal earrings），"
            "drop hair_acc 否则随机发夹/兽耳会叠在冠上；drop hair_tie 保持披散长发。",
    "extras": [
        "pointy ears", "blue tiara", "blue gem", "crystal earrings",
        "white eyelashes",
    ],
    "body": True,
    "set": {
        "hair_len": "long hair",
        "hair_curl": "wavy hair",
    },
    "drop": ["hair_acc", "hair_tie"],
    "drop_reason": "头饰/冠/耳坠已由 extras 给出，hair_acc 会随机抽出兽耳、女仆头饰或第二顶冠；"
                   "官方是披散长卷发，hair_tie 会随机抽成双马尾/麻花辫",
}

OUTFIT = {
    "id": "default",
    "zh": "原作·至冬冰蓝毛领礼服",
    "level": 0,
    "tags": [
        "blue dress", "strapless dress", "fur trim", "detached collar",
        "white collar", "detached sleeves", "blue sleeves",
        "fur-trimmed sleeves", "white gloves", "elbow gloves", "brooch",
    ],
    "fields": {},
    "drop": list(DROP_ALL_CLOTH),
    "verified": False,
    "official": True,
    "note": "来源：LoRA 官方示例（blue dress with fur trim and detached sleeves / "
            "white elbow-length gloves / bare shoulders）+ safebooru 207 帖词频"
            "（fur_trim 62% · bare_shoulders 51% · detached_collar 35% · "
            "white_gloves 24% · elbow_gloves 14% · detached_sleeves 13% · "
            "blue_sleeves 7% · fur-trimmed_sleeves 7% · brooch 19%）。"
            "⚠️ 未做真机 29B 三验收，verified=false；缩略图用 1220 平涂工作流出。",
}


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save(p, obj, tag):
    shutil.copy2(p, f"{p}.bak-{stamp()}-{tag}")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    chars_doc = load(CHARS)
    feats_doc = load(FEATS)
    outfits_doc = load(OUTFITS)
    manual_doc = load(MANUAL)

    if any(c["tag"] == CHAR["tag"] for c in chars_doc["characters"]):
        raise SystemExit(f"✗ {CHAR['tag']} 已在库中，拒绝覆盖")
    if CHAR["tag"] in feats_doc["feats"]:
        raise SystemExit(f"✗ char_feat 已有 {CHAR['tag']}，拒绝覆盖")

    n0 = len(chars_doc["characters"])
    chars_doc["characters"].append(dict(CHAR))
    chars_doc["characters"].sort(key=lambda c: -int(c.get("pop") or 0))

    # 作品已存在（原神）：只重算 count，不新增 works 行
    by_work = {}
    for c in chars_doc["characters"]:
        by_work[c["work"]] = by_work.get(c["work"], 0) + 1
    for w in chars_doc["works"]:
        if w.get("en") in by_work:
            w["count"] = by_work[w["en"]]
    chars_doc["works"].sort(key=lambda w: (-int(w.get("count") or 0), w["id"]))

    feats_doc["feats"][CHAR["tag"]] = dict(FEAT)

    slot = outfits_doc["outfits"].setdefault(CHAR["tag"], {"enabled": "", "list": []})
    slot.setdefault("list", []).append(dict(OUTFIT))
    outfits_doc["_meta"]["roles"] = sum(1 for v in outfits_doc["outfits"].values()
                                        if (v.get("list") or []))
    outfits_doc["_meta"]["outfits"] = sum(len(v.get("list") or [])
                                          for v in outfits_doc["outfits"].values())
    outfits_doc["_meta"]["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    if CHAR["tag"] not in {c["tag"] for c in manual_doc["characters"]}:
        manual_doc["characters"].append(dict(CHAR))
    manual_doc["_meta"].setdefault("works", {})[CHAR["work"]] = "原神"

    n_gen = by_work.get("genshin impact", 0)
    print(f"角色 {n0} → {len(chars_doc['characters'])}（+1 冰之女皇·安娜丝塔夏）")
    print(f"原神作品计数 → {n_gen}（works 行数不变）")
    print(f"char_feat {len(feats_doc['feats']) - 1} → {len(feats_doc['feats'])}")
    print(f"服装预设 {outfits_doc['_meta']['outfits'] - 1} → {outfits_doc['_meta']['outfits']} 套 / "
          f"{outfits_doc['_meta']['roles']} 角色")
    print(f"手工表 → {len(manual_doc['characters'])} 条")

    if args.dry:
        print("\n--dry：一个文件都没写。")
        return

    save(CHARS, chars_doc, "addchars")
    save(FEATS, feats_doc, "charfeat")
    save(OUTFITS, outfits_doc, "outfitpreset")
    save(MANUAL, manual_doc, "addchars")
    print("\n完成。")


if __name__ == "__main__":
    main()
