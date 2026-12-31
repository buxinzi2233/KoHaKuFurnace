# KoHaKuFurnace · 完全体规则书 II · MOSS-Image 完全手册

## 1. 切换到 MOSS

在左上角切换到 **MOSS**。已有图片和标注时，从侧栏依次打开[数据预处理](/moss/preprocess)、[训练配置](/moss/train)和[测试出图](/moss/test)。有参考图与目标图时，进入[图生图 i2i](/moss/i2i)，按任务准备配对数据。

![MOSS 工作台与侧栏导航](/guide/01b-workbench-moss.png)

5B 单流 DiT 让文本和图像令牌共同经过 42 个块。冻结的 Qwen3.5-9B 编码文本，FLUX.2 VAE 在像素与潜变量间转换。Flow Matching 学习噪声与图像路径上的速度，推理时由 Scheduler 安排噪声级别。各阶段占用不同，文本编码通过后还要用最大样本试训。

## 2. 选择模型文件与精度

[进入模型目录](/models)，筛选 MOSS。`moss-base` 包含 5B、42 个块的单流 DiT、Qwen3.5-9B 文本编码器（TE）、FLUX.2 VAE 和分词器。使用默认方案前，另行核对量化权重是否已安装。

![Base 资源与逐项路径绑定](/guide/02b-models-moss.png)

| 模型包 | GB ≈ | 内容与依赖 |
| --- | --- | --- |
| `moss-base` | 27 | 基础 DiT、TE、VAE、Tokenizer 分词器、Scheduler 调度配置和索引 |
| `moss-sft` | 10.2 | 可选微调 DiT，复用 Base 的 TE、Tokenizer 和 VAE。 |
| `moss-dit-int8` | 5 | GPTQ · Base · 252 线性层 |
| `moss-te-int8` | 9.2 | Qwen3.5-9B · W8A8 |
| `moss-te-fp8` | 9.2 | Qwen3.5-9B · float8 → bf16 GEMM |

```bash
make download-model ARGS=moss-base
make download-model ARGS=moss-dit-int8
make download-model ARGS=moss-te-int8
make download-model ARGS=danbooru_tags
```

### `text_encoder` · VRAM / L2

项目在 16 GB 卡测得 int8 TE 峰值 6.5 GiB，bf16 为 13.0 GiB。fp8 用 bf16 乘法，编码耗时约为 int8 的 1.7 倍。两种量化编码器相对 bf16 的嵌入 L2 误差在普通标注上约 4–5%，长 JSON 或视觉输入约 10%。图像差异要另用固定种子观察。

> [!NOTE]
> 编码与训练分阶段加载组件，权重文件大小不能直接用来估算显存峰值。修改 `text_encoder` 后要重新生成文本缓存。

### ComfyUI · `models_root` · `asset_paths`

在[模型目录](/models)把自定义根目录指向含各资源子目录的上层。复用单个 ComfyUI 权重时展开包，在对应行绑定文件，路径含真实 `.safetensors` 文件名。目录型资源则绑定整个文件夹。刷新并核对解析路径、大小。单项绑定优先于根目录，清空该项恢复继承。

> [!WARNING]
> 可选的 CLI 符号链接仅让 `models/` 指向自定义根目录。确认前检查两端，遇到实体目录冲突请保留原目录。链接不会传递单项绑定。

`model_dir` 指向 `MOSS-Image-Base/` 与 `MOSS-Image-SFT/` 的父目录。文生图缓存和测试按目录加载量化 TE，接口没有 `te_file` 参数。在链接后的根目录保留标准结构，仅绑定单文件可能仍会查找默认路径。

## 3. 训练配置、配方与硬件预设

![深色主题下并排显示的适配器和训练配方](/guide/06b-moss-dark.png)

在[训练配置](/moss/train)左侧的**适配器**中选择 LoRA、LoKr 或 LoHa，右侧的**训练配方**中选择标准、选择性或自蒸馏。切换或重置配方会保留适配器，但可能重设秩和学习率。遇到兼容性提示时，点提示旁的按钮定位参数。

