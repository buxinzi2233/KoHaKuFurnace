# KoHaKuFurnace · 完全体规则书 III · Qwen-Image-2.1 完全手册

Qwen-Image-2.1 是工作台内置的第三条原生模型线，与 Anima、MOSS-Image 共用同一套 Kohaku Gems 界面、队列调度与「数据标注」工作区，采用 Qwen3-VL 文本编码器与 32 像素对齐潜变量架构。

## 1. 切换到 Qwen-Image-2.1 与本地权重目录

在左侧导航顶部的 **Anima | MOSS | Qwen** 开关中选择 **Qwen**（或通过 `make gui LINE=qwen` / `.venv/bin/python -m gui --mode qwen` 直接启动）。左侧菜单会保持与 Anima、MOSS 完全一致的正向工作流顺序：[工作台](/) → [数据标注](/curation) → [数据预处理](/qwen/preprocess) → [训练配置](/qwen/train) → [测试出图](/qwen/test)。

Qwen-Image-2.1 权重按 Diffusers 标准目录布局读取，不通过打包目录逐文件拆绑，优先按以下顺序解析：

| 优先级 | 来源 | 说明 |
| --- | --- | --- |
| 1 | 表单高级参数 `model_dir` | 仅对当前缓存 / 训练 / 测试阶段生效 |
| 2 | 环境变量 `ANIMA_QWEN21_MODEL_DIR` | 可写在系统环境或仓库根目录 `.env` 中 |
| 3 | 默认目录 `models/qwen_image_2.1/` | 目录下需包含 `model_index.json`、`transformer/`、`text_encoder/`、`vae/`、`scheduler/` |

在[模型管理](/models)顶部可以直接看到 Qwen-Image-2.1 本地权重卡片的探测状态与解析路径；当 `model_index.json` 尚未就绪时，预处理、训练与测试页顶部均会给出琥珀色提示条。

> [!NOTE]
> Qwen-Image-2.1 权重体积较大，守护进程默认将 Qwen 任务的卡死超时（`stall_timeout`）提升至 **900 秒**，避免首次冷加载文本编码器或 Transformer 时被误判超时。

## 2. 缓存编码、32 像素对齐预览与同名防冲突

打开[数据预处理](/qwen/preprocess)。与 Anima 和 MOSS 相同，顶部卡片展示源目录、缓存目录与 6 项扫描统计（源图像、已缓存潜变量、有效文本缓存、已有标注、过期文本缓存、同名图像）。

```diagram
moss-vs-anima
```

![深色主题下的 Qwen-Image-2.1 数据预处理与尺寸预览界面](/guide/12-qwen-preprocess.png)

### 三条核心缓存约定

1. **共享数据整理，纯缓存编码**：`src` 默认指向 `post_image_dataset/resized`，直接复用你在[数据标注](/curation)中整理好的图片与 `.txt` 文本。如需自动打标、OCR 或裁剪整理，先在数据标注页执行并导出。
2. **不裁剪、不补边、32 像素对齐**：`resolution` 表示目标像素面积上限（$\approx \text{resolution}^2$），后端调用 `calculate_dimensions(resolution², w/h)` 保持原图纵横比并将长宽对齐到 **32 的倍数**（确保潜变量令牌数可被 4 整除）。点击「图像与分辨率」分组右侧的**预览编码尺寸**，可在离线状态下直接查看全部图片的分辨率分布条与前后尺寸对比表。
3. **扁平文件名键（严禁重名）**：Qwen 缓存以不含扩展名的文件名 `{stem}` 为键平铺写入 `output/qwen21/cache/`（`{stem}.te.safetensors` 与 `{stem}.latent.safetensors`）。即使图片分布在不同子目录中，只要出现同名文件，页面会显示红色告警并锁定提交按钮，需先重命名冲突文件。

```text
output/qwen21/cache/
  bocchi_001.latent.safetensors   # packed (T, 64) 潜变量
  bocchi_001.te.safetensors       # Qwen3-VL 自然长度嵌入 + mask
```

### 常用与高级参数说明

- **保存缩放图（`save_crops`）**：同时将编码时实际使用的缩放图像落盘，便于肉眼核对清晰度与构图。
- **跳过潜变量编码 / 跳过文本编码 / 覆盖缓存**：日常只修改了 `.txt` 标注时，无需手动改勾选状态，直接点击底部操作栏的**仅重编文本缓存**按钮即可只刷新 TE 缓存（不会改写你已保存的表单勾选项）。
- **高级参数**：可按需指定 `te_blocks_to_swap`（默认按剩余显存自动估算换块数）与 `model_dir`。

