# confocal-axon-quantification

[中文](#chinese) | [English](#english)

Current version / 当前版本：**v1.8.0**

### 发布版本 / Releases

| Version | Focus | Release |
|---|---|---|
| v1.9.0 | Injury-origin counting policy, embedded report figures, latent continuity, faithful streaming | [v1.9.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.9.0) |
| **v1.8.0** | Faithful streaming, latent continuity, dropout benchmark, and v2 validation | [v1.8.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.8.0) |
| v1.7.1 | Robustness challenge, exact-section tissue evidence, geometry provenance, and curve-level reliability | [v1.7.1](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.7.1) |
| v1.6.1 | Marker-free automatic direction/injury localization and coordinate-equivariance regression | [v1.6.1](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.6.1) |
| v1.5.0 | Manual injury annotation, direction anchoring, and bounded refinement | [v1.5.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.5.0) |
| v1.4.0 | Explicit calibration, terminal-status funnel, reliability policy, and reader compatibility | [v1.4.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.4.0) |
| v1.3.0 | Multi-format confocal reader and calibrated ZYX extraction | [v1.3.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.3.0) |
| v1.2.0 | Target-section deblending, strong/weak tracking, and candidate funnel | [v1.2.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.2.0) |
| v1.1.0 | DeepSeek/general-harness prompt pack | [v1.1.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.1.0) |
| v1.0.1 | Public metadata, license, citation, and data-safety cleanup | [v1.0.1](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.0.1) |
| v1.0.0 | Initial 3D quantification workflow, sensitivity, QC, and traceable reporting | [v1.0.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.0.0) |

<a id="chinese"></a>
## 中文

`confocal-axon-quantification` 是面向弯曲神经三维共聚焦 Z-stack 的可复用分析 skill。它按物理弧长拉直神经，在三维信号中确认目标截面交点，并输出质控、可靠性和可追溯报告。本仓库不包含原始显微镜数据，也不绑定某一项目的强度阈值、体素尺寸、最短长度或损伤形态。

### v1.8.0 能力

- 新增 `scripts/streaming_confocal_io.py`，逐 Z/逐 tile 保持输入 dtype，并记录每层范围、形状与流式哈希。
- 增加 observed segment、推断桥接、桥接模糊和低覆盖候选分离，以及 gap 模型可识别性要求。
- 新增 `gap_dropout_benchmark.py`、`latent_track_v2.py` 和 `validate_v2_artifacts.py`。

### 适用边界

- 最终定量必须使用具有真实 Z 维度和可验证物理校准的三维体积。
- MIP 只用于几何、发现和展示；最终交点必须在原始三维体积的目标截面或连续截面上确认。
- 计数对象是合格三维信号支撑的目标截面可分辨交点，不等同于连通域数、二维峰数或互不接触的独立轴突数。
- 所有阈值、长度、过滤和 QC 政策必须按当前数据和项目问题标定，不继承其它样本常数。

### 仓库结构

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   ├── injury-origin.md
│   ├── latent-continuity.md
│   ├── qc-and-reporting.md
│   └── robustness-challenge.md
├── scripts/
│   ├── auto_injury.py
│   ├── confocal_io.py
│   ├── direction_regression.py
│   ├── gap_dropout_benchmark.py
│   ├── injury_annotation.py
│   ├── latent_track_v2.py
│   ├── robustness_eval.py
│   ├── streaming_confocal_io.py
│   └── validate_v2_artifacts.py
deepseek/
├── README.md
└── SYSTEM_PROMPT.md
```

方法入口见 [SKILL.md](confocal-axon-quantification/SKILL.md)。DeepSeek/通用 harness 的自包含 prompt pack 见 [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md)，安装说明见 [deepseek/README.md](deepseek/README.md)。

### 安装

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.8.0
```

或手动克隆：

```bash
git clone --branch v1.8.0 \
  https://github.com/lionamms/confocal-axon-quantification.git
cp -R confocal-axon-quantification/confocal-axon-quantification \
  "$HOME/.codex/skills/confocal-axon-quantification"
```

### Python 依赖

基础依赖：

```bash
pip install numpy pillow scipy tifffile
```

可选厂商 reader：

```bash
pip install nd2 readlif aicspylibczi oiffile
```


### 快速使用

1. 盘点并提取校准体积：

```bash
python confocal-axon-quantification/scripts/confocal_io.py inspect input.lsm \
  --output metadata_manifest.json
```

2. 处理人工损伤标注：

```bash
python confocal-axon-quantification/scripts/injury_annotation.py detect annotated.jpeg \
  --source-shape HEIGHT WIDTH --voxel-x-um X --voxel-y-um Y \
  --output work/injury_annotation.json
```

3. 从无标注灰度 MIP 估计方向和损伤原点：

```bash
python confocal-axon-quantification/scripts/auto_injury.py infer unannotated_mip.npy \
  --voxel-x-um X --voxel-y-um Y --output work/auto_injury.json
```

完整流程、阈值和输出契约以 [SKILL.md](confocal-axon-quantification/SKILL.md) 及实际 `references/`、`scripts/` 为准。

### 主要输出

正式分析应保存输入哈希、reader 版本、分析配置、有效掩膜、中心线和损伤原点依据、三维对象与轨迹、精确截面候选及互斥漏斗、参数敏感性、可靠性、质控图和可追溯摘要。版本特有的输出见能力列表及参考文件。

### DeepSeek 与通用 harness

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) 已同步到 v1.8.0，展开该版本实际包含的 `SKILL.md`、参考文件和脚本契约，不依赖 OpenAI 专有 API。支持 system prompt 的 DeepSeek 模型可导入该文件；能执行 shell/Python 的 harness 还可同时提供 `confocal-axon-quantification/` 目录。

