<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/lorafurnace-banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/lorafurnace-banner-light.svg" />
  <img alt="LoraFurnace — Unified Local LoRA Training Workbench" src="docs/assets/lorafurnace-banner-dark.svg" width="100%" />
</picture>

<br />

**A Local Web Workbench for Training and Testing LoRAs across Anima, MOSS-Image & Qwen-Image-2.1**

Curate datasets, build native-aspect caches, configure adapters, monitor persistent GPU queues, and compare checkpoints side by side in one browser interface.

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Vue 3.5](https://img.shields.io/badge/Vue-3.5-42b883?style=flat-square&logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![aiohttp](https://img.shields.io/badge/Backend-aiohttp-2C5BB4?style=flat-square&logo=aiohttp&logoColor=white)](https://docs.aiohttp.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-e0a42a?style=flat-square)](LICENSE)
[![Languages](https://img.shields.io/badge/UI%20%26%20Docs-CN%20·%20EN%20·%20JA%20·%20KO-a9a0f2?style=flat-square)](docs/web-guide/README.md)

[简体中文](README.md) · **English** · [Multilingual Handbook](docs/web-guide/README.md) · [Quick Install](#quick-install) · [Screenshots](#screenshots) · [Issues](https://github.com/buxinzi2233/LoraFurnace/issues)

</div>

---

## Why LoraFurnace?

Built on top of the [anima_lora](https://github.com/sorryhyun/anima_lora) training engine, **LoraFurnace** preserves the underlying high-precision training pipelines, TOML config chain, and persistent GPU job daemon while delivering a cohesive local Web UI styled with the **Kohaku Gems** design system:

- **Three model lines, one consistent flow**: **Anima**, **MOSS-Image**, and **Qwen-Image-2.1** share the exact same stage layout (`Workbench → Curation → Preprocess → Train → Test`), so switching backbones requires zero relearning.
- **Persistent GPU daemon**: `anima_daemon` serializes GPU work outside the browser lifecycle with SSE live logs, chained preprocess-to-train pipelines, and scheduled starts. Closing the tab never interrupts an active run.
- **Zero-PyTorch Lite Web Mode**: Launch the UI on lightweight machines to edit configs, validate TOML, preview bucket resolutions, and audit local model directories before touching a GPU.
- **Dark / Light themes & 4-locale built-in handbooks**: Full UI and 20 illustrated guidebooks in Simplified Chinese, English, Japanese, and Korean with in-app navigation and inline diagrams.
- **Reuse existing ComfyUI weights**: Point the Model Catalog at an external root folder or bind individual `.safetensors` files directly—no duplicating multi-gigabyte checkpoints.

<div align="center">
  <img src="web/public/guide/05-train.png" alt="LoraFurnace training configuration view" width="96%" />
  <br />
  <sub>Anima training configuration — switch model lines on the left, pick hardware presets on the top bar, and queue single or chained jobs from the sticky footer</sub>
</div>

---

## Model Line Comparison

All three lines share the dataset curation tools and GPU daemon while keeping caches and trained adapters strictly isolated per backbone:

| Model Line | Caption Format | Adapters & Recipes | Typical Starting VRAM | Highlights | Guide |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Anima** | Danbooru tags `.txt` | LoRA / T-LoRA / HydraLoRA / REPA+AdaLN / σ-lowres | 8–16 GB (`low_vram` / `default`) | EasyControl adapters, lossless merge, Turbo distillation & Soup | [English Guide](docs/web-guide/en/anima.md) |
| **MOSS-Image** | Layout-JSON / text | LoRA / LoKr / LoHa (standard / selective / self-distill) | 12–16 GB (int8 default) | Text-to-image & paired i2i workflows, text-cache-only re-encode | [English Guide](docs/web-guide/en/moss.md) |
| **Qwen-Image-2.1** | Natural language `.txt` | LoRA / LoKr / LoHa | 12–24 GB (`qwen_auto` block swap) | 32px-aligned size preview, multi-strength A/B test gallery | [English Guide](docs/web-guide/en/qwen.md) |

---

## Screenshots

<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/01-workbench.png" alt="Workbench overview and telemetry" />
      <br /><sub><b>Workbench Overview</b> · Readiness counters, recent jobs, and live GPU/CPU/RAM telemetry</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/06-moss-light.png" alt="MOSS-Image light theme training view" />
      <br /><sub><b>MOSS-Image (Light Theme)</b> · Recipe selector with inline parameter key tooltips</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/12-qwen-preprocess.png" alt="Qwen-Image-2.1 preprocess view" />
      <br /><sub><b>Qwen-Image-2.1 Preprocess</b> · Resolution distribution preview and text-only cache rebuild</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/11-console-samples-hw.png" alt="Live console dock, samples and hardware metrics" />
      <br /><sub><b>Live Console & Samples</b> · Loss/LR stream, per-job sample gallery, and compact VRAM readout</sub>
    </td>
  </tr>
</table>

<details>
<summary>More views: Model Catalog, Curation, Hardware Presets & Lossless Merge</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/02-models.png" alt="Model catalog and asset binding" />
      <br /><sub><b>Model Catalog</b> · Pack-level status checks and custom ComfyUI weight bindings</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/03-curation-gallery.png" alt="Dataset curation gallery" />
      <br /><sub><b>Dataset Curation</b> · Deduplicate images, edit tags, and export workspaces</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/09-preset-manager.png" alt="Hardware preset manager" />
      <br /><sub><b>Hardware Presets</b> · Customize offload, checkpointing, and JSON overrides per line</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/08-merge.png" alt="Lossless LoRA merge" />
      <br /><sub><b>Model Merge</b> · Bake LoRA or T-LoRA adapters into a standalone base DiT</sub>
    </td>
  </tr>
</table>
</details>

---

## Quick Install

### Prerequisites

- **Python 3.13** and [**uv**](https://docs.astral.sh/uv/)
- **Node.js 20+** and [**pnpm**](https://pnpm.io/)
- **Git** (`make` on Linux / macOS)
- Compatible **NVIDIA CUDA** (or Windows RDNA 4 ROCm) drivers and model weights for GPU training

### Linux / macOS

```bash
git clone https://github.com/buxinzi2233/LoraFurnace.git
cd LoraFurnace

# 1. Detect GPU and sync Python / PyTorch stack (never run bare `uv sync`)
make sync

# 2. Build the Vue 3 frontend
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..

# 3. Launch LoraFurnace (defaults to http://127.0.0.1:7865/)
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

### Launch Options

```bash
make gui                                                      # Reuse last active model line
make gui LINE=moss                                            # Open directly in MOSS-Image
make gui LINE=qwen                                            # Open directly in Qwen-Image-2.1
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser  # Headless / LAN server
```

> [!WARNING]
> **Updates & Environment Safety**
> 1. Always use `make sync` (`py -3.13 tasks.py sync` on Windows) so your GPU-specific PyTorch/FlashAttention stack in `.anima_torch` is preserved.
> 2. Pull updates from this repository and rebuild `web/`. Inherited `install.sh`, `install.ps1`, and `make update` still point to the upstream trainer and may overwrite this Web UI.
> 3. The server can read local directories and launch GPU jobs—keep the default `127.0.0.1` binding unless access is restricted on a trusted network.

---

## Your First LoRA in 4 Steps

1. **Prepare weights**: Open `http://127.0.0.1:7865/`, pick a model line below **LoraFurnace**, and download missing assets or bind existing local checkpoints in **Models** (run `hf auth login` on the host for gated repos).
2. **Curate dataset**: Scan your image folder in **Curation**, remove duplicates, refine captions/trigger words, and click **Export workspace**.
3. **Preprocess & train**: Preview bucket/aligned resolutions in **Preprocess**, build caches, then pick a hardware preset, adapter, and unique output name in **Train** (or use **Preprocess & Train** to chain both).
4. **Verify results**: Watch Loss, VRAM, and periodic samples in **Queue / Console**, then compare the base model against saved checkpoints using fixed prompts and seeds in **Test**.

Read [Your first LoRA](docs/web-guide/en/quickstart.md) or browse the [4-language Handbook Index](docs/web-guide/README.md) for illustrated walkthroughs.

---

## Architecture

```mermaid
flowchart LR
  Browser["Browser · Vue 3 + Pinia<br/>Kohaku Gems UI"] -->|"REST / SSE"| Server["aiohttp Web Server<br/>gui/web/ (127.0.0.1:7865)"]
  Server -->|"Configs / Model Probes / Docs"| Files["configs/ · docs/web-guide/<br/>models/ · anime_tools"]
  Server -->|"Submit / Query / Cancel"| Daemon["anima_daemon<br/>Persistent FIFO GPU Queue"]
  Daemon -->|"Subprocess Dispatch"| Workers["GPU Workers (PyTorch)<br/>Anima · MOSS · Qwen"]
  Workers -->|"stdout.log / progress.jsonl"| Server
```

---

## Development & Verification

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md) before opening a pull request.

```bash
# Frontend dev server with /api proxy to 127.0.0.1:7865
cd web && pnpm dev

# Full frontend & Web API verification
cd web && pnpm typecheck && pnpm test && pnpm build
cd .. && .venv/bin/python -m pytest tests/test_web_api.py -q
```

---

## License & Attribution

- **Toolkit & Web UI**: [MIT License](LICENSE).
- **Upstream projects**: Built on [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora), with portions derived from [kohya-ss/sd-scripts](https://github.com/kohya-ss/sd-scripts) ([Apache License 2.0](LICENSE-APACHE)). See [NOTICE](NOTICE) for full attribution and modification notes.
- **Base model weights**: Anima / CircleStone weights are governed by the **CircleStone Labs Non-Commercial License v1.0** and are not relicensed here. LoRAs, fine-tunes, and merged checkpoints derived from them inherit those non-commercial terms. See [NOTICE](NOTICE).
