# KoHaKuFurnace · 基本ルールブック II · MOSS-Image 完全ガイド

## 1. MOSS に切り替える

左上で **MOSS** に切り替えます。画像とキャプションが揃っていれば、サイドバーから[データ前処理](/moss/preprocess)、[学習設定](/moss/train)、[テスト生成](/moss/test)の順に進みます。参照画像と正解画像のペアを使う場合は[画像から画像へ (i2i)](/moss/i2i)でタスクを選びます。

![MOSS ワークベンチとサイドバー](/guide/01b-workbench-moss.png)

5B 単一ストリーム DiT では文と画像のトークンが一緒に 42 ブロックを通ります。固定した Qwen3.5-9B で文を、FLUX.2 VAE で画素と潜在表現の変換を扱います。Flow Matching はノイズと画像の間の速度を学び、生成時は Scheduler がノイズの順序を決めます。テキストが通っても最大サンプルで学習を試します。

## 2. モデルファイルと量子化の選択

[モデル一覧](/models)を MOSS に絞ります。`moss-base` には 42 ブロックの 5B シングルストリーム DiT、Qwen3.5-9B テキストエンコーダー（TE）、FLUX.2 VAE、トークナイザーが入っています。既定のプランでは量子化済みの重みも別途確認します。

![Base の構成と個別パス指定](/guide/02b-models-moss.png)

| パック | GB ≈ | 内容と依存関係 |
| --- | --- | --- |
| `moss-base` | 27 | 基本 DiT、TE、VAE、Tokenizer、Scheduler と索引 |
| `moss-sft` | 10.2 | 追加の調整済み DiT。TE、Tokenizer、VAE は Base と共用します。 |
| `moss-dit-int8` | 5 | GPTQ · Base · 252 線形層 |
| `moss-te-int8` | 9.2 | Qwen3.5-9B · W8A8 |
| `moss-te-fp8` | 9.2 | Qwen3.5-9B · float8 → bf16 GEMM |

```bash
make download-model ARGS=moss-base
make download-model ARGS=moss-dit-int8
make download-model ARGS=moss-te-int8
make download-model ARGS=danbooru_tags
```

### `text_encoder` · VRAM / L2

プロジェクトの 16 GB 環境では TE のピークは int8 が 6.5 GiB、bf16 が 13.0 GiB でした。fp8 は bf16 で積を計算し、所要時間は int8 の約 1.7 倍です。両量子化版の bf16 に対する相対 L2 誤差は通常の文で約 4～5%、長い JSON や画像入力で約 10% です。画像は別に固定シードで比べます。

> [!NOTE]
> エンコード時と学習時で読み込む部品が異なるため、ファイル容量だけでは VRAM のピークを予測できません。`text_encoder` を変更したらテキストキャッシュを作り直します。

### ComfyUI · `models_root` · `asset_paths`

[モデル](/models)で各サブフォルダーの親をルートに指定します。ComfyUI の既存ファイルならパックを展開し、該当行に `.safetensors` の実ファイル名まで指定します。フォルダー項目はディレクトリを指定し、更新後にパスとサイズを確認します。個別指定が優先され、消すとルート設定に戻ります。

> [!WARNING]
> CLI 用の任意のシンボリックリンクは `models/` からルートへの接続だけです。確認前に両端を調べ、実ディレクトリと競合したらそのまま残します。個別指定は引き継がれません。

`model_dir` は `MOSS-Image-Base/` と `MOSS-Image-SFT/` の親です。t2i のキャッシュとテストは量子化 TE をカタログから探し `te_file` は指定できません。リンク先でも標準の配置を保ちます。単一ファイルの指定だけでは既定先を探す場合があります。

## 3. 学習設定、レシピとハードウェアプリセット

![ダークテーマのアダプターと学習レシピ](/guide/06b-moss-dark.png)

[学習設定](/moss/train)の左側にある**アダプター**で LoRA、LoKr、LoHa のいずれかを選び、右側の**学習レシピ**で標準、選択的、自己蒸留を選びます。レシピの変更やリセットではアダプターは変わりませんが、ランクと学習率は再確認してください。互換性の警告から該当項目に移動できます。

