# KoHaKuFurnace · Complete Core Rulebook I · Anima LoRA

Start with a small set of images and one sample prompt. Once you can reproduce a sample from a saved checkpoint, expand the dataset.

## 1. Workbench and Lite Web Mode

[Open the workbench](/) and select **Anima** at the upper left (in the top bar on small screens). The **Anima | MOSS | Qwen** switch aligns the sidebar to the unified positive workflow (Curation, Preprocessing, Training config, [Test generation](/test), and line extensions). Choose a hardware preset, switch between Dark and Light, and select **Console** to open the bottom drawer and follow a job.

![Anima workbench in Dark with the model switch and workflow shortcuts](/guide/01-workbench.png)

> [!TIP]
> Lite Web Mode lets you edit the full configuration, validate TOML, preview buckets and inspect local models without PyTorch. You can finish those steps before setting up the GPU.

![Host and GPU readings above the readiness counts](/guide/01c-telemetry.png)

Read [Home](/) from left to right. GPU utilization measures work, VRAM measures occupancy. A full card at 0% can be waiting for CPU decoding or disk reads. Watch temperature and power during the largest batch. Compare host RAM and swap before adding offload. If swap grows each step, reduce the working set. Check free space on **both** the workspace and model volumes. A shared mount has only one free-space budget.

The readiness strip counts images, Anima latents, TE and PE files, MOSS / Qwen caches and installed assets. Use a zero count to locate a missing pass. Multiple resolutions can produce several latents per image. Matching counts alone cannot prove that captions are current.

![Manage hardware presets separately for each line](/guide/09-preset-manager.png)

In **Manage hardware presets**, pick the line and inspect the built-in values. Keep `default` for Anima at 16 GB or above. Try `low_vram` for checkpointing and Unsloth offload on smaller cards. For a custom profile choose a unique name, set the quick fields or add JSON overrides, save and select it in the top bar. Check the effective fields again after choosing a recipe.

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

Open a field explanation, drag the ExplainFloat title away from the value and compare the translated name with the TOML key. Esc or a route change dismisses it. Switch language in [Settings](/settings).

## 2. Check local models and disk space

[Open Models](/models). The free-space meter turns amber below **30 GB**. Reserve room for caches and checkpoints too. The offline Hugging Face probe checks for a local token. For gated weights such as SAM3, obtain access and run `hf auth login` on the server.

![Disk and token checks above the expanded Anima pack](/guide/02-models.png)

Filter by model line, then **All / Installed / Missing / Gated**. Expand a pack to select a single asset, or choose **Download missing only** for the pack. Review the file list in the confirmation dialog. Browsing the catalog never starts a download.

### ComfyUI · `models_root` · `asset_paths`

In [Models](/models), point the custom root at the directory that contains the catalog subfolders. For one existing ComfyUI weight, expand the pack and bind the **file** on its row, including its actual `.safetensors` name. Bind a **directory** for a folder asset. Refresh and compare the resolved location and size. A direct override takes precedence over the root. Clear the override to inherit the root again.

> [!WARNING]
> The optional CLI symlink maps `models/` to the custom root only. Check both endpoints before confirming. A real directory is protected. Leave it intact if there is a conflict. Individual bindings do not travel through the link.

| Asset | Dependency and purpose |
| --- | --- |
| DiT · `anima_dit` | Match depth to the adapter, 28 blocks for Base or 40 for Anima-2.9B. |
| Qwen3 0.6B · Tokenizer | Tokenize captions and cache text encoder (TE) features through `llm_adapter`. |
| QwenImage VAE | Encode pixels once and decode test latents. |
| PE-Core / PE-Spatial | Global CMMD validation features / spatial REPA features and grouping. |
| SAM3 Soft Prompt | Subject detection for position and multiview checks. SAM3 itself needs access approval. |

## 3. Curate images and captions

[Open Curation](/curation), choose the source folder and rescan. Search by filename or path. Switch between all images, captioned, uncaptioned, excluded and masked. **Exclude** keeps the original on disk. **Restore** brings it back into the selection.

![Native gallery and caption studio with a selected image and tag chips](/guide/03-curation-gallery.png)

Select an image and edit its Danbooru tag chips. The editor uses `parse_caption` to keep position clauses and quoted OCR text intact. Save the caption before changing stages. Check the mask overlay on fine edges such as hair.

### `num_repeats` · `N_concept`

```text
image_dataset/
  1_city/sky.png
  1_city/sky.txt
  4_pilot/helmet.webp
  4_pilot/helmet.txt
```