### 数据与隐私

不要提交未公开的原始或派生显微图像、患者/动物/实验标识、本地路径、访问令牌或密码。提交前应人工检查暂存内容。

### 引用与许可证

引用信息见 [CITATION.cff](CITATION.cff)，版本历史见 [CHANGELOG.md](CHANGELOG.md)。本项目采用 [MIT License](LICENSE)。

<a id="english"></a>
## English

`confocal-axon-quantification` is a reusable analysis skill for 3D confocal Z-stacks of curved nerves. It straightens the nerve by physical arc length, confirms target-section crossings within 3D signal, and produces QC, reliability evidence, and a traceable report. The repository contains no raw microscopy data and does not hard-code project-specific intensity thresholds, voxel sizes, minimum lengths, or injury morphology.

### Capabilities in v1.8.0

- Adds `scripts/streaming_confocal_io.py`, preserving input dtype plane/tile-wise and recording per-layer ranges, shapes, and streamed hashes.
- Separates observed segments, inferred bridges, ambiguous bridges, and low-coverage candidates, with explicit gap-model identifiability requirements.
- Adds `gap_dropout_benchmark.py`, `latent_track_v2.py`, and `validate_v2_artifacts.py`.

### Scope and limitations

- Final quantification requires a true 3D volume with validated physical calibration.
- MIPs are used only for geometry, discovery, and visualization; final crossings must be confirmed in the original 3D volume.
- The counted object is a resolvable target-section crossing supported by qualified 3D signal, not a connected-component count, 2D peak count, or number of mutually non-touching axons.
- All thresholds, lengths, filters, and QC policies must be calibrated to the current data and project; no sample-specific constants are inherited.

### Repository layout

```text
confocal-axon-quantification/
├── SKILL.md
├── references/
│   ├── analysis-protocol.md
│   ├── data-and-formats.md
│   ├── deblending-and-audit.md
│   ├── injury-origin.md
│   ├── latent-continuity.md
│   ├── qc-and-reporting.md
│   └── robustness-challenge.md
├── scripts/
│   ├── auto_injury.py
│   ├── confocal_io.py
│   ├── direction_regression.py
│   ├── gap_dropout_benchmark.py
│   ├── injury_annotation.py
│   ├── latent_track_v2.py
│   ├── robustness_eval.py
│   ├── streaming_confocal_io.py
│   └── validate_v2_artifacts.py
deepseek/
├── README.md
└── SYSTEM_PROMPT.md
```

Start with [SKILL.md](confocal-axon-quantification/SKILL.md). A synchronized self-contained v1.8.0 prompt pack is available at [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md), with installation notes in [deepseek/README.md](deepseek/README.md).

### Installation

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.8.0
```

Or clone and copy manually:

```bash
git clone --branch v1.8.0 \
  https://github.com/lionamms/confocal-axon-quantification.git
cp -R confocal-axon-quantification/confocal-axon-quantification \
  "$HOME/.codex/skills/confocal-axon-quantification"
```

### Python dependencies

Core dependencies:

```bash
pip install numpy pillow scipy tifffile
```

Optional vendor readers:

```bash
pip install nd2 readlif aicspylibczi oiffile
```


### Quick start

1. Inspect and extract a calibrated volume:

```bash
python confocal-axon-quantification/scripts/confocal_io.py inspect input.lsm \
  --output metadata_manifest.json
```

2. Process manual calibration annotations:

```bash
python confocal-axon-quantification/scripts/injury_annotation.py detect annotated.jpeg \
  --source-shape HEIGHT WIDTH --voxel-x-um X --voxel-y-um Y \
  --output work/injury_annotation.json
```

3. Estimate direction and injury origin from an unannotated grayscale MIP:

```bash
python confocal-axon-quantification/scripts/auto_injury.py infer unannotated_mip.npy \
  --voxel-x-um X --voxel-y-um Y --output work/auto_injury.json
```

The authoritative workflow, thresholds, and output contracts remain [SKILL.md](confocal-axon-quantification/SKILL.md) plus the actual `references/` and `scripts/` in this tag.

### Main deliverables

Formal analyses should preserve input hashes, reader versions, the analysis configuration, valid masks, centerline and injury-origin evidence, 3D components and tracks, exact-section candidates and the mutually exclusive funnel, sensitivity results, reliability evidence, QC images, and a traceable summary. Version-specific artifacts are listed in the capabilities section and references.

### DeepSeek and general harnesses

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) is synchronized to v1.8.0 and expands the `SKILL.md`, references, and script contracts actually present in this tag without OpenAI-specific APIs. DeepSeek models with a system-prompt interface can import it directly; harnesses with shell/Python tools should also expose the `confocal-axon-quantification/` directory.

### Data and privacy

Do not commit unpublished raw or derived microscopy images, patient/animal/experiment identifiers, local paths, access tokens, or passwords. Staged content should still be reviewed manually.

### Citation and license

See [CITATION.cff](CITATION.cff) and [CHANGELOG.md](CHANGELOG.md). This repository is released under the [MIT License](LICENSE).
