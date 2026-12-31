# KoHaKuFurnace · 完全体规则书 I · Anima LoRA 完全手册

先用少量图片跑通流程，固定一条提示词生成样图。确认能加载保存的权重并复现效果后，再扩大数据集。

## 1. 工作台与轻量 Web 运行方式

[进入工作台](/)，在左上角的 **Anima | MOSS | Qwen** 开关中选择 **Anima**。左侧导航按正向工作流依次排列数据标注、数据预处理、训练配置、[测试出图](/test)及扩展工具。选好硬件预设后，可以切换深色或浅色主题。点击顶栏的**控制台**，即可在底部抽屉中查看任务日志。

![深色 Anima 工作台上的模型切换开关和常用操作](/guide/01-workbench.png)

> [!TIP]
> 轻量 Web 模式（Lite Web Mode）无需安装 PyTorch。你可以先编辑完整配置、校验 TOML、预览分桶结果并离线检查本机模型。

![主机与 GPU 读数，下方是就绪计数](/guide/01c-telemetry.png)

从[首页](/)依次读数。GPU 利用率反映计算忙闲，显存显示占用。显存已满而利用率为零时，先检查 CPU 解码与磁盘读取。在最大批次观察温度、功耗。增加卸载前记录主机 RAM 与 Swap，用量逐步上涨时减少同时驻留的数据。分别查看工作区与模型盘的剩余空间，同一挂载点只能算一次。

就绪栏依次统计图片、Anima 潜变量、TE、PE、MOSS / Qwen 缓存与已安装资源。零值可定位漏跑步骤。一张图可能对应多个分辨率的潜变量，数量相等也无法证明标注是最新的。

![管理硬件预设时先选模型线](/guide/09-preset-manager.png)

打开**管理硬件预设**，选对模型线后查看内置值。Anima 在 16 GB 以上可先用 `default`，小显存试 `low_vram` 开启梯度检查点和 Unsloth 卸载。新建预设时填写唯一名称，使用快捷字段或补充 JSON 参数。保存后在顶栏选用，切换配方后复核实际值。

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

打开字段解释，拖动 ExplainFloat 标题避开参数值，对照译名与 TOML 键。Esc 或切换页面自动收起。[设置](/settings)可换语言。

## 2. 离线检查模型与磁盘空间

[打开模型目录](/models)。可用空间低于 **30 GB** 时，容量条会变为琥珀色。除了权重，还要为缓存和检查点留出空间。Hugging Face 检测只在本机查找令牌。下载 SAM3 等受限模型前，请先申请访问权限，再在服务器上运行 `hf auth login`。

![展开 Anima 模型包后查看磁盘空间、令牌和安装状态](/guide/02-models.png)

先选模型线，再按**全部、已安装、缺失、受限**筛选。展开模型包可下载单个文件，也可对整包选择**仅下载缺失项**。在确认框里核对清单。浏览目录不会自动下载。

### ComfyUI · `models_root` · `asset_paths`

在[模型目录](/models)把自定义根目录指向含各资源子目录的上层。复用单个 ComfyUI 权重时展开包，在对应行绑定文件，路径含真实 `.safetensors` 文件名。目录型资源则绑定整个文件夹。刷新并核对解析路径、大小。单项绑定优先于根目录，清空该项恢复继承。

> [!WARNING]
> 可选的 CLI 符号链接仅让 `models/` 指向自定义根目录。确认前检查两端，遇到实体目录冲突请保留原目录。链接不会传递单项绑定。

| 资源 | 依赖与用途 |
| --- | --- |
| DiT · `anima_dit` | 与适配器深度匹配，Base 为 28 层，Anima-2.9B 为 40 层。 |
| Qwen3 0.6B · Tokenizer | Tokenizer 分词后由文本编码器和 `llm_adapter` 生成特征。 |
| QwenImage VAE | 编码像素并解码测试潜变量。 |
| PE-Core / PE-Spatial | 前者提供 CMMD 全局评估特征，后者用于 REPA 空间特征与分组。 |
| SAM3 Soft Prompt | 改善定位、多视图检查中的主体识别。SAM3 本体需授权。 |