Keep `num_repeats = 1` for one subject. In the dataset blueprint, `repeat_by_folder_name` defaults to false. Enable it at dataset level to let `N_concept` override the subset count. With 80 city images and 20 pilot images, 1×80 + 4×20 gives 160 presentations per epoch. `0_unused` drops its images. Without the switch these are ordinary folder names. Review the loaded counts in the log.

Order Danbooru tags as metadata, character, series, artist and general features. Keep the trigger identical, describe variable clothing, then append natural language for interactions. Check each subject after autotagging. `parse_caption` keeps the position clause and quoted text intact, including commas.

```text
safe, 2girls, kitepilot, skyport, red jacket. On the left, kitepilot, blue eyes. English text reads as "Go, now".
```

### Choose a stage

The native `anime_tools` panel offers 11 stages. Run the ones you need and preview changes where a dry run is available.

| Stages | Action and review |
| --- | --- |
| 1 · `resize` | Preview crops before generating the working copies. |
| 2 · `autotag` | Fill missing captions. Check names before replacing any manual tags. |
| 3 · `position` | Check left and right when subjects overlap. |
| 4 · `correct` | Review corrections and protect intentional spellings. |
| 5 · `drop_groups` | Remove unwanted categories. Protect triggers in `keep_tags`. |
| 6 · `audit` | Check if several views show the same character. |
| 7 · `ocr` | Compare quotations with visible lettering. |
| 8 · `groups` / `build_groups` | Review near duplicates before excluding them. |
| 9 · `masks_sam` | Inspect SAM3 outlines at hair and fingers. |
| 10 · `masks_merge` / `merge_masks` | Combine layers and check foreground polarity. |
| 11 · `export` | Publish sidecars. Back up master captions before writing them back. |

![Stage selector and options for an anime_tools job](/guide/03b-curation-stages.png)

Choose **Export Workspace** after the final edit. **Open External Panel** is an optional shortcut to the separate tools.

## 4. Preview free-fit buckets and preprocess

[Open Preprocess](/preprocess). Select one or more `target_res` tiers from `512 / 768 / 896 / 1024 / 1280 / 1536`. Free-fit keeps the native aspect ratio close to the original. Pick one of nine crop anchors to protect the subject, then preview the bucket distribution. Check very wide and tall images first.

```diagram
anima-pipeline
```

Enable `caption_autotag` for missing captions, `caption_position_clauses` for spatial descriptions and `caption_ocr` for visible text. These passes use the GPU. Save, run and check the Console for skipped stages.

![Resolution tiers, crop controls and GPU caption switches](/guide/04-preprocess.png)

Use `--skip` only for passes whose outputs are current. After removing a tier, run `--reconcile` to list stale files. Review the paths before enabling `--delete`. A check alone leaves files in place.

```bash
make preprocess ARGS="--skip ocr"
make preprocess ARGS="--reconcile"
```

Check one basename end to end. For `sky.png`, inspect `post_image_dataset/resized/sky.txt` and the files below in `post_image_dataset/lora/`. A new caption needs a TE pass. A new crop also needs a new latent and any aligned masks or PE features. Back up hand-edited captions before rebuilding them.

```text
sky_1024x1024_anima.npz
sky_anima_te.safetensors
sky_anima_pe.safetensors  (REPA)
```

### Free-fit · `torch.compile`

| `target_res` | Token anchors | Free-fit | `--compile_seq_bands` |
| --- | --- | --- | --- |
| 512 | 1008, 1024 | 983–1050 | 1 |
| 768 | 2160 | 2106–2214 | 1 |
| 896 | 3000, 3024 | 2925–3100 | 1 |
| 1024 | 4032, 4200 | 4032–4200 | 1 |
| 1280 | 6300 | 6142–6457 | 1 |
| 1536 | 8640 | 8424–8856 | 1 |

A 16 × 16 patch counts as one token. Free-fit chooses the closest area on a log scale and allows intermediate counts in the band. With `torch_compile`, training enables `compile_dynamic_seq` and budgets from actual cached shapes plus sample resolutions. Choose tiers during preprocessing. Set crop margins in percent clockwise from top, e.g. `2,0,2,0`. The 3 × 3 anchor keeps the chosen side during alignment. Check faces and subtitles.

The last column counts specializations per populated band with `--compile_seq_bands`. Without that option the dynamic range spans all populated counts, including validation, sampling and σ-demote routes. A new sample shape outside the compiled range may be skipped mid-run.

