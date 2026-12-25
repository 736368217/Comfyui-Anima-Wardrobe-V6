# -*- coding: utf-8 -*-
"""用**本地 Anima 工作流**出角色 1:1 缩略图，覆盖 booru 抓来的那几张。

为什么不用 safebooru 抓图：booru 图是画师的构图（半身 / 场景 / 双人都有），
裁成方形常常只剩半个后脑勺；而这里的图是**插件自己装配出来的**，角色 tag、
char_feat、服装预设全都是真机生效的那一套 —— 面板上看到的就是引擎认的样子。

做法：
  ① 读 `workflows/Anima_V6_角色面板_miaomiaoHarem_anima12_8步.json`（API 格式）
  ② 逐角色改 `AnimaV6RandomPrompt`：selected_roles = trigger、nsfw_level=sfw、
     scene_pick=False（不出场景）、force_white_bg=True（纯白背景）
  ③ `XB_ImageParamsMaster` 画幅 1:1 / 1024
  ④ POST /prompt → 轮询 /history → /view 下载 PNG → PIL 缩到 160×160 webp
     存进 `presets/thumbs/<slug>.webp`

用法：
    python tools/make_char_thumbs_local.py --tags "haibara_ai"          # 单张试跑
    python tools/make_char_thumbs_local.py --tags "a,b" --size 1024

⚠️ 必须先让 ComfyUI 认得新角色：本脚本开头会自动 POST 一次
   `/anima-wardrobe-v6/outfit-library/scene-override`（发当前值）触发
   `clear_cache()`，否则进程里的角色库还是旧的，selected_roles 会被当成库外角色。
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
THUMB_DIR = os.path.join(PRESET, "thumbs")

# 固定提示词表：缩略图要的是「一眼认出是谁」，不是随机装配。
# 为什么不用 AnimaV6RandomPrompt 现场抽：实测灰原哀那张被引擎抽成
# `low twin braids / curly hair / wet hair / scarf`（湿发还是抬档陷阱词），
# 画出来跟本人毫无关系。角色卡用的图必须**可复现**。
PROMPTS = {
    # ⚠️ 用户 2026-12-11 20:13：第一版与卡提希娅脸型一模一样。
    #    根因：booru 上两者就是同一张脸（100 帖里 mature_female / tall_female 都是 0），
    #    加上 `fleurdelys` 这个词模型基本不认识 → 只能按「鸣潮金发蓝眼精灵耳」画成本体。
    #    修法：把官方的**体型差异**写进正文（娇小·普乳 vs 高大·冰美人），
    #    并用 expressionless / serious 把「少女感的表情」压下去。
    "fleurdelys_(wuthering_waves)": (
        "1girl, solo, fleurdelys \\(wuthering waves\\), wuthering waves, "
        "mature female, tall female, blonde hair, very long hair, straight hair, "
        "blue eyes, single horn, yellow horns, black crown of thorns, pointy ears, "
        "(black dress:1.25), black elbow gloves, bare shoulders, barefoot, "
        "expressionless, serious, looking at viewer, cowboy shot, standing, "
        "white background, simple background"
    ),
    "haibara_ai": (
        "1girl, solo, haibara ai, meitantei conan, short hair, brown hair, "
        "blue eyes, red turtleneck, long sleeves, dark skirt, "
        "looking at viewer, cowboy shot, standing, white background, simple background"
    ),
    "miyano_shiho": (
        "1girl, solo, miyano shiho, meitantei conan, short hair, brown hair, "
        "blue eyes, labcoat, white coat, dark shirt, "
        "looking at viewer, cowboy shot, standing, white background, simple background"
    ),
    "eirudy": (
        "1girl, solo, eirudy, witch springs, long hair, silver hair, gradient hair, "
        "red eyes, ahoge, hair between eyes, white sleeveless dress, "
        "black elbow gloves, asymmetrical legwear, black thighhighs, "
        "looking at viewer, cowboy shot, standing, white background, simple background"
    ),
}

BASE = "http://127.0.0.1:8188"
PREFIX = "/anima-wardrobe-v6"
UA = "curl/8.4.0"


def http(url, data=None, timeout=60, method=None):
    req = urllib.request.Request(url, data=data,
                                 headers={"User-Agent": UA,
                                          "Content-Type": "application/json"},
                                 method=method)
    return urllib.request.urlopen(req, timeout=timeout).read()


def post_json(path, obj, timeout=60):
    return json.loads(http(BASE + path, json.dumps(obj).encode(), timeout))


def get_json(path, timeout=60):
    return json.loads(http(BASE + path, timeout=timeout))


def refresh_engine_cache():
    """发一个同值的 scene-override，把引擎进程里的角色库缓存清掉。"""
    try:
        h = get_json(PREFIX + "/health")
        cur = h.get("library_scene_override")
        if cur is None:
            cur = (h.get("library") or {}).get("scene_override")
    except Exception:
        cur = None
    if cur is None:
        cur = False
    post_json(PREFIX + "/outfit-library/scene-override", {"enabled": bool(cur)})
    print(f"  已触发 clear_cache（scene_override 保持 {bool(cur)}）")


def build_workflow(char, size, seed, slug, prompt=None):
    with io.open(WF, encoding="utf-8") as fh:
        wf = json.loads(fh.read())

    node = wf["1145"]["inputs"]
    node["selected_roles"] = char["trigger"]
    node["force_role"] = ""
    node["nsfw_level"] = "sfw"
    node["scene_pick"] = False
    node["role_pick"] = True
    node["force_white_bg"] = True
    node["seed"] = seed
    node["lock_fields"] = ""
    node["extra_body"] = ""

    # weights_json 里原本把 n_canon 与一条特写场景点满（3.0）—— 缩略图不要场景。
    try:
        w = json.loads(node.get("weights_json") or "{}")
        if isinstance(w.get("fields"), dict):
            w["fields"]["n_canon"] = 0
        opts = (w.get("options") or {}).get("n_canon")
        if isinstance(opts, dict):
            for k in list(opts):
                opts[k] = 0
        cnt = w.get("count")
        if isinstance(cnt, dict) and cnt:
            for k in list(cnt):
                cnt[k] = 3 if k.startswith("1girl, solo") else 0
        node["weights_json"] = json.dumps(w, ensure_ascii=False)
    except Exception:
        pass

    # 关键：正文写死，断开「随机生成」那条链接（CR Text 直接吃字符串）。
    # 1145 变成孤立节点就不再执行，出图完全可复现。
    if prompt:
        wf["1004"]["inputs"]["text"] = prompt

    # 负向追加：实测躺姿与红色飞溅会毁掉缩略图（灰原哀那张满地血点、
    # 芙露德莉斯那张躺着 + 蓝装饰缠腿），角色卡要的是干净半身。
    neg = str(wf["1036"]["inputs"].get("text") or "")
    extra_neg = ("splash, blood, watermark, signature, lying, on side, "
                 "cluttered background, decorative background, frame, "
                 # ⚠️ 用户 2026-12-11 20:13 的根因之一：`crown of thorns` 被模型
                 # 画成卡提希娅本体那头**蓝色树杈环**（blue laurel wreath），
                 # 于是芙露德莉斯看起来仍像本体的换装。这里把本体标志压掉。
                 "laurel wreath, blue laurel wreath, glowing blue branches, "
                 "blue ornaments, white dress")
    if extra_neg not in neg:
        wf["1036"]["inputs"]["text"] = ", ".join(x for x in (neg, extra_neg) if x)

    wf["1116"]["inputs"]["aspect_ratio"] = "1:1"
    wf["1116"]["inputs"]["width"] = size
    wf["1116"]["inputs"]["height"] = size
    wf["1116"]["inputs"]["batch_size"] = 1
    wf["1104"]["inputs"]["seed"] = seed
    wf["1104"]["inputs"]["steps"] = 12
    wf["1039"]["inputs"]["filename_prefix"] = f"anima_thumbs_20261211/{slug}"
    return wf


def wait_prompt(pid, timeout=900, poll=3):
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = get_json(f"/history/{pid}")
        if pid in h:
            return h[pid]
        time.sleep(poll)
    raise TimeoutError(f"prompt {pid} 超时（{timeout}s）")


def download_image(rec):
    outs = (rec.get("outputs") or {}).get("1039", {}).get("images") or []
    if not outs:
        raise RuntimeError("SaveImage 没有输出：" + json.dumps(
            {k: v.get("outputs") for k, v in [("x", rec)]}, ensure_ascii=False)[:200])
    im = outs[0]
    q = urllib.parse.urlencode({"filename": im["filename"],
                                "subfolder": im.get("subfolder", ""),
                                "type": im.get("type", "output")})
    return http(f"{BASE}/view?{q}", timeout=120)


def to_webp(png_bytes, path, size=160):
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    im.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGB", (size, size), (255, 255, 255))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    canvas.save(path, "WEBP", quality=86, method=6)
    return os.path.getsize(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", required=True, help="角色 tag，逗号分隔")
    ap.add_argument("--size", type=int, default=1024, help="出图边长（1:1）")
    ap.add_argument("--seed", type=int, default=20261211)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    with io.open(os.path.join(PRESET, "anima_v4_characters.json"), encoding="utf-8") as fh:
        chars = {c["tag"]: c for c in json.load(fh)["characters"]}

    want = [t.strip() for t in args.tags.split(",") if t.strip()]
    missing = [t for t in want if t not in chars]
    if missing:
        raise SystemExit(f"✗ 角色库里没有：{missing}")

    if not args.dry:
        refresh_engine_cache()

    os.makedirs(THUMB_DIR, exist_ok=True)
    for i, tag in enumerate(want):
        c = chars[tag]
        slug = c.get("thumb") or tag
        seed = args.seed + i
        prompt = PROMPTS.get(tag)
        if not prompt and not args.dry:
            print(f"  ⚠️ {tag} 没有固定提示词，跳过（先把提示词补进 PROMPTS）")
            continue
        wf = build_workflow(c, args.size, seed, slug, prompt)
        if args.dry:
            print(f"[dry] {tag} → {slug} · {args.size}px\n      {prompt}")
            continue
        print(f"\n▶ {c['zh']}（{c['trigger']}）· {args.size}px · seed {seed}")
        pid = post_json("/prompt", {"prompt": wf, "client_id": "anima-thumb-local"})["prompt_id"]
        t0 = time.time()
        rec = wait_prompt(pid)
        raw = download_image(rec)
        out = os.path.join(THUMB_DIR, f"{slug}.webp")
        kb = to_webp(raw, out) / 1024.0
        png_name = rec["outputs"]["1039"]["images"][0]["filename"]
        print(f"  ✓ {png_name} → {os.path.basename(out)} ({kb:.1f} KB, {time.time()-t0:.0f}s)")
        # 报告首行（引擎会写进 PNG 元数据；这里直接从 history 里捞出来存档）
        try:
            txt = upscale = None
            for m in rec.get("status", {}).get("messages", []) or []:
                if m[0] == "executed" and isinstance(m[1], dict):
                    pass
            _ = txt, upscale
        except Exception:
            pass

    print("\n完成。")


if __name__ == "__main__":
    sys.exit(main())
