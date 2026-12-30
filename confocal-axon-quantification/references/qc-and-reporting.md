# 质控、可靠性与报告

## 1. 最低质控图

所有图都使用明确物理尺度和通道/显示变换说明。

1. **原始概览**：原始 Z-stack 的稳健显示投影、物理网格、中心线、`s` 方向、损伤原点、距离截面位置和无效区域。
2. **拉直与支撑**：`V[z, t, s]` 的概览、`Δz/Δt/Δs` 刻度、工作带边界和 `valid` 掩膜，检查中心线偏移、法向翻转和截断。
3. **损伤原点依据**：人工红线/轮廓原图与检测 overlay、映射到原始 XY 后的线段、与中心线交点和不确定度区间；若做梯度精化，再保存沿 `s` 强度曲线、平滑曲线、一阶导数、允许搜索区和排除区。仅有最终点不足以复核。
4. **三维对象质控**：基础配置下合格/不合格对象的叠加或正交视图，突出接触、合并、饱和和边界对象。
5. **逐距离截面**：每个目标 `s_i` 的 Z–横向截面或等价三维切片，至少区分强目标接受、弱滞回恢复、短于主长度门槛的候选、边界/无标签拒绝和 `ambiguous`。只画最终接受圆圈不足以审查漏计。
6. **候选漏斗**：逐距离展示可分辨局部峰、强峰、强目标接受、弱滞回恢复，以及因短轨迹、无强种子、无三维标签、边界或模糊而排除的数量。
7. **粗细偏倚审计**：按目标峰的表观物理宽度或峰值分层展示计数；宽度默认是 QC 指标，不是过滤阈值。
8. **敏感性曲线**：每个距离的基础计数、参数包络和各配置结果；图形标注为参数敏感性，不写置信区间。
9. **精确截面组织掩膜**：在每个目标 `s_i` 上展示截面组织轮廓、边界距离和落在掩膜外的候选；不得只展示沿 `s` 平滑后的 MIP 组织带。

图只用于质控时也应保存原始未拉伸数据版本，以便复核显示是否制造了视觉信号。

最终 `analysis_summary.md` 必须直接内嵌关键过程图，不能只在文末列文件名。最低应内嵌：原始/分化概览、中心线与损伤原点、阈值/去混合校准截面、计数–距离曲线与参数包络、逐距离候选漏斗、敏感性热图，以及逐距离 QC 图集页面。多页图可按主题嵌入并保留单独 PNG；图题必须说明距离、显示变换、候选颜色/符号和该距离状态。报告中的图、计数、包络、可靠性和正式计数距离数必须由同一版结果表生成；若 `0 µm` 为仅定位/质控截面，它可以在几何/饱和审计图中出现，但不得出现在正式计数曲线、漏斗或参数包络中。建议同时输出 `figure_manifest.csv/.json`，记录 figure_id、路径、输入表/配置、生成脚本或命令、哈希和报告章节。

## 2. 逐距离复核

每个距离至少记录以下证据：

