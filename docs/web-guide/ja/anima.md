# KoHaKuFurnace · 基本ルールブック I · Anima LoRA 完全ガイド

まずは画像を数枚と、比較用のプロンプトを一つ用意します。保存した重みを読み込み、サンプルを再現できたら画像を増やしましょう。

## 1. ワークベンチと軽量版

[ワークベンチを開き](/)、上部の **Anima | MOSS | Qwen** で **Anima** を選ぶと、サイドバーが共通ワークフロー（データ整理、前処理、学習設定、[テスト生成](/test)、拡張機能）に切り替わります。ハードウェアのプリセットを選び、好みに合わせてダークとライトを切り替えます。上部の**コンソール**を選ぶと、画面下にログが表示されます。

![ダークテーマの Anima ワークベンチと各作業へのショートカット](/guide/01-workbench.png)

> [!TIP]
> 軽量版（Lite Web Mode）では、PyTorch を入れる前に全設定の編集、TOML の検証、バケットのプレビュー、ローカルモデルの確認ができます。

![ホストと GPU の状態、準備状況の件数](/guide/01c-telemetry.png)

[ホーム](/)では GPU 使用率と VRAM 占有量を別々に読みます。メモリが埋まったまま使用率がゼロなら CPU での復号やディスク待ちを確認します。最大バッチで温度と電力を記録し、退避を増やす前に RAM とスワップを確認します。スワップが増え続ける場合は同時に扱う量を減らします。作業用とモデル用が同じマウント先なら空き容量は共通です。

準備状況には画像、Anima 潜在表現、TE、PE、MOSS / Qwen キャッシュ、導入済みファイルの件数が並びます。ゼロの欄から抜けた工程を探します。解像度別に潜在表現が複数ある場合もあり、件数だけではキャプションの鮮度を判断できません。

![系統ごとのハードウェアプリセット管理](/guide/09-preset-manager.png)

**ハードウェアプリセットの管理**で系統と既定値を確認します。Anima で 16 GB 以上なら `default`、少なければ勾配チェックポイントと Unsloth 退避を使う `low_vram` から試します。独自の名前を付け、項目や追加の JSON を保存し、上部で選択します。レシピ変更後に適用値を確認します。

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

項目説明の ExplainFloat をタイトルでドラッグし、値を見ながら訳名と TOML キーを照合します。Esc またはページ移動で消えます。[設定](/settings)で言語を切り替えます。

## 2. モデルと空き容量の確認

[モデル一覧](/models)で空き容量を確認します。**30 GB** を下回るとメーターが琥珀色になります。キャッシュとチェックポイントの分も確保してください。Hugging Face のトークンはオフラインで検出します。SAM3 など利用制限のあるモデルは、アクセス申請を済ませてからサーバーで `hf auth login` を実行します。

![空き容量とトークンの検出結果、展開した Anima パック](/guide/02-models.png)

モデル系列を選び、すべて、導入済み、未導入、アクセス制限付きのいずれかに絞ります。パックを展開して個別に選ぶか、パックの**不足分のみダウンロード**を選び、確認画面で対象を確認します。一覧を見ただけでダウンロードが始まることはありません。

### ComfyUI · `models_root` · `asset_paths`

[モデル](/models)で各サブフォルダーの親をルートに指定します。ComfyUI の既存ファイルならパックを展開し、該当行に `.safetensors` の実ファイル名まで指定します。フォルダー項目はディレクトリを指定し、更新後にパスとサイズを確認します。個別指定が優先され、消すとルート設定に戻ります。

> [!WARNING]
> CLI 用の任意のシンボリックリンクは `models/` からルートへの接続だけです。確認前に両端を調べ、実ディレクトリと競合したらそのまま残します。個別指定は引き継がれません。

| ファイル | 用途と依存関係 |
| --- | --- |
| DiT · `anima_dit` | Base は 28 層、Anima-2.9B は 40 層です。重みの深さを揃えます。 |
| Qwen3 0.6B · Tokenizer | Tokenizer で分割し、テキストエンコーダーと `llm_adapter` の出力を保存します。 |
| QwenImage VAE | 画像を符号化し、テスト時に復号します。 |
| PE-Core / PE-Spatial | 前者は CMMD 評価用の全体特徴、後者は REPA と分類用の空間特徴です。 |
| SAM3 Soft Prompt | 位置と複数視点の確認で人物検出を補助します。SAM3 本体は要承認です。 |