**常用参数**中的网络架构、文件与路径、训练、样图与评估、显存与引擎和 Anima 按相同顺序排列。参数来源徽章始终可见，点**显示说明**可切换展开参数描述文本。**高级参数**按组折叠，搜索框可跨组定位 `blocks_to_swap` 等键。编辑**源码**里的 JSON 后，先点**应用 JSON**，再保存。

底部固定操作栏可保存或**加入排队**。新数据集选**预处理并训练**，已有有效缓存时直接点**开始训练**。

![浅色主题下的 MOSS 训练配置与参数键名](/guide/06-moss-light.png)

| 硬件预设 | `text_encoder` | Train · `int8` / `stream` | `blocks_to_swap` | `grad_checkpointing` |
| --- | --- | --- | --- | --- |
| 默认 int8 · 12–16 GB | int8 | stream / fp32 | 0 | true |
| 低显存 int8 + 换块 · 8–10 GB | int8 | stream / fp32 | 20 | true |
| 全精度 bf16 · 24 GB+ | bf16 | off / bf16 | 0 | false |

在顶栏的**硬件预设**中选择 int8 或 bf16，在训练配置的**显存与引擎**卡中核对实际值。应用 int8 预设后，测试出图会自动设为 `int8 = "on"`、`blocks_to_swap = 0`。LoHa 训练和测试都要用 bf16。顶栏也可新建 MOSS 预设。低显存预设还写入 `act_offload_blocks = 16`，开启梯度检查点时训练会忽略此项。

## 4. 缓存与训练 · LoRA / LoKr / LoHa

### 建立图文缓存

在 [数据预处理](/moss/preprocess) 中指定源目录和独立的缓存目录。缓存平铺存放，以不含扩展名的文件名为键。即使图片来自不同子目录，也要避免重名。将标签标注映射为布局 JSON 时，先抽查主体位置。

修改 `src` 或 `out` 后先保存，再看**数据集与缓存状态**。对比源图和带标注图片数，检查潜变量缓存、有效文本缓存、过期文本缓存和重名文件。下方分组卡可设置分辨率、标注格式和教师特征缓存，点「图像与分辨率」右侧的**预览编码尺寸**可离线查看 16 像素对齐后的分辨率分布；仅改标注时可直接点底栏的**仅重编文本缓存**。如需自动打标、OCR 或裁剪整理，先在跨三线共享的[数据标注](/curation)页执行。自蒸馏所需的教师嵌入见下文。

每条提示词按实际长度单独编码，切勿补齐。VAE 缓存保存打包后的四维潜变量 `(B, 128, H/16, W/16)`。缓存、训练和生成时保持编码器、标注格式和 `prompt_tail` 一致。

```toml
src = "post_image_dataset/resized/kite"
out = "post_image_dataset/moss/kite"
resolution = 1024
caption_format = "layout_json"
text_encoder = "int8"
prompt_tail = "sure"
```

`resolution` 限制面积约 1024²，小图不放大。对齐后的 768 × 1024 图片产生 48 × 64 = 3072 个图像令牌，另加文本。核对同目录 `.moss_latent.safetensors` 和 `.moss_te.safetensors`。Qwen 提示词切勿补齐，否则图像位置偏移。批量 DiT 在内部屏蔽补位键。

缓存后检查同名文件及潜变量的尺寸后缀。只改格式时总览计数可能仍显示文本是最新的，实际缓存步骤会检查编码设置。新实验用独立文件夹，避免通过符号链接改动旧缓存。

```text
post_image_dataset/moss/kite/
  sky_768x1024.moss_latent.safetensors
  sky.moss_te.safetensors
  sky.moss_vis.safetensors  (Self-distill)
```

### Layout-JSON · `plain_caption_rate`

`layout_json` 需要 Danbooru CSV。元信息、角色和画师分字段，位置子句转成主体，OCR 引文转成文字项。测试输入原始标签并匹配 `prompt_format`。可用缓存下 `plain_caption_rate = 0.2` 使约五分之一步骤用普通标注。纯自然语言两端都可选 `text`。修改文本、编码器或 `prompt_tail` 后重跑缓存。推理的 `auto` 读取适配器记录。

