# KoHaKuFurnace · 完全体规则书 IV · 架构、排队自动化与 CLI 附录

## 1. 一次请求如何执行

Vue 3.5 渲染 Kohaku Gems 界面，Pinia 保存设置和任务状态。浏览器通过 REST 向 aiohttp 服务器发送请求。服务器读取本地文件、调用 `anime_tools`，并将任务提交给 `anima_daemon`。GPU 工作进程加载 PyTorch 执行训练与推理。服务器通过 SSE 将状态和日志持续传回浏览器。

```diagram
web-arch
```

| 操作入口 | REST | 核对内容 |
| --- | --- | --- |
| [Home](/) | `GET /api/system/telemetry` | GPU, CPU, RAM, swap, disks, `summary` |
| [Models](/models) | `GET /api/models` | `effective_models_dir`, `asset_paths` → `location` |
| [Train](/train) / [Anima 测试出图](/test) | `GET /api/anima/config/{variant}` · `GET /api/anima/test/state` | `merged`, `origins`, `lint_issues`, `test_runs` |
| MOSS · [数据预处理](/moss/preprocess) / [训练配置](/moss/train) / [测试出图](/moss/test) | `GET /api/moss/t2i/state` · `POST /api/moss/t2i/preview` | `scan`, `hardware_preset`, `teacher_cache_needed`, `test_runs` |
| Qwen · [数据预处理](/qwen/preprocess) / [训练配置](/qwen/train) / [测试出图](/qwen/test) | `GET /api/qwen/state` · `POST /api/qwen/preview` | `model_ready`, `scan`, `hardware_preset`, `test_runs` |
| [Queue](/queue) | `GET /api/daemon/status` | `paused`, `active_job_id`, `jobs` |
| [Samples](/queue) | `GET /api/samples?job_id={id}` | `matched_job_folder`, `items` |

> [!NOTE]
> 旧书签 `/moss/t2i` 默认跳转到[训练配置](/moss/train)。带 `?tab=cache` 时跳转到[数据预处理](/moss/preprocess)，带 `?tab=test` 时跳转到[测试出图](/moss/test)。其他查询参数和页内锚点会保留。

## 2. 启动工作台

在仓库根目录选择一条命令。第一条沿用已保存的设置，第二、三条分别打开 MOSS 和 Qwen。第四条监听所有网络接口，且不自动打开浏览器。

```bash
make gui
make gui LINE=moss
make gui LINE=qwen
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser
```

默认地址为 `127.0.0.1:7865`。可用 `--mode anima`、`--mode moss` 或 `--mode qwen` 指定启动时的模型线。`--no-daemon` 跳过守护进程的自动启动。

> [!WARNING]
> 绑定 `0.0.0.0` 会允许通过网络接口访问工作台。请限制为可信客户端访问。仅在本机使用时，保留默认回环地址。

| 操作 | 轻量 Web 模式（无 PyTorch） | 完整环境 |
| --- | --- | --- |
| 编辑配置、校验 TOML | 可用 | 可用 |
| 预览分桶、检查本地模型 | 可离线使用 | 可用 |
| 查看图片和标注 | 需要 `anime_tools` | 选定工作区即可使用 |
| 编码缓存、训练、生成 | 不可用 | 运行 `make sync` 并安装所需权重 |

### CUDA / ROCm · 安全更新

