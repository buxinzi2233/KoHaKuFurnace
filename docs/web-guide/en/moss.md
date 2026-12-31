# KoHaKuFurnace · Complete Core Rulebook II · MOSS-Image

## 1. Switch to MOSS

Select **MOSS** at the upper left. For captioned images, follow the sidebar from [Preprocessing](/moss/preprocess) to [Training config](/moss/train) and then [Test generation](/moss/test). For paired references and targets, open [Image to image (i2i)](/moss/i2i) and choose a task.

![MOSS workbench and sidebar navigation](/guide/01b-workbench-moss.png)

In this 5B single-stream DiT, text and image tokens pass through 42 blocks together. The frozen Qwen3.5-9B encoder supplies text. The FLUX.2 VAE maps pixels to latents and back. Flow Matching trains a velocity prediction along the path between noise and image. At generation time the Scheduler determines the sequence of noise levels. This separation explains why text encoding may fit even when the largest training sample does not.

## 2. Choose the model files

[Open Models](/models) and filter for MOSS. The `moss-base` pack includes the 5B single-stream DiT with 42 blocks, Qwen3.5-9B text encoder (TE), FLUX.2 VAE and tokenizer. Check the quantized files separately before using the default plan.

![Base components with individual path controls](/guide/02b-models-moss.png)

| Pack | GB ≈ | Contents and dependencies |
| --- | --- | --- |
| `moss-base` | 27 | Base DiT, TE, VAE, Tokenizer, Scheduler, index |
| `moss-sft` | 10.2 | Alternate DiT. Reuses Base TE, Tokenizer and VAE. |
| `moss-dit-int8` | 5 | GPTQ · Base · 252 linear layers |
| `moss-te-int8` | 9.2 | Qwen3.5-9B · W8A8 |
| `moss-te-fp8` | 9.2 | Qwen3.5-9B · float8 → bf16 GEMM |

```bash
make download-model ARGS=moss-base
make download-model ARGS=moss-dit-int8
make download-model ARGS=moss-te-int8
make download-model ARGS=danbooru_tags
```

### `text_encoder` · VRAM / L2

Project measurements on a 16 GB card put the int8 TE at 6.5 GiB peak versus 13.0 GiB for bf16. The fp8 file uses bf16 multiplies and took about 1.7 times as long as int8 to encode. Both quantized encoders differed from bf16 by roughly 4–5% relative L2 on captions and 10% on long JSON or vision inputs. This measures embedding distance. Compare images separately at fixed seed.

> [!NOTE]
> File size alone cannot predict peak VRAM. Encoding and training load different components. Changing `text_encoder` requires a fresh text cache.

### ComfyUI · `models_root` · `asset_paths`

In [Models](/models), point the custom root at the directory that contains the catalog subfolders. For one existing ComfyUI weight, expand the pack and bind the **file** on its row, including its actual `.safetensors` name. Bind a **directory** for a folder asset. Refresh and compare the resolved location and size. A direct override takes precedence over the root. Clear the override to inherit the root again.

> [!WARNING]
> The optional CLI symlink maps `models/` to the custom root only. Check both endpoints before confirming. A real directory is protected. Leave it intact if there is a conflict. Individual bindings do not travel through the link.

Set `model_dir` to the parent of `MOSS-Image-Base/` and `MOSS-Image-SFT/`. Preprocessing and test generation load the quantized TE from the catalog. These requests have no `te_file` override. Keep the catalog layout under the linked root. A single-file binding alone may leave the loader looking in the default directory.

## 3. Training config, recipes and hardware presets

![Adapter and training recipe in the dark theme](/guide/06b-moss-dark.png)

In [Training config](/moss/train), choose LoRA, LoKr or LoHa under **Adapter** on the left. Choose Standard, Selective or Self-distill under **Training recipe** on the right. Changing or resetting a recipe keeps the adapter but may reset rank and learning rate. A compatibility notice links to the affected field.

Under **Basic**, check the network, paths, training, sampling and memory sections in the same order as Anima. Value-origin badges stay visible by default; **Show hints** toggles parameter description text. Expand groups under **Advanced**, or search both levels by key, such as `blocks_to_swap`. After editing JSON under **Source**, choose **Apply JSON** before saving.

