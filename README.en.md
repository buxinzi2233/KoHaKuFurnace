<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/kohakufurnace-banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/kohakufurnace-banner-light.svg" />
  <img alt="KoHaKuFurnace — Unified Local LoRA Training Workbench" src="docs/assets/kohakufurnace-banner-dark.svg" width="100%" />
</picture>

<br />

**A Unified Local Web Workbench for Training & Testing LoRAs across Anima, MOSS-Image & Qwen-Image-2.1**

Curate datasets, build native-aspect caches, edit configs, monitor persistent GPU queues, and compare checkpoints side by side in one browser interface.

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Vue 3.5](https://img.shields.io/badge/Vue-3.5-42b883?style=flat-square&logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![aiohttp](https://img.shields.io/badge/Backend-aiohttp-2C5BB4?style=flat-square&logo=aiohttp&logoColor=white)](https://docs.aiohttp.org/)
[![Code License: MIT](https://img.shields.io/badge/Code%20License-MIT-e0a42a?style=flat-square)](LICENSE)
[![Derived Code: Apache 2.0](https://img.shields.io/badge/Derived%20Code-Apache%202.0-5a4fcf?style=flat-square)](LICENSE-APACHE)
[![UI & Assets: KohakuTerrarium](https://img.shields.io/badge/KohakuTerrarium-v1.0%20%7C%20CC%20BY%204.0%20%2F%20NC--SA%204.0-a57eae?style=flat-square)](LICENSE-KOHAKUTERRARIUM)
[![UI & Docs](https://img.shields.io/badge/UI%20%26%20Docs-CN%20%7C%20EN%20%7C%20JA%20%7C%20KO-4c9989?style=flat-square)](docs/web-guide/README.md)

[简体中文](README.md) · **English** · [Quick Install](#quick-install--launch) · [Model Lines](#model-line-technical-comparison) · [Hardware Presets](#hardware-presets--vram-tiers) · [Web API](#web-rest--sse-api-overview) · [4-Lang Handbook](docs/web-guide/README.md) · [Licensing](#licensing-derivative-scope--third-party-attribution)

</div>

---

## Table of Contents

- [Why KoHaKuFurnace?](#why-kohakufurnace)
- [Model Line Technical Comparison](#model-line-technical-comparison)
- [Screenshots](#screenshots)
- [Quick Install & Launch](#quick-install--launch)
- [Hardware Presets & VRAM Tiers](#hardware-presets--vram-tiers)
- [Model Catalog, Environment Variables & Path Reuse](#model-catalog-environment-variables--path-reuse)
- [Your First LoRA & Automated Queue Pipelines](#your-first-lora--automated-queue-pipelines)
- [Architecture, Repository Layout & Persistence](#architecture-repository-layout--persistence)
- [Web REST / SSE API Overview](#web-rest--sse-api-overview)
- [CLI / `make` & MCP Integration](#cli--make--mcp-integration)
- [4-Language Built-in Handbook](#4-language-built-in-handbook)
- [Troubleshooting](#troubleshooting)
- [Development, Verification & Contributing](#development-verification--contributing)
- [Upstream Engine Benchmarks & Technical Index](#upstream-engine-benchmarks--technical-index)
- [Licensing, Derivative Scope & Third-Party Attribution](#licensing-derivative-scope--third-party-attribution)

---

## Why KoHaKuFurnace?

Built on top of the open-source [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora) training engine, **KoHaKuFurnace** preserves the underlying high-precision training pipelines, TOML config chain, and GPU daemon while delivering a unified, calm local Web UI crafted strictly with the **Kohaku Gems** design language:

- **Three model lines, one cohesive workflow**: **Anima**, **MOSS-Image**, and **Qwen-Image-2.1** share the exact same stage navigation (`Workbench → Curation → Preprocess → Train → Test`) across **21 views**, so switching backbones requires zero relearning.
- **Persistent FIFO GPU daemon**: `anima_daemon` runs GPU jobs independently of browser tabs, supporting chained preprocess-to-train pipelines, `not_before` scheduled starts, VRAM-releasing pause/resume (`release_model`), and real-time SSE log/metric streams.
- **Zero-PyTorch Lite Web Mode**: Open the workbench on lightweight machines to edit configs, validate TOML, preview bucket/aligned sizes, and audit local model directories without installing PyTorch.
- **Dark / Light themes, 4 locales & 20 illustrated guides**: Warm-stone surfaces with seven semantic gem tokens, full UI and built-in guidebooks in Simplified Chinese, English, Japanese, and Korean, interactive diagrams, `prefers-reduced-motion` support, and 19 selectable KohakuTerrarium dragon-girl companions.
- **Zero-copy ComfyUI weight reuse**: Point **Models** at an external root folder or bind individual `.safetensors` files directly without duplicating multi-gigabyte checkpoints.

<div align="center">
  <img src="web/public/guide/05-train.png" alt="KoHaKuFurnace Anima training configuration view" width="96%" />
  <br />
  <sub>Anima training configuration: switch model lines on the left rail, pick hardware presets in the toolbar, and queue single, scheduled, or chained runs from the sticky footer</sub>
</div>

---

## Model Line Technical Comparison

All three lines share the `anime_tools` curation workspace and `anima_daemon` queue while keeping caches, invariants, and trained adapters **strictly isolated** (cross-line LoRAs are incompatible, enforced by `tests/test_moss_boundary.py` and `tests/test_qwen21_boundary.py`):

| Dimension | Anima | MOSS-Image | Qwen-Image-2.1 |
| :--- | :--- | :--- | :--- |
| **Backbone** | DiT flow-matching (28 blocks base; 40 blocks Anima-2.9B) | 5B single-stream DiT (fixed 42 blocks) | Fixed 32 `transformer_blocks` (no guidance embedding) |
| **Text Encoder (TE)** | Qwen3-0.6B + `llm_adapter` (optional CJK vocab pack) | Frozen Qwen3.5-9B (`int8` W8A8 default; `fp8` / `bf16` optional) | Qwen3-VL (loaded from Diffusers folder) |
| **TE Padding Rule** | **Must max-pad** (trimming produces black images) | **Never pad** (encode at true length; padding breaks GDN & shifts RoPE) | **Never pad** (use `encoder_hidden_states_mask`) |
| **VAE & Latent Shape** | Qwen-Image VAE (3ch), 5D `(B, C, T=1, H, W)` | FLUX.2 VAE (32ch 2×2-patch), 4D packed `(B, 128, H/16, W/16)` | 4ch RGBA VAE (`z_dim=64`, `/16`), packed 3D `(B, T, 64)` |
| **Resize / Bucketing** | Native-aspect free-fit bands (`EDGE_TOKEN_BANDS`, 512–1536) | Native aspect, both edges **multiples of 16** | Native aspect `calculate_dimensions(res², aspect)`, both edges **multiples of 32** (no crop) |
| **Caption Format** | Danbooru tags `.txt` (supports position & OCR clauses) | Layout-JSON / text (`prompt_tail` & Hangul `token_split`) | Full natural-language descriptions `.txt` |
| **Adapters & Recipes** | LoRA / T-LoRA / HydraLoRA / REPA+AdaLN / σ-lowres / EasyControl / Turbo / Soup | LoRA / LoKr / LoHa (standard / `lora_selective` / `selfdistill`) + paired i2i | LoRA / LoKr / LoHa (`kaiming` / `weight_svd`, `lokr` factor) |
| **Config System** | `base.toml → presets.toml → methods/<m>.toml → CLI` | Flat `--config <file.toml>` (`default → TOML → CLI`) | Flags-only schema (`library/qwen21/requests.py`) |
| **Sampler Defaults** | Standard CFG; Euler Shift 3, etc. | ER-SDE default, Shift 5 (snapped σ), CFG 3 (uncond skips block 22) | `true_cfg_scale` **1.0** default (`>1` adds a second forward/step) |
| **Cache Directory** | `post_image_dataset/lora/` | `post_image_dataset/moss[/<set>]/` (flat, 2 files/image) | `output/qwen21/cache/` (flat `{stem}` key; no duplicate names) |
| **Output Directory** | `output/` | `output/ckpt_moss/` (i2i: `output/ckpt_moss_i2i/`) | `output/qwen21/` |
| **Typical VRAM Start** | 8–16 GB (`low_vram` / `default`) | 8–16 GB (int8 default; `moss_low_vram` swap) | 12–24 GB (`qwen_auto` dynamic block swap) |
| **Built-in Guide** | [Anima Rulebook](docs/web-guide/en/anima.md) | [MOSS-Image Rulebook](docs/web-guide/en/moss.md) | [Qwen-Image-2.1 Rulebook](docs/web-guide/en/qwen.md) |

---

## Screenshots

<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/01-workbench.png" alt="Workbench overview and telemetry" />
      <br /><sub><b>Workbench Overview</b>: readiness counters, recent jobs, and live GPU/CPU/RAM telemetry</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/06-moss-light.png" alt="MOSS-Image light theme training view" />
      <br /><sub><b>MOSS-Image (Light Theme)</b>: recipe switching, inline parameter keys, and sticky footer</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/12-qwen-preprocess.png" alt="Qwen-Image-2.1 preprocess view" />
      <br /><sub><b>Qwen-Image-2.1 Preprocess</b>: 32px-aligned size preview and text-only cache rebuild</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/11-console-samples-hw.png" alt="Live console dock, samples and hardware metrics" />
      <br /><sub><b>Live Console & Samples</b>: Loss/LR charts, per-job sample gallery, and compact VRAM readout</sub>
    </td>
  </tr>
</table>

<details>
<summary>More views (Models, Curation Gallery & Stages, Queue Pipeline, Presets, Merge, EasyControl & Soup)</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/02-models.png" alt="Model catalog and asset binding" />
      <br /><sub><b>Model Catalog</b>: pack-level readiness probes and external ComfyUI weight bindings</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/03-curation-gallery.png" alt="Dataset curation gallery" />
      <br /><sub><b>Dataset Curation (anime_tools)</b>: deduplicate, edit captions, set triggers, and export</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/03b-curation-stages.png" alt="Dataset curation 11-stage form" />
      <br /><sub><b>Curation Stage Form</b>: autotagging, position clauses, OCR, and crop stages</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/04-preprocess.png" alt="Anima preprocess view" />
      <br /><sub><b>Anima Preprocess</b>: native-aspect free-fit bucket preview and VAE / TE / PE caching</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/07-queue.png" alt="Job queue and daemon status" />
      <br /><sub><b>Job Queue</b>: FIFO scheduling, pause/resume/stop controls, and live logs</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/07b-queue-pipeline.png" alt="Scheduled queue pipeline dialog" />
      <br /><sub><b>Queue Pipeline Dialog</b>: chained preprocessing, isolated outputs, and <code>not_before</code></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/09-preset-manager.png" alt="Hardware preset manager" />
      <br /><sub><b>Hardware Presets</b>: customize and persist memory presets independently per line</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/08-merge.png" alt="Lossless LoRA merge" />
      <br /><sub><b>Model Merge</b>: bake LoRA or T-LoRA adapters into a standalone base DiT</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="web/public/guide/05b-train-easycontrol.png" alt="EasyControl conditioning fine-tune" />
      <br /><sub><b>EasyControl</b>: image-conditioned self-attention fine-tuning and paired preprocessing</sub>
    </td>
    <td width="50%" align="center">
      <img src="web/public/guide/10-experimental-soup.png" alt="Experimental Turbo distillation and Soup" />
      <br /><sub><b>Experimental Tools</b>: few-step Turbo distillation and multi-seed Soup merging</sub>
    </td>
  </tr>
</table>
</details>

---

## Quick Install & Launch

### Prerequisites

- **Python 3.13** and [**uv**](https://docs.astral.sh/uv/)
- **Node.js 20+** and [**pnpm**](https://pnpm.io/)
- **Git** (`make` on Linux / macOS)
- Compatible **NVIDIA CUDA** (or Windows RDNA 4 ROCm `gfx1200` / `gfx1201`; see [ROCm guide](docs/installation/rocm.md)) drivers for GPU training and inference

### Linux / macOS

```bash
git clone https://github.com/buxinzi2233/KoHaKuFurnace.git
cd KoHaKuFurnace

# 1. Detect GPU and sync Python / PyTorch stack (never run bare `uv sync`)
make sync

# 2. Install and build the Vue 3 frontend
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..

# 3. Launch KoHaKuFurnace (defaults to http://127.0.0.1:7865/)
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

### Launch Options & CLI Flags

`python -m gui` (`gui/web/cli.py`) accepts:

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--host` | `127.0.0.1` | Host interface to bind (`0.0.0.0` for LAN / RunPod) |
| `--port` | `7865` | HTTP listening port |
| `--mode` | last saved | Initial model line: `anima`, `moss`, or `qwen` |
| `--no-browser` | off | Skip automatically opening a browser tab on launch |
| `--no-daemon` | off | Skip auto-starting `anima_daemon` on launch |

```bash
make gui                                                      # Reuse last active model line
make gui LINE=moss                                            # Open directly in MOSS-Image
make gui LINE=qwen                                            # Open directly in Qwen-Image-2.1
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser  # Headless / LAN server
```

### Lite Web Mode vs Full GPU Environment

| Capability | Lite Web Mode (no PyTorch) | Full Environment (`make sync` + weights) |
| :--- | :---: | :---: |
| Edit configs, validate TOML, manage presets | Yes | Yes |
| Preview buckets/aligned sizes, inspect local models offline | Yes | Yes |
| Browse dataset images and edit captions | Needs `anime_tools` | Yes |
| Cache encoding, training, merging, distillation & generation | No | Yes |

> [!WARNING]
> **Installation, Update & Network Safety**
> 1. **Never run bare `uv sync`**: `make sync` (`py -3.13 tasks.py sync` on Windows) reads `.anima_torch` to preserve custom FlashAttention and `comfy-kitchen` wheels (e.g., `fa2-sm120` on RTX 50-series, `fa2-sm80` on 30/40-series). Bare `uv sync` reverts to stock wheels.
> 2. **Do not run inherited upstream updaters**: `install.sh`, `install.ps1`, and `make update` still point to `sorryhyun/anima_lora` and may overwrite this Web UI. Pull updates from this repository and rebuild `web/`.
> 3. **Keep default loopback binding on personal machines**: The server reads local directories and launches GPU jobs. Only bind `0.0.0.0` behind proper network isolation or authentication.

---

## Hardware Presets & VRAM Tiers

Built-in presets live in `configs/presets.toml` (Anima) and `gui/core/presets.py` (MOSS / Qwen) and are read-only. Custom presets created in **Manage Hardware Presets** persist separately per line in `gui/user_presets.json`:

| Line | Preset ID | Label | Key Values |
| :--- | :--- | :--- | :--- |
| **Anima** | `default` | Default (16GB+) | `blocks_to_swap = 0` (fastest when VRAM fits) |
| **Anima** | `low_vram` | Low VRAM (8GB) | `gradient_checkpointing = true`, `unsloth_offload_checkpointing = true` |
| **Anima** | `graft` | (hidden built-in) | `blocks_to_swap = 20` (data-ratio presets `half`/`quarter`/`tenth`/`debug` also included) |
| **MOSS-Image** | `moss_int8_16gb` (default) | Default int8 (12–16 GB) | `int8 = "stream"`, `stream = "fp32"`, `text_encoder = "int8"`, `blocks_to_swap = 0`, `grad_checkpointing = true` |
| **MOSS-Image** | `moss_low_vram` | Low VRAM int8 + Swap (8–10 GB) | Adds `blocks_to_swap = 20`, `act_offload_blocks = 16` |
| **MOSS-Image** | `moss_bf16_24gb` | Full bf16 (24 GB+) | `int8 = "off"`, `stream = "bf16"`, `text_encoder = "bf16"`, `blocks_to_swap = 0`, `grad_checkpointing = false` |
| **Qwen-Image-2.1** | `qwen_auto` (default) | Auto swap (Recommended) | `blocks_to_swap = null`, `te_blocks_to_swap = null` (auto), `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |
| **Qwen-Image-2.1** | `qwen_low_vram` | Low VRAM Swap (12–16 GB) | `blocks_to_swap = 12`, `te_blocks_to_swap = 12`, `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |
| **Qwen-Image-2.1** | `qwen_24gb` | High VRAM (24 GB+) | `blocks_to_swap = 0`, `te_blocks_to_swap = 0`, `grad_checkpointing = true`, `compile = true`, `compile_seq = "dynamic"` |

---

## Model Catalog, Environment Variables & Path Reuse

`library/downloads.py` is the single source of truth for weight paths (curation/OCR rows come from `anime_tools.downloads`). All packs land under `<repo>/models/`. Qwen-Image-2.1 resolves as a standard Diffusers folder defaulting to `models/qwen_image_2.1/`.

### Downloadable Packs (`make download-model ARGS=<pack>`)

| Pack ID | Line / Stage | Contents & Purpose |
| :--- | :--- | :--- |
| `anima` | Anima base (required) | DiT (`anima-base-v1.0.safetensors`), Qwen3-0.6B TE, Qwen-Image VAE (~5 GB) |
| `anima-dit-int8` | Anima `--int8` | 28-block INT8 GPTQ forward copies (~2.4 GB; 40-block 2.9B needs its own file) |
| `anima-pixel-head` | Anima inference | `--decoder pixel_head` ×1 (`base` / `base_v2` / `sharp` / `rgba`) & ×2 decoders (~95–100 MB each) |
| `anima-vae-sorry` | Anima optional VAE | Texture-tuned Qwen-Image VAE (~510 MB; selected via `--vae` / `ANIMA_VAE`; encoder updated 2027-01-01, refresh with `--force`) |
| `cjk` | Anima CJK captions | CJK vocab pack (`anima_cjk_vocab_pack_jp_v2`, ~285 MB, on by default) |
| `pe` | Anima CMMD | `PE-Core-L14-336.pt` (`use_cmmd` validation metric, off by default) |
| `moss-base` | MOSS-Image base | 5B DiT, FLUX.2 VAE & tokenizer (~10 GB; bf16 TE split into its own pack) |
| `moss-sft` | MOSS-Image SFT | SFT DiT alone (~10 GB; reuses `moss-base` TE / VAE / tokenizer) |
| `moss-dit-int8` | MOSS default | INT8 GPTQ forward copies of Base DiT's 252 block linears (~5 GB) |
| `moss-te-int8` | MOSS default TE | Qwen3.5-9B INT8 W8A8 (~9.2 GB; all 32 layers fit on 16 GB) |
| `moss-te-fp8` | MOSS optional TE | Qwen3.5-9B float8_e4m3fn (~9.2 GB; also works in ComfyUI) |
| `moss-te-bf16` | MOSS optional TE | Qwen3.5-9B bf16 reference shards (~16.8 GB; fetched on demand for `text_encoder=bf16`) |
| `tagger` | Curation | `anima-tagger` checkpoint and `pixai-tagger-v1.0` backbone (gated if required) |
| `masking` | Masking | `facebook/sam3` (gated; requires `hf auth login`) and `soft_prompt` |
| `grouping` | REPA / grouping | `facebook/PE-Spatial-B16-512` (REPA feature cache & clustering) |
| `tags` | Tag knowledge base | `Localsmile/danbooru_KR_wiki_tag_search` and `isek-ai/danbooru-wiki-2024` |
| `ocr` | Manga / text OCR | `PaddleOCR-VL-1.6`, `paddleocr-vl-{1.6,1.8}` fine-tunes/LoRAs & `AnimeText_yolo` |

> `make download-models` fetches the first-run mandatory set (`anima_dit`, `anima_te`, `anima_vae`, `pe_spatial`, `vocab_pack`, `tagger`, `danbooru_tags`, `danbooru_tags_en`), skipping gated repositories that need separate approval.

### Environment Variables (`.env` supported; see `.env.example`)

| Env Var | TOML Key | Default / Purpose |
| :--- | :--- | :--- |
| `ANIMA_HOME` | — | Repo root anchor for relative paths |
| `ANIMA_DIT` | `pretrained_model_name_or_path` | `models/diffusion_models/anima-base-v1.0.safetensors` (also read by `inference.py` / `make test`) |
| `ANIMA_TEXT_ENCODER` | `qwen3` | `models/text_encoders/qwen_3_06b_base.safetensors` (also read by `inference.py` / `make test`) |
| `ANIMA_VAE` | `vae` | `models/vae/qwen_image_vae.safetensors` (also read by `inference.py` / `make test`) |
| `ANIMA_VOCAB_PACK` | `vocab_pack` | `models/vocab_packs/anima_cjk_vocab_pack_jp_v2` (stem prefix) |
| `ANIMA_MOSS_MODEL_DIR` | form `model_dir` | `models/moss_image/` (MOSS Diffusers model folder) |
| `ANIMA_MOSS_DIT` / `ANIMA_MOSS_TE` / `ANIMA_MOSS_VAE` | form `dit` / `te_file` / `vae` | Reuse single-file ComfyUI MOSS weights (int8 DiT, int8/bf16 TE, FLUX.2 VAE) |
| `ANIMA_QWEN21_MODEL_DIR` | form `model_dir` | `models/qwen_image_2.1/` (priority: `model_dir > ENV > default`) |
| `HF` | — | Hugging Face token (or run `hf auth login`) |

Custom bindings configured in **Models** are passed into job environments and submission snapshots; individual file bindings take priority over custom root directories without altering existing shells.

---

## Your First LoRA & Automated Queue Pipelines

1. **Prepare weights**: Launch `http://127.0.0.1:7865/`, pick a model line below **KoHaKuFurnace**, and download or bind weights in **Models** (`hf auth login` for gated repos).
2. **Curate dataset**: Scan your folder in **Curation**, deduplicate, edit captions/trigger words, and click **Export workspace** (reserve 2–3 held-out test prompts).
3. **Preprocess & train**: Preview bucket/aligned sizes in **Preprocess**, build caches, then pick a hardware preset, adapter, and unique output name in **Train** (or click **Preprocess & Train** to chain both).
4. **Verify results**: Watch Loss/LR, VRAM, and sample previews in **Queue / Console**, then compare base vs checkpoints with fixed prompts and seeds in **Test**.

### Scheduling Pipelines via `POST /api/daemon/enqueue-pipeline`

`not_before` accepts `HH:MM` or `YYYY-MM-DD HH:MM` (server local time) and appends to the FIFO queue when reached. Each submission freezes its `config_snapshot`:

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

> Regular pause freezes the process while holding VRAM. Supported `train.py` runs can pause with `release_model` to save state, free VRAM, and rejoin at the head of the queue on resume.

---

## Architecture, Repository Layout & Persistence

```mermaid
flowchart LR
  Browser["Browser · Vue 3.5 + Pinia<br/>Kohaku Gems UI (21 Views)"] -->|"REST / SSE"| Server["aiohttp Web Server<br/>gui/web/ (127.0.0.1:7865)"]
  Server -->|"Configs / Probes / Docs"| Files["configs/ · docs/web-guide/<br/>models/ · anime_tools"]
  Server -->|"Submit / Pause / Stop"| Daemon["anima_daemon<br/>Persistent FIFO GPU Queue"]
  Daemon -->|"Subprocess Dispatch"| Workers["GPU Workers (PyTorch)<br/>Anima · MOSS · Qwen"]
  Workers -->|"stdout.log / progress.jsonl"| Server
```

### Top-Level Layout

```text
KoHaKuFurnace/
├── web/                  # Vue 3.5 + TypeScript + Pinia + Vite frontend (21 views, Kohaku Gems tokens & tests)
│   └── public/guide/     # 20 sanitized 1280×800 interface screenshots
├── gui/                  # Torch-free / Qt-free aiohttp backend and form/submission contracts
│   ├── web/              # cli.py, app.py, and 9 REST/SSE route modules
│   ├── core/             # Config merging, hardware presets, model path resolution, probes, snapshots
│   ├── jobs/             # anima_daemon client and progress tailing
│   ├── i18n/             # cn / en / ja / ko backend string tables
│   └── explanations/     # 4-locale field tooltips and method help HTML
├── anima_daemon/         # Persistent GPU queue daemon and MCP server (mcp.py)
├── anima_lora/           # Programmatic Anima embedder façade
├── library/              # Model lines and shared runtime infrastructure
│   ├── anima/            # Anima DiT, fp32 stream, int8, pixel_head, vocab pack
│   ├── moss/             # MOSS-Image DiT, int8/fp8 TE, cache/train/gen/i2i/CNS/DAVE
│   ├── qwen21/           # Qwen-Image-2.1 requests, block-swapped loader, LoRA, cache/train/gen
│   ├── lines/            # Shared request base, LoRA/LoKr/LoHa adapters & scan counts
│   ├── runtime/          # Block swap, offloading, dynamo config, progress streaming
│   └── models/           # Shared model implementations (incl. Apache-2.0 qwen_vae.py)
├── networks/             # Anima adapter families (LoRA/T-LoRA/HydraLoRA/EasyControl) & calibration
├── configs/              # base.toml, presets.toml, gui-methods/, methods/, moss/, easycontrol/
├── scripts/              # Thin CLI entry points (preprocess/, moss/, qwen21/, distill_turbo/, soup/, tasks/)
├── i2i_tasks/            # Model-agnostic paired i2i staging configs and scripts
├── custom_nodes/         # ComfyUI custom nodes and sync scripts
├── examples/             # Programmatic API example scripts
├── bench/                # Precision, throughput, and A/B benchmarking harness
├── docker/               # Container build assets
├── docs/                 # 4-lang web guide (web-guide/), installation & technical docs
└── tests/                # Unit, line-boundary guard, and Web API contract tests (test_web_api.py)
```

### Configuration Persistence

| File | Purpose |
| :--- | :--- |
| `gui/gui_settings.json` | Active line, locale, theme, preset choices, custom model paths, and MOSS / Qwen forms |
| `gui/user_presets.json` | Custom hardware presets scoped separately to `anima`, `moss`, and `qwen` |
| `configs/presets.toml` | Read-only built-in Anima hardware and data-ratio presets |
| `configs/moss/` | Flat MOSS-Image TOML recipes (later files override earlier ones; CLI wins) |
| `configs/gui-methods/` | Anima UI variants (user clones live under `custom/`) |

---

## Web REST / SSE API Overview

`gui/web/routes/` registers **88 routes** across 9 torch-free, Qt-free modules:

| Route Module | Count | Representative Endpoints | Responsibility |
| :--- | :---: | :--- | :--- |
| `system.py` | 15 | `GET /api/health`, `GET /api/system/telemetry`, `GET/POST/DELETE /api/presets`, `GET/PATCH /api/settings`, `GET /api/guidebook`, `GET /api/mcp`, `GET /api/fs/list` | Health, GPU/CPU/RAM/disk telemetry, presets CRUD, i18n, handbook, directory browser |
| `anima.py` | 17 | `GET /api/anima/variants`, `GET/POST /api/anima/config/{variant}`, `POST /api/anima/preflight/{variant}`, `POST /api/anima/train`, `GET/POST /api/anima/test/*` | Anima variants, TOML sync/clean, preflight, training & test generation |
| `services.py` | 14 | `GET /api/models`, `POST /api/models/paths`, `POST /api/models/download`, `GET /api/kernels`, `GET/POST /api/tensorboard/*`, `GET /api/samples`, `GET /api/media` | Model catalog & bindings, kernels, TensorBoard control, samples & safe media serving |
| `daemon.py` | 11 | `GET /api/daemon/status`, `POST /api/daemon/enqueue-pipeline`, `POST /api/daemon/jobs/{id}/{pause\|resume\|stop}`, `GET /api/daemon/events` (SSE), `GET /api/daemon/jobs/{id}/logs` (SSE), `GET /api/daemon/jobs/{id}/metrics` | Queue control, scheduled pipelines, SSE streams & Loss/LR metrics |
| `curation.py` | 8 | `GET /api/curation/state`, `GET /api/curation/items`, `POST /api/curation/caption`, `POST /api/curation/exclude`, `POST /api/curation/stage/run` | `anime_tools` gallery, caption edits, exclusions & 11-stage runs |
| `moss.py` | 8 | `GET /api/moss/t2i/state`, `POST /api/moss/t2i/{save\|recipe\|preview\|run}`, `GET/POST /api/moss/i2i/*` | MOSS-Image t2i & paired i2i forms, previews & submissions |
| `toolkits.py` | 7 | `GET /api/toolkits/merge/scan`, `POST /api/toolkits/merge/{inspect\|run}`, `POST /api/toolkits/turbo/run`, `POST /api/toolkits/soup/run` | Model merge, EasyControl sectioned configs, Turbo & Soup runs |
| `preprocess.py` | 4 | `GET /api/preprocess/state`, `POST /api/preprocess/{save\|preview\|run}` | Anima preprocess config, bucket preview & run submission |
| `qwen.py` | 4 | `GET /api/qwen/state`, `POST /api/qwen/{save\|preview\|run}` | Qwen-Image-2.1 form, 32px preview & run submission |

---

## CLI / `make` & MCP Integration

### Common `make` Targets (`make help` lists all)

| Category | Targets |
| :--- | :--- |
| Setup & Launch | `make sync` · `make gui` · `make gui LINE=moss` · `make gui LINE=qwen` |
| Models | `make download-model` · `make download-models` · `make download-model ARGS=moss-base` |
| Curation & Preprocess | `make caption-autotag` · `make curate-group` · `make mask` · `make preprocess` · `make preprocess-te` |
| Anima Training | `make print-config METHOD=lora PRESET=default` · `make lora` · `make lora-gui GUI_PRESETS=tlora` · `make turbo` · `make soup TARGET=artist` · `make merge ADAPTER_DIR=output/ckpt` |
| EasyControl / i2i | `make i2i-stage TASK=colorize` · `make i2i-preprocess TASK=colorize [MODEL=moss]` · `make easycontrol EASYADAPTER=colorize` |
| Inference & Logs | `make test NOLORA=1` · `make gen SPECTRUM=1` · `make run-status RUN=name` |
| Queue Daemon | `make daemon` · `make daemon-status` · `make daemon-jobs` · `make daemon-run ARGS="..."` · `make daemon-log JOB=id` · `make daemon-pause [RELEASE=1]` · `make daemon-resume` · `make daemon-kill JOB=id` · `make daemon-prune` |
| Dev & Tests | `make test-unit` · `make test-unit ARGS="-m core"` · `make vendor-sync` |

> For MOSS and Qwen CLIs, route through `anima_daemon` with `--stall-timeout 900`:
> `make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml ..."`
> `make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache ..."`

### MCP Server (`anima_daemon/mcp.py`)

Copy the ready-to-use config from **Settings**:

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
> Expose MCP only to trusted clients. Start with read-only tools (`health`, `list_jobs`, `get_progress`, `tail_logs`). `submit_command` executes commands on the host and `shutdown` stops the entire queue.

---

## 4-Language Built-in Handbook

| Language | Quick Start | Anima | MOSS-Image | Qwen-Image-2.1 | Architecture & CLI |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **简体中文** | [第一份 LoRA](docs/web-guide/cn/quickstart.md) | [完全手册 I](docs/web-guide/cn/anima.md) | [完全手册 II](docs/web-guide/cn/moss.md) | [完全手册 III](docs/web-guide/cn/qwen.md) | [附录 IV](docs/web-guide/cn/architecture.md) |
| **English** | [Your first LoRA](docs/web-guide/en/quickstart.md) | [Rulebook I](docs/web-guide/en/anima.md) | [Rulebook II](docs/web-guide/en/moss.md) | [Rulebook III](docs/web-guide/en/qwen.md) | [Appendix IV](docs/web-guide/en/architecture.md) |
| **日本語** | [初めての LoRA](docs/web-guide/ja/quickstart.md) | [ガイド I](docs/web-guide/ja/anima.md) | [ガイド II](docs/web-guide/ja/moss.md) | [ガイド III](docs/web-guide/ja/qwen.md) | [付録 IV](docs/web-guide/ja/architecture.md) |
| **한국어** | [첫 LoRA 학습](docs/web-guide/ko/quickstart.md) | [안내서 I](docs/web-guide/ko/anima.md) | [안내서 II](docs/web-guide/ko/moss.md) | [안내서 III](docs/web-guide/ko/qwen.md) | [부록 IV](docs/web-guide/ko/architecture.md) |

---

## Troubleshooting

| Symptom | Fix |
| :--- | :--- |
| Missing `web/dist/index.html` error | Run `cd web && pnpm install --frozen-lockfile && pnpm build`, then refresh. |
| "Lite Web Mode (PyTorch not installed)" banner | Run `make sync` from repo root and ensure the web server and daemon share `.venv`. |
| Weights exist locally but show missing | Verify custom root or per-file bindings in **Models** (file bindings override root). For Qwen, confirm `model_index.json`, `transformer/`, `text_encoder/`, `vae/`, and `scheduler/`. |
| Qwen preprocess locked with duplicate stem warning | Qwen caches flatten by `{stem}`; rename colliding files across subfolders and click **Rescan**. |
| Edited `.txt` captions do not affect training | Check the **stale text caches** count in MOSS/Qwen Preprocess and click **Re-encode text cache only**. |
| Job stays queued indefinitely | Check if the queue is paused, `not_before` is in the future, or an earlier chained job failed; inspect the live console tail. |
| Frontend changes do not show up | Use `cd web && pnpm dev` (proxies `/api` to `7865`) during development, or rebuild with `pnpm build` for production. |

---

## Development, Verification & Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md) before opening issues or pull requests.

```bash
# Vite dev server with /api proxy to 127.0.0.1:7865
cd web && pnpm dev

# Typecheck, unit & design-token guard tests, production build
cd web && pnpm typecheck && pnpm test && pnpm build

# Web API contract tests (CPU-only)
cd .. && .venv/bin/python -m pytest tests/test_web_api.py -q

# Core boundary & line-invariant tests
make test-unit ARGS="-m core"

# GPU tests (pytest hides CUDA_VISIBLE_DEVICES by default)
ANIMA_TEST_GPU=1 make daemon-run ARGS="--stall-timeout 300 -m pytest tests/test_moss_int8.py -q"
```

---

## Upstream Engine Benchmarks & Technical Index

<details>
<summary><b>Expand reference benchmarks & low-level docs (from anima_lora; not re-benchmarked in this fork)</b></summary>

### Reference Speed & Precision (RTX 5070 Ti, Rank 32, 1024²)

| Model Line | Speed | Peak VRAM | Error vs pure bf16 |
| :--- | :--- | :--- | :--- |
| **Anima** (bf16 blocks + fp32 stream) | 0.52 s/image | 14.7 GB | [3–5× lower](docs/anima/optimizations/fp32_stream.md) |
| **MOSS-Image** (int8 blocks + fp32 stream) | [0.86 s/step](docs/moss/optimization/training_step.md) | 12.8 GB | [up to 1.7× lower](docs/moss/optimization/int8.md#accuracy) |

- **Default optimizations**: [SVD-Down LoRA init](docs/anima/methods/svd-down-lora.md), [T-LoRA timestep masking](docs/anima/methods/timestep_mask.md), [Adam channel scaling](docs/anima/optimizations/channel_scaling.md), [native-aspect free-fit bucketing](docs/anima/optimizations/for_compile.md), [AdaLN low-rank deltas](docs/anima/methods/adaln.md), [CJK vocab pack](docs/anima/methods/cjk_vocab_pack.md).
- **Inference stack** ([overview](docs/anima/inference/README.md)): [Spectrum](docs/inference/spectrum.md), [CNS](docs/inference/cns.md), [DAVE](docs/inference/dave.md), [SMC-CFG](docs/anima/inference/smc_cfg.md), [Modulation Guidance](docs/anima/inference/mod-guidance.md), [SPD](docs/anima/inference/spd.md), [Embedding Inversion](docs/anima/inference/invert.md), [Pixel Head](docs/anima/inference/pixel_head.md).
- **Training extensions**: [HydraLoRA](docs/anima/methods/hydra-lora.md), [Turbo distillation](docs/anima/methods/turbo.md), [EasyControl](docs/anima/experimental/easycontrol.md), [Anima-2.9B depth support](docs/anima/methods/anima-2.9b.md).
- **More docs**: [Docs Index](docs/README.md) · [Training Guide](docs/anima/guidelines/training.md) · [Inference Guide](docs/anima/guidelines/inference.md) · [Differences from ComfyUI](docs/anima/guidelines/difference_between_comfy.md) · [ROCm Setup](docs/installation/rocm.md).

</details>

---

## Licensing, Derivative Scope & Third-Party Attribution

> [!IMPORTANT]
> This project uses a **multi-layer licensing model**. The root [MIT License](LICENSE) covers **only** `anima_lora` / KoHaKuFurnace's own source code. It does **not** relicense retained **Apache-2.0** derived code, **KohakuTerrarium License v1.0** UI/design assets, dragon-girl illustrations (**CC BY 4.0** / **CC BY-NC-SA 4.0**), third-party packages, or any external model weights.

### 1. Repository Source Code (MIT License)

- **Scope**: KoHaKuFurnace application logic (`web/src/` excluding `kohaku-gems.css` and `mascots/`), Web backend (`gui/web/`, `gui/core/`), `anima_daemon/`, and the training/inference pipeline derived from [sorryhyun/anima_lora](https://github.com/sorryhyun/anima_lora).
- **Copyright**: Copyright (c) 2026 Seunghyun Ji (upstream). Full text in [LICENSE](LICENSE).
- **Summary**: Permits free use, copying, modification, merging, publication, distribution, sublicensing, and sale, provided the copyright and MIT permission notices remain intact. Provided "AS IS" without warranty of any kind.

### 2. KohakuTerrarium / Kohaku Gems Design System & 19 Dragon-Girl Assets (Separate Terms!)

The frontend design system (`web/src/styles/kohaku-gems.css`) and the 19 dragon-girl companion illustrations under `web/public/mascots/` originate from [**Kohaku-Lab/KohakuTerrarium**](https://github.com/Kohaku-Lab/KohakuTerrarium). They are **not** covered by this repository's MIT License, and **design-system code/tokens vs. character illustrations carry distinct licenses**:

#### 2.1 Design System & UI Primitives (KohakuTerrarium License, Version 1.0)

- **Full license text**: [LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM) (`Version 1.0, April 2026`, based on Apache License 2.0 with Additional Terms; GitHub SPDX reports `NOASSERTION`).
- **Copyright & source**: `Copyright 2024-2026 Shih-Ying Yeh (KohakuBlueLeaf) and contributors` · [Kohaku-Lab/KohakuTerrarium](https://github.com/Kohaku-Lab/KohakuTerrarium).
- **Scope**: CSS tokens, warm-stone & seven-gem palette specs, layout primitives, and derived styles (`web/src/styles/kohaku-gems.css`, etc.) originating from KohakuTerrarium / Kohaku Gems.
- **Key mandatory additional terms**:
  - **Section 4 (Redistribution)**: Must include a copy of [LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM), retain copyright/attribution/NOTICE notices, and mark modified files.
  - **Section 5 (Naming Requirement)**: Any Derivative Work, software product, package, or Service that incorporates, is built upon, or is substantially derived from the Work **MUST include `"Kohaku"` or `"Terrarium"`** in its product name, package name, or primary branding (internal undistributed tools, academic citations, and PRs back upstream are exempt).
  - **Section 6 (Attribution Requirement)**: MUST provide visible attribution to **`KohakuTerrarium`** with a link to **`https://github.com/Kohaku-Lab/KohakuTerrarium`** in a location reasonably discoverable by end users (GUI About/Settings page, README/docs, package metadata, etc.).
- **Design reference note**: The Kohaku Gems handbook also credits [`LeoStehlik/no-slop-ui`](https://github.com/LeoStehlik/no-slop-ui) (MIT License) for UI rule concepts.

> [!NOTE]
> **Compliance Status under KohakuTerrarium License v1.0**
> 1. **Section 5 (Naming)**: The product name and UI branding are now **`KoHaKuFurnace`** (containing `KoHaKu`), and `web/package.json` retains `anima-lora-kohaku-ui`.
> 2. **Section 6 (In-App Attribution)**: Visible `KohakuTerrarium` attribution and its repository link are now displayed in the Web UI (**Settings → About & Attribution**, `SettingsView.vue`, all 4 locales), in this README, in [LICENSE-KOHAKUTERRARIUM](LICENSE-KOHAKUTERRARIUM), and in [NOTICE-MASCOTS.md](web/public/mascots/NOTICE-MASCOTS.md).

#### 2.2 19 Dragon-Girl Illustrations (`web/public/mascots/`, Dual Creative Commons Licenses)

Per upstream [**`LICENSE-figures.md`**](https://github.com/Kohaku-Lab/KohakuTerrarium/blob/main/LICENSE-figures.md), the character figures are **not** covered by `KohakuTerrarium License v1.0`; they carry separate Creative Commons licenses (also updated in [web/public/mascots/NOTICE-MASCOTS.md](web/public/mascots/NOTICE-MASCOTS.md)):

| Asset Scope | License | Key Terms |
| :--- | :--- | :--- |
| **18 figures except `kohaku`**: `kt`, `iolite`, `aquamarine`, `celestite`, `fluorite`, `taaffeite`, `opal`, `moss-agate`, `jade`, `sunstone`, `lapis`, `sapphire`, `obsidian`, `black-jade`, `coral`, `rubellite`, `onyx`, `shell` | [**CC BY 4.0**](https://creativecommons.org/licenses/by/4.0/) | Use, modify, share, and **commercial use** permitted with attribution, license link, and indication of changes |
| **`kohaku` (琥珀)**: `web/public/mascots/kohaku/` | [**CC BY-NC-SA 4.0**](https://creativecommons.org/licenses/by-nc-sa/4.0/) | When extracted outside KohakuTerrarium itself: **Non-Commercial (NC) only**, **ShareAlike (SA)** for derivatives, plus attribution, license link, and indication of changes |

- **Required attribution**: `© Kohaku-Lab, https://github.com/Kohaku-Lab/KohakuTerrarium`
- **Changes made**: Packaged with web sprite sheets and `loops.json` animation-frame metadata for `DragonGirlCompanion.vue`.
- *Note: Upstream permits commercial use of `kohaku` only as part of KohakuTerrarium itself; once used separately in another project (such as this workbench), **CC BY-NC-SA 4.0 applies**. For commercial redistribution, remove `web/public/mascots/kohaku/` and switch the default companion.*

### 3. Other Bundled / Derived Open-Source Code & Dependencies (Apache-2.0 & Others)

| Component / Path | Upstream & Copyright | License | Notes |
| :--- | :--- | :--- | :--- |
| Derived training/base code | [kohya-ss/sd-scripts](https://github.com/kohya-ss/sd-scripts) · Copyright (c) kohya-ss and the sd-scripts contributors | [Apache License 2.0](LICENSE-APACHE) | Derived portions remain under Apache-2.0; full text & modification notice in [NOTICE](NOTICE) |
| `library/models/qwen_vae.py` | Qwen-Image Team, Wan Team & HuggingFace Team (from [Wan-Video/Wan2.1](https://github.com/Wan-Video/Wan2.1) Video VAE) · Copyright 2025 | [Apache License 2.0](LICENSE-APACHE) | Single-image causal conv VAE implementation retaining original header notice |
| UI Icons (`kg-i-*` & gem glyph) | IBM Carbon Icons (`web/src/styles/kohaku-gems.css` & `docs/assets/kohakufurnace-banner-*.svg`) | Apache License 2.0 | Attribution retained in CSS comments |
| `anime_tools` (pinned tag `v0.28.0`) | [sorryhyun/anime_tools](https://github.com/sorryhyun/anime_tools) | MIT License | External dependency for curation, tagging, OCR, masking & grouping |
| `comfy-kitchen` (custom build dep) | [sorryhyun/comfy-kitchen](https://github.com/sorryhyun/comfy-kitchen) | Apache License 2.0 | Quantized/int8 linear backend declared in `pyproject.toml` |
| Runtime / Frontend Libraries | Vue 3, Pinia, Vue Router, Vite, TypeScript, aiohttp, markdown-it, splitpanes, Noto Sans SC, PyTorch, etc. | Respective OSS licenses | Exact versions pinned in `pyproject.toml`, `uv.lock`, and `web/package.json` |

**Summary of Apache-2.0 Section 4(b) Modifications** (full statement in [NOTICE](NOTICE)): Substantially modified from `kohya-ss/sd-scripts` by (1) re-targeting from Stable Diffusion to Anima DiT flow-matching, (2) replacing dataset/caching/strategy/loading layers, (3) adding OrthoLoRA, T-LoRA, HydraLoRA, FeRA, ChimeraHydra, IP-Adapter, EasyControl, Spectrum, SPD, SMC-CFG, and modulation guidance, and (4) restructuring into `library/`, `networks/`, `anima_lora/`, task runner, and Web UI.

### 4. External Model Weights & Datasets (NOT redistributed in this repo)

> Only three small calibration/empty tensors are tracked in git (`library/anima/assets/_anima_uncond_te.safetensors`, `library/moss/calibration/coarse_dirs.safetensors`, `networks/calibration/sam3_girl_prompt.safetensors`). All base, quantized, tagger, and OCR weights are downloaded separately from upstream:

| Repository / Model | Role | License | Notes & Access |
| :--- | :--- | :--- | :--- |
| [`circlestone-labs/Anima`](https://huggingface.co/circlestone-labs/Anima) | Anima base DiT, TE & VAE | **CircleStone Labs Non-Commercial License** | Repo [NOTICE](NOTICE) cites **v1.0**; upstream cards may update versions (e.g., v1.2)—**check the `LICENSE` shipped with your downloaded weights**. Commercial rights via [CircleStone Labs LLC](https://huggingface.co/CircleStoneLab) |
| [`OpenMOSS-Team/MOSS-Image-Base`](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base) / [`MOSS-Image-SFT`](https://huggingface.co/OpenMOSS-Team/MOSS-Image-SFT) | MOSS-Image 5B DiT & pipeline | **Apache License 2.0** | Commercial and non-commercial use allowed under Apache-2.0 terms |
| `Qwen/Qwen3.5-9B` | MOSS-Image text encoder | **Apache License 2.0** | Used with MOSS; see note below for quantized derivatives |
| `Qwen/Qwen-Image-2.1` | Qwen-Image-2.1 backbone | **Qwen Research License** (`qwen-research`) | Primarily restricted to non-commercial research & evaluation; inspect model card |
| `black-forest-labs/FLUX.2` VAE | MOSS-Image VAE component | **Varies by upstream tier** | FLUX.2 tiers differ (e.g., non-commercial dev vs Apache-2.0 klein); inspect bundled `LICENSE` |
| [`facebook/sam3`](https://huggingface.co/facebook/sam3) | Segmentation & masking | **Meta SAM License** (custom) | **Gated repo**; request access and run `hf auth login` |
| [`facebook/PE-Core-L14-336`](https://huggingface.co/facebook/PE-Core-L14-336) | CMMD metric (`pe`) | **Apache License 2.0** | — |
| [`facebook/PE-Spatial-B16-512`](https://huggingface.co/facebook/PE-Spatial-B16-512) | REPA & grouping | **Apache License 2.0** | — |
| [`PaddlePaddle/PaddleOCR-VL-1.6`](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6) | OCR base (`ocr`) | **Apache License 2.0** | — |
| [`pixai-labs/pixai-tagger-v1.0`](https://huggingface.co/pixai-labs/pixai-tagger-v1.0) | Autotagger backbone | **Apache License 2.0** | Login required if gated |
| [`deepghs/AnimeText_yolo`](https://huggingface.co/deepghs/AnimeText_yolo) | Comic text detection | **GNU GPL v3.0** | Copyleft; review GPL-3.0 obligations before redistributing |
| `sorryhyun/*` derived packs (`anima-base-v1.0-int8`, `anima-pixel-decoder`, `anima-vocab-pack-cjk`, `MOSS-Image-Base-int8`, `MOSS-Image-Qwen3.5-9B-{int8,fp8}`, `anima-tagger`, `paddleocr-vl-*`) | Quantized copies, decoders, vocab pack, tagger/OCR FTs | **Per each HF repo card** | As quantized/fine-tuned derivatives, **inherit upstream base model restrictions** |
| `Localsmile/danbooru_KR_wiki_tag_search`, `isek-ai/danbooru-wiki-2024` | Tag wiki KBs (`tags`) | **Per each HF repo card** | Not bundled or relicensed here |

### 5. Practical Boundary: Derivatives (LoRAs / Merges) vs Outputs (Generated Images)

| Model Line | LoRAs / Fine-tunes / Merges (Derivatives) | Generated Images (Outputs) |
| :--- | :--- | :--- |
| **Anima (CircleStone)** | Under [NOTICE](NOTICE) and CircleStone NCL section 1(a), LoRAs, textual inversions, fine-tunes, and merged checkpoints derived from Anima weights are **Derivatives** and **inherit non-commercial terms** regardless of the toolkit's MIT license | Under [NOTICE](NOTICE) (citing section 2(d)), CircleStone Labs claims no ownership in Outputs; confirm exact restrictions and commercial terms in the `LICENSE` shipped with your downloaded weight version |
| **MOSS-Image (OpenMOSS)** | Derivatives of `Apache-2.0` weights follow Apache-2.0 attribution/notice obligations; the MIT toolkit adds no non-commercial restriction | Subject to applicable base-model terms and rights in your training data |
| **Qwen-Image-2.1** | Subject to the upstream **Qwen Research License** covering research/evaluation vs commercial use; check the official model card | Same — verify upstream terms and third-party rights before commercial use |

> *Disclaimer: This licensing summary reflects `LICENSE`, `LICENSE-APACHE`, `LICENSE-KOHAKUTERRARIUM`, `NOTICE`, `web/public/mascots/NOTICE-MASCOTS.md`, and public upstream repo/model cards as an engineering reference and **is not legal advice**. Always review the exact upstream `LICENSE` files before redistribution or commercial deployment.*