## 3. 筛选图片与编辑标注

[进入数据整理](/curation)，选好源目录后重新扫描。按文件名或路径搜索，在全部、已有标注、缺少标注、已排除、有蒙版五种状态间切换。**排除**会保留原图，点**恢复**即可重新纳入。

![原生图库与标注编辑区中的图片和标签](/guide/03-curation-gallery.png)

选中图片，用 Danbooru 标签块增删标签。编辑器通过 `parse_caption` 识别位置描述和带引号的 OCR 文本，保留子句内的逗号。打开蒙版叠加检查发丝等细节，切换步骤前保存标注。

### `num_repeats` · `N_concept`

```text
image_dataset/
  1_city/sky.png
  1_city/sky.txt
  4_pilot/helmet.webp
  4_pilot/helmet.txt
```

单概念保持 `num_repeats = 1`。数据集层的 `repeat_by_folder_name` 默认关闭，启用后 `N_concept` 的 N 覆盖子集重复数。80 张城市和 20 张飞行员图按上例每轮展示 1×80 + 4×20 = 160 次。`0_unused` 会排除其中的图。关闭时前缀只是文件名的一部分，检查日志实际计数。

Danbooru 标签依次写元信息、角色、作品、画师、一般特征。固定触发词，写出可变服装，再用自然语言补动作关系。自动标注后逐人检查。用 `parse_caption` 保留位置子句和 OCR 引文中的逗号。

```text
safe, 2girls, kitepilot, skyport, red jacket. On the left, kitepilot, blue eyes. English text reads as "Go, now".
```

### 按需运行整理步骤

原生 `anime_tools` 面板提供 11 个步骤。支持试运行的步骤建议先预览报告。

| 步骤 | 操作与验收 |
| --- | --- |
| 1 · `resize` | 先检查裁剪范围，再生成工作副本。 |
| 2 · `autotag` | 补缺失标注，覆盖手工标签前核对人名。 |
| 3 · `position` | 主体重叠时复核左右归属。 |
| 4 · `correct` | 审阅纠错结果，保留刻意拼写。 |
| 5 · `drop_groups` | 按组删除无关标签，用 `keep_tags` 保护触发词。 |
| 6 · `audit` | 判断多视图是否为同一角色。 |
| 7 · `ocr` | 将引文逐字对照画面。 |
| 8 · `groups` / `build_groups` | 分组后人工复核再排除近似图。 |
| 9 · `masks_sam` | 检查发丝和手指的 SAM3 边缘。 |
| 10 · `masks_merge` / `merge_masks` | 合并后核对前景黑白方向。 |
| 11 · `export` | 发布旁文件，回写前备份主标注。 |

![选择整理步骤并填写 anime_tools 任务参数](/guide/03b-curation-stages.png)

最后点击**导出工作区**。需要单独使用工具时，再点**打开外部面板**。

## 4. 预处理与自由分桶

[进入预处理](/preprocess)。在 `512 / 768 / 896 / 1024 / 1280 / 1536` 中选择一个或多个 `target_res` 档位。自由分桶尽量保留原图宽高比。用九点裁剪锚点指定要保留的区域，预览分桶分布，重点检查长图和宽图。

```diagram
anima-pipeline
```

按需开启 GPU 标注选项。`caption_autotag` 补齐缺失标注，`caption_position_clauses` 添加位置描述，`caption_ocr` 识别画面文字。保存并运行后，在控制台检查跳过的步骤。

![分辨率档位、裁剪设置与 GPU 标注开关](/guide/04-preprocess.png)

已有有效结果的步骤可用 `--skip` 跳过。移除分辨率档位后，先用 `--reconcile` 列出过期缓存。核对路径后再决定是否启用 `--delete`。单独检查不会删除文件。

