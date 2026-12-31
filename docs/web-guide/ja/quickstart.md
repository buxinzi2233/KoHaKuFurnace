# KoHaKuFurnace · クイックスタートガイド · 初めての LoRA

> [!NOTE]
> 画像と重みを用意したら、10 分でジョブの投入を目指します。ダウンロード、符号化、コンパイル、学習の時間は別です。片方の手順を選び、ジョブ ID と比較用プロンプトを残します。

## 1. 60 秒で系統を選ぶ

| 選ぶ基準 | Anima | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 素材 | Danbooru + `.txt` | Layout-JSON / `text` | 自然言語 `.txt` |
| 初回の目的 | キャラクター、タグ指定、漫画のマスク | 画風転写、配置、画像ペアの編集 | 自然言語の高精度再現と A/B 倍率比較 |
| VRAM | 8–12 GB · `low_vram` | 12–16 GB · int8 | 12–24 GB · `qwen_auto` スワップ |
| アダプター | LoRA / T-LoRA / HydraLoRA / EasyControl | LoRA / LoKr / LoHa | LoRA / LoKr / LoHa |
| 利用先 | ComfyUI · Anima DiT | ComfyUI · MOSS-Image | Diffusers / ComfyUI · Qwen-Image-2.1 |

生成に使うベースを先に決めます。3 系統とも共通の Kohaku Gems ワークフロー（ワークベンチ → データ整理 → 前処理 → 学習設定 → テスト生成）と [データ整理](/curation) を共用でき、キャッシュと LoRA は各モデルごとに作成します。ペアがある場合は [EasyControl](/easycontrol) か [MOSS i2i](/moss/i2i) を参照してください。

## 2. 5 分で作業環境と重みを確認

> [!TIP]
> 軽量版（Lite Web Mode）では、PyTorch を入れる前に全設定の編集、TOML の検証、バケットのプレビュー、ローカルモデルの確認ができます。

初回は Python 3.13、uv、Node.js、pnpm を用意し、リポジトリのルートで次のコマンドを実行します。`make sync` は選択済みの PyTorch 構成を維持します。

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
make gui
```

`http://127.0.0.1:7865/` を開き、左上の **KoHaKuFurnace** の下でモデルを選びます。画面が狭い場合はメニューを開きます。次回からは `make gui` で起動します。画面の更新後は依存関係を入れ直して再ビルドします。ジョブの投入前に GPU とデーモンを確認します。

![ダークテーマの Anima ワークベンチと各作業へのショートカット](/guide/01-workbench.png)

![ホストと GPU の状態、準備状況の件数](/guide/01c-telemetry.png)

[ホーム](/)では GPU 使用率と VRAM 占有量を別々に読みます。メモリが埋まったまま使用率がゼロなら CPU での復号やディスク待ちを確認します。最大バッチで温度と電力を記録し、退避を増やす前に RAM とスワップを確認します。スワップが増え続ける場合は同時に扱う量を減らします。作業用とモデル用が同じマウント先なら空き容量は共通です。

準備状況には画像、Anima 潜在表現、TE、PE、MOSS キャッシュ、導入済みファイルの件数が並びます。ゼロの欄から抜けた工程を探します。解像度別に潜在表現が複数ある場合もあり、件数だけではキャプションの鮮度を判断できません。

![空き容量とトークンの検出結果、展開した Anima パック](/guide/02-models.png)

### ComfyUI · `models_root` · `asset_paths`

[モデル](/models)で各サブフォルダーの親をルートに指定します。ComfyUI の既存ファイルならパックを展開し、該当行に `.safetensors` の実ファイル名まで指定します。フォルダー項目はディレクトリを指定し、更新後にパスとサイズを確認します。個別指定が優先され、消すとルート設定に戻ります。

> [!WARNING]
> CLI 用の任意のシンボリックリンクは `models/` からルートへの接続だけです。確認前に両端を調べ、実ディレクトリと競合したらそのまま残します。個別指定は引き継がれません。

Anima では DiT、Qwen3 0.6B、VAE、語彙パック、MOSS では Base と int8 ファイル 2 個を確認します。不足分だけを選びます。制限付きモデルには承認とホスト上の `hf auth login` が必要です。

![系統ごとのハードウェアプリセット管理](/guide/09-preset-manager.png)

**ハードウェアプリセットの管理**で系統と既定値を確認します。Anima で 16 GB 以上なら `default`、少なければ勾配チェックポイントと Unsloth 退避を使う `low_vram` から試します。独自の名前を付け、項目や追加の JSON を保存し、上部で選択します。レシピ変更後に適用値を確認します。

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

## 3. 10 分で Anima の学習を投入

