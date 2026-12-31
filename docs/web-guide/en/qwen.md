# KoHaKuFurnace · Complete Core Rulebook III · Qwen-Image-2.1 Manual

Qwen-Image-2.1 is the third first-class model line in the workbench. It shares the same Kohaku Gems layout, daemon queue and Curation studio with Anima and MOSS-Image, built on a Qwen3-VL text encoder and 32-pixel-aligned native-aspect latents.

## 1. Switch to Qwen-Image-2.1 and verify local weights

Select **Qwen** in the top-left **Anima | MOSS | Qwen** switcher (or launch directly with `make gui LINE=qwen` or `.venv/bin/python -m gui --mode qwen`). The left navigation preserves the exact positive workflow used across all three lines: [Workbench](/) -> [Curation](/curation) -> [Preprocessing](/qwen/preprocess) -> [Training config](/qwen/train) -> [Test generation](/qwen/test).

Qwen-Image-2.1 loads a standard Diffusers folder rather than split catalog files. Resolution order is:

| Priority | Source | Notes |
| --- | --- | --- |
| 1 | Advanced form field `model_dir` | Overrides the model path for the current cache, train or test stage |
| 2 | Environment variable `ANIMA_QWEN21_MODEL_DIR` | Can be exported in the shell or stored in `.env` at the repository root |
| 3 | Default folder `models/qwen_image_2.1/` | Must contain `model_index.json`, `transformer/`, `text_encoder/`, `vae/` and `scheduler/` |

The [Models](/models) page displays a dedicated local-weights status card for Qwen-Image-2.1 showing the resolved path and readiness dot. Whenever `model_index.json` is missing, an amber banner appears on the Qwen preprocess, train and test views.

> [!NOTE]
> Because Qwen-Image-2.1 checkpoints and Qwen3-VL are large, the backend submits all Qwen daemon jobs with `stall_timeout = 900` seconds so cold loads and first-run `torch.compile` warmup are never falsely aborted.

## 2. Caching, 32-pixel size preview and flat-stem safety

Open [Preprocessing](/qwen/preprocess). Like Anima and MOSS, the top overview card displays source path, cache folder and six scan counts (images, cached latents, valid text caches, captioned pairs, stale text caches and duplicate filenames).

```diagram
moss-vs-anima
```

![Qwen-Image-2.1 preprocessing screen with size preview and shared curation notice](/guide/12-qwen-preprocess.png)

### Three caching invariants

1. **Shared curation, pure caching**: `src` defaults to `post_image_dataset/resized` so Qwen directly reuses images and revised `.txt` captions prepared in [Curation](/curation). Run autotagging, position clauses, OCR or resize in Curation whenever needed before caching.
2. **No crop, no pad, 32-pixel stride**: `resolution` sets the target pixel-area budget (~`resolution^2`). The cache pass uses `calculate_dimensions(resolution^2, w/h)` to preserve native aspect ratio while aligning both sides to multiples of **32** (keeping token counts divisible by 4). Click **Preview sizes** inside the Image & Resolution section to inspect the offline dimension distribution chart and before/after table before running GPU jobs.
3. **Flat stem keys (no duplicate filenames)**: Cache files are written flat under `output/qwen21/cache/` as `{stem}.te.safetensors` and `{stem}.latent.safetensors`. If two subfolders contain the same filename stem, the page raises a coral alert and locks job submission until duplicates are renamed.

```text
output/qwen21/cache/
  bocchi_001.latent.safetensors   # packed (T, 64) latent
  bocchi_001.te.safetensors       # Qwen3-VL natural-length embeds + mask
```

### Common and advanced controls

- **Save crops (`save_crops`)**: Writes the resized images used to encode latents beside the cache so you can visually verify framing and sharpness.
- **Skip latents / Skip text / Overwrite cache**: After editing `.txt` captions, use the footer **Re-encode text cache** shortcut to refresh only `.te.safetensors` without mutating your saved checkbox state.
- **Advanced options**: Configure `te_blocks_to_swap` (defaults to free-VRAM auto sizing) and `model_dir`.

