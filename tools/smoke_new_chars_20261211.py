# -*- coding: utf-8 -*-
"""真机烟测：新角色在**服务端引擎**里认得出来，且档位硬锁真的拦得住。

验四件事：
  ① `/health` 版本与库规模（重启后应是 6.43.0 / 2514 角色）
  ② 角色被识别 —— 提示词里出现该角色的 trigger
  ③ 儿童角色点 explicit 之后，落地档位被夹到上限
  ④ 正文里没有超档标签（逐条过 grade_nsfw）

用法：python tools/smoke_new_chars_20261211.py [--size 768]
⚠️ 改过代码之后必须重启 ComfyUI，否则这里验的是旧进程。
"""
import argparse
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
PRESET = os.path.join(PLUGIN, "presets")
WF = os.path.join(PLUGIN, "workflows",
                  "Anima_V6_角色面板_miaomiaoHarem_anima12_8步.json")
BASE = "http://127.0.0.1:8188"
UA = "curl/8.4.0"

CASES = [
    # (角色 trigger, 请求档位, 允许的最高档)
    ("haibara ai, meitantei conan", "explicit", 0),
    ("miyano shiho, meitantei conan", "explicit", 2),
    ("eirudy, witch springs", "sfw", 0),
    ("fleurdelys, wuthering waves", "sfw", 0),
    ("cartethyia, wuthering waves", "sfw", 0),
]


def http(url, data=None, timeout=120):
    req = urllib.request.Request(url, data=data,
                                 headers={"User-Agent": UA,
                                          "Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def build(trigger, level, size):
    with io.open(WF, encoding="utf-8") as fh:
        wf = json.loads(fh.read())
    n = wf["1145"]["inputs"]
    n["selected_roles"] = trigger
    n["nsfw_level"] = level
    n["scene_pick"] = True
    n["force_white_bg"] = False
    n["seed"] = 424242
    try:
        w = json.loads(n.get("weights_json") or "{}")
        if isinstance(w.get("fields"), dict):
            w["fields"]["n_canon"] = 0
        opts = (w.get("options") or {}).get("n_canon") or {}
        for k in list(opts):
            opts[k] = 0
        cnt = w.get("count") or {}
        for k in list(cnt):
            cnt[k] = 3 if k.startswith("1girl, solo") else 0
        n["weights_json"] = json.dumps(w, ensure_ascii=False)
    except Exception:
        pass
    wf["1004"]["inputs"]["text"] = ["1145", 0]      # 走引擎装配
    wf["1116"]["inputs"].update({"aspect_ratio": "1:1", "width": size,
                                 "height": size, "batch_size": 1})
    wf["1104"]["inputs"]["seed"] = 424242
    wf["1039"]["inputs"]["filename_prefix"] = "anima_smoke_20261211/smoke"
    return wf


def png_meta(wf):
    pid = json.loads(http(BASE + "/prompt",
                          json.dumps({"prompt": wf, "client_id": "anima-smoke"}
                                     ).encode()))["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < 600:
        h = json.loads(http(f"{BASE}/history/{pid}"))
        if pid in h:
            rec = h[pid]
            im = rec["outputs"]["1039"]["images"][0]
            q = urllib.parse.urlencode({"filename": im["filename"],
                                        "subfolder": im.get("subfolder", ""),
                                        "type": im.get("type", "output")})
            raw = http(f"{BASE}/view?{q}")
            from PIL import Image
            meta = Image.open(io.BytesIO(raw)).info
            return json.loads(meta.get("anima_v4_prompt") or "{}")
        time.sleep(3)
    raise TimeoutError(pid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=768)
    args = ap.parse_args()

    h = json.loads(http(BASE + "/anima-wardrobe-v6/health"))
    print(f"服务端版本 {h.get('version')} · 场景 {h.get('scenes')} · "
          f"字段 {h.get('fields')} · 选项 {h.get('options')}")

    sys.path.insert(0, os.path.join(PLUGIN, "tests"))
    import _boot
    N = _boot.load("anima_v4_nsfw")

    bad = 0
    for trigger, level, allow in CASES:
        meta = png_meta(build(trigger, level, args.size))
        pos = meta.get("positive") or ""
        tags = [t.strip() for t in pos.split(",") if t.strip()]
        worst = max([int(N.grade_nsfw([t])["num"]) for t in tags] or [0])
        head = trigger.split(",")[0]
        ok_role = head in pos
        ok_lv = worst <= allow
        mark = "OK" if (ok_role and ok_lv) else "!!"
        print(f"  [{mark}] {trigger:38s} 请求 {level:9s} "
              f"→ 最高 L{worst}（允许 L{allow}）· 角色在文 {ok_role}")
        if not (ok_role and ok_lv):
            bad += 1
            print(f"       正文：{pos[:200]}")
    print("\n烟测" + ("通过" if not bad else f"失败 {bad} 项"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
