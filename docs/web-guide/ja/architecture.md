# KoHaKuFurnace · 基本ルールブック IV · システム構成、キュー自動化と CLI 付録

## 1. リクエストの流れ

Vue 3.5 が Kohaku Gems の画面を描画し、Pinia が設定とジョブの状態を管理します。ブラウザーは REST で aiohttp サーバーにリクエストを送ります。サーバーはローカルファイルを読み、`anime_tools` を呼び出し、ジョブを `anima_daemon` に渡します。GPU ワーカーが PyTorch で学習や推論を行い、サーバーが SSE で状態とログをブラウザーに返します。

```diagram
web-arch
```

| 画面 | REST | 確認点 |
| --- | --- | --- |
| [Home](/) | `GET /api/system/telemetry` | GPU, CPU, RAM, swap, disks, `summary` |
| [Models](/models) | `GET /api/models` | `effective_models_dir`, `asset_paths` → `location` |
| [Train](/train) / [Anima テスト生成](/test) | `GET /api/anima/config/{variant}` · `GET /api/anima/test/state` | `merged`, `origins`, `lint_issues`, `test_runs` |
| MOSS · [データ前処理](/moss/preprocess) / [学習設定](/moss/train) / [テスト生成](/moss/test) | `GET /api/moss/t2i/state` · `POST /api/moss/t2i/preview` | `scan`, `hardware_preset`, `teacher_cache_needed`, `test_runs` |
| Qwen · [データ前処理](/qwen/preprocess) / [学習設定](/qwen/train) / [テスト生成](/qwen/test) | `GET /api/qwen/state` · `POST /api/qwen/preview` | `model_ready`, `scan`, `hardware_preset`, `test_runs` |
| [Queue](/queue) | `GET /api/daemon/status` | `paused`, `active_job_id`, `jobs` |
| [Samples](/queue) | `GET /api/samples?job_id={id}` | `matched_job_folder`, `items` |

> [!NOTE]
> 旧ブックマーク `/moss/t2i` は通常、[学習設定](/moss/train)に転送されます。`?tab=cache` なら[データ前処理](/moss/preprocess)、`?tab=test` なら[テスト生成](/moss/test)が開きます。他のクエリパラメーターとページ内のアンカーは維持されます。

## 2. ワークベンチを起動する

リポジトリのルートで次のいずれかを実行します。1 行目は保存した設定を使い、2 行目は MOSS、3 行目は Qwen を選びます。4 行目は全インターフェースで待ち受け、ブラウザーの自動起動を省きます。

```bash
make gui
make gui LINE=moss
make gui LINE=qwen
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser
```

既定のアドレスは `127.0.0.1:7865` です。`--mode anima`、`--mode moss`、または `--mode qwen` で起動時の系列を指定します。`--no-daemon` でデーモンの自動起動を省けます。

> [!WARNING]
> `0.0.0.0` を指定するとネットワーク経由で接続できるようになります。信頼できる端末だけにアクセスを制限してください。手元の端末だけで使う場合は既定のアドレスを使います。

| 作業 | 軽量版（PyTorch なし） | 通常の実行環境 |
| --- | --- | --- |
| 設定の編集と TOML の検証 | 利用可 | 利用可 |
| バケットのプレビューとファイルの確認 | オフラインで利用可 | 利用可 |
| 画像とキャプションの確認 | `anime_tools` が必要 | ワークスペースを指定して利用 |
| キャッシュのエンコード、学習、生成 | 利用不可 | `make sync` を実行し、必要な重みを導入 |

### CUDA / ROCm · 安全な更新

