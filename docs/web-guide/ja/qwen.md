# KoHaKuFurnace · 完全ルールブック III · Qwen-Image-2.1 マニュアル

Qwen-Image-2.1 は、Anima および MOSS-Image と同じ Kohaku Gems 画面・キュー管理・データ整理ワークスペースを共有する第 3 のネイティブモデルラインです。Qwen3-VL テキストエンコーダーと 32 ピクセル単位のネイティブアスペクト潜在表現を採用しています。

## 1. Qwen-Image-2.1 への切替とモデルディレクトリ確認

左上の **Anima | MOSS | Qwen** スイッチで **Qwen** を選択します（コマンドラインからは `make gui LINE=qwen` または `.venv/bin/python -m gui --mode qwen` で直接起動できます）。左ナビゲーションは 3 モデル共通の順方向ワークフローに統一されています：[ワークベンチ](/) → [データ整理](/curation) → [前処理](/qwen/preprocess) → [学習設定](/qwen/train) → [テスト生成](/qwen/test)。

Qwen-Image-2.1 の重みは標準 Diffusers フォルダ構成で解決され、次の優先順で参照されます。

| 優先順 | 指定方法 | 説明 |
| --- | --- | --- |
| 1 | フォームの詳細設定 `model_dir` | 現在のキャッシュ・学習・テスト段階のみを上書き |
| 2 | 環境変数 `ANIMA_QWEN21_MODEL_DIR` | シェル環境またはリポジトリ直下の `.env` に記述 |
| 3 | 既定パス `models/qwen_image_2.1/` | `model_index.json`・`transformer/`・`text_encoder/`・`vae/`・`scheduler/` が必要 |

[モデル管理](/models) には Qwen-Image-2.1 専用のローカル重みカードが表示され、解決パスと準備状態を確認できます。`model_index.json` が見つからない場合は、各 Qwen 画面の上部に警告バナーが表示されます。

> [!NOTE]
> Qwen-Image-2.1 のチェックポイントと Qwen3-VL は大規模なため、バックエンドはすべての Qwen デーモンジョブに `stall_timeout = 900` 秒を設定し、初回ロードや `torch.compile` 構築中の誤タイムアウトを防ぎます。

## 2. キャッシュ生成・32 ピクセルサイズプレビュー・重複防止

[前処理](/qwen/preprocess) を開くと、Anima・MOSS と同一構成の上部概要カードにソースディレクトリ・キャッシュ先・6 種類のスキャン件数（元画像、潜在キャッシュ、有効テキストキャッシュ、キャプション付き、期限切れテキスト、重複ファイル名）が表示されます。

```diagram
moss-vs-anima
```

![ダークテーマの Qwen-Image-2.1 前処理画面とエンコードサイズプレビュー](/guide/12-qwen-preprocess.png)

### キャッシュ設計の 3 原則

1. **共通のデータ整理＋純粋なキャッシュ工程**：`src` の既定値は `post_image_dataset/resized` で、[データ整理](/curation) で準備した画像と修正済み `.txt` をそのまま読み込みます。自動タグ付け・位置記述・OCR・リサイズが必要な場合は先にデータ整理で実行してください。
2. **クロップなし・パディングなし・32 ピクセル単位**：`resolution` は目標画素面積（約 `resolution²`）を指定します。バックエンドは `calculate_dimensions(resolution², w/h)` で元比率を保ったまま縦横を **32 の倍数** に揃えます。「画像と解像度」右上の **サイズをプレビュー** を押すと、オフラインのまま解像度分布バーと変換前後テーブルを確認できます。
3. **フラットなステム管理（同名禁止）**：キャッシュは `output/qwen21/cache/` 直下に `{stem}.te.safetensors` と `{stem}.latent.safetensors` としてフラット保存されます。サブフォルダを跨いで同名ファイルが存在する場合は赤色警告が表示され、名前変更まで実行がロックされます。

```text
output/qwen21/cache/
  bocchi_001.latent.safetensors   # packed (T, 64) 潜在表現
  bocchi_001.te.safetensors       # Qwen3-VL 自然長埋め込み + mask
```

### 主な設定とショートカット

- **縮小画像を保存（`save_crops`）**：潜在表現の作成に使った縮小画像を一緒に書き出し、構図や鮮明さを目視検証できます。
- **潜在をスキップ / テキストをスキップ / キャッシュを上書き**：`.txt` のみ修正した際はチェックボックスを変えずにフッターの **テキストキャッシュのみ再生成** を押すだけで `.te.safetensors` だけ更新できます。
- **詳細設定**：空き VRAM に応じて自動調整される `te_blocks_to_swap` や `model_dir` を調整できます。

