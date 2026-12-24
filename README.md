# confocal-axon-quantification

[中文](#chinese) | [English](#english)

Current version / 当前版本：**v1.6.1**

<a id="chinese"></a>
## 中文

`confocal-axon-quantification` 是面向弯曲神经三维共聚焦 Z-stack 的可复用分析 skill。它按物理弧长拉直神经，在三维信号中建立合格结构资格，在精确目标截面上检测并拆分峰/脊线，通过强种子—弱延伸轨迹和候选漏斗完成再生轴突截面交点计数，并输出参数敏感性、可靠性证据和可追溯报告。

本仓库不包含原始显微镜数据，也不绑定某一项目的强度阈值、体素尺寸、最短长度或损伤形态。

### v1.6.1 能力

- **多格式读取与显式校准状态**：支持 LSM/TIFF/OME-TIFF，并提供 LIF、ND2、CZI、OIF/OIB 和通用 BioIO/AICS 适配器；区分 `calibrated`、`partially_calibrated`、`calibration_unverified` 和 `calibration_missing`。
- **三维定量契约**：物理单位、神经中心线、损伤原点、有效支撑、滞回分割、真实长度、目标截面去混合、强/弱轨迹和互斥候选终态。
- **人工损伤标注模式**：检测红线并识别黄色近端/蓝色远端校准点，将标注映射到原始物理坐标并与中心线求交。
- **无人工标记自动模式**：只对原始未标注灰度 MIP 运行，自动建立物理中心线、近端→远端方向、损伤原点和置信度；不要求原文件存在彩色标记。
- **坐标无关自动方向**：先建立无方向中心线，再综合强度、亮区比例、纹理、高密度偏侧性和有效饱和比例等端到端证据；不使用固定左/右/上/下方向，也避免只凭单一亮度下降判断。证据不足时输出 `direction_ambiguous` 并保留双向。
- **坐标等变回归**：验证 90°/180°/270° 旋转、X/Y 镜像、转置、强度缩放和重采样后，逆映射方向与损伤坐标保持一致。
- **质控与报告**：候选漏斗、参数敏感性包络、逐距离可靠性、表观宽度/粗细偏倚审计和机器可读输出字段。

### 适用边界

- 最终定量必须使用具有真实 Z 维度和可验证物理校准的三维体积。
- MIP 只用于几何、方向、损伤定位、发现和展示；最终轴突交点必须在原始三维体积的目标截面或连续截面上确认。
- 计数单位是“合格三维信号支撑的目标截面可分辨交点数”，不等同于二维峰数、三维连通域数或互不接触的独立轴突数。
- 自动方向模型需要项目生物学锚点校准；当方向证据弱、互相冲突或中心线/损伤峰异常时，必须降级或人工复核。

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
    ├── auto_injury.py
    ├── injury_annotation.py
    └── direction_regression.py
```

方法入口见 [SKILL.md](confocal-axon-quantification/SKILL.md)。DeepSeek/通用 harness 的自包含版本见 [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md)。

### 安装

使用 `skill-installer`：

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.6.1
```

或手动克隆：

```bash
git clone --branch v1.6.1 \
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

当前 LIF/ND2/CZI 真实文件回归使用 `readlif 0.6.6`、`nd2 0.12.1` 和 `aicspylibczi 4.0.1`。其它版本应使用已知尺寸样本核对轴顺序、单位、饱和和 scene/series 语义。

### 快速使用

1. 盘点并提取校准体积：

```bash
python confocal-axon-quantification/scripts/confocal_io.py inspect input.lsm \
  --output metadata_manifest.json

python confocal-axon-quantification/scripts/confocal_io.py extract input.czi \
  --series 0 --channel 0 --time 0 \
  --output work/volume.npy
```

2. 对未标注灰度 MIP 自动计算方向和损伤原点：

```bash
python confocal-axon-quantification/scripts/auto_injury.py infer unannotated_mip.npy \
  --voxel-x-um 0.62 --voxel-y-um 0.62 \
  --output work/auto_injury.json \
  --centerline-output work/centerline.csv \
  --profiles-output work/injury_profiles.csv \
  --overlay-output work/auto_injury_overlay.png
```

3. 为校准/评估处理人工红线、黄色近端点和蓝色远端锚点：

```bash
python confocal-axon-quantification/scripts/injury_annotation.py detect annotated.jpeg \
  --source-shape HEIGHT WIDTH \
  --voxel-x-um X --voxel-y-um Y \
  --output work/injury_annotation.json \
  --overlay-output work/injury_overlay.png
```

4. 验证自动方向的坐标无关性：

```bash
python confocal-axon-quantification/scripts/direction_regression.py unannotated_mip.npy \
  --voxel-x-um X --voxel-y-um Y \
  --output work/direction_regression.json
```

### 主要输出

正式分析应保存输入哈希和 reader 版本、分析配置、有效掩膜、三维对象与轨迹、全部目标截面候选、互斥候选漏斗、参数敏感性配置、逐距离计数、可靠性证据、中心线和损伤原点依据、原始/拉直/逐截面 QC 图，以及方法、限制和文件索引摘要。

### DeepSeek 与通用 harness

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) 是 v1.6.1 的自包含 prompt pack。若 harness 支持读取文件或运行 Python，也应同时提供 `references/` 和 `scripts/`。

### 数据与隐私

不要提交未公开的原始或派生显微图像、患者/动物/实验记录标识、本地路径、访问令牌或密码。`.gitignore` 会排除常见原始显微镜扩展名、本地工作目录和 Python 缓存，但提交前仍应人工检查暂存内容。

### 引用与许可证

引用信息见 [CITATION.cff](CITATION.cff)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。本项目采用 [MIT License](LICENSE)。

<a id="english"></a>
## English

`confocal-axon-quantification` is a reusable analysis skill for three-dimensional confocal Z-stacks of curved nerves. It straightens the nerve by physical arc length, establishes 3D signal eligibility, detects and deblends peaks/ridges on exact target sections, tracks strong-seed/weak-extension trajectories, and quantifies regenerating axon crossings with a candidate funnel, sensitivity analysis, reliability evidence, and a traceable report.

The repository contains no raw microscopy data and does not hard-code any project-specific intensity threshold, voxel size, minimum length, or injury morphology.

### Capabilities in v1.6.1

- **Multi-format intake with explicit calibration status** for LSM/TIFF/OME-TIFF plus LIF, ND2, CZI, OIF/OIB, BioIO, and AICS adapters.
- **3D quantitative contract** covering physical units, nerve centerlines, injury origins, valid support, hysteresis segmentation, physical length, target-section deblending, strong/weak tracking, and mutually exclusive terminal candidate states.
- **Manual injury-annotation mode** for detecting a red injury line and optional yellow-proximal/blue-distal calibration dots, mapping them to physical image coordinates, and intersecting the line with a centerline.
- **Marker-free automatic mode** that reads only an unannotated grayscale MIP and estimates the physical centerline, proximal-to-distal direction, injury origin, confidence, and uncertainty.
- **Orientation-invariant automatic direction** based on end-to-end multi-evidence voting: intensity contrast, bright-area fraction, texture contrast, high-density anteriority, and a saturation feature only when its dynamic range is informative. It does not rely on fixed screen directions or a single brightness drop. Weak or conflicting evidence produces `direction_ambiguous` and preserves both directions.
- **Coordinate-equivariance regression** under 90°/180°/270° rotations, X/Y mirrors, transpose, intensity scaling, and physical resampling.
- **QC and reporting** with candidate funnels, parameter-sensitivity envelopes, per-distance reliability, apparent-width/thickness-bias audits, and machine-readable schemas.

### Scope and limitations

- Final quantification requires a true 3D volume with validated physical calibration.
- MIPs are used only for geometry, direction, injury localization, discovery, and visualization. Final crossings must be confirmed in the original 3D volume.
- The counted object is a resolvable target-section crossing supported by a qualified 3D signal. It is not equivalent to a 2D peak count, a 3D connected-component count, or the number of mutually non-touching axons.
- Automatic direction requires project-level biological calibration. Weak, conflicting, boundary-dominated, or anatomically abnormal cases must be downgraded or reviewed manually.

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
    ├── auto_injury.py
    ├── injury_annotation.py
    └── direction_regression.py
```

Start with [SKILL.md](confocal-axon-quantification/SKILL.md). A self-contained DeepSeek/general-harness prompt is available at [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md).

### Installation

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.6.1
```

Or clone and copy manually:

```bash
git clone --branch v1.6.1 \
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

The current LIF/ND2/CZI regression was validated with `readlif 0.6.6`, `nd2 0.12.1`, and `aicspylibczi 4.0.1`. Other versions should be validated with known-size samples for axis order, units, saturation, and scene/series semantics.

### Quick start

Inspect and extract a calibrated volume:

```bash
python confocal-axon-quantification/scripts/confocal_io.py inspect input.lsm \
  --output metadata_manifest.json

python confocal-axon-quantification/scripts/confocal_io.py extract input.czi \
  --series 0 --channel 0 --time 0 \
  --output work/volume.npy
```

Estimate direction and injury origin from an unannotated grayscale MIP:

```bash
python confocal-axon-quantification/scripts/auto_injury.py infer unannotated_mip.npy \
  --voxel-x-um 0.62 --voxel-y-um 0.62 \
  --output work/auto_injury.json \
  --centerline-output work/centerline.csv \
  --profiles-output work/injury_profiles.csv \
  --overlay-output work/auto_injury_overlay.png
```

Process manual calibration annotations:

```bash
python confocal-axon-quantification/scripts/injury_annotation.py detect annotated.jpeg \
  --source-shape HEIGHT WIDTH \
  --voxel-x-um X --voxel-y-um Y \
  --output work/injury_annotation.json \
  --overlay-output work/injury_overlay.png
```

Run the coordinate-invariance regression:

```bash
python confocal-axon-quantification/scripts/direction_regression.py unannotated_mip.npy \
  --voxel-x-um X --voxel-y-um Y \
  --output work/direction_regression.json
```

### Main deliverables

Formal analyses should preserve input hashes and reader versions, the analysis configuration, valid masks, 3D components and tracks, all target-section candidates, the mutually exclusive candidate funnel, every sensitivity configuration, per-distance counts, reliability evidence, centerline and injury-origin evidence, original/straightened/section QC images, and a summary of methods, limitations, and file index.

### DeepSeek and general harnesses

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) is the self-contained v1.6.1 prompt pack. When the harness can read files or run Python, also provide the `references/` and `scripts/` directories.

### Data and privacy

Do not commit unpublished raw or derived microscopy images, patient/animal/experiment identifiers, local paths, access tokens, or passwords. The `.gitignore` excludes common raw microscopy extensions, local work directories, and Python caches, but staged content should still be reviewed manually.

### Citation and license

See [CITATION.cff](CITATION.cff) for citation metadata and [CHANGELOG.md](CHANGELOG.md) for release history. This repository is released under the [MIT License](LICENSE).