> [!WARNING]
> Qwen-Image-2.1 never pads prompts to a fixed length. Whenever `stale_text` is non-zero, `.txt` files on disk are newer than their `.te.safetensors` caches — run **Re-encode text cache** before starting training.

## 3. Training configuration, adapters and block swapping

Open [Training config](/qwen/train). The structure mirrors Anima and MOSS: the top method card selects the adapter (`lora`, `lokr`, `loha`), displays the output path and guide button, the fused tabbed card offers **Common / Advanced / Source**, and the sticky footer handles Save, Queue, Preprocess -> Train and Start Training.

![Qwen-Image-2.1 training configuration with adapter picker and hardware presets](/guide/12b-qwen-train.png)

| Field | Starting point | Purpose and tips |
| --- | --- | --- |
| `algo` | `lora` (or `lokr` / `loha`) | `lora` supports `kaiming` and `weight_svd` down-projection init; `lokr` exposes `factor` |
| `rank` / `alpha` | `16` / unset (`= rank`) | Rank `16` works well for single subjects; raise to `32` for broad styles |
| `epochs` | `8` | Full passes over cached items; pair with periodic checkpoints for epoch comparison |
| `blocks_to_swap` | Driven by `qwen_auto` preset | Offloads transformer blocks to host RAM to fit 12–16 GB cards cleanly |
| `compile_seq` | `bounded` or `dynamic` | Handles varying native image token counts and natural text lengths with `torch.compile` |

Use the top-bar **Hardware Preset** selector to pick built-in Qwen profiles or open **Manage hardware presets** to create custom Qwen profiles stored independently under the `qwen` key in `gui/user_presets.json`.

> [!TIP]
> Start with `qwen_auto` for one validation pass, checking peak VRAM and step timing in the bottom [Console](/queue). If host RAM approaches capacity, lower `blocks_to_swap` or test a smaller `resolution`.

## 4. A/B multiplier test generation and comparison

Once checkpoints are written, open [Test generation](/qwen/test). It uses the exact same layout as Anima and MOSS test views for LoRA path, prompt, resolution, steps, seed and output directory.

- **Prefer natural-language prompts**: Qwen-Image-2.1 responds best to descriptive prose sentences detailing subject, outfit, expression, lighting and environment rather than comma-only tag bags.
- **A/B multiplier sweeps (`multipliers`)**: Render multiple LoRA scales with the same prompt and seed (for example `0.0` base vs `1.0` trained adapter). The **Recent Qwen test outputs** gallery automatically reads `manifest.json` and pairs `x0` and `x1` side by side with lightbox zoom.

```text
An anime illustration of a character in a red jacket standing under soft morning light at a quiet train platform, clean linework, rich atmospheric depth.
```

## 5. Troubleshooting and CLI reference

| Symptom | What to check |
| --- | --- |
| Model missing warning at top of page | Verify `ANIMA_QWEN21_MODEL_DIR` or `models/qwen_image_2.1/model_index.json` exists on disk |
| Submit locked with duplicate-stem alert | Rename colliding filenames across subfolders (e.g. `a/01.png` and `b/01.png`) and click **Rescan** |
| Caption edits do not affect training | Check the stale-text count in the overview card and click **Re-encode text cache** |
| Long startup pause before step 1 | Cold-loading Qwen3-VL and compiling dynamic blocks can take several minutes; watch live logs instead of resubmitting |

All Qwen stages can also be queued from the CLI through `anima_daemon`:

```bash
make gui LINE=qwen
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/cache.py --src post_image_dataset/resized --out output/qwen21/cache --resolution 1024"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache --output output/qwen21/qwen21_lora.safetensors --epochs 8"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/generate.py --lora output/qwen21/qwen21_lora.safetensors"
```
