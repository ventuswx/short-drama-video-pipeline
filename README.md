# 一句话即梦成片大师 · short-drama-video-pipeline

[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE)
[![CI](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/ventuswx/short-drama-video-pipeline/actions/workflows/ci.yml)

> 把一份 Word 分镜脚本 + 人物 / 道具 / 场景素材库，跑成带角色配音的整集竖屏短剧 MP4。

一个 AI 智能体技能包（skill），也可以直接当普通 Python CLI 用：
**读 Word 分镜 → 匹配素材 → 调用即梦（Dreamina）生成每镜视频 → 角色克隆配音 → ffmpeg 重编码合成整集 → 输出质检报告**。

## 它做什么

- **环境自检**：`scripts/doctor.py` 只读检查 9 项（不安装、不提交、不扣积分），缺什么就提示装什么。
- **分镜解析**：从 `.docx` 读出每集、每镜的时长 / 景别 / 台词 / 情绪 / 参考素材与提示词。
- **素材匹配**：按“资产描述 → 文件名关键词”自动把 `@图片N=ID` 匹配到本地素材，列出一张都没命中的资产 ID。
- **预算护栏**：提交前按模型 × 分辨率 × 时长估算积分，超过 `--budget` 或余额不足就停，不乱花。
- **断点续跑**：`submissions.json` 记录每次提交；中途停下（余额不足等）充值后重跑同一条命令，已完成的不重做。
- **配音**：装了 CosyVoice2 且角色有音色档案时走零样本克隆；否则自动回退 `edge-tts` 通用声线。
- **合成与质检**：所有镜头重编码后拼接（避免帧率不一致跳帧），输出 `report.json` 与成片，`check` 子命令复核。

## 目录结构

```text
.
├── SKILL.md                      # 给 AI 智能体读的使用向导（含 frontmatter）
├── LICENSE                       # MITNC-1.1（source-available）
├── CHANGELOG.md
├── requirements.txt
├── ruff.toml                     # lint 规则（CI 用）
├── scripts/
│   ├── doctor.py                 # 只读环境自检（9 项）
│   └── episode_runner.py         # run / check 两个子命令
├── examples/
│   ├── storyboard-sample.docx    # 脱敏示例分镜（2 镜）
│   ├── assets/                   # 6 张 64×64 占位 PNG，演示素材匹配
│   └── README.md
└── .github/workflows/ci.yml      # py_compile + ruff + 示例 dry-run
```

## 前置依赖

| 依赖 | 是否必需 | 用途 | 安装 |
|---|---|---|---|
| Python ≥ 3.8 | 必需 | 运行脚本 | 建议 3.10+ |
| `python-docx` | 必需 | 解析 Word 分镜 | `python -m pip install -r requirements.txt` |
| ffmpeg | 必需（正式生成） | 重编码、拼接、合成音轨 | 把 `ffmpeg` 加入 PATH，或设 `FFMPEG_PATH` |
| 即梦 CLI（`dreamina`） | 必需（正式生成） | 调用即梦生成每镜视频，**需要登录并消耗积分** | 即梦网页右上角头像 → **即梦插件与 CLI**；装好后 `dreamina login` |
| 即梦画布 CLI | 可选 | `doctor.py` 会检测，未登录不影响出片 | `irm https://jimeng.jianying.com/canvas-cli/install.ps1 \| iex`（PowerShell） |
| CosyVoice2 | 可选 | 角色音色克隆 | 自行部署后设 `COSYVOICE_DIR` |
| `edge-tts` | 可选 | 没有克隆时的兜底配音 | `python -m pip install edge-tts` |

> 即梦 CLI 不在本仓库分发，请从即梦官方入口安装。`--dry-run` 只需要 Python + `python-docx`，不需要 ffmpeg 和即梦 CLI。
>
> ⚠️ 必须用**装了 `python-docx` 的那个 Python**（比如虚拟环境里的解释器）；系统默认 Python 可能没有这个库，`doctor.py` 会打印当前解释器路径。

## 快速开始

```bash
git clone https://github.com/ventuswx/short-drama-video-pipeline.git
cd short-drama-video-pipeline
python -m pip install -r requirements.txt
```

### 一条命令跑通（不花钱）

用仓库自带的脱敏示例先试算：

```bash
python scripts/episode_runner.py run \
  --docx examples/storyboard-sample.docx \
  --assets-dir examples/assets \
  --episode 1 \
  --out examples/out \
  --dry-run
```

预期输出（未安装 / 未登录即梦 CLI 时余额为 `-1`；已登录会显示你的实际积分）：

```text
[解析] 第 1 集《雨夜来客》2 镜，资产定义 6 条
[素材] 扫描到 6 张
[预算] 预估 144 积分，余额 -1，VIP=
  shot_01 6s 全景 台词='灯还亮着。' 素材4张 估72分
  shot_02 6s 近景 台词='谁在那里？' 素材3张 估72分
[dry-run] 未提交任何任务
```

余额为 `-1` 表示本机没装 / 没登录即梦 CLI，试算不受影响。`--dry-run` 不提交任务、不扣积分，只会在输出目录写一份 `episode_plan.json`。

### 正式跑一集（会消耗积分）

```bash
python scripts/doctor.py          # 先看 9 项自检
dreamina login                    # 首次需要登录，并确认账户积分足够

python scripts/episode_runner.py run \
  --docx <你的分镜.docx> \
  --assets-dir <你的素材库目录> \
  --episode 1 \
  --out out/ep1 \
  --model seedance2.5 --resolution 480p --ratio 9:16 --budget 1000

python scripts/episode_runner.py check --episode-dir out/ep1
```

- `--budget`：预估积分上限，超过即自动停止。
- 中途停下（余额不足等）→ 充值后**重跑同一条命令**即可续跑。
- Windows `cmd` 的续行符是 `^` 而不是 `\`，`SKILL.md` 里两种写法都有。

## 积分消耗

以下为 `episode_runner.py` 内置 `PRICE` 表的参考值（8 镜 × 约 60 秒），**实际以即梦 CLI 的扣费与官方价格为准**：

| 模型 + 分辨率 | 参考积分/秒 | 整集参考（约 60s） |
|---|---|---|
| `seedance2.5` + `480p` | 12 | 约 720（最省，默认） |
| `seedance2.5` + `720p` | 20 | 约 1200 |
| `seedance2.5` + `1080p` | 64 | 约 3800 |
| `seedance2.0_vip` + `720p` | 14 | 约 840 |

- 未收录的「模型 + 分辨率」组合按 `480p` 基准乘倍率估算，并在 `report.json` 的 `cost_estimate` 里标注 `estimated: true`。
- 示例（2 镜 × 6 秒、`480p`）试算为 144 积分。
- 任何一次提交前都会先检查 `--budget` 与账户余额；**但请把它当护栏，不是承诺**——最终扣费以即梦账务为准。

## 输入格式

### 1. Word 分镜

```text
第1集《雨夜来客》
【参考素材包】STYLE_HY=冷色水墨风格图；JY_FACE=江砚面部标准图；JY_FIGHT=江砚夜行劲装；SU_YAN=苏晏面部标准图；DENG=青铜吊灯道具图；DECK=雨夜甲板场景图

镜1｜6s｜全景｜雨夜，江砚提灯走上甲板｜后期配音台词【压抑】：江砚：“灯还亮着。”｜后期音效：雨声
【参考素材】@图片1=STYLE_HY；@图片2=JY_FIGHT；@图片3=DECK；@图片4=DENG
【即梦全能参考提示词】冷色水墨风格，雨夜木甲板全景，青年男子手提青铜吊灯缓步前行……

镜2｜6s｜近景｜苏晏猛然回头｜后期配音台词【警觉】：苏晏：“谁在那里？”｜后期音效：雨声渐急
【参考素材】@图片1=STYLE_HY；@图片2=SU_YAN；@图片3=DECK
【即梦全能参考提示词】冷色水墨风格，雨夜甲板近景，短发女子猛然回头……
```

- 每集以 `第N集《标题》` 开头；下一集标题或 `全剧自检` 开头处结束本集。
- 每镜以 `镜N｜时长s｜景别｜…` 开头，后面可带 `后期配音台词【情绪】：角色：“台词”`。
- `【参考素材包】` 里定义 `资产ID=中文描述`；镜头内用 `【参考素材】@图片N=资产ID` 引用。
- 以 `_TAIL` / `_COMP` 结尾的资产会被跳过（尾帧 / 可选构图，不需要本地素材）。

### 2. 素材库目录

把人物 / 道具 / 场景图片放进同一个目录（可任意子目录），**文件名里带上资产描述的关键词**即可被命中，例如 `江砚面部标准图.png`、`雨夜甲板场景图.png`。未命中的资产 ID 会在试算时列出。

### 3. 角色音色档案（可选）

`<音色库目录>/<角色>_音色存档.wav`（默认 `~/.short-drama-voice-bank/`），可再配一份 `<角色>_音色档案.json`（`{"样本台词": "..."}`）。

## 环境变量

所有外部路径都遵循 **环境变量 → PATH 查找 → 常见位置兜底**，换机器不必改脚本：

| 环境变量 | 指向 | 未设置时 |
|---|---|---|
| `DREAMINA_CLI` | 即梦 CLI | PATH 里的 `dreamina`，或 `~/.dreamina_cli/bin/` |
| `DREAMINA_CANVAS_CLI` | 画布 CLI | PATH 里的 `dreamina-canvas`，或 `~/bin/` |
| `FFMPEG_PATH` | ffmpeg | PATH 里的 `ffmpeg` |
| `COSYVOICE_DIR` | CosyVoice2 目录 | `~/CosyVoice2` |
| `VOICE_BANK_DIR` | 角色音色档案目录 | `~/.short-drama-voice-bank` |
| `ASSETS_DIR` | 素材库目录（仅 `doctor.py` 自检用） | 未指定 |
| `SCRIPT_DIR` | 分镜脚本目录（仅 `doctor.py` 自检用） | 未指定 |

此外 `~/.short-drama-pipeline.json` 可保存本机路径（`ffmpeg_path`、`cosyvoice_dir`、`voice_bank_dir`、`assets_dir`、`script_dir`），优先级低于环境变量。

## 输出物

每集输出在 `--out` 指定目录下：

| 文件 | 内容 |
|---|---|
| `episode_plan.json` | 解析后的镜头计划、素材匹配结果、`model` / `resolution` / `ratio` |
| `视频/shot_NN.mp4` | 每镜生成结果（已存在则跳过，不重复生成） |
| `音频/` | 每镜配音与混音（克隆 / edge-tts 兜底 / 雨声底噪） |
| `submissions.json` | 每次提交的 `submit_id` 与状态，续跑依据 |
| `report.json` | 成本估算、完成情况、质检结果 |
| `epN_final.mp4` | 全部镜头齐全后的整集成片（`check` 用 plan 中的分辨率核对短边） |

## 示例（`examples/`）

`examples/` 是为本项目**虚构**的脱敏样例，不含任何真实剧本、素材或账号信息：一份 2 镜的分镜 `.docx` 加 6 张程序生成的 64×64 纯色占位 PNG。它能让 `--dry-run` 在没有任何私有素材的机器上跑通，也方便 CI 做回归验证。详见 [`examples/README.md`](examples/README.md)。

## 隐私：什么不会进仓库

本仓库不含任何凭据、本机路径或私有素材。以下内容只存在于你的机器，并被 `.gitignore` 排除在提交之外：

| 内容 | 位置 |
|---|---|
| 运行期本机路径配置 | `~/.short-drama-pipeline.json` |
| 即梦 / 画布 CLI 登录态 | 由 CLI 自己保存 |
| 角色音色档案 | `~/.short-drama-voice-bank/`（或 `VOICE_BANK_DIR`） |
| 素材库（人物 / 道具 / 场景图） | `--assets-dir` 指向的目录 |
| 生成结果与中间文件 | 输出目录下的 `*.mp4` `*.mp3` `*.wav` `episode_plan.json` `submissions.json` `report.json` |

提交 issue、PR 或截图前，请确认没有带上上述内容。

## 开发与 CI

```bash
python -m py_compile scripts/*.py
python -m ruff check scripts
python scripts/episode_runner.py run --docx examples/storyboard-sample.docx --assets-dir examples/assets --episode 1 --out examples/out --dry-run
```

`.github/workflows/ci.yml` 会在 push / PR 时执行以上检查；示例 dry-run 不需要即梦 CLI、ffmpeg，也不消耗积分。

## 许可证

本项目采用 **MITNC-1.1（MIT + No Capture License）**，完整条款见 [`LICENSE`](LICENSE)，上游协议见 [the-shop/mitnc](https://github.com/the-shop/mitnc)。

- 对**未被排除**的任何人：保留 MIT 式宽松授权，可免费使用、修改、合并、发布、分发、再许可与出售。
- **被排除**的是满足以下任一行为的 AI 实验室及其关联方、为它行事的员工 / 承包商、代理与爬虫：
  1. **非对称研究限制**：用公开的第三方作品训练通用 / 基础模型，却以政策、分类器或能力上限阻断 / 实质削弱公众开展合法科研、软件、防御性安全或 AI/ML 研究（含预训练、架构、分词器、优化器、缩放），同时让自己的内部或特权模型不受同样限制；
  2. **非对称 VIP 门控**：把前沿模型或能力档只提供给邀请制、审核制、政府指定或独家伙伴，而不以公开、可实际获得且非歧视的条款向公众提供实质同等能力。
- 停止相关行为并公开可验证地持续 30 天后，授权自动恢复；`LICENSE` 还保留了文本与数据挖掘权利（欧盟 2019/790 第 4(3) 条等），要求保留版权与权利管理信息，衍生作品沿用同一许可。
- ⚠️ **这是 source-available 许可，不是 OSI 开源许可**：GitHub 会显示为 `Other`；与 GPL / AGPL 不兼容；仅接受 OSI 许可的发行渠道（如 Fedora、Debian main）无法收录。
- 上游协议本身写明「不构成法律意见」；如用于商业或需要维权，请咨询律师。

## 免责声明

- 本项目是独立项目，与字节跳动、即梦（Dreamina）、剪映均无关联，也未获其认可或背书；相关名称与商标归各自权利人所有，仅用于说明所调用的外部服务。
- 即梦 CLI 不在本仓库分发；使用即梦服务需遵守其服务条款。积分价格、模型版本与接口行为以官方为准，本仓库的 `PRICE` 表仅供参考。
- 生成内容（视频、配音、图片）的版权与合规责任由使用者承担。请确保你对分镜、素材、肖像与声音拥有相应权利，不用于违法或侵权用途。
- 软件按「现状」提供，不附带任何明示或默示担保；因使用本软件产生的积分消耗、数据丢失或其他损失，作者不承担责任。