1. `image_dataset/` に寄りと全身を混ぜた 15～40 枚と同名のキャプションを置きます。学習にない場面をテスト用に決めます。
2. [整理](/curation)で再スキャンし、重複を除外して不足タグを補います。トリガーを統一して保存し、ワークスペースを書き出します。変更後は再度書き出します。
3. [前処理](/preprocess)で解像度を一つ選び、横長画像の切り抜きを確認します。文字がなければ OCR を切り、保存して実行します。VAE と TE の完了を確認します。
4. [学習](/train)で LoRA、出力名 `kite_a`、ランク 32 を選び、下の 2 行を入力して保存し事前確認します。キャッシュが揃えば学習開始です。工程 3 と 4 をまとめる場合は**前処理 → 学習**だけを押します。学習後は Anima [テスト生成](/test) でそのまま結果を確認できます。

文中のカンマを保ち、1 行に 1 件入力し、`kitepilot` を実際のトリガーに替えます。投入前に `sample_every_n_epochs = 2` とし、2 周目と 4 周目を比べます。生成寸法も選んだ帯に合わせます。

```text
kitepilot, red jacket, close-up, cloudy sky
kitepilot, full body, walking through snow
```

![ジョブ別サンプルと小型のハードウェア表示](/guide/11-console-samples-hw.png)

[キュー](/queue)でジョブを選び、コンソールで同じステップの Loss と LR を読みます。サンプルのフォルダーを確認し、同じプロンプトをエポックごとに比べます。一覧が空なら対応フォルダーができているか、生成間隔とログを確認します。生成中の VRAM も記録します。

## 4. 10 分で MOSS-Image · キャッシュ → 学習 → テスト

![ライトテーマの MOSS 学習設定と各項目のキー](/guide/06-moss-light.png)

1. 左上で **MOSS** に切り替え、上部で**標準 int8** を選びます。サイドバーの[データ前処理](/moss/preprocess)で `src` に画像とキャプションのフォルダー、`out` に `post_image_dataset/moss/kite`、`caption_format` に `layout_json` を指定します。**サイズをプレビュー**でエンコード寸法を確認し、保存して **前処理を実行**を押します（テキスト修正時はフッターの**テキストキャッシュのみ再生成**を使えます）。
2. キャッシュが完成したら[学習設定](/moss/train)を開きます。初回は Base で、**アダプター**を LoRA に、**学習レシピ**を標準にします。画風には後半の層を使う「選択的」、教師を使う場合は「自己蒸留」を選べます。`cache` を `out` に合わせ、専用の `.safetensors` 出力先を指定して下部の**学習を開始**を押します。
3. 保存後に[テスト生成](/moss/test)を開き、`lora` に重みを指定します。`prompt_format`、`text_encoder`、`prompt_tail` を揃え、シード 42 で**テスト生成を開始**を押します。ギャラリーを更新し、新しいポーズで人物と背景を比べます。

### Qwen-Image-2.1 · キャッシュ → 学習 → A/B テスト

左上で **Qwen** に切り替えると同一フローで進められます。[モデル管理](/models) で `models/qwen_image_2.1`（または `ANIMA_QWEN21_MODEL_DIR`）を確認し、[前処理](/qwen/preprocess) で 32 ピクセル単位のサイズをプレビューして重複ファイル名がないことを確認した後にキャッシュを実行、[学習設定](/qwen/train) で `qwen_auto` プリセット学習を行い、[テスト生成](/qwen/test) の A/B ギャラリーで倍率比較を行います。

> [!WARNING]
> 上部の**ハードウェアプリセット**で int8 または bf16 を選び、学習設定の **VRAM とエンジン**で値を確認します。int8 プリセットを適用すると、テスト生成では自動的に `int8 = "on"`、`blocks_to_swap = 0` になります。LoHa は学習と生成の両方で bf16 を使います。

## 5. 初期値早見表 · ピークは実測で確認

| GPU | Anima · batch 1 | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 8 GB | `low_vram` · 512 | `moss_low_vram` · 512 · TE を先に確認 | `qwen_auto` · 768 · スワップ有効 |
| 12 GB | `low_vram` · 768 | int8 · 768 | `qwen_auto` · 768 / 1024 |
| 16 GB | `default` · 896 / 1024 | int8 · 1024 | `qwen_auto` · 1024 |
| 24 GB+ | `default` · 1024 → 1280 | int8 / bf16 · 1024 | `qwen_auto` · 1024 → 1280 |

> [!TIP]
> 人物は通常の LoRA で衣装と背景を変えます。画風は題材を広げ、作者タグを統一し、MOSS で LoRA と Selective を比較します。細部が毎回同じなら早い時点の重みを試します。

### キューを離れる前に

キューの開始を確認します。Anima は前処理成功後に学習を投入し、MOSS は工程ごとに並びます。失敗時はログ末尾を読んでから再実行します。ブラウザーは再接続できますがホストはスリープさせません。完了後に `output/ckpt/` または `output/ckpt_moss/` のファイル名、文、シードを記録します。

```text
kite_a · seed 42 · 768 × 768
A · base · multiplier 0
B · epoch 2 · multiplier 1
C · epoch 4 · multiplier 1
```

### 基本ルールブック全巻

[I · Anima LoRA](/guidebook?book=anima) · [II · MOSS-Image](/guidebook?book=moss) · [III · Qwen-Image-2.1](/guidebook?book=qwen) · [IV · 構成と CLI 付録](/guidebook?book=architecture)
