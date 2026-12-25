# -*- coding: utf-8 -*-
"""给场景搭配标注季节（春 / 夏 / 秋 / 冬）—— 生成 presets/anima_v4_scene_seasons.json

用户 2026-12-20：
「插件场景搭配增加场景季节分类筛选选项方便查看符合对应季节的场景。」

为什么单独存一个文件，而不是写进 presets/anima_v4_scenes.json：
  scenes.json 是 tools/build_scenes.py 的产物，重跑构建会整份覆盖；
  这份映射是旁挂数据（与 anima_v4_scene_aspects.json 同一套模式），
  可手工改某一条的 s / why，不用碰生成器。

判定口径（只标**场景搭配页**的条目 = 非 manual_only 且 group ∈ sfw/nsfw）：
  ① 场景自己的 theme 就是 春/夏/秋/冬（或 花·人物交互）→ 直接归该季；
  ② 否则按主字段（zh / desc / theme / extra / scene_nl / tags 值）匹配
     高精度季节关键词，优先级 春 > 夏 > 秋 > 冬；
  ③ 英文词一律带词边界；「樱吹雪」不算冬天；「hot spring」不算春天；
  ④ 两条明确会误伤的条目进 EXCLUDE（旅馆/温泉浴衣不等于夏天）；
  ⑤ 没有任何线索的条目**不标**（只在「全部」里出现），宁缺毋滥。

用法：
    python tools/build_scene_seasons.py            # 写文件（内容不变则不写）
    python tools/build_scene_seasons.py --check    # 只校验现有文件是否一致
    python tools/build_scene_seasons.py --dry      # 只打印分布与明细
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
SCENES = os.path.join(PLUGIN, "presets", "anima_v4_scenes.json")
OUT = os.path.join(PLUGIN, "presets", "anima_v4_scene_seasons.json")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCHEMA = "anima-v6/scene-seasons@1"
SEASONS = [
    {"id": "spring", "zh": "春", "desc": "樱花 / 花田 / 踏青 / 花下野餐"},
    {"id": "summer", "zh": "夏", "desc": "海边 / 泳池 / 向日葵 / 浴衣 / 花火祭典"},
    {"id": "autumn", "zh": "秋", "desc": "红叶 / 银杏 / 落叶 / 麦田 / 夜神社落叶"},
    {"id": "winter", "zh": "冬", "desc": "雪原 / 雪夜 / 初雪 / 极光 / 窗边热饮"},
]
THEME_SEASON = {"春": "spring", "夏": "summer", "秋": "autumn", "冬": "winter",
                "花·人物交互": "spring"}

RULES = {
    "spring": [
        r"樱花", r"樱吹雪", r"樱堤", r"樱树", r"樱花道", r"赏樱", r"樱下", r"樱线",
        r"花瓣", r"落瓣", r"花见", r"春日", r"春季", r"春天",
        r"cherry blossom", r"sakura", r"油菜花", r"郁金香", r"紫藤", r"藤花",
        r"桃花", r"花田", r"花海", r"花丛", r"花树下",
    ],
    "summer": [
        r"盛夏", r"夏日", r"夏天", r"夏祭", r"夏季", r"暑假",
        r"海边", r"海滩", r"沙滩", r"海岸", r"海风", r"海景", r"海崖", r"夜海",
        r"浪线", r"潮池", r"潮间", r"滩涂", r"泳池", r"泳装", r"泳衣", r"比基尼",
        r"冲浪", r"浮床", r"水枪", r"向日葵", r"花火", r"烟火", r"祭典", r"浴衣",
        r"团扇", r"捞金鱼", r"苹果糖", r"屋台", r"蝉", r"西瓜", r"遮阳",
        r"冰饮", r"冰咖啡", r"冰罐", r"刨冰", r"风铃", r"紫阳花", r"牵牛花",
        r"热带", r"棕榈",
        r"\bsummer\b", r"\bbeach\b", r"\bpoolside\b", r"\bswimsuit\b", r"\bbikini\b",
        r"fireworks", r"sunflower", r"\bseaside\b", r"\bcoast\b", r"\bsurf\b",
    ],
    "autumn": [
        r"深秋", r"秋天", r"秋季", r"秋日", r"枫叶", r"红叶", r"枫树", r"银杏",
        r"落叶", r"干叶", r"枯叶", r"彩林", r"麦田", r"稻", r"丰收", r"万圣",
        r"南瓜", r"桂花",
        r"\bautumn\b", r"halloween", r"\bmaple\b", r"red leaves", r"fallen leaves",
    ],
    "winter": [
        r"冬季", r"冬天", r"寒冬", r"冬日", r"初雪", r"积雪", r"雪原", r"雪地",
        r"雪夜", r"雪中", r"雪里", r"雪景", r"雪落", r"结冰", r"薄冰", r"冰河",
        r"冰封", r"结霜", r"极光", r"圣诞", r"平安夜", r"围巾", r"羽绒", r"暖炉",
        r"被炉", r"热饮", r"热可可", r"热咖啡", r"热茶",
        r"\bsnow\b", r"\bwinter\b", r"\bchristmas\b", r"aurora", r"\bfrost\b",
        r"\bscarf\b",
    ],
}
# 规则会误伤、但不该归那一类的条目
EXCLUDE = {
    "summer": {"sc_n2_hotel_yukata_loose", "sc_n2_onsen_robe_slip"},
}
# 关键词抓不到、但语义明确的补充（英文词带边界仍漏的情况）
EXTRA = {
    "sc_night_lighthouse": ("summer", "夜海灯塔（海上夜景）"),
    "sc_wide_lighthouse": ("summer", "海崖灯塔（海面与浪）"),
    "sc_k2_coast_balcony": ("summer", "海景阳台（望着海）"),
    "sc_k2_cliff_edge": ("summer", "海崖风口（崖下是海）"),
}


def _blob(sc):
    parts = [sc.get("zh", ""), sc.get("desc", ""), sc.get("theme", ""),
             sc.get("extra", ""), sc.get("scene_nl", "")]
    parts += list((sc.get("tags") or {}).values())
    return " ".join(str(p) for p in parts).lower()


def classify(sc):
    """返回 (season_id, why)；无法判定 → ("", "")。"""
    th = str(sc.get("theme") or "").strip()
    if th in THEME_SEASON:
        return THEME_SEASON[th], f"theme={th}"
    b = _blob(sc)
    for sid, pats in RULES.items():
        if sc["id"] in EXCLUDE.get(sid, set()):
            continue
        txt = b.replace("樱吹雪", " ") if sid == "winter" else b
        m = re.search("|".join(pats), txt, re.I)
        if m:
            return sid, "关键词「%s」" % m.group(0)
    if sc["id"] in EXTRA:
        return EXTRA[sc["id"]]
    return "", ""


def build():
    with open(SCENES, "r", encoding="utf-8") as fh:
        data = json.load(fh) or {}
    scenes = [x for x in (data.get("scenes") or [])
              if isinstance(x, dict) and not x.get("manual_only")
              and str(x.get("group") or "") in ("sfw", "nsfw")]
    out = {}
    for sc in scenes:
        sid, why = classify(sc)
        if sid:
            out[str(sc["id"])] = {"s": sid, "why": why}
    doc = {
        "_meta": {
            "schema": SCHEMA,
            "note": "场景季节旁挂映射（只标场景搭配页条目）。由 tools/build_scene_seasons.py 生成，"
                    "可手工改 scenes[id].s / why；anima_v4_scenes.json 重建不会覆盖本文件。"
                    "未列出的条目 = 不带季节线索，只在「全部」里出现。",
            "generated_by": "tools/build_scene_seasons.py",
            "counts": {s["id"]: sum(1 for v in out.values() if v["s"] == s["id"])
                       for s in SEASONS},
            "count": len(out),
        },
        "seasons": SEASONS,
        "scenes": out,
    }
    return doc


def main():
    args = set(sys.argv[1:])
    doc = build()
    counts = doc["_meta"]["counts"]
    if "--dry" in args:
        print("季节分布：", counts, "总数", doc["_meta"]["count"])
        for s in SEASONS:
            print(f"\n== {s['zh']} ==")
            for k, v in doc["scenes"].items():
                if v["s"] == s["id"]:
                    print(f"  {k:34} {v['why']}")
        return 0
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    old = ""
    if os.path.isfile(OUT):
        with open(OUT, "r", encoding="utf-8") as fh:
            old = fh.read()
    if "--check" in args:
        ok = old == text
        print(("OK " if ok else "DRIFT ") + f"scene_seasons {counts} count={doc['_meta']['count']}")
        return 0 if ok else 1
    if old == text:
        print(f"[build_scene_seasons] 无变化（{counts}）")
        return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"[build_scene_seasons] 写出 {OUT}：{counts} 共 {doc['_meta']['count']} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