作業の終了を待ち、予約を確認して設定、レシピ、重みを退避します。新版は KoHaKuFurnace のリポジトリから取得します。`make update` は上流の学習ツールを取得し、画面を上書きする可能性があります。画面を再ビルドし、依存関係の変更時は `make sync` で `.anima_torch` の構成を再利用します。スクリプトには `.venv/bin/python` または `uv run --no-sync` を使い、デーモンと同じ環境で GPU を確認します。

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.version.hip, torch.cuda.is_available())"
make daemon-status
```

NVIDIA は CUDA、AMD は HIP を確認します。Windows ROCm の確認範囲は RDNA 4 の `gfx1200` と `gfx1201` です。高速化の前に機種を確認します。ファンや電力が空欄でも学習失敗とは限りません。

## 3. 実行中のジョブを追跡する

送信時に返るジョブ ID を控えます。タブを閉じてもデーモンは処理を続けます。[キュー](/queue)を開き直して同じ ID を選び、一時停止、再開、キャンセルを操作します。対応するジョブでは一時停止時に VRAM を解放できます。

![キューの各ジョブとデーモンの稼働状況](/guide/07-queue.png)

| エンドポイント | 確認できる内容 |
| --- | --- |
| `GET /api/daemon/events` | SSE によるキューの更新 |
| `GET /api/daemon/jobs/{id}/logs` | `stdout.log` から SSE で届くログ |
| `GET /api/daemon/jobs/{id}/metrics` | `progress.jsonl` に記録された損失と学習率 |

> [!TIP]
> グラフが空なら、まずログを確認します。重みの読み込みやデータの準備中は、まだ最初の測定値が出ていないことがあります。

```diagram
queue-pipeline
```

![新規パイプラインで開始時刻と出力先を指定](/guide/07b-queue-pipeline.png)

**新規パイプライン**で系統、レシピ、プリセットを選び、対象を絞って別の出力先を付けます。Anima は `chain_preprocess`、MOSS は `chain_cache` を有効にし、`config_snapshot` を確認します。後からフォームを編集しても投入時の設定は維持されます。画像やキャッシュ自体は固定されないため変更を控えます。

Anima は前処理成功後に保存済みの `chain_train` を投入します。ログは `chained_job_id` から追います。MOSS はキャッシュ、必要な教師処理、学習を別々に順番に登録します。各 ID を確認し、失敗したらキューを止めて後続を点検します。

> [!NOTE]
> `not_before` は `HH:MM` または `YYYY-MM-DD HH:MM` です。次のサーバー現地時刻 23:30 に FIFO の末尾へ加わるため、先行分だけ開始が遅れます。キュー停止は新規開始を保留します。通常のジョブ停止では VRAM が残ります。対応する `train.py` で解放を選び、応答を待ちます。

編集中の値を使う場合は学習画面から直接キューに追加します。キュー画面ではレシピ、ハードウェア、パスを選んで組み立てます。次の予約前に親の設定と `chain_train.config_snapshot` を見比べます。独自設定はデーモン側で `default` と表示される場合があるのでスナップショットで確認します。

### `POST /api/daemon/enqueue-pipeline`

別々のリクエスト例です。送信すると実際に登録されます。出力を分けホスト時刻を確認します。Anima は `job_id` と `chained`、MOSS はラベルと ID の `jobs` を返します。タイムアウト時は再送前に状態を確認します。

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

通常の一時停止では後続も待ちます。`release_model` 対応時は更新時に状態を保存して終了し、次の処理へ進みます。再開すると先頭に入り、空き次第モデルを読み直します。ブラウザー再起動は可能です。ホスト再起動時はデーモンを起動し直して予約と出力を確認します。

## 4. データ整理とワークスペースの範囲

[データ整理画面](/curation)ではサーバーのプロセス内で `anime_tools` を呼び出し、ファイルを確認してキャプションを解析します。11 工程のフォームで選んだ処理は `POST /api/curation/stage/run` を通じてデーモンに送ります。外部パネルの起動は任意です。

サーバーはパスを解決してから許可された範囲を確認します。入力フォルダーはプロジェクトのルート以下に置きます。画像、キャプション、マスクにはそれぞれ参照可能な範囲があります。パスが拒否されたら、ルートとシンボリックリンクの参照先を確認して再スキャンします。

| 保存先 | 役割 |
| --- | --- |
| `gui/gui_settings.json` | 系統、言語、選択済み設定、モデルパスと MOSS / Qwen フォーム |
| `gui/user_presets.json` | `anima`、`moss`、`qwen` 別の独自設定 |
| `configs/presets.toml` | Anima 標準設定。管理画面で保護されます。 |
| `configs/moss/` | 平坦な TOML。後のファイル、最後に CLI を適用します。 |

### `models_root` · ジョブ環境

Anima の個別指定は環境と投入時の設定へ渡ります。語彙は共通の拡張子なしパスを使います。既存の端末には反映されません。MOSS は `model_dir` などを使います。CLI リンクはルートのみで実体の `models/` は残します。`curation.py` の範囲確認も有効です。

| 項目 | ENV | TOML |
| --- | --- | --- |
| DiT | `ANIMA_DIT` | `pretrained_model_name_or_path` |
| TE | `ANIMA_TEXT_ENCODER` | `qwen3` |
| VAE | `ANIMA_VAE` | `vae` |
| CJK | `ANIMA_VOCAB_PACK` | `vocab_pack` |

## 5. make · CLI / MCP

ルートで `make help` を実行します。各項目を個別に `make` に続けます。詳細は `.venv/bin/python tasks.py preprocess --help` などで調べ、例の名前を実際の ID に替えます。

| 目的 | `make` |
| --- | --- |
| 導入と起動 | `sync` · `update` · `gui` · `gui LINE=moss` · `gui LINE=qwen` · `gui-shortcut` |
| 確認と取得 | `download-model` · `download-models` · `download-model ARGS=moss-base` |
| [Curation](/curation) | `caption-autotag` · `curate-group` · `mask` |
| [Preprocess](/preprocess) | `preprocess` · `preprocess-te` · `preprocess-config` |
| [Anima](/train) | `print-config METHOD=lora PRESET=default` · `lora` · `lora-gui GUI_PRESETS=tlora` |
| [蒸留と Soup](/experimental) | `turbo` · `soup TARGET=artist` |
| [EasyControl](/easycontrol) | `i2i-stage TASK=colorize` · `i2i-preprocess TASK=colorize` · `easycontrol EASYADAPTER=colorize` |
| [MOSS i2i](/moss/i2i) | `i2i-preprocess TASK=colorize MODEL=moss` |
| [Merge](/merge) | `merge ADAPTER_DIR=output/ckpt` |
| 推論 | `test NOLORA=1` · `gen SPECTRUM=1` · `comfy-batch W=name` |
| [TensorBoard](/tensorboard) | `run-status RUN=name` · `export-logs RUN=dir SUMMARY=1` |
| [Queue](/queue) | `daemon` · `daemon-status` · `daemon-jobs` · `daemon-run` |
| ジョブの追跡 | `daemon-log JOB=id` · `daemon-attach JOB=id` · `daemon-wait JOB=id` |
| 停止と再開 | `daemon-pause` · `daemon-pause RELEASE=1` · `daemon-resume` |
| 単体停止、全停止、整理の確認 | `daemon-kill JOB=id` · `daemon-terminate` · `daemon-prune` |
| 開発と GPU レンタル | `test-unit` · `vendor-sync` · `runpod` |

### MOSS t2i · `daemon-run`

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/cache.py --src post_image_dataset/resized/kite --out post_image_dataset/moss/kite"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite.safetensors"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/generate.py --lora output/ckpt_moss/kite.safetensors"
```

