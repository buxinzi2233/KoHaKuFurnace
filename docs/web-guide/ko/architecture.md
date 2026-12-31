# KoHaKuFurnace · 기본 규칙서 IV · 시스템 구성, 데몬 대기열 자동화와 CLI 부록

## 1. 요청이 처리되는 과정

Vue 3.5가 Kohaku Gems 화면을 그리고 Pinia가 설정과 작업 상태를 관리합니다. 브라우저가 REST로 요청을 보내면 aiohttp 서버가 로컬 파일을 읽고 `anime_tools`를 호출하며 `anima_daemon`에 작업을 등록합니다. GPU 작업자는 PyTorch로 학습과 추론을 실행합니다. 서버는 SSE로 상태와 로그를 브라우저에 전송합니다.

```diagram
web-arch
```

| 화면 | REST | 확인 항목 |
| --- | --- | --- |
| [Home](/) | `GET /api/system/telemetry` | GPU, CPU, RAM, swap, disks, `summary` |
| [Models](/models) | `GET /api/models` | `effective_models_dir`, `asset_paths` → `location` |
| [Train](/train) / [Anima 테스트 생성](/test) | `GET /api/anima/config/{variant}` · `GET /api/anima/test/state` | `merged`, `origins`, `lint_issues`, `test_runs` |
| MOSS · [데이터 전처리](/moss/preprocess) / [학습 설정](/moss/train) / [테스트 생성](/moss/test) | `GET /api/moss/t2i/state` · `POST /api/moss/t2i/preview` | `scan`, `hardware_preset`, `teacher_cache_needed`, `test_runs` |
| Qwen · [데이터 전처리](/qwen/preprocess) / [학습 설정](/qwen/train) / [테스트 생성](/qwen/test) | `GET /api/qwen/state` · `POST /api/qwen/preview` | `model_ready`, `scan`, `hardware_preset`, `test_runs` |
| [Queue](/queue) | `GET /api/daemon/status` | `paused`, `active_job_id`, `jobs` |
| [Samples](/queue) | `GET /api/samples?job_id={id}` | `matched_job_folder`, `items` |

> [!NOTE]
> 기존 북마크 `/moss/t2i`는 기본적으로 [학습 설정](/moss/train)으로 연결됩니다. `?tab=cache`가 붙으면 [데이터 전처리](/moss/preprocess)를, `?tab=test`가 붙으면 [테스트 생성](/moss/test)을 엽니다. 다른 쿼리 매개변수와 페이지 내 앵커는 유지됩니다.

## 2. 워크벤치 실행

저장소 루트에서 다음 명령 중 하나를 실행합니다. 첫 줄은 저장한 설정으로 시작합니다. 두 번째 줄은 MOSS, 세 번째 줄은 Qwen을 선택합니다. 네 번째 줄은 모든 네트워크 인터페이스에서 접속을 받으며 브라우저 자동 실행을 생략합니다.

```bash
make gui
make gui LINE=moss
make gui LINE=qwen
.venv/bin/python -m gui --host 0.0.0.0 --port 7865 --no-browser
```

기본 주소는 `127.0.0.1:7865`입니다. `--mode anima`, `--mode moss`, 또는 `--mode qwen`으로 시작할 모델 계열을 지정합니다. `--no-daemon`은 데몬 자동 실행을 건너뜁니다.

> [!WARNING]
> `0.0.0.0`을 지정하면 네트워크를 통해 접속할 수 있습니다. 신뢰할 수 있는 기기만 접근하도록 제한합니다. 로컬에서만 사용할 때는 기본 주소를 유지합니다.

| 작업 | Lite Web Mode 환경에서 PyTorch 없이 사용 | 전체 실행 환경 |
| --- | --- | --- |
| 설정 편집과 TOML 문법 확인 | 가능 | 가능 |
| 버킷 미리보기와 설치 파일 확인 | 오프라인에서도 가능 | 가능 |
| 이미지와 캡션 확인 | `anime_tools` 필요 | 작업 공간 지정 후 사용 |
| 캐시 인코딩, 학습, 생성 | 불가 | `make sync` 실행 후 필요한 가중치 설치 |

