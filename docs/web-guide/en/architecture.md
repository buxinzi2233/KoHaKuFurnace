# KoHaKuFurnace · Complete Core Rulebook IV · Architecture, queue automation and CLI

## 1. Follow a request

Vue 3.5 renders the Kohaku Gems interface. Pinia holds settings and live job state. The browser sends REST requests to the aiohttp server, which reads local files, calls `anime_tools` and submits jobs to `anima_daemon`. GPU workers load PyTorch for training and inference. Server-sent events (SSE) carry status and logs back to the browser.

```diagram
web-arch
```

| Surface | REST | Check |
| --- | --- | --- |
| [Home](/) | `GET /api/system/telemetry` | GPU, CPU, RAM, swap, disks, `summary` |
| [Models](/models) | `GET /api/models` | `effective_models_dir`, `asset_paths` → `location` |
| [Train](/train) / [Anima Test](/test) | `GET /api/anima/config/{variant}` · `GET /api/anima/test/state` | `merged`, `origins`, `lint_issues`, `test_runs` |
| MOSS · [Preprocessing](/moss/preprocess) / [Training config](/moss/train) / [Test generation](/moss/test) | `GET /api/moss/t2i/state` · `POST /api/moss/t2i/preview` | `scan`, `hardware_preset`, `teacher_cache_needed`, `test_runs` |
| Qwen · [Preprocessing](/qwen/preprocess) / [Training config](/qwen/train) / [Test generation](/qwen/test) | `GET /api/qwen/state` · `POST /api/qwen/preview` | `model_ready`, `scan`, `hardware_preset`, `test_runs` |
| [Queue](/queue) | `GET /api/daemon/status` | `paused`, `active_job_id`, `jobs` |
| [Samples](/queue) | `GET /api/samples?job_id={id}` | `matched_job_folder`, `items` |

> [!NOTE]
> The legacy bookmark `/moss/t2i` redirects to [Training config](/moss/train) by default. With `?tab=cache` it opens [Preprocessing](/moss/preprocess), and with `?tab=test` it opens [Test generation](/moss/test). Other query parameters and the URL fragment are preserved.

## 2. Launch the workbench

Run one command from the repository root. The first uses saved settings. The next two select MOSS and Qwen respectively. The fourth listens on all interfaces without opening a browser.

```bash
make gui
make gui LINE=moss
make gui LINE=qwen
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser
```

The default address is `127.0.0.1:7865`. Use `--mode anima`, `--mode moss` or `--mode qwen` to set the initial line. `--no-daemon` skips automatic daemon startup.

> [!WARNING]
> `0.0.0.0` makes the workbench reachable through network interfaces. Restrict access to trusted clients. For local use, keep the loopback default.

| Task | Lite Web Mode without PyTorch | Full runtime |
| --- | --- | --- |
| Edit configuration and validate TOML | Available | Available |
| Preview buckets and check installed files | Available offline | Available |
| Inspect images and captions | Requires `anime_tools` | Available with a workspace |
| Encode caches, train and generate | Unavailable | Run `make sync` and install the required weights |

### CUDA / ROCm · Safe updates