更新前等任务结束，检查预约，备份设置、自定义配方和检查点。从 KoHaKuFurnace 仓库获取新版源码；`make update` 指向上游训练器，可能覆盖本工作台。更新后重新构建前端，依赖变动时用 `make sync` 复用 `.anima_torch` 保存的显卡组合。脚本使用 `.venv/bin/python` 或 `uv run --no-sync`。在启动守护进程的同一环境核对 GPU。

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.version.hip, torch.cuda.is_available())"
make daemon-status
```

NVIDIA 核对 CUDA，AMD 核对 HIP。仓库 Windows ROCm 方案验证范围为 RDNA 4 的 `gfx1200` 和 `gfx1201`。使用加速内核前先确认显卡型号。风扇或功耗缺值不能单独判定训练失败。

## 3. 跟踪持久化任务

记下提交后返回的任务 ID。关闭标签页后，守护进程仍在运行。重新进入[任务队列](/queue)，按 ID 选择任务即可暂停、恢复或取消。支持释放显存的任务还可在暂停时交还 VRAM。

![任务队列与守护进程实时状态](/guide/07-queue.png)

| 接口 | 返回内容 |
| --- | --- |
| `GET /api/daemon/events` | SSE 队列状态更新 |
| `GET /api/daemon/jobs/{id}/logs` | 通过 SSE 推送的 `stdout.log` 日志行 |
| `GET /api/daemon/jobs/{id}/metrics` | 从 `progress.jsonl` 读取的损失与学习率数据点 |

> [!TIP]
> 曲线为空时先看日志。加载权重或准备数据期间，任务可能还未写入第一个指标。

```diagram
queue-pipeline
```

![新建排队流水线，设置定时启动与独立输出](/guide/07b-queue-pipeline.png)

点**新建排队流水线**。每次选模型线、配方、硬件预设，限定来源并分配独立输出。Anima 勾选 `chain_preprocess`，MOSS 勾选 `chain_cache`。离开前核对 `config_snapshot`。后续表单修改不会改写已提交的配置，磁盘文件仍可变化，请保持数据和缓存稳定。

Anima 预处理成功才提交冻结的 `chain_train`，用 `chained_job_id` 追踪训练日志。MOSS 会依次排入缓存、必要的教师缓存和训练，各命令独立。逐个核对 ID，缓存失败时先暂停队列并检查后续任务。

> [!NOTE]
> `not_before` 接受 `HH:MM` 或 `YYYY-MM-DD HH:MM`。下一个服务器本地时间 23:30 到达后才加入 FIFO 队尾，可能晚于预约时间启动。暂停队列阻止新任务启动，普通任务暂停仍占显存。仅支持的 `train.py` 训练可选释放显存，等待训练端确认。

若要保留当前训练表单的修改，用训练页快速排队。队列页的完整流水线按选定配方、硬件和路径组装任务。预约另一变体前把父任务快照与 `chain_train.config_snapshot` 对照。使用 Anima 用户预设时守护进程内部可能显示 `default`，以快照里的预设为准。

### `POST /api/daemon/enqueue-pipeline`

下列两个请求体分别提交，都会创建实际任务。请使用独立输出并核对主机时钟。Anima 返回 `job_id` 与 `chained`，MOSS 返回含各命令标签和 ID 的 `jobs`。若超时先刷新状态再决定是否重试。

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

普通暂停冻结进程并占住队列。支持 `release_model` 的训练在优化器步保存状态并退出，队列继续。恢复后回到队首，空闲时重新加载模型。浏览器可重启。主机重启后需重启守护进程并核对预约与输出。

## 4. 数据整理与工作区边界

[数据整理页](/curation)通过服务器进程内的 `anime_tools` 直接查看数据集、解析标注。11 步表单通过 `POST /api/curation/stage/run` 将选定步骤交给守护进程。外部面板可按需打开。

服务器先解析路径，再检查是否在允许的目录内。源文件夹必须位于项目根目录下，图片、标注与蒙版各有可访问的目录范围。遇到路径被拒绝时，检查根目录和符号链接的实际指向，再重新扫描。

| 存储 | 用途与边界 |
| --- | --- |
| `gui/gui_settings.json` | 模型线、语言、预设选择、模型路径与 MOSS / Qwen 表单 |
| `gui/user_presets.json` | 按 `anima`、`moss` 和 `qwen` 分存用户预设 |
| `configs/presets.toml` | 内置 Anima 预设，管理器禁止覆盖。 |
| `configs/moss/` | 平铺请求 TOML，后文件覆盖前文件，CLI 优先。 |

### `models_root` · 任务环境

Anima 自定义绑定同时传入任务环境和提交快照。词表包使用公共文件名前缀。已打开的终端不会继承后续网页改动。MOSS 用 `model_dir` 等请求参数。可选 CLI 链接只映射根目录，切勿替换真实 `models/` 目录。`curation.py` 的目录边界检查仍然生效。

| 资源 | ENV | TOML |
| --- | --- | --- |
| DiT | `ANIMA_DIT` | `pretrained_model_name_or_path` |
| TE | `ANIMA_TEXT_ENCODER` | `qwen3` |
| VAE | `ANIMA_VAE` | `vae` |
| CJK | `ANIMA_VOCAB_PACK` | `vocab_pack` |

## 5. make · CLI / MCP

在仓库根目录运行 `make help`。下表各项分别接在 `make` 后。用 `.venv/bin/python tasks.py preprocess --help` 查看具体开关，其他目标同理。示例名替换成实际 ID。

| 用途 | `make` |
| --- | --- |
| 安装与启动 | `sync` · `update` · `gui` · `gui LINE=moss` · `gui LINE=qwen` · `gui-shortcut` |
| 查看或下载 | `download-model` · `download-models` · `download-model ARGS=moss-base` |
| [Curation](/curation) | `caption-autotag` · `curate-group` · `mask` |
| [Preprocess](/preprocess) | `preprocess` · `preprocess-te` · `preprocess-config` |
| [Anima](/train) | `print-config METHOD=lora PRESET=default` · `lora` · `lora-gui GUI_PRESETS=tlora` |
| [蒸馏与 Soup](/experimental) | `turbo` · `soup TARGET=artist` |
| [EasyControl](/easycontrol) | `i2i-stage TASK=colorize` · `i2i-preprocess TASK=colorize` · `easycontrol EASYADAPTER=colorize` |
| [MOSS i2i](/moss/i2i) | `i2i-preprocess TASK=colorize MODEL=moss` |
| [Merge](/merge) | `merge ADAPTER_DIR=output/ckpt` |
| 推理 | `test NOLORA=1` · `gen SPECTRUM=1` · `comfy-batch W=name` |
| [TensorBoard](/tensorboard) | `run-status RUN=name` · `export-logs RUN=dir SUMMARY=1` |
| [Queue](/queue) | `daemon` · `daemon-status` · `daemon-jobs` · `daemon-run` |
| 跟踪单个任务 | `daemon-log JOB=id` · `daemon-attach JOB=id` · `daemon-wait JOB=id` |
| 暂停与恢复 | `daemon-pause` · `daemon-pause RELEASE=1` · `daemon-resume` |
| 停单项、停全部、预览清理 | `daemon-kill JOB=id` · `daemon-terminate` · `daemon-prune` |
| 开发与租用 GPU | `test-unit` · `vendor-sync` · `runpod` |

### MOSS t2i · `daemon-run`

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/cache.py --src post_image_dataset/resized/kite --out post_image_dataset/moss/kite"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite.safetensors"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/generate.py --lora output/ckpt_moss/kite.safetensors"
```

