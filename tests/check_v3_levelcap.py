# -*- coding: utf-8 -*-
"""角色级档位上限基线（v6.43.0，2026-12-11）。

守六件事：

  ① **数据自洽** —— `presets/char_level_cap.json` 的每个 key 都能在角色库里
     找到对应的 tag（拼错就等于没设，且不会报警）。
  ② **随机池过滤** —— 上限 0 的角色在 lv>=1 时**不进** `role_pool`；
     `lv=99`（角色浏览器哨兵）时**必须**还在池里，否则面板列表看不到她。
  ③ **前置夹档** —— 点选受限角色 + 选 L4，整轮档位必须落到上限那一档。
  ④ **夹完不越档** —— 正文里每一条标签的档位 ≤ 夹后的档位（闸门没漏）。
  ⑤ **显式高档场景让路** —— 用户硬套的 L3 场景不能和受限角色同时出现在正文。
  ⑥ **零漂移** —— caps 置空 / 角色不受限时，同 seed 的正文逐字节相同。

跑法：python tests/check_v3_levelcap.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import _boot  # noqa: E402

R = _boot.load("anima_v4_rules")
N = _boot.load("anima_v4_nsfw")
_boot.isolate_outfit_library(R)

PASS, FAIL = [], []


def ck(name, ok, note=""):
    if ok:
        print(f"  [OK] {name}")
        PASS.append(name)
    else:
        print(f"  [!!] {name}  {note}")
        FAIL.append(name)


def tags_of(text):
    return [t.strip() for t in str(text or "").split(",") if t.strip()]


def main():
    caps = R.char_level_caps()
    print(f"上游上限表：{caps or '（空 = 全部不限制）'}")

    print("\n── ① 数据自洽 ──")
    tags = {c.get("tag") for c in R.characters_data().get("characters") or []}
    trigs = {str(c.get("trigger")) for c in R.characters_data().get("characters") or []}
    for k in caps:
        ck(f"cap key `{k}` 存在于角色库", k in tags or k in trigs,
           "既不是 tag 也不是 trigger，等于没设")

    if not caps:
        print("\n（没有上限条目，跳过 ②–⑥）")
        return 0

    limited = sorted(caps.items(), key=lambda x: x[1])
    tag0, cap0 = limited[0]
    trig0 = next((c.get("trigger") for c in R.characters_data()["characters"]
                  if c.get("tag") == tag0), tag0)
    print(f"\n被试角色：`{trig0}`（上限 L{cap0}）")

    print("\n── ② 随机池过滤 ──")
    in_low = {o[1] for o in R.role_pool(cap0)}
    in_high = {o[1] for o in R.role_pool(min(4, cap0 + 1))} if cap0 < 4 else set()
    in_ui = {o[1] for o in R.role_pool(99)}
    ck(f"L{cap0} 时在池内（可出图）", trig0 in in_low)
    if cap0 < 4:
        ck(f"L{cap0 + 1} 时不在池内（随机抽不到）", trig0 not in in_high)
    ck("lv=99（角色浏览器）时仍在池内", trig0 in in_ui,
       "过滤把面板列表也一起筛了 = 用户找不到角色")

    print("\n── ③ 前置夹档 ──")
    r = R.draw(level="extreme", seed=11, selected_roles=[trig0])
    ck(f"选 L4 + 受限角色 → 档位落到 L{cap0}",
       int(r["level_num"]) == cap0, f"实际 L{r['level_num']}")
    ck("报告里写明了夹档原因",
       any("档位上限" in n for n in r["notes"]), str(r["notes"][:2]))

    print("\n── ④ 夹完不越档 ──")
    worst, bad = 0, []
    for seed in (11, 12, 13, 14, 15):
        rr = R.draw(level="extreme", seed=seed, selected_roles=[trig0])
        for t in tags_of(rr["text"]):
            lv_t = int(N.grade_nsfw([t])["num"])
            if lv_t > worst:
                worst = lv_t
            if lv_t > cap0:
                bad.append((seed, t, lv_t))
    ck(f"五个种子正文最高档位 = {worst} ≤ L{cap0}", worst <= cap0,
       f"越档标签 {bad[:5]}")

    print("\n── ⑤ 显式高档场景让路 ──")
    hi = [(sid, rec) for sid, rec in R.scene_index().items()
          if int(rec.get("level") or 0) >= 3]
    if hi:
        sid = hi[0][0]
        rr = R.draw(level="extreme", seed=21, selected_roles=[trig0],
                    forced={"n_canon": sid})
        ck(f"硬套 L3 场景 `{sid}` + 受限角色 → 场景不再出现",
           sid not in rr["text"] and rr["state"].get("n_canon") != sid,
           f"n_canon={rr['state'].get('n_canon')}")
    else:
        print("  [--] 场景库里没有 L3+ 场景，跳过")

    print("\n── ⑥ 零漂移 ──")
    free = "cartethyia, wuthering waves"
    base = R.draw(level="hardcore", seed=31, selected_roles=[free])
    saved = dict(R._CACHE["char_level_caps"])
    R._CACHE["char_level_caps"] = {}
    try:
        off = R.draw(level="hardcore", seed=31, selected_roles=[free])
    finally:
        R._CACHE["char_level_caps"] = saved
    ck("不受限角色的正文与「上限表为空」逐字节一致",
       base["text"] == off["text"],
       f"{len(base['text'])} vs {len(off['text'])}")
    ck("不受限角色的档位不受夹档影响",
       int(base["level_num"]) == int(off["level_num"]))

    print(f"\n{'=' * 64}\n通过 {len(PASS)} / 失败 {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print(f"  ✗ {f}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