| 指标/证据 | 用途 |
|---|---|
| `valid_support_fraction` | 按 `analysis_config.json.support_domain` 定义的分子/分母；同时保存 `valid_support_count`、`support_domain_count`、窗口半宽 `w` 和缺失区间 |
| `saturated_fraction` | 目标截面相关组织带中饱和像素比例 |
| `target_section_tissue_fraction`, `candidate_outside_tissue_count`, `tissue_boundary_contact_count` | 精确目标截面的组织支撑、掩膜外候选泄漏和边界接触；粗 MIP 组织带不能替代该证据 |
| `injury_origin_source`, `s_injury_um`, `injury_uncertainty_um` | 原点来自人工标注、标注+梯度精化还是纯梯度，以及基本不确定度 |
| `injury_origin_role`, `injury_origin_counted` | `0 µm` 是直接计数、仅用于定位/质控，还是需要计数但不可评估；仅定位时须说明正式计数起始距离及一致剔除范围 |
| `annotation_status`, `direction_status` | 红线唯一性、映射/交点是否为 `intersection/ambiguous/unmapped`，以及近端方向是否已锚定 |
| `gradient_support`, `delta_s_vs_annotation_um` | 标注允许区间内是否存在足够梯度、精化移动量；梯度冲突不得覆盖标注 |
| `auto_injury_status`, `auto_injury_confidence`, `direction_evidence`, `supporting_evidence_count`, `injury_peak_ratio` | 无标记自动模式是否达到 `auto_reliable`、各项方向证据及支持数，以及损伤峰显著度 |
| `accepted_count` | 基础配置接受的三维支撑交点数 |
| `ambiguous_count` | 同标签多交点、接触或峰归属未决的候选数 |
| `rejected_count` 与原因 | 排除噪声、短对象、边界和无效区 |
| `strong_target_count` | 目标截面本身达到强峰/强种子标准并被接受的轨迹数 |
| `weak_hysteresis_recovered_count` | 目标截面较弱、但由强种子沿合格轨迹恢复的数量 |
| `short_track_candidate_count` | 峰值可分辨但轨迹短于主长度门槛的数量；默认不并入正式计数 |
| `resolvable_peak_count` | 弱阈值下精确目标平面的可分辨局部峰总数 |
| `count_low, count_high` | 预定义参数配置的接受计数包络 |
| `envelope_width` | `count_high - count_low`，辅助判断稳定性 |
| `max_single_weak_drop`, `weak_event_material` | 移除任一已接受的弱滞回候选时，基础接受数的最大下降量，以及是否达到预注册的重要度门槛；候选本身少一个通常只下降 1，因此还必须结合总计数和趋势解释 |
| 接触/合并标志 | 三维标签是否代表多条接触纤维 |
| `peak_signal`, `prominence_abs`, `prominence_rel` | 峰可靠性与鞍部显著性证据 |
| `width_z_um`, `width_t_um` | 粗细/PSF 偏倚审计 |
| `track_id`, `track_length_um`, `longest_no_gap_um`, `max_internal_gap_um`, `strong_seed_count` | 纵向轨迹及长度证据 |
| `geometry_grid_um`, `geometry_downsample_factor`, `local_refinement_status` | 中心线和损伤定位的几何网格、降采样倍率及局部全分辨率精化证据 |
| `fluorescence_comparability`, optional `tracer_staining_batch`, optional `repeat_scan_history` | 跨数据绝对强度/计数可比性；拍摄日期不是通用字段，仅多时间点、复扫或光漂白实验记录时间/曝光历史 |

## 3. 可靠性标签

可靠性是证据总结，不是简单的计数阈值。开始计数前在 `analysis_config.json.reliability_policy` 中预注册：

- 有效支撑的最低比例，以及缺支撑时的输出空值规则；
- 饱和、边界/无效区和 `ambiguous` 达到何种程度会触发降级或不可靠；
- 单弱事件影响是否以绝对计数下降、相对比例、最低计数变化或趋势变化定义，以及判定门槛；
- 参数包络跨越哪个预定义解释边界时，从 `reliable` 降为 `approximate` 或 `unreliable`。

这些门槛由研究问题、样本数和生物重复设计决定，不在 skill 中硬编码。报告必须列出预注册值和实际值，不能在看到结果后只凭印象选择标签。

- `reliable`：预注册政策要求的有效支撑、饱和/边界、归属和参数包络条件全部满足；没有未解决的 `ambiguous` 交点；参数包络不足以改变对主要计数或趋势的解释。
- `approximate`：触发预注册的软风险条件（例如密集/接触、少量未决多交点、单个弱事件依赖或有限参数包络），但结果仍有明确三维证据且给出可用范围。
- `unreliable`：触发预注册的硬失败条件，例如支撑不足、饱和/边界/拼接/背景伪影主导、合并对象无法拆分，或参数包络跨越会改变主要结论的范围。此时仍报告观察到的计数和原因，不用单个整数暗示确定性。