## 3. 画像の選別とキャプション編集

[データ整理画面](/curation)で元のフォルダーを選び、再スキャンします。ファイル名やパスで検索し、すべて、キャプションあり、なし、除外済み、マスクありの 5 種類で絞り込めます。**除外**しても元画像は残り、**復元**で対象に戻せます。

![ギャラリーで選んだ画像とキャプション編集欄のタグ](/guide/03-curation-gallery.png)

画像を選び、Danbooru タグのチップでタグを追加・削除します。エディターは `parse_caption` で位置を表す節と OCR の引用文を識別し、文中のカンマを保ちます。マスクを重ねて髪の輪郭などを確認し、工程を切り替える前に保存します。

### `num_repeats` · `N_concept`

```text
image_dataset/
  1_city/sky.png
  1_city/sky.txt
  4_pilot/helmet.webp
  4_pilot/helmet.txt
```

単一の題材なら `num_repeats = 1` を維持します。データセットの `repeat_by_folder_name` は既定で無効です。有効にすると `N_concept` の N がサブセットの回数を上書きします。街 80 枚と飛行士 20 枚なら 1×80 + 4×20 = 160 回です。`0_unused` は除外されます。無効時は普通の名前です。ログの件数を確認します。

Danbooru はメタ情報、人物、作品、作者、一般タグの順です。トリガーを統一し、変わる服装は記述し、関係は自然文で補います。自動処理後は人物ごとに確認します。`parse_caption` で位置節や引用内のカンマを保ちます。

```text
safe, 2girls, kitepilot, skyport, red jacket. On the left, kitepilot, blue eyes. English text reads as "Go, now".
```

### 必要な工程を選ぶ

組み込みの `anime_tools` パネルには 11 の工程があります。試行できる工程では先にレポートに目を通します。

| 工程 | 操作と確認点 |
| --- | --- |
| 1 · `resize` | 切り抜きを見てから作業用画像を作ります。 |
| 2 · `autotag` | 欠落分を補い、手動タグの上書き前に名前を確認します。 |
| 3 · `position` | 人物が重なる場合の左右を照合します。 |
| 4 · `correct` | 意図した表記が修正されていないか確認します。 |
| 5 · `drop_groups` | 不要な分類を外し、`keep_tags` でトリガーを守ります。 |
| 6 · `audit` | 複数視点の同一人物を確認します。 |
| 7 · `ocr` | 引用と画像内の文字を照合します。 |
| 8 · `groups` / `build_groups` | 類似グループを見てから除外します。 |
| 9 · `masks_sam` | 髪と指の SAM3 境界を見ます。 |
| 10 · `masks_merge` / `merge_masks` | 結合後に前景の白黒を確認します。 |
| 11 · `export` | 付随ファイルを出力し、書き戻す前に原本を保存します。 |

![anime_tools の工程選択と実行オプション](/guide/03b-curation-stages.png)

作業を終えたら**ワークスペースをエクスポート**します。別画面でツールを使う場合は**外部パネルを開く**を選びます。

## 4. 前処理と自由比率のバケット

[前処理を開き](/preprocess)、`target_res` に `512 / 768 / 896 / 1024 / 1280 / 1536` から一つ以上の解像度を指定します。Free-fit は元の縦横比をできるだけ保ちます。切り抜きの基準点を 9 か所から選び、バケット分布のプレビューで特に縦長・横長の画像を確認します。

```diagram
anima-pipeline
```

GPU を使う処理は個別に選べます。キャプションのない画像には `caption_autotag`、位置の説明には `caption_position_clauses`、画像内の文字には `caption_ocr` を有効にします。保存して実行し、コンソールでスキップされた工程を確認します。

![解像度の選択、切り抜きの設定、GPU を使うキャプション処理](/guide/04-preprocess.png)