Let jobs finish, review scheduled runs and back up settings, recipes and checkpoints. Get updates from the KoHaKuFurnace repository. `make update` targets the upstream trainer and may overwrite this UI. Rebuild the frontend and run `make sync` for dependency changes to reuse the GPU stack in `.anima_torch`. Run scripts with `.venv/bin/python` or `uv run --no-sync`. Check the GPU in the environment used by the daemon.

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.version.hip, torch.cuda.is_available())"
make daemon-status
```

Check the CUDA build on NVIDIA and HIP on AMD. The repository’s Windows ROCm setup covers RDNA 4 `gfx1200` and `gfx1201`. Verify the exact card before relying on accelerated kernels. Missing fan or power readings alone do not establish a training failure.

## 3. Track a persistent job

Keep the job ID returned on submission. Closing a tab leaves the daemon running. Reopen [Queue](/queue) and select the same ID to pause, resume or cancel that job. A pause can also release VRAM on supported jobs.

![Queue rows and live daemon status](/guide/07-queue.png)

| Endpoint | What to look for |
| --- | --- |
| `GET /api/daemon/events` | SSE queue updates |
| `GET /api/daemon/jobs/{id}/logs` | SSE lines from `stdout.log` |
| `GET /api/daemon/jobs/{id}/metrics` | Recorded points from `progress.jsonl` for loss and learning rate |

> [!TIP]
> If a curve is empty, read the log first. A job can be loading weights or preparing data before it produces its first metric.

```diagram
queue-pipeline
```

![New queue pipeline with a scheduled start and separate output](/guide/07b-queue-pipeline.png)

Open **New queue pipeline**. For each run choose the line, recipe and preset, narrow the source and assign a fresh output. Enable `chain_preprocess` for Anima or `chain_cache` for MOSS. Review `config_snapshot` before leaving. Later form edits leave the submitted settings intact. Images and caches on disk can still change, so keep each run’s inputs stable.

Anima submits the frozen `chain_train` child only after preprocessing succeeds. Follow `chained_job_id` to its logs. MOSS queues Cache, any needed teacher pass and Train as separate ordered commands. Inspect each ID. If Cache fails, hold the queue and check downstream jobs before retrying.

> [!NOTE]
> `not_before` accepts `HH:MM` or `YYYY-MM-DD HH:MM`. At the next local 23:30 a scheduled job joins the **tail** of the FIFO. Earlier work may delay it. Queue pause holds new starts. A normal job pause retains VRAM. Use release on a supported `train.py` job and wait for the trainer to acknowledge it.

Use quick enqueue on the training page for a run with edited fields. The full composer in Queue builds a run from the selected recipe, hardware and paths. Compare the parent snapshot with `chain_train.config_snapshot` before scheduling another variant. For an Anima user preset the daemon can show `default` as its internal preset. The snapshot retains your selection.

### `POST /api/daemon/enqueue-pipeline`

These are two separate request bodies. Each submission creates real work. Use unique output names and check the host clock. The Anima response returns `job_id` and `chained`. MOSS returns `jobs` with a label and ID for each command. Refresh status after a timeout before submitting again.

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

A frozen process blocks the queue. With `release_model` a supported trainer checkpoints at an optimizer step and exits. The queue advances. Resume puts the job at the front for the next free slot and reloads the model. A browser restart is safe. After a host reboot restart the daemon and verify pending times and output states.

## 4. Keep curation inside the workspace

[Curation](/curation) calls `anime_tools` in the server process to inspect files and parse captions. The 11-stage form submits selected jobs through `POST /api/curation/stage/run`. The external panel is optional.

The server resolves paths before checking containment. Source folders must stay under the project root. Images, captions and masks must stay inside their allowed directories. If a path is rejected, check the selected root and any symlink targets before rescanning.

| Storage | Ownership |
| --- | --- |
| `gui/gui_settings.json` | Line, language, selected presets, model paths and MOSS / Qwen forms |
| `gui/user_presets.json` | Custom profiles keyed separately under `anima`, `moss` and `qwen` |
| `configs/presets.toml` | Built-in Anima presets. The manager protects built-ins. |
| `configs/moss/` | Flat request TOML. Later files override earlier ones, then CLI flags win. |

### `models_root` · Job environment

Custom Anima bindings propagate through the job environment and the submitted snapshot. For the vocabulary pack use the common file stem. An existing shell does not inherit later web settings. MOSS uses request paths such as `model_dir`. An optional CLI link covers only the root. Never replace a real `models/` directory. Curation’s `curation.py` containment checks still apply.

| Asset | ENV | TOML |
| --- | --- | --- |
| DiT | `ANIMA_DIT` | `pretrained_model_name_or_path` |
| TE | `ANIMA_TEXT_ENCODER` | `qwen3` |
| VAE | `ANIMA_VAE` | `vae` |
| CJK | `ANIMA_VOCAB_PACK` | `vocab_pack` |

## 5. make · CLI / MCP

Run `make help` at the repository root. Each entry below is a separate target after `make`. For detailed switches use `.venv/bin/python tasks.py preprocess --help` or the corresponding target. Replace sample names with actual IDs.

| Purpose | `make` |
| --- | --- |
| Installation and launch | `sync` · `update` · `gui` · `gui LINE=moss` · `gui LINE=qwen` · `gui-shortcut` |
| Inspect or download | `download-model` · `download-models` · `download-model ARGS=moss-base` |
| [Curation](/curation) | `caption-autotag` · `curate-group` · `mask` |
| [Preprocess](/preprocess) | `preprocess` · `preprocess-te` · `preprocess-config` |
| [Anima](/train) | `print-config METHOD=lora PRESET=default` · `lora` · `lora-gui GUI_PRESETS=tlora` |
| [Turbo & Soup](/experimental) | `turbo` · `soup TARGET=artist` |
| [EasyControl](/easycontrol) | `i2i-stage TASK=colorize` · `i2i-preprocess TASK=colorize` · `easycontrol EASYADAPTER=colorize` |
| [MOSS i2i](/moss/i2i) | `i2i-preprocess TASK=colorize MODEL=moss` |
| [Merge](/merge) | `merge ADAPTER_DIR=output/ckpt` |
| Inference | `test NOLORA=1` · `gen SPECTRUM=1` · `comfy-batch W=name` |
| [TensorBoard](/tensorboard) | `run-status RUN=name` · `export-logs RUN=dir SUMMARY=1` |
| [Queue](/queue) | `daemon` · `daemon-status` · `daemon-jobs` · `daemon-run` |
| Inspect a job | `daemon-log JOB=id` · `daemon-attach JOB=id` · `daemon-wait JOB=id` |
| Pause or resume | `daemon-pause` · `daemon-pause RELEASE=1` · `daemon-resume` |
| Stop one / stop all / preview cleanup | `daemon-kill JOB=id` · `daemon-terminate` · `daemon-prune` |
| Development / rented GPUs | `test-unit` · `vendor-sync` · `runpod` |

### MOSS t2i · `daemon-run`

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/cache.py --src post_image_dataset/resized/kite --out post_image_dataset/moss/kite"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite.safetensors"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/generate.py --lora output/ckpt_moss/kite.safetensors"
```