### CUDA / ROCm · 안전한 업데이트

실행 중인 작업이 끝나면 예약을 확인하고 설정, 레시피, 체크포인트를 백업합니다. 새 버전은 KoHaKuFurnace 저장소에서 받습니다. `make update`는 원본 학습 도구를 받아 현재 화면을 덮어쓸 수 있습니다. 화면을 다시 빌드하고 의존성이 바뀌면 `make sync`로 `.anima_torch` 구성을 유지합니다. 스크립트는 `.venv/bin/python` 또는 `uv run --no-sync`로 실행합니다. 데몬과 같은 환경에서 GPU를 확인합니다.

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.version.hip, torch.cuda.is_available())"
make daemon-status
```

NVIDIA는 CUDA, AMD는 HIP 빌드를 봅니다. 저장소의 Windows ROCm 환경은 RDNA 4 `gfx1200`과 `gfx1201`에서 확인했습니다. 가속 커널을 쓰기 전에 기종을 확인합니다. 팬이나 전력 수치가 비어도 학습 실패로 단정할 수 없습니다.

## 3. 실행 중인 작업 추적

작업을 등록할 때 받은 ID를 기록합니다. 탭을 닫아도 데몬은 작업을 계속합니다. [대기열](/queue)을 다시 열고 같은 ID를 선택해 작업을 일시 정지하거나 재개하거나 취소합니다. 지원하는 작업은 일시 정지할 때 VRAM도 반환할 수 있습니다.

![대기열의 개별 작업과 데몬 실행 상태](/guide/07-queue.png)

| 엔드포인트 | 확인할 내용 |
| --- | --- |
| `GET /api/daemon/events` | SSE로 전송하는 대기열 상태 변화 |
| `GET /api/daemon/jobs/{id}/logs` | `stdout.log`에서 읽어 SSE로 보내는 로그 |
| `GET /api/daemon/jobs/{id}/metrics` | `progress.jsonl`에 기록한 손실과 학습률 |

> [!TIP]
> 그래프가 비어 있으면 로그부터 확인합니다. 가중치를 불러오거나 데이터를 준비하는 동안에는 첫 측정값이 아직 없을 수 있습니다.

```diagram
queue-pipeline
```

![새 파이프라인의 예약 시각과 출력 경로](/guide/07b-queue-pipeline.png)

**새 대기열 파이프라인**에서 계열과 레시피, 프리셋을 고르고 입력 범위를 좁혀 별도 출력 경로를 정합니다. Anima는 `chain_preprocess`, MOSS는 `chain_cache`를 켜고 `config_snapshot`을 확인합니다. 이후 화면에서 수정해도 등록한 설정은 유지됩니다. 디스크의 이미지와 캐시는 실행이 끝날 때까지 그대로 둡니다.

Anima는 전처리에 성공하면 저장해 둔 `chain_train`을 등록합니다. `chained_job_id`로 로그를 찾습니다. MOSS는 캐시, 필요한 교사 캐시, 학습을 각각 순서대로 등록합니다. ID별로 확인하고 캐시가 실패하면 대기열을 일시 정지해 후속 작업을 점검합니다.

> [!NOTE]
> `not_before`에는 `HH:MM` 또는 `YYYY-MM-DD HH:MM`을 씁니다. 서버 현지 시각으로 다음 23:30에 FIFO 끝에 들어가므로 앞 작업이 길면 늦게 시작합니다. 대기열 정지는 새 시작을 보류합니다. 일반 일시 정지는 VRAM을 유지합니다. 지원하는 `train.py` 작업에서 반환을 선택하고 응답을 기다립니다.

편집한 값으로 실행할 때는 학습 화면에서 바로 등록합니다. 대기열 화면에서는 레시피와 하드웨어, 경로로 작업을 구성합니다. 다음 예약 전에 상위 작업과 `chain_train.config_snapshot`을 비교합니다. Anima 사용자 프리셋이 데몬에 `default`로 표시되면 스냅샷에서 선택값을 확인합니다.

### `POST /api/daemon/enqueue-pipeline`

각각 별도 요청이며 전송하면 실제 작업이 등록됩니다. 출력 이름과 호스트 시각을 확인합니다. Anima는 `job_id`와 `chained`를, MOSS는 명령별 이름과 ID가 담긴 `jobs`를 반환합니다. 시간 초과 시 다시 보내기 전에 상태를 확인합니다.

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

일반 일시 정지는 뒤 작업도 기다리게 합니다. `release_model`을 지원하면 갱신 시 상태를 저장하고 종료해 대기열이 진행합니다. 재개하면 맨 앞에 들어가 자리가 날 때 모델을 다시 읽습니다. 브라우저는 다시 열어도 됩니다. 호스트를 재시작하면 데몬을 시작하고 예약과 출력을 확인합니다.

## 4. 데이터 정리와 작업 공간의 범위

[데이터 정리 화면](/curation)에서는 서버 프로세스 안에서 `anime_tools`를 호출해 파일을 확인하고 캡션을 분석합니다. 11단계 설정 화면에서 선택한 작업은 `POST /api/curation/stage/run`을 통해 데몬에 등록합니다. 외부 패널은 필요할 때만 실행합니다.

서버는 실제 경로를 구한 뒤 허용한 디렉터리 안에 있는지 확인합니다. 원본 폴더는 프로젝트 루트 아래에 둡니다. 이미지, 캡션, 마스크마다 접근할 수 있는 범위가 다릅니다. 경로가 거부되면 선택한 루트와 심볼릭 링크가 가리키는 위치를 확인한 뒤 다시 스캔합니다.

| 저장소 | 역할 |
| --- | --- |
| `gui/gui_settings.json` | 계열, 언어, 프리셋 선택, 경로와 MOSS / Qwen 입력값 |
| `gui/user_presets.json` | `anima`, `moss`, `qwen`으로 나눈 사용자 설정 |
| `configs/presets.toml` | 관리 화면에서 보호하는 Anima 기본 프리셋 |
| `configs/moss/` | 단일 계층 TOML입니다. 뒤 파일과 CLI가 차례로 덮어씁니다. |

### `models_root` · 작업 환경

Anima 개별 지정은 작업 환경과 설정 스냅샷에 전달됩니다. 어휘 팩에는 공통 파일명에서 확장자를 뺀 값을 씁니다. 기존 터미널에 웹 설정이 전달되지는 않습니다. MOSS는 `model_dir` 등을 씁니다. CLI 링크는 루트만 연결하고 실제 `models/` 폴더는 보존합니다. `curation.py`의 경로 검사도 유지됩니다.

| 항목 | ENV | TOML |
| --- | --- | --- |
| DiT | `ANIMA_DIT` | `pretrained_model_name_or_path` |
| TE | `ANIMA_TEXT_ENCODER` | `qwen3` |
| VAE | `ANIMA_VAE` | `vae` |
| CJK | `ANIMA_VOCAB_PACK` | `vocab_pack` |

## 5. make · CLI / MCP

저장소 루트에서 `make help`를 실행합니다. 각 항목을 따로 `make` 뒤에 붙입니다. 세부 옵션은 `.venv/bin/python tasks.py preprocess --help` 등으로 확인합니다. 예시 이름은 실제 ID로 바꿉니다.

| 용도 | `make` |
| --- | --- |
| 설치와 시작 | `sync` · `update` · `gui` · `gui LINE=moss` · `gui LINE=qwen` · `gui-shortcut` |
| 확인과 다운로드 | `download-model` · `download-models` · `download-model ARGS=moss-base` |
| [Curation](/curation) | `caption-autotag` · `curate-group` · `mask` |
| [Preprocess](/preprocess) | `preprocess` · `preprocess-te` · `preprocess-config` |
| [Anima](/train) | `print-config METHOD=lora PRESET=default` · `lora` · `lora-gui GUI_PRESETS=tlora` |
| [증류 & Soup](/experimental) | `turbo` · `soup TARGET=artist` |
| [EasyControl](/easycontrol) | `i2i-stage TASK=colorize` · `i2i-preprocess TASK=colorize` · `easycontrol EASYADAPTER=colorize` |
| [MOSS i2i](/moss/i2i) | `i2i-preprocess TASK=colorize MODEL=moss` |
| [Merge](/merge) | `merge ADAPTER_DIR=output/ckpt` |
| 추론 | `test NOLORA=1` · `gen SPECTRUM=1` · `comfy-batch W=name` |
| [TensorBoard](/tensorboard) | `run-status RUN=name` · `export-logs RUN=dir SUMMARY=1` |
| [Queue](/queue) | `daemon` · `daemon-status` · `daemon-jobs` · `daemon-run` |
| 작업 추적 | `daemon-log JOB=id` · `daemon-attach JOB=id` · `daemon-wait JOB=id` |
| 정지와 재개 | `daemon-pause` · `daemon-pause RELEASE=1` · `daemon-resume` |
| 개별 중단, 전체 중단, 정리 미리보기 | `daemon-kill JOB=id` · `daemon-terminate` · `daemon-prune` |
| 개발과 GPU 대여 | `test-unit` · `vendor-sync` · `runpod` |

### MOSS t2i · `daemon-run`

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/cache.py --src post_image_dataset/resized/kite --out post_image_dataset/moss/kite"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite.safetensors"
make daemon-run ARGS="--stall-timeout 900 scripts/moss/generate.py --lora output/ckpt_moss/kite.safetensors"
```

