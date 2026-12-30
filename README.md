# confocal-axon-quantification

[中文](#chinese) | [English](#english)

Current version / 当前版本：**v1.4.0**

### 发布版本 / Releases

| Version | Focus | Release |
|---|---|---|
| **v1.4.0** | Calibrated intake, 1.4 reader compatibility, terminal-status funnel, reliability policy | [v1.4.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.4.0) |
| v1.3.0 | Multi-format confocal readers | [v1.3.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.3.0) |

<a id="chinese"></a>
## 中文

本仓库提供面向弯曲神经三维共聚焦 Z-stack 的可复用分析 skill。它按物理弧长拉直神经，在合格三维信号中确认目标截面交点，并输出质量控制和可追溯结果。仓库不包含原始显微镜数据。

### v1.4.0 能力

- **可信校准与 series 盘点**：`scripts/confocal_io.py inspect/extract` 输出显式 `calibration_status`、输入哈希、reader 版本、轴/通道语义与 `quantification_ready`。
- **三维定量契约**：物理单位、有效支撑、滞回分割、真实长度、目标截面去混叠、强/弱轨迹和互斥 `terminal_status`。
- **可靠性政策**：预注册支撑、饱和、边界、模糊和参数包络门槛，保留缺失为 `null/NA`，不写成 0。
- **阈值分层**：三维分割 `T_low/T_high` 与目标峰追踪 `T_weak/T_strong` 分开定义。
- **1.4.1 reader 兼容修复**：CZI/LIF/ND2 的轴、单位、series 与体积校准处理纳入本 1.4 发布线。

### 仓库结构

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   └── qc-and-reporting.md
└── scripts/
    └── confocal_io.py
```

### DeepSeek 兼容

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) 是同步到 v1.4.0 的自包含 prompt pack，不依赖 OpenAI 专有 API。支持 system prompt 的 DeepSeek 模型可直接导入；具备 shell/Python 工具的 harness 可同时加载 `confocal-axon-quantification/`。安装说明见 [deepseek/README.md](deepseek/README.md)。

### 安装

```bash
git clone --branch v1.4.0 \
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

### Capabilities in v1.4.0

- **Explicit calibration and series intake:** `scripts/confocal_io.py inspect/extract` reports `calibration_status`, input hashes, reader version, axis/channel semantics, and `quantification_ready`.
- **3D quantitative contract:** physical units, valid support, hysteresis segmentation, physical length, target-section deblending, strong/weak tracks, and mutually exclusive `terminal_status`.
- **Reliability policy:** pre-registered support, saturation, boundary, ambiguity, and envelope gates; missing support remains `null/NA`, never zero.
- **Threshold separation:** 3D segmentation `T_low/T_high` is defined separately from target-peak tracking `T_weak/T_strong`.
- **1.4.1 reader compatibility:** CZI/LIF/ND2 axis, unit, series, and volume-calibration handling is included in the 1.4 release line.

### Repository layout

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   └── qc-and-reporting.md
└── scripts/
    └── confocal_io.py
```

### DeepSeek compatibility

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) is a self-contained prompt pack synchronized to v1.4.0 and has no OpenAI-specific API dependency. DeepSeek models with a system-prompt interface can import it directly; harnesses with shell/Python tools can also load `confocal-axon-quantification/`. See [deepseek/README.md](deepseek/README.md).

### Installation

```bash
git clone --branch v1.4.0 \
  https://github.com/lionamms/confocal-axon-quantification.git
cp -R confocal-axon-quantification/confocal-axon-quantification \
  "$HOME/.codex/skills/confocal-axon-quantification"
```

Core dependencies are `numpy pillow scipy tifffile`; install `readlif`, `nd2`, `aicspylibczi`, and `oiffile` as needed for vendor formats.

### Citation and license

See [CITATION.cff](CITATION.cff) and [CHANGELOG.md](CHANGELOG.md). This repository is released under the [MIT License](LICENSE).