### MCP · `anima_daemon/mcp.py`

In [Settings](/settings), copy either the MCP registration command or the `mcpServers` JSON for your client. Check the paths to the local interpreter and `anima_daemon/mcp.py` on the machine running the client.

```json
{
  "mcpServers": {
    "anima-daemon": {
      "command": "/path/to/repo/.venv/bin/python",
      "args": ["/path/to/repo/anima_daemon/mcp.py"]
    }
  }
}
```

```bash
claude mcp add anima-daemon -- "$PWD/.venv/bin/python" "$PWD/anima_daemon/mcp.py"
```

> [!WARNING]
> Start with `health`, `list_jobs` and `get_progress`. Check the selected ID with `get_job` and `tail_logs`. Use only trusted clients. `submit_command` executes code on the host. `shutdown` affects the entire queue.

## 6. Kohaku Gems · Four languages, restrained motion and 19 dragon girls

Switch languages live across `cn / en / ja / ko` with lazy-loaded locale chunks and immutable static asset caching. Dark and Light share the Kohaku Gems warm-stone and semantic gem tokens, paired with GPU-composited micro-transitions that respect `prefers-reduced-motion`. All 19 KohakuTerrarium dragon girls appear via native card-shoulder placement (`.kg-leans > .kg-girl`) across Anima, MOSS, Qwen and shared tool views without crowding the navigation rail, and can be browsed or customized by line and per page in [Settings](/settings).

Use the warm stone surfaces in either theme. Iolite marks selection, sapphire information, aquamarine progress, amber caution and coral errors. Sage and taaffeite distinguish additional groups. Drag ExplainFloat by its title to keep an input visible. Esc or changing routes dismisses the explanation.
