# short-drama-video-pipeline

简体中文 | [English](README.en.md)

[![CI](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml)
[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE)

把一份 Word 分镜脚本和一个素材文件夹，跑成带配音的竖屏短剧 MP4。

流程不复杂：读每镜的景别、时长、台词和提示词 → 按文件名找对应的人物、道具、场景图 → 调即梦生成每镜视频 → 角色配音（有 CosyVoice2 就用克隆，没有就退回 edge-tts）→ ffmpeg 重编码拼成整集，顺手出一份质检结果。

根目录的 `SKILL.md` 是给 AI 智能体看的版本说明，只用命令行的话可以不管它。

## 它不做什么

先把话说在前面：

- 不是通用视频平台。分镜得按它的格式写（`第N集《标题》`、`镜N｜6s｜全景｜…`），格式不对解析不出来。
- 素材靠文件名匹配，名字里得带上资产描述的关键词，不是靠图像识别。
- 生成必须装即梦 CLI、登录、花积分。没装没登录也能跑 `--dry-run`，只是不出片。
- 一次命令跑一集，没有批量排期。

## 依赖

| 需要 | 干什么用 | 怎么弄 |
|---|---|---|
| Python 3.8+ | 跑脚本 | 建议 3.10 以上 |
| python-docx | 读 `.docx` 分镜 | `python -m pip install -r requirements.txt` |
| ffmpeg | 重编码、拼接、混音 | 放进 PATH，或者设 `FFMPEG_PATH` |
| 即梦 CLI（`dreamina`） | 生成视频，要登录、扣积分 | 即梦网页右上角头像 → 即梦插件与 CLI，装完 `dreamina login` |
| CosyVoice2（可选） | 角色声音克隆 | 自己部署，设 `COSYVOICE_DIR` |
| edge-tts（可选） | 没有克隆时的默认配音 | `python -m pip install edge-tts` |

即梦 CLI 和 CosyVoice2 都不在这个仓库里，需要自己装。另外记得用装了 python-docx 的那个 Python 跑，`doctor.py` 会把当前解释器路径打出来。

## 跑起来

```bash
git clone https://github.com/ventuswx/short-drama-video-pipeline.git
cd short-drama-video-pipeline
python -m pip install -r requirements.txt
```

仓库带了一份只有两镜的假分镜和 6 张 64×64 的占位图。先拿它试算，不扣积分，也不需要即梦 CLI：

```bash
python scripts/episode_runner.py run \
  --docx examples/storyboard-sample.docx \
  --assets-dir examples/assets \
  --episode 1 --out examples/out --dry-run
```

输出大概是下面这样（没装或没登录即梦 CLI 时余额显示 `-1`，不影响试算）：

```text
[解析] 第 1 集《雨夜来客》2 镜，资产定义 6 条
[素材] 扫描到 6 张
[预算] 预估 144 积分，余额 -1，VIP=
  shot_01 6s 全景 台词='灯还亮着。' 素材4张 估72分
  shot_02 6s 近景 台词='谁在那里？' 素材3张 估72分
[dry-run] 未提交任何任务
```

正式跑之前先看环境，再登录、试算、提交：

```bash
python scripts/doctor.py
dreamina login

python scripts/episode_runner.py run \
  --docx <你的分镜.docx> \
  --assets-dir <素材目录> \
  --episode 1 --out out/ep1 \
  --model seedance2.5 --resolution 480p --ratio 9:16 --budget 1000

python scripts/episode_runner.py check --episode-dir out/ep1
```

`--budget` 是预估上限，超了直接停。要是中途因为余额不足停下，充值后重跑同一条命令就行，`submissions.json` 里记过的镜头会跳过。

Windows `cmd` 里续行用 `^`，bash 里用 `\`，`SKILL.md` 里两种写法都有。

## 积分

代码里的 `PRICE` 表（仅供参考，以即梦实际扣费为准）：

| 模型 + 分辨率 | 积分/秒 | 8 镜 × 6 秒大约 |
|---|---|---|
| seedance2.5 + 480p | 12 | 720 |
| seedance2.5 + 720p | 20 | 1200 |
| seedance2.5 + 1080p | 64 | 3800 |
| seedance2.0_vip + 720p | 14 | 840 |

没收录的组合按 480p 乘倍率估，在 `report.json` 里标 `estimated: true`。

## 分镜和素材怎么写

Word 里大概长这样（`examples/storyboard-sample.docx` 就是按这个排的）：

```text
第1集《雨夜来客》
【参考素材包】STYLE_HY=冷色水墨风格图；JY_FACE=江砚面部标准图；JY_FIGHT=江砚夜行劲装；...

镜1｜6s｜全景｜雨夜，江砚提灯走上甲板｜后期配音台词【压抑】：江砚：“灯还亮着。”
【参考素材】@图片1=STYLE_HY；@图片2=JY_FIGHT；@图片3=DECK；@图片4=DENG
【即梦全能参考提示词】冷色水墨风格，雨夜木甲板全景……
```

- 一集从 `第N集《标题》` 开始，到下一个 `第N集` 或者 `全剧自检` 结束。
- 每镜一行 `镜N｜秒数｜景别｜…`，台词可以写成 `后期配音台词【情绪】：角色：“台词”`。
- `【参考素材包】` 里定义 `资产ID=描述`，镜头里用 `【参考素材】@图片N=资产ID` 引用。
- 以 `_TAIL`、`_COMP` 结尾的 ID 是尾帧和可选构图，不需要本地图片，会自动跳过。
- 素材图放一个目录里（可以有子目录），文件名带上描述里的关键词就能匹配上。没匹配到的 ID 会在试算时列出来。
- 角色音色档案是可选的：`<音色库>/<角色>_音色存档.wav`，可以再配一份 `<角色>_音色档案.json` 写 `{"样本台词": "..."}`。

## 跑完之后

输出都在 `--out` 目录里：

- `episode_plan.json`：解析出的镜头、匹配到的素材、用的模型 / 分辨率 / 比例
- `视频/shot_01.mp4` …：每镜视频，已存在的会跳过
- `音频/`：每镜的配音和混音
- `submissions.json`：提交记录，续跑用
- `report.json`：成本估算和质检结果
- `ep1_final.mp4`：镜头齐了之后拼出来的成片

外部路径都能用环境变量改，不设就按默认找：

| 变量 | 指向 | 默认 |
|---|---|---|
| `DREAMINA_CLI` | 即梦 CLI | PATH 里的 `dreamina`，或 `~/.dreamina_cli/bin/` |
| `FFMPEG_PATH` | ffmpeg | PATH 里的 `ffmpeg` |
| `COSYVOICE_DIR` | CosyVoice2 目录 | `~/CosyVoice2` |
| `VOICE_BANK_DIR` | 音色档案目录 | `~/.short-drama-voice-bank` |
| `ASSETS_DIR` / `SCRIPT_DIR` | 只给 `doctor.py` 自检用 | 不设 |

也可以把这些写进 `~/.short-drama-pipeline.json`（键名 `ffmpeg_path`、`cosyvoice_dir`、`voice_bank_dir`、`assets_dir`、`script_dir`），环境变量优先。

## 不会进仓库的东西

`~/.short-drama-pipeline.json`、即梦登录态、音色档案、你的素材库、生成的 mp4 / mp3 和 `report.json`，这些都不在仓库里，`.gitignore` 也排除了输出文件。发 issue 截图前自己看一眼，别顺手带出去。

## 许可证

MITNC-1.1（MIT + No Capture License），全文见 [LICENSE](LICENSE)，上游在 [the-shop/mitnc](https://github.com/the-shop/mitnc)。

对大多数人来说它就是 MIT：免费用、改、分发、卖。被排除的是“拿公开内容训了模型，却把公众的研究路堵上、自己内部不受限”，或者把前沿能力只给邀请制小圈子的实验室，以及它们的关联方、代理和爬虫。停止相关行为并公开可验证地满 30 天，授权自动恢复。

两件事要知道：它不算 OSI 开源许可（GitHub 显示为 Other），和 GPL / AGPL 不兼容；另外许可证不是法律意见，真有纠纷找律师。

## 免责声明

和字节跳动、即梦（Dreamina）、剪映没有关系，也没拿它们的背书，名字只是指代调用了哪个服务。生成内容的版权和合规由你自己负责，分镜、素材、肖像、声音得有权使用。软件按现状提供，积分花了、文件丢了不赔。
