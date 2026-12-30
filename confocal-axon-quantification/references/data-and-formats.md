# 共聚焦数据接入与格式处理

不同共聚焦文件的可移植性取决于“先识别语义轴和物理校准，再读取像素”，而不是把某个文件格式的固定 page/轴顺序写死。

## 0. 可执行接入工具

`scripts/confocal_io.py` 提供两个稳定入口：

```bash
# 盘点文件、列出 series、推荐主三维 series，并写出标准清单
python scripts/confocal_io.py inspect input.lsm --output metadata_manifest.json

# 选定 series/channel/time 后导出标准化 ZYX .npy 和校准 sidecar
python scripts/confocal_io.py extract input.czi \
  --series 0 --channel 0 --time 0 \
  --output work/volume.npy
```

`extract` 支持可选的 `--z-range/--y-range/--x-range start:stop` 裁剪和 `--max-memory-gb` 输出大小保护；该检查在 backend 读取并裁剪数组之后、写盘之前执行，不限制 reader 解码多页容器时的峰值内存。输出 `.npy` 始终按 `(Z,Y,X)` 排列，旁边生成 `.metadata.json`，记录输入 SHA-256、backend 及版本、来源轴与来源空间 shape、所选 series/channel/time、dtype、shape、体素尺寸、校准状态、是否仍为三维和各轴裁剪索引。若输入是 2D，工具会写成 `(1,Y,X)`、设置 `is_3d=false`；正式三维分析仍应拒绝 Z=1 数据。

每个 series 和提取 sidecar 必须给出以下机器可读状态：

- `calibrated`：当前实现能明确解释物理单位和轴，且 X/Y/Z 都是正值；
- `partially_calibrated`：只有部分空间轴有有效校准；
- `calibration_unverified`：存在数值，但厂商库的轴顺序/单位需按已安装版本做样本级验证；
- `calibration_missing`：没有可用的完整校准值，或单位未知。

`quantification_ready` 只有在状态为 `calibrated` 且提取结果仍为三维时为 `true`。当前适配器只有在 reader API 能明确给出来源、顺序和单位时才把 LIF/ND2/CZI 标为 `calibrated`，并在 `calibration_basis` 记录依据：readlif 的 `(x,y,z)` 微米 scale、nd2 `VoxelSize(x,y,z)` 与 `axesCalibrated`、或 CZI `Scaling/Distance` 的 SI 米换算。无法解析或不完整的厂商值保持 `null` 和 `calibration_missing`；通用 BioIO/AICS reader 报告的尺寸先标为 `calibration_unverified`，需用已知尺寸样本核对后才能正式定量；人工确认依据和数值覆盖必须可审计。

`inspect --output` 和 `extract --output` 会拒绝把输出路径设为输入文件本身，避免任何后端或错误参数覆盖只读原始数据。原文件保护不能替代文件系统只读权限和独立输入哈希复核。

提取器只允许通过 `--channel/--time` 选择通道轴和时间轴，并自动压掉长度为 1 的其他非空间轴。通道轴优先使用 `C`；只有在 `tifffile`、`oiffile` 或 `nd2` 后端且不存在 `C` 时，才把作为样本轴的 `S` 兼容为通道。CZI 和通用 backend 的 `S` 不自动解释为通道，避免把 scene 轴误当 channel。负索引、超出 selected series 维度的 channel/time 索引、重复轴标签、请求了不存在的非零 channel/time 索引、或仍存在长度大于 1 的未选择非空间轴时会报错，不会静默取第 0 项、最后一项或把额外维度带入 `(Z,Y,X)` 输出。

先运行 `inspect`，再根据其 `recommended_series`、shape、axes 和 warnings 人工确认。推荐值只是选择辅助，不能替代对通道、拼接和缩略图的核对。

## 1. 文件盘点清单

为每个输入文件记录：

- 原始路径、大小、SHA-256、只读状态；
- 格式和读取库版本；
- 全部 series、axes、shape、dtype、压缩和分辨率层级；
- 通道数、通道名称/波长/伪彩信息；
- Z、时间、位置、拼接块和重复扫描信息；
- 影响荧光强度的示踪剂/染色批次、仪器、物镜、激光、曝光、增益/驻留时间和线平均；拍摄日期时间仅在多时间点、复扫、光漂白实验或用户要求时记录；
- series 语义：raw、deconvolved、merged、未融合 tile、thumbnail、macro、phase、重复处理副本；
- X/Y/Z 物理尺寸及单位，确认是否经过缩放；
- 强度范围、饱和比例、零值/缺失值；
- 主分析对象及排除的缩略图、macro 图、预览或辅助 series。

## 2. 常见格式

### LSM / TIFF / BigTIFF / OME-TIFF