> [!WARNING]
> Qwen-Image-2.1 ではプロンプトを最大長へゼロ埋めしません。期限切れテキスト件数が 1 以上のときはディスクの `.txt` がキャッシュより新しいため、学習前に **テキストキャッシュのみ再生成** を実行してください。

## 3. 学習設定・アダプター選択・ブロックスワップ

[学習設定](/qwen/train) は Anima・MOSS と同一レイアウトで、上部メソッドカードでアダプター（`lora` / `lokr` / `loha`）と出力先・ガイドを確認し、中央のタブカードで **基本 / 詳細 / ソース** を切り替え、下部固定バーから保存・キュー予約・前処理して学習・学習開始を実行します。

![Qwen-Image-2.1 学習設定とアダプター選択カード](/guide/12b-qwen-train.png)

| パラメーター | 推奨初期値 | 役割とポイント |
| --- | --- | --- |
| `algo` | `lora`（比較用に `lokr` / `loha`） | `lora` は `kaiming` と `weight_svd` 初期化に対応。`lokr` では `factor` を調整可能 |
| `rank` / `alpha` | `16` / 未指定（`rank` と同値） | 単一キャラクターは `16` から開始し、画風学習では `32` へ拡張 |
| `epochs` | `8` | キャッシュ全体の周回数。中間保存と併用して過学習を比較 |
| `blocks_to_swap` | `qwen_auto` プリセットで自動制御 | Transformer ブロックをホスト RAM へ退避し 12–16 GB GPU に対応 |
| `compile_seq` | `bounded` または `dynamic` | 可変な画像トークン数とテキスト長に対して `torch.compile` を高速化 |

トップバーの **ハードウェアプリセット** から内蔵プリセットを選択するか、**プリセット管理** で Qwen 専用のカスタムプリセットを作成できます（`gui/user_presets.json` の `qwen` 枠に独立保存）。

> [!TIP]
> 最初は `qwen_auto` で 1 エポック試走し、下部 [コンソール](/queue) で VRAM ピークとステップ速度を確認してください。ホスト RAM が逼迫する場合は `blocks_to_swap` を減らすか `resolution` を下げて調整します。

## 4. A/B 倍率テスト生成と比較ギャラリー

学習が終わったら [テスト生成](/qwen/test) を開きます。Anima・MOSS と共通のインターフェースで LoRA パス・プロンプト・解像度・ステップ数・シード・出力先を設定できます。

- **自然言語プロンプトを推奨**：タグ列挙よりも、被写体・衣装・表情・光・背景を自然な文章で記述したプロンプトで最も安定した品質が得られます。
- **A/B 倍率スイープ（`multipliers`）**：同一シード・同一プロンプトで `0.0`（ベース）と `1.0`（LoRA 適用）を同時生成すると、下部の **最近の Qwen テスト出力** が `manifest.json` を読み取り、左右比較カードとライトボックス拡大表示を自動構成します。

```text
An anime illustration of a character in a red jacket standing under soft morning light at a quiet train platform, clean linework, rich atmospheric depth.
```

## 5. トラブルシューティングと CLI 早見表

| 症状 | 確認箇所 |
| --- | --- |
| ページ上部にモデル未配置警告が出る | `ANIMA_QWEN21_MODEL_DIR` または `models/qwen_image_2.1/model_index.json` の存在を確認 |
| 重複ステム警告で実行ボタンが無効 | サブフォルダ内の同名ファイル（例：`a/01.png` と `b/01.png`）を改名し **再スキャン** を押す |
| キャプション修正が学習に反映されない | 期限切れテキスト件数を確認し、フッターの **テキストキャッシュのみ再生成** を実行 |
| 最初のステップ開始まで時間がかかる | Qwen3-VL の初回ロードと動的グラフコンパイルには数分かかります。コンソールログを確認し二重送信を避けてください |

CLI からも `anima_daemon` 経由で同じ工程を実行できます。

```bash
make gui LINE=qwen
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/cache.py --src post_image_dataset/resized --out output/qwen21/cache --resolution 1024"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache --output output/qwen21/qwen21_lora.safetensors --epochs 8"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/generate.py --lora output/qwen21/qwen21_lora.safetensors"
```
