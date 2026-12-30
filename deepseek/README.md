# DeepSeek / 通用 harness 安装说明（v1.8.0）

[English](#english) | [中文](#chinese)

<a id="chinese"></a>
## 中文

本目录提供不依赖 OpenAI 专有 API 的通用 prompt pack。`SYSTEM_PROMPT.md` 自包含 v1.8.0 的 `SKILL.md`、实际参考文件和脚本契约。

### 文件

- `SYSTEM_PROMPT.md`：v1.8.0 自包含系统提示。
- `references/analysis-protocol.md`
- `references/data-and-formats.md`
- `references/deblending-and-audit.md`
- `references/injury-origin.md`
- `references/latent-continuity.md`
- `references/qc-and-reporting.md`
- `references/robustness-challenge.md`
- `scripts/auto_injury.py`
- `scripts/confocal_io.py`
- `scripts/direction_regression.py`
- `scripts/gap_dropout_benchmark.py`
- `scripts/injury_annotation.py`
- `scripts/latent_track_v2.py`
- `scripts/robustness_eval.py`
- `scripts/streaming_confocal_io.py`
- `scripts/validate_v2_artifacts.py`

### 安装与调用

1. 导入或粘贴 `SYSTEM_PROMPT.md` 到 DeepSeek harness 的系统提示或 Agent 指令。
2. 若 harness 允许读取文件或运行 Python，同时提供 `confocal-axon-quantification/` 目录并开放 shell 工具。
3. 确认 harness 可以读取输入数据、写入分析文件并查看 QC 图像；只有聊天能力的模型不能执行正式三维定量。

```text
严格使用 confocal-axon-quantification v1.8.0 prompt pack 分析以下共聚焦数据：
输入文件：
目标通道：
损伤原点（如有）：
距离序列：
最短合格长度（如有）：
输出目录：
```

<a id="english"></a>
## English

This directory provides a general prompt pack with no OpenAI-specific API dependency. `SYSTEM_PROMPT.md` is self-contained for v1.8.0 and expands the `SKILL.md`, references, and script contracts actually present in this tag.

### Files

- `SYSTEM_PROMPT.md`: self-contained v1.8.0 system prompt.
- `references/analysis-protocol.md`
- `references/data-and-formats.md`
- `references/deblending-and-audit.md`
- `references/injury-origin.md`
- `references/latent-continuity.md`
- `references/qc-and-reporting.md`
- `references/robustness-challenge.md`
- `scripts/auto_injury.py`
- `scripts/confocal_io.py`
- `scripts/direction_regression.py`
- `scripts/gap_dropout_benchmark.py`
- `scripts/injury_annotation.py`
- `scripts/latent_track_v2.py`
- `scripts/robustness_eval.py`
- `scripts/streaming_confocal_io.py`
- `scripts/validate_v2_artifacts.py`

### Install and invoke

1. Import or paste `SYSTEM_PROMPT.md` into the DeepSeek harness system prompt or agent instructions.
2. If the harness can read files or run Python, also expose the `confocal-axon-quantification/` directory and a shell tool.
3. Confirm that the harness can read input data, write analysis files, and inspect QC images. A chat-only model cannot execute formal 3D quantification.

```text
Use the confocal-axon-quantification v1.8.0 prompt pack to analyze this confocal dataset:
Input file:
Target channel:
Injury origin (if known):
Distance sequence:
Minimum qualified length (if specified):
Output directory:
```
