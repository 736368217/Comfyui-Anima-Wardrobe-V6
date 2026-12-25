# -*- coding: utf-8 -*-
"""2026-12-11 批次：卡提希娅·芙露德莉斯（共鸣解放形态）+ 灰原哀 / 宫野志保。

设计原则（对齐项目纪律）：
  ① **只追加，不重建** —— build_characters.py 的 MIRROR 只指 safebooru.donmai.us，
     2026-12 实测全 UA 403 → 整库重建跑不了。这里直接改产物 + 同步手工表。
  ② **拒绝覆盖已有 tag** —— 撞车直接中止。
  ③ 改前毫秒备份，改后打印每一项的增减。
  ④ 排序保持既有约定：characters 按 pop 降序（stable），works 按 (-count, id)。

数据来源（2026-12-11 实测 safebooru.org dapi）：
  · fleurdelys_(wuthering_waves)          110 帖
  · haibara_ai                            847 帖
  · miyano_shiho                          203 帖
  高频特征见各条 note。

用法：python tools/seed_chars_20261211.py [--dry]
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
CAPS = os.path.join(PRESET, "char_level_cap.json")
MANUAL = os.path.join(HERE, "manual_characters.json")

DROP_ALL_CLOTH = [
    "outfit", "top", "bottom", "socks", "sock_color", "shoes", "accessory",
    "cloth_color", "cloth_mat", "cloth_state_sfw", "cloth_nsfw",
    "n_fabric", "n_shoes_keep",
]

WORK_EN = "meitantei conan"
WORK_ZH = "名侦探柯南"

NEW_CHARS = [
    {
        "tag": "fleurdelys_(wuthering_waves)",
        "name": "fleurdelys",
        "zh": "卡提希娅·芙露德莉斯",
        "work": "wuthering waves",
        "trigger": "fleurdelys, wuthering waves",
        "pop": 264,
        "hair": "blonde",
        "eyes": "blue",
        "tags": ["1girl", "blonde hair", "blue eyes", "single horn",
                 "yellow horns", "crown of thorns", "pointy ears"],
        "src": "safebooru",
        "thumb": "fleurdelys_wuthering_waves",
    },
    {
        "tag": "haibara_ai",
        "name": "haibara ai",
        "zh": "灰原哀",
        "work": WORK_EN,
        "trigger": "haibara ai, meitantei conan",
        "pop": 2033,
        "hair": "brown",
        "eyes": "blue",
        "tags": ["1girl", "brown hair", "short hair", "blue eyes",
                 "hair between eyes"],
        "src": "safebooru",
        "thumb": "haibara_ai",
    },
    {
        "tag": "miyano_shiho",
        "name": "miyano shiho",
        "zh": "宫野志保",
        "work": WORK_EN,
        "trigger": "miyano shiho, meitantei conan",
        "pop": 487,
        "hair": "brown",
        "eyes": "blue",
        "tags": ["1girl", "brown hair", "short hair", "blue eyes"],
        "src": "safebooru",
        "thumb": "miyano_shiho",
    },
]

NEW_WORK = {"id": "meitantei_conan", "en": WORK_EN, "zh": WORK_ZH,
            "count": 2, "pop": 2520, "target": False}

# char_feat 的 key = 角色 tag（与既有条目同口径）；extras 默认进 tail_extra，
# 身份符号类必须 body: true 才进 body_extra（见 _meta.rules 与踩坑记录）。
NEW_FEATS = {
    "fleurdelys_(wuthering_waves)": {
        "note": "芙露德莉斯（卡提希娅共鸣解放「听骑士从心祈愿」的形态）："
                "金发蓝瞳、尖精灵耳、**独角**、荆棘冠、黑裙黑手套、裸足、持巨剑。"
                "⚠️ 必须写 `single horn` 而不是 `horns` —— booru 100 帖里 "
                "single_horn 61 / long_horns 30 / horns 69 并存，写 horns 会画成一对。"
                "`crown of thorns` 42% 与独角同时出现是原设（冠绕着角），不是替代物。"
                "⚠️ 与本体 cartethyia 重名度 42%（booru 上 dual_persona 24%）—— "
                "两者共用金发蓝瞳，形态差异全在角与服饰，所以这里必须给足。",
        "extras": ["single horn", "yellow horns", "crown of thorns", "pointy ears"],
        "body": True,
        "drop": ["hair_acc"],
        "drop_reason": "头饰已由 extras 给出；hair_acc 会随机抽出发夹/头冠，与荆棘冠叠成两层",
    },
    "haibara_ai": {
        "note": "灰原哀：茶色短发、蓝瞳、额前留发，**没有任何头饰/兽耳/眼镜**"
                "（她本人的标志是气质，不是配件）。"
                "⚠️ 儿童体型：档位上限由 presets/char_level_cap.json 锁在 L0，"
                "引擎会在角色确认后把整轮档位夹下来，别在这里再处理档位。",
        "extras": ["hair between eyes"],
        "drop": ["hair_acc"],
        "drop_reason": "她本体不戴任何头饰；hair_acc 会随机抽出兽耳/女仆头饰，一眼就不像灰原哀",
    },
    "miyano_shiho": {
        "note": "宫野志保（灰原哀的成年形态，组织时期 / 宫野志保本人）："
                "茶色短发、蓝瞳、白大褂。无头饰。",
        "extras": ["hair between eyes"],
        "drop": ["hair_acc"],
        "drop_reason": "同上：白大褂造型下随机头饰会破坏气质",
    },
}

NEW_OUTFITS = {
    "cartethyia_(wuthering_waves)": {
        "id": "unwritten_dreams",
        "zh": "未书之梦·水手服",
        "level": 0,
        "tags": ["serafuku", "sailor collar", "black sailor collar",
                 "white shirt", "yellow neckerchief", "blue pleated skirt",
                 "long sleeves", "hair bow"],
        "fields": {},
        "drop": list(DROP_ALL_CLOTH),
        "verified": False,
        "note": "鸣潮活动「Second Coming of Solaris: Unwritten Dreams」官方换装。"
                "booru 只有 2 帖（cartethyia_(unwritten_dreams)_(wuthering_waves)），"
                "标签取自这 2 帖实测：serafuku / black sailor collar / white shirt / "
                "yellow neckerchief / blue skirt / long sleeves。"
                "⚠️ 未做真机三种子验收（verified=false）。",
        "official": True,
    },
    "fleurdelys_(wuthering_waves)": {
        "id": "default",
        "zh": "共鸣解放·黑裙",
        "level": 0,
        "tags": ["black dress", "tabard", "black gloves", "black collar",
                 "bare shoulders", "barefoot"],
        "fields": {},
        "drop": list(DROP_ALL_CLOTH),
        "verified": False,
        "note": "safebooru 100 帖统计（black_dress 27% / tabard 10% / "
                "black_gloves 10% / black_collar 19% / bare_shoulders 18% / "
                "barefoot 10%）。⚠️ 未做真机验收。",
        "official": True,
    },
    "haibara_ai": {
        "id": "default",
        "zh": "原作·红毛衣",
        "level": 0,
        "tags": ["red sweater", "turtleneck", "long sleeves", "dark skirt",
                 "loafers"],
        "fields": {},
        "drop": list(DROP_ALL_CLOTH),
        "verified": False,
        "note": "原作常服：红色高领毛衣 + 深色下身。safebooru 100 帖里 "
                "shirt 46 / dress 48 / jacket 28 / long_sleeves 37 —— 同人变体很多，"
                "这里取最稳的一档。⚠️ 未做真机验收。",
        "official": True,
    },
    "miyano_shiho": {
        "id": "default",
        "zh": "组织时期·白大褂",
        "level": 0,
        "tags": ["labcoat", "white coat", "dark shirt", "pants"],
        "fields": {},
        "drop": list(DROP_ALL_CLOTH),
        "verified": False,
        "note": "safebooru 100 帖统计（shirt 61% / long_sleeves 49% / jacket 41% / "
                "pants 33%）。白大褂是宫野志保的识别符号。⚠️ 未做真机验收。",
        "official": True,
    },
}

# 角色级档位上限：key = 角色 tag，value = 0..4（缺省 = 不限制）。
# 为什么灰原哀锁 0 而不是 1：库里 L1(suggestive) 含泳装 / 贴身 / 走光类，
# 对小学一年级体型一样不能碰。要放宽只改这个数字。
CAPS_DOC = {
    "_meta": {
        "schema": "anima-wardrobe-v4/char-level-cap@1",
        "why": "角色级档位**上限**。引擎在角色确认后把整轮档位夹到 min(所选档, 上限)，"
               "夹完的场景自带让路（pinned_scene_id 会因 level 不匹配返回空）。"
               "缺省 = 该角色不限制，与改动前逐字节一致。",
        "key": "角色 tag（与 char_feat.json 同口径，trigger 自动映射）",
        "values": "0-4，对应 L0 sfw / L1 suggestive / L2 explicit / L3 hardcore / L4 extreme",
        "added_at": "2026-12-11",
    },
    "caps": {"haibara_ai": 0},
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

    # ── 撞车检查 ────────────────────────────────────────────────────
    have = {c["tag"] for c in chars_doc["characters"]}
    dup = [c["tag"] for c in NEW_CHARS if c["tag"] in have]
    if dup:
        raise SystemExit(f"✗ 这些 tag 已在库中，拒绝覆盖：{dup}")
    dup_f = [k for k in NEW_FEATS if k in feats_doc["feats"]]
    if dup_f:
        raise SystemExit(f"✗ char_feat 已有这些 key，拒绝覆盖：{dup_f}")
    dup_w = [w["id"] for w in chars_doc["works"] if w["id"] == NEW_WORK["id"]]
    if dup_w:
        raise SystemExit(f"✗ works 已有 {NEW_WORK['id']}，拒绝追加")

    # ── 角色 ────────────────────────────────────────────────────────
    n0 = len(chars_doc["characters"])
    chars_doc["characters"].extend(NEW_CHARS)
    chars_doc["characters"].sort(key=lambda c: -int(c.get("pop") or 0))

    # ── 作品行 ──────────────────────────────────────────────────────
    chars_doc["works"].append(dict(NEW_WORK))
    by_work = {}
    for c in chars_doc["characters"]:
        by_work[c["work"]] = by_work.get(c["work"], 0) + 1
    for w in chars_doc["works"]:
        if w["en"] in by_work:
            w["count"] = by_work[w["en"]]
    chars_doc["works"].sort(key=lambda w: (-int(w.get("count") or 0), w["id"]))

    # ── char_feat ───────────────────────────────────────────────────
    for k, v in NEW_FEATS.items():
        feats_doc["feats"][k] = v

    # ── 服装预设 ────────────────────────────────────────────────────
    added_outfits = []
    for tag, o in NEW_OUTFITS.items():
        slot = outfits_doc["outfits"].setdefault(tag, {"enabled": "", "list": []})
        if any(x.get("id") == o["id"] for x in slot.get("list", [])):
            print(f"  [跳过] {tag} 已有套装 {o['id']}")
            continue
        slot.setdefault("list", []).append(o)
        added_outfits.append((tag, o["id"]))
    outfits_doc["_meta"]["roles"] = len(outfits_doc["outfits"])
    outfits_doc["_meta"]["outfits"] = sum(len(v.get("list") or [])
                                          for v in outfits_doc["outfits"].values())
    outfits_doc["_meta"]["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    # ── 手工表（重建不丢） ───────────────────────────────────────────
    man_have = {c["tag"] for c in manual_doc["characters"]}
    for c in NEW_CHARS:
        if c["tag"] not in man_have:
            manual_doc["characters"].append(dict(c, src="manual"))
    manual_doc["_meta"].setdefault("works", {})[WORK_EN] = WORK_ZH

    print(f"角色 {n0} → {len(chars_doc['characters'])}（+{len(NEW_CHARS)}）")
    print(f"作品 {len(chars_doc['works'])} 条 · 新增 {NEW_WORK['id']}（count=2）")
    print(f"char_feat +{len(NEW_FEATS)} → {len(feats_doc['feats'])}")
    print(f"服装预设 +{len(added_outfits)} 套 → {outfits_doc['_meta']['outfits']} 套 / "
          f"{outfits_doc['_meta']['roles']} 角色")
    for t, i in added_outfits:
        print(f"   · {t} ← {i}")
    print(f"手工表 → {len(manual_doc['characters'])} 条")

    if args.dry:
        print("\n--dry：一个文件都没写。")
        return

    save(CHARS, chars_doc, "addchars")
    save(FEATS, feats_doc, "charfeat")
    save(OUTFITS, outfits_doc, "outfitpreset")
    save(MANUAL, manual_doc, "addchars")

    if os.path.exists(CAPS):
        print(f"⚠️ {CAPS} 已存在，未覆盖（手工合并请自行处理）")
    else:
        with io.open(CAPS, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(CAPS_DOC, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        print(f"新建 {os.path.basename(CAPS)}：caps = {CAPS_DOC['caps']}")

    print("\n完成。")


if __name__ == "__main__":
    main()