- 用能读取元数据的库并通过 `series` 的 `axes、shape、dtype` 选择主体积，例如 `tifffile` 的 TIFF/LSM 接口。
- LSM 常把主图和缩略图作为不同 IFD/page 存放。page 奇偶、总数或文件内顺序都不是选择规则；以 series 语义、空间 shape、轴标签和元数据交叉核对。
- OME-TIFF 要读取轴类型和物理单位；不要把 channel、time 或 position 当作 Z。
- 若采用无损导出，保持位深、像素值和物理校准，并把导出文件与原文件哈希关联。不要用显示用 8-bit 预览替代定量源。

### 厂商容器（如 CZI、LIF、ND2 等）

- 优先使用厂商读取器或经验证的多格式显微镜库直接读取目标体积和元数据。`inspect` 会自动尝试已安装的对应 backend；缺失依赖不会崩溃，而会返回安装提示和其它可用 fallback。
- 记录所选 scene/position、time、channel 和 Z 层范围。若库的轴顺序与厂商界面不同，用一小块已知区域做值级核对。
- 同一容器可能同时保存 raw、deconvolved、merged、未融合 mosaic tile、phase、thumbnail 或重复处理副本。按名称、采集设置、尺寸、邻接几何和用户说明共同选择主体积；保留排除列表及理由。默认不能把处理和未处理副本混合统计，也不能把 mosaic 子块误作 Z。
- 体积超过可用内存时，允许按 Z 平面、tile 或输出网格流式读取。必须记录流式路径、每次读取的区域、内存策略、是否形成降采样 MIP、其物理间距/倍率，以及最终三维目标截面的读取方式。流式读取或降采样不得被描述为无损全分辨率导出。
- 无直接读取能力时，导出完整位深和校准的 TIFF/OME-TIFF；核对维数、强度直方图和体素尺寸后再分析。不要把压缩截图或屏幕导出用于定量。

当前内置适配：

| 格式 | 默认 backend | 安装依赖 | 备注 |
|---|---|---|---|
| LSM / TIFF / BigTIFF / OME-TIFF | `tifffile` | `pip install tifffile` | 识别 series axes/shape、LSM VoxelSize、OME PhysicalSize、ImageJ spacing |
| OIF / OIB | `oiffile` | `pip install oiffile` | axes 和校准需结合 comments 核对 |
| LIF | `readlif` | `pip install readlif` | 从 `dims` 读取 X/Y/Z/T/mosaic；scale 为 `(x,y,z)` 微米，Z 的负号表示扫描方向，间距取绝对值；mosaic 未融合时拒绝 ZYX 提取 |
| ND2 | `nd2` | `pip install nd2` | 稳健解析轴 enum；从 `VoxelSize(x,y,z)` 命名属性和 `axesCalibrated` 取得微米间距 |
| CZI | `aicspylibczi` | `pip install aicspylibczi` | 支持 4.x `get_dims_shape()` 与旧版 `get_dims()`；从 `Scaling/Items/Distance` 解析 X/Y/Z 米值并换算为微米；按 scene 生成 series |
| 其它容器 | `bioio` 或 `aicsimageio` | `pip install bioio` 或 `pip install aicsimageio` | 需要安装对应的 reader plugin；仍要检查轴和单位；AICSImage 当前仅暴露并提取 series 0，多 scene 用 BioIO 或分别导出 |

任何 backend 都遵循同一输出结构：

- `detected_format`、`backend`、`backend_version`；
- `file.path/size_bytes/sha256`；
- 每个 series 的 `axes/shape/dtype/spatial_shape_zyx/is_3d/z_planes/channels/timepoints/scenes/voxel_size_um`；
- `calibration_status`、`calibration_issues` 和可用的 `calibration_basis`；`scenes` 仅表示 scene 轴或明确的 scene 计数，不混入 `channels`；
- `recommended_series`；
- `warnings` 和 backend 尝试记录。

OME 和 ImageJ 物理尺寸只接受能明确换算为 µm 的单位；遇到无法识别的单位或 ImageJ 缺少单位时保留 `null`、写入 warning 并人工核对，不默认为 µm。LSM 或 OME 同时存在时，只使用非空的 LSM 校准值覆盖 OME 值。`extract` 遇到多个非空间轴、重复轴标签，或请求了不存在的非零 channel/time 索引时会拒绝读取，而不是静默选第 0 项或返回带有多余维度的数组。

若所有 backend 均不可用，先安装对应 reader。仍不可读时，在 Fiji/Bio-Formats 或厂商软件中导出完整位深、校准正确的 OME-TIFF；不要把“扩展名能打开”视为校准和轴语义已验证。

## 3. 轴、通道和多维数据

### 通道

- 根据标记、激发/发射信息、文件名或用户说明选择轴突通道。伪彩颜色不能单独证明通道身份。
- 不同通道在未验证前不得平均、相加或互相替代。若生物学目标是共定位或双通道交集，需单独定义判定，不沿用单通道流程。

### Z、时间和重复

