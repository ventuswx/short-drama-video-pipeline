#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""
一句话即梦成片大师 · 环境自检向导（只读，不改动环境）
================================================
用法:
  python doctor.py              # 只检查，给出该执行的安装命令
  python doctor.py --json       # 机器可读输出

路径都支持环境变量覆盖（不设也能自动查找，找不到才报缺）:
  DREAMINA_CLI          即梦 CLI 可执行文件
  DREAMINA_CANVAS_CLI   即梦画布 CLI 可执行文件
  FFMPEG_PATH           ffmpeg 可执行文件
  COSYVOICE_DIR         CosyVoice2 目录
  VOICE_BANK_DIR        角色音色档案目录
  ASSETS_DIR            素材库目录
  SCRIPT_DIR            Word 分镜脚本目录

检查项：Python / python-docx / ffmpeg / 即梦 CLI / 画布 CLI / CosyVoice2 / 音色库 / 素材库 / 分镜脚本
全部只读，不安装、不提交、不扣积分。
"""
import json
import os
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")


def _mask(p):
    """显示时把家目录缩写成 ~，不暴露用户名"""
    if not p:
        return ""
    s = str(p)
    if HOME and HOME in s:
        s = s.replace(HOME, "~")
    return s


CONFIG_PATH = os.path.join(HOME, ".short-drama-pipeline.json")
def _load_config():
    """读取 ~/.short-drama-pipeline.json（本机路径配置，不随仓库分发）"""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}
_CFG = _load_config()
def _find_exe(env, names, candidates=()):
    """环境变量优先 -> PATH 查找 -> 候选路径"""
    v = os.environ.get(env)
    if v and os.path.exists(v):
        return v
    for n in names:
        w = shutil.which(n)
        if w:
            return w
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return ""


def _find_dir(env, candidates=(), cfg_key=None):
    v = os.environ.get(env)
    if v and os.path.isdir(v):
        return v
    cv = _CFG.get(cfg_key or env.lower())
    if cv and os.path.isdir(cv):
        return cv
    for c in candidates:
        if c and os.path.isdir(c):
            return c
    return ""


# 三个 CLI/工具：环境变量 -> PATH -> 兜底路径
dreamina_cli_doc = "DREAMINA_CLI"
DREAMINA_CLI = _find_exe(
    "DREAMINA_CLI", ["dreamina"],
    [os.path.join(HOME, ".dreamina_cli", "bin", "dreamina.exe"),
     os.path.join(HOME, ".dreamina_cli", "bin", "dreamina")])
CANVAS_CLI = _find_exe(
    "DREAMINA_CANVAS_CLI", ["dreamina-canvas"],
    [os.path.join(HOME, "bin", "dreamina-canvas.exe"),
     os.path.join(HOME, "bin", "dreamina-canvas")])
FFMPEG = _find_exe("FFMPEG_PATH", ["ffmpeg"],
                   [x for x in [_CFG.get("ffmpeg_path")] if x])

# 三个数据目录：环境变量优先，其次常见位置兜底
COSY_DIR = _find_dir("COSYVOICE_DIR", [os.path.join(HOME, "CosyVoice2")],
                     cfg_key="cosyvoice_dir")
VOICE_BANK = _find_dir("VOICE_BANK_DIR", [os.path.join(HOME, ".short-drama-voice-bank")],
                       cfg_key="voice_bank_dir")
ASSETS_DIR = _find_dir("ASSETS_DIR", [], cfg_key="assets_dir")
SCRIPT_DIR = _find_dir("SCRIPT_DIR", [], cfg_key="script_dir")

OK, WARN, BAD, MISSING = "OK", "WARN", "BAD", "MISSING"


def run(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout)
    except Exception:
        return None


def check():
    items = []

    def add(key, label, status, detail="", hint=""):
        items.append({"key": key, "label": label, "status": status,
                      "detail": detail, "hint": hint})

    # Python
    v = sys.version_info
    add("python", "Python 解释器", OK if v >= (3, 8) else BAD,
        f"{v.major}.{v.minor}.{v.micro} @ {_mask(sys.executable)}",
        "" if v >= (3, 8) else "需要 Python 3.8+")
    # python-docx
    try:
        import docx  # noqa
        add("python-docx", "python-docx（解析 Word 分镜）", OK, "已安装")
    except ImportError:
        add("python-docx", "python-docx（解析 Word 分镜）", BAD, "未安装",
            "uv pip install python-docx")
    # ffmpeg
    if FFMPEG:
        add("ffmpeg", "ffmpeg（重编码合并）", OK, _mask(FFMPEG))
    else:
        add("ffmpeg", "ffmpeg（重编码合并）", MISSING, "未找到",
            "把 ffmpeg 加入 PATH，或设环境变量 FFMPEG_PATH=ffmpeg.exe 的完整路径")
    # 即梦 CLI
    if DREAMINA_CLI:
        r = run([DREAMINA_CLI, "version"])
        ver = ""
        if r and r.returncode == 0:
            try:
                ver = json.loads(r.stdout.decode("utf-8", "replace")).get("version", "")
            except Exception:
                pass
        r2 = run([DREAMINA_CLI, "user_credit"])
        logged, credit = False, ""
        if r2 and r2.returncode == 0:
            try:
                d = json.loads(r2.stdout.decode("utf-8", "replace"))
                logged = "total_credit" in d
                credit = str(d.get("total_credit", ""))
            except Exception:
                pass
        if logged:
            add("dreamina", "即梦 CLI（dreamina）", OK,
                f"v{ver}，已登录，积分 {credit}（{_mask(DREAMINA_CLI)}）")
        else:
            add("dreamina", "即梦 CLI（dreamina）", WARN, f"v{ver}，未登录",
                "dreamina login")
    else:
        add("dreamina", "即梦 CLI（dreamina）", MISSING, "未找到",
            "在即梦网页右上角头像 → 即梦插件与 CLI 安装；或设 DREAMINA_CLI 指向可执行文件")
    # 画布 CLI
    if CANVAS_CLI:
        r = run([CANVAS_CLI, "--format", "json", "auth", "status"])
        login = False
        if r and r.returncode == 0:
            try:
                login = json.loads(r.stdout.decode("utf-8", "replace"))["data"]["loggedIn"]
            except Exception:
                pass
        add("canvas", "即梦画布 CLI（可选，并发更快）", OK if login else WARN,
            ("已登录" if login else "已安装未登录") + f"（{_mask(CANVAS_CLI)}）",
            "" if login else "dreamina-canvas auth login，然后 dreamina-canvas auth wait --device-code <码>")
    else:
        add("canvas", "即梦画布 CLI（可选，并发更快）", WARN, "未安装",
            "PowerShell: irm https://jimeng.jianying.com/canvas-cli/install.ps1 | iex")
    # CosyVoice2
    if COSY_DIR and os.path.exists(os.path.join(COSY_DIR, "tts.py")):
        add("cosy", "CosyVoice2（角色音色克隆，可选）", OK, _mask(COSY_DIR))
    else:
        add("cosy", "CosyVoice2（角色音色克隆，可选）", WARN, "未找到",
            "缺失时自动回退 edge-tts 通用声线，不影响出片；可设 COSYVOICE_DIR")
    # 音色库
    voices = []
    if VOICE_BANK and os.path.isdir(VOICE_BANK):
        voices = [f for f in os.listdir(VOICE_BANK) if f.endswith("_音色存档.wav")]
    add("voices", "角色音色档案", OK if voices else WARN,
        "、".join(v.replace("_音色存档.wav", "") for v in voices) or "无",
        "" if voices else "可选：用即梦生成角色说话视频后提取音色；或设 VOICE_BANK_DIR")
    # 素材库
    if ASSETS_DIR:
        n = 0
        for _, _, names in os.walk(ASSETS_DIR):
            n += sum(1 for x in names if x.lower().endswith((".png", ".jpg", ".jpeg")))
        add("assets", "素材库（人物/道具/场景图）", OK if n else WARN, f"{n} 张（{_mask(ASSETS_DIR)}）",
            "" if n else "目录里没有图片")
    else:
        add("assets", "素材库（人物/道具/场景图）", WARN, "未指定",
            "设环境变量 ASSETS_DIR=<素材库目录>，或跑的时候用 --assets-dir 传入")
    # 分镜脚本
    if SCRIPT_DIR and os.path.isdir(SCRIPT_DIR):
        docs = [f for f in os.listdir(SCRIPT_DIR) if f.lower().endswith(".docx")]
        add("docx", "Word 分镜脚本", OK if docs else WARN,
            "、".join(docs[:5]) or "目录里没有 .docx",
            "" if docs else "准备一份分镜 Word 脚本")
    else:
        add("docx", "Word 分镜脚本", WARN, "未指定",
            "设环境变量 SCRIPT_DIR=<分镜脚本目录>，或跑的时候用 --docx 传入")
    return items


def main():
    as_json = "--json" in sys.argv
    items = check()
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
    else:
        icon = {OK: "✅", WARN: "⚠️ ", MISSING: "❌"}
        print("=" * 62)
        print("一句话即梦成片大师 · 环境自检")
        print("=" * 62)
        for it in items:
            print(f"{icon.get(it['status'], '·')} {it['label']}")
            if it["detail"]:
                print(f"     {it['detail']}")
            if it["hint"]:
                print(f"     → 修复: {it['hint']}")
        hard = [i for i in items if i["status"] == MISSING]
        print("-" * 62)
        if hard:
            print(f"有 {len(hard)} 项缺失必须先装，装完再跑一次自检。")
        else:
            print("核心依赖齐全，可以开始跑分镜了（先 --dry-run 试算）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
