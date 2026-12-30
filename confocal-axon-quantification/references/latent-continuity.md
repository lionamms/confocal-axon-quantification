# 潜在连续轨迹、示踪空隙与开发/验证冻结

本规范补充可见 ridge 片段追踪，用于“轴突物理上连续，但示踪剂信号因局部标记不足、表达差异、淬灭、采样或拼接而断续”的项目。可见空隙不能默认解释为物理断点，潜在推断也不能伪装成直接观察。

## 1. 两类观测与结果层

### 1.1 可见片段层

`observed_segment` 是只使用可见信号、尚未做任何概率空隙桥接的片段。至少保存：

- 物理端点、`s` 范围、Z–横向坐标和方向向量；
- 占用层、可见支撑长度、峰/强种子、峰宽、局部 SNR；
- 三维标签、边界/饱和/接缝风险和路径 ID。

片段长度只表示实际可见支撑，不用桥接后的跨度命名。

### 1.2 潜在路径层

`latent_path` 由可见片段和一组通过资格检查的示踪空隙组成。每个路径同时保存：

```text
latent_path_length_um
observed_support_um
visible_coverage_fraction = observed_support / latent_path_length
gap_count
max_gap_um
each gap posterior and minimum/product posterior
strong_seed_count
```

只有物理图链中确实存在片段节点和桥接边时才计算潜在长度；不能用两端坐标直接生成包围盒跨度。

## 2. 空隙模型与可识别性

1. 高置信锚片段须长、强种子充分、结构一致，并排除饱和、接缝和边界风险。
2. 正配对应在候选边中唯一或具有明确主假设；不同轨迹、随机几何匹配和近似片段构成负对照。
3. 估计空隙长度、Z–横向偏移、切线夹角、宽度/强度相容性、SNR 和风险的分布，优先按空间块/轨迹级拆分，不随机拆相邻点。
4. 若严格锚片段不足、没有唯一正配对或正例数量不足以估计分布，输出 `gap_model_not_identifiable`。不得从个别配对产生一个经验最大空隙，也不得把预注册敏感性网格称为真实 dropout 分布。
5. 回退网格必须写明是技术敏感性范围；若没有独立时间序列/示踪验证，最优上界继续为未知。

## 3. 桥接与多假设规则

候选边包含至少：

- `gap_um`；
- Z–横向偏移；
- 前后方向余弦；
- 峰宽差和峰强比；
- 局部信噪比；
- 边界/饱和/接缝风险；
- 竞争前驱/后继数量。

桥接评分可以用经校准的逻辑模型、HMM、轨迹图或其他可审计方法。必须满足：

1. 阈值由开发数据的合成 dropout/负对照或独立验证确定，不写成通用常量；
2. 一对一约束与多假设竞争同时存在；两个近等概率连接保留为 `bridge_ambiguous`；
3. 不把最高分连接强制唯一化，不把不同轨迹仅因端点接近而合并；
4. 桥接概率必须在轨迹级留出数据上校准，不能只报告训练集表现；
5. 真实连续轴突的空隙可在高后验时桥接，但推断桥接不得增大直接观察计数。

## 4. 合成 dropout 与阴性对照

### 4.1 正例

从高置信长轨迹生成已知 dropout：

- 单空隙和多空隙；
- 目标截面位于空隙内或外；
- 不同空隙长度、局部 SNR、染色强度、Z 位置和风险层。

### 4.2 负例

包括：

- 不同轨迹的随机端点；
- Z–横向几何近似但实际无关的片段；
- 膨体/点状染色；
- 带人为端点扰动或切线的近似匹配。

训练/测试按轨迹或空间块拆分。建议输出桥接检出率、总体假桥接率、困难负例假桥接率、长度误差和目标直接/推断分类误差。合成指标只能证明技术恢复能力，不能写成生物学敏感度。

### 4.3 强种子硬阴性对照

将必要强种子移除或关闭后，潜在路径、推断桥接和最终接受数必须为 0。若不为 0，该样本执行失败，不得只删除异常距离或修改报告口径。

## 5. 目标截面结果分类

每个距离至少分别输出：

1. `observed_direct_crossing`：精确截面有通过资格检查的可分辨峰；
2. `inferred_bridged_crossing`：精确截面位于可接受示踪空隙中，由路径两端和桥接后验推断；
3. `bridge_ambiguous`：多个连接无法唯一决定；
4. `short_or_low_coverage_candidate`：路径/峰存在但可见支撑或覆盖不足；
5. `rejected`：阴性对照、无效支撑、风险或证据不足。

未在配置中预注册定义时，不得输出把直接和推断混合的单一整数。报告图的直接、推断和明确合计必须颜色/标记不同。