The sticky footer lets you save or **Add to queue**. Choose **Preprocess → Train** for new data or **Start Training** when the cache is current.

![MOSS training settings and field keys in the light theme](/guide/06-moss-light.png)

| Hardware preset | `text_encoder` | Train · `int8` / `stream` | `blocks_to_swap` | `grad_checkpointing` |
| --- | --- | --- | --- | --- |
| Default int8 · 12–16 GB | int8 | stream / fp32 | 0 | true |
| Low VRAM int8 + swap · 8–10 GB | int8 | stream / fp32 | 20 | true |
| Full bf16 · 24 GB+ | bf16 | off / bf16 | 0 | false |

Choose int8 or bf16 in the top-bar **Hardware Preset** selector. Check the training values under **VRAM and engine**. An int8 preset automatically sets `int8 = "on"` and `blocks_to_swap = 0` for test generation. Use bf16 for both training and testing LoHa. You can also create a custom MOSS preset in the top bar. The low-VRAM preset sets `act_offload_blocks = 16`, which training ignores while gradient checkpointing is enabled.

## 4. Cache and train · LoRA / LoKr / LoHa

### Cache the pairs

In [Preprocessing](/moss/preprocess), set the source and a dedicated output folder. Files share a flat cache keyed by filename stem. Give images unique stems even across subfolders. With tag captions mapped to layout JSON, check the subject positions in a sample before a large run.

Save changes to `src` or `out` to refresh **Dataset & Cache Overview**. Compare source and captioned image counts, then check cached latents, current and outdated text caches, and duplicate filenames. The cards below group resolution, caption format and teacher feature controls. Click **Preview sizes** inside Image & Resolution to inspect the 16-pixel-aligned size distribution offline, and use **Re-encode text cache** in the footer after caption-only edits. For autotagging, OCR or cropping, run those shared stages in [Curation](/curation) first. See Self-distill below for teacher embeddings.

Encode each prompt at its true length without padding. The VAE cache holds packed 4D latents `(B, 128, H/16, W/16)`. Keep the encoder, caption format and `prompt_tail` consistent across cache, training and generation.

```toml
src = "post_image_dataset/resized/kite"
out = "post_image_dataset/moss/kite"
resolution = 1024
caption_format = "layout_json"
text_encoder = "int8"
prompt_tail = "sure"
```

`resolution` caps area at about 1024² without enlarging small images. An aligned 768 × 1024 image contributes 48 × 64 = 3072 image tokens before text. Inspect `.moss_latent.safetensors` and `.moss_te.safetensors` in the same directory. Do not pad Qwen prompts. Padding changes the effective image position. The batched DiT masks padded keys internally.

After a cache pass, look for a matching stem and a dimension suffix on the latent. The scan can report current text when only the format changed. The actual cache pass checks the encoding settings. Use a fresh folder for a new experiment. Writes through a symlink can modify an earlier cache.

```text
post_image_dataset/moss/kite/
  sky_768x1024.moss_latent.safetensors
  sky.moss_te.safetensors
  sky.moss_vis.safetensors  (Self-distill)
```

### Layout-JSON · `plain_caption_rate`

Use the Danbooru CSV for `layout_json`. Metadata, names and artists get separate fields. Position clauses become subjects and OCR quotes become text entries. Enter the original tags at Test and set `prompt_format` to match. With `plain_caption_rate = 0.2` roughly one step in five can use the plain caption on eligible caches. For pure prose choose `text` on both ends. Run Cache again after changing text, encoder or `prompt_tail`. Generation’s `auto` follows the adapter stamp.

### Choose a training recipe · Selective / Self-distill

| Recipe | Training behavior |
| --- | --- |
| LoRA | 8 epochs, 32 rank, 128 alpha, Muon at `5e-5` with 5% warmup. Use as the control. |
| Selective · 16 | Style on blocks 21–41, 126 of 252 linears. `sigma_mu = -2.0` favors high noise. `up_init = "grad"` sketches shared gradient directions over 160 examples before step one. Down starts at zero. |
| Self-distill · 16 | Keep Flow Matching on every step. At σ ≥ 0.95 add teacher guidance only if Base with the image and caption has lower flow error. `distill_gate = true`, LR `1e-4`. |