### Masked Loss · CJK Vocab Pack

After resize, run `make mask` with approved SAM3 or export aligned PNGs to `post_image_dataset/masks/`. Keep the subject white (255), paint balloons or unwanted backgrounds black (0), then enable `masked_loss`. Missing masks train the entire image. Redraw masks after changing crops. For a lettering run leave the lettering visible to the loss.

> [!NOTE]
> `vocab_pack` extends the T5 embedding table for Japanese, Korean and Chinese spans. Pair its JSON and weights. Keep the same pack during TE caching, training and inference. Pack changes bypass caption timestamps. Force the TE pass in chapter 9.

## 5. Configure training

[Open Train](/train). Standard Anima training applies `base.toml → presets.toml → methods/<method>.toml → CLI` in order. The method overrides the preset. Check the effective batch size and block swapping after changing methods.

![Adapter, training recipe and corresponding TOML keys](/guide/05-train.png)

### Save and check the run

Choose an **Adapter** and **Training recipe**. Set rank, alpha, output name, learning rate and epochs under **Basic**. **Advanced** groups the remaining fields into collapsible sections. Search both levels by keyword or enter a complete key to find its field. Value-origin badges stay visible on fields; **Show hints** toggles parameter description text. Save form edits before opening **Source** to edit TOML. Enter one sample prompt per row. Commas stay inside the prompt.

```toml
sample_prompts = ["a red kite, blue sky", "a red kite, sunset"]
```

Save and run the preflight check. If caches are incomplete, choose **Preprocess → Train**. For a resumable run, check the output directory before choosing to start fresh.

### Parameter dictionary · LoRA baseline

`base.toml → presets.toml / user_presets.json → gui-methods/<variant>.toml → CLI`

| Key | Value or example | Effect and trade-off |
| --- | --- | --- |
| `network_dim` | 32 | Rank. Increase only if several poses lack detail. More rank costs optimizer memory. |
| `network_alpha` | 128 | Ordinary scale = alpha / rank = 4. Retune LR when changing it. |
| `down_init` | `weight_svd` | Start down projections on base singular vectors. Keep initialization fixed for A/B tests. |
| `learning_rate` | 5e-5 | Reduce if new poses collapse early. |
| `lr_scheduler` | `constant_with_warmup` | Scheduler warms up then holds LR. Compare runs after warmup. |
| `optimizer_type` | AdamW | Anima optimizer key. Keep optimizer state when resuming. |
| `max_train_epochs` | 8 | Passes through repeated examples. Compare earlier saves for leakage. |
| `gradient_accumulation_steps` | 2 | Batch 1 × 2 on one GPU gives two examples per update. |
| `max_grad_norm` / `clip_mode` | `median` | Fixed norm cap applies in fixed clipping. This recipe uses twice the recent median per sigma band, per microbatch. |
| `blocks_to_swap` | 0 | Move frozen blocks to RAM. Watch PCIe throughput and host memory. |
| `gradient_checkpointing` | true | Recompute activations to reduce peak VRAM. |
| `unsloth_offload_checkpointing` | true | Offload checkpoints to host RAM with checkpointing enabled. |
| `int8` | off / fwd / full / stream | Quantize frozen linear work. Compare speed at the same batch. |
| `stream` | fp32 / bf16 | Residual precision affects seeded renders. Match inference. |
| `channel_scaling_alpha` | 0.5 | Balances input channels at initialization. Zero disables channel scaling. |
| `torch_compile` | true | Compile blocks after loading the adapter. Allow for warmup. |
| `caption_dropout_rate` | 0.1 | Use an empty prompt on a fraction of examples for CFG. |
| `use_shuffled_caption_variants` | true | Vary tag order using cached variants. |
| `masked_loss` | false | Enable after checking mask alignment. |
| `sigma_lowres` | false | Needs sibling latents from VAE with `sigma_demote`. |

Every two epochs `save_every_n_epochs` writes an adapter for comparison. `checkpointing_epochs` refreshes one recovery state with optimizer, Scheduler and random state. Resume the same output after an interruption and confirm the resumed step in the log. For a new rank or dataset choose a new name. Keep the old state until the new run is verified.

## 6. Recipe matrix · Deployment and memory

### Choose a method

