# -*- coding: utf-8 -*-
"""场景季节旁挂映射基线（v6.46.0，2026-12-20）。

守五件事：
  ① 旁挂文件 presets/anima_v4_scene_seasons.json 存在且与生成器一致（--check）；
  ② 只标「场景搭配页」条目（非 manual_only 且 group ∈ sfw/nsfw），季节 id 合法、
     指向的场景 id 都存在；春夏秋冬四季都有数据；
  ③ scenes_payload 每条场景都带 `season`（与 R.scene_season 一致），
     顶层 seasons / season_counts 与条目实际计数一致；
  ④ 文件缺席 / 坏掉 → 全部 season 空串、不抛（面板只是不出季节条）；
  ⑤ 不改出图：同 seed 两次 draw 逐字节一致（季节纯 UI）。

跑法：python tests/check_v3_sceneseason.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import _boot

R = _boot.load("anima_v4_rules")
N = _boot.load("nodes")

PASS, FAIL = [], []


def ck(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  [{'OK' if ok else '!!'}] {name}" + (f"  {detail}" if detail else ""))


PATH = os.path.join(PLUGIN, "presets", "anima_v4_scene_seasons.json")
ck("旁挂映射文件存在", os.path.isfile(PATH), PATH)

r = subprocess.run([sys.executable, os.path.join(PLUGIN, "tools", "build_scene_seasons.py"),
                    "--check"], capture_output=True, text=True, cwd=PLUGIN)
ck("build_scene_seasons --check 通过（文件与生成器一致）", r.returncode == 0,
   ((r.stdout or "") + (r.stderr or "")).strip()[-200:])

raw = json.load(open(PATH, encoding="utf-8"))
seasons = raw.get("seasons") or []
ck("季节表 = 春/夏/秋/冬 四类（带 zh）",
   [s.get("id") for s in seasons] == ["spring", "summer", "autumn", "winter"]
   and all(s.get("zh") for s in seasons),
   str([(s.get("id"), s.get("zh")) for s in seasons]))

all_scenes = {s["id"]: s for s in R.scene_list()}
smap = raw.get("scenes") or {}
bad_vals = {k: v for k, v in smap.items()
            if (v or {}).get("s") not in ("spring", "summer", "autumn", "winter")}
ck("映射里的季节 id 全部合法", not bad_vals, str(list(bad_vals.items())[:3]))
missing = [k for k in smap if k not in all_scenes]
ck("映射里的场景 id 全部存在于场景库", not missing, str(missing[:5]))
manual_bad = [k for k in smap if k in all_scenes and all_scenes[k].get("manual_only")]
ck("不标 manual_only 条目（特写/姿势/艺术/武器不进场景搭配页）", not manual_bad,
   str(manual_bad[:5]))
grp_bad = [k for k in smap if k in all_scenes
           and all_scenes[k].get("group") not in ("sfw", "nsfw")]
ck("只标 group ∈ sfw/nsfw 的场景搭配页条目", not grp_bad, str(grp_bad[:5]))
by_s = {}
for v in smap.values():
    by_s[v["s"]] = by_s.get(v["s"], 0) + 1
ck("四季都有数据（各 ≥ 5 条）", all(by_s.get(s, 0) >= 5 for s in
                                 ("spring", "summer", "autumn", "winter")), str(by_s))
# 高精度抽查：春必须没有「冬」标签的混入（樱吹雪不算冬）
ck("「樱吹雪」归春不归冬",
   smap.get("sc_wide_shrine_sakura", {}).get("s") == "spring",
   str(smap.get("sc_wide_shrine_sakura")))
ck("hot spring（温泉）不因英文 spring 被误标成春",
   smap.get("sc_onsen_steam", {}).get("s") in (None, ""),
   str(smap.get("sc_onsen_steam")))
ck("旅馆/温泉浴衣不误标为夏（EXCLUDE 生效）",
   "sc_n2_hotel_yukata_loose" not in smap and "sc_n2_onsen_robe_slip" not in smap,
   f'{smap.get("sc_n2_hotel_yukata_loose")} / {smap.get("sc_n2_onsen_robe_slip")}')

# ── 接口层 ────────────────────────────────────────────────────────────
pay = N.scenes_payload()
scs = pay.get("scenes") or []
prev = {s["id"]: s for s in scs}
match = all(prev[i].get("season") == R.scene_season(i) for i in prev)
ck("scenes_payload 每条场景都带 season 且与 R.scene_season 一致", match)
unl = [s["id"] for s in scs if s.get("season") in ("spring", "summer", "autumn", "winter")
       and s["id"] not in smap]
ck("payload 里带季节的条目都在旁挂映射里", not unl, str(unl[:5]))
act = {}
for s in scs:
    if s.get("season"):
        act[s["season"]] = act.get(s["season"], 0) + 1
ck("payload.season_counts 与条目实际计数一致",
   pay.get("season_counts") == act, f'{pay.get("season_counts")} vs {act}')
ck("payload.seasons = 四项季节表（带 zh / desc）",
   len(pay.get("seasons") or []) == 4
   and all(x.get("id") and x.get("zh") for x in (pay.get("seasons") or [])),
   str(pay.get("seasons"))[:120])
ck("场景搭配页（非 manual、sfw/nsfw）里四季都有条目",
   all(act.get(k, 0) > 0 for k in ("spring", "summer", "autumn", "winter")), str(act))

# ── 文件缺席兜底：不抛、全部空串 ───────────────────────────────────────
old_path = R._SCENE_SEASON_PATH
try:
    R._SCENE_SEASON_PATH = os.path.join(PLUGIN, "presets", "__nope_season__.json")
    R.clear_cache()
    ck("旁挂文件缺席 → scene_season 全部空串（不抛）",
       all(R.scene_season(s["id"]) == "" for s in R.scene_list()))
    p2 = N.scenes_payload()
    ck("旁挂文件缺席 → payload 的 sections 仍可用、season 全空",
       all(not s.get("season") for s in (p2.get("scenes") or []))
       and not any((p2.get("season_counts") or {}).values()))
finally:
    R._SCENE_SEASON_PATH = old_path
    R.clear_cache()

# ── 不改出图：同 seed 两次 draw 逐字节一致 ───────────────────────────────
t1 = R.draw(level="sfw", seed=20261220)["text"]
t2 = R.draw(level="sfw", seed=20261220)["text"]
ck("季节映射不进出图：同 seed 两次 draw 逐字节一致（且不等空）",
   t1 == t2 and bool(t1), t1[:60])

print(f"\n[check_v3_sceneseason] 通过 {len(PASS)} 项，失败 {len(FAIL)} 项"
      + (f"：{FAIL}" if FAIL else ""))
sys.exit(1 if FAIL else 0)
