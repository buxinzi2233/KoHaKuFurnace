# KoHaKuFurnace · Quick-Start Guide · Your first LoRA

> [!NOTE]
> Allow ten minutes to **submit** one run with weights and images ready. Downloads, encoding, compilation and training take additional time. Pick one route below and finish with a saved job ID and a comparison prompt.

## 1. Choose a line in 60 seconds

| Decision | Anima | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| Input | Danbooru + `.txt` | Layout-JSON / `text` | Natural-language `.txt` |
| First experiment | Character, tag control, masked comics | Style transfer, subject layout, paired edits | Rich prose fidelity and A/B multiplier sweeps |
| VRAM | 8–12 GB · `low_vram` | 12–16 GB · int8 | 12–24 GB · `qwen_auto` block swap |
| Adapters | LoRA / T-LoRA / HydraLoRA / EasyControl | LoRA / LoKr / LoHa | LoRA / LoKr / LoHa |
| Destination | ComfyUI · Anima DiT | ComfyUI · MOSS-Image | Diffusers / ComfyUI · Qwen-Image-2.1 |

Start with the base you will use to generate. All three lines share the same Kohaku Gems positive workflow (Workbench -> Curation -> Preprocessing -> Training config -> Test generation) and can share captioned images from [Curation](/curation), while each builds its own cache and LoRA. For paired inputs see [EasyControl](/easycontrol) or [MOSS i2i](/moss/i2i).

## 2. Five-minute workspace and weight check

> [!TIP]
> Lite Web Mode lets you edit the full configuration, validate TOML, preview buckets and inspect local models without PyTorch. You can finish those steps before setting up the GPU.

For a first build, install Python 3.13, uv, Node.js and pnpm. Run the commands below from the repository root. `make sync` preserves the selected PyTorch stack.

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
make gui
```

Open `http://127.0.0.1:7865/` and select a model line below **KoHaKuFurnace** at the top left. On narrow screens, open the main menu first. For later starts, run `make gui`. Reinstall frontend dependencies and rebuild after UI updates. Check the GPU and daemon before submitting a job.

![Anima workbench in Dark with the model switch and workflow shortcuts](/guide/01-workbench.png)

![Host and GPU readings above the readiness counts](/guide/01c-telemetry.png)

Read [Home](/) from left to right. GPU utilization measures work, VRAM measures occupancy. A full card at 0% can be waiting for CPU decoding or disk reads. Watch temperature and power during the largest batch. Compare host RAM and swap before adding offload. If swap grows each step, reduce the working set. Check free space on **both** the workspace and model volumes. A shared mount has only one free-space budget.

The readiness strip counts images, Anima latents, TE and PE files, MOSS caches and installed assets. Use a zero count to locate a missing pass. Multiple resolutions can produce several latents per image. Matching counts alone cannot prove that captions are current.

![Disk and token checks above the expanded Anima pack](/guide/02-models.png)

### ComfyUI · `models_root` · `asset_paths`

In [Models](/models), point the custom root at the directory that contains the catalog subfolders. For one existing ComfyUI weight, expand the pack and bind the **file** on its row, including its actual `.safetensors` name. Bind a **directory** for a folder asset. Refresh and compare the resolved location and size. A direct override takes precedence over the root. Clear the override to inherit the root again.

> [!WARNING]
> The optional CLI symlink maps `models/` to the custom root only. Check both endpoints before confirming. A real directory is protected. Leave it intact if there is a conflict. Individual bindings do not travel through the link.

For Anima check the DiT, Qwen3 0.6B, VAE and vocabulary pack. For MOSS check Base and both int8 files. Select only missing items and confirm the list. Gated downloads need account approval and `hf auth login` on the host.

![Manage hardware presets separately for each line](/guide/09-preset-manager.png)

In **Manage hardware presets**, pick the line and inspect the built-in values. Keep `default` for Anima at 16 GB or above. Try `low_vram` for checkpointing and Unsloth offload on smaller cards. For a custom profile choose a unique name, set the quick fields or add JSON overrides, save and select it in the top bar. Check the effective fields again after choosing a recipe.

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

## 3. Anima in ten minutes · From images to Queue

1. Put 15–40 distinct images in `image_dataset/` with matching captions. Mix close-ups and full bodies. Reserve one unfamiliar scene as a prompt to test generalization.
2. In [Curation](/curation) rescan, exclude duplicates and tag missing files. Correct the trigger spelling, save, then **Export Workspace**. If stale, repeat export after the last edit.
3. In [Preprocess](/preprocess) start with one tier. Preview the widest crop. Disable OCR for text-free images. Save and run preprocessing. Check that both VAE and TE passes finish.
4. In [Train](/train) select LoRA. Name the output `kite_a`, keep rank 32 and enter the two sample rows below. Save and run preflight. Start Train with current caches. To do steps 3 and 4 together use **Preprocess → Train** once instead of submitting twice. Once checkpoints are saved, open Anima [Test generation](/test) to inspect renders directly in the Web UI.

