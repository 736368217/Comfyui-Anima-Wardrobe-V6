# -*- coding: utf-8 -*-
"""打分享包（完整版 / slim 版）。

口径沿用 v6.42.0 那两包：解压后直接落进 `custom_nodes/Comfyui-Anima-Wardrobe-V6/`，
所以 zip 内每一层都带 `Comfyui-Anima-Wardrobe-V6/` 前缀。

排除的东西一律附理由（与 .gitignore 同一套边界）：
  · `*.bak-*` / `*.bak` / `_bak_*` —— 单机回滚快照，实测 presets 下 176 个 / 203 MB，
    比整个插件本体还大；正式文件只有一份。
  · `_tmp_*` / `_thumbs_shots` —— 本轮临时脚本与截图（实测 89 MB + 47 MB）。
  · `__pycache__` —— 构建产物，跨 Python 版本不通用。
  · `presets/thumbs.bak-*` —— 面板改版前的旧缩略图目录（16 MB）。
  · `tools/.cache_chars` —— safebooru 抓取缓存（11 MB），删了会自动重抓。

两种包：
  full —— 含 presets/thumbs（角色）、scene_thumbs（场景）、outfit_thumbs（服装）三套缩略图，
          面板一装上就有图；实测 zip ≈ 40 MB。
  slim —— 只留源码 + 数据 + 文档 + 测试；面板缩略图退化成首字母色块，但功能不缺。

用法：
    python tools/make_share_zip.py                 # 两个都打
    python tools/make_share_zip.py --only full
    python tools/make_share_zip.py --dry
"""
import argparse
import fnmatch
import io
import os
import re
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
TOP = os.path.basename(PLUGIN)          # zip 内顶层目录名
OUT_DIR = r"S:\技能\dist"

# 目录级排除：**按路径段判断**（不是列白名单）—— 实测列白名单必漏，
# 第一次干跑就漏掉 100+ 个 `_bak_weapon_*` / `_bak_v62x_*` 目录和
# 4713 个 `tools/.cache_tags` 文件，条目从 3411 涨到 8720。
SKIP_SEGMENTS = ("__pycache__", "_thumbs_shots", "_retired",
                 "thumbs.bak-before-panel")
SKIP_SEG_PREFIX = ("_bak_", "_tmp_", ".cache")

# 单文件排除（相对插件根）：都是运行时会自动重建的个人态 / 遗留临时产物。
# ⚠️ `presets/user_*.json` 刻意**不在此列** —— 那是自建角色与收藏，属于内容，
#    与 v6.42.0 的分发口径保持一致（要不要清，由用户拍板）。
SKIP_FILES = ("presets/_tmp_current.json", "presets/outfit_library_last.json")

# 文件名级排除
SKIP_PATTERNS = ("*.bak-*", "*.bak", "*~", "*.pyc", "*.pyo", "*.log", "Thumbs.db",
                 ".DS_Store")

# 只在 slim 版排除的目录（缩略图三套 + 用户图）
SLIM_SKIP_DIRS = ("presets/thumbs", "presets/scene_thumbs", "presets/outfit_thumbs",
                  "presets/user_thumbs")


def should_skip(rel, slim):
    parts = rel.replace("\\", "/")
    if parts in SKIP_FILES:
        return "临时产物"
    for seg in parts.split("/")[:-1]:
        if seg in SKIP_SEGMENTS or seg.startswith(SKIP_SEG_PREFIX):
            return "备份/临时"
    if slim:
        for d in SLIM_SKIP_DIRS:
            if parts == d or parts.startswith(d + "/"):
                return "缩略图"
        # 单张图散落在根目录时也剔掉
        if re.search(r"\.(webp|png|jpg|jpeg)$", parts, re.I):
            return "缩略图"
    for pat in SKIP_PATTERNS:
        if fnmatch.fnmatch(os.path.basename(parts), pat):
            return "备份/临时"
    return ""


def collect(slim):
    files, skipped = [], {}
    for root, dirs, names in os.walk(PLUGIN):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            full = os.path.join(root, n)
            rel = os.path.relpath(full, PLUGIN)
            why = should_skip(rel, slim)
            if why:
                skipped[why] = skipped.get(why, 0) + 1
                continue
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            files.append((full, rel, size))
    return files, skipped


def version():
    s = io.open(os.path.join(PLUGIN, "__init__.py"), encoding="utf-8").read()
    m = re.search(r'__version__ = "([^"]+)"', s)
    return m.group(1) if m else "0"


def make_zip(name, files, compresslevel=6):
    out = os.path.join(OUT_DIR, name)
    t0 = time.time()
    raw = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=compresslevel) as z:
        z.writestr(f"{TOP}/", "")
        for full, rel, size in files:
            arc = f"{TOP}/{rel.replace(os.sep, '/')}"
            z.write(full, arc)
            raw += size
    return out, len(files), raw, os.path.getsize(out), time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=("full", "slim"), default="")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    ver = version()
    os.makedirs(OUT_DIR, exist_ok=True)

    plans = []
    if args.only in ("", "full"):
        plans.append(("full", f"Comfyui-Anima-Wardrobe-V6_v{ver}_full.zip", False))
    if args.only in ("", "slim"):
        plans.append(("slim", f"Comfyui-Anima-Wardrobe-V6_v{ver}_slim.zip", True))

    for tag, name, slim in plans:
        files, skipped = collect(slim)
        raw = sum(s for _, _, s in files)
        print(f"\n== {tag} == {len(files)} 个文件 · 未压缩 {raw/1048576:.1f} MB")
        for k, v in sorted(skipped.items()):
            print(f"   排除 {k}: {v} 个")
        if args.dry:
            print(f"   → 将写 {os.path.join(OUT_DIR, name)}")
            continue
        out, n, raw2, zsize, sec = make_zip(name, files)
        print(f"   ✓ {os.path.basename(out)} · {n} 条目 · "
              f"{raw2/1048576:.1f} MB → {zsize/1048576:.1f} MB（{sec:.0f}s）")


if __name__ == "__main__":
    sys.exit(main())