```bash
make preprocess ARGS="--skip ocr"
make preprocess ARGS="--reconcile"
```

沿同一文件名核对产物。以 `sky.png` 为例，检查 `post_image_dataset/resized/sky.txt` 和 `post_image_dataset/lora/` 下的下列文件。改标注需重跑 TE，改裁剪还要更新潜变量、蒙版和 PE 特征。重建前备份手工标注。

```text
sky_1024x1024_anima.npz
sky_anima_te.safetensors
sky_anima_pe.safetensors  (REPA)
```

### Free-fit · `torch.compile`

| `target_res` | 令牌基准 | Free-fit | `--compile_seq_bands` |
| --- | --- | --- | --- |
| 512 | 1008, 1024 | 983–1050 | 1 |
| 768 | 2160 | 2106–2214 | 1 |
| 896 | 3000, 3024 | 2925–3100 | 1 |
| 1024 | 4032, 4200 | 4032–4200 | 1 |
| 1280 | 6300 | 6142–6457 | 1 |
| 1536 | 8640 | 8424–8856 | 1 |

每个 16 × 16 图块算一个令牌。按对数面积选择最接近的档，带内允许中间值。开启 `torch_compile` 时自动启用 `compile_dynamic_seq`，图预算依据实际缓存尺寸与样图尺寸。预处理时选档。裁边百分比从上边顺时针填写，如 `2,0,2,0`。九宫格锚点在对齐时保护所选一侧，复核人脸与字幕。

末列为 `--compile_seq_bands` 下每个已用区间的特化图数。未开分带时动态范围覆盖全部实际计数，包括验证、采样与 σ-demote 路线。运行中新增超范围样图可能跳过。

### Masked Loss · CJK Vocab Pack

缩放后用获批的 SAM3 执行 `make mask` 或将对齐的 PNG 导出到 `post_image_dataset/masks/`。主体白色 255，气泡或无关背景黑色 0，训练时启用 `masked_loss`。缺少蒙版时整图参与训练。裁剪变动后重做蒙版。若目标是学排字，保留文字区域。

> [!NOTE]
> `vocab_pack` 为 T5 词嵌入表增加日、韩、中文行。配套使用 JSON 和权重，缓存、训练与推理保持一致。更换包不会更新标注时间戳，按第九章强制重编码。

## 5. 统一训练配置

[打开训练页](/train)。常规 Anima 配置按 `base.toml → presets.toml → methods/<method>.toml → CLI` 依次生效。方法配置会覆盖预设中的同名字段。切换方法后，重新检查批大小和换出的块数。

![适配器、训练配方和对应的 TOML 键名](/guide/05-train.png)

### 保存与启动前检查

先选**适配器**和**训练配方**。在**常用参数**里调整网络秩、缩放系数、输出名称、学习率和轮数。**高级参数**按组折叠。搜索框可跨组查找，输入完整键名会直接定位对应字段。参数来源徽章（`方法` / `预设` / `配方`）始终可见，点**显示说明**可切换展开参数描述文本。要编辑 TOML，先保存表单，再打开**源码**。每条样图提示词占一行，行内逗号会保留。

```toml
sample_prompts = ["a red kite, blue sky", "a red kite, sunset"]
```

保存后执行启动前检查。缓存不全时选**预处理 → 训练**。发现可恢复的检查点时，先核对输出目录再决定是否从头训练。

### 参数字典 · LoRA 基线

`base.toml → presets.toml / user_presets.json → gui-methods/<variant>.toml → CLI`

