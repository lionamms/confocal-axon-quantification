# confocal-axon-quantification

[中文](#chinese) | [English](#english)

Current version / 当前版本：**v1.5.0**

### 发布版本 / Releases

| Version | Focus | Release |
|---|---|---|
| **v1.5.0** | Manual red-line injury annotation, proximal/distal anchors, bounded gradient refinement | [v1.5.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.5.0) |
| v1.4.0 | Calibrated intake, reader compatibility, terminal-status funnel, reliability policy | [v1.4.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.4.0) |
| v1.3.0 | Multi-format confocal readers | [v1.3.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.3.0) |

<a id="chinese"></a>
## 中文

本仓库提供面向弯曲神经三维共聚焦 Z-stack 的可复用分析 skill。它按物理弧长拉直神经，在合格三维信号中确认目标截面交点，并输出质量控制和可追溯结果。仓库不包含原始显微镜数据。

### v1.5.0 能力

- 继承 v1.4 的可信校准、互斥候选终态、可靠性政策和 `T_low/T_high` 与 `T_weak/T_strong` 分层。
- **人工损伤标注模式**：`scripts/injury_annotation.py detect` 检测红线、映射到物理 XY、检测黄色近端/蓝色远端校准点，并用 `intersect` 与中心线求交。
- **方向锚定与不确定度**：红线只提供几何位置；缺少近端方向锚点时保留 `unoriented_pending_confirmed_proximal_side`。
- **受约束梯度精化**：仅在人工标注不确定度覆盖的狭窄弧长区间内寻找显著负向梯度，不因全局更强峰而覆盖人工标注。
- 本版本不包含 v1.6 的无标记自动 MIP 方向/损伤定位。

### 仓库结构

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   ├── injury-origin.md
│   └── qc-and-reporting.md
└── scripts/
    ├── confocal_io.py
    └── injury_annotation.py
```

### DeepSeek 兼容

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) 是同步到 v1.5.0 的自包含 prompt pack，不依赖 OpenAI 专有 API。支持 system prompt 的 DeepSeek 模型可直接导入；具备 shell/Python 工具的 harness 可同时加载 `confocal-axon-quantification/`。安装说明见 [deepseek/README.md](deepseek/README.md)。

### 安装

```bash
git clone --branch v1.5.0 \
  https://github.com/lionamms/confocal-axon-quantification.git
cp -R confocal-axon-quantification/confocal-axon-quantification \
  "$HOME/.codex/skills/confocal-axon-quantification"
```

基础依赖为 `numpy pillow scipy tifffile`；厂商格式按需安装 `readlif`、`nd2`、`aicspylibczi`、`oiffile`。

### 引用与许可证

引用信息见 [CITATION.cff](CITATION.cff)，历史记录见 [CHANGELOG.md](CHANGELOG.md)。本项目采用 [MIT License](LICENSE)。

<a id="english"></a>
## English

This repository provides a reusable analysis skill for 3D confocal Z-stacks of curved nerves. It straightens the nerve by physical arc length, confirms target-section crossings within qualified 3D signal, and produces QC and traceable outputs. The repository contains no raw microscopy data.

### Capabilities in v1.5.0

- Inherits v1.4 calibrated intake, mutually exclusive terminal-status funnel, reliability policy, and separation of `T_low/T_high` from `T_weak/T_strong`.
- **Manual injury annotation mode:** `scripts/injury_annotation.py detect` finds the red line, maps it to physical XY, detects yellow-proximal/blue-distal anchors, and `intersect` computes the physical centerline crossing.
- **Direction anchoring and uncertainty:** the red line is geometry only; without a proximal-side anchor, status remains `unoriented_pending_confirmed_proximal_side`.
- **Bounded gradient refinement:** a significant negative gradient is searched only inside the declared annotation-uncertainty interval and never overrides the annotation with a stronger global peak.
- This version does not include the v1.6 marker-free automatic MIP direction/injury workflow.

### Repository layout

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   ├── injury-origin.md
│   └── qc-and-reporting.md
└── scripts/
    ├── confocal_io.py
    └── injury_annotation.py
```

### DeepSeek compatibility

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) is a self-contained prompt pack synchronized to v1.5.0 and has no OpenAI-specific API dependency. DeepSeek models with a system-prompt interface can import it directly; harnesses with shell/Python tools can also load `confocal-axon-quantification/`. See [deepseek/README.md](deepseek/README.md).

### Installation

```bash
git clone --branch v1.5.0 \
  https://github.com/lionamms/confocal-axon-quantification.git
cp -R confocal-axon-quantification/confocal-axon-quantification \
  "$HOME/.codex/skills/confocal-axon-quantification"
```

Core dependencies are `numpy pillow scipy tifffile`; install `readlif`, `nd2`, `aicspylibczi`, and `oiffile` as needed for vendor formats.

### Citation and license

See [CITATION.cff](CITATION.cff) and [CHANGELOG.md](CHANGELOG.md). This repository is released under the [MIT License](LICENSE).
