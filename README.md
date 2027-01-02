<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/kohakufurnace-banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/kohakufurnace-banner-light.svg" />
  <img alt="KoHaKuFurnace — Unified Local LoRA Training Workbench" src="docs/assets/kohakufurnace-banner-dark.svg" width="100%" />
</picture>

<br />

**面向 Anima、MOSS-Image 与 Qwen-Image-2.1 的本地 LoRA 训练与测试工作台**

在浏览器里一站式完成数据整理、分桶/对齐预处理、参数编排、后台 GPU 持久化队列、实时监控与多倍率 A/B 对照出图。

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Vue 3.5](https://img.shields.io/badge/Vue-3.5-42b883?style=flat-square&logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![aiohttp](https://img.shields.io/badge/Backend-aiohttp-2C5BB4?style=flat-square&logo=aiohttp&logoColor=white)](https://docs.aiohttp.org/)
[![Code License: MIT](https://img.shields.io/badge/Code%20License-MIT-e0a42a?style=flat-square)](LICENSE)
[![Derived Code: Apache 2.0](https://img.shields.io/badge/Derived%20Code-Apache%202.0-5a4fcf?style=flat-square)](LICENSE-APACHE)
[![UI & Assets: KohakuTerrarium](https://img.shields.io/badge/KohakuTerrarium-v1.0%20%7C%20CC%20BY%204.0%20%2F%20NC--SA%204.0-a57eae?style=flat-square)](LICENSE-KOHAKUTERRARIUM)
[![UI & Docs](https://img.shields.io/badge/UI%20%26%20Docs-中%20%7C%20EN%20%7C%20日%20%7C%20한-4c9989?style=flat-square)](docs/web-guide/README.md)

**简体中文** · [English](README.en.md) · [快速安装](#快速安装与启动) · [模型线规格](#三条模型线技术规格对比) · [硬件预设](#硬件预设与显存档位) · [Web API](#web-rest--sse-api-概览) · [四语手册](docs/web-guide/README.md) · [许可证详解](#许可证衍生物边界与第三方归属)

</div>

---

## 目录

- [为什么是 KoHaKuFurnace？](#为什么是-kohakufurnace)
- [三条模型线技术规格对比](#三条模型线技术规格对比)
- [界面预览](#界面预览)
- [快速安装与启动](#快速安装与启动)
- [硬件预设与显存档位](#硬件预设与显存档位)
- [模型目录、环境变量与本地路径复用](#模型目录环境变量与本地路径复用)
- [10 分钟跑通第一份 LoRA 与流水线排队](#10-分钟跑通第一份-lora-与流水线排队)
- [系统架构、目录结构与配置持久化](#系统架构目录结构与配置持久化)
- [Web REST / SSE API 概览](#web-rest--sse-api-概览)
- [CLI / `make` 与 MCP 接入](#cli--make-与-mcp-接入)
- [四语内置手册导航](#四语内置手册导航)
- [常见问题排查](#常见问题排查)
- [开发、测试与贡献](#开发测试与贡献)
- [上游训练引擎技术特性与参考索引](#上游训练引擎技术特性与参考索引)
- [许可证、衍生物边界与第三方归属](#许可证衍生物边界与第三方归属)

---

## 为什么是 KoHaKuFurnace？

**KoHaKuFurnace** 基于开源训练引擎 [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora) 打造，完整保留底层高精度训练管线、配置链与 GPU 守护进程，并严格遵循 **Kohaku Gems** 设计语言重构为统一、克制、面向日常高频操作的本地 Web 工作台：

- **三条模型线统一工作流**：**Anima**、**MOSS-Image**、**Qwen-Image-2.1** 共用同一套导航壳层（`工作台 → 数据标注 → 数据预处理 → 训练配置 → 测试出图`）与 **21 个功能视图**，切换底模无需重新适应界面结构。
- **守护进程持久化 FIFO 队列**：独立 `anima_daemon` 脱离浏览器生命周期管理 GPU 任务，支持预处理自动衔接训练（链式流水线）、`not_before` 预约启动、可释放显存的暂停/恢复（`release_model`）、实时 SSE 日志与 Loss/LR 指标推送。
- **轻量 Web 模式（无 PyTorch）**：未安装 PyTorch 时也能秒开前端，随时编辑参数、校验 TOML、预览分桶/对齐尺寸以及离线盘点本地模型目录。
- **深浅双色、四语界面与 20 篇内置手册**：遵循暖石色底与七种宝石语义令牌（深色/浅色双主题），完整覆盖简体中文、English、日本語、한국어 界面与图文指南，支持页内参数定位、交互式架构图、`prefers-reduced-motion` 以及 19 位 KohakuTerrarium 龙娘伴侣角色（可在设置中按模型线或逐页切换）。
- **ComfyUI 资产零复制复用**：支持在「模型管理」中指定外部模型根目录或单文件绑定，无需重复拷贝数十 GB 的底模权重。

<div align="center">
  <img src="web/public/guide/05-train.png" alt="KoHaKuFurnace Anima 训练配置界面" width="96%" />
  <br />
  <sub>Anima 训练配置页：左侧一键切换三条模型线，顶栏切换硬件预设，底部固定操作栏支持直接提交、定时排队或预处理联跑</sub>
</div>

---

## 三条模型线技术规格对比

三条模型线共享「数据标注（`anime_tools`）」与 `anima_daemon` 队列，但各自的缓存格式、架构约束与输出目录**严格隔离**（不同底模的 LoRA 不可混用，仓库内也通过 `tests/test_moss_boundary.py` 与 `tests/test_qwen21_boundary.py` 强制约束边界）：

| 维度 | Anima | MOSS-Image | Qwen-Image-2.1 |
| :--- | :--- | :--- | :--- |
| **底层架构** | DiT Flow Matching（28 块基础版；40 块 Anima-2.9B 衍生版） | 5B 单流 DiT（固定 42 块） | 固定 32 块 `transformer_blocks`（无 Guidance Embedding） |
| **文本编码器 (TE)** | Qwen3-0.6B + `llm_adapter`（可选 CJK 词表扩展包） | 冻结 Qwen3.5-9B（默认 `int8` W8A8，可选 `fp8` / `bf16`） | Qwen3-VL（随 Diffusers 目录加载） |
| **TE 填充规则** | **必须最大长度补零**（修剪会导致黑图） | **严禁补零**（逐条按真实长度编码，避免 GDN 层异常与 RoPE 偏移） | **严禁补零**（使用 `encoder_hidden_states_mask` 屏蔽） |
| **VAE 与潜变量形状** | Qwen-Image VAE（3 通道），5D `(B, C, T=1, H, W)` | FLUX.2 VAE（32ch 2×2 patch），4D packed `(B, 128, H/16, W/16)` | 4 通道 RGBA VAE（`z_dim=64`, `/16`），packed 3D `(B, T, 64)` |
| **尺寸与分桶规则** | 原生比例自由分桶（`EDGE_TOKEN_BANDS`，边长 512–1536） | 原生比例，长宽均为 **16 的倍数** | 原生比例 `calculate_dimensions(res², aspect)`，长宽均为 **32 的倍数**（不裁剪） |
| **推荐标注格式** | Danbooru 标签 `.txt`（支持尾部位置子句与 OCR 子句） | Layout-JSON / 文本描述（支持 `prompt_tail` 与韩文 `token_split`） | 完整自然语言画面描述 `.txt` |
| **适配器与配方** | LoRA / T-LoRA / HydraLoRA / REPA+AdaLN / σ 降分辨率 / EasyControl / Turbo / Soup | LoRA / LoKr / LoHa（标准 / 选择性 `lora_selective` / 自蒸馏 `selfdistill`）及 i2i 配对编辑 | LoRA / LoKr / LoHa（支持 `kaiming` / `weight_svd` 与 `lokr` factor） |
| **配置方式** | `base.toml → presets.toml → methods/<m>.toml → CLI` 链式合并 | 平铺 `--config <file.toml>`（`field default → TOML → CLI`） | 纯参数旗标（单一真源 `library/qwen21/requests.py`） |
| **默认采样约定** | 常规 CFG；Euler Shift 3 等 | 默认 ER-SDE、Shift 5（吸附训练网格 σ）、CFG 3（无条件分支跳过第 22 块） | `true_cfg_scale` 默认 **1.0**（>1 每步额外多一次前向） |
| **缓存目录** | `post_image_dataset/lora/` | `post_image_dataset/moss[/<set>]/`（扁平两文件/图） | `output/qwen21/cache/`（扁平 `{stem}` 键，严禁重名） |
| **产物目录** | `output/` | `output/ckpt_moss/`（i2i：`output/ckpt_moss_i2i/`） | `output/qwen21/` |
| **典型显存起步** | 8–16 GB（`low_vram` / `default`） | 8–16 GB（默认 int8，`moss_low_vram` 换块） | 12–24 GB（`qwen_auto` 自动换块） |
| **内置完全手册** | [Anima 完全手册](docs/web-guide/cn/anima.md) | [MOSS-Image 完全手册](docs/web-guide/cn/moss.md) | [Qwen-Image-2.1 完全手册](docs/web-guide/cn/qwen.md) |

---

## 界面预览

<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/01-workbench.png" alt="工作台总览" />
      <br /><sub><b>工作台总览</b>：模型就绪计数、最近任务与 GPU/CPU/RAM 实时遥测</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/06-moss-light.png" alt="MOSS-Image 浅色主题训练页" />
      <br /><sub><b>MOSS-Image（浅色主题）</b>：配方切换、参数键值提示与固定操作栏</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/12-qwen-preprocess.png" alt="Qwen-Image-2.1 数据预处理" />
      <br /><sub><b>Qwen-Image-2.1 数据预处理</b>：32px 对齐分布预览与仅重编文本缓存</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/11-console-samples-hw.png" alt="实时控制台、样图与硬件监控" />
      <br /><sub><b>实时控制台与样图流</b>：Loss/LR 曲线、按任务筛选样图与紧凑显存读数</sub>
    </td>
  </tr>
</table>

<details>
<summary>展开查看更多页面截图（模型管理、数据标注、硬件预设、定时队列、融合、EasyControl 与 Soup）</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/02-models.png" alt="模型目录与单文件绑定" />
      <br /><sub><b>模型管理</b>：按包检查安装状态，支持绑定外部 ComfyUI 权重根目录或单文件</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/03-curation-gallery.png" alt="数据标注图库" />
      <br /><sub><b>数据标注图库（anime_tools）</b>：去重、逐图改标、统一触发词与导出工作区</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/03b-curation-stages.png" alt="数据标注 11 步流水线表单" />
      <br /><sub><b>数据标注阶段表单</b>：自动打标、位置子句、OCR 与裁剪整理</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/04-preprocess.png" alt="Anima 数据预处理" />
      <br /><sub><b>Anima 数据预处理</b>：原生比例自由分桶预览与 VAE / TE / PE 缓存</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/07-queue.png" alt="任务队列与守护进程" />
      <br /><sub><b>任务队列</b>：FIFO 调度、暂停/恢复/取消与运行日志查看</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/07b-queue-pipeline.png" alt="新建定时排队流水线" />
      <br /><sub><b>流水线排队对话框</b>：预处理联跑、独立输出名与定时启动（<code>not_before</code>）</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/09-preset-manager.png" alt="硬件预设管理器" />
      <br /><sub><b>硬件预设管理器</b>：按三条模型线分别定制并持久化自定义显存预设</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/08-merge.png" alt="LoRA 无损融合" />
      <br /><sub><b>模型融合</b>：将 LoRA / T-LoRA 按倍率烘焙进独立底模</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/05b-train-easycontrol.png" alt="EasyControl 条件微调" />
      <br /><sub><b>EasyControl</b>：图像条件扩展自注意力微调与成对数据预处理</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/10-experimental-soup.png" alt="实验性 Turbo 蒸馏与 Soup" />
      <br /><sub><b>实验性工具</b>：少步 Turbo 蒸馏与多随机种子 Soup 融合</sub>
    </td>
  </tr>
</table>
</details>

---

## 快速安装与启动

### 环境要求

- **Python 3.13** 与 [**uv**](https://docs.astral.sh/uv/)
- **Node.js 20+** 与 [**pnpm**](https://pnpm.io/)
- **Git**（Linux / macOS 另需 `make`）
- GPU 训练与推理需匹配的 **NVIDIA CUDA**（Windows RDNA 4 ROCm 验证范围为 `gfx1200` / `gfx1201`，详见 [ROCm 指南](docs/installation/rocm.md)）

### Linux / macOS

```bash
git clone https://github.com/buxinzi2233/KoHaKuFurnace.git
cd KoHaKuFurnace

# 1. 自动识别显卡并同步 Python / PyTorch 依赖（切勿裸跑 uv sync）
make sync

# 2. 安装并构建 Vue 3 前端
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..

# 3. 启动 KoHaKuFurnace（默认监听 http://127.0.0.1:7865/）
make gui
```

### Windows (PowerShell)

```powershell
git clone https://github.com/buxinzi2233/KoHaKuFurnace.git
cd KoHaKuFurnace

py -3.13 tasks.py sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m gui
```

### 常用启动选项与 CLI 旗标

`python -m gui`（由 `gui/web/cli.py` 提供）支持以下旗标：

| 旗标 / 命令 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `--host` | `127.0.0.1` | 绑定网卡地址；局域网/云主机无头部署可设 `0.0.0.0` |
| `--port` | `7865` | HTTP 监听端口 |
| `--mode` | 上次保存值 | 启动时默认进入的模型线：`anima`、`moss` 或 `qwen` |
| `--no-browser` | 关闭 | 启动时不自动打开系统浏览器 |
| `--no-daemon` | 关闭 | 启动时不自动在后台拉起 `anima_daemon` |

```bash
make gui                                                      # 沿用上次选择的模型线
make gui LINE=moss                                            # 启动时直接进入 MOSS-Image
make gui LINE=qwen                                            # 启动时直接进入 Qwen-Image-2.1
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser  # 无头 / 局域网模式
```

### 轻量 Web 模式 vs 完整 GPU 环境

| 能力 | 轻量 Web 模式（无 PyTorch） | 完整环境（`make sync` + 权重） |
| :--- | :---: | :---: |
| 编辑配置、校验 TOML 与切换预设 | 可用 | 可用 |
| 预览分桶/对齐尺寸、离线检查本地模型 | 可用 | 可用 |
| 浏览图片与编辑标注 | 需 `anime_tools` | 可用 |
| 缓存编码、训练、融合、蒸馏与推理出图 | 不可用 | 可用 |

> [!WARNING]
> **安装、更新与安全边界**
> 1. **切勿直接裸跑 `uv sync`**：`make sync`（Windows 为 `py -3.13 tasks.py sync`）会读取 `.anima_torch` 维持针对显卡定制的 FlashAttention / `comfy-kitchen` 轮子（如 RTX 50 系列 `fa2-sm120`、30/40 系列 `fa2-sm80`）；裸跑 `uv sync` 会将其回退为默认轮子。
> 2. **切勿执行上游更新脚本覆盖本工作台**：仓库内保留的 `install.sh`、`install.ps1` 与 `make update` 仍指向上游 `sorryhyun/anima_lora`。更新 KoHaKuFurnace 请从本仓库拉取源码，然后重新在 `web/` 执行 `pnpm install --frozen-lockfile && pnpm build`。
> 3. **网络访问隔离**：服务端可读取本地目录并在主机提交 GPU 任务。本机使用请保持默认 `127.0.0.1` 回环监听；仅在可信局域网或反向代理鉴权保护下使用 `--host 0.0.0.0`。

---

## 硬件预设与显存档位

内置预设定义于 `configs/presets.toml`（Anima）与 `gui/core/presets.py`（MOSS / Qwen），设为只读；用户在网页「管理硬件预设」中新建/修改的自定义预设会按模型线独立保存至 `gui/user_presets.json`：

| 模型线 | 预设 ID | 显示名称 | 核心键值摘要 |
| :--- | :--- | :--- | :--- |
| **Anima** | `default` | Default (16GB+) | `blocks_to_swap = 0`（无省显存策略，显存够用时最快） |
| **Anima** | `low_vram` | Low VRAM (8GB) | `gradient_checkpointing = true`, `unsloth_offload_checkpointing = true` |
| **Anima** | `graft` | （隐藏内置） | `blocks_to_swap = 20`（另有数据采样比预设 `half` / `quarter` / `tenth` / `debug`） |
| **MOSS-Image** | `moss_int8_16gb`（默认） | Default int8 (12–16 GB) | `int8 = "stream"`, `stream = "fp32"`, `text_encoder = "int8"`, `blocks_to_swap = 0`, `grad_checkpointing = true` |
| **MOSS-Image** | `moss_low_vram` | Low VRAM int8 + Swap (8–10 GB) | 在 `moss_int8_16gb` 基础上增加 `blocks_to_swap = 20`, `act_offload_blocks = 16` |
| **MOSS-Image** | `moss_bf16_24gb` | Full bf16 (24 GB+) | `int8 = "off"`, `stream = "bf16"`, `text_encoder = "bf16"`, `blocks_to_swap = 0`, `grad_checkpointing = false` |
| **Qwen-Image-2.1** | `qwen_auto`（默认） | Auto swap (Recommended) | `blocks_to_swap = null`, `te_blocks_to_swap = null`（自动估算）, `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |
| **Qwen-Image-2.1** | `qwen_low_vram` | Low VRAM Swap (12–16 GB) | `blocks_to_swap = 12`, `te_blocks_to_swap = 12`, `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |
| **Qwen-Image-2.1** | `qwen_24gb` | High VRAM (24 GB+) | `blocks_to_swap = 0`, `te_blocks_to_swap = 0`, `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |

---

## 模型目录、环境变量与本地路径复用

模型清单单一真源位于 `library/downloads.py`（策展与 OCR 部分来自 `anime_tools.downloads`）。默认全部落盘在 `<repo>/models/` 下；Qwen-Image-2.1 按完整 Diffusers 目录探测，默认读取 `models/qwen_image_2.1/`。

### 可下载模型包（`make download-model ARGS=<pack>`）

| 模型包 ID | 适用模型线 / 阶段 | 包含权重与用途 |
| :--- | :--- | :--- |
| `anima` | Anima 基础（必选） | DiT（`anima-base-v1.0.safetensors`）、Qwen3-0.6B TE、Qwen-Image VAE（合计约 5 GB） |
| `anima-dit-int8` | Anima `--int8` | 28 块基础版 INT8 GPTQ 前向副本（约 2.4 GB；40 块 2.9B 需独立文件） |
| `anima-pixel-head` | Anima 推理加速 | `--decoder pixel_head` ×1（`base` / `base_v2` / `sharp` / `rgba`）与 ×2 解码放大头（各约 95–100 MB） |
| `anima-vae-sorry` | Anima 可选 VAE | 纹理微调版 Qwen-Image VAE（约 510 MB，通过 `--vae` / `ANIMA_VAE` 启用；2027-01-01 编码器更新，`--force` 刷新） |
| `cjk` | Anima 中日韩标注 | CJK 词表扩展包（`anima_cjk_vocab_pack_jp_v2`，约 285 MB，默认启用） |
| `pe` | Anima CMMD 验证 | `PE-Core-L14-336.pt`（`use_cmmd` 指标，默认关闭） |
| `moss-base` | MOSS-Image 基础 | 5B DiT、FLUX.2 VAE 与 tokenizer（约 10 GB；bf16 TE 已拆为独立包） |
| `moss-sft` | MOSS-Image SFT | SFT 版 DiT（约 10 GB，复用 `moss-base` 的 TE / VAE / tokenizer） |
| `moss-dit-int8` | MOSS 默认训练/推理 | Base DiT 的 252 个块线性层 INT8 GPTQ 前向副本（约 5 GB） |
| `moss-te-int8` | MOSS 默认 TE | Qwen3.5-9B INT8 W8A8（约 9.2 GB，16 GB 显卡全层常驻） |
| `moss-te-fp8` | MOSS 可选 TE | Qwen3.5-9B float8_e4m3fn（约 9.2 GB，兼容 ComfyUI） |
| `moss-te-bf16` | MOSS 可选 TE | Qwen3.5-9B bf16 原始分片（约 16.8 GB，仅 `text_encoder=bf16` 按需获取） |
| `tagger` | 数据标注 | `anima-tagger` 检查点及底层 `pixai-tagger-v1.0` 骨干（受限仓库需授权） |
| `masking` | 蒙版与分割 | `facebook/sam3`（受限仓库，需 `hf auth login`）与 `soft_prompt` |
| `grouping` | REPA 与聚类 | `facebook/PE-Spatial-B16-512`（用于 `use_repa` 与图像分组） |
| `tags` | 标签知识库 | `Localsmile/danbooru_KR_wiki_tag_search` 与 `isek-ai/danbooru-wiki-2024` |
| `ocr` | 漫画/文字 OCR | `PaddleOCR-VL-1.6`、`paddleocr-vl-{1.6,1.8}` 微调/LoRA 与 `AnimeText_yolo` |

> 提示：`make download-models` 下载首次运行必选集（`anima_dit`、`anima_te`、`anima_vae`、`pe_spatial`、`vocab_pack`、`tagger`、`danbooru_tags`、`danbooru_tags_en`），跳过需要额外授权的受限仓库。

### 环境变量与路径覆盖（支持 `.env` 文件，见 `.env.example`）

| 环境变量 | 对应 TOML 键 | 默认路径 / 用途 |
| :--- | :--- | :--- |
| `ANIMA_HOME` | — | 仓库根目录锚点（相对路径均以此解析） |
| `ANIMA_DIT` | `pretrained_model_name_or_path` | `models/diffusion_models/anima-base-v1.0.safetensors`（亦用于 `inference.py` / `make test`） |
| `ANIMA_TEXT_ENCODER` | `qwen3` | `models/text_encoders/qwen_3_06b_base.safetensors`（亦用于 `inference.py` / `make test`） |
| `ANIMA_VAE` | `vae` | `models/vae/qwen_image_vae.safetensors`（亦用于 `inference.py` / `make test`） |
| `ANIMA_VOCAB_PACK` | `vocab_pack` | `models/vocab_packs/anima_cjk_vocab_pack_jp_v2`（公共文件名前缀） |
| `ANIMA_MOSS_MODEL_DIR` | 表单 `model_dir` | `models/moss_image/`（MOSS Diffusers 模型目录） |
| `ANIMA_MOSS_DIT` / `ANIMA_MOSS_TE` / `ANIMA_MOSS_VAE` | 表单 `dit` / `te_file` / `vae` | 直接复用 ComfyUI 单文件 MOSS 权重（如 int8 DiT、int8/bf16 TE、FLUX.2 VAE） |
| `ANIMA_QWEN21_MODEL_DIR` | 表单 `model_dir` | `models/qwen_image_2.1/`（Diffusers 目录，优先级：`model_dir > ENV > 默认目录`） |
| `HF` | — | Hugging Face 访问令牌（或执行 `hf auth login`） |

在网页「模型管理」中填写的自定义路径会同时写入任务环境与提交快照，**单项文件绑定优先级高于模型根目录**，且不会修改已打开的外部终端环境。

---

## 10 分钟跑通第一份 LoRA 与流水线排队

1. **准备模型**：启动后打开 `http://127.0.0.1:7865/`，在左上角 **KoHaKuFurnace** 下方选择模型线，进入「模型管理」下载缺失权重或绑定已有本地权重（受限模型需先执行 `hf auth login`）。
2. **整理与标注**：在「数据标注」扫描素材目录，去重、补标、统一触发词后点击**导出工作区**（建议另留 2–3 条未参与训练的提示词用于泛化测试）。
3. **预处理与训练**：在「数据预处理」预览分桶/对齐尺寸并生成缓存；在「训练配置」选择硬件预设、适配器与独立输出名，点**开始训练**或**预处理并训练**自动排队衔接。
4. **观察与对照验收**：前往「任务队列」与底部控制台实时查看 Loss/LR、显存与周期样图；训练结束后在「测试出图」固定提示词与种子，逐个对比底模与不同轮次检查点。

### 通过 API 预约链式流水线（`POST /api/daemon/enqueue-pipeline`）

队列支持 `not_before`（`HH:MM` 或 `YYYY-MM-DD HH:MM`，主机本地时间到达后加入 FIFO 队尾），并冻结提交时的 `config_snapshot`（后续改动表单不会覆盖已排队任务）：

```json
{
  "line": "anima",
  "variant": "lora_standard",
  "preset": "low_vram",
  "output_name": "kite_a",
  "chain_preprocess": true,
  "not_before": "23:30"
}
```

```json
{
  "line": "moss",
  "recipe": "selective",
  "preset": "moss_int8_16gb",
  "src": "post_image_dataset/resized/kite",
  "cache": "post_image_dataset/moss/kite",
  "output": "output/ckpt_moss/kite_b.safetensors",
  "chain_cache": true,
  "not_before": "23:45"
}
```

> 说明：普通暂停会冻结进程并继续占用显存；支持的 `train.py` 训练可选择 `release_model` 释放显存并在恢复后回到队首重载模型。

---

## 系统架构、目录结构与配置持久化

```mermaid
flowchart LR
  Browser["浏览器 · Vue 3.5 + Pinia<br/>Kohaku Gems UI (21 视图)"] -->|"REST / SSE"| Server["aiohttp Web 服务<br/>gui/web/ (127.0.0.1:7865)"]
  Server -->|"配置合并 / 离线探针 / 手册"| Files["configs/ · docs/web-guide/<br/>models/ · anime_tools"]
  Server -->|"提交 / 暂停 / 取消"| Daemon["anima_daemon<br/>持久化 FIFO GPU 队列"]
  Daemon -->|"子进程调度"| Workers["GPU Workers (PyTorch)<br/>Anima · MOSS · Qwen"]
  Workers -->|"stdout.log / progress.jsonl"| Server
```

### 仓库顶层目录

```text
KoHaKuFurnace/
├── web/                  # Vue 3.5 + TypeScript + Pinia + Vite 前端（21 个视图、Kohaku Gems 令牌与测试）
│   └── public/guide/     # 20 张 1280×800 脱敏界面截图
├── gui/                  # 无 PyTorch / Qt 依赖的 aiohttp Web 后端与表单/提交契约
│   ├── web/              # cli.py、app.py 与 9 个 REST/SSE 路由模块
│   ├── core/             # 配置合并、硬件预设、模型路径解析、离线探针、提交快照
│   ├── jobs/             # anima_daemon 客户端与进度读取
│   ├── i18n/             # cn / en / ja / ko 四语后端文案
│   └── explanations/     # 四语字段提示与方法说明 HTML
├── anima_daemon/         # 独立 GPU 任务队列守护进程与 MCP 服务（mcp.py）
├── anima_lora/           # 对外可嵌入的 Anima 程序化门面（embedder API）
├── library/              # 三条模型线与共享运行时底层
│   ├── anima/            # Anima DiT、fp32 stream、int8、pixel_head、词表包
│   ├── moss/             # MOSS-Image DiT、int8/fp8 TE、缓存/训练/生成/i2i/CNS/DAVE
│   ├── qwen21/           # Qwen-Image-2.1 请求定义、换块加载、LoRA 与缓存/训练/生成
│   ├── lines/            # MOSS 与 Qwen 共享的请求基类、适配器与扫描统计
│   ├── runtime/          # 通用 block swap、卸载、dynamo 编译配置与进度流
│   └── models/           # 共享模型实现（含 Apache-2.0 的 qwen_vae.py）
├── networks/             # Anima 专用适配器族（LoRA/T-LoRA/HydraLoRA/EasyControl）与校准数据
├── configs/              # base.toml、presets.toml、gui-methods/、methods/、moss/、easycontrol/
├── scripts/              # preprocess/、moss/、qwen21/、distill_turbo/、soup/、tasks/ 薄 CLI 入口
├── i2i_tasks/            # 模型无关的成对图像编辑（i2i）数据暂存配置与脚本
├── custom_nodes/         # ComfyUI 自定义节点与同步脚本
├── examples/             # 程序化调用示例脚本
├── bench/                # 数值精度、吞吐量与 A/B 基准测试框架
├── docker/               # 容器构建参考文件
├── docs/                 # 四语 Web 手册（web-guide/）、安装指南与三线技术文档
└── tests/                # 单元测试、边界守卫测试与 Web API 契约测试（test_web_api.py）
```

### 配置文件落盘与边界

| 文件 | 用途 |
| :--- | :--- |
| `gui/gui_settings.json` | 模型线、语言、主题、预设选择、自定义模型路径及 MOSS / Qwen 表单状态 |
| `gui/user_presets.json` | 按 `anima`、`moss`、`qwen` 分组保存的用户自定义硬件预设 |
| `configs/presets.toml` | 只读内置 Anima 硬件与数据采样比预设 |
| `configs/moss/` | 平铺 MOSS-Image TOML 配方（后文件覆盖前文件，CLI 优先） |
| `configs/gui-methods/` | Anima 界面变体 TOML（自定义变体置于 `custom/` 子目录） |

---

## Web REST / SSE API 概览

`gui/web/routes/` 共注册 **88 条路由**（全部在无 PyTorch/Qt 环境下运行，阻塞探针与守护进程调用均置于事件循环之外）：

| 路由模块 | 路由数 | 代表端点 | 职责 |
| :--- | :---: | :--- | :--- |
| `system.py` | 15 | `GET /api/health`、`GET /api/system/telemetry`、`GET/POST/DELETE /api/presets`、`GET/PATCH /api/settings`、`GET /api/guidebook`、`GET /api/mcp`、`GET /api/fs/list` | 健康检查、GPU/CPU/RAM/磁盘遥测、预设 CRUD、四语包、手册与目录浏览 |
| `anima.py` | 17 | `GET /api/anima/variants`、`GET/POST /api/anima/config/{variant}`、`POST /api/anima/preflight/{variant}`、`POST /api/anima/train`、`GET/POST /api/anima/test/*` | Anima 变体管理、TOML 同步/清理、预检、训练提交与测试出图 |
| `services.py` | 14 | `GET /api/models`、`POST /api/models/paths`、`POST /api/models/download`、`GET /api/kernels`、`GET/POST /api/tensorboard/*`、`GET /api/samples`、`GET /api/media` | 模型盘点与绑定、内核检查、TensorBoard 生命周期、样图与媒体安全读取 |
| `daemon.py` | 11 | `GET /api/daemon/status`、`POST /api/daemon/enqueue-pipeline`、`POST /api/daemon/jobs/{id}/{pause\|resume\|stop}`、`GET /api/daemon/events` (SSE)、`GET /api/daemon/jobs/{id}/logs` (SSE)、`GET /api/daemon/jobs/{id}/metrics` | 守护进程队列控制、预约流水线、SSE 实时推送与指标读取 |
| `curation.py` | 8 | `GET /api/curation/state`、`GET /api/curation/items`、`POST /api/curation/caption`、`POST /api/curation/exclude`、`POST /api/curation/stage/run` | `anime_tools` 图库浏览、逐图改标、排除清单与 11 步阶段提交 |
| `moss.py` | 8 | `GET /api/moss/t2i/state`、`POST /api/moss/t2i/{save\|recipe\|preview\|run}`、`GET/POST /api/moss/i2i/*` | MOSS-Image 文生图与配对图像编辑（i2i）表单、预览与任务提交 |
| `toolkits.py` | 7 | `GET /api/toolkits/merge/scan`、`POST /api/toolkits/merge/{inspect\|run}`、`POST /api/toolkits/turbo/run`、`POST /api/toolkits/soup/run` | 模型融合、EasyControl 分段配置、Turbo 蒸馏与 Soup 提交 |
| `preprocess.py` | 4 | `GET /api/preprocess/state`、`POST /api/preprocess/{save\|preview\|run}` | Anima 预处理参数保存、自由分桶尺寸预览与任务提交 |
| `qwen.py` | 4 | `GET /api/qwen/state`、`POST /api/qwen/{save\|preview\|run}` | Qwen-Image-2.1 表单、32px 对齐预览与任务提交 |

---

## CLI / `make` 与 MCP 接入

### 常用 `make` 目标（完整列表运行 `make help`）

| 类别 | 目标与示例 |
| :--- | :--- |
| 安装与启动 | `make sync` · `make gui` · `make gui LINE=moss` · `make gui LINE=qwen` |
| 模型管理 | `make download-model`（无参数列出清单）· `make download-models` · `make download-model ARGS=moss-base` |
| 策展与预处理 | `make caption-autotag` · `make curate-group` · `make mask` · `make preprocess` · `make preprocess-te` |
| Anima 训练与工具 | `make print-config METHOD=lora PRESET=default` · `make lora` · `make lora-gui GUI_PRESETS=tlora` · `make turbo` · `make soup TARGET=artist` · `make merge ADAPTER_DIR=output/ckpt` |
| EasyControl / i2i | `make i2i-stage TASK=colorize` · `make i2i-preprocess TASK=colorize [MODEL=moss]` · `make easycontrol EASYADAPTER=colorize` |
| 推理与日志 | `make test NOLORA=1` · `make gen SPECTRUM=1` · `make run-status RUN=name` |
| 守护进程队列 | `make daemon` · `make daemon-status` · `make daemon-jobs` · `make daemon-run ARGS="..."` · `make daemon-log JOB=id` · `make daemon-pause [RELEASE=1]` · `make daemon-resume` · `make daemon-kill JOB=id` · `make daemon-prune` |
| 开发与测试 | `make test-unit` · `make test-unit ARGS="-m core"` · `make vendor-sync` |

> MOSS 与 Qwen CLI 同样建议通过 `anima_daemon` 提交并保留 900 秒卡死超时保护（`--stall-timeout 900`），例如：
> `make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml ..."`
> `make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache ..."`

### MCP 接入（`anima_daemon/mcp.py`）

在网页「设置」页可一键复制当前主机的注册配置：

```json
{
  "mcpServers": {
    "anima-daemon": {
      "command": "/path/to/KoHaKuFurnace/.venv/bin/python",
      "args": ["/path/to/KoHaKuFurnace/anima_daemon/mcp.py"]
    }
  }
}
```

```bash
claude mcp add anima-daemon -- "$PWD/.venv/bin/python" "$PWD/anima_daemon/mcp.py"
```

> [!WARNING]
> 仅将 MCP 服务接入可信客户端。建议先调用只读工具（`health`、`list_jobs`、`get_progress`、`tail_logs`）核对状态；`submit_command` 会在主机执行命令，`shutdown` 会关闭整个队列。

---

## 四语内置手册导航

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
| 打开页面提示缺少 `web/dist/index.html` | 进入 `web/` 执行 `pnpm install --frozen-lockfile && pnpm build`，刷新浏览器即可。 |
| 首页提示「轻量 Web 模式（未安装 PyTorch）」 | 轻量模式仅可编辑配置和盘点模型。运行训练前请在根目录执行 `make sync`，并确认 Web 与守护进程共用 `.venv`。 |
| 本地已有权重但页面显示缺失 | 在「模型管理」检查自定义根目录或单项绑定路径；单项绑定优先级高于根目录。Qwen 需确认 `model_index.json` 与 `transformer/`、`text_encoder/`、`vae/`、`scheduler/` 完整。 |
| Qwen 预处理按钮被锁定并报红色重名告警 | Qwen 缓存以 `{stem}` 平铺存储，不同子目录出现同名文件会冲突；重命名冲突图片后点击**重扫文件**。 |
| 修改 `.txt` 标注后重新训练效果无变化 | 在 MOSS 或 Qwen 预处理页查看**过期文本缓存（stale）**计数，点击底栏**仅重编文本缓存**刷新 `.te.safetensors`。 |
| 任务一直处于排队等待 | 在「任务队列」检查队列是否暂停、是否设置了 `not_before` 预约时间、前置缓存任务是否报错，并展开底部控制台查看日志末尾。 |
| 修改前端代码后页面未变化 | 开发联调请在 `web/` 运行 `pnpm dev`（自动代理 `/api` 到 `7865`）；生产服务需重新运行 `pnpm build`。 |

---

## 开发、测试与贡献

欢迎提交 Bug 报告、功能建议与 Pull Request，请先阅读 [贡献指南 (CONTRIBUTING.md)](CONTRIBUTING.md) 与 [安全说明 (SECURITY.md)](SECURITY.md)。

```bash
# 前端热更新开发（后端默认运行在 127.0.0.1:7865）
cd web && pnpm dev

# 前端类型检查、单测与设计令牌守卫测试、生产构建
cd web && pnpm typecheck && pnpm test && pnpm build

# Web API 契约测试（无 GPU 环境可跑）
cd .. && .venv/bin/python -m pytest tests/test_web_api.py -q

# 核心边界与不变量测试
make test-unit ARGS="-m core"

# 需要真实 GPU 的测试（pytest 默认屏蔽 CUDA_VISIBLE_DEVICES）
ANIMA_TEST_GPU=1 make daemon-run ARGS="--stall-timeout 300 -m pytest tests/test_moss_int8.py -q"
```

---

## 上游训练引擎技术特性与参考索引

<details>
<summary><b>展开查看参考性能与底层文档索引（源自 anima_lora，非本分支独立复测）</b></summary>

### 核心速度与精度参考

上游在 RTX 5070 Ti、Rank 32、1024² 分辨率下测得的参考数据：

| 模型线 | 吞吐速度 | 峰值显存 | 相比纯 bf16 的预测误差 |
| :--- | :--- | :--- | :--- |
| **Anima**（bf16 blocks + fp32 stream） | 0.52 s/image | 14.7 GB | [降低 3–5×](docs/anima/optimizations/fp32_stream.md) |
| **MOSS-Image**（int8 blocks + fp32 stream） | [0.86 s/step](docs/moss/optimization/training_step.md) | 12.8 GB | [最高降低 1.7×](docs/moss/optimization/int8.md#accuracy) |

- **默认优化机制**：[SVD-Down LoRA 初始化](docs/anima/methods/svd-down-lora.md)、[T-LoRA 时间步秩掩码](docs/anima/methods/timestep_mask.md)、[Adam 通道缩放](docs/anima/optimizations/channel_scaling.md)、[原生比例自由分桶](docs/anima/optimizations/for_compile.md)、[AdaLN 低秩增量](docs/anima/methods/adaln.md)、[CJK 词表扩展](docs/anima/methods/cjk_vocab_pack.md)。
- **推理增强栈**（[总览](docs/anima/inference/README.md)）：[Spectrum 特征预测](docs/inference/spectrum.md)、[CNS](docs/inference/cns.md)、[DAVE](docs/inference/dave.md)、[SMC-CFG](docs/anima/inference/smc_cfg.md)、[Modulation Guidance](docs/anima/inference/mod-guidance.md)、[SPD 多分辨率渐进采样](docs/anima/inference/spd.md)、[Embedding Inversion](docs/anima/inference/invert.md)、[Pixel Head](docs/anima/inference/pixel_head.md)。
- **训练扩展栈**：[HydraLoRA](docs/anima/methods/hydra-lora.md)、[Turbo 少步蒸馏](docs/anima/methods/turbo.md)、[EasyControl](docs/anima/experimental/easycontrol.md)、[Anima-2.9B 深度适配](docs/anima/methods/anima-2.9b.md)。
- **更多底层文档**：[技术文档总索引](docs/README.md) · [训练参数参考](docs/anima/guidelines/training.md) · [推理参数参考](docs/anima/guidelines/inference.md) · [与 ComfyUI 的实现差异](docs/anima/guidelines/difference_between_comfy.md) · [ROCm 安装说明](docs/installation/rocm.md)。

</details>

---

## 许可证、衍生物边界与第三方归属

> [!IMPORTANT]
> 本项目采用**多层混合许可结构**。根目录的 [MIT License](LICENSE) **仅覆盖 `anima_lora` / KoHaKuFurnace 自身源码**，不会重新授权随库保留的 **Apache-2.0** 衍生代码、**KohakuTerrarium License v1.0** 设计资产、龙娘插画（**CC BY 4.0** / **CC BY-NC-SA 4.0**）、第三方依赖或任何外部模型权重。

### 1. 本仓库自有源码（MIT License）

- **覆盖范围**：KoHaKuFurnace 工作台业务代码（`web/src/` 中除 `kohaku-gems.css` 与 `mascots/` 外的部分）、Web 后端（`gui/web/`、`gui/core/`）、任务守护进程（`anima_daemon/`），以及来自 [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora) 的训练/推理管线与工具脚本。
- **版权声明**：Copyright (c) 2026 Seunghyun Ji（上游），完整文本见 [LICENSE](LICENSE)。
- **核心条款摘要**：允许免费使用、复制、修改、合并、发布、分发、再许可及销售副本；条件是所有副本或实质部分必须保留版权声明与 MIT 许可声明；软件按“原样”提供，不附带任何明示或默示担保。

### 2. KohakuTerrarium / Kohaku Gems 设计系统与 19 位龙娘资产（独立条款！）

本工作台的前端视觉体系（`web/src/styles/kohaku-gems.css`）及 `web/public/mascots/` 中的 19 位官方龙娘伴侣角色源自 [**Kohaku-Lab/KohakuTerrarium**](https://github.com/Kohaku-Lab/KohakuTerrarium)，**不受本仓库 MIT 许可覆盖**，且**设计系统源码与角色插画适用两套不同的许可**：

#### 2.1 设计系统与界面组件（KohakuTerrarium License, Version 1.0）

- **完整许可证文本**：[LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM)（`Version 1.0, April 2026`，基于 Apache License 2.0 附加条款；GitHub SPDX 识别为 `NOASSERTION`）。
- **版权与来源**：`Copyright 2024-2026 Shih-Ying Yeh (KohakuBlueLeaf) and contributors` · [Kohaku-Lab/KohakuTerrarium](https://github.com/Kohaku-Lab/KohakuTerrarium)。
- **覆盖范围**：来自 KohakuTerrarium / Kohaku Gems 的 CSS 令牌、暖石/七宝石配色规范、布局原语与衍生成品（`web/src/styles/kohaku-gems.css` 等）。
- **必须遵守的关键附加条款**：
  - **第 4 条（再分发）**：须随附 [LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM) 全文、保留原有版权/归属/NOTICE 声明，并在修改文件中注明改动。
  - **第 5 条（Naming Requirement / 命名要求）**：任何包含、基于或实质衍生自该作品的软件产品、软件包或对外服务，**必须在产品名、包名或主品牌中包含 `"Kohaku"` 或 `"Terrarium"`**（仅内部未分发脚本、学术引用及回馈上游的 PR 例外）。
  - **第 6 条（Attribution Requirement / 显式署名要求）**：必须在最终用户合理可发现的位置（如 GUI 的「关于」/设置页、文档/README、软件包元数据）明确署名 **`KohakuTerrarium`** 并附链接 **`https://github.com/Kohaku-Lab/KohakuTerrarium`**。
- **相关参考说明**：Kohaku Gems 设计手册另注明其页面规范理念参考自 [`LeoStehlik/no-slop-ui`](https://github.com/LeoStehlik/no-slop-ui)（MIT License）。

> [!NOTE]
> **本仓库关于 KohakuTerrarium License v1.0 的合规落实情况**
> 1. **第 5 条命名条款**：项目主品牌与标题已更名为 **`KoHaKuFurnace`**（包含 `KoHaKu`），`web/package.json` 包名保持为 `anima-lora-kohaku-ui`。
> 2. **第 6 条 GUI 内署名**：已在 Web UI 的「设置 → 关于与开源归属」（`SettingsView.vue`，四语）以及本 README、[LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM) 和 [NOTICE-MASCOTS.md](web/public/mascots/NOTICE-MASCOTS.md) 中显式署名 `KohakuTerrarium` 并提供官方仓库链接。

#### 2.2 19 位龙娘插画（`web/public/mascots/`，双轨 Creative Commons 许可）

依据上游 [**`LICENSE-figures.md`**](https://github.com/Kohaku-Lab/KohakuTerrarium/blob/main/LICENSE-figures.md)，角色插画**不受** `KohakuTerrarium License v1.0` 覆盖，而是按角色分为两套独立 CC 许可（仓库内详情已同步更正至 [web/public/mascots/NOTICE-MASCOTS.md](web/public/mascots/NOTICE-MASCOTS.md)）：

| 资产范围 | 许可协议 | 核心权利与义务 |
| :--- | :--- | :--- |
| **除 `kohaku` 外的 18 位角色**：`kt`, `iolite`, `aquamarine`, `celestite`, `fluorite`, `taaffeite`, `opal`, `moss-agate`, `jade`, `sunstone`, `lapis`, `sapphire`, `obsidian`, `black-jade`, `coral`, `rubellite`, `onyx`, `shell` | [**CC BY 4.0**](https://creativecommons.org/licenses/by/4.0/) | 可使用、修改、分发及**商业使用**；须保留署名、附许可链接，并注明改动 |
| **`kohaku`（琥珀）**：`web/public/mascots/kohaku/` | [**CC BY-NC-SA 4.0**](https://creativecommons.org/licenses/by-nc-sa/4.0/) | 脱离 KohakuTerrarium 本体独立使用时，**严禁商业用途（NC）**，衍生修改须以**相同许可（SA）**共享，且须保留署名、附许可链接并注明改动 |

- **必须保留的统一署名**：`© Kohaku-Lab, https://github.com/Kohaku-Lab/KohakuTerrarium`
- **已作改动说明**：资产已整理为适用于 Web 端展示的精灵图与 `loops.json` 动画帧元数据，供 `DragonGirlCompanion.vue` 调用。
- *注：上游仅允许在 KohakuTerrarium 本体及其随附发行中商用 `kohaku`（琥珀）插画；一旦提取至其他项目（如本工作台），即适用 **CC BY-NC-SA 4.0**。如需纯商用再分发本仓库前端，请先移除 `web/public/mascots/kohaku/` 并替换默认伴侣角色。*

### 3. 其他随库衍生源码与开源依赖（Apache License 2.0 等）

| 组件 / 文件路径 | 原始来源与版权 | 许可证 | 说明 |
| :--- | :--- | :--- | :--- |
| 衍生训练/基础代码 | [kohya-ss/sd-scripts](https://github.com/kohya-ss/sd-scripts) · Copyright (c) kohya-ss and the sd-scripts contributors | [Apache License 2.0](LICENSE-APACHE) | 衍生部分继续受 Apache-2.0 约束，完整条款与修改声明见 [NOTICE](NOTICE) |
| `library/models/qwen_vae.py` | Qwen-Image Team、Wan Team、HuggingFace Team（源自 [Wan-Video/Wan2.1](https://github.com/Wan-Video/Wan2.1) Video VAE）· Copyright 2025 | [Apache License 2.0](LICENSE-APACHE) | 单图因果卷积 VAE 实现，保留原文件头版权与 Apache-2.0 声明 |
| 界面图标（`kg-i-*` 与品牌宝石图标） | IBM Carbon Icons（`web/src/styles/kohaku-gems.css` 与 `docs/assets/kohakufurnace-banner-*.svg`） | Apache License 2.0 | CSS 注释内已注明来源与许可 |
| `anime_tools`（Git 依赖，固定标签 `v0.28.0`） | [sorryhyun/anime_tools](https://github.com/sorryhyun/anime_tools) | MIT License | 负责标注文法、打标、OCR、掩码与聚类；不随本仓库源码打包 |
| `comfy-kitchen`（定制构建依赖） | [sorryhyun/comfy-kitchen](https://github.com/sorryhyun/comfy-kitchen) | Apache License 2.0 | `pyproject.toml` 指定的 int8/量化计算库依赖 |
| 前端与后端开源依赖 | Vue 3、Pinia、Vue Router、Vite、TypeScript、aiohttp、markdown-it、splitpanes、Noto Sans SC、PyTorch 等 | 各自原始开源许可 | 精确版本与来源见 `pyproject.toml`、`uv.lock` 与 `web/package.json` |

**Apache-2.0 Section 4(b) 重大修改声明摘要**（全文见 [NOTICE](NOTICE)）：相较原始 `kohya-ss/sd-scripts`，本项目已进行持续且实质性的改造，包括：
1. 将训练/推理管线从 Stable Diffusion 重定向至 Anima DiT Flow-Matching 架构；
2. 用 Anima 专用实现替换数据集/缓存、策略与模型加载层；
3. 新增多类适配器族（OrthoLoRA、T-LoRA、HydraLoRA、FeRA、ChimeraHydra、IP-Adapter、EasyControl）与推理加速栈（Spectrum、SPD、SMC-CFG、Modulation Guidance）；
4. 重构代码库为 `library/`、`networks/`、`anima_lora/` 包结构并引入全新配置体系、任务运行器与 Web 工作台。

### 4. 第三方模型权重与数据资产清单（本仓库**不随库分发**）

> 仓库内仅随库保留 3 份小型校准/占位张量（`library/anima/assets/_anima_uncond_te.safetensors`、`library/moss/calibration/coarse_dirs.safetensors`、`networks/calibration/sam3_girl_prompt.safetensors`）。所有底模、量化权重与标注/OCR 模型均由用户按需从各自上游下载：

| 仓库 / 模型 | 用途 | 许可协议 | 备注与访问要求 |
| :--- | :--- | :--- | :--- |
| [`circlestone-labs/Anima`](https://huggingface.co/circlestone-labs/Anima) | Anima 基础 DiT、TE、VAE | **CircleStone Labs Non-Commercial License** | 本仓库 [NOTICE](NOTICE) 记录为 **v1.0**；上游模型卡可能更新版本（如 v1.2），**请以实际下载权重附带的 LICENSE 原文为准**。商业授权需联系 [CircleStone Labs LLC](https://huggingface.co/CircleStoneLab) |
| [`OpenMOSS-Team/MOSS-Image-Base`](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base) / [`MOSS-Image-SFT`](https://huggingface.co/OpenMOSS-Team/MOSS-Image-SFT) | MOSS-Image 5B DiT 与管线 | **Apache License 2.0** | 允许商业与非商业使用（需遵守 Apache-2.0 归属要求） |
| `Qwen/Qwen3.5-9B` | MOSS-Image 文本编码器 | **Apache License 2.0** | 随 MOSS 管线配套使用；量化版见下方说明 |
| `Qwen/Qwen-Image-2.1` | Qwen-Image-2.1 模型线底模 | **Qwen Research License** (`qwen-research`) | 主要限非商业研究与评估用途；商用前请查阅上游模型卡最新条款 |
| `black-forest-labs/FLUX.2` VAE 组件 | MOSS-Image 配套 VAE | **依上游发行层级而定** | FLUX.2 不同版本许可不同（如 dev 非商用 vs klein Apache-2.0），请核对随 MOSS 下载包附带的 `LICENSE` 与上游说明 |
| [`facebook/sam3`](https://huggingface.co/facebook/sam3) | 语义分割与蒙版（`masking`） | **Meta SAM License**（自定义许可） | **受限仓库**，需在 Hugging Face 提交申请并执行 `hf auth login` |
| [`facebook/PE-Core-L14-336`](https://huggingface.co/facebook/PE-Core-L14-336) | CMMD 验证指标（`pe`） | **Apache License 2.0** | — |
| [`facebook/PE-Spatial-B16-512`](https://huggingface.co/facebook/PE-Spatial-B16-512) | REPA 特征与聚类（`grouping`） | **Apache License 2.0** | — |
| [`PaddlePaddle/PaddleOCR-VL-1.6`](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6) | 漫画/文字识别底座（`ocr`） | **Apache License 2.0** | — |
| [`pixai-labs/pixai-tagger-v1.0`](https://huggingface.co/pixai-labs/pixai-tagger-v1.0) | 自动打标骨干（`tagger`） | **Apache License 2.0** | 受限访问时需登录 Hugging Face |
| [`deepghs/AnimeText_yolo`](https://huggingface.co/deepghs/AnimeText_yolo) | 漫画文本框检测（`ocr`） | **GNU GPL v3.0** | 强著佐权（Copyleft）许可，再分发或集成时需注意 GPL-3.0 义务 |
| `sorryhyun/*` 量化/微调/词表衍生权重（`anima-base-v1.0-int8`、`anima-pixel-decoder`、`anima-vocab-pack-cjk`、`MOSS-Image-Base-int8`、`MOSS-Image-Qwen3.5-9B-{int8,fp8}`、`anima-tagger`、`paddleocr-vl-*`） | 量化副本、解码头、词表包、打标与 OCR 微调 | **以各自 HF 模型卡为准** | 作为上游底模的量化/微调衍生物，**同时继承对应上游底模的许可限制** |
| `Localsmile/danbooru_KR_wiki_tag_search`、`isek-ai/danbooru-wiki-2024` | 标签百科知识库（`tags`） | **以各自 HF 仓库卡片为准** | 本仓库不附带或重新授权其数据集内容 |

### 5. 训练衍生物（LoRA / 微调 / 融合）与生成输出合规边界

| 模型线 | 权重 / LoRA / 融合模型（Derivatives） | 生成图像（Outputs） |
| :--- | :--- | :--- |
| **Anima（CircleStone）** | 依据 [NOTICE](NOTICE) 与 CircleStone NCL 第 1(a) 条，基于其权重训练的 LoRA、Textual Inversion、微调与融合模型均属 **Derivatives**，**继承非商业限制**（不因本工具链为 MIT 而解除） | 依据 [NOTICE](NOTICE) 引述的第 2(d) 条，CircleStone Labs 不主张生成图像所有权，具体限制与商业使用条件请核对你所下载版本附带的 `LICENSE` 原文 |
| **MOSS-Image（OpenMOSS）** | 基于 `Apache-2.0` 权重的衍生训练需遵守 Apache-2.0 条款（如保留版权声明与修改说明）；工具链 MIT 本身不额外施加非商业限制 | 遵循所使用底模及实际微调数据集的法律与版权要求 |
| **Qwen-Image-2.1** | 上游采用 **Qwen Research License**，衍生模型的使用、分发与商业化受该研究许可约束，请核对官方模型卡 | 同上，商用前请确认上游协议与第三方权利 |

> *免责声明：以上许可与合规表为基于本仓库 `LICENSE`、`LICENSE-APACHE`、`LICENSE-KOHAKUTERRARIUM`、`NOTICE`、`web/public/mascots/NOTICE-MASCOTS.md` 及上游公开仓库/模型卡整理的工程参考说明，**不构成法律意见**。涉及商业发布、再分发或跨司法辖区使用时，请以各上游仓库最新版 LICENSE 原文为准并咨询专业法务。*