| 键名 | 值或示例 | 作用与取舍 |
| --- | --- | --- |
| `network_dim` | 32 | 秩。多种姿态都缺细节时再提高，优化器状态也会增大。 |
| `network_alpha` | 128 | 普通缩放比为 128/32 = 4，修改时复查学习率。 |
| `down_init` | `weight_svd` | 用底模奇异向量初始化下投影，对照时固定。 |
| `learning_rate` | 5e-5 | 新姿态很早趋同时下调。 |
| `lr_scheduler` | `constant_with_warmup` | Scheduler 预热后维持学习率，预热结束后比较。 |
| `optimizer_type` | AdamW | Anima 优化器键，续训保留状态。 |
| `max_train_epochs` | 8 | 按重复后样本遍历，比较早期权重判断泄漏。 |
| `gradient_accumulation_steps` | 2 | 单卡批量 1 累积两次，每次更新看两张。 |
| `max_grad_norm` / `clip_mode` | `median` | 固定裁剪用范数上限。本配方按噪声段取近期中位数两倍，逐微批裁剪。 |
| `blocks_to_swap` | 0 | 冻结块换到主存，留意 PCIe 和 RAM。 |
| `gradient_checkpointing` | true | 以重算激活换显存。 |
| `unsloth_offload_checkpointing` | true | 配合检查点将激活卸载到主存。 |
| `int8` | off / fwd / full / stream | 量化冻结线性层，固定批量测速。 |
| `stream` | fp32 / bf16 | 残差精度影响同种子出图，推理保持一致。 |
| `channel_scaling_alpha` | 0.5 | 初始化时平衡输入通道，零关闭。 |
| `torch_compile` | true | 加载适配器后编译，预留预热时间。 |
| `caption_dropout_rate` | 0.1 | 按概率置空标注，训练无条件分支。 |
| `use_shuffled_caption_variants` | true | 使用缓存的乱序标注。 |
| `masked_loss` | false | 确认蒙版对齐后开启。 |
| `sigma_lowres` | false | 先用 `sigma_demote` 生成低分辨率配套缓存。 |

每两轮 `save_every_n_epochs` 另存适配器用于比较。`checkpointing_epochs` 滚动覆盖一份含优化器、Scheduler、随机状态的恢复点。中断后用同一输出续训，查看日志恢复步数。换秩或数据集请用新名字，确认新任务正常再处理旧状态。

## 6. 方法矩阵 · 显存与部署

### 选择方法

| 方法组 | 选择依据 |
| --- | --- |
| LoRA 系列 | 初次训练选 `LoRA` 和标准配方。按时间步控制选 `T-LoRA`。选 `HydraLoRA` 后可在右侧选择全局路由或逐层 MoE。`REPA + AdaLN` 需要 PE 特征，`σ 降分辨率` 需要同图的低分辨率潜变量。 |
| [蒸馏与 Soup](/experimental) | `Turbo 4-step` 使用 DP-DMD 蒸馏。`Seed Soup` 合并不同随机种子的训练结果。 |
| [EasyControl](/easycontrol) | 选择通用 `EasyControl`，或与配对数据对应的任务配置。 |
| 自定义变体 | 克隆配方并指定唯一 ID。使用 LoKr 或 LoHa 时，转到 [MOSS-Image · 训练配置](/moss/train)。 |

### T-LoRA / HydraLoRA / REPA / σ-demote

| 配方 | 收益与代价 | ComfyUI |
| --- | --- | --- |
| LoRA | 轻量基线，无动态路由。 | LoraLoader |
| T-LoRA | 按时间步屏蔽部分秩，显存接近基线。静态权重需对照原生采样。 | LoraLoader / Bake |
| HydraLoRA · Global | 各层共享路由，多专家头增加状态量。 | Anima Adapter Loader |
| HydraLoRA · Per-Layer MoE | 逐层选专家，控制更细，路由与激活开销增加。 | Anima Adapter Loader |
| LoRA · REPA + AdaLN | 用 PE-Spatial 对齐表示并适配归一化调制，增加特征缓存与损失计算。 | LoRA · 核对 AdaLN 键 |
| LoRA · σ-demote | 特定噪声段用低分辨率副本，节省计算但增加磁盘，仍需容纳完整尺寸。 | LoraLoader |

### DP-DMD Turbo · 4-step

