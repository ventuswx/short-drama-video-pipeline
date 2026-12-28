# short-drama-video-pipeline

[简体中文](README.md) | English

[![CI](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml)
[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE)

Turns a Word storyboard and a folder of reference images into a vertical short-drama episode with voiced dialogue, as an MP4.

The pipeline is small: parse each shot's framing, duration, line and prompt from the `.docx`; find character / prop / scene images by filename; ask Dreamina (即梦) to generate each shot; voice the lines (CosyVoice2 voice clone if set up, edge-tts otherwise); re-encode and concatenate with ffmpeg; then run a quick quality check.

`SKILL.md` at the repo root says the same thing for an AI agent. If you're just running the CLI, ignore it.

## What it doesn't do

- Not a general-purpose video tool. The storyboard has to follow this exact format (`第N集《标题》`, `镜N｜6s｜全景｜…`), otherwise nothing parses.
- Reference images are matched by keywords in the filename, not by looking at them.
- Generating needs the Dreamina CLI, a logged-in account and credits. Without them only `--dry-run` works.
- One command produces one episode. No batch queue.

## Requirements

| Need | What for | How |
|---|---|---|
| Python 3.8+ | run the scripts | 3.10+ recommended |
| python-docx | read `.docx` storyboards | `python -m pip install -r requirements.txt` |
| ffmpeg | re-encode, concat, mix audio | put it on PATH or set `FFMPEG_PATH` |
| Dreamina CLI (`dreamina`) | generate shots (login + credits) | Dreamina web UI → avatar → Plugins & CLI, then `dreamina login` |
| CosyVoice2 (optional) | voice cloning | set `COSYVOICE_DIR` to your checkout |
| edge-tts (optional) | fallback TTS | `python -m pip install edge-tts` |

Neither the Dreamina CLI nor CosyVoice2 ships with this repo. Also, run everything with the Python that has python-docx installed; `doctor.py` prints which interpreter it's using.

## Quick start

```bash
git clone https://github.com/ventuswx/short-drama-video-pipeline.git
cd short-drama-video-pipeline
python -m pip install -r requirements.txt
```

The repo includes a fake two-shot storyboard and six 64×64 placeholder images, so you can try the dry run without credits or the Dreamina CLI:

```bash
python scripts/episode_runner.py run \
  --docx examples/storyboard-sample.docx \
  --assets-dir examples/assets \
  --episode 1 --out examples/out --dry-run
```

It prints something like this (balance shows `-1` when the CLI isn't installed or logged in, which is fine for a dry run):

```text
[解析] 第 1 集《雨夜来客》2 镜，资产定义 6 条
[素材] 扫描到 6 张
[预算] 预估 144 积分，余额 -1，VIP=
  shot_01 6s 全景 台词='灯还亮着。' 素材4张 估72分
  shot_02 6s 近景 台词='谁在那里？' 素材3张 估72分
[dry-run] 未提交任何任务
```

For a real episode: check the environment, log in, then run and verify:

```bash
python scripts/doctor.py
dreamina login

python scripts/episode_runner.py run \
  --docx <your-storyboard.docx> \
  --assets-dir <your-assets> \
  --episode 1 --out out/ep1 \
  --model seedance2.5 --resolution 480p --ratio 9:16 --budget 1000

python scripts/episode_runner.py check --episode-dir out/ep1
```

`--budget` caps the estimated credit spend; if the estimate goes over, nothing is submitted. If a run stops halfway (out of credits, for example), top up and rerun the same command — shots already recorded in `submissions.json` are skipped.

On Windows `cmd` the line continuation is `^`; in bash it's `\`. Both forms are in `SKILL.md`.

## Credits

The `PRICE` table in the code (reference only; Dreamina's actual billing wins):

| Model + resolution | Credits/sec | ~8 shots × 6s |
|---|---|---|
| seedance2.5 + 480p | 12 | 720 |
| seedance2.5 + 720p | 20 | 1200 |
| seedance2.5 + 1080p | 64 | 3800 |
| seedance2.0_vip + 720p | 14 | 840 |

Combinations not in the table are estimated from the 480p rate times a multiplier, and flagged `estimated: true` in `report.json`.

## Storyboard and assets

A storyboard in Word looks roughly like this (see `examples/storyboard-sample.docx`):

```text
第1集《雨夜来客》
【参考素材包】STYLE_HY=冷色水墨风格图；JY_FACE=江砚面部标准图；JY_FIGHT=江砚夜行劲装；...

镜1｜6s｜全景｜雨夜，江砚提灯走上甲板｜后期配音台词【压抑】：江砚：“灯还亮着。”
【参考素材】@图片1=STYLE_HY；@图片2=JY_FIGHT；@图片3=DECK；@图片4=DENG
【即梦全能参考提示词】冷色水墨风格，雨夜木甲板全景……
```

- An episode starts at `第N集《标题》` and ends at the next `第N集` or at `全剧自检`.
- A shot starts with `镜N｜seconds｜shot type｜…`; dialogue can be written as `后期配音台词【emotion】：character：“line”`.
- `【参考素材包】` defines `ASSET_ID=description`; shots refer to them with `【参考素材】@图片N=ASSET_ID`.
- IDs ending in `_TAIL` or `_COMP` are end frames / optional composition refs and are skipped — no local image needed.
- Put asset images in one folder (subfolders are fine) and include the description keywords in the filename. Unmatched IDs are listed during the dry run.
- Voice profiles are optional: `<voice bank>/<character>_音色存档.wav`, plus an optional `<character>_音色档案.json` with `{"样本台词": "..."}`.

The parser keys on the Chinese markers above, so the storyboard itself stays in that format regardless of the README language.

## Output

Everything goes under `--out`:

- `episode_plan.json` — parsed shots, matched assets, model / resolution / ratio
- `视频/shot_01.mp4` … — per-shot clips; existing files are skipped
- `音频/` — per-shot voice and mix
- `submissions.json` — submit log used for resuming
- `report.json` — cost estimate and quality check
- `ep1_final.mp4` — the concatenated episode once every shot is present

Paths can be overridden with environment variables:

| Variable | Points to | Default |
|---|---|---|
| `DREAMINA_CLI` | Dreamina CLI | `dreamina` on PATH, or `~/.dreamina_cli/bin/` |
| `FFMPEG_PATH` | ffmpeg | `ffmpeg` on PATH |
| `COSYVOICE_DIR` | CosyVoice2 checkout | `~/CosyVoice2` |
| `VOICE_BANK_DIR` | voice profiles | `~/.short-drama-voice-bank` |
| `ASSETS_DIR` / `SCRIPT_DIR` | only for `doctor.py` | unset |

Or put them in `~/.short-drama-pipeline.json` (`ffmpeg_path`, `cosyvoice_dir`, `voice_bank_dir`, `assets_dir`, `script_dir`); environment variables take precedence.

## What stays out of the repo

`~/.short-drama-pipeline.json`, the Dreamina login state, voice profiles, your asset folders, generated mp4/mp3 files and `report.json` never go into the repo, and `.gitignore` excludes the outputs. Check your screenshots before posting an issue.

## License

MITNC-1.1 (MIT + No Capture License). Full text in [LICENSE](LICENSE); upstream at [the-shop/mitnc](https://github.com/the-shop/mitnc).

For most people this is just MIT: use it, change it, redistribute it, sell it. It excludes labs that train on public work and then block public research while keeping their own models unrestricted, or that gate frontier capability to invitation-only circles — plus their affiliates, agents and crawlers. Rights come back automatically after 30 consecutive publicly verifiable days of compliance.

Two things to know: this is source-available, not OSI open source (GitHub shows "Other"), and it's incompatible with GPL/AGPL. And a license is not legal advice.

## Disclaimer

Not affiliated with or endorsed by ByteDance, Dreamina (即梦) or Jianying/CapCut; the names only say which external service gets called. You are responsible for the copyright and compliance of whatever you generate, and for having the rights to your storyboard, images, likenesses and voices. The software is provided as is — spent credits and lost files are on you.

One more thing: `SKILL.md` and the docs under `examples/` are currently Chinese only.
