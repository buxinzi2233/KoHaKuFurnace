# KoHaKuFurnace · Web 手册 / Web handbook

[安装与启动 / Setup](../../README.md) · [界面截图 / Screenshots](../../web/public/guide/) · [技术文档 / Technical references](../README.md)

| 语言 | 从这里开始 | 模型手册 I | 模型手册 II | 模型手册 III | 附录 IV |
| --- | --- | --- | --- | --- | --- |
| 简体中文 | [第一份 LoRA](cn/quickstart.md) | [Anima](cn/anima.md) | [MOSS-Image](cn/moss.md) | [Qwen-Image-2.1](cn/qwen.md) | [架构、队列与 CLI](cn/architecture.md) |
| English | [Your first LoRA](en/quickstart.md) | [Anima](en/anima.md) | [MOSS-Image](en/moss.md) | [Qwen-Image-2.1](en/qwen.md) | [Architecture, queue & CLI](en/architecture.md) |
| 日本語 | [初めての LoRA](ja/quickstart.md) | [Anima](ja/anima.md) | [MOSS-Image](ja/moss.md) | [Qwen-Image-2.1](ja/qwen.md) | [構成・キュー・CLI](ja/architecture.md) |
| 한국어 | [첫 LoRA 학습](ko/quickstart.md) | [Anima](ko/anima.md) | [MOSS-Image](ko/moss.md) | [Qwen-Image-2.1](ko/qwen.md) | [시스템 구성과 CLI](ko/architecture.md) |

## 在工作台里阅读

启动服务后，打开 **训练指南**，或访问 `http://127.0.0.1:7865/guidebook?book=quickstart`。从顶栏切换语言，在目录中选择章节。文中的页面链接会进入本机工作台，图示、截图和参数跳转在这里显示完整。

- **刚装好**：看入门第 2 节，先核对模型路径和缓存数，再选对应模型手册。
- **换了底模**：沿用原图前先确认标注格式。为每条模型线选独立的缓存和输出目录。
- **任务没有进展**：在任务队列按 ID 打开日志。看附录的队列章节，区分等待、暂停和失败，避免重复提交。
- **比较训练结果**：固定提示词、种子、尺寸和采样设置，先保存一张底模结果，再逐个切换检查点。

## Reading in the app

Open **Guidebook** after starting the local server. Choose a language from the top bar. The Markdown files above are the source for the in-app reader. Page links, diagrams and `/guide/` images resolve inside the workbench. On GitHub, use the [screenshot gallery](../../web/public/guide/) for the illustrations.