### 选择训练配方 · Selective / Self-distill

| 配方 | 训练机制 |
| --- | --- |
| LoRA | 8 轮、秩 32、alpha 128，Muon 学习率 `5e-5`、预热 5%，作为对照。 |
| Selective · 16 | 风格集中在块 21–41，覆盖 252 个线性层中的 126 个。`sigma_mu = -2.0` 偏高噪声。`up_init = "grad"` 在首步前用 160 个样本估计共享梯度方向，下投影从零开始。 |
| Self-distill · 16 | 每步保留 Flow Matching。σ ≥ 0.95 时仅在图文输入的 Base 教师误差更低时加教师项。`distill_gate = true`，学习率 `1e-4`。 |

> [!TIP]
> 自蒸馏提交训练时若 `.moss_vis.safetensors` 缺失或早于 TE 文件，会自动加入教师缓存。改标注后先等缓存完成再提交训练，确保检测读到新文件。在[队列](/queue)核对教师 ID。

### LoRA / LoKr / LoHa · `algo`

在[训练配置](/moss/train)的**适配器**中选择 `lora` 或 LyCORIS 的 `lokr`、`loha`。LoKr 和 LoHa 使用 AdamW。选 LoHa 时，在顶栏切到 bf16 预设，并核对**显存与引擎**中的 `int8 = "off"`。

| `algo` | 取值与限制 |
| --- | --- |
| `lora` | `alpha / rank = 4`。可选 Muon 或 AdamW。`down_init` 用 Kaiming 随机初始化或底模奇异向量，比较时固定优化器。 |
| `lokr` | Kronecker 积，AdamW。`factor` 控制拆分。`factor = 8` 且 `rank = 100000` 时大因子为满矩阵，缩放为 1。可用 int8。 |
| `loha` | 两个低秩增量做 Hadamard 逐元素积。用 AdamW 和 bf16 DiT，试秩 16，及早检查配色和服装泄漏。 |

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

30 张图、8 轮、每步一张共 240 次展示。`max_steps = 0` 时由轮数决定。`grad_accum` 指每次更新累积样本数，`ema_window = 0.1` 用部分更新做权重移动平均。保存间隔为零只保留最终权重，采样需正间隔与提示词。

## 5. 测试、推理加速与图生图

### 比较测试样图

打开[测试出图](/moss/test)，在 `lora` 中指定已保存的适配器，填写提示词、种子和采样参数，点击**开始测试出图**。任务完成后刷新**近期 MOSS 测试输出**，点击缩略图放大，对比同一提示词和种子下的基准图。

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

同种子比较倍率 0 与 1，固定编译、采样器和提示词。CFG 3 运行两次前向，无条件分支跳过第 22 块。CFG 1 省去该分支。另试 Euler 检查提示词细节。记录 `output/tests/` 下输出目录，防止刷新图库后混淆。

### Spectrum / DAVE / CNS

| 控制项 | 单变量试验 |
| --- | --- |
| Spectrum | 在完整前向间预测输出。对比关闭与 `spectrum_flex_window = 0.5`。项目 50 步测试约快 2.6 倍，多用 0.85 GiB。细节不足试 0.25。 |
| DAVE | `dave = "auto"` 衰减通道均值以丰富构图。先试 `dave_strength = 0.3`、`dave_tau = 0.10`，跨种子检查手部。 |
| CNS | 仅 ER-SDE。`cns = "auto"` 取最近 CFG 的校准系数调整注入噪声，先用 `cns_strength = 1.0`。 |

### ComfyUI · MOSS Toolkit

用配套 Qwen3.5 和 VAE 加载 MOSS，连接 LoRA 加载器。Layout-JSON 在编码前接 **MOSS Caption Helper**，设 `task = layout`。在 **KSampler (Spectrum for MOSS)** 中对齐采样参数并核实模型精度。

### i2i · `pairs.jsonl`

