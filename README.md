# confocal-axon-quantification

面向弯曲神经三维共聚焦 Z-stack 的再生轴突定量分析 skill。它规定如何根据物理弧长拉直神经、建立三维信号、分割合格结构、在目标截面计数，并输出参数敏感性和可追溯质控。

项目采用双格式发布：

- **Codex skill**：保留 `SKILL.md + references/` 的渐进披露结构；
- **DeepSeek prompt pack**：把完整方法合并为单个 `SYSTEM_PROMPT.md`，适用于支持自定义系统提示或 Agent 的 DeepSeek harness。

该 package 是可迁移的方法规范，不包含原始显微镜数据，也不绑定特定样本的强度阈值、体素尺寸或最短长度。

从 `v1.3.0` 起，skill 附带 `scripts/confocal_io.py`，用于盘点多格式共聚焦文件、标准化 series 元数据并提取 calibrated `(Z,Y,X)` 体积。直接支持 LSM/TIFF/OME-TIFF；CZI、LIF、ND2、OIF/OIB 和通用 BioIO/AICS 容器通过可选 backend 适配。

## 适用边界

- 适用于具有真实 Z 维度、物理体素尺寸和可用通道信息的 LSM、TIFF、OME-TIFF 或其它共聚焦体积数据。
- 最终计数单位是“合格三维信号支撑的截面交点数”，不是二维 MIP 峰数，也不是简单的三维连通域数量。
- 只有 MIP、单张切片或缺少物理校准的数据不能用于正式微米级定量。

完整方法入口见 [SKILL.md](confocal-axon-quantification/SKILL.md)。

## Codex 安装

使用 `skill-installer`：

```powershell
python <skill-installer路径>\scripts\install-skill-from-github.py `
  --repo lionamms/confocal-axon-quantification `
  --path confocal-axon-quantification `
  --ref v1.3.0
```

也可以手动克隆并复制：

```powershell
git clone --branch v1.3.0 `
  https://github.com/lionamms/confocal-axon-quantification.git `
  confocal-axon-quantification-repo
Copy-Item `
  .\confocal-axon-quantification-repo\confocal-axon-quantification `
  "$HOME\.codex\skills\confocal-axon-quantification" `
  -Recurse
```

安装后，skill 会在下一轮对话中可用。

## DeepSeek harness 安装

DeepSeek 模型本身不安装 skill；是否支持自动发现取决于具体 harness。项目提供不依赖 Codex 机制的通用 prompt pack：

- 单文件版本：[deepseek/SYSTEM_PROMPT.md](deepseek/SYSTEM_PROMPT.md)
- 安装说明：[deepseek/README.md](deepseek/README.md)
- Release 压缩包：[confocal-axon-quantification-deepseek-v1.3.0.zip](https://github.com/lionamms/confocal-axon-quantification/releases/download/v1.3.0/confocal-axon-quantification-deepseek-v1.3.0.zip)

如果 harness 支持自定义 Agent 或 system prompt，可将 `SYSTEM_PROMPT.md` 导入或粘贴到对应配置中。若 harness 只支持多文件知识库，可把 Release 压缩包中的 `references/` 一并加入。若 harness 使用自己的 plugin/manifest 规范，仍需按该 harness 的 schema 添加原生适配文件；本仓库不伪造未经验证的 manifest。

## 使用

Codex 中：

```text
使用 $confocal-axon-quantification 分析以下共聚焦数据：

文件路径：
目标通道：
损伤原点：坐标 / ROI / 独立标记通道 / 按强度下降推断
距离序列：是否包含 0 µm，以及间隔
中心线来源：
最短合格长度：
输出目录：
```

DeepSeek harness 中可使用普通语言触发已加载的 prompt：

```text
严格使用 confocal-axon-quantification prompt pack 分析以下共聚焦数据：

文件路径：
目标通道：
损伤原点：
距离序列：
最短合格长度：
输出目录：
```

不知道全部参数时，只需提供原始文件路径和实验目标。skill 会先检查格式、series、轴、通道、体素尺寸、强度范围和有效区域，再确定哪些信息必须由用户补充。

## 主要交付

正式分析应生成：

- 数据与参数配置；
- 多格式元数据清单和标准化 calibrated 体积；
- 三维对象和全部候选交点表；
- 每个距离的强目标、弱滞回恢复、短轨迹、无强种子、边界、拒绝和模糊候选漏斗；
- 目标截面峰/脊线去混合、鞍部显著性、表观宽度和粗细分层审计；
- 每个距离的计数及参数敏感性包络；
- 原始概览、拉直图、损伤原点依据和逐截面质控；
- 说明计数定义、分支规则、长度过滤、不确定性和范围限制的分析摘要。

去混合和轨迹追踪规则见 [deblending-and-audit.md](confocal-axon-quantification/references/deblending-and-audit.md)，输出字段与质控要求见 [qc-and-reporting.md](confocal-axon-quantification/references/qc-and-reporting.md)。

## 多格式读取

```bash
python confocal-axon-quantification/scripts/confocal_io.py inspect input.lsm \
  --output metadata_manifest.json

python confocal-axon-quantification/scripts/confocal_io.py extract input.czi \
  --series 0 --channel 0 --time 0 \
  --output work/volume.npy
```

`inspect` 返回格式、reader 版本、全部 series、axes、shape、dtype、体素尺寸、通道数和推荐三维 series。`extract` 输出 `(Z,Y,X)` `.npy` 及校准 sidecar。可选 reader 缺失时会返回安装提示，不会静默猜轴或单位。

## 数据与隐私

不要把以下内容提交到公开仓库：

- 未公开的原始或派生显微图像；
- 临床样本、患者、动物或实验记录标识；
- 个人目录、内网地址、访问令牌或密码。

仓库的 `.gitignore` 默认排除常见原始显微镜格式和本地工作目录，但提交前仍应人工检查暂存内容。

## 版本与变更

当前发布版本为 `v1.3.0`。版本遵循语义化规则：新增方法层或兼容格式提升 minor 版本，不兼容的输入输出或契约变化提升 major 版本，文档和元数据修复使用 patch 版本。

变更记录见 [CHANGELOG.md](CHANGELOG.md)，引用信息见 [CITATION.cff](CITATION.cff)。

## 许可证

本仓库采用 [MIT License](LICENSE)。
