# KoHaKuFurnace · 기본 규칙서 II · MOSS-Image 실전 안내서

## 1. MOSS로 전환

왼쪽 위에서 **MOSS**를 선택합니다. 이미지와 캡션이 있으면 사이드바에서 [데이터 전처리](/moss/preprocess) → [학습 설정](/moss/train) → [테스트 생성](/moss/test) 순서로 진행합니다. 참조 이미지와 목표 이미지가 짝을 이룬다면 [이미지 변환 (i2i)](/moss/i2i)에서 작업을 선택합니다.

![MOSS 워크벤치와 사이드바](/guide/01b-workbench-moss.png)

5B 단일 스트림 DiT에서 텍스트와 이미지 토큰이 함께 42개 블록을 통과합니다. 고정된 Qwen3.5-9B가 텍스트를 인코딩하고 FLUX.2 VAE가 픽셀과 잠재 표현을 변환합니다. Flow Matching은 노이즈와 이미지 사이의 속도를 학습합니다. Scheduler는 생성 시 노이즈 수준을 정합니다. 텍스트 인코딩이 끝나도 가장 큰 샘플로 학습을 시험합니다.

## 2. 모델 파일과 양자화 설정

[모델 목록](/models)에서 MOSS를 선택합니다. `moss-base` 팩에는 블록 42개로 구성된 5B 단일 스트림 DiT, Qwen3.5-9B 텍스트 인코더(TE), FLUX.2 VAE와 토크나이저가 들어 있습니다. 기본 설정을 쓰려면 양자화한 가중치도 별도로 확인합니다.

![Base 구성 요소와 개별 경로 지정](/guide/02b-models-moss.png)

| 팩 | GB ≈ | 구성과 의존성 |
| --- | --- | --- |
| `moss-base` | 27 | 기본 DiT, TE, VAE, Tokenizer, Scheduler와 색인 |
| `moss-sft` | 10.2 | 미세 조정 DiT입니다. Base의 TE, Tokenizer, VAE를 공유합니다. |
| `moss-dit-int8` | 5 | GPTQ · Base · 252 선형층 |
| `moss-te-int8` | 9.2 | Qwen3.5-9B · W8A8 |
| `moss-te-fp8` | 9.2 | Qwen3.5-9B · float8 → bf16 GEMM |

```bash
make download-model ARGS=moss-base
make download-model ARGS=moss-dit-int8
make download-model ARGS=moss-te-int8
make download-model ARGS=danbooru_tags
```

### `text_encoder` · VRAM / L2

프로젝트의 16 GB 측정에서 TE 최대 사용량은 int8이 6.5 GiB, bf16이 13.0 GiB였습니다. fp8은 bf16 곱셈을 쓰며 인코딩 시간이 int8의 약 1.7배였습니다. 두 양자화 방식의 bf16 대비 임베딩 상대 L2 오차는 일반 캡션에서 약 4–5%, 긴 JSON이나 이미지 입력에서 약 10%였습니다. 이미지는 시드를 고정하고 따로 비교합니다.

> [!NOTE]
> 인코딩과 학습에서 불러오는 구성 요소가 달라 파일 크기만으로 최대 VRAM 사용량을 예측하기는 어렵습니다. `text_encoder`를 바꾸면 텍스트 캐시를 다시 만듭니다.

### ComfyUI · `models_root` · `asset_paths`

[모델](/models)에서 카탈로그 하위 폴더를 담은 상위 경로를 루트로 지정합니다. ComfyUI 가중치는 팩을 펼쳐 해당 행에 실제 `.safetensors` 파일명까지 지정합니다. 폴더 항목은 디렉터리를 연결합니다. 새로 고친 뒤 경로와 크기를 대조합니다. 개별 경로가 우선하며 값을 비우면 루트 설정을 따릅니다.

> [!WARNING]
> 선택 사항인 CLI 심볼릭 링크는 `models/`를 사용자 루트에 연결합니다. 양쪽 경로를 확인하고 실제 디렉터리와 충돌하면 원본을 보존합니다. 개별 파일 지정은 링크에 반영되지 않습니다.

