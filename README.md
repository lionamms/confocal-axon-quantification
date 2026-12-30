# confocal-axon-quantification

[中文](#chinese) | [English](#english)

Current version / 当前版本：**v1.9.0**


### 发布版本 / Releases

| Version | Focus | Release |
|---|---|---|
| **v1.9.0** | Injury-origin localization-only option, embedded-report figure contract, figure manifest | [v1.9.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.9.0) |
| v1.8.0 | Streaming CZI/large-volume audit, latent continuity, dropout benchmark, v2 validation | [v1.8.0](https://github.com/lionamms/confocal-axon-quantification/releases/tag/v1.8.0) |


<a id="chinese"></a>
## 中文

`confocal-axon-quantification` 是面向弯曲神经三维共聚焦 Z-stack 的可复用分析 skill。它按物理弧长拉直神经，在三维信号中建立合格结构资格，在精确目标截面上检测并拆分峰/脊线，通过强种子—弱延伸轨迹和候选漏斗完成再生轴突截面交点计数，并输出参数敏感性、可靠性证据和可追溯报告。

本仓库不包含原始显微镜数据，也不绑定某一项目的强度阈值、体素尺寸、最短长度或损伤形态。

### v1.9.0 能力与更新重点

- **多格式读取与显式校准状态**：支持 LSM/TIFF/OME-TIFF，并提供 LIF、ND2、CZI、OIF/OIB 和通用 BioIO/AICS 适配器；区分 `calibrated`、`partially_calibrated`、`calibration_unverified` 和 `calibration_missing`。
- **三维定量契约**：物理单位、神经中心线、损伤原点、有效支撑、滞回分割、真实长度、目标截面去混合、强/弱轨迹和互斥候选终态。
- **人工损伤标注模式**：检测红线并识别黄色近端/蓝色远端校准点，将标注映射到原始物理坐标并与中心线求交。
- **无人工标记自动模式**：只对原始未标注灰度 MIP 运行，自动建立物理中心线、近端→远端方向、损伤原点和置信度；不要求原文件存在彩色标记。
- **坐标无关自动方向**：先建立无方向中心线，再综合强度、亮区比例、纹理、高密度偏侧性和有效饱和比例等端到端证据；不使用固定左/右/上/下方向，也避免只凭单一亮度下降判断。证据不足时输出 `direction_ambiguous` 并保留双向。
- **坐标等变回归**：验证 90°/180°/270° 旋转、X/Y 镜像、转置、强度缩放和重采样后，逆映射方向与损伤坐标保持一致。
- **质控与报告**：候选漏斗、参数敏感性包络、逐距离可靠性、表观宽度/粗细偏倚审计和机器可读输出字段。
- **精确截面组织证据**：候选必须在精确目标 `s_i` 的截面组织轮廓内确认；禁止用沿 `s` 大尺度平滑的 MIP 组织带替代截面证据，并报告边界接触和掩膜外泄漏。
- **几何分辨率分层**：分别记录中心线/损伤定位网格与最终三维检测网格；粗几何 MIP 必须报告降采样倍率、物理间距、不确定度和局部精化状态。
- **曲线级可靠性**：除逐距离 `reliable|approximate|unreliable` 外，增加 `curve_status`，避免由单个零计数或窄包络截面推断整条曲线精确。
- **跨设备鲁棒性挑战集**：通过 `scripts/robustness_eval.py` 检查各数据内部相对弧长趋势、漏斗可加性、去混合参数方向性、强种子约束、可靠性和曲线级可用性；挑战通过不等同于绝对计数准确度验证。
- **大体积与 series 语义**：区分 raw、deconvolved、merged、tile、thumbnail、macro 和重复处理副本，支持按 Z 平面或 tile 流式读取并记录降采样来源。
- **荧光可比性**：没有经验证的跨样本归一化时，不直接比较原始强度或绝对计数。拍摄日期不是通用必填项；仅多时间点、同一视野复扫或光漂白实验记录时间/曝光历史。

- **保真流式接口**：`scripts/streaming_confocal_io.py` 逐 Z/逐 tile 保持输入 dtype，记录每层 min/max/shape、覆盖范围与流式输出哈希；默认阻止把 `uint16` 降位为 `uint8`。
- **潜在连续性与直接/推断分离**：先保存无桥接 `observed_segment`，再在可识别条件下建立潜在路径；直接观察、推断桥接、桥接模糊和低覆盖候选分开报告，经验 gap 模型不可识别时不得制造通用最大空隙。
- **v2 基准与验证工具**：新增 `scripts/gap_dropout_benchmark.py`、`scripts/latent_track_v2.py` 和 `scripts/validate_v2_artifacts.py`，用于合成 dropout、推断轨迹和漏斗守恒/阴性对照审计。
- **损伤原点计数角色**：`0 µm` 可明确标记为 `counted_direct`、`excluded_localization_only` 或 `not_assessable`。因饱和/拥挤仅用于定位时仍定义 `s_injury`，但从正式计数、漏斗、包络、求和、曲线和图表中一致剔除，不写成计数 0。
- **可嵌入最终报告的质控图**：`analysis_summary.md` 必须直接内嵌概览、几何/损伤原点、校准截面、计数与包络、候选漏斗、敏感性热图和逐截面 QC；图与最终表同口径，并保留独立图像和 `figure_manifest.csv/.json`。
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
│   ├── latent-continuity.md
│   ├── qc-and-reporting.md
│   └── robustness-challenge.md
└── scripts/
    ├── confocal_io.py
    ├── streaming_confocal_io.py
    ├── auto_injury.py
    ├── injury_annotation.py
    ├── direction_regression.py
    ├── gap_dropout_benchmark.py
    ├── latent_track_v2.py
    ├── robustness_eval.py
    └── validate_v2_artifacts.py
```

方法入口见 [SKILL.md](confocal-axon-quantification/SKILL.md)。DeepSeek/通用 harness 的 v1.9.0 自包含同步 prompt pack 见 [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md)，安装与兼容说明见 [deepseek/README.md](deepseek/README.md)；需要复现旧行为时请切换到 `v1.8.0` 标签，其目录内含对应的 v1.8.0 prompt pack。

### 安装

使用 `skill-installer`：

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.9.0
```

或手动克隆：

```bash
git clone --branch v1.9.0 \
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

5. 若使用多设备数据作鲁棒性挑战集，检查趋势、漏斗、去混合方向性、强种子约束和可靠性/包络一致性：

```bash
python confocal-axon-quantification/scripts/robustness_eval.py \
  --results-dir results \
  --output-prefix results/robustness_evaluation \
  --min-trend-pass-fraction 0.8 \
  --min-directional-pass-fraction 0.8 \
  --min-curve-reliable-fraction 0.6
```

### 主要输出

正式分析应保存输入哈希和 reader 版本、流式 dtype/哈希审计、分析配置、有效掩膜、三维对象与轨迹、精确截面组织证据、全部目标截面候选、互斥候选漏斗、参数敏感性配置、逐距离与曲线级可靠性、中心线和损伤原点依据、几何分辨率来源、原始/拉直/逐截面 QC 图，以及内嵌关键过程图和同一计数口径的 `analysis_summary.md`。挑战集分析另保存 `robustness_evaluation.csv/.json/.md`；若使用潜在连续性层，还须分开保存 observed、inferred、ambiguous 和低覆盖结果及 gap 模型可识别性证据。

### DeepSeek 与通用 harness

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) 已同步到 v1.9.0，展开主 skill、全部参考文件和脚本契约，不依赖 OpenAI 专有 API。支持 system prompt 的 DeepSeek 对话模型可直接导入该文件；能执行 shell/Python 的 DeepSeek harness 还可同时提供 `confocal-axon-quantification/references/` 与 `scripts/`。权威说明仍以 skill 目录为准。v1.9.0 重点要求 `0 µm` 计数角色全链路一致，并要求报告内嵌关键过程图；DeepSeek 输出的报告需同时给出独立图像路径和 figure manifest，避免仅引用文件而不展示证据。

### 数据与隐私

不要提交未公开的原始或派生显微图像、患者/动物/实验记录标识、本地路径、访问令牌或密码。`.gitignore` 会排除常见原始显微镜扩展名、本地工作目录和 Python 缓存，但提交前仍应人工检查暂存内容。

### 引用与许可证

引用信息见 [CITATION.cff](CITATION.cff)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。本项目采用 [MIT License](LICENSE)。

<a id="english"></a>
## English

`confocal-axon-quantification` is a reusable analysis skill for three-dimensional confocal Z-stacks of curved nerves. It straightens the nerve by physical arc length, establishes 3D signal eligibility, detects and deblends peaks/ridges on exact target sections, tracks strong-seed/weak-extension trajectories, and quantifies regenerating axon crossings with a candidate funnel, sensitivity analysis, reliability evidence, and a traceable report.

The repository contains no raw microscopy data and does not hard-code any project-specific intensity threshold, voxel size, minimum length, or injury morphology.

### Capabilities and release focus in v1.9.0

- **Multi-format intake with explicit calibration status** for LSM/TIFF/OME-TIFF plus LIF, ND2, CZI, OIF/OIB, BioIO, and AICS adapters.
- **3D quantitative contract** covering physical units, nerve centerlines, injury origins, valid support, hysteresis segmentation, physical length, target-section deblending, strong/weak tracking, and mutually exclusive terminal candidate states.
- **Manual injury-annotation mode** for detecting a red injury line and optional yellow-proximal/blue-distal calibration dots, mapping them to physical image coordinates, and intersecting the line with a centerline.
- **Marker-free automatic mode** that reads only an unannotated grayscale MIP and estimates the physical centerline, proximal-to-distal direction, injury origin, confidence, and uncertainty.
- **Orientation-invariant automatic direction** based on end-to-end multi-evidence voting: intensity contrast, bright-area fraction, texture contrast, high-density anteriority, and a saturation feature only when its dynamic range is informative. It does not rely on fixed screen directions or a single brightness drop. Weak or conflicting evidence produces `direction_ambiguous` and preserves both directions.
- **Coordinate-equivariance regression** under 90°/180°/270° rotations, X/Y mirrors, transpose, intensity scaling, and physical resampling.
- **QC and reporting** with candidate funnels, parameter-sensitivity envelopes, per-distance reliability, apparent-width/thickness-bias audits, and machine-readable schemas.
- **Exact-section tissue evidence:** every candidate must be confirmed within the tissue contour of the exact target `s_i` section. An `s`-smoothed MIP band cannot replace section-level tissue evidence; boundary contact and out-of-tissue leakage are reported.
- **Geometry provenance:** the centerline/injury-localization grid is recorded separately from the final 3D detection grid. Downsampled geometry MIPs record magnification, physical spacing, uncertainty, and local-refinement status.
- **Curve-level reliability:** in addition to per-distance `reliable|approximate|unreliable`, `curve_status` prevents a single zero-count or narrow-envelope section from making an entire curve look precise.
- **Cross-device robustness challenges:** `scripts/robustness_eval.py` checks within-dataset relative arc-length trends, funnel additivity, directional response to deblending parameters, strong-seed constraints, reliability behavior, and curve usability. Challenge success is not absolute-count accuracy validation.
- **Large-volume and series semantics:** raw, deconvolved, merged, tile, thumbnail, macro, and duplicate-processed series are distinguished. Large files can be read plane-by-plane or tile-by-tile with explicit streaming and downsampling provenance.
- **Fluorescence comparability:** raw intensity and absolute counts are not compared across samples without validated normalization. Acquisition date is not a general required field; time/exposure history is recorded only for time series, repeated scans of the same field, or explicit photobleaching studies.

- **Faithful streaming interface:** `scripts/streaming_confocal_io.py` preserves input dtype plane-by-plane or tile-by-tile and records per-layer min/max/shape, coverage, and streamed output hashes. It prevents implicit `uint16` to `uint8` downcasting.
- **Latent continuity with direct/inferred separation:** unbonded `observed_segment` records are saved first. Potential paths are added only when the gap model is identifiable; observed direct crossings, inferred bridged crossings, ambiguous bridges, and low-coverage candidates are reported separately. A non-identifiable empirical gap model must not create a universal maximum gap.
- **v2 benchmarks and validators:** `scripts/gap_dropout_benchmark.py`, `scripts/latent_track_v2.py`, and `scripts/validate_v2_artifacts.py` cover synthetic dropout, inferred-track generation, funnel conservation, and negative-control checks.
- **Injury-origin counting role:** `0 µm` is explicitly classified as `counted_direct`, `excluded_localization_only`, or `not_assessable`. When saturation/crowding makes it localization-only, it still defines `s_injury` but is consistently excluded from formal counts, funnels, envelopes, sums, curves, and figures; it is not recorded as count zero.
- **Embedded report QC figures:** `analysis_summary.md` must directly embed the overview, geometry/injury origin, calibrated sections, counts and envelope, candidate funnel, sensitivity heatmap, and per-section QC. Figures use the same counting policy as final tables, with standalone images and `figure_manifest.csv/.json` retained.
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
│   ├── latent-continuity.md
│   ├── qc-and-reporting.md
│   └── robustness-challenge.md
└── scripts/
    ├── confocal_io.py
    ├── streaming_confocal_io.py
    ├── auto_injury.py
    ├── injury_annotation.py
    ├── direction_regression.py
    ├── gap_dropout_benchmark.py
    ├── latent_track_v2.py
    ├── robustness_eval.py
    └── validate_v2_artifacts.py
```

Start with [SKILL.md](confocal-axon-quantification/SKILL.md). A synchronized self-contained v1.9.0 prompt pack for DeepSeek and general harnesses is available at [deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md), with installation and compatibility notes in [deepseek/README.md](deepseek/README.md). For the earlier rule set, check out tag `v1.8.0`, which contains its matching prompt pack.

### Installation

```bash
python <skill-installer>/scripts/install-skill-from-github.py \
  --repo lionamms/confocal-axon-quantification \
  --path confocal-axon-quantification \
  --ref v1.9.0
```

Or clone and copy manually:

```bash
git clone --branch v1.9.0 \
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

When multi-device data are used as a robustness challenge set, evaluate trends, funnel additivity, deblending directionality, strong-seed constraints, and reliability/envelope consistency:

```bash
python confocal-axon-quantification/scripts/robustness_eval.py \
  --results-dir results \
  --output-prefix results/robustness_evaluation \
  --min-trend-pass-fraction 0.8 \
  --min-directional-pass-fraction 0.8 \
  --min-curve-reliable-fraction 0.6
```

### Main deliverables

Formal analyses should preserve input hashes and reader versions, streaming dtype/hash audits, the analysis configuration, valid masks, exact-section tissue evidence, 3D components and tracks, all target-section candidates, the mutually exclusive candidate funnel, every sensitivity configuration, per-distance and curve-level reliability, centerline/injury-origin evidence, geometry-resolution provenance, original/straightened/section QC images, and an `analysis_summary.md` that embeds key process figures under the same counting policy. Robustness-challenge analyses additionally save `robustness_evaluation.csv/.json/.md`. When the latent-continuity layer is used, observed, inferred, ambiguous, and low-coverage outputs and gap-model identifiability evidence must also be saved separately.

### DeepSeek and general harnesses

[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md) is synchronized to v1.9.0 and expands the main skill, all references, and script contracts without OpenAI-specific APIs. DeepSeek chat models with a system-prompt interface can import it directly; DeepSeek harnesses with shell/Python tools should also expose `confocal-axon-quantification/references/` and `scripts/`. The skill directory remains authoritative. v1.9.0 additionally requires a consistent `0 µm` counting role across every table and figure, and reports must embed key process images while retaining standalone figure paths and the figure manifest.

### Data and privacy

Do not commit unpublished raw or derived microscopy images, patient/animal/experiment identifiers, local paths, access tokens, or passwords. The `.gitignore` excludes common raw microscopy extensions, local work directories, and Python caches, but staged content should still be reviewed manually.

### Citation and license

See [CITATION.cff](CITATION.cff) for citation metadata and [CHANGELOG.md](CHANGELOG.md) for release history. This repository is released under the [MIT License](LICENSE).