> [!TIP]
> For Self-distill, Train queues a teacher cache if `.moss_vis.safetensors` is missing or older than the TE file at submission. After changing captions finish Cache first, then submit Train so the probe sees the new files. Verify the teacher ID in [Queue](/queue).

### LoRA / LoKr / LoHa · `algo`

In [Training config](/moss/train), open **Adapter** to select `lora` or a LyCORIS adapter (`lokr` or `loha`). LoKr and LoHa use AdamW. For LoHa, select a bf16 hardware preset and verify `int8 = "off"` under **VRAM and engine**.

| `algo` | Parameter choices and limits |
| --- | --- |
| `lora` | `alpha / rank = 4`. Muon or AdamW. `down_init` chooses random Kaiming or base singular vectors. Fix the optimizer while testing initialization. |
| `lokr` | Kronecker product, AdamW. `factor` controls the split. At `factor = 8` and `rank = 100000` the large factor is dense and scaling is 1. int8 is supported. |
| `loha` | Hadamard product of two low-rank updates. Use AdamW and bf16 DiT. Try rank 16. Check for palette and costume leakage early. |

```toml
cache = "post_image_dataset/moss/kite"
output = "output/ckpt_moss/kite.safetensors"
algo = "lora"
rank = 32
alpha = 128
optimizer = "muon"
lr = 5e-5
warmup_ratio = 0.05
epochs = 8
grad_accum = 1
save_every_epochs = 2
sample_every_epochs = 2
sample_prompts = "kitepilot, red jacket, cloudy sky"
```

With 30 images, eight epochs and one image per step expect 240 examples before any step cap. `max_steps = 0` leaves epochs in control. `grad_accum` groups samples per update. `ema_window = 0.1` averages adapter weights over a fraction of updates. Zero save interval keeps only the final save. Sampling needs prompts and a positive interval.

## 5. Test, accelerators and i2i

### Compare test samples

In [Test generation](/moss/test), set `lora` to the saved adapter, enter the prompt, seed and sampling settings, then select **Start test generation**. When the job finishes, refresh **Recent MOSS Test Runs**. Select a thumbnail to enlarge it and compare with a baseline using the same prompt and seed.

```toml
model = "base"
lora = "output/ckpt_moss/kite.safetensors"
lora_multiplier = 1.0
prompt_format = "layout_json"
prompt_tail = "auto"
text_encoder = "int8"
int8 = "on"
blocks_to_swap = 0
width = 1024
height = 1024
sampler = "er_sde"
steps = 50
cfg = 3.0
shift = 5.0
uncond_skip = "22"
```

Compare multiplier 0 with 1 at the same seed. Keep compile, sampler and prompt constant. CFG 3 uses two passes with block 22 skipped in the unconditional pass. CFG 1 omits that pass. Try Euler separately to check prompt details. Record the output folder under `output/tests/` so a later gallery refresh cannot confuse runs.

### Spectrum / DAVE / CNS

| Control | One-variable experiment |
| --- | --- |
| Spectrum | Predict model outputs between full evaluations. Compare off with `spectrum_flex_window = 0.5`. On the project’s 50-step test this was about 2.6× faster with 0.85 GiB extra. Try 0.25 for details. |
| DAVE | `dave = "auto"` attenuates channel means to vary composition. Start with `dave_strength = 0.3` and `dave_tau = 0.10`. Compare several seeds and inspect hands. |
| CNS | ER-SDE only. `cns = "auto"` shapes injected noise with calibrated gamma for the closest CFG. Start at `cns_strength = 1.0`. |

### ComfyUI · MOSS Toolkit

Load MOSS with its matching Qwen3.5 and VAE. Apply the adapter with the LoRA loader. For Layout-JSON put **MOSS Caption Helper** with `task = layout` before text encoding. Match the precision and sampling settings in **KSampler (Spectrum for MOSS)**.