推断穿越没有目标截面直接峰，因此不能通过 `in_target_section_tissue` 的直接峰检查，也不能进入“直接观察轴突数”。它只能进入潜在轴突候选层并保留空隙概率、可见覆盖和竞争证据。

## 6. 长度与可见支撑

多个量同时报告，不能用 `longest_no_gap_um` 单独作为生物学真伪：

- `latent_path_length_um`：可见片段和桥接空隙组成的潜在路径长度；
- `observed_support_um`：实际可见支撑；
- `visible_coverage_fraction`；
- `longest_no_gap_um`、`occupied_layers`、`max_gap_um`；
- 各预注册长度层级的直接、推断和合计。

“少量亮点 + 长低覆盖空隙”不得因潜在长度大而接受。至少要求预注册的可见支撑、覆盖率、强种子和桥接后验组合。

若合成正例都长于所有候选长度层级，benchmark 无法识别长度层级优劣，必须记录这一不可识别性。没有独立时间序列、谱系/顺行追踪或正交连续性证据时，只能选择技术操作性层级，不能称“生物学最优长度”。

## 7. 可靠性

除既有的支撑、饱和、边界、模糊、包络和曲线级条件外，潜在连续性模型还应报告：

- `inferred_crossing_fraction = inferred / registered report total`；
- `bridge_ambiguous_count/fraction`；
- 可见支撑、覆盖率、最大空隙和桥接后验的逐距离分布；
- `gap_model_identifiability`；
- 合成 benchmark 的总体/困难负例错误率；
- 输入 dtype、流式哈希、接口保真度和内存策略。

报告层主要由推断桥接、长空隙或低可见覆盖率支撑时，应降级为 `approximate` 或 `unreliable`。降级阈值必须在看结果前预注册。

## 8. 开发、工程测试与外部验证冻结

### 8.1 数据角色

每个文件明确标为：

- `method_development`：可决定参数；
- `exposed_engineering_or_stress_test`：可验证接口/稳定性，不得声称盲法外部准确度；
- `locked_external_validation`：冻结前只登记路径、大小和哈希，不解码图像或结果。

### 8.2 冻结清单

至少包含：

- 方法/参考/脚本/配置/边模型/规则文件 SHA-256；
- 开发数据 SHA-256；
- 验证文件冻结前哈希；
- 长度层级、桥接/覆盖规则和可靠性策略；
- 冻结日期与版本；
- 验证期间禁止修改目录/文件的规则。

冻结后任何数值修改必须创建新版本并使用新的开发分区；已经被打开用于发现失败模式的数据只能作为已暴露测试，除非另有独立未暴露验证集。

## 9. 接口与报告状态

大体积或 mosaic 使用 `streaming_confocal_io.py` 或等价保真实现。若冻结 v1 工具因全量升位/直方图失败，而使用公式等价的流式实现，必须同时保存：原失败日志、流式代码哈希、输入/输出 dtype、每层 shape/min/max、流式哈希和验证数值一致性。接口修复不得改变桥接、阈值或长度参数。

最终状态至少区分：

- `technical_execution_pass|pass_with_limitations|fail`；
- `biological_validation_pending|supported|failed`；
- `independent_blind_holdout=true|false`；
- `gap_model_identifiability=identifiable|not_identifiable`。

## 10. 可执行工具

```bash
# 无损逐 Z 流式读取、dtype/哈希审计，可选保持 dtype 的 Z-MIP
python scripts/streaming_confocal_io.py \
  --source input.czi --output-json work/stream_audit.json --save-mip-max

# 从高置信锚片段和峰值表生成合成 dropout、正边和匹配负边
python scripts/gap_dropout_benchmark.py \
  --anchors high_confidence_anchors.csv \
  --peaks segment_peaks.csv \
  --prereg v2_preregistration.json \
  --output work/synthetic_benchmark

# 使用已冻结 edge model、rule 和 prereg 应用潜在轨迹模型
python scripts/latent_track_v2.py \
  --segments observed_segments.csv \
  --peaks segment_peaks.csv \
  --edge-model frozen_edge_model.json \
  --rule frozen_v2_rule.json \
  --prereg frozen_preregistration.json \
  --sample-config sample_analysis_config.json \
  --sample-id sample01 \
  --output work/sample01_v2

# 校验结果文件、直接/推断分离、覆盖率、桥接后验、计数可加性和阴性对照
python scripts/validate_v2_artifacts.py \
  --sample-dir work/sample01_v2 \
  --sample-id sample01 \
  --output-json work/sample01_validation.json
```

`gap_dropout_benchmark.py` 和 `latent_track_v2.py` 的具体列名与配置 schema 以脚本 `--help` 和项目冻结配置为准。不得把某项目已拟合的模型文件当作跨项目通用模型。