在[蒸馏与 Soup](/experimental)选 Turbo，把 CFG 4 教师蒸馏成四步学生。用小提示词集起步，检查锚点、学生秩和迭代数，用未见提示词观察样图。独立训练循环读取分节配置。将学生当 LoRA 加载，用 `--infer_steps 4 --cfg 1.0`，避免二次强引导干扰对照。

```bash
make turbo
make test TURBO=1
```

### ΔW Soup · Seed Soup

![种子融合的三个阶段及本次运行目标](/guide/10-experimental-soup.png)

打开[蒸馏与 Soup](/experimental)中的 ΔW Soup。必填的 `path_pattern` 指向训练子集，如 `kite/*`。填写任务名，基线先留空 `ft_args`，核对匹配图片后再启动多轮训练。

1. `uncond_init` · 可选空标注预热。默认 `no_uncond = true` 跳过，非零 `svd_slice` 时保持跳过。
2. `num_soup = 3` · 固定数据范围和底模，换种子训练普通 LoRA，预留三次训练时间。
3. `ΔW` · 平均实际权重增量，再用 SVD 截断压回适配器。适合种子间波动较大的情况，检查罕见细节是否被抹平。

### EasyControl · 条件图与目标图

![EasyControl 上色任务的配对配置和训练参数](/guide/05b-train-easycontrol.png)

自备对齐图可选通用 [EasyControl](/easycontrol)。条件流通过逐块适配器和 `b_cond` 门控加入自注意力。官方任务先准备配对，抽查方向后一起编码条件、目标 VAE 和文本 TE。按同名文件或任务清单配对，颠倒会学到反向编辑。

