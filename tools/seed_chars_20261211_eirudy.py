# -*- coding: utf-8 -*-
"""2026-12-11 批次 B：魔女之泉（WitchSpring）艾露迪。

数据来源（2026-12-11 实测 safebooru.org dapi）：
  · `eirudy` 26 帖 —— 作品 tag 是 `witch_springs`（**复数**，别写 witch_spring）
    与 `witch_spring_3`（10 帖），说明画师普遍认第 3 代（她本人就是 WS3 主角）
  · 高频特征：long_hair 26 / red_eyes 16 / white_dress 10 / sleeveless 12 /
    black_gloves 11 / elbow_gloves 13 / thigh-highs 11 / asymmetrical_legwear 11 /
    single_thighhigh 9 / bare_shoulders 11 / ahoge 10 / hair_between_eyes 12 /
    eyebrows_visible_through_hair 11 / silver_hair 9 + gradient_hair 7

用法：python tools/seed_chars_20261211_eirudy.py [--dry]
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

WORK_EN = "witch springs"
WORK_ZH = "魔女之泉"

CHAR = {
    "tag": "eirudy",
    "name": "eirudy",
    "zh": "艾露迪",
    "work": WORK_EN,
    "trigger": "eirudy, witch springs",
    "pop": 62,
    "hair": "silver",
    "eyes": "red",
    "tags": ["1girl", "silver hair", "long hair", "red eyes",
             "hair between eyes", "ahoge", "white dress", "sleeveless dress",
             "black gloves", "thighhighs"],
    "src": "safebooru",
    "thumb": "eirudy",
}

WORK = {"id": "witch_springs", "en": WORK_EN, "zh": WORK_ZH,
        "count": 1, "pop": 62, "target": False}

FEAT = {
    "note": "艾露迪（魔女之泉 3 / WitchSpring 3 主角）：银白偏淡紫的渐变长发、**红瞳**、"
            "白色无袖连衣裙、黑色长手套（elbow gloves）、黑白**不对称**长袜、露肩。"
            "⚠️ 全库只有 26 帖，属于模型基本不认识的冷门角色 —— 认出她全靠这里给足。"
            "⚠️ 瞳色是红不是蓝（booru red_eyes 16/26），别按「白裙魔女=蓝眼」的惯性写。"
            "⚠️ 腿袜是 asymmetrical_legwear（11）+ single_thighhigh（9）——"
            "一条黑一条白/长短不一致，写 `thighhighs` 会画成对称一双，"
            "服装预设里必须两条一起写。",
    "extras": ["ahoge", "hair between eyes", "eyebrows visible through hair"],
    "body": True,
    "drop": ["hair_acc"],
    "drop_reason": "她本体不戴任何头饰（26 帖里 hair_ornament 一次都没出现）；"
                   "hair_acc 随机抽出兽耳/头冠会直接毁形象",
}

OUTFIT = {
    "id": "default",
    "zh": "原作·白无袖裙",
    "level": 0,
    "tags": ["white dress", "sleeveless dress", "black elbow gloves",
             "bare shoulders", "black thighhighs", "single thighhigh",
             "asymmetrical legwear"],
    "fields": {},
    "drop": list(DROP_ALL_CLOTH),
    "verified": False,
    "note": "safebooru 26 帖统计（white_dress 10 / sleeveless_dress 10 / "
            "black_gloves 11 / elbow_gloves 13 / asymmetrical_legwear 11 / "
            "single_thighhigh 9）。⚠️ 腿袜必须不对称两条一起写；未做真机验收。",
    "official": True,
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
    if FEAT is not None and CHAR["tag"] in feats_doc["feats"]:
        raise SystemExit(f"✗ char_feat 已有 {CHAR['tag']}，拒绝覆盖")
    if any(w["id"] == WORK["id"] for w in chars_doc["works"]):
        raise SystemExit(f"✗ works 已有 {WORK['id']}，拒绝追加")

    n0 = len(chars_doc["characters"])
    chars_doc["characters"].append(dict(CHAR))
    chars_doc["characters"].sort(key=lambda c: -int(c.get("pop") or 0))

    chars_doc["works"].append(dict(WORK))
    by_work = {}
    for c in chars_doc["characters"]:
        by_work[c["work"]] = by_work.get(c["work"], 0) + 1
    for w in chars_doc["works"]:
        if w["en"] in by_work:
            w["count"] = by_work[w["en"]]
    chars_doc["works"].sort(key=lambda w: (-int(w.get("count") or 0), w["id"]))

    feats_doc["feats"][CHAR["tag"]] = dict(FEAT)

    slot = outfits_doc["outfits"].setdefault(CHAR["tag"], {"enabled": "", "list": []})
    slot.setdefault("list", []).append(dict(OUTFIT))
    outfits_doc["_meta"]["roles"] = len(outfits_doc["outfits"])
    outfits_doc["_meta"]["outfits"] = sum(len(v.get("list") or [])
                                          for v in outfits_doc["outfits"].values())
    outfits_doc["_meta"]["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    if CHAR["tag"] not in {c["tag"] for c in manual_doc["characters"]}:
        manual_doc["characters"].append(dict(CHAR, src="manual"))
    manual_doc["_meta"].setdefault("works", {})[WORK_EN] = WORK_ZH

    print(f"角色 {n0} → {len(chars_doc['characters'])}（+1 艾露迪）")
    print(f"作品 +1：{WORK['id']}（{WORK_ZH}）→ 共 {len(chars_doc['works'])} 条")
    print(f"char_feat +1 → {len(feats_doc['feats'])}")
    print(f"服装预设 +1 → {outfits_doc['_meta']['outfits']} 套 / "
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
