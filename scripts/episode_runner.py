#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-MITNC-1.1
# Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
"""
一句话即梦成片大师 · 统一入口
=========================
一条命令：Word 分镜脚本 + 素材库  ->  带角色配音的整集 MP4 + 质检报告

用法:
  python episode_runner.py run --docx <分镜.docx> --assets-dir <素材库目录> --episode 1 --out <输出目录> --budget 1000
  python episode_runner.py run ... --dry-run     # 只解析+匹配+算预算，不花钱
  python episode_runner.py check --episode-dir <本集输出目录>

依赖: 即梦 CLI (dreamina)、ffmpeg、可选 CosyVoice2(角色音色克隆)、可选 edge-tts
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

# ---------------------------------------------------------------- 基础配置
# 路径解析顺序：环境变量 -> PATH 查找 -> 常见位置兜底
# 可用环境变量覆盖：DREAMINA_CLI / FFMPEG_PATH / COSYVOICE_DIR / VOICE_BANK_DIR
HOME = os.path.expanduser("~")
def _find_exe(env, names, candidates=()):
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
DREAMINA_CLI = _find_exe(
    "DREAMINA_CLI", ["dreamina"],
    [os.path.join(HOME, ".dreamina_cli", "bin", "dreamina.exe"),
     os.path.join(HOME, ".dreamina_cli", "bin", "dreamina")])
CONFIG_PATH = os.path.join(HOME, ".short-drama-pipeline.json")
def _load_config():
    """本机路径配置（~/.short-drama-pipeline.json），不随仓库分发"""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}
_CFG = _load_config()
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
FFMPEG = _find_exe("FFMPEG_PATH", ["ffmpeg"], [x for x in [_CFG.get("ffmpeg_path")] if x])
COSY_DIR = _find_dir("COSYVOICE_DIR", [os.path.join(HOME, "CosyVoice2")], cfg_key="cosyvoice_dir")
VOICE_BANK = _find_dir("VOICE_BANK_DIR", [os.path.join(HOME, ".short-drama-voice-bank")], cfg_key="voice_bank_dir")
DEFAULT_MODEL = "seedance2.5"
DEFAULT_RESOLUTION = "480p"
DEFAULT_RATIO = "9:16"
MAX_REFS = 9

# 积分单价表(积分/秒)。未收录组合按 480p 基准折算并在报告里标注 estimated=true
PRICE = {
    ("seedance2.5", "480p"): 12.0,
    ("seedance2.5", "720p"): 20.0,
    ("seedance2.5", "1080p"): 64.0,
    ("seedance2.0_vip", "720p"): 14.0,
    ("seedance2.0_vip", "1080p"): 33.0,
    ("seedance2.0", "720p"): 12.0,
    ("seedance2.0mini", "720p"): 8.0,
}
RES_MULT = {"480p": 1.0, "720p": 1.6, "1080p": 5.0}


def log(msg):
    print(msg, flush=True)


def run(cmd, timeout=300, **kw):
    if os.name == "nt":
        kw.setdefault("creationflags", 0x08000000)  # CREATE_NO_WINDOW
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)
    except (OSError, subprocess.SubprocessError) as e:
        # 可执行文件缺失 / 超时等：返回失败结果，由调用方按原有分支降级处理
        return subprocess.CompletedProcess(cmd, 1, b"", str(e).encode("utf-8", "replace"))


def media_info(path):
    """返回 {duration,width,height,fps,has_audio}"""
    r = run([FFMPEG, "-i", path], timeout=120)
    txt = r.stderr.decode("utf-8", "replace")
    m = re.search(r"Duration:\s*(\d{2}):(\d{2}):(\d{2}\.\d+)", txt)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else -1
    v = re.search(r"Stream.*Video.*?(\d{3,4})x(\d{3,4})", txt)
    f = re.search(r"(\d+(?:\.\d+)?)\s*fps", txt)
    return {"duration": round(dur, 2),
            "width": int(v.group(1)) if v else 0,
            "height": int(v.group(2)) if v else 0,
            "fps": round(float(f.group(1)), 2) if f else 0,
            "has_audio": "Audio:" in txt}


# ---------------------------------------------------------------- 1. 分镜解析
SHOT_RE = re.compile(r"^镜\s*(\d+)\s*[｜|]\s*(\d+)s\s*[｜|]\s*([^｜|]+)")


def ensure_deps():
    """依赖自检：缺 python-docx 给出明确的安装指引"""
    if sys.version_info < (3, 8):
        log("[error] 需要 Python 3.8+")
        sys.exit(1)
    try:
        import docx  # noqa: F401
    except ImportError:
        log("[error] 缺少依赖 python-docx，请先执行：uv pip install python-docx")
        log("        （若用其他解释器，也可执行: python -m pip install python-docx）")
        sys.exit(1)
    if not DREAMINA_CLI:
        log("[warn] 找不到即梦 CLI：请安装 dreamina，或设环境变量 DREAMINA_CLI")
    if not FFMPEG:
        log("[warn] 找不到 ffmpeg：请加入 PATH，或设环境变量 FFMPEG_PATH")
def parse_script(docx_path, episode):
    from docx import Document
    doc = Document(docx_path)
    paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    start = -1
    for i, t in enumerate(paras):
        if re.match(rf"^第\s*{episode}\s*集", t):
            start = i
            break
    if start < 0:
        raise ValueError(f"脚本里找不到第 {episode} 集")
    end = len(paras)
    for j in range(start + 1, len(paras)):
        if re.match(r"^第\s*\d+\s*集", paras[j]) or paras[j].startswith("全剧自检"):
            end = j
            break
    block = paras[start:end]
    title = re.sub(r"^第\s*\d+\s*集", "", block[0]).strip("《》 ")
    asset_defs = {}
    for t in block:
        if "参考素材包" in t:
            for m in re.finditer(r"([A-Z][A-Z0-9_]{1,20})=([^；;，,。\s]+)", t):
                asset_defs[m.group(1)] = m.group(2)
    shots, cur = [], None
    for t in block:
        m = SHOT_RE.match(t)
        if m:
            if cur:
                shots.append(cur)
            cur = {"index": int(m.group(1)), "timing": int(m.group(2)),
                   "shot_type": m.group(3).strip(), "raw": t, "ref_ids": [], "prompt": ""}
            continue
        if cur is None:
            continue
        if t.startswith("【参考素材】"):
            for mm in re.finditer(r"@图片(\d+)\s*=\s*([A-Za-z0-9_]+)", t):
                cur["ref_ids"].append(mm.group(2))
        elif "提示词" in t and len(t) > 40:
            cur["prompt"] = t.split("】", 1)[-1].strip()
    if cur:
        shots.append(cur)
    for s in shots:
        s["id"] = f"shot_{s['index']:02d}"
        s.update(_extract_line(s["raw"]))
    log(f"[解析] 第 {episode} 集《{title}》{len(shots)} 镜，资产定义 {len(asset_defs)} 条")
    return {"episode": episode, "title": title, "shots": shots, "asset_defs": asset_defs}


def _extract_line(raw):
    """从镜头原文里抽出 说话人 / 台词 / 情绪
    raw 形如：...｜后期配音台词【情绪】：角色名：“台词文本”【审视】｜后期音效：...
    """
    seg = ""
    m = re.search(r"(?:后期配音台词|台词)(.*)", raw)
    if m:
        seg = m.group(1).split("｜")[0].strip()
    if not seg or re.match(r"^【?无", seg) or seg.strip() == "无":
        return {"speaker": "", "line": "", "emotion": ""}
    # 说话人：“台词”
    q = re.search(r"([\u4e00-\u9fa5A-Za-z]{1,8})\s*[：:]\s*[“\"]([^”\"]+)[”\"]", seg)
    if not q:
        q2 = re.search(r"[“\"]([^”\"]+)[”\"]", seg)
        if not q2:
            return {"speaker": "", "line": "", "emotion": ""}
        line_text = q2.group(1)
        speaker = ""
    else:
        speaker, line_text = q.group(1), q.group(2)
    emo = re.findall(r"【([^】]+)】", seg)
    # 去掉内容为“情绪”的占位标签
    emo = [e for e in emo if e not in ("情绪", "无")]
    return {"speaker": speaker, "line": line_text, "emotion": (emo[-1] if emo else "")}


# ---------------------------------------------------------------- 2. 素材匹配
def build_asset_index(assets_dir):
    files = []
    for root, _, names in os.walk(assets_dir):
        for n in names:
            if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                files.append(os.path.join(root, n))
    return files


def _norm(s):
    return re.sub(r"[\s_\-·.()（）【】\[\]]", "", s).lower()


# 资产描述里常见的“后缀词”，匹配前先剥掉，剩下的才是真正的中文关键词
_NOISE = ("标准图", "道具图", "参考图", "场景母版", "母版", "全景图", "三视图", "正面",
          "标准立绘", "立绘", "群像", "大头照", "全身照", "头像", "特写", "细节")

def _keywords(asset_id, desc):
    """把 资产ID+描述 拆成若干个中文关键词（去掉无意义后缀）"""
    raw = desc or ""
    for w in _NOISE:
        raw = raw.replace(w, " ")
    kws = [k for k in re.split(r"[\s、，,/]|与|和|·", raw) if len(k) >= 2]
    # 中文描述整体也作为一个关键词（如 “成年轿夫”“守印佩”）
    if desc:
        clean = re.sub(rf"({'|'.join(_NOISE)})", "", desc)
        if len(clean) >= 2:
            kws.append(clean)
    # 兜底：资产ID里的大写英文（去掉 _FACE/_FULL 这类后缀后）
    for part in re.split(r"_", asset_id):
        if len(part) >= 3 and part.isalpha():
            kws.append(part)
    seen, out = set(), []
    for k in kws:
        k = k.strip()
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def match_asset(asset_id, desc, files, threshold=0.0):
    """中文关键词包含式匹配：命中关键词越长、命中越多，得分越高"""
    kws = _keywords(asset_id, desc)
    if not kws:
        return None
    pool = [(_norm(os.path.basename(f)), f) for f in files]
    best, best_score = None, 0.0
    for name_n, f in pool:
        score = 0.0
        for k in kws:
            kn = _norm(k)
            if kn and kn in name_n:
                score += len(kn)  # 关键词越长越可信
        # 名字里带“人物卡/场景卡/道具卡-01”等序号不影响匹配
        if score > best_score:
            best, best_score = f, score
    return best if best_score > threshold else None


def resolve_refs(shot, asset_defs, files):
    """把镜头 @图片N=ID 映射成本地文件。_TAIL/_COMP 是尾帧/可选构图，
    本就无本地素材（尾帧由上一镜生成结果提供），直接跳过不算缺失。"""
    refs, missing = [], []
    for aid in shot["ref_ids"]:
        if aid.endswith("_TAIL") or aid.endswith("_COMP"):
            continue
        hit = match_asset(aid, asset_defs.get(aid, ""), files)
        if hit:
            refs.append(hit)
        else:
            missing.append(aid)
    seen, uniq = set(), []
    for r in refs:
        if r not in seen:
            seen.add(r)
            uniq.append(r)
    return uniq[:MAX_REFS], missing


# ---------------------------------------------------------------- 3. 预算护栏
def estimate_cost(shots, model, resolution):
    rate = PRICE.get((model, resolution))
    estimated = rate is None
    if estimated:
        rate = PRICE.get((model, "480p"), 12.0) * RES_MULT.get(resolution, 1.0)
    per = {s["id"]: round(s["timing"] * rate) for s in shots}
    return {"model": model, "resolution": resolution, "rate_per_second": rate,
            "estimated": estimated, "per_shot": per, "total": sum(per.values())}


def get_credit():
    if not DREAMINA_CLI:
        # 没装 / 没找到即梦 CLI：不阻塞 --dry-run，只当余额未知
        return -1, ""
    r = run([DREAMINA_CLI, "user_credit"], timeout=60)
    try:
        d = json.loads(r.stdout.decode("utf-8", "replace"))
        return d.get("total_credit", 0), d.get("vip_level", "")
    except Exception:
        return -1, ""


# ---------------------------------------------------------------- 4. 音频
def _cosy_python(cosy_dir):
    """CosyVoice2 自带 venv 的 Python：Windows 在 Scripts，macOS / Linux 在 bin"""
    rels = (("venv", "Scripts", "python.exe"), ("venv", "bin", "python"),
            (".venv", "Scripts", "python.exe"), (".venv", "bin", "python"))
    for rel in rels:
        p = os.path.join(cosy_dir, *rel)
        if os.path.exists(p):
            return p
    return ""


def build_audio(shot, out_dir):
    mixed = os.path.join(out_dir, f"{shot['id']}_mixed.mp3")
    if os.path.exists(mixed):
        return mixed
    dur = shot["timing"]
    rain = os.path.join(out_dir, "rain_bed.mp3")
    if not os.path.exists(rain):
        run([FFMPEG, "-y", "-f", "lavfi", "-i",
             f"anoisesrc=color=pink:amplitude=0.03:sample_rate=44100:duration={max(dur, 30)}",
             "-af", "lowpass=f=3000,volume=0.35", "-acodec", "libmp3lame", "-q:a", "4", rain],
            timeout=120)
    tts_path = None
    voice_name = shot.get("speaker", "")
    if shot.get("line"):
        voice_file = os.path.join(VOICE_BANK, f"{voice_name}_音色存档.wav")
        cosy_tts = os.path.join(COSY_DIR, "tts.py") if COSY_DIR else ""
        cosy_py = _cosy_python(COSY_DIR) if COSY_DIR else ""
        if VOICE_BANK and os.path.exists(voice_file) and cosy_tts \
                and os.path.exists(cosy_tts) and cosy_py:
            tts_path = os.path.join(out_dir, f"{shot['id']}_clone.wav")
            if not os.path.exists(tts_path):
                meta = os.path.join(VOICE_BANK, f"{voice_name}_音色档案.json")
                sample = "你好。"
                if os.path.exists(meta):
                    sample = json.load(open(meta, encoding="utf-8")).get("样本台词", "你好。")
                run([cosy_py, cosy_tts, shot["line"], "--mode", "zero_shot",
                     "--prompt", voice_file, "--prompt-text", sample, "--out", tts_path],
                    timeout=900, cwd=COSY_DIR)
                if not os.path.exists(tts_path):
                    tts_path = None
        if not tts_path:
            try:
                import asyncio
                import edge_tts
                tts_path = os.path.join(out_dir, f"{shot['id']}_tts.mp3")
                if not os.path.exists(tts_path):
                    rate = "-5%" if shot.get("emotion") in ("惊恐", "急喝", "嘶喊") else "-10%"
                    asyncio.run(edge_tts.Communicate(shot["line"], "zh-CN-YunyangNeural",
                                                     rate=rate).save(tts_path))
            except Exception as e:
                log(f"   [warn] {shot['id']} edge-tts 不可用: {e}")
                tts_path = None
    if tts_path and os.path.exists(tts_path):
        fc = ("[0:a]volume=1.0[a];[1:a]adelay=400|400,volume=2.0[d];"
              "[a][d]amix=inputs=2:duration=first:normalize=0")
        run([FFMPEG, "-y", "-i", rain, "-i", tts_path, "-filter_complex", fc,
             "-t", str(dur), "-acodec", "libmp3lame", "-q:a", "3", mixed], timeout=120)
    else:
        run([FFMPEG, "-y", "-i", rain, "-t", str(dur),
             "-acodec", "libmp3lame", "-q:a", "3", mixed], timeout=120)
    return mixed if os.path.exists(mixed) else None


# ---------------------------------------------------------------- 5. 提交/下载
def submit_shot(shot, refs, audio, model, resolution, ratio, out_dir, max_retry=3):
    vp = os.path.join(out_dir, f"{shot['id']}.mp4")
    if os.path.exists(vp):
        return {"status": "exists", "video": vp}
    cmd = [DREAMINA_CLI, "multimodal2video"]
    for r in refs:
        cmd += ["--image", r]
    if audio:
        cmd += ["--audio", audio]
    cmd += ["--prompt", shot["prompt"], "--model_version", model,
            "--video_resolution", resolution, "--duration", str(shot["timing"]),
            "--ratio", ratio]
    last_err = ""
    for _ in range(max_retry):
        r = run(cmd, timeout=300)
        out = r.stdout.decode("utf-8", "replace")
        try:
            data = json.loads(out)
        except Exception:
            last_err = out[:200]
            time.sleep(5)
            continue
        if data.get("gen_status") == "fail" or not data.get("submit_id"):
            last_err = data.get("fail_reason", "")[:200]
            low = last_err.lower()
            if "creditpredeductnotenough" in low or "not enough" in low:
                return {"status": "no_credit", "error": last_err}
            if "requires" in low and "resolution" in low:
                return {"status": "bad_param", "error": last_err}
            time.sleep(5)
            continue
        return {"status": "submitted", "submit_id": data["submit_id"],
                "credit": data.get("credit_count", 0)}
    return {"status": "failed", "error": last_err}


def wait_and_download(submit_id, shot, out_dir, max_wait=1800):
    vp = os.path.join(out_dir, f"{shot['id']}.mp4")
    deadline = time.time() + max_wait
    while time.time() < deadline:
        if os.path.exists(vp):
            return vp
        r = run([DREAMINA_CLI, "query_result", "--submit_id", submit_id], timeout=60)
        try:
            data = json.loads(r.stdout.decode("utf-8", "replace"))
        except Exception:
            time.sleep(15)
            continue
        gs = data.get("gen_status", "")
        if gs in ("success", "generated"):
            vids = (data.get("result_json") or {}).get("videos") or data.get("videos") or []
            url = (vids[0] or {}).get("video_url", "") if vids else ""
            if url:
                from urllib.request import Request, urlopen
                req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(req, timeout=180) as resp, open(vp, "wb") as f:
                    f.write(resp.read())
                return vp
        elif gs in ("fail", "failed", "expired"):
            return None
        time.sleep(15)
    return None


# ---------------------------------------------------------------- 6. 合并 + 自检
def merge_shots(paths, out_path, width, height):
    tmp = out_path + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    norm = []
    for i, p in enumerate(paths, 1):
        n = os.path.join(tmp, f"n{i:02d}.mp4")
        vf = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
              f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2")
        run([FFMPEG, "-y", "-i", p, "-vf", vf, "-r", "24", "-c:v", "libx264",
             "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", n],
            timeout=300)
        if os.path.exists(n):
            norm.append(n)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for n in norm:
            f.write(f"file '{n}'\n")
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lst,
         "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-r", "24", out_path], timeout=600)
    shutil.rmtree(tmp, ignore_errors=True)
    return os.path.exists(out_path)


def quality_check(shots, video_dir, final_path, resolution):
    issues = []
    exp = {"480p": 480, "720p": 720, "1080p": 1080}.get(resolution, 0)
    total = 0.0
    for s in shots:
        p = os.path.join(video_dir, f"{s['id']}.mp4")
        if not os.path.exists(p):
            issues.append(f"{s['id']} 缺文件")
            continue
        info = media_info(p)
        total += info["duration"]
        if abs(info["duration"] - s["timing"]) > 1.5:
            issues.append(f"{s['id']} 时长 {info['duration']}s != 计划 {s['timing']}s")
        short_side = min(info["width"], info["height"]) if info["width"] else 0
        if exp and short_side and abs(short_side - exp) > 20:
            issues.append(f"{s['id']} 短边 {short_side} 与 {resolution} 不符")
        if not info["has_audio"]:
            issues.append(f"{s['id']} 无音轨")
    if final_path and os.path.exists(final_path):
        fi = media_info(final_path)
        if abs(fi["duration"] - total) > 3:
            issues.append(f"成片时长 {fi['duration']}s 与分镜合计 {total:.1f}s 不符")
        if fi["fps"] and abs(fi["fps"] - 24) > 0.5:
            issues.append(f"成片帧率 {fi['fps']} != 24")
    else:
        issues.append("成片不存在")
    return {"ok": not issues, "issues": issues,
            "final": media_info(final_path) if final_path and os.path.exists(final_path) else {}}


# ---------------------------------------------------------------- 主流程
def cmd_run(a):
    os.makedirs(a.out, exist_ok=True)
    shots_dir = os.path.join(a.out, "视频")
    audio_dir = os.path.join(a.out, "音频")
    for d in (shots_dir, audio_dir):
        os.makedirs(d, exist_ok=True)
    parsed = parse_script(a.docx, a.episode)
    shots = parsed["shots"]
    files = build_asset_index(a.assets_dir)
    log(f"[素材] 扫描到 {len(files)} 张")
    for s in shots:
        s["refs"], s["missing_refs"] = resolve_refs(s, parsed["asset_defs"], files)
    cost = estimate_cost(shots, a.model, a.resolution)
    credit, vip = get_credit()
    log(f"[预算] 预估 {cost['total']} 积分{' (估算)' if cost['estimated'] else ''}，余额 {credit}，VIP={vip}")
    plan = {"episode": parsed["episode"], "title": parsed["title"],
            "total_shots": len(shots),
            "model": a.model, "resolution": a.resolution, "ratio": a.ratio,
            "shot_plans": [{"id": s["id"], "timing": s["timing"], "shot_type": s["shot_type"],
                            "prompt": s["prompt"], "line": s.get("line", ""),
                            "speaker": s.get("speaker", ""), "emotion": s.get("emotion", ""),
                            "refs": s["refs"], "missing_refs": s["missing_refs"]} for s in shots]}
    with open(os.path.join(a.out, "episode_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    miss = sorted({m for s in shots for m in s["missing_refs"]})
    if miss:
        log(f"[素材] 未匹配: {miss}")
    if a.dry_run:
        for s in shots:
            log(f"  {s['id']} {s['timing']}s {s['shot_type']} 台词={s.get('line','-')[:18]!r} "
                f"素材{len(s['refs'])}张 估{cost['per_shot'][s['id']]}分")
        log("[dry-run] 未提交任何任务")
        return 0
    if a.budget and cost["total"] > a.budget:
        log(f"[护栏] 预估 {cost['total']} 超过预算 {a.budget}，已停止")
        return 2
    if credit >= 0 and credit < cost["total"]:
        log(f"[护栏] 余额 {credit} < 预估 {cost['total']}，已停止")
        return 2
    subs_path = os.path.join(a.out, "submissions.json")
    subs = json.load(open(subs_path, encoding="utf-8")) if os.path.exists(subs_path) else {}
    stop_reason = ""
    for s in shots:
        if stop_reason:
            break
        if subs.get(s["id"], {}).get("status") in ("done", "submitted", "exists"):
            log(f"  [skip] {s['id']} 已有记录")
            continue
        log(f"  [提交] {s['id']} {s['timing']}s {s['shot_type']}")
        audio = build_audio(s, audio_dir)
        res = submit_shot(s, s["refs"], audio, a.model, a.resolution, a.ratio, shots_dir)
        subs[s["id"]] = res
        if res["status"] == "no_credit":
            stop_reason = f"{s['id']} 余额不足"
        elif res["status"] == "bad_param":
            stop_reason = f"{s['id']} 参数被拒: {res['error']}"
        elif res["status"] not in ("submitted", "exists"):
            log(f"    [失败] {res.get('error','')[:120]}")
        else:
            log(f"    [ok] {res.get('submit_id','')[:12]}")
        json.dump(subs, open(subs_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for s in shots:
        rec = subs.get(s["id"], {})
        if rec.get("status") == "submitted":
            log(f"  [等待] {s['id']} ...")
            p = wait_and_download(rec["submit_id"], s, shots_dir)
            rec["status"] = "done" if p else "failed"
            if p:
                rec["video"] = p
    json.dump(subs, open(subs_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    ready = [os.path.join(shots_dir, f"{s['id']}.mp4") for s in shots
             if os.path.exists(os.path.join(shots_dir, f"{s['id']}.mp4"))]
    final = os.path.join(a.out, f"ep{parsed['episode']}_final.mp4")
    w = {"480p": 480, "720p": 720, "1080p": 1080}.get(a.resolution, 480)
    h = {"480p": 854, "720p": 1280, "1080p": 1920}.get(a.resolution, 854)
    if ready and len(ready) == len(shots):
        merge_shots(ready, final, w, h)
    qc = quality_check(shots, shots_dir, final if ready else None, a.resolution)
    report = {"episode": parsed["episode"], "title": parsed["title"],
              "shots": len(shots), "done": len(ready), "cost_estimate": cost,
              "stopped": stop_reason, "quality": qc}
    json.dump(report, open(os.path.join(a.out, "report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    log(f"[完成] {len(ready)}/{len(shots)} 镜 | 成片: {final if os.path.exists(final) else '未生成'}")
    log(f"[质检] {'通过' if qc['ok'] else '问题: ' + '; '.join(qc['issues'][:5])}")
    if stop_reason:
        log(f"[中断] {stop_reason}")
        return 2
    return 0


def cmd_check(a):
    plan = json.load(open(os.path.join(a.episode_dir, "episode_plan.json"), encoding="utf-8"))
    report_path = os.path.join(a.episode_dir, "report.json")
    report = json.load(open(report_path, encoding="utf-8")) if os.path.exists(report_path) else {}
    # 分辨率优先取 plan，其次 report.cost_estimate，最后才回退默认值
    resolution = (plan.get("resolution")
                  or (report.get("cost_estimate") or {}).get("resolution")
                  or DEFAULT_RESOLUTION)
    final = None
    for f in os.listdir(a.episode_dir):
        if f.endswith(".mp4") and "final" in f:
            final = os.path.join(a.episode_dir, f)
            break
    res = quality_check(plan["shot_plans"], os.path.join(a.episode_dir, "视频"),
                        final, resolution)
    res["resolution"] = resolution
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def main():
    ap = argparse.ArgumentParser(description="一句话即梦成片大师 · 统一入口")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run", help="跑一整集")
    p.add_argument("--docx", required=True)
    p.add_argument("--assets-dir", required=True)
    p.add_argument("--episode", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--resolution", default=DEFAULT_RESOLUTION)
    p.add_argument("--ratio", default=DEFAULT_RATIO)
    p.add_argument("--budget", type=int, default=0)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_run)
    c = sub.add_parser("check", help="质量自检")
    c.add_argument("--episode-dir", required=True)
    c.set_defaults(func=cmd_check)
    a = ap.parse_args()
    ensure_deps()
    sys.exit(a.func(a))


if __name__ == "__main__":
    main()