| `TASK` | 条件 → 目标 |
| --- | --- |
| `colorize` | 黑白页 → 彩色原图，核对颜色标签 |
| `inpaint` | 遮挡图 → 同构图完整图 |
| `near_twins` | 同画师近似图 → 对齐变体 |
| `phash_edit` | 感知哈希匹配图 → 按指令修改版 |
| `region` | SAM3 色块 → 带位置子句的角色 |
| `sanitize` | 有文字图 → 对应无字版 |
| `subject` | 主体参考 → 同一主体的另一幅图 |
| `subject_edit` | 主体参考 → 修改目标，核对编辑内容 |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize
make easycontrol EASYADAPTER=colorize
```

## 7. 任务队列、显存释放与实时曲线

[打开队列](/queue)，按任务 ID 找到本次训练。关闭浏览器后，`anima_daemon` 仍会继续运行。短暂中断可选**暂停**。需要腾出 GPU 时选**暂停并释放显存**，之后在同一行恢复。

![守护进程任务队列、运行状态与控制按钮](/guide/07-queue.png)

控制台通过 SSE 实时接收日志。损失和学习率（LR）曲线各有刻度，请对齐训练步数查看。要比较多次运行，可[启动 TensorBoard](/tensorboard)。

在 TensorBoard 选日志目录并启动服务。新标签页打开运行记录，按步数对齐标量曲线，检查损失变化是否与学习率变化同步。用完停止查看器，训练任务由队列单独控制。

```diagram
queue-pipeline
```

![新建排队流水线，设置定时启动与独立输出](/guide/07b-queue-pipeline.png)

点**新建排队流水线**。每次选模型线、配方、硬件预设，限定来源并分配独立输出。Anima 勾选 `chain_preprocess`，MOSS 勾选 `chain_cache`。离开前核对 `config_snapshot`。后续表单修改不会改写已提交的配置，磁盘文件仍可变化，请保持数据和缓存稳定。

Anima 预处理成功才提交冻结的 `chain_train`，用 `chained_job_id` 追踪训练日志。MOSS 会依次排入缓存、必要的教师缓存和训练，各命令独立。逐个核对 ID，缓存失败时先暂停队列并检查后续任务。

> [!NOTE]
> `not_before` 接受 `HH:MM` 或 `YYYY-MM-DD HH:MM`。下一个服务器本地时间 23:30 到达后才加入 FIFO 队尾，可能晚于预约时间启动。暂停队列阻止新任务启动，普通任务暂停仍占显存。仅支持的 `train.py` 训练可选释放显存，等待训练端确认。

![控制台按任务筛选的样图与紧凑硬件读数](/guide/11-console-samples-hw.png)

在[队列](/queue)选中任务，在控制台按同一步数对照 Loss 与 LR。切到任务样图，核对文件夹，比较同一提示词在不同轮次的结果。列表为空可能还没有匹配目录，先查出图间隔和日志。采样时也要观察显存。

## 8. 权重合并、烘焙与 SVD 提取

[打开权重工具](/merge)，为结果指定新路径，保留原始文件。

- **烘焙到 DiT** — 选好基座和适配器后检查兼容性。`--allow-partial` 会略过不支持的部分，先确认能接受这些缺失。
- **合并多个 LoRA** — 逐个添加文件并设置倍率，选择求和或加权平均。
- **提取差分 LoRA** — 选定原始和微调后的检查点，先分析权重差异，再指定 SVD 秩并导出。

![DiT 烘焙、多 LoRA 合并和检查点差分提取](/guide/08-merge.png)

### Pixel Head · 固定变量对照

```bash
make test NOLORA=1
make test
make test SPECTRUM=1
make test TURBO=1 PIXEL=1
make gen SPECTRUM=1
make merge ADAPTER_DIR=output/ckpt MULTIPLIER=0.8
```

记录种子、采样器、尺寸、偏移和残差精度。试 Euler、shift 3、20–50 步或四步 Turbo。`PIXEL=1` 替换 VAE 解码，用 `PIXEL_HEAD` 指定权重。Base ×1 原尺寸，v2 更接近 VAE，Sharp 强调边缘，RGBA 预览透明度。×2 宽高翻倍，像素数四倍。

### ComfyUI · UNETLoader / LoraLoader

UNETLoader 选匹配的 DiT，CLIPLoader 选文本权重，接配套 VAE。普通 LoRA 或 T-LoRA 放入 `ComfyUI/models/loras/`，用 LoraLoader 加载。烘焙后的 DiT 直接用 UNETLoader，避免重复叠加。HydraLoRA 保留 `_moe` 伴随文件，用 **Anima Adapter Loader** 自定义节点保留路由，对照 `make test HYDRA=1`。

## 9. 常见问题与显存速查 · OOM

| 显存 | 建议起点 |
| --- | --- |
| 8 GB | `low_vram`，批大小 1，512 档，开启检查点卸载 |
| 12 GB | 批大小 1，768 档，开启梯度检查点 |
| 16 GB | 尝试 896 或 1024 档，观察显存峰值 |
| 24 GB+ | 从 1024 档开始，每次只提高批大小或分辨率中的一项 |

> [!WARNING]
> 样图全黑时，检查文本编码器（TE）的输出是否被截短。Anima 在训练和推理时都需要补齐到最大长度。修正后重新生成缓存。

更换或禁用中日韩词表包不会改变标注文件的时间戳。请使用与推理相同的词表，强制重建 TE 缓存。

```bash
make preprocess-te ARGS="--only te"
```

若 `anime_tools` 提示导出结果过期，先保存标注、重新生成过期的标注变体，再导出工作区并执行预处理。

| 症状 | 排查顺序 |
| --- | --- |
| OOM | 关其他出图 → 批量 1 → 检查点 → 卸载或换块 → 降档重建。单独检查样图尺寸。 |
| Black / CJK | 恢复最大补齐与词表包，重建 TE，测试裸底模。 |
| `torch.compile` | 反复重编译时查动态序列、样图尺寸和旧档缓存。 |
| HF 401 / 403 | 查主机令牌和同一账号授权，仅重试缺项。 |
| Export | 保存、导出、检查缩放目录标注，重建 TE。 |
| Disk < 30 GB | 核对挂载点，归档旧样图，保留恢复点后重试。 |