| Group | When to use it |
| --- | --- |
| LoRA Family | Start with `LoRA` and the Standard recipe. Choose `T-LoRA` for timestep control. For `HydraLoRA`, pick Global routing or Per-layer MoE on the right. `REPA + AdaLN` requires PE features and `σ-demote` needs lower-resolution latents for the same images. |
| [Turbo & Soup](/experimental) | `Turbo 4-step` uses DP-DMD distillation. `Seed Soup` combines runs from different seeds. |
| [EasyControl](/easycontrol) | Choose general `EasyControl` or a task matching your staged pairs. |
| Custom Variants | Clone a recipe and give the copy a unique ID. For LoKr or LoHa, use [MOSS-Image · Training config](/moss/train). |

### T-LoRA / HydraLoRA / REPA / σ-demote

| Recipe | Use and cost | ComfyUI |
| --- | --- | --- |
| LoRA | Small baseline, no dynamic routing. | LoraLoader |
| T-LoRA | Mask rank by timestep. Similar memory, compare static export with native sampling. | LoraLoader / Bake |
| HydraLoRA · Global | One routing decision across layers. Multiple expert heads cost more state. | Anima Adapter Loader |
| HydraLoRA · Per-Layer MoE | Fine-grained layer routing. More routers and activation overhead. | Anima Adapter Loader |
| LoRA · REPA + AdaLN | Align representations to PE-Spatial and adapt normalization modulation. Extra feature cache and loss work. | LoRA · check AdaLN keys |
| LoRA · σ-demote | Use smaller siblings at selected noise levels. Saves work there, needs extra disk and still reaches full resolution. | LoraLoader |

### DP-DMD Turbo · 4-step

In [Turbo & Soup](/experimental) choose Turbo to distill a guided CFG 4 teacher into a four-step student. Start with a narrow prompt set. Check the anchor settings, student rank and iterations, then watch sample quality on unseen prompts. The separate loop uses its own sectioned configuration. Load the saved student as a LoRA with `--infer_steps 4 --cfg 1.0`. Applying strong guidance again can distort the comparison.

```bash
make turbo
make test TURBO=1
```

### ΔW Soup · Seed Soup

![Seed Soup stages and the target for this run](/guide/10-experimental-soup.png)

In [Turbo & Soup](/experimental) open ΔW Soup. Set the required `path_pattern` to a matching subset such as `kite/*`. Give the run a name and leave `ft_args` empty for the baseline. Check that the pattern selects the intended images before committing to several runs.

1. `uncond_init` · An optional empty-caption warm start. The shipped `no_uncond = true` skips it. Keep this setting for nonzero `svd_slice`.
2. `num_soup = 3` · Train ordinary LoRAs with different seeds on the same scope and base. Budget time for all three runs.
3. `ΔW` · Average effective weight updates, then truncate with SVD to recover a compact adapter. Prefer this when seeds vary widely. Check that rare details survive averaging.

### EasyControl · Condition and target pairs

![EasyControl colorization task and training fields](/guide/05b-train-easycontrol.png)

Choose general [EasyControl](/easycontrol) for your own aligned pairs. The condition stream joins self-attention through per-block adapters and a `b_cond` gate. For a named task, stage first, inspect the direction, then encode the condition along with target VAE and TE. Match stems or use the task manifest. A swapped pair teaches the reverse edit.