Use one row per prompt, including its commas. Replace `kitepilot` with your own trigger. Set `sample_every_n_epochs = 2` before submitting to compare epochs 2 and 4. Use a sample size that fits your chosen tier.

```text
kitepilot, red jacket, close-up, cloudy sky
kitepilot, full body, walking through snow
```

![Console samples filtered by job and compact hardware meters](/guide/11-console-samples-hw.png)

Select the job in [Queue](/queue). In Console compare Loss and LR at the same step. Open Samples for that job, check the folder and compare one prompt across epochs. An empty result can mean there is no matching folder yet. Check the sampling interval and log before changing the selection. Watch VRAM during sampling too.

## 4. MOSS-Image in ten minutes · Cache → Train → Test

![MOSS training settings and field keys in the light theme](/guide/06-moss-light.png)

1. Switch to **MOSS** at the upper left and choose **Default int8** in the top bar. Open [Preprocessing](/moss/preprocess) from the sidebar. Set `src` to your captioned image folder, `out` to `post_image_dataset/moss/kite` and `caption_format` to `layout_json`. Use **Preview sizes** to inspect encoded dimensions offline, then save and select **Run preprocessing** (or use **Re-encode text cache** in the footer after caption-only edits).
2. When caching finishes, open [Training config](/moss/train). Choose LoRA under **Adapter** and Standard under **Training recipe** and start with Base. Selective targets later blocks for style. Self-distill adds a teacher pass when needed. Match `cache` to `out`, set a unique `.safetensors` output path and select **Start Training** in the footer.
3. Open [Test generation](/moss/test) and set `lora` to the saved checkpoint. Match `prompt_format`, `text_encoder` and `prompt_tail`, set seed 42 and select **Start test generation**. Refresh the gallery and compare the character and background in a new pose.

### Qwen-Image-2.1 · Cache → Train → A/B Test

Switch to **Qwen** at the upper left to follow the exact same workflow: confirm `models/qwen_image_2.1` (or `ANIMA_QWEN21_MODEL_DIR`) in [Models](/models), preview 32-pixel-aligned dimensions and confirm zero duplicate stems in [Preprocessing](/qwen/preprocess), train with `qwen_auto` in [Training config](/qwen/train), and compare base vs LoRA multipliers side by side in [Test generation](/qwen/test).

> [!WARNING]
> Choose int8 or bf16 in the top-bar **Hardware Preset** selector. Check the training values under **VRAM and engine**. An int8 preset automatically sets `int8 = "on"` and `blocks_to_swap = 0` for test generation. Use bf16 for both training and testing LoHa.

## 5. Golden defaults · Check peak usage

| GPU | Anima · batch 1 | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 8 GB | `low_vram` · 512 | `moss_low_vram` · 512 · test TE first | `qwen_auto` · 768 · block swap |
| 12 GB | `low_vram` · 768 | int8 · 768 | `qwen_auto` · 768 / 1024 |
| 16 GB | `default` · 896 / 1024 | int8 · 1024 | `qwen_auto` · 1024 |
| 24 GB+ | `default` · 1024 → 1280 | int8 / bf16 · 1024 | `qwen_auto` · 1024 → 1280 |

> [!TIP]
> For a character use plain LoRA and vary clothes and backgrounds. For style, use varied subjects with one consistent artist tag and compare plain LoRA with Selective on MOSS. If details repeat across prompts, compare an earlier checkpoint before increasing rank.

### Before you leave the queue

Confirm the queue is running. Anima creates the training job only after preprocessing succeeds. MOSS lists each stage separately. If a step fails, inspect its last log lines before restarting. Reopening the browser reconnects to the daemon. Keep the host awake. Once training finishes, look in `output/ckpt/` or `output/ckpt_moss/` for the selected filename. Save your prompt, seed and checkpoint together.

```text
kite_a · seed 42 · 768 × 768
A · base · multiplier 0
B · epoch 2 · multiplier 1
C · epoch 4 · multiplier 1
```

### Complete Core Rulebook

[I · Anima LoRA](/guidebook?book=anima) · [II · MOSS-Image](/guidebook?book=moss) · [III · Qwen-Image-2.1](/guidebook?book=qwen) · [IV · Architecture and CLI](/guidebook?book=architecture)