### MCP · `anima_daemon/mcp.py`

在[设置](/settings)中，根据 MCP 客户端的要求复制注册命令或 `mcpServers` JSON。在运行客户端的机器上核对解释器与 `anima_daemon/mcp.py` 的路径。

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
> 先用 `health`、`list_jobs`、`get_progress` 读取状态，再用 `get_job`、`tail_logs` 核对 ID。仅接入可信客户端。`submit_command` 在主机执行代码，`shutdown` 影响整个队列。

## 6. Kohaku Gems · 四语言、节制动效与 19 位龙娘工作室

语言可在 `cn / en / ja / ko` 之间按需懒加载并即时切换，静态构建产物与媒体缩略图自动附带浏览器缓存头。深色和浅色主题共用 Kohaku Gems 暖石色与宝石语义令牌，动效层仅采用 GPU 合成微交互并完整遵循系统减弱动态效果（`prefers-reduced-motion`）设置。吉祥物工作室提供全部 19 位 KohakuTerrarium 龙娘，以原生主卡肩头客位（`.kg-leans > .kg-girl`）常驻工作台及每个功能页（涵盖 Anima / MOSS / Qwen 三线与全部工具页），不挤占窄侧栏且可在[设置](/settings)中一览全员并按模型线或逐页自定义。

深浅主题均以暖石色为底，堇青石标记选择，蓝宝石提示信息，海蓝宝石标记进度，琥珀警示，珊瑚色表示错误，鼠尾草和塔菲石辅助分组。拖动 ExplainFloat 标题让输入框保持可见，按 Esc 或切换路由自动收起。