[图生图 i2i](/moss/i2i)与 Anima 的 [EasyControl](/easycontrol) 都使用配对数据。在图生图页选任务，进入**准备与缓存**。准备阶段按 `i2i_tasks/` 的定义将配对数据写入 `post_image_dataset/i2i/`。抽查参考图与目标图后运行缓存，随后在同一页依次打开**训练配置**与**测试出图**。

将原始参考图放在结果图库旁并排对照。以线稿上色为例，沿同一条轮廓检查颜色是否越界、线条是否变形。

| `TASK` | 配对验收 |
| --- | --- |
| 上色 · `colorize` | 黑白页到彩页，检查视觉与 OCR 标注。 |
| 去除文字 · `sanitize` | 有字到无字，排除姿态变化。 |
| 文字替换 · `swap_text` | 对齐不同版本，核对替换框与目标文字。 |
| 角色参考 · `character_ref` | 跨场景检查身份，隔离留出集。 |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize MODEL=moss
```

使用清单时核对 `stem`、`cond`、`target`、`caption` 及相对路径。上色直接读准备目录。目标缓存旁应有 `.moss_ref.safetensors`。参考令牌增加显存，图生图训练 int8 方案用换块 36、预算 0.07、`int8_save = false`，以实际任务设置为准。

## 6. Anima 与 MOSS 的关键差异

```diagram
moss-vs-anima
```

| 项目 | Anima | MOSS-Image |
| --- | --- | --- |
| TE 补齐 | 补到最大长度 | 不补齐 |
| 潜变量 | DiT 内部为五维，`T=1` | 打包为四维，128 通道 |
| 分辨率 | 自由分桶，16 像素网格 | 保留宽高比，两边均为 16 的倍数 |
| 配置 | 基础、预设、方法、CLI | 请求默认值、扁平 TOML、CLI |
| 适配器 | LoRA、T-LoRA、HydraLoRA、EasyControl | LoRA、LoKr、LoHa |
| 权重 | 深度匹配的 Anima 基座 | 对应的 MOSS 基座 |
| DiT | 28 / 40 | 42 |
| TE | Qwen3 0.6B | Qwen3.5-9B |
| VAE | QwenImage | FLUX.2 |
| Cache | `post_image_dataset/lora/` | `post_image_dataset/moss/` |
| t2i LoRA | `output/ckpt/` | `output/ckpt_moss/` |
| Loss | `masked_loss` | Flow Matching / Self-distill |

> [!WARNING]
> 两条模型线的 LoRA 权重不能互换。可以复用准备好的图片对，但要分别创建缓存并训练适配器。

### CLI · 显存与内存预算

下面是项目在 16 GB RTX 5070 Ti、1024²、CLI 编译版 int8 方案上的实测。首行换出 30 块，使用 fp32 残差流，额外锁定约 4.4 GiB 主存。`activation_memory_budget` 在保留激活与重算之间取舍，低于 0.1 时可能连注意力也要重算。为长提示词与采样保留余量。顶栏预设的检查点设置与这组实测不同。

| `activation_memory_budget` | 显存峰值 | s/step ≈ |
| --- | --- | --- |
| 0.4 | 13 GB | 1.10 |
| 0.1 | 10.78 GB | 1.07 |
| 0.05 | 9.98 GB | 1.16 |

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite_cli.safetensors"
```

平铺 TOML 的合并顺序为请求默认值、按顺序传入的各个 `--config`、最后显式 CLI 参数。用 `.venv/bin/python scripts/moss/train.py --help` 查看可用键。

### OOM · 定位出错阶段

| 阶段 | 处理 |
| --- | --- |
| TE · bf16 | 缓存和测试一起切 int8，重建 TE。 |
| DiT · 16 GB | 查最大样本。已编译且未开检查点时，试换块 36 再降预算到 0.1。关闭编译时开检查点。 |
| 8–10 GB | 用低显存预设，降面积后重缓存。项目 1024² 编译测试预算 0.05 峰值仍近 10 GB。 |
| LoHa | 训练和测试均关 DiT int8，为稠密更新留余量。 |
| Test | 触发弱查拼写、`text_encoder`、`prompt_tail` 和格式。服装重复试早期权重或降倍率。 |