`model_dir`은 `MOSS-Image-Base/`와 `MOSS-Image-SFT/`의 상위 폴더입니다. t2i 캐시와 테스트는 카탈로그에서 양자화 TE를 읽고 `te_file`을 받지 않습니다. 링크 대상에 표준 구조를 유지합니다. 개별 파일만 지정하면 기본 경로를 찾을 수 있습니다.

## 3. 학습 설정, 레시피와 하드웨어 프리셋

![어두운 테마의 어댑터와 학습 레시피](/guide/06b-moss-dark.png)

[학습 설정](/moss/train) 왼쪽의 **어댑터**에서 LoRA, LoKr, LoHa 중 하나를 선택합니다. 오른쪽의 **학습 레시피**에서 기본, 선택적, 자기 증류를 고릅니다. 레시피를 바꾸거나 초기화해도 어댑터는 유지되지만 랭크와 학습률은 다시 확인하세요. 호환성 안내에서 해당 설정으로 이동할 수 있습니다.

**기본 설정**의 네트워크, 경로, 학습, 샘플, 메모리 그룹은 Anima와 순서가 같습니다. 값의 출처 배지는 항상 표시되며, **설명 표시**로 매개변수 설명 텍스트를 전환할 수 있습니다. **고급 설정**에서 그룹을 펼치거나 `blocks_to_swap` 같은 키를 검색합니다. **소스**에서 JSON을 편집한 뒤 **JSON 적용**을 누르고 저장합니다.

하단 고정 바에서 저장하거나 **대기열에 추가**할 수 있습니다. 새 데이터는 **전처리 → 학습**을, 최신 캐시가 있으면 **학습 시작**을 선택합니다.

![라이트 테마의 MOSS 학습 설정과 항목별 키](/guide/06-moss-light.png)

| 하드웨어 프리셋 | `text_encoder` | Train · `int8` / `stream` | `blocks_to_swap` | `grad_checkpointing` |
| --- | --- | --- | --- | --- |
| 기본 int8 · 12–16 GB | int8 | stream / fp32 | 0 | true |
| 저메모리 int8 + 블록 교체 · 8–10 GB | int8 | stream / fp32 | 20 | true |
| 비양자화 bf16 · 24 GB+ | bf16 | off / bf16 | 0 | false |

상단 **하드웨어 프리셋**에서 int8 또는 bf16을 선택하고 학습 설정의 **VRAM 및 엔진** 카드에서 적용값을 확인합니다. int8 프리셋을 적용하면 테스트 생성에 `int8 = "on"`과 `blocks_to_swap = 0`이 자동으로 설정됩니다. LoHa는 학습과 테스트 모두 bf16을 씁니다. 상단에서 사용자 프리셋도 만들 수 있습니다. 저메모리 프리셋의 `act_offload_blocks = 16`은 그래디언트 체크포인팅을 켜면 적용되지 않습니다.

## 4. 캐시와 학습 · LoRA / LoKr / LoHa

### 이미지와 캡션 캐시 만들기

[데이터 전처리](/moss/preprocess)에서 원본 폴더와 전용 출력 폴더를 지정합니다. 캐시는 한 폴더에 모이며 확장자를 뺀 파일명을 키로 사용합니다. 원본이 서로 다른 하위 폴더에 있어도 파일명이 겹치지 않게 합니다. 태그 캡션을 레이아웃 JSON으로 변환할 때는 몇 장만 먼저 골라 피사체 위치를 확인합니다.

`src`나 `out`을 변경하면 저장하고 **데이터셋 및 캐시 개요**를 확인합니다. 원본 이미지 수와 캡션이 있는 이미지 수를 비교하고 잠재 표현 캐시, 최신 텍스트 캐시, 오래된 텍스트 캐시, 중복 파일명 수를 확인합니다. 아래 카드에서 해상도와 캡션 형식, 교사 특징 캐시를 설정하며, 「이미지 및 해상도」 우측의 **크기 미리보기**로 16픽셀 정렬 분포를 오프라인 점검할 수 있습니다. 캡션만 수정했다면 하단의 **텍스트 캐시만 다시 인코딩** 버튼을 바로 사용하세요. 자동 태깅·OCR·자르기는 세 모델 공통의 [데이터 정리](/curation)에서 먼저 실행합니다. 교사 임베딩은 아래 자기 증류 항목을 참고합니다.