結果が最新の工程だけを `--skip` で省きます。解像度を一覧から外したら、`--reconcile` で古いキャッシュを確認します。削除する場合はパスを確認してから `--delete` を有効にします。

```bash
make preprocess ARGS="--skip ocr"
make preprocess ARGS="--reconcile"
```

例として `sky.png` なら `post_image_dataset/resized/sky.txt` と `post_image_dataset/lora/` 内の次のファイルを確認します。文の変更は TE、切り抜きの変更は潜在表現、マスク、PE も更新します。手動編集した文は事前に保存します。

```text
sky_1024x1024_anima.npz
sky_anima_te.safetensors
sky_anima_pe.safetensors  (REPA)
```

### Free-fit · `torch.compile`

| `target_res` | トークン基準値 | Free-fit | `--compile_seq_bands` |
| --- | --- | --- | --- |
| 512 | 1008, 1024 | 983–1050 | 1 |
| 768 | 2160 | 2106–2214 | 1 |
| 896 | 3000, 3024 | 2925–3100 | 1 |
| 1024 | 4032, 4200 | 4032–4200 | 1 |
| 1280 | 6300 | 6142–6457 | 1 |
| 1536 | 8640 | 8424–8856 | 1 |

16 × 16 が 1 トークンです。対数面積が近い帯を選び、中間の値も使います。`torch_compile` で `compile_dynamic_seq` が有効になり、実際のキャッシュとサンプルの解像度から予算を決めます。前処理で帯を選び、余白率を上から時計回りに `2,0,2,0` のように指定します。9 点の基準で残す側を選び、顔と字幕を確認します。

最後の列は `--compile_seq_bands` 使用時の帯別グラフ数です。無効なら検証、生成、σ-demote を含む実際の範囲をまとめます。途中で追加した範囲外の寸法は省かれる場合があります。

### Masked Loss · CJK Vocab Pack

リサイズ後に承認済みの SAM3 で `make mask` を実行するか、位置を合わせた PNG を `post_image_dataset/masks/` に出力します。人物を白 255、吹き出しや背景を黒 0 にして `masked_loss` を有効にします。マスクがない画像は全体で学習します。切り抜き変更時は作り直します。文字を学ぶなら文字も白く残します。

> [!NOTE]
> `vocab_pack` は T5 の表に日韓中の語彙を追加します。JSON と重みを対で使い、TE 処理、学習、生成で統一します。変更は更新日時に出ないため、第 9 章の手順で再符号化します。

## 5. 学習設定をまとめて調整する

[学習画面](/train)で通常の Anima 設定を確認します。適用順は `base.toml → presets.toml → methods/<method>.toml → CLI` です。手法ごとの設定がプリセットに優先するので、手法を変えたらバッチサイズと退避するブロック数を見直します。

![アダプター、学習レシピ、各項目の TOML キー](/guide/05-train.png)

### 保存と事前チェック

**アダプター**と**学習レシピ**を選びます。**基本設定**でランク、アルファ、出力名、学習率、エポック数を指定します。**詳細設定**はグループごとに開閉できます。検索欄にキーをすべて入力すると該当する項目だけが表示されます。値の出所バッジは常に表示され、**説明を表示**で項目の説明文を切り替えられます。フォームを保存してから**ソース**で TOML を編集してください。サンプル用プロンプトは 1 行に 1 件入力します。行内のカンマはそのまま残ります。

```toml
sample_prompts = ["a red kite, blue sky", "a red kite, sunset"]
```

保存後に事前チェックを実行します。キャッシュが足りなければ**前処理 → 学習**を選びます。再開可能なチェックポイントが見つかったら、新規に始める前に出力先を確認します。

### パラメーター辞典 · LoRA 基準

`base.toml → presets.toml / user_presets.json → gui-methods/<variant>.toml → CLI`