- Z 是空间轴，必须有物理层间距；时间点和重复扫描不是额外的 Z 层。
- 若存在多个时间点，明确选取哪一个或如何独立分析每个时间点。不能静默在时间上做最大投影后当成一个 Z-stack。
- 多张重复曝光若用于降噪，使用明确的对齐和组合规则，并检查漂移。

### 拼接

- 优先使用带物理坐标的正式拼接和融合方法，检查重叠权重、拼接缝和重复计数区。
- 对未配准的 tiles，不直接拼接。先做配准/坐标核对并输出误差图；不能在重叠区重复统计同一结构。
- 单块边缘可能缺少完整组织带，必须进入 `valid` 掩膜，不能靠外推补成完整截面。

## 4. 物理单位与分辨率

- 统一将 X/Y/Z 尺寸换算为 µm，同时保存原始单位和数值。检查比例尺与图像物理尺寸是否一致。
- 缺少 Z 间距或 XY 校准且无法从可靠元数据恢复时，不能给出以 µm 为单位的正式距离和长度；可做像素/层索引的结构分析，但标记为不可换算并使用明确占位符。
- XY 与 Z 分辨率差异大时，平滑、邻接、局部峰邻域和体积阈值都要分别换算。一个各向同性“像素半径”在这里不成立。
- 插值、旋转或拉直可能过采样，但不提高光学分辨率。报告应区分原始分辨率和输出网格间距。

## 5. 强度、饱和与边界

- 8-bit、12-bit、16-bit 和浮点数据的强度尺度不同；原始增益、激光功率或曝光变化也改变数值。阈值必须在当前数据上确定，跨样本比较轴突计数，不默认比较原始强度。
- 检查通道在近零和最大值附近的堆积、饱和像素比例及其位置。饱和会压低峰间距并扩大亮区，不能通过平滑消除。
- 检查图像边缘、拼接边缘和视野缺口。边缘梯度不是生物信号；遮挡/缺失区域应进入无效掩膜。
- 保留原始强度用于定量；对数、γ、LUT 或分位数拉伸只用于预览显示，并在图中注明。
- 不同样本的示踪剂、染色、仪器响应、曝光和扫描历史会改变可见荧光强度。没有标准珠、稳定参考通道、经验证强度归一化或明确的同结构重复扫描时，`fluorescence_comparability=not_established`，不能比较跨样本绝对计数或原始强度。拍摄日期本身不是通用变量；只有明确的纵向复扫、T 时间序列或光漂白实验才分析时间与曝光累积。

## 6. 接入完成条件

在进入正式分割前，应能用一张带物理网格的概览图和一份元数据清单回答：

1. 哪一项是主三维通道，哪些 series 被排除，为什么；
2. X、Y、Z 分别对应哪个数组轴，体素尺寸和单位是什么；
3. 哪些区域因边界、拼接、饱和、缺失或辅助结构无效；
4. 神经的大致走向、工作带宽度和可能的损伤区域；
5. 若重采样或拼接，是否保存了可追溯的输入、映射和有效掩膜；
6. 主体积是否为 raw/merged series，哪些处理副本/tile/thumbnail 被排除；
7. 荧光归一化依据与 `fluorescence_comparability` 是否允许跨数据比较绝对值；若不允许，报告是否已把任务限定为各数据内部趋势/重采样相对形态或鲁棒性挑战集。拍摄日期仅作为可选实验历史，不设为通用必填项。

## 7. 大体积、`uint16` 与 CZI mosaic 的保真流式接口（v1.8）

全量读取后隐式升为 `float32`、全量 `int64` 直方图或把 `uint16` 转为 `uint8` 都不是可接受的通用接口。执行大体积或 mosaic 时应：

1. 先读 metadata，区分 `M=1` 已融合画布和 `M>1` 原始 mosaic；
2. `M>1` 按 Z 调用 reader 的物理 mosaic 支持（如 `aicspylibczi.read_mosaic`），单画布按 Z 调用 `read_image(Z=...)`；逐层断言 dtype 和 YX shape 未改变；
3. MIP、直方图、非零层计数和流式哈希按 Z 累积；`mip_max` 保持输入整数 dtype，显示才允许 8-bit 缩放；
4. 中心线拉直按 `s` 层插值，不创建全量 `float32` 原始卷；Otsu/阈值统计可从流式拉直子卷或分块统计得到；
5. 保存每 Z 的 dtype/min/max/shape、流式输出 SHA-256、内存策略、tile bounding boxes、重叠/缺口和 axis coverage；
6. 分块/流式结果与短序列全量读取实现做值级一致性测试；任何显式降位必须命名 preview，不得用于定量或阈值校准；
7. CZI `M>1 + uint16` 在正式定量前必须通过 tile 坐标、融合覆盖、位深和流式哈希审计。不能把单 tile canvas 当完整神经。

可执行参考：`scripts/streaming_confocal_io.py`。
