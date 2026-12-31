# KoHaKuFurnace · 快速入门守则 · 第一份 LoRA

> [!NOTE]
> 权重与图片齐备后，目标是十分钟内提交首个任务。下载、编码、编译与训练另需时间。选下方一条路线，最后记下任务 ID 与对照提示词。

## 1. 60 秒选定模型线

| 选择依据 | Anima | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 素材 | Danbooru + `.txt` | Layout-JSON / `text` | 自然语言 `.txt` |
| 首轮目标 | 角色、标签控制、漫画蒙版 | 风格迁移、主体布局、配对编辑 | 高语义还原、自然语言构图与 A/B 倍率对照 |
| VRAM | 8–12 GB · `low_vram` | 12–16 GB · int8 | 12–24 GB · `qwen_auto` 换块 |
| 适配器 | LoRA / T-LoRA / HydraLoRA / EasyControl | LoRA / LoKr / LoHa | LoRA / LoKr / LoHa |
| 部署目标 | ComfyUI · Anima DiT | ComfyUI · MOSS-Image | Diffusers / ComfyUI · Qwen-Image-2.1 |

先看最后要在哪个底模上出图。三条模型线共用同一套 Kohaku Gems 正向工作流（工作台 → 数据标注 → 数据预处理 → 训练配置 → 测试出图），可共享[数据标注](/curation)里的图片与标注，各自生成独立缓存并训练 LoRA。已有配对素材可看 [EasyControl](/easycontrol) 或 [MOSS i2i](/moss/i2i)。

## 2. 5 分钟检查工作区与权重

> [!TIP]
> 轻量 Web 模式（Lite Web Mode）无需安装 PyTorch。你可以先编辑完整配置、校验 TOML、预览分桶结果并离线检查本机模型。

从源码首次启动，请先安装 Python 3.13、uv、Node.js 和 pnpm。进入仓库根目录，执行下面的命令。`make sync` 保留选定的 PyTorch 组合。

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
make gui
```

打开 `http://127.0.0.1:7865/`。在左上角 **KoHaKuFurnace** 下方选择模型线。窄屏先打开主导航。后续启动只需 `make gui`；前端有更新时重新安装依赖并构建。提交任务前检查 GPU 和守护进程状态。

![深色 Anima 工作台上的模型切换开关和常用操作](/guide/01-workbench.png)

![主机与 GPU 读数，下方是就绪计数](/guide/01c-telemetry.png)

从[首页](/)依次读数。GPU 利用率反映计算忙闲，显存显示占用。显存已满而利用率为零时，先检查 CPU 解码与磁盘读取。在最大批次观察温度、功耗。增加卸载前记录主机 RAM 与 Swap，用量逐步上涨时减少同时驻留的数据。分别查看工作区与模型盘的剩余空间，同一挂载点只能算一次。

就绪栏依次统计图片、Anima 潜变量、TE、PE、MOSS 缓存与已安装资源。零值可定位漏跑步骤。一张图可能对应多个分辨率的潜变量，数量相等也无法证明标注是最新的。

![展开 Anima 模型包后查看磁盘空间、令牌和安装状态](/guide/02-models.png)

### ComfyUI · `models_root` · `asset_paths`

在[模型目录](/models)把自定义根目录指向含各资源子目录的上层。复用单个 ComfyUI 权重时展开包，在对应行绑定文件，路径含真实 `.safetensors` 文件名。目录型资源则绑定整个文件夹。刷新并核对解析路径、大小。单项绑定优先于根目录，清空该项恢复继承。

> [!WARNING]
> 可选的 CLI 符号链接仅让 `models/` 指向自定义根目录。确认前检查两端，遇到实体目录冲突请保留原目录。链接不会传递单项绑定。

Anima 核对 DiT、Qwen3 0.6B、VAE 和词表包。MOSS 核对 Base 与两个 int8 文件。仅选缺失项并确认清单。受限资源需要账号获批并在主机执行 `hf auth login`。

![管理硬件预设时先选模型线](/guide/09-preset-manager.png)

打开**管理硬件预设**，选对模型线后查看内置值。Anima 在 16 GB 以上可先用 `default`，小显存试 `low_vram` 开启梯度检查点和 Unsloth 卸载。新建预设时填写唯一名称，使用快捷字段或补充 JSON 参数。保存后在顶栏选用，切换配方后复核实际值。

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

## 3. 10 分钟提交 Anima 训练

1. 将 15–40 张不重复的近景和全身图放进 `image_dataset/`，配同名标注。留一个训练中没见过的场景做测试。
2. 在[整理](/curation)重扫，排除重复图并补标签。统一触发词、保存，点**导出工作区**。若显示过期，在最后一次修改后重新导出。
3. 在[预处理](/preprocess)先选一个档位，预览最宽图片的裁剪。无文字可关 OCR。保存并运行，确认 VAE 与 TE 均完成。
4. 在[训练](/train)选 LoRA，输出名 `kite_a`，秩 32，按下例录入两行样图提示词。保存并预检。缓存齐全直接训练。要合并步骤 3、4，点一次**预处理并训练**，避免重复提交。训练完成后可直接打开 Anima [测试出图](/test) 验证 LoRA 效果。