状态判断需同时写出触发条件和数字证据。不能只根据 `accepted_count` 小就把全部点自动标为不可靠，也不能只因为基础分割能跑通就标为可靠。若目标截面或其检查窗口支撑不足，计数列写 `null/NA`，状态写 `unreliable`（或另设 `not_assessable`），不得写 `0`。

若多数未统计荧光来自短轨迹，应明确区分“降低阈值不能恢复”和“短结构被主长度规则排除”。不得为了减少画面上的未标记亮点而自动把短轨迹并入正式计数。

### 3.1 曲线级可靠性

逐距离可靠性不能代替整条计数–距离曲线的可靠性。`analysis_config.json.reliability_policy` 还必须预注册 `curve_status` 判据，至少记录：

- `reliable_distance_fraction`；
- 多数参数配置是否保持预注册趋势方向；
- 参数包络是否跨越趋势方向或主要解释边界；
- 是否由单个零计数、弱事件、边界截面或组织掩膜不稳定截面主导。

基线建议：`reliable` 距离比例低于 60%、多数配置不保持趋势或包络跨越解释方向时，整条曲线标为 `approximate_only` 或 `not_for_precise_curve_inference`。可以在表中保留基础整数和包络，但报告不得把它表述为精确曲线。单个零计数、零包络宽度的截面不自动证明整条曲线可靠。

若数据来自不同样本或设备且没有经验证的荧光归一化，`fluorescence_comparability=not_established`。此时不得把跨数据曲线高度、下降率或绝对计数差异直接解释为生物学差异；原始强度会同时受示踪剂、染色、仪器、曝光和扫描历史影响。拍摄日期时间不是通用必填项；只有多时间点、同一视野复扫或明确光漂白实验才分析时间/曝光历史。

## 4. 输出文件

建议采用以下稳定文件名，便于跨项目脚本汇总：

- `analysis_config.json`：版本、输入、选择轴、原点、几何、滤波、阈值、邻接、长度、敏感性配置和假设。
- `metadata_manifest.json`：文件哈希、series/shape/dtype、物理尺寸、通道和排除项。
- `annotation_manifest.json`：人工红线原图哈希、检测参数、候选/边界/线性度、坐标映射和 QC 输出。
- `injury_origin.json`：中心线交点、`s_A`、不确定度、方向锚点、梯度精化区间与最终 `s_injury`。
- `auto_injury.json`：无标记 MIP 的自动中心线摘要、近端方向对比、特征选择、搜索区间、损伤峰显著度、置信度、不确定度和状态。
- `centerline_um.csv`、`injury_profiles.csv`：自动定位所用物理中心线及沿弧长特征曲线。
- `direction_regression.json`：旋转、镜像、转置、强度缩放和重采样后的方向余弦、损伤点误差与弧长分数变化。
- `components_3d.csv`：三维对象及资格、长度和风险标志。
- `crossings.csv`：所有目标截面的候选、接受状态、三维标签和原因。
- `target_candidates.csv`：所有精确目标局部峰、信号/显著性/宽度、轨迹长度、强/弱状态、唯一 `terminal_status` 和接受/拒绝原因。
- `candidate_funnel.csv`：逐距离从局部峰到最终计数的候选漏斗。
- `tracks.csv`：沿 `s` 三维轨迹、强种子数、占用层、无间隙长度、最大内部间隙和主长度指标。
- `axon_counts_3d.csv`：每个距离的最终计数、参数包络、可靠性和证据。
- `deblending_sensitivity_long.csv`：弱/强阈值、峰间距、显著性、链接半径等全部配置的逐距离结果。
- `robustness_evaluation.csv/.json/.md`：预注册跨设备挑战的趋势、漏斗、方向性、可靠性和曲线级评估结果。
- `width_audit.csv`：按距离和/或接受状态的物理表观宽度统计。
- `axon_counts_3d.png`：计数–距离曲线及参数包络。
- `crossing_qc_3d.png` 或逐距离质控图集：截面交点证据。
- `overview_3d_markers.png`：原始概览及几何标记。
- `origin_intensity_gradient.png`：按梯度确定原点时必需。
- `analysis_summary.md`：方法、参数、结果、限制、内嵌关键过程图、图题/口径说明和文件索引。
- `figure_manifest.csv/.json`：报告内嵌图和其它质控图的路径、输入、生成方式、哈希与章节映射。

