# 质控、可靠性与报告

## 1. 最低质控图

所有图都使用明确物理尺度和通道/显示变换说明。

1. **原始概览**：原始 Z-stack 的稳健显示投影、物理网格、中心线、`s` 方向、损伤原点、距离截面位置和无效区域。
2. **拉直与支撑**：`V[z, t, s]` 的概览、`Δz/Δt/Δs` 刻度、工作带边界和 `valid` 掩膜，检查中心线偏移、法向翻转和截断。
3. **损伤原点依据**（仅梯度定位时需要）：沿 `s` 强度曲线、平滑曲线、一阶导数、允许搜索区和排除区，以及原点在原始/拉直图上的叠加。
4. **三维对象质控**：基础配置下合格/不合格对象的叠加或正交视图，突出接触、合并、饱和和边界对象。
5. **逐距离截面**：每个目标 `s_i` 的 Z–横向截面或等价三维切片，至少区分强目标接受、弱滞回恢复、短于主长度门槛的候选、边界/无标签拒绝和 `ambiguous`。只画最终接受圆圈不足以审查漏计。
6. **候选漏斗**：逐距离展示可分辨局部峰、强峰、强目标接受、弱滞回恢复，以及因短轨迹、无强种子、无三维标签、边界或模糊而排除的数量。
7. **粗细偏倚审计**：按目标峰的表观物理宽度或峰值分层展示计数；宽度默认是 QC 指标，不是过滤阈值。
8. **敏感性曲线**：每个距离的基础计数、参数包络和各配置结果；图形标注为参数敏感性，不写置信区间。

图只用于质控时也应保存原始未拉伸数据版本，以便复核显示是否制造了视觉信号。

## 2. 逐距离复核

每个距离至少记录以下证据：

| 指标/证据 | 用途 |
|---|---|
| `valid_support_fraction` | 目标截面及检查窗口被有效数据覆盖的比例 |
| `saturated_fraction` | 目标截面相关组织带中饱和像素比例 |
| `accepted_count` | 基础配置接受的三维支撑交点数 |
| `ambiguous_count` | 同标签多交点、接触或峰归属未决的候选数 |
| `rejected_count` 与原因 | 排除噪声、短对象、边界和无效区 |
| `strong_target_count` | 目标截面本身达到强峰/强种子标准并被接受的轨迹数 |
| `weak_hysteresis_recovered_count` | 目标截面较弱、但由强种子沿合格轨迹恢复的数量 |
| `short_track_candidate_count` | 峰值可分辨但轨迹短于主长度门槛的数量；默认不并入正式计数 |
| `resolvable_peak_count` | 弱阈值下精确目标平面的可分辨局部峰总数 |
| `count_low, count_high` | 预定义参数配置的接受计数包络 |
| `envelope_width` | `count_high - count_low`，辅助判断稳定性 |
| `weak_event_dependency` | 接受数是否因单个低信号候选消失而明显改变 |
| 接触/合并标志 | 三维标签是否代表多条接触纤维 |
| `peak_signal`, `prominence_abs`, `prominence_rel` | 峰可靠性与鞍部显著性证据 |
| `width_z_um`, `width_t_um` | 粗细/PSF 偏倚审计 |
| `track_id`, `track_length_um`, `longest_no_gap_um`, `max_internal_gap_um`, `strong_seed_count` | 纵向轨迹及长度证据 |

## 3. 可靠性标签

可靠性是证据总结，不是简单的计数阈值。

- `reliable`：目标截面和窗口有完整有效支撑；饱和、边界和接触不主导计数；没有未解决的 `ambiguous` 交点；参数包络不足以改变对主要计数或趋势的解释。
- `approximate`：存在密集/接触对象、少量未决多交点、低计数或单个弱事件依赖，但结果仍有明确三维证据且参数包络给出可用范围。
- `unreliable`：目标截面支撑不完整，饱和、边界、拼接或背景伪影主导，合并对象无法拆分，或参数包络跨越会改变主要结论的范围。此时仍报告观察到的计数和原因，不用单个整数暗示确定性。

状态判断需同时写出触发条件和数字证据。不能只根据 `accepted_count` 小就把全部点自动标为不可靠，也不能只因为基础分割能跑通就标为可靠。