**基本設定**のネットワーク、パス、学習、サンプル、メモリー関連のグループは Anima と同じ順に並びます。値の出所バッジは常に表示され、**説明を表示**で項目の説明文を切り替えられます。**詳細設定**のグループを開くか、`blocks_to_swap` などのキーで検索します。**ソース**で JSON を編集したら、**JSON を適用**してから保存します。

下部の固定バーから保存や**キューに追加**ができます。新しいデータなら**前処理 → 学習**、キャッシュが最新なら**学習を開始**を選びます。

![ライトテーマの MOSS 学習設定と各項目のキー](/guide/06-moss-light.png)

| ハードウェア設定 | `text_encoder` | Train · `int8` / `stream` | `blocks_to_swap` | `grad_checkpointing` |
| --- | --- | --- | --- | --- |
| 標準 int8 · 12–16 GB | int8 | stream / fp32 | 0 | true |
| 軽量 int8 + 退避 · 8–10 GB | int8 | stream / fp32 | 20 | true |
| 非量子化 bf16 · 24 GB+ | bf16 | off / bf16 | 0 | false |

上部の**ハードウェアプリセット**で int8 または bf16 を選び、学習設定の **VRAM とエンジン**で値を確認します。int8 プリセットを適用すると、テスト生成では自動的に `int8 = "on"`、`blocks_to_swap = 0` になります。LoHa は学習と生成の両方で bf16 を使います。上部では独自の MOSS プリセットも作成できます。省メモリ設定の `act_offload_blocks = 16` は勾配チェックポイントが有効な間は無視されます。

## 4. キャッシュと学習 · LoRA / LoKr / LoHa

### 画像とテキストのキャッシュ

[データ前処理](/moss/preprocess) で入力元と専用の出力先を設定します。キャッシュは 1 階層にまとまり、拡張子を除いたファイル名がキーになります。別のフォルダーにある画像同士でも名前が重ならないようにします。タグをレイアウト JSON に変換する場合は、まず数枚で被写体の位置を確認します。

`src` または `out` を変更したら保存し、**データセットとキャッシュの概要**を更新します。原画像とキャプション付き画像の件数を比べ、潜在表現、最新と更新が必要なテキストキャッシュ、重複ファイル名の件数を確認します。下のカードで解像度、キャプション形式、教師特徴量を設定し、「画像と解像度」右上の**サイズをプレビュー**で 16 ピクセル単位の寸法分布をオフライン確認できます。キャプションのみ修正した場合はフッターの**テキストキャッシュのみ再生成**が便利です。自動タグ付け・OCR・トリミングは全モデル共通の[データ整理](/curation)で先に行います。教師埋め込みについては後述の自己蒸留を参照してください。

プロンプトはパディングせず、実際の長さで個別にエンコードします。VAE の潜在表現は 4 次元の `(B, 128, H/16, W/16)` にまとめます。キャッシュ作成、学習、生成でエンコーダー、キャプション形式、`prompt_tail` を揃えます。

```toml
src = "post_image_dataset/resized/kite"
out = "post_image_dataset/moss/kite"
resolution = 1024
caption_format = "layout_json"
text_encoder = "int8"
prompt_tail = "sure"
```

`resolution` は面積の上限で小画像を拡大しません。768 × 1024 なら画像だけで 48 × 64 = 3072 トークンです。同じ場所の `.moss_latent.safetensors` と `.moss_te.safetensors` を確認します。Qwen の文を埋めると画像位置がずれます。バッチ用の余りは DiT 内でマスクします。

処理後はファイル名と潜在表現の寸法を確認します。形式だけ変えた場合、件数表示では更新不要でもキャッシュ処理で設定を確認します。リンク先の旧キャッシュに書き込まないよう実験ごとに保存先を分けます。

```text
post_image_dataset/moss/kite/
  sky_768x1024.moss_latent.safetensors
  sky.moss_te.safetensors
  sky.moss_vis.safetensors  (Self-distill)
```

### Layout-JSON · `plain_caption_rate`

