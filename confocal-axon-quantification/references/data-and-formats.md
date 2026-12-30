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

`extract` 支持可选的 `--z-range/--y-range/--x-range start:stop` 裁剪和 `--max-memory-gb` 内存保护。输出 `.npy` 始终按 `(Z,Y,X)` 排列，旁边生成 `.metadata.json`，记录原始路径、backend、所选 series/channel/time、dtype、shape 和体素尺寸。若输入是 2D，工具会写成 `(1,Y,X)` 并明确标记；正式三维分析仍应拒绝 Z=1 数据。

先运行 `inspect`，再根据其 `recommended_series`、shape、axes 和 warnings 人工确认。推荐值只是选择辅助，不能替代对通道、拼接和缩略图的核对。

## 1. 文件盘点清单

为每个输入文件记录：

- 原始路径、大小、SHA-256、只读状态；
- 格式和读取库版本；
- 全部 series、axes、shape、dtype、压缩和分辨率层级；
- 通道数、通道名称/波长/伪彩信息；
- Z、时间、位置、拼接块和重复扫描信息；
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
- 无直接读取能力时，导出完整位深和校准的 TIFF/OME-TIFF；核对维数、强度直方图和体素尺寸后再分析。不要把压缩截图或屏幕导出用于定量。

当前内置适配：

| 格式 | 默认 backend | 安装依赖 | 备注 |
|---|---|---|---|
| LSM / TIFF / BigTIFF / OME-TIFF | `tifffile` | `pip install tifffile` | 识别 series axes/shape、LSM VoxelSize、OME PhysicalSize、ImageJ spacing |
| OIF / OIB | `oiffile` | `pip install oiffile` | axes 和校准需结合 comments 核对 |
| LIF | `readlif` | `pip install readlif` | 核对 scale 的单位和轴顺序 |
| ND2 | `nd2` | `pip install nd2` | 核对 `voxel_size()` 的顺序和单位 |
| CZI | `aicspylibczi` | `pip install aicspylibczi` | scene/channel/position 可从 dimensions 读取；物理缩放需检查元数据 XML |
| 其它容器 | `bioio` 或 `aicsimageio` | `pip install bioio` 或 `pip install aicsimageio` | 需要安装对应的 reader plugin；仍要检查轴和单位 |

任何 backend 都遵循同一输出结构：

- `detected_format`、`backend`、`backend_version`；
- `file.path/size_bytes/sha256`；
- 每个 series 的 `axes/shape/dtype/spatial_shape_zyx/is_3d/z_planes/channels/timepoints/voxel_size_um`；
- `recommended_series`；
- `warnings` 和 backend 尝试记录。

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

## 6. 接入完成条件

在进入正式分割前，应能用一张带物理网格的概览图和一份元数据清单回答：

1. 哪一项是主三维通道，哪些 series 被排除，为什么；
2. X、Y、Z 分别对应哪个数组轴，体素尺寸和单位是什么；
3. 哪些区域因边界、拼接、饱和、缺失或辅助结构无效；
4. 神经的大致走向、工作带宽度和可能的损伤区域；
5. 若重采样或拼接，是否保存了可追溯的输入、映射和有效掩膜。