| `TASK` | Condition → target |
| --- | --- |
| `colorize` | Monochrome page → color original, matching color tags |
| `inpaint` | Masked copy → intact image at identical framing |
| `near_twins` | Same-artist near duplicate → aligned variant |
| `phash_edit` | Perceptual hash match → edited version with instruction |
| `region` | SAM3 painted region → subject with positioned caption |
| `sanitize` | Lettered image → corresponding clean variant |
| `subject` | Subject reference → another depiction of that subject |
| `subject_edit` | Subject reference → edited target, verify the requested change |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize
make easycontrol EASYADAPTER=colorize
```

## 7. Follow the queue and live curves

[Open the queue](/queue) and select the job ID. `anima_daemon` keeps working after you close the tab. Use **Pause** for a short break or **Pause & free VRAM** when another job needs the GPU. Resume from the same row when ready.

![Daemon queue with job state and controls](/guide/07-queue.png)

Follow live SSE logs in Console. Compare loss and learning rate (LR) at the same step since the curves have separate scales. [Launch TensorBoard](/tensorboard) to compare runs.

In TensorBoard choose the log directory and start the service. Open the run in a new tab, align scalar plots by step and check whether a loss change coincides with a learning-rate change. Stop the viewer when done. The training job has its own controls.

```diagram
queue-pipeline
```

![New queue pipeline with a scheduled start and separate output](/guide/07b-queue-pipeline.png)

Open **New queue pipeline**. For each run choose the line, recipe and preset, narrow the source and assign a fresh output. Enable `chain_preprocess` for Anima or `chain_cache` for MOSS. Review `config_snapshot` before leaving. Later form edits leave the submitted settings intact. Images and caches on disk can still change, so keep each run’s inputs stable.

Anima submits the frozen `chain_train` child only after preprocessing succeeds. Follow `chained_job_id` to its logs. MOSS queues Cache, any needed teacher pass and Train as separate ordered commands. Inspect each ID. If Cache fails, hold the queue and check downstream jobs before retrying.

> [!NOTE]
> `not_before` accepts `HH:MM` or `YYYY-MM-DD HH:MM`. At the next local 23:30 a scheduled job joins the **tail** of the FIFO. Earlier work may delay it. Queue pause holds new starts. A normal job pause retains VRAM. Use release on a supported `train.py` job and wait for the trainer to acknowledge it.

![Console samples filtered by job and compact hardware meters](/guide/11-console-samples-hw.png)

Select the job in [Queue](/queue). In Console compare Loss and LR at the same step. Open Samples for that job, check the folder and compare one prompt across epochs. An empty result can mean there is no matching folder yet. Check the sampling interval and log before changing the selection. Watch VRAM during sampling too.

## 8. Bake, merge or extract weights

[Open Merge](/merge). Choose a new output path and keep the original weights.

- **Bake to DiT** — select a compatible base and adapter, then inspect compatibility. `--allow-partial` can omit unsupported parts. Use it only if you understand the omissions.
- **Merge LoRAs** — add each file and multiplier, then choose a sum or weighted average.
- **Extract ΔW LoRA** — select the original and fine-tuned checkpoints. Analyze their difference before choosing the SVD rank and writing the adapter.

![Merge tools for baking, weighted combinations and checkpoint differences](/guide/08-merge.png)

### Pixel Head · Controlled comparisons

```bash
make test NOLORA=1
make test
make test SPECTRUM=1
make test TURBO=1 PIXEL=1
make gen SPECTRUM=1
make merge ADAPTER_DIR=output/ckpt MULTIPLIER=0.8
```

Record seed, sampler, dimensions, shift and stream. Try Euler at shift 3 with 20–50 steps or the four-step Turbo. `PIXEL=1` replaces VAE decode. Select a file with `PIXEL_HEAD`. Base ×1 keeps size, v2 tracks the VAE more closely, Sharp emphasizes edges and RGBA previews transparency. The ×2 head doubles both dimensions, quadrupling output pixels.

### ComfyUI · UNETLoader / LoraLoader

Load the matching DiT with UNETLoader, text weights with CLIPLoader and the matching VAE. Copy classic LoRA or T-LoRA weights to `ComfyUI/models/loras/` and select them in LoraLoader. A baked DiT goes through UNETLoader alone. Avoid applying the same LoRA twice. Keep HydraLoRA’s `_moe` companion with the weights and use the **Anima Adapter Loader** custom node to preserve routing. Compare with `make test HYDRA=1`.

## 9. Troubleshooting and VRAM · OOM

| VRAM | Starting point |
| --- | --- |
| 8 GB | `low_vram`, batch 1, 512 tier and checkpoint offload |
| 12 GB | Batch 1 at 768 with gradient checkpointing |
| 16 GB | Try 896 or 1024, then check peak usage |
| 24 GB+ | Start at 1024 and raise batch size or resolution one at a time |

> [!WARNING]
> Black samples can mean the text encoder (TE) output was trimmed. Anima needs padding to maximum length in training and inference. Check both paths before rebuilding the cache.

Changing or disabling the CJK vocabulary pack can leave caption timestamps unchanged. Force a fresh TE pass with the same pack used for inference.

```bash
make preprocess-te ARGS="--only te"
```

If `anime_tools` reports a stale export, save pending captions, regenerate outdated variants and export the workspace again before preprocessing.

| Symptom | Recovery order |
| --- | --- |
| OOM | Close other renders → batch 1 → checkpoint → offload or swap → smaller tier and rebuild. Check the sampling size separately. |
| Black / CJK | Restore maximum padding and pack, rebuild TE, retest base alone. |
| `torch.compile` | Repeated compilation after warmup → check dynamic sequence, sample sizes and stale tiers. |
| HF 401 / 403 | Check server token and gated access for the same account. Retry only missing assets. |
| Export | Save → export → refresh resized captions → rebuild TE. |
| Disk < 30 GB | Check mounts, archive old samples and preserve recovery state before retrying. |