프롬프트는 패딩 없이 실제 길이로 각각 인코딩합니다. VAE 캐시에는 잠재 표현을 4차원 `(B, 128, H/16, W/16)`으로 묶어 저장합니다. 캐시 생성과 학습, 이미지 생성에서 인코더와 캡션 형식, `prompt_tail`을 동일하게 유지합니다.

```toml
src = "post_image_dataset/resized/kite"
out = "post_image_dataset/moss/kite"
resolution = 1024
caption_format = "layout_json"
text_encoder = "int8"
prompt_tail = "sure"
```

`resolution`은 면적 상한이며 작은 그림을 키우지 않습니다. 768 × 1024는 이미지 토큰만 48 × 64 = 3072개입니다. 같은 폴더에 `.moss_latent.safetensors`와 `.moss_te.safetensors`가 있는지 봅니다. Qwen 문장을 패딩하면 이미지 위치가 달라집니다. 배치의 여분 키는 DiT에서 가립니다.

캐시 생성 후 파일명과 잠재 표현의 크기 접미사를 확인합니다. 형식만 바꾸면 목록에 최신 상태로 보일 수 있지만 캐시 단계에서 설정을 확인합니다. 링크를 통해 이전 캐시가 바뀌지 않도록 실험별로 폴더를 나눕니다.

```text
post_image_dataset/moss/kite/
  sky_768x1024.moss_latent.safetensors
  sky.moss_te.safetensors
  sky.moss_vis.safetensors  (Self-distill)
```

### Layout-JSON · `plain_caption_rate`

`layout_json`은 Danbooru CSV를 사용합니다. 메타 정보, 인물, 작가를 구분하고 위치 절은 피사체로, OCR은 글자 항목으로 바꿉니다. 테스트에서는 원래 태그를 입력하고 `prompt_format`을 맞춥니다. `plain_caption_rate = 0.2`면 지원하는 캐시에서 약 20%는 일반 캡션을 씁니다. 자연어만 쓸 때는 양쪽 모두 `text`로 맞춥니다. 문장, 인코더, `prompt_tail`이 바뀌면 다시 캐시합니다. 생성의 `auto`는 어댑터 기록을 따릅니다.

### 학습 레시피 선택 · Selective / Self-distill

| 레시피 | 학습 방식 |
| --- | --- |
| LoRA | 8에포크, 랭크 32, alpha 128, Muon, `5e-5`, 예열 5%를 기준으로 씁니다. |
| Selective · 16 | 화풍 학습에 21–41 블록의 선형층 126/252개를 씁니다. `sigma_mu = -2.0`으로 높은 노이즈를 늘립니다. `up_init = "grad"`로 첫 스텝 전에 160개 예제에서 공통 기울기 방향을 구합니다. 아래 투영은 0에서 시작합니다. |
| Self-distill · 16 | 매번 Flow Matching을 쓰고 σ ≥ 0.95에서 이미지와 캡션을 본 Base 교사의 오차가 더 작을 때만 교사 항을 더합니다. `distill_gate = true`, 학습률 `1e-4`입니다. |

> [!TIP]
> Self-distill 등록 때 `.moss_vis.safetensors`가 없거나 TE보다 오래되면 교사 캐시가 추가됩니다. 캡션 수정 후 캐시가 끝나면 학습을 등록하고 [대기열](/queue)에서 교사 ID를 확인합니다.

### LoRA / LoKr / LoHa · `algo`

[학습 설정](/moss/train)의 **어댑터**에서 `lora` 또는 LyCORIS의 `lokr`, `loha`를 선택합니다. LoKr와 LoHa는 AdamW를 씁니다. LoHa는 상단에서 bf16 프리셋을 선택하고 **VRAM 및 엔진**에서 `int8 = "off"`를 확인합니다.

