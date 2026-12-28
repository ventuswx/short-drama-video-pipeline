# 更新日志

## 1.1.0 — 2026-12-28（首个开源版本）

- 仓库初始化：README、MITNC-1.1 许可证、CI、脱敏示例分镜与最小占位素材。
- 仓库保持平台无关：不含任何特定平台的发布元数据；本机配置与音色库默认路径为 `~/.short-drama-pipeline.json`、`~/.short-drama-voice-bank/`。
- 修复 `episode_runner.py` 中 `_find_dir` 被重复定义、前一份为死代码的问题。
- `check` 子命令从 `episode_plan.json` / `report.json` 读取分辨率，不再硬编码 `480p`。
- CosyVoice2 的 venv Python 按平台查找（Windows `Scripts/python.exe`，macOS / Linux `bin/python`）。
- `run` 写出的 `episode_plan.json` 增加 `model` / `resolution` / `ratio` 字段。
- 未找到即梦 CLI 时 `--dry-run` 不再中断（余额记为未知）；外部命令缺失或超时改为降级返回。
- `SKILL.md` 补充 bash 与 cmd 两种续行写法，并加入示例 dry-run 命令。
- README 改成更口语的写法，并新增英文版 `README.en.md`，两份顶部可互相切换。