### MCP · `anima_daemon/mcp.py`

[設定](/settings)で MCP クライアントに合わせて登録コマンドか `mcpServers` の JSON をコピーします。クライアントを動かす端末で、インタープリターと `anima_daemon/mcp.py` のパスを確認します。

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
> まず `health`、`list_jobs`、`get_progress` を読み、`get_job` と `tail_logs` で ID を確認します。信頼できるクライアントだけを使います。`submit_command` はホストで実行し、`shutdown` は全体に影響します。

## 6. Kohaku Gems · 4 言語・モーションと 19 人の竜娘スタジオ

言語は `cn / en / ja / ko` をオンデマンドで読み込み即座に切り替えられ、静的アセットにはブラウザキャッシュヘッダーを付与しています。ダークとライトの両テーマで共通の Kohaku Gems トークンを用い、GPU 合成の控えめなモーションは `prefers-reduced-motion` に完全準拠します。KohakuTerrarium の竜娘 19 人全員が Anima / MOSS / Qwen と各ツール画面の主カード右上肩（`.kg-leans > .kg-girl`）に登場し、[設定](/settings) から一覧確認およびライン別・ページ別の変更ができます。

両テーマとも温かみのある石色を使います。選択はアイオライト、情報はサファイア、進行はアクアマリン、注意は琥珀、エラーは珊瑚色です。セージとターフェアイトで補助分類します。ExplainFloat のタイトルをドラッグし、Esc かページ移動で説明を消します。