| キー | 値または例 | 効果と注意点 |
| --- | --- | --- |
| `network_dim` | 32 | ランクです。複数の姿勢で細部が不足する場合に上げます。状態量も増えます。 |
| `network_alpha` | 128 | 通常の倍率は 128/32 = 4。変更時は学習率も確認します。 |
| `down_init` | `weight_svd` | ベースの特異ベクトルで初期化し、比較時は固定します。 |
| `learning_rate` | 5e-5 | 早期に構図が固まれば下げます。 |
| `lr_scheduler` | `constant_with_warmup` | Scheduler が学習率を上げた後、一定に保ちます。 |
| `optimizer_type` | AdamW | Anima の最適化手法。再開時は状態を保ちます。 |
| `max_train_epochs` | 8 | 反復込みの周回数。早い保存分と比較します。 |
| `gradient_accumulation_steps` | 2 | 単一 GPU でバッチ 1 なら 2 枚で更新します。 |
| `max_grad_norm` / `clip_mode` | `median` | 固定時はノルム上限、ここではノイズ帯別の中央値の 2 倍で小バッチごとに制限します。 |
| `blocks_to_swap` | 0 | 固定層を RAM に移し、転送量を確認します。 |
| `gradient_checkpointing` | true | 再計算でピークを下げます。 |
| `unsloth_offload_checkpointing` | true | チェックポイントを主記憶に退避します。 |
| `int8` | off / fwd / full / stream | 固定線形層の量子化。バッチを揃えて測ります。 |
| `stream` | fp32 / bf16 | 残差精度で絵が変わるため生成と揃えます。 |
| `channel_scaling_alpha` | 0.5 | 初期化時に入力チャンネルを均し、0 で無効にします。 |
| `torch_compile` | true | 読み込み後にコンパイルします。初回の時間を見込みます。 |
| `caption_dropout_rate` | 0.1 | 一定割合を空文にして CFG に備えます。 |
| `use_shuffled_caption_variants` | true | 保存済みの並べ替え版を使います。 |
| `masked_loss` | false | マスク確認後に有効にします。 |
| `sigma_lowres` | false | `sigma_demote` で低解像度版を先に作ります。 |

2 周ごとに `save_every_n_epochs` が比較用の重みを残します。`checkpointing_epochs` は最適化、Scheduler、乱数を含む再開状態を上書きします。同じ出力で再開し、ログのステップを確認します。ランクやデータを変える場合は別名にして旧状態を残します。

## 6. 手法別のメモリと導入先

### 手法を選ぶ

| グループ | 選び方 |
| --- | --- |
| LoRA 系列 | 最初は `LoRA` と標準レシピを選びます。時間ステップに応じた制御には `T-LoRA` を使います。`HydraLoRA` では右側で全層共通と層別 MoE を切り替えられます。`REPA + AdaLN` には PE 特徴量、`σ 低解像度化` には同じ画像の低解像度の潜在表現が必要です。 |
| [蒸留と Soup](/experimental) | `Turbo 4-step` は DP-DMD で蒸留します。`Seed Soup` はシードを変えて学習した結果を合成します。 |
| [EasyControl](/easycontrol) | 汎用の `EasyControl` か、用意した画像ペアに合うタスクを選びます。 |
| カスタム設定 | レシピを複製し、固有の ID を付けます。LoKr と LoHa は [MOSS-Image · 学習設定](/moss/train) で使えます。 |

### T-LoRA / HydraLoRA / REPA / σ-demote

| レシピ | 利点と負担 | ComfyUI |
| --- | --- | --- |
| LoRA | 軽量で動的な経路選択はありません。 | LoraLoader |
| T-LoRA | 時刻別にランクを制限します。メモリは同程度で、静的出力と比較します。 | LoraLoader / Bake |
| HydraLoRA · Global | 全層で経路を共有し、複数のヘッド分の状態が増えます。 | Anima Adapter Loader |
| HydraLoRA · Per-Layer MoE | 層別に専門家を選ぶため、ルーターと中間値が増えます。 | Anima Adapter Loader |
| LoRA · REPA + AdaLN | PE-Spatial に表現を合わせ正規化の変調を学習します。特徴保存と損失計算が増えます。 | LoRA · AdaLN キーを照合 |
| LoRA · σ-demote | 特定ノイズ域だけ小さい画像で計算を減らします。保存量が増え最大解像度も必要です。 | LoraLoader |