若多数未统计荧光来自短轨迹，应明确区分“降低阈值不能恢复”和“短结构被主长度规则排除”。不得为了减少画面上的未标记亮点而自动把短轨迹并入正式计数。

## 4. 输出文件

建议采用以下稳定文件名，便于跨项目脚本汇总：

- `analysis_config.json`：版本、输入、选择轴、原点、几何、滤波、阈值、邻接、长度、敏感性配置和假设。
- `metadata_manifest.json`：文件哈希、series/shape/dtype、物理尺寸、通道和排除项。
- `components_3d.csv`：三维对象及资格、长度和风险标志。
- `crossings.csv`：所有目标截面的候选、接受状态、三维标签和原因。
- `target_candidates.csv`：所有精确目标局部峰、信号/显著性/宽度、轨迹长度、强/弱状态和接受/拒绝原因。
- `candidate_funnel.csv`：逐距离从局部峰到最终计数的候选漏斗。
- `tracks.csv`：沿 `s` 三维轨迹、强种子数、占用层、无间隙长度、最大内部间隙和主长度指标。
- `axon_counts_3d.csv`：每个距离的最终计数、参数包络、可靠性和证据。
- `deblending_sensitivity_long.csv`：弱/强阈值、峰间距、显著性、链接半径等全部配置的逐距离结果。
- `width_audit.csv`：按距离和/或接受状态的物理表观宽度统计。
- `axon_counts_3d.png`：计数–距离曲线及参数包络。
- `crossing_qc_3d.png` 或逐距离质控图集：截面交点证据。
- `overview_3d_markers.png`：原始概览及几何标记。
- `origin_intensity_gradient.png`：按梯度确定原点时必需。
- `analysis_summary.md`：方法、参数、结果、限制和文件索引。

## 5. 表格最小字段

### `components_3d.csv`

至少包含：

`component_id, voxel_count, volume_um3, s_min_um, s_max_um, length_metric, length_um, qualified, reason, touches_boundary, has_saturation, contact_or_merged`

### `crossings.csv`

至少包含：

`crossing_id, distance_um, s_um, z_um, t_um, peak_signal, prominence_abs, prominence_rel, width_z_um, width_t_um, component_id, track_id, track_length_um, strong_seed_count, distance_to_component_um, accepted, reason, bridged, ambiguous`

若存在同标签多交点，还需保留截面簇编号和纵向跟踪证据字段。

### `axon_counts_3d.csv`

至少包含：

`distance_um, s_um, count_base, count_low, count_high, strong_target_count, weak_hysteresis_recovered_count, short_track_candidate_count, status, flags, valid_support_fraction, ambiguous_count, rejected_count, method_version`

敏感性实验的每个配置另存完整结果表，不以最终包络覆盖原始配置计数。

## 6. 报告必须回答的问题

`analysis_summary.md` 应包含：

1. 统计对象是什么：合格三维结构支撑的截面交点，以及分支和膨体规则。
2. 坐标与距离如何定义：中心线、正方向、`s_injury`、是否包含 `0 µm`、弧长如何转到原图。
3. 三维资格如何得到：体素尺寸、背景/去噪、阈值、闭合、邻接、长度指标和最小长度；若使用强/弱双阈值，写明强种子和弱延伸规则。
4. 交点如何判定：精确目标截面、物理尺度峰/脊线、非极大值抑制、鞍部显著性、三维标签关联和分支规则；为何面积/粗细没有直接决定计数。
5. 若存在接触或可见荧光漏计，候选漏斗如何把损失分解为阈值、峰间距/显著性、短轨迹、无强种子、边界和模糊；短轨迹候选是否单独报告。
6. 粗细审计结果及计数是否明显依赖表观宽度或亮峰。
7. 灵敏度如何计算：哪些参数取哪些低/高值，包括弱/强阈值、峰间距、显著性和链接半径；包络不是置信区间。
8. 哪些距离可靠、近似或不可靠及具体图像证据。
9. 为什么没有用二维 MIP 做最终计数。
10. 范围限制：未覆盖神经段、外推禁止条件、不可分辨的接触纤维、短轨迹、饱和、拼接和弱信号。
11. 原始输入未修改以及所有输出、图、配置和版本的文件索引。

若分析只完成探索预览而非正式三维计数，报告应明确写“未完成正式定量”，不能输出看似最终的整数表。