| `algo` | 설정과 제한 |
| --- | --- |
| `lora` | `alpha / rank = 4`입니다. Muon 또는 AdamW를 씁니다. `down_init`은 Kaiming 또는 특이 벡터입니다. 비교할 때 옵티마이저를 고정합니다. |
| `lokr` | Kronecker 곱과 AdamW를 씁니다. `factor`가 분할을 정합니다. `factor = 8`, `rank = 100000`이면 큰 인자는 밀집 행렬이며 배율은 1입니다. int8을 지원합니다. |
| `loha` | 두 저랭크 변화량의 Hadamard 원소별 곱입니다. AdamW와 bf16 DiT, 랭크 16으로 색과 의상이 따라오는지 일찍 확인합니다. |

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

30장에 8에포크, 스텝당 한 장이면 240회입니다. `max_steps = 0`이면 에포크 수를 따릅니다. `grad_accum`은 갱신당 누적 수이고 `ema_window = 0.1`은 이동 평균 범위입니다. 저장 간격 0은 최종본만 남깁니다. 샘플에는 양수 간격과 프롬프트가 필요합니다.

## 5. 테스트와 추론 가속, i2i

### 테스트 결과 비교

[테스트 생성](/moss/test)에서 `lora`에 저장한 어댑터를 지정하고 프롬프트와 시드, 샘플링 설정을 입력한 뒤 **테스트 생성 시작**을 누릅니다. 완료 후 **최근 MOSS 테스트 결과**를 새로 고칩니다. 썸네일을 눌러 확대하고 같은 프롬프트와 시드의 기준 이미지와 비교합니다.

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

시드와 컴파일, 샘플러, 문장을 고정하고 배율 0과 1을 비교합니다. CFG 3은 두 번 계산하며 무조건 분기에서 22번 블록을 건너뜁니다. CFG 1은 해당 분기를 생략합니다. Euler는 따로 시험합니다. `output/tests/`의 저장 위치를 기록합니다.

### Spectrum / DAVE / CNS

| 항목 | 한 번에 바꿀 변수 |
| --- | --- |
| Spectrum | 전체 계산 사이의 출력을 예측합니다. 끈 결과와 `spectrum_flex_window = 0.5`를 비교합니다. 50스텝 실측에서 약 2.6배 빨랐고 0.85 GiB를 더 썼습니다. 세부가 흐리면 0.25로 낮춥니다. |
| DAVE | `dave = "auto"`로 채널 평균을 줄여 구도를 다양화합니다. `dave_strength = 0.3`, `dave_tau = 0.10`으로 여러 시드의 손을 확인합니다. |
| CNS | ER-SDE 전용입니다. `cns = "auto"`로 가장 가까운 CFG의 계수를 써서 주입 노이즈를 조정합니다. `cns_strength = 1.0`부터 씁니다. |

### ComfyUI · MOSS Toolkit

맞는 Qwen3.5와 VAE로 MOSS를 불러오고 LoRA를 적용합니다. Layout-JSON은 인코딩 전에 **MOSS Caption Helper**에서 `task = layout`을 씁니다. 정밀도와 **KSampler (Spectrum for MOSS)** 설정을 맞춥니다.

### i2i · `pairs.jsonl`

[이미지 변환 (i2i)](/moss/i2i)은 Anima의 [EasyControl](/easycontrol)처럼 이미지 쌍을 사용합니다. 작업을 선택하고 **준비 및 캐시**를 엽니다. 준비 단계에서는 `i2i_tasks/`의 정의에 따라 `post_image_dataset/i2i/`에 이미지 쌍을 만듭니다. 참조 이미지와 목표 이미지가 맞는지 확인하고 캐시를 만든 뒤 같은 화면에서 **학습 설정**, **테스트 생성** 순서로 진행합니다.

원본 참조 이미지를 결과 갤러리 옆에 띄우고 나란히 비교합니다. 선화 채색이라면 같은 윤곽선을 따라가며 색이 번지거나 선이 변형된 곳이 있는지 확인합니다.