### MCP · `anima_daemon/mcp.py`

[설정](/settings)에서 MCP 클라이언트에 맞춰 등록 명령이나 `mcpServers` JSON을 복사합니다. 클라이언트를 실행하는 기기에서 인터프리터와 `anima_daemon/mcp.py`의 경로를 확인합니다.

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
> `health`, `list_jobs`, `get_progress`부터 읽고 `get_job`과 `tail_logs`로 ID를 확인합니다. 신뢰하는 클라이언트만 연결합니다. `submit_command`는 호스트에서 코드를 실행하며 `shutdown`은 대기열 전체에 영향을 줍니다.

## 6. Kohaku Gems · 4개 언어, 절제된 모션과 드래곤 소녀 19명

`cn / en / ja / ko` 언어 팩을 필요 시 지연 로딩해 즉시 전환하며, 정적 번들에는 불변 캐시 헤더를 적용합니다. 다크/라이트 테마는 공통 Kohaku Gems 토큰과 `prefers-reduced-motion`을 준수하는 GPU 합성 마이크로 인터랙션을 공유합니다. KohakuTerrarium 드래곤 소녀 19명 전원이 Anima·MOSS·Qwen과 모든 도구 페이지의 메인 카드 우측 어깨(`.kg-leans > .kg-girl`)에 배치되어 사이드바를 방해하지 않으며, [설정](/settings)에서 전체 목록 확인 및 라인별·페이지별 변경이 가능합니다.

두 테마 모두 따뜻한 돌빛 배경을 씁니다. 선택은 아이올라이트, 정보는 사파이어, 진행은 아쿠아마린, 주의는 호박색, 오류는 산호색으로 표시합니다. 세이지와 타파이트는 보조 분류에 씁니다. ExplainFloat 제목을 끌어 입력칸을 보이게 하고 Esc를 누르거나 페이지를 이동하면 설명이 사라집니다.