每条提示词单独占一行，保留行内逗号，把 `kitepilot` 换成实际触发词。提交前设 `sample_every_n_epochs = 2`，便于对比第 2 轮和第 4 轮。样图尺寸也要适合所选档位。

```text
kitepilot, red jacket, close-up, cloudy sky
kitepilot, full body, walking through snow
```

![控制台按任务筛选的样图与紧凑硬件读数](/guide/11-console-samples-hw.png)

在[队列](/queue)选中任务，在控制台按同一步数对照 Loss 与 LR。切到任务样图，核对文件夹，比较同一提示词在不同轮次的结果。列表为空可能还没有匹配目录，先查出图间隔和日志。采样时也要观察显存。

## 4. 10 分钟上手 MOSS-Image · 缓存 → 训练 → 测试

![浅色主题下的 MOSS 训练配置与参数键名](/guide/06-moss-light.png)

1. 左上角切到 **MOSS**，顶栏选**默认 int8**。从侧栏打开[数据预处理](/moss/preprocess)，将 `src` 指向带标注的图片目录，`out` 设为 `post_image_dataset/moss/kite`，`caption_format` 选 `layout_json`。可点**预览编码尺寸**先查分辨率分布，保存后点击**运行预处理**（仅改标注时可直接点底栏**仅重编文本缓存**）。
2. 缓存完成后打开[训练配置](/moss/train)。**适配器**选 LoRA，**训练配方**选标准，底模用 Base。**选择性**配方用后半层学画风，**自蒸馏**按需追加教师缓存。将 `cache` 设为上一步的 `out`，指定独立的 `.safetensors` 输出路径，点击底栏的**开始训练**。
3. 权重保存后，打开[测试出图](/moss/test)，在 `lora` 中指定该文件。对齐 `prompt_format`、`text_encoder` 和 `prompt_tail`，固定种子 42，点击**开始测试出图**。刷新图库，对比新姿势下的角色和背景。

### Qwen-Image-2.1 · 缓存 → 训练 → A/B 测试

左上角切到 **Qwen** 后同样按三步推进：先在[模型管理](/models)确认 `models/qwen_image_2.1`（或 `ANIMA_QWEN21_MODEL_DIR`）就绪，在[数据预处理](/qwen/preprocess)预览 32 像素对齐尺寸并确保无同名文件后执行缓存，在[训练配置](/qwen/train)选用 `qwen_auto` 预设训练，最后在[测试出图](/qwen/test)用多倍率 A/B 画廊对照底模与 LoRA 差异。

> [!WARNING]
> 在顶栏的**硬件预设**中选择 int8 或 bf16，在训练配置的**显存与引擎**卡中核对实际值。应用 int8 预设后，测试出图会自动设为 `int8 = "on"`、`blocks_to_swap = 0`。LoHa 训练和测试都要用 bf16。

## 5. 黄金起点速查 · 峰值以实测为准

| GPU | Anima · batch 1 | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 8 GB | `low_vram` · 512 | `moss_low_vram` · 512 · 先测 TE | `qwen_auto` · 768 · 按需换块 |
| 12 GB | `low_vram` · 768 | int8 · 768 | `qwen_auto` · 768 / 1024 |
| 16 GB | `default` · 896 / 1024 | int8 · 1024 | `qwen_auto` · 1024 |
| 24 GB+ | `default` · 1024 → 1280 | int8 / bf16 · 1024 | `qwen_auto` · 1024 → 1280 |

> [!TIP]
> 角色用普通 LoRA，变换衣着与背景。画风用多种主体和统一画师标签，在 MOSS 上对比普通 LoRA 与选择性配方。若不同提示词反复出现相同细节，先比较较早的检查点。

### 离开队列前的核对表

确认队列已启动。Anima 预处理成功后才创建训练任务，MOSS 各阶段分别列出。失败时先查对应任务的日志末尾，避免重复提交。重新打开浏览器会连接守护进程，主机需要保持唤醒。训练结束后在 `output/ckpt/` 或 `output/ckpt_moss/` 核对输出名，连同提示词、种子和检查点一起记录。

```text
kite_a · seed 42 · 768 × 768
A · base · multiplier 0
B · epoch 2 · multiplier 1
C · epoch 4 · multiplier 1
```

### 完全体规则书

[I · Anima LoRA](/guidebook?book=anima) · [II · MOSS-Image](/guidebook?book=moss) · [III · Qwen-Image-2.1](/guidebook?book=qwen) · [IV · 架构与 CLI 附录](/guidebook?book=architecture)