### DP-DMD Turbo · 4-step

[蒸留と Soup](/experimental)の Turbo で CFG 4 の教師を 4 ステップの生徒に蒸留します。少数のプロンプトでアンカー、ランク、反復数を確認し、未使用の文で評価します。専用のセクション設定で動きます。保存した LoRA は `--infer_steps 4 --cfg 1.0` で読み込み、強い誘導の重複を避けます。

```bash
make turbo
make test TURBO=1
```

### ΔW Soup · Seed Soup

![シード合成の工程と今回の実行対象](/guide/10-experimental-soup.png)

[蒸留と Soup](/experimental)で ΔW Soup を開き、必須の `path_pattern` に対象の `kite/*` などを指定します。名前を付け、初回は `ft_args` を空欄にします。複数回の学習前に対象を確認します。

1. `uncond_init` · 空文での初期化は任意です。既定の `no_uncond = true` で省きます。`svd_slice` が非ゼロなら省きます。
2. `num_soup = 3` · 同じベースと範囲でシードを変え、通常の LoRA を 3 本学習します。
3. `ΔW` · 実際の重み差分を平均し SVD で低ランクに戻します。シード間の差が大きい場合に使い、希少な特徴を確認します。

### EasyControl · 条件と正解のペア

![EasyControl の着色タスクと学習設定](/guide/05b-train-easycontrol.png)

自前のペアは汎用 [EasyControl](/easycontrol) を使います。条件は各層のアダプターと `b_cond` ゲートで自己注意に入ります。タスク別にペアを作り、向きを確認して条件と正解の VAE、TE を処理します。同名かマニフェストで対応させます。逆にすると逆の編集を学びます。