`layout_json` は Danbooru CSV を使います。メタ情報、人物、作者を分け、位置節は被写体、OCR は文字項目になります。テストは元のタグで `prompt_format` を合わせます。`plain_caption_rate = 0.2` なら対応キャッシュの約 2 割は通常文を使います。自然文だけなら両方 `text` を選べます。文、エンコーダー、`prompt_tail` の変更後は再処理します。生成の `auto` は重みの記録に従います。

### 学習レシピの選択 · Selective / Self-distill

| レシピ | 学習の仕組み |
| --- | --- |
| LoRA | 8 周、ランク 32、alpha 128。Muon、`5e-5`、予熱 5% を比較の基準にします。 |
| Selective · 16 | 画風向けに 21–41 層の 126/252 線形層を使います。`sigma_mu = -2.0` で高ノイズ寄りにし、`up_init = "grad"` で開始前に 160 例の共通勾配方向を求めます。下側はゼロです。 |
| Self-distill · 16 | 毎回 Flow Matching を使い、σ ≥ 0.95 で画像と文を見た Base の誤差が小さい場合のみ教師項を加えます。`distill_gate = true`、学習率 `1e-4` です。 |

> [!TIP]
> Self-distill の投入時に `.moss_vis.safetensors` がないか TE より古いと教師処理が入ります。文の変更後はキャッシュ完了後に学習を投入し、[キュー](/queue)で教師 ID を確認します。

### LoRA / LoKr / LoHa · `algo`

[学習設定](/moss/train)の**アダプター**で `lora` または LyCORIS の `lokr`、`loha` を選びます。LoKr と LoHa には AdamW を使います。LoHa では上部で bf16 プリセットを選び、**VRAM とエンジン**で `int8 = "off"` を確認します。

| `algo` | 設定と制約 |
| --- | --- |
| `lora` | `alpha / rank = 4`。Muon または AdamW。`down_init` は Kaiming 乱数か特異ベクトルです。比較中は最適化手法を固定します。 |
| `lokr` | Kronecker 積と AdamW。`factor` で分割し、`factor = 8`、`rank = 100000` なら大きい因子は密行列で倍率 1 です。int8 対応です。 |
| `loha` | 低ランク差分 2 組の Hadamard 積です。AdamW と bf16 DiT、ランク 16 で色と衣装の混入を確認します。 |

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

30 枚を 8 周、1 回 1 枚で 240 例です。`max_steps = 0` では周回数に従います。`grad_accum` は更新ごとの枚数、`ema_window = 0.1` は重みの移動平均の幅です。保存間隔 0 は最終のみ、生成には正の間隔とプロンプトが必要です。

## 5. テストと高速化、i2i

### テスト画像を比較する

[テスト生成](/moss/test)で `lora` に保存した重みを指定し、プロンプト、シード、サンプリング条件を入力して**テスト生成を開始**を押します。完了後に**最近の MOSS テスト結果**を更新し、サムネイルを拡大して同じ条件の基準画像と比べます。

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

シード、コンパイル、サンプラー、文を揃え倍率 0 と 1 を比較します。CFG 3 は無条件側で 22 番を飛ばす 2 回の計算、CFG 1 は条件側だけです。Euler は別に試します。`output/tests/` の保存先を記録します。

### Spectrum / DAVE / CNS

| 設定 | 一つずつ試す項目 |
| --- | --- |
| Spectrum | 完全な計算の間を予測します。無効と `spectrum_flex_window = 0.5` を比較します。50 ステップの実測で約 2.6 倍速、追加 0.85 GiB でした。細部重視なら 0.25 です。 |
| DAVE | `dave = "auto"` でチャンネル平均を弱め構図を広げます。`dave_strength = 0.3`、`dave_tau = 0.10` で複数のシードの手を確認します。 |
| CNS | ER-SDE 専用。`cns = "auto"` は最寄りの CFG の係数で注入ノイズを調整します。`cns_strength = 1.0` から試します。 |

### ComfyUI · MOSS Toolkit

対応する Qwen3.5 と VAE で MOSS を読み、LoRA を適用します。Layout-JSON は符号化前に **MOSS Caption Helper** の `task = layout` を使います。精度と **KSampler (Spectrum for MOSS)** の条件を揃えます。

### i2i · `pairs.jsonl`