> [!WARNING]
> 文本编码器不会对提示词做最大长度补零，每条标注都按自然长度保存；`stale_text`（过期文本缓存）大于 0 时，表示磁盘 `.txt` 修改时间晚于 `.te.safetensors`，请先点一次**仅重编文本缓存**再开始训练。

## 3. 训练配置、适配器与显存换块

打开[训练配置](/qwen/train)。页面结构与 Anima、MOSS 完全一致：顶部卡片选择适配器（`lora`、`lokr`、`loha`）并查看输出路径与说明，中部融合标签卡提供**常用参数 / 高级参数 / 源码**三视图，底部固定操作栏支持保存、加入定时排队、预处理并训练与直接开始训练。

![Qwen-Image-2.1 训练配置与适配器选择界面](/guide/12b-qwen-train.png)

| 参数 | 建议起点 | 作用与注意事项 |
| --- | --- | --- |
| `algo` | `lora`（对比可选 `lokr` / `loha`） | `lora` 支持 `kaiming` 或 `weight_svd` 下投影初始化；`lokr` 可调 `factor` |
| `rank` / `alpha` | `16` / 留空（等于 `rank`） | 单概念角色 `16` 起步即可，画风或大数据集可提升至 `32` |
| `epochs` | `8` | 每轮遍历全部缓存，配合 `save_every` 保留中间检查点用于对照 |
| `blocks_to_swap` | 由顶栏硬件预设 `qwen_auto` 自动决定 | 控制 Transformer 块卸载到主机内存的数量，缓解 12–16 GB 显存压力 |
| `compile_seq` | `bounded` 或 `dynamic` | 因为每张图原比例与文本长度不同，动态编译序列维度可显著加快步速 |

在顶栏**硬件预设**下拉菜单中，可直接切换内置的 Qwen 预设，或打开**管理硬件预设**为 Qwen-Image-2.1 单独创建并保存自定义预设（独立存入 `gui/user_presets.json` 的 `qwen` 分组，不影响 Anima 与 MOSS）。

> [!TIP]
> 首次训练建议先用 `qwen_auto` 预设跑 1 轮确认峰值显存与每步耗时，同时在[控制台](/queue)观察 Loss 曲线与采样结果；如主机内存吃紧，再适度调低 `blocks_to_swap` 或缩小 `resolution`。

## 4. A/B 倍率测试出图与效果对比

训练完成后，打开[测试出图](/qwen/test)。界面与 Anima、MOSS 的测试页完全统一，支持配置 LoRA 权重、提示词、尺寸、步数、种子与输出目录。

- **自然语言提示词优先**：Qwen-Image-2.1 对完整自然语言画面描述响应最好（而非纯逗号堆砌的短标签）。建议用一段结构清晰的主体、服饰、表情、光线与场景句作为固定验证题。
- **A/B 倍率对照（`multipliers`）**：支持在同一种子与同一提示词下一次渲染多个倍率（例如 `0.0` 底模对照 vs `1.0` LoRA 权重）。任务完成后，下方的**近期 Qwen 测试输出**画廊会自动解析 `manifest.json`，把同一提示词的 `×0` 与 `×1` 成对并排展示，点击可打开灯箱原图比对。

```text
An anime illustration of a character in a red jacket standing under soft morning light at a quiet train platform, clean linework, rich atmospheric depth.
```

## 5. 排障清单与 CLI 速查

| 常见现象 | 排查重点 |
| --- | --- |
| 顶部提示模型未就绪 | 检查 `ANIMA_QWEN21_MODEL_DIR` 或 `models/qwen_image_2.1/model_index.json` 是否存在 |
| 预处理按钮被锁定且报红色重名提示 | 源目录子文件夹中存在相同文件名（如 `a/01.png` 与 `b/01.png`），重命名后点**重扫文件** |
| 修改标注后训练效果无变化 | 查看顶部**过期文本缓存**计数，点击底栏**仅重编文本缓存**重新编码 `.te.safetensors` |
| 首次启动耗时较长 | Qwen3-VL 与大型单流 Transformer 冷加载与 `torch.compile` 首次构图需要数分钟，请在控制台观察日志，勿重复提交 |

命令行同样通过 `anima_daemon` 提交（保留 900 秒超时保护）：

```bash
make gui LINE=qwen
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/cache.py --src post_image_dataset/resized --out output/qwen21/cache --resolution 1024"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache --output output/qwen21/qwen21_lora.safetensors --epochs 8"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/generate.py --lora output/qwen21/qwen21_lora.safetensors"
```