### i2i · `pairs.jsonl`

[Image to image (i2i)](/moss/i2i) uses paired images like Anima’s [EasyControl](/easycontrol). Choose a task and open **Prepare & cache**. Staging uses the definitions in `i2i_tasks/` to write pairs under `post_image_dataset/i2i/`. Inspect a reference and its target before caching. Continue with **Training config** and **Test generation** on this same i2i page.

Keep the original reference open beside the output gallery for a side-by-side check. For colorization, follow one outline across both images and check whether the model changed the shape as well as the color.

| `TASK` | Pair inspection |
| --- | --- |
| Colorization · `colorize` | Monochrome page → color image. Inspect vision and OCR captions. |
| Text removal · `sanitize` | Lettered → clean near twin. Reject pose changes. |
| Swap Text · `swap_text` | Aligned editions. Check replacement boxes and target OCR. |
| Character Ref · `character_ref` | Check identity across different scenes. Keep holdouts separate. |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize MODEL=moss
```

Where a manifest is used, check `stem`, `cond`, `target` and `caption` relative to it. Colorize reads its staged tree directly. Look for `.moss_ref.safetensors` alongside target latents. Reference tokens increase memory. The i2i int8 Train plan uses swap 36, budget 0.07 and `int8_save = false`. Recheck the selected task’s plan.

## 6. Keep Anima and MOSS separate

```diagram
moss-vs-anima
```

| Property | Anima | MOSS-Image |
| --- | --- | --- |
| TE padding | Pad to maximum length | Never pad |
| Latents | 5D inside DiT, `T=1` | Packed 4D, 128 channels |
| Resolution | Free-fit tiers, 16 px grid | Native aspect, both sides multiples of 16 |
| Configuration | Base, preset, method, CLI | Request defaults, flat TOML, CLI |
| Adapters | LoRA, T-LoRA, HydraLoRA, EasyControl | LoRA, LoKr, LoHa |
| Weights | Anima base of matching depth | Matching MOSS base |
| DiT | 28 / 40 | 42 |
| TE | Qwen3 0.6B | Qwen3.5-9B |
| VAE | QwenImage | FLUX.2 |
| Cache | `post_image_dataset/lora/` | `post_image_dataset/moss/` |
| t2i LoRA | `output/ckpt/` | `output/ckpt_moss/` |
| Loss | `masked_loss` | Flow Matching / Self-distill |

> [!WARNING]
> LoRA weights are not interchangeable. You can reuse the staged image pairs, but build fresh caches and train a separate adapter for each model line.

### CLI · Memory planning

The following project measurements use the compiled CLI int8 plan on a 16 GB RTX 5070 Ti at 1024². The first row uses 30 swapped blocks, fp32 stream and about 4.4 GiB of pinned host memory. `activation_memory_budget` trades saved activations for recomputation. Below 0.1, attention may be recomputed too. Leave room for longer prompts and samples. The top-bar preset uses different checkpoint settings.

| `activation_memory_budget` | Peak VRAM | s/step ≈ |
| --- | --- | --- |
| 0.4 | 13 GB | 1.10 |
| 0.1 | 10.78 GB | 1.07 |
| 0.05 | 9.98 GB | 1.16 |

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite_cli.safetensors"
```

For flat TOML apply request defaults, then each `--config` in order, then explicit CLI flags. Check available keys with `.venv/bin/python scripts/moss/train.py --help`.

### OOM · Find the failing stage

| Stage | Recovery |
| --- | --- |
| TE · bf16 | Switch Cache and Test to int8 together. Rebuild TE before training. |
| DiT · 16 GB | Check largest sample. Try swap 36, then budget 0.1 on compiled non-checkpointed plans. With compile off use gradient checkpointing. |
| 8–10 GB | Use the low preset. Reduce area and recache. A 1024² compiled run at budget 0.05 still peaked near 10 GB in project tests. |
| LoHa | Disable DiT int8 at Train and Test. Leave more headroom for dense updates. |
| Test | Weak trigger → check spelling, `text_encoder`, `prompt_tail` and format. Repeated clothes → try an earlier epoch or lower multiplier. |
