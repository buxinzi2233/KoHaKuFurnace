<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/lorafurnace-banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/lorafurnace-banner-light.svg" />
  <img alt="LoraFurnace — Unified Local LoRA Training Workbench" src="docs/assets/lorafurnace-banner-dark.svg" width="100%" />
</picture>

<br />

**面向 Anima、MOSS-Image 与 Qwen-Image-2.1 的本地 LoRA 训练与测试工作台**

在浏览器里完成数据整理、分桶预处理、参数编排、后台 GPU 队列监控与多倍率 A/B 对照出图。

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Vue 3.5](https://img.shields.io/badge/Vue-3.5-42b883?style=flat-square&logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![aiohttp](https://img.shields.io/badge/Backend-aiohttp-2C5BB4?style=flat-square&logo=aiohttp&logoColor=white)](https://docs.aiohttp.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-e0a42a?style=flat-square)](LICENSE)
[![Languages](https://img.shields.io/badge/UI%20%26%20Docs-中%20·%20EN%20·%20日%20·%20한-a9a0f2?style=flat-square)](docs/web-guide/README.md)

**简体中文** · [English](README.en.md) · [四语内置手册](docs/web-guide/README.md) · [快速安装](#快速安装) · [界面预览](#界面预览) · [问题反馈](https://github.com/buxinzi2233/LoraFurnace/issues)

</div>

---

## 为什么是 LoraFurnace？

**LoraFurnace** 基于开源训练引擎 [anima_lora](https://github.com/sorryhyun/anima_lora) 打造，完整保留底层高精度训练管线、配置链与 GPU 守护进程，并围绕 **Kohaku Gems** 设计语言重构为一套现代化本地 Web 工作台：

- **三条模型线统一工作流**：**Anima**、**MOSS-Image**、**Qwen-Image-2.1** 共用同一套导航壳层（`工作台 → 数据标注 → 数据预处理 → 训练配置 → 测试出图`），切换模型线无需重新适应界面。
- **守护进程持久化排队**：由独立 `anima_daemon` 串行管理 GPU 任务。支持预处理自动衔接训练、预约启动与实时 SSE 日志推送——关闭浏览器不影响训练，重连即可恢复进度与样图流。
- **开箱即用的轻量 Web 模式**：未安装 PyTorch 时也能秒开前端，随时编辑参数、校验配置、预览分桶尺寸与离线盘点本地模型目录。
- **深浅双色与四语内置指南**：提供深色/浅色主题与简体中文、English、日本語、한국어 完整界面与 20 篇图文并茂的内置手册，支持页内参数跳转与交互式架构图。
- **ComfyUI 资产零复制复用**：可在「模型管理」中直接指定外部模型根目录或单文件绑定，无需重复拷贝数十 GB 权重。

<div align="center">
  <img src="web/public/guide/05-train.png" alt="LoraFurnace 训练配置界面：支持 LoRA / T-LoRA / HydraLoRA 与实时硬件预设" width="96%" />
  <br />
  <sub>Anima 训练配置页 — 左侧一键切换模型线，顶栏切换硬件预设，底部固定操作栏支持独立队列或预处理联跑</sub>
</div>

---

## 三条模型线对比

三条模型线共享「数据标注」素材与 GPU 守护进程，各自的预处理缓存与训练产物严格隔离（不同底模的 LoRA 不可混用）：

| 模型线 | 标注格式 | 适配器与配方 | 典型显存起步 | 特色能力 | 手册 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Anima** | Danbooru 标签 `.txt` | LoRA / T-LoRA / HydraLoRA / REPA+AdaLN / σ 降分辨率 | 8–16 GB（`low_vram` / `default`） | EasyControl 条件微调、无损模型融合、Turbo 蒸馏与 Soup | [中文手册](docs/web-guide/cn/anima.md) |
| **MOSS-Image** | Layout-JSON / 文本描述 | LoRA / LoKr / LoHa（标准 / 选择性 / 自蒸馏） | 12–16 GB（默认 int8） | 文生图与配对图像编辑（i2i）、纯文本缓存重编 | [中文手册](docs/web-guide/cn/moss.md) |
| **Qwen-Image-2.1** | 自然语言 `.txt` | LoRA / LoKr / LoHa | 12–24 GB（`qwen_auto` 换块） | 32px 对齐尺寸预览、多倍率 A/B 对照画廊 | [中文手册](docs/web-guide/cn/qwen.md) |

---

## 界面预览

<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/01-workbench.png" alt="工作台首页与硬件遥测" />
      <br /><sub><b>工作台总览</b> · 模型就绪计数、最近任务与 GPU/CPU/RAM 实时读数</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/06-moss-light.png" alt="MOSS-Image 浅色主题训练页" />
      <br /><sub><b>MOSS-Image（浅色主题）</b> · 配方切换与参数键值实时提示</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/12-qwen-preprocess.png" alt="Qwen-Image-2.1 数据预处理" />
      <br /><sub><b>Qwen-Image-2.1 预处理</b> · 分辨率分布预览与仅重编文本缓存</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/11-console-samples-hw.png" alt="实时控制台、任务样图与紧凑硬件读数" />
      <br /><sub><b>实时控制台与样图流</b> · Loss/LR 跟踪、按任务筛选样图与显存监控</sub>
    </td>
  </tr>
</table>

<details>
<summary>展开查看更多页面：模型管理、数据标注、硬件预设、任务队列与模型融合</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/02-models.png" alt="模型目录与单文件绑定" />
      <br /><sub><b>模型管理</b> · 按包检测安装状态，支持绑定已有 ComfyUI 权重</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/03-curation-gallery.png" alt="数据标注图库" />
      <br /><sub><b>数据标注（anime_tools）</b> · 去重、补标、统一触发词并导出工作区</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/09-preset-manager.png" alt="硬件预设管理器" />
      <br /><sub><b>硬件预设管理</b> · 按模型线定制显存卸载、梯度检查点与 JSON 覆写</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/08-merge.png" alt="LoRA 无损融合" />
      <br /><sub><b>模型融合</b> · 将 LoRA / T-LoRA 按倍率烘焙进独立底模</sub>
    </td>
  </tr>
</table>
</details>

---

## 快速安装

### 环境要求

- **Python 3.13** 与 [**uv**](https://docs.astral.sh/uv/)
- **Node.js 20+** 与 [**pnpm**](https://pnpm.io/)
- **Git**（Linux / macOS 另需 `make`）
- 训练与推理需要匹配的 **NVIDIA CUDA**（或 Windows RDNA 4 ROCm）驱动与本地模型权重

### Linux / macOS

```bash
git clone https://github.com/buxinzi2233/LoraFurnace.git
cd LoraFurnace

# 1. 自动识别显卡并同步 Python / PyTorch 依赖（切勿直接裸跑 uv sync）
make sync

# 2. 安装并构建 Vue 3 前端
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..

# 3. 启动 LoraFurnace（默认监听 http://127.0.0.1:7865/）
make gui
```

### Windows (PowerShell)

```powershell
git clone https://github.com/buxinzi2233/LoraFurnace.git
cd LoraFurnace

py -3.13 tasks.py sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m gui
```

### 常用启动选项

```bash
make gui                                                      # 沿用上次选择的模型线
make gui LINE=moss                                            # 启动时直接进入 MOSS-Image
make gui LINE=qwen                                            # 启动时直接进入 Qwen-Image-2.1
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser  # 局域网 / 云主机无头模式
```

> [!WARNING]
> **关于更新与依赖同步**
> 1. 始终使用 `make sync`（Windows 为 `py -3.13 tasks.py sync`）维护 Python 环境；直接运行 `uv sync` 会把定制的 FlashAttention / CUDA 组合回退为默认轮子。
> 2. 更新 LoraFurnace 请从本仓库拉取最新代码并重新在 `web/` 执行 `pnpm build`。仓库内继承自上游的 `install.sh`、`install.ps1` 与 `make update` 仍指向原训练器仓库，直接执行可能覆盖本工作台前端。
> 3. 工作台具备读取本地文件与提交主机 GPU 任务的权限，本机使用请保持默认 `127.0.0.1` 监听；开放 `0.0.0.0` 时务必做好访问隔离。

---

## 10 分钟跑通第一份 LoRA

1. **准备模型**：启动后打开 `http://127.0.0.1:7865/`，在左上角 **LoraFurnace** 下方选择模型线，进入「模型管理」下载缺失权重或绑定已有 ComfyUI 路径（受限模型需先在主机执行 `hf auth login`）。
2. **整理与标注**：在「数据标注」扫描素材目录，去重、补齐标签并统一触发词，点击**导出工作区**（建议额外留出 2–3 条未参与训练的提示词用于泛化测试）。
3. **预处理与训练**：在「数据预处理」预览分桶/对齐尺寸并生成缓存；随后在「训练配置」选择硬件预设、适配器与独立输出名，直接**开始训练**，或使用**预处理并训练**自动排队衔接。
4. **对照验收**：前往「任务队列」与底部控制台观察 Loss、显存与周期样图；训练结束后在「测试出图」固定提示词与种子，逐个对比底模与不同轮次检查点。

完整图文步骤请直接阅读内置「训练指南」，或查阅 [四语 Web 手册总目录](docs/web-guide/README.md)。

---

## 架构概览

```mermaid
flowchart LR
  Browser["浏览器 · Vue 3 + Pinia<br/>Kohaku Gems UI"] -->|"REST / SSE"| Server["aiohttp Web 服务<br/>gui/web/ (127.0.0.1:7865)"]
  Server -->|"配置 / 模型探针 / 手册"| Files["configs/ · docs/web-guide/<br/>models/ · anime_tools"]
  Server -->|"提交 / 查询 / 取消"| Daemon["anima_daemon<br/>持久化 FIFO GPU 队列"]
  Daemon -->|"子进程调度"| Workers["GPU Worker (PyTorch)<br/>Anima · MOSS · Qwen"]
  Workers -->|"stdout.log / progress.jsonl"| Server
```

| 层级 | 目录 | 职责说明 |
| :--- | :--- | :--- |
| **前端应用** | `web/` | Vue 3.5 + TypeScript + Pinia + Vite，Kohaku Gems 设计系统与 75 项前端守卫测试 |
| **Web 后端** | `gui/web/`、`gui/core/` | 无 PyTorch/Qt 依赖的轻量 aiohttp API、配置合并、模型路径解析与 SSE 推送 |
| **任务守护进程** | `anima_daemon/` | 脱离浏览器生命周期的 GPU 任务队列、预约执行与日志落盘 |
| **模型训练引擎** | `library/`、`networks/`、`scripts/` | Anima、MOSS-Image、Qwen-Image-2.1 各自的预处理、训练与推理核心 |
| **四语文档资产** | `docs/web-guide/`、`web/public/guide/` | 中 / 英 / 日 / 韩五册完整图文指南与 20 张脱敏界面截图 |

---

## 四语文档导航

| 语言 | 快速入门 | Anima | MOSS-Image | Qwen-Image-2.1 | 架构与 CLI |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **简体中文** | [第一份 LoRA](docs/web-guide/cn/quickstart.md) | [完全手册 I](docs/web-guide/cn/anima.md) | [完全手册 II](docs/web-guide/cn/moss.md) | [完全手册 III](docs/web-guide/cn/qwen.md) | [附录 IV](docs/web-guide/cn/architecture.md) |
| **English** | [Your first LoRA](docs/web-guide/en/quickstart.md) | [Rulebook I](docs/web-guide/en/anima.md) | [Rulebook II](docs/web-guide/en/moss.md) | [Rulebook III](docs/web-guide/en/qwen.md) | [Appendix IV](docs/web-guide/en/architecture.md) |
| **日本語** | [初めての LoRA](docs/web-guide/ja/quickstart.md) | [ガイド I](docs/web-guide/ja/anima.md) | [ガイド II](docs/web-guide/ja/moss.md) | [ガイド III](docs/web-guide/ja/qwen.md) | [付録 IV](docs/web-guide/ja/architecture.md) |
| **한국어** | [첫 LoRA 학습](docs/web-guide/ko/quickstart.md) | [안내서 I](docs/web-guide/ko/anima.md) | [안내서 II](docs/web-guide/ko/moss.md) | [안내서 III](docs/web-guide/ko/qwen.md) | [부록 IV](docs/web-guide/ko/architecture.md) |

---

## 常见问题排查

| 现象 | 排查与解决 |
| :--- | :--- |
| 打开页面提示缺少 `web/dist/index.html` | 进入 `web/` 目录执行 `pnpm install --frozen-lockfile && pnpm build`，刷新浏览器即可。 |
| 首页提示「轻量 Web 模式（未安装 PyTorch）」 | 轻量模式仅可编辑配置和检查模型。执行训练前请在仓库根目录运行 `make sync`，并确认服务与守护进程共用 `.venv`。 |
| 本地已有模型文件但页面显示缺失 | 打开「模型管理」核对自定义模型根目录或单文件绑定路径；单项绑定优先级高于根目录。 |
| 任务一直处于排队等待 | 在「任务队列」检查队列是否被暂停、是否设置了预约时间、前置缓存任务是否报错，并展开控制台查看日志末尾。 |
| 修改前端代码后页面未变化 | 开发联调请在 `web/` 启动 `pnpm dev`（自动代理 `/api` 到 `7865`）；生产服务需重新 `pnpm build`。 |

---

## 开发与贡献

欢迎提交 Bug 报告、功能建议与 Pull Request，请先阅读 [贡献指南 (CONTRIBUTING.md)](CONTRIBUTING.md) 与 [安全说明 (SECURITY.md)](SECURITY.md)。

```bash
# 前端开发热更新（后端运行在 127.0.0.1:7865）
cd web && pnpm dev

# 完整前端与 Web API 验证
cd web && pnpm typecheck && pnpm test && pnpm build
cd .. && .venv/bin/python -m pytest tests/test_web_api.py -q
```

---

<details>
<summary><b>上游训练引擎技术特性与参考索引（源自 anima_lora，非本分支独立复测）</b></summary>

### 核心速度与精度优化

上游在 RTX 5070 Ti 上以 Rank 32、1024² 分辨率测得的参考数据：

| 模型线 | 速度 | 峰值显存 | 相比纯 bf16 的预测误差 |
| :--- | :--- | :--- | :--- |
| **Anima**（bf16 blocks + fp32 stream） | 0.52 s/image | 14.7 GB | [降低 3–5×](docs/anima/optimizations/fp32_stream.md) |
| **MOSS-Image**（int8 blocks + fp32 stream） | [0.86 s/step](docs/moss/optimization/training_step.md) | 12.8 GB | [最高降低 1.7×](docs/moss/optimization/int8.md#accuracy) |

- **默认启用**：[SVD-Down LoRA 初始化](docs/anima/methods/svd-down-lora.md)、[T-LoRA 时间步秩掩码](docs/anima/methods/timestep_mask.md)、[Adam 通道缩放](docs/anima/optimizations/channel_scaling.md)、[原生比例自由分桶](docs/anima/optimizations/for_compile.md)、[AdaLN 低秩增量](docs/anima/methods/adaln.md)、[CJK 词表扩展](docs/anima/methods/cjk_vocab_pack.md)。
- **推理增强栈**（[总览](docs/anima/inference/README.md)）：[Spectrum 特征预测加速](docs/inference/spectrum.md)、[SMC-CFG](docs/anima/inference/smc_cfg.md)、[Modulation Guidance](docs/anima/inference/mod-guidance.md)、[SPD 多分辨率渐进采样](docs/anima/inference/spd.md)、[Embedding Inversion](docs/anima/inference/invert.md)。
- **训练扩展栈**：[HydraLoRA](docs/anima/methods/hydra-lora.md)、[Turbo 少步蒸馏](docs/anima/methods/turbo.md)、[EasyControl](docs/anima/experimental/easycontrol.md)。
- **更多底层文档**：[技术文档总索引](docs/README.md) · [训练参数参考](docs/anima/guidelines/training.md) · [推理参数参考](docs/anima/guidelines/inference.md) · [结构图示](docs/anima/structure_images/) · [结构走读](docs/anima/structure/)。

</details>

---

## 致谢与许可证

- **工具链与工作台代码**：采用 [MIT License](LICENSE) 开源。
- **上游致谢**：训练引擎源自 [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora)，部分基础组件衍生自 [kohya-ss/sd-scripts](https://github.com/kohya-ss/sd-scripts)（[Apache License 2.0](LICENSE-APACHE)），完整修改与归属声明见 [NOTICE](NOTICE)。
- **底模权重条款**：Anima / CircleStone 基础模型权重受 **CircleStone Labs Non-Commercial License v1.0** 约束，本仓库不改变原权重许可；基于其训练的 LoRA、微调与融合模型仍需遵守原非商业协议，详见 [NOTICE](NOTICE)。
