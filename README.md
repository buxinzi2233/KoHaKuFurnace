# LoraFurnace

**在浏览器里整理数据、训练 LoRA，再用同一组提示词对照底模和检查点。**

A local Web workbench for training and testing LoRAs with Anima, MOSS-Image and Qwen-Image-2.1.

[安装与启动](#安装与启动) · [四语手册](docs/web-guide/README.md) · [English setup](#english-setup) · [问题反馈](https://github.com/buxinzi2233/LoraFurnace/issues) · [参与开发](CONTRIBUTING.md)

![LoraFurnace 的 Anima 训练配置页，左侧切换模型线，右侧编辑训练参数](web/public/guide/05-train.png)

LoraFurnace 基于 [anima_lora](https://github.com/sorryhyun/anima_lora) 开发，沿用原有训练引擎、配置格式和 GPU 队列，提供 Vue 3 与 aiohttp 驱动的本地 Web 界面。界面和内置手册提供简体中文、English、日本語、한국어。训练运行在启动服务的主机上，关闭浏览器后可重新连接任务队列。

## 选哪条模型线？

先确定最终要加载 LoRA 的底模。三条线共用数据整理工具，标注格式、预处理缓存和适配器按模型分别管理。

| 模型 | 适合从这里开始 | 训练和测试 |
| --- | --- | --- |
| [Anima](docs/web-guide/cn/anima.md) | 同名图片和标签文本，训练角色或画风 | LoRA、T-LoRA、HydraLoRA，另有 EasyControl 和模型融合 |
| [MOSS-Image](docs/web-guide/cn/moss.md) | 布局 JSON、文本描述或成对编辑素材 | LoRA、LoKr、LoHa，支持文生图与图像编辑工作流 |
| [Qwen-Image-2.1](docs/web-guide/cn/qwen.md) | 自然语言描述，检验构图和语义还原 | 缓存尺寸预览、分块卸载、多倍率 A/B 对照 |

<details>
<summary>界面预览：工作台、MOSS 训练、Qwen 预处理与任务控制台</summary>

| 工作台 | MOSS-Image · 浅色主题 |
| --- | --- |
| ![工作台](web/public/guide/01-workbench.png) | ![MOSS 训练](web/public/guide/06-moss-light.png) |
| **Qwen · 数据预处理** | **任务样图与硬件读数** |
| ![Qwen 预处理](web/public/guide/12-qwen-preprocess.png) | ![任务控制台](web/public/guide/11-console-samples-hw.png) |

</details>

## 安装与启动

准备 **Python 3.13、uv、Git、Node.js 和 pnpm**。下面的命令在仓库根目录执行，Linux 示例还需要 Make 和可用的 `python` 命令。训练需要匹配的 GPU 驱动、PyTorch 环境及模型权重。显存峰值随分辨率、批量和卸载配置变化，先用少量图片跑通流程。

```bash
git clone https://github.com/buxinzi2233/LoraFurnace.git
cd LoraFurnace
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
make gui
```

**Windows PowerShell**：在下载或克隆好的仓库根目录执行：

```powershell
py -3.13 tasks.py sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m gui
```

浏览器访问 `http://127.0.0.1:7865/`。下次启动直接执行 `make gui` 或上面 PowerShell 的最后一行。也可以用 `make gui LINE=moss` 或 `make gui LINE=qwen` 指定初始模型线。工作台能访问主机文件并提交任务，默认保留本机监听。

> **更新本项目**：备份设置、配方和检查点，从本仓库获取新版，重建 `web/`，依赖变化时再运行 `make sync`。上游的 `install.sh`、`install.ps1` 和 `make update` 指向原训练器。直接运行 `uv sync` 也可能更换当前 GPU 依赖组合。

## 第一次训练

1. **检查环境。** 在左上角选定模型线。到「模型管理」下载缺少的资源，或绑定已有权重。受限模型需先在主机完成 `hf auth login` 并取得访问权限。
2. **整理图片。** 在「数据标注」核对训练集、标注和触发词，留出几张图做对照。导出工作区后，再到「数据预处理」检查尺寸和缓存目录。
3. **提交一次训练。** 选择硬件预设、适配器和独立输出名。若已完成缓存，直接开始训练；选择联合流程后，到「任务队列」确认进度，避免重复提交。
4. **验证效果。** 在「测试出图」固定提示词、种子和分辨率。先看底模，再对照不同轮次的检查点，记录倍率与样图。若结果异常，按任务 ID 回看控制台日志。

完整步骤见 [第一份 LoRA](docs/web-guide/cn/quickstart.md)。启动后打开「训练指南」即可使用文中的界面跳转和流程图。

### 常见问题

| 现象 | 检查项 |
| --- | --- |
| 页面提示缺少 `web/dist/index.html` | 进入 `web/`，执行 `pnpm install --frozen-lockfile` 和 `pnpm build`，然后刷新。 |
| 首页显示轻量模式 | 仍可编辑配置和查看模型。训练前在根目录运行 `make sync`，确认启动服务与守护进程使用同一环境。 |
| 模型已存在，页面显示缺失 | 检查模型根目录和单项路径绑定。单个文件的绑定优先于根目录。 |
| 任务一直等待 | 检查队列是否暂停、是否设了预约时间、前置缓存任务是否成功，再查看对应日志。 |

## English setup

Install Python 3.13, uv, Git, Node.js and pnpm. Follow the [source build commands](#安装与启动) above. From the repository root, `make sync` prepares the GPU dependencies. In `web/`, run `pnpm install --frozen-lockfile` and `pnpm build`. Return to the root and run `make gui`. Open `http://127.0.0.1:7865/`, select a model line and check the model catalog. Model weights are separate downloads.

Read [Your first LoRA](docs/web-guide/en/quickstart.md) or open the in-app guide for illustrated steps. Get updates from this repository and rebuild the frontend. The original release installers and `make update` target the upstream trainer.

## 开发与技术参考

- [贡献指南](CONTRIBUTING.md) · [Web 手册](docs/web-guide/README.md) · [训练引擎文档](docs/README.md)
- 后端运行在 `127.0.0.1:7865` 时，可在 `web/` 执行 `pnpm dev`，Vite 会代理 `/api`。发布前运行 `pnpm typecheck`、`pnpm test` 和 `pnpm build`。
- 训练脚本仍使用 `anima_lora`、`anima_daemon` 和 `ANIMA_HOME`。模型与参数详见下方上游技术索引。

<details>
<summary>训练方法、推理优化与上游基准（非本分支复测）</summary>

## Features

Diagrams for every method: [`docs/anima/structure_images/`](docs/anima/structure_images/), prose walkthroughs in [`docs/anima/structure/`](docs/anima/structure/).

### Fast and accurate

Rank 32 at 1024² on an RTX 5070 Ti:

| | Speed | Peak VRAM | Prediction error vs. full bf16 |
|---|---|---|---|
| **Anima** (bf16 blocks, fp32 stream) | 0.52 s/image | 14.7 GB | [3–5× lower](docs/anima/optimizations/fp32_stream.md) |
| **MOSS-Image** (int8 blocks, fp32 stream) | [0.86 s/step](docs/moss/optimization/training_step.md) | 12.8 GB | [up to 1.7× lower](docs/moss/optimization/int8.md#accuracy) |

**Why it is accurate.** Rounding error builds up in the residual stream, so the stream, modulation, q / k norms, RoPE, embedder and head run in fp32. Only the heavy block linears and attention run in bf16 or int8.

**Why it is fast.** Compiled blocks, FlashAttention and native-aspect buckets: [for_compile.md](docs/anima/optimizations/for_compile.md).

### On by default

| Feature | Doc |
|---|---|
| LoRA with SVD-Down init (`down_init = "weight_svd"`) | [svd-down-lora.md](docs/anima/methods/svd-down-lora.md) |
| T-LoRA timestep rank masking | [timestep_mask.md](docs/anima/methods/timestep_mask.md) |
| Channel scaling (`channel_scaling_alpha = 0.5`, Adam-specific) | [channel_scaling.md](docs/anima/optimizations/channel_scaling.md) |
| Free-fit native-aspect bucketing (the only resize mode) | [for_compile.md](docs/anima/optimizations/for_compile.md) |
| AdaLN low-rank delta (`train_adaln`, provisional) | [adaln.md](docs/anima/methods/adaln.md) |
| CJK vocab pack (Japanese text in captions and images) | [cjk_vocab_pack.md](docs/anima/methods/cjk_vocab_pack.md) |

LoRA and T-LoRA bake losslessly into a standalone DiT: `make merge [ADAPTER_DIR=… MULTIPLIER=0.8]`.

### Inference stacks

Training-free; each composes with any checkpoint. Overview: [docs/anima/inference/](docs/anima/inference/README.md).

| Method | Doc |
|---|---|
| Spectrum — feature forecasting, ≈1.75× ([ComfyUI node](https://github.com/sorryhyun/ComfyUI-Spectrum-KSampler)) | [spectrum.md](docs/inference/spectrum.md) |
| SMC-CFG — sliding-mode CFG correction | [smc_cfg.md](docs/anima/inference/smc_cfg.md) |
| Modulation guidance | [mod-guidance.md](docs/anima/inference/mod-guidance.md) |
| SPD — progressive multi-resolution sampling | [spd.md](docs/anima/inference/spd.md) |
| Embedding inversion | [invert.md](docs/anima/inference/invert.md) |

### Training stacks

| Method | Doc |
|---|---|
| HydraLoRA — multi-head LoRA with per-sample routing ([ComfyUI node](https://github.com/sorryhyun/ComfyUI-Anima_lora-Adapter)) | [hydra-lora.md](docs/anima/methods/hydra-lora.md) |
| Turbo — DP-DMD few-step distillation, output is a normal LoRA ([4-step student](https://huggingface.co/sorryhyun/anima-turbo-4step)) | [turbo.md](docs/anima/methods/turbo.md) |
| EasyControl (experimental) | [easycontrol.md](docs/anima/experimental/easycontrol.md) |

> **Want to contribute?** EasyControl adapters (canny / depth / pose / …, one PR per control type) — see [CONTRIBUTING.md → Priority areas](CONTRIBUTING.md#priority-areas).

## Usage

```bash
make gui                  # config editor + dataset browser + training monitor
make preprocess           # resize + cache latents / text embeddings
make lora                 # or PRESET=low_vram make lora
make test                 # sample with the latest LoRA
```

Config chain: `configs/base.toml → configs/presets.toml[<preset>] → configs/methods/<method>.toml → CLI args`. Flags: [training.md](docs/anima/guidelines/training.md), [inference.md](docs/anima/guidelines/inference.md). All docs: [docs/](docs/README.md).

</details>

## License

Toolkit code: [MIT](LICENSE).

Portions are **derived from [kohya-ss/sd-scripts](https://github.com/kohya-ss/sd-scripts)** (Apache License 2.0) and remain under it — full text in [LICENSE-APACHE](LICENSE-APACHE), attribution and a statement of modifications in [NOTICE](NOTICE). Thanks to kohya-ss and the sd-scripts contributors.

Anima / CircleStone **base model weights** ship under the **CircleStone Labs Non-Commercial License v1.0** and are not relicensed by this repo. Any LoRA, fine-tune, or merged checkpoint trained from them is a Derivative and inherits the non-commercial terms. See [NOTICE](NOTICE).
