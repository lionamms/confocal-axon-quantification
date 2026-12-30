# DeepSeek / 通用 harness 安装说明（v1.7.1）

本目录提供不依赖 Codex `skill-installer` 的通用 prompt pack。它不能保证所有名为 DeepSeek 的 harness 都能自动发现；安装方式取决于 harness 是否支持 system prompt、自定义 Agent、知识文件或原生 plugin manifest。

## 文件

- `SYSTEM_PROMPT.md`：v1.7.1 自包含版本，已展开 `SKILL.md`、全部六个参考文件和脚本契约；只支持单段系统提示时使用这个文件。
- 主 skill 目录中的 `references/` 和 `scripts/` 是权威版本；harness 支持文件读取或 Python 工具时优先同时提供。脚本包括 `confocal_io.py`、`auto_injury.py`、`injury_annotation.py`、`direction_regression.py` 和 `robustness_eval.py`。

## 安装

### 自定义 Agent 或系统提示

1. 打开 DeepSeek harness 的 Agent、System Prompt 或 Instructions 设置。
2. 导入 `SYSTEM_PROMPT.md`，或将其完整内容粘贴到系统提示区域。
3. 确认 harness 允许读取输入数据、运行代码并写入文件。

### 文件或知识库模式

如果 harness 支持项目知识文件，可将整个目录加入其知识源，并把 `SYSTEM_PROMPT.md` 设为入口文档。

### 原生 plugin 或 manifest 模式

如果 harness 要求 `manifest.json`、`agent.yaml` 或其它包清单，请使用该 harness 官方文档或已有 skill 示例中的 schema。本目录没有假设一个不存在的 DeepSeek 通用 manifest。

## 调用

加载 prompt 后，用普通语言描述分析任务：

```text
严格使用 confocal-axon-quantification prompt pack 分析以下共聚焦数据：

文件路径：
目标通道：
损伤原点：
距离序列：
最短合格长度：
输出目录：
```

如果只提供原始数据路径和实验目标，prompt 会先要求盘点格式、轴、通道、物理校准和有效区域。原始文件没有人工颜色标记时，可使用无标记自动模式计算中心线、方向、损伤原点和置信度；MIP 只作几何证据，最终计数仍由原始三维体积完成。

## 能力要求

该 prompt pack 只提供方法指令。真正完成分析还要求 harness 能：

- 读取 LSM、TIFF、OME-TIFF 或经无损导出的三维共聚焦数据；
- 运行 Python 或等价分析程序；
- 查看质控图像；
- 写入分析配置、表格、图像和报告；
- 提供足够的 CPU、内存和磁盘空间。

只有聊天能力而没有文件或代码工具的 harness，只能用于方案讨论，不能执行正式三维定量。