## 5. 表格最小字段

### `components_3d.csv`

至少包含：

`component_id, voxel_count, volume_um3, s_min_um, s_max_um, length_metric, length_um, qualified, reason, touches_boundary, has_saturation, contact_or_merged`

### `target_candidates.csv`

至少包含：

`candidate_id, distance_um, s_um, z_um, t_um, peak_signal, prominence_abs, prominence_rel, width_z_um, width_t_um, strong_peak, track_id, track_length_um, strong_seed_count, cluster_id, terminal_status, accepted, reason`

`candidate_id` 是跨表稳定主键；`cluster_id` 标识同一截面内需要共同判断的峰簇。每个 `candidate_id` 在 `target_candidates.csv` 和 `crossings.csv` 中必须对应同一终态。

### `crossings.csv`

至少包含：

`crossing_id, candidate_id, distance_um, s_um, z_um, t_um, peak_signal, prominence_abs, prominence_rel, width_z_um, width_t_um, component_id, track_id, track_length_um, strong_seed_count, distance_to_component_um, terminal_status, accepted, reason, bridged, ambiguous`

若存在同标签多交点，还需保留截面簇编号和纵向跟踪证据字段。

### `candidate_funnel.csv`

至少包含：

`distance_um, s_um, weak_resolvable_peak_count, strong_peak_count, entered_track_count, rejected_boundary_or_invalid_support, rejected_no_qualified_3d_component, ambiguous_count, short_track_strong_count, short_track_weak_count, rejected_no_strong_seed_count, rejected_other_count, accepted_strong_target_count, accepted_weak_hysteresis_recovered_count, candidate_total, accepted_total`

发现层三列可与终态重叠；从 `rejected_boundary_or_invalid_support` 到两个接受列的互斥终态之和必须等于 `candidate_total`，两个接受列之和必须等于 `accepted_total`。

### `axon_counts_3d.csv`

至少包含：

`distance_um, s_um, count_base, count_low, count_high, strong_target_count, weak_hysteresis_recovered_count, short_track_candidate_count, status, curve_status, flags, support_domain, valid_support_count, support_domain_count, valid_support_fraction, ambiguous_count, rejected_count, method_version`

缺支撑时 `count_base/count_low/count_high` 写空值，并保留同一距离行与支撑证据。敏感性实验的每个配置另存完整结果表，不以最终包络覆盖原始配置计数。

## 6. 报告必须回答的问题

`analysis_summary.md` 应包含：

