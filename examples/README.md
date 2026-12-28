# examples — 脱敏示例

不依赖任何私有素材，直接跑通 `--dry-run`：

```bash
python scripts/episode_runner.py run \
  --docx examples/storyboard-sample.docx \
  --assets-dir examples/assets \
  --episode 1 \
  --out examples/out \
  --dry-run
```

预期输出（2 镜 × 6s × 12 积分/秒 = 144 积分；未安装 / 未登录即梦 CLI 时余额为 `-1`）：

```text
[解析] 第 1 集《雨夜来客》2 镜，资产定义 6 条
[素材] 扫描到 6 张
[预算] 预估 144 积分，余额 -1，VIP=
  shot_01 6s 全景 台词='灯还亮着。' 素材4张 估72分
  shot_02 6s 近景 台词='谁在那里？' 素材3张 估72分
[dry-run] 未提交任何任务
```

余额 `-1` 表示本机没装 / 没登录即梦 CLI，不影响试算。

## 文件说明

- `storyboard-sample.docx`：虚构的 2 镜分镜，演示 `第N集《标题》`、`镜N｜6s｜景别｜…`、`【参考素材包】`、`【参考素材】`、`【即梦全能参考提示词】` 的写法；第 2 集只有标题，用来演示分集边界。
- `assets/`：6 张 64×64 纯色占位 PNG（程序生成，非真实素材），文件名与分镜里的资产描述对应：

  | 文件 | 对应资产 ID |
  |---|---|
  | `风格/style_冷色水墨风格图.png` | `STYLE_HY` |
  | `人物/江砚面部标准图.png` | `JY_FACE` |
  | `人物/江砚夜行劲装.png` | `JY_FIGHT` |
  | `人物/苏晏面部标准图.png` | `SU_YAN` |
  | `道具/青铜吊灯道具图.png` | `DENG` |
  | `场景/雨夜甲板场景图.png` | `DECK` |

- 运行后会在 `examples/out/` 生成 `episode_plan.json`，该目录已被 `.gitignore` 忽略。

换成自己的项目时：按同样格式写 `.docx`，把素材图片按「资产描述关键词」命名放进任意目录，替换 `--docx` / `--assets-dir` / `--out` 即可。