| `TASK` | 条件 → 正解 |
| --- | --- |
| `colorize` | 白黒ページ → カラー原画、色タグを確認 |
| `inpaint` | マスク済み → 同じ構図の原画 |
| `near_twins` | 同じ作者の類似画 → 対応する差分 |
| `phash_edit` | 知覚ハッシュで対応付けた原画 → 指示どおりの差分 |
| `region` | SAM3 の色領域 → 位置節付きの人物 |
| `sanitize` | 文字入り → 同じ絵の文字なし版 |
| `subject` | 被写体の参照 → 同じ被写体の別画像 |
| `subject_edit` | 人物参照 → 指示した変更後の画像 |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize
make easycontrol EASYADAPTER=colorize
```

## 7. キュー、VRAM の解放と学習曲線

[キュー](/queue)でジョブ ID を選びます。タブを閉じても `anima_daemon` が処理を続けます。短い中断には**一時停止**、別の処理に GPU を使う場合は **VRAM を解放して一時停止**を選び、同じ行から再開します。

![ジョブの状態と操作ボタンが並ぶキュー](/guide/07-queue.png)

コンソールには SSE でログが届きます。損失と学習率（LR）は目盛りが異なるので、同じステップで読み比べます。複数の実行結果は [TensorBoard を起動](/tensorboard)して比較できます。

TensorBoard でログ先を選び起動します。別タブでステップを揃え、損失が変化した時点の学習率を確認します。表示を止めても学習はキューで管理できます。

```diagram
queue-pipeline
```

![新規パイプラインで開始時刻と出力先を指定](/guide/07b-queue-pipeline.png)

**新規パイプライン**で系統、レシピ、プリセットを選び、対象を絞って別の出力先を付けます。Anima は `chain_preprocess`、MOSS は `chain_cache` を有効にし、`config_snapshot` を確認します。後からフォームを編集しても投入時の設定は維持されます。画像やキャッシュ自体は固定されないため変更を控えます。

Anima は前処理成功後に保存済みの `chain_train` を投入します。ログは `chained_job_id` から追います。MOSS はキャッシュ、必要な教師処理、学習を別々に順番に登録します。各 ID を確認し、失敗したらキューを止めて後続を点検します。

> [!NOTE]
> `not_before` は `HH:MM` または `YYYY-MM-DD HH:MM` です。次のサーバー現地時刻 23:30 に FIFO の末尾へ加わるため、先行分だけ開始が遅れます。キュー停止は新規開始を保留します。通常のジョブ停止では VRAM が残ります。対応する `train.py` で解放を選び、応答を待ちます。

![ジョブ別サンプルと小型のハードウェア表示](/guide/11-console-samples-hw.png)

[キュー](/queue)でジョブを選び、コンソールで同じステップの Loss と LR を読みます。サンプルのフォルダーを確認し、同じプロンプトをエポックごとに比べます。一覧が空なら対応フォルダーができているか、生成間隔とログを確認します。生成中の VRAM も記録します。

## 8. 重みの統合と SVD による抽出

[統合ツール](/merge)で新しい出力先を指定し、元の重みを残します。

- **DiT に焼き込む** — ベースとアダプターを選び、互換性を確認します。`--allow-partial` は未対応部分を省くため、省略箇所を確認してから使います。
- **複数の LoRA を合成** — ファイルごとに倍率を設定し、和か加重平均を選びます。
- **差分を抽出** — 元のチェックポイントと調整済みのものを選びます。差分を分析して SVD のランクを決め、LoRA を書き出します。

![DiT への焼き込み、LoRA の合成、チェックポイントの差分抽出](/guide/08-merge.png)

### Pixel Head · 条件を揃えた比較

```bash
make test NOLORA=1
make test
make test SPECTRUM=1
make test TURBO=1 PIXEL=1
make gen SPECTRUM=1
make merge ADAPTER_DIR=output/ckpt MULTIPLIER=0.8
```

シード、サンプラー、寸法、シフト、残差精度を記録します。Euler の shift 3 で 20～50 ステップか Turbo 4 ステップを試します。`PIXEL=1` で VAE 復号を替え、`PIXEL_HEAD` で指定します。×1 は等倍、v2 は VAE 寄り、Sharp は輪郭強調、RGBA は透過用です。×2 は画素数が 4 倍です。

### ComfyUI · UNETLoader / LoraLoader

UNETLoader に DiT、CLIPLoader にテキスト重み、対応する VAE を指定します。LoRA と T-LoRA は `ComfyUI/models/loras/` に置き LoraLoader で読み込みます。焼き込み後は UNETLoader だけで二重適用を避けます。HydraLoRA は `_moe` も揃え、専用の **Anima Adapter Loader** で経路を保ち、`make test HYDRA=1` と比べます。

## 9. トラブル対策と VRAM の目安 · OOM

| VRAM | 最初に試す設定 |
| --- | --- |
| 8 GB | `low_vram`、バッチ 1、512、チェックポイントのオフロード |
| 12 GB | バッチ 1、768、勾配チェックポイントを有効化 |
| 16 GB | 896 または 1024 でピーク使用量を確認 |
| 24 GB+ | 1024 から始め、バッチサイズと解像度を一つずつ上げる |

> [!WARNING]
> 真っ黒な画像が出たら、テキストエンコーダー（TE）の出力が切り詰められていないか確認します。Anima は学習時も推論時も最大長までのパディングが必要です。修正後にキャッシュを作り直します。

CJK 語彙パックを変更・無効化しても、キャプションの更新日時は変わりません。推論時と同じ語彙設定で TE キャッシュを再作成します。

```bash
make preprocess-te ARGS="--only te"
```

`anime_tools` で書き出し結果が古いと表示されたら、編集を保存し、古いキャプションのバリエーションを再生成します。もう一度書き出してから前処理に進みます。

| 症状 | 対処順 |
| --- | --- |
| OOM | 他の生成を止め、バッチ 1、再計算、退避、低解像度で再作成の順です。サンプル寸法も確認します。 |
| Black / CJK | 最大長と語彙を戻し TE 再作成後にベース単独で確認します。 |
| `torch.compile` | 再コンパイル時は動的長、サンプル寸法、旧帯を調べます。 |
| HF 401 / 403 | ホストのトークンと同じアカウントの承認を確認します。 |
| Export | 保存、出力、リサイズ先の確認、TE 再作成の順です。 |
| Disk < 30 GB | 保存先を確認し、古いサンプルを移して再開状態を残します。 |