| `TASK` | 이미지 쌍 확인 |
| --- | --- |
| 채색 · `colorize` | 흑백에서 컬러로 바꾸며 비전 입력과 OCR을 봅니다. |
| 문자 제거 · `sanitize` | 글자를 지우기 전후 자세를 맞춥니다. |
| 텍스트 교체 · `swap_text` | 판본을 정렬하고 교체 영역과 목표 OCR을 확인합니다. |
| 캐릭터 참조 · `character_ref` | 다른 장면에서 같은 인물인지 보고 평가 자료를 분리합니다. |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize MODEL=moss
```

목록을 쓸 때 `stem`, `cond`, `target`, `caption`과 상대 경로를 확인합니다. 채색은 준비한 폴더를 직접 읽습니다. 목표 옆의 `.moss_ref.safetensors`를 확인합니다. 참조 토큰이 늘어나 i2i int8 학습 설정은 교체 36, 예산 0.07, `int8_save = false`입니다. 작업별 설정을 확인합니다.

## 6. Anima와 MOSS의 차이

```diagram
moss-vs-anima
```

| 항목 | Anima | MOSS-Image |
| --- | --- | --- |
| TE 패딩 | 최대 길이까지 채움 | 패딩 없음 |
| 잠재 표현 | DiT 내부에서 5차원, `T=1` | 4차원으로 묶은 128채널 |
| 해상도 | 자유 비율 버킷, 16픽셀 단위 | 원본 비율에 맞춰 두 변 모두 16의 배수 |
| 설정 | 기본 설정, 프리셋, 학습 방법, CLI | 요청 기본값, 단일 계층 TOML, CLI |
| 어댑터 | LoRA, T-LoRA, HydraLoRA, EasyControl | LoRA, LoKr, LoHa |
| 가중치 | 깊이가 일치하는 Anima 베이스 | 해당 MOSS 베이스 |
| DiT | 28 / 40 | 42 |
| TE | Qwen3 0.6B | Qwen3.5-9B |
| VAE | QwenImage | FLUX.2 |
| Cache | `post_image_dataset/lora/` | `post_image_dataset/moss/` |
| t2i LoRA | `output/ckpt/` | `output/ckpt_moss/` |
| Loss | `masked_loss` | Flow Matching / Self-distill |

> [!WARNING]
> 두 계열의 LoRA 가중치는 서로 호환되지 않습니다. 준비한 이미지 쌍을 재사용하더라도 계열별로 캐시를 만들고 어댑터를 따로 학습합니다.

### CLI · 메모리 예산

표는 16 GB RTX 5070 Ti에서 1024²로 컴파일한 CLI int8 실측값입니다. 첫 행은 블록 30개 교체와 fp32 잔차를 쓰며 호스트 메모리 약 4.4 GiB를 고정합니다. `activation_memory_budget`을 낮추면 재계산이 늘고 0.1 미만에서는 어텐션도 다시 계산할 수 있습니다. 긴 문장과 샘플 생성에 여유를 둡니다. 상단 프리셋과 체크포인팅 조건이 다릅니다.

| `activation_memory_budget` | 최대 VRAM | s/step ≈ |
| --- | --- | --- |
| 0.4 | 13 GB | 1.10 |
| 0.1 | 10.78 GB | 1.07 |
| 0.05 | 9.98 GB | 1.16 |

```bash
make daemon-run ARGS="--stall-timeout 900 scripts/moss/train.py --config configs/moss/lora.toml --cache post_image_dataset/moss/kite --output output/ckpt_moss/kite_cli.safetensors"
```

기본값에 `--config`를 차례로 적용하고 마지막에 CLI 옵션을 적용합니다. `.venv/bin/python scripts/moss/train.py --help`로 키를 확인합니다.

### OOM · 실패 단계 확인

| 단계 | 조치 |
| --- | --- |
| TE · bf16 | 캐시와 테스트를 int8로 바꾸고 TE를 다시 만듭니다. |
| DiT · 16 GB | 가장 큰 샘플에서 확인합니다. 컴파일만 쓰면 교체 36과 예산 0.1을 시험합니다. 컴파일을 끄면 체크포인팅을 켭니다. |
| 8–10 GB | 저메모리 프리셋에서 면적을 줄이고 캐시를 다시 만듭니다. 1024²에 예산 0.05도 실측 약 10 GB였습니다. |
| LoHa | 학습과 테스트에서 DiT int8을 끄고 여유를 둡니다. |
| Test | 효과가 약하면 철자, `text_encoder`, `prompt_tail`과 형식을 확인합니다. 의상이 반복되면 이전 가중치를 씁니다. |