1. 统计对象是什么：合格三维结构支撑的截面交点，以及分支和膨体规则。
2. 坐标与距离如何定义：中心线、正方向、`s_injury`、`0 µm` 的角色（正式计数、仅定位/质控或不可评估）、正式计数起始距离、一致剔除范围，以及弧长如何转到原图。
2a. 无人工标记时，自动方向的证据、搜索区间、置信度和降级条件是什么；人工黄/蓝/红标记是否仅用于校准评估而未进入运行时输入。
3. 三维资格如何得到：体素尺寸、背景/去噪、阈值、闭合、邻接、长度指标和最小长度；若使用强/弱双阈值，写明强种子和弱延伸规则。
4. 交点如何判定：精确目标截面、物理尺度峰/脊线、非极大值抑制、鞍部显著性、三维标签关联和分支规则；为何面积/粗细没有直接决定计数。
5. 若存在接触或可见荧光漏计，候选漏斗如何把损失分解为阈值、峰间距/显著性、短轨迹、无强种子、边界和模糊；短轨迹候选是否单独报告。
6. 粗细审计结果及计数是否明显依赖表观宽度或亮峰。
7. 灵敏度如何计算：哪些参数取哪些低/高值，包括弱/强阈值、峰间距、显著性和链接半径；包络不是置信区间。
8. 哪些距离可靠、近似或不可靠及具体图像证据。
8a. 整条曲线的曲线级可靠性是什么；为什么不把单个零计数或低包络截面外推为整条曲线精确。
9. 为什么没有用二维 MIP 做最终计数；精确目标截面组织掩膜如何防止粗 MIP 带泄漏。
10. 几何定位网格是否降采样，降采样倍率/物理间距、局部精化和几何不确定度如何影响结果。
11. 荧光可比性及其依据；何时只能比较各数据内部趋势或重采样相对形态而不能比较跨数据绝对值。若为多时间点/复扫实验，再报告时间与曝光历史。
12. 若使用鲁棒性挑战集，哪些挑战通过、失败或被正确降级；为什么挑战通过不等于计数准确。
13. 范围限制：未覆盖神经段、外推禁止条件、不可分辨的接触纤维、短轨迹、饱和、拼接和弱信号。
14. 原始输入未修改以及所有输出、图、配置和版本的文件索引；说明哪些关键过程图已内嵌在报告中，并保证图中的计数、包络、状态和距离与正式结果表采用同一口径。

若分析只完成探索预览而非正式三维计数，报告应明确写“未完成正式定量”，不能输出看似最终的整数表。

## 7. 潜在连续性、推断桥接与冻结验证字段（v1.8）

使用潜在连续性模型时，除现有字段外必须输出并区分：

| 文件/字段 | 最低要求 |
|---|---|
| `observed_segments.csv` | `segment_id, s_start_um, s_end_um, start/end_z/t, orientation, observed_support_um, strong_seed_count, median_width*, risk_free` |
| `latent_gaps.csv` | `from_segment, to_segment, gap_um, transverse_um, orientation_cosine, width/peak compatibility, gap_posterior, bridge_status` |
| `latent_tracks.csv` | `path_id, segment_ids, latent_path_length_um, observed_support_um, visible_coverage_fraction, gap_count, max_gap_um, min_gap_posterior, strong_seed_count` |
| `crossings_v2.csv` | `crossing_type` 必须为 `observed_direct_crossing` 或 `inferred_bridged_crossing`；模糊连接另表 |
| `counts_by_distance_and_tier.csv` | 每个长度层级分别给 `observed_direct_count`、`inferred_bridged_count` 和显式总数 |
| `gap_model.json` | 锚规则、正/负配对、可识别性、搜索网格、回退状态；不得把不可识别模型写成经验分布 |
| `benchmark_metrics.json` | 轨迹级 train/test、桥接检出、总体/困难负对照错误率、空隙/SNR/目标位于空隙内外分层 |
| `v2_freeze_manifest.sha256` | 方法版本、开发数据哈希、验证文件锁定哈希、代码/配置/模型哈希 |

可靠性至少增加：

- `inferred_crossing_fraction`：推断桥接占对应报告层的比例；
- `bridge_ambiguous_count/fraction`；
- `visible_coverage_fraction` 和 `observed_support_um` 的低尾分布；
- `min/median_gap_posterior`；
- `gap_model_identifiability`；
- `interface_dtype_preserved`、`streaming_hash`、`memory_strategy`。

结果解释必须分别给出：

1. 直接观察到目标截面峰的数量；
2. 因可接受示踪空隙而推断穿过的数量；
3. 模糊桥接和低覆盖候选数量；
4. 每个预注册长度层级的直接、推断和显式合计；
5. 合成 dropout 的技术指标及其“不等于生物学敏感度”的限制；
6. 验证执行状态、生物学验证状态和已暴露数据限制。

没有独立时间序列、谱系/顺行追踪或正交连续性证据时，报告必须写 `biological_validation_pending`，不得写“已确认再生轴突数”或“生物学最优长度已验证”。