[画像から画像へ (i2i)](/moss/i2i)では Anima の [EasyControl](/easycontrol) と同じくペア画像を使います。タスクを選び、**準備とキャッシュ**を開きます。準備時に `i2i_tasks/` の定義に従って `post_image_dataset/i2i/` にペアを作成します。参照画像と正解画像を確認してキャッシュを作成し、同じ画面で**学習設定**、**テスト生成**の順に進みます。

元の参照画像を出力ギャラリーの横に並べます。例えば線画の着色なら、同じ輪郭をたどり、色のはみ出しや線の変形を確認します。

| `TASK` | ペアの確認 |
| --- | --- |
| カラー化 · `colorize` | 白黒からカラーへ。画像入力と OCR を確認します。 |
| 文字除去 · `sanitize` | 文字を消す前後で姿勢を揃えます。 |
| 文字置換 · `swap_text` | 版を揃え、置換枠と正解 OCR を確認します。 |
| キャラクター参照 · `character_ref` | 別場面で人物を照合し評価用を分けます。 |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize MODEL=moss
```

一覧を使う場合は `stem`、`cond`、`target`、`caption` と相対パスを確認します。着色は準備済みの木を直接読みます。正解の隣の `.moss_ref.safetensors` を確認します。参照分が増えるため i2i の int8 学習案は退避 36、予算 0.07、`int8_save = false` です。タスクごとに確認します。

## 6. Anima と MOSS の違い

```diagram
moss-vs-anima
```

| 項目 | Anima | MOSS-Image |
| --- | --- | --- |
| TE のパディング | 最大長まで埋める | 埋めない |
| 潜在表現 | DiT 内は 5 次元、`T=1` | 4 次元、128 チャンネル |
| 解像度 | 自由比率のバケット、16 px 刻み | 元の比率に合わせ、両辺は 16 の倍数 |
| 設定 | 基本、プリセット、手法、CLI | リクエストの既定値、フラットな TOML、CLI |
| アダプター | LoRA、T-LoRA、HydraLoRA、EasyControl | LoRA、LoKr、LoHa |
| 重み | 深さの合う Anima ベース | 対応する MOSS ベース |
| DiT | 28 / 40 | 42 |
| TE | Qwen3 0.6B | Qwen3.5-9B |
| VAE | QwenImage | FLUX.2 |
| Cache | `post_image_dataset/lora/` | `post_image_dataset/moss/` |
| t2i LoRA | `output/ckpt/` | `output/ckpt_moss/` |
| Loss | `masked_loss` | Flow Matching / Self-distill |

> [!WARNING]
> 2 系列の LoRA の重みには互換性がありません。準備した画像ペアを再利用する場合も、キャッシュ作成とアダプターの学習は系列ごとに行います。

### CLI · メモリの見積もり

表は 16 GB RTX 5070 Ti、1024² で CLI の int8 コンパイル案を測った例です。先頭行は 30 ブロック退避、fp32 残差でホスト側も約 4.4 GiB 固定します。`activation_memory_budget` を下げると再計算が増え、0.1 未満では注意も対象になります。長文や生成の余裕を残します。上部設定とは再計算条件が異なります。

| `activation_memory_budget` | 最大 VRAM | s/step ≈ |
| --- | --- | --- |
| 0.4 | 13 GB | 1.10 |
| 0.1 | 10.78 GB | 1.07 |
| 0.05 | 9.98 GB | 1.16 |

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite_cli.safetensors"
```

既定値の後に `--config` を順に適用し、最後に CLI 引数を優先します。項目は `.venv/bin/python scripts/moss/train.py --help` で確認します。

### OOM · 失敗した工程を特定

| 工程 | 対処 |
| --- | --- |
| TE · bf16 | 両方 int8 に切り替え TE を作り直します。 |
| DiT · 16 GB | 最大例で確認し、コンパイルのみなら退避 36、予算 0.1 を試します。非コンパイル時は再計算を使います。 |
| 8–10 GB | 軽量設定で面積を減らし再処理します。1024²、予算 0.05 の実測でも約 10 GB です。 |
| LoHa | 学習と生成で DiT int8 を切り余裕を確保します。 |
| Test | 再現が弱ければ表記、`text_encoder`、`prompt_tail` と形式を確認します。服が固定されれば早い重みを試します。 |
