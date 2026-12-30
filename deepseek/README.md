# DeepSeek / 通用 harness 说明（v1.5.0）

[English](#english) | [中文](#chinese)

<a id="chinese"></a>
## 中文

`SYSTEM_PROMPT.md` 自包含 v1.5.0 的 `SKILL.md`、参考文件和脚本契约，不依赖 OpenAI 专有 API。将其导入支持 system prompt 的 DeepSeek harness；若 harness 能读取文件或运行 Python，同时提供 `confocal-axon-quantification/` 目录。

```text
严格使用 confocal-axon-quantification v1.5.0 prompt pack 分析以下共聚焦数据：
输入文件：
目标通道：
损伤原点（如有）：
距离序列：
最短合格长度（如有）：
输出目录：
```

<a id="english"></a>
## English

`SYSTEM_PROMPT.md` is self-contained for v1.5.0: it expands `SKILL.md`, reference documents, and script contracts without OpenAI-specific APIs. Import it into a DeepSeek harness that supports a system prompt; when file/Python tools are available, also expose the `confocal-axon-quantification/` directory.

```text
Use the confocal-axon-quantification v1.5.0 prompt pack to analyze this confocal dataset:
Input file:
Target channel:
Injury origin (if known):
Distance sequence:
Minimum qualified length (if specified):
Output directory:
```
