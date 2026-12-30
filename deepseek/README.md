# DeepSeek / 通用 harness 安装说明（v1.9.0）

[English](#english) | [中文](#chinese)

<a id="chinese"></a>
## 中文

本目录提供不依赖 OpenAI 专有 API 或 Codex `skill-installer` 的通用 prompt pack。`SYSTEM_PROMPT.md` 自包含 v1.9.0 的 `SKILL.md`、参考文件和脚本契约，可供支持 system prompt、项目知识文件或自定义 Agent 的 DeepSeek harness 使用。

### 文件

- `SYSTEM_PROMPT.md`：v1.9.0 自包含系统提示。
- `../confocal-axon-quantification/SKILL.md`、`references/` 和 `scripts/`：权威技能与可执行工具。

### 安装与调用

1. 在 DeepSeek harness 中导入或粘贴 `SYSTEM_PROMPT.md` 到系统提示/Agent 指令。
2. 若 harness 允许读取文件或运行 Python，同时提供整个 `confocal-axon-quantification/` 目录并开放 shell 工具。
3. 确认 harness 可以读取输入数据、写入分析文件并查看 QC 图像；只有聊天能力的模型不能执行正式三维定量。

```text
严格使用 confocal-axon-quantification v1.9.0 prompt pack 分析以下共聚焦数据：
输入文件：
目标通道：
损伤原点（如有）：
距离序列：
最短合格长度（如有）：
输出目录：
```

`0 µm` 是否参与正式计数必须由用户或配置明确；v1.9.0 规则允许因饱和/拥挤将其标记为仅定位/质控。
如需 v1.8.0 的旧规则，请切换到 `v1.8.0` 标签；该目录包含同步的 prompt pack。

<a id="english"></a>
## English

This directory provides a general prompt pack with no OpenAI-specific API dependency. `SYSTEM_PROMPT.md` is self-contained for v1.9.0: it expands `SKILL.md`, all reference documents, and script contracts for DeepSeek harnesses that support a system prompt, project knowledge files, or a custom agent.

### Files

- `SYSTEM_PROMPT.md`: self-contained v1.9.0 system prompt.
- `../confocal-axon-quantification/SKILL.md`, `references/`, and `scripts/`: authoritative skill and executable tools.

### Install and invoke

1. Import or paste `SYSTEM_PROMPT.md` into the DeepSeek harness system prompt or agent instructions.
2. If the harness can read files or run Python, also expose the full `confocal-axon-quantification/` directory and a shell tool.
3. Confirm that the harness can read input data, write analysis artifacts, and inspect QC images. A chat-only model cannot execute formal 3D quantification.

```text
Use the confocal-axon-quantification v1.9.0 prompt pack to analyze this confocal dataset:
Input file:
Target channel:
Injury origin (if known):
Distance sequence:
Minimum qualified length (if specified):
Output directory:
```

The counting role of `0 µm` must be explicit. Under v1.9.0, it may be marked localization/QC-only when saturation or crowding makes it unsuitable for counting.
Need the earlier v1.8.0 prompt? Check out tag `v1.8.0`; that tree contains its synchronized pack.

