# KoHaKuFurnace · 기본 규칙서 I · Anima LoRA 실전 안내서

이미지 몇 장과 비교용 프롬프트 한 개로 시작합니다. 저장한 가중치를 다시 불러와 샘플을 재현할 수 있으면 데이터셋을 늘립니다.

## 1. 워크벤치와 Lite Web Mode

[워크벤치](/) 상단의 **Anima | MOSS | Qwen**에서 **Anima**를 선택하면 왼쪽 메뉴가 통합 워크플로우(데이터 정리, 전처리, 학습 설정, [테스트 생성](/test), 확장 도구)로 전환됩니다. 하드웨어 프리셋을 고르고 화면 밝기에 맞춰 다크 테마와 라이트 테마를 전환합니다. 상단에서 **콘솔**을 누르면 화면 아래에 작업 로그가 펼쳐집니다.

![다크 테마의 Anima 워크벤치와 작업 바로가기](/guide/01-workbench.png)

> [!TIP]
> Lite Web Mode에서는 PyTorch가 없어도 전체 설정을 편집하고 TOML 문법을 확인할 수 있습니다. 버킷 분포를 미리 보고 로컬 모델 목록도 오프라인으로 확인할 수 있습니다.

![호스트와 GPU 사용량 및 준비된 파일 수](/guide/01c-telemetry.png)

[홈](/)에서 GPU 사용률과 VRAM 점유량을 따로 읽습니다. 메모리가 가득 찬 채 사용률이 0%라면 CPU 디코딩과 디스크 읽기를 확인합니다. 가장 큰 배치에서 온도와 소비 전력을 기록합니다. 오프로딩 전에 RAM과 스왑을 확인하고 스왑이 계속 늘면 한 번에 처리하는 분량을 줄입니다. 작업 폴더와 모델 폴더가 같은 디스크를 쓰면 여유 공간도 공유합니다.

준비 상태에서 이미지, Anima 잠재 표현, TE, PE, MOSS / Qwen 캐시와 설치 파일 수를 확인합니다. 건수가 0인 단계부터 살펴봅니다. 해상도에 따라 한 이미지에서 여러 캐시가 생기며 건수가 같아도 캡션이 오래됐을 수 있습니다.

![모델 계열별 하드웨어 프리셋 관리](/guide/09-preset-manager.png)

**하드웨어 프리셋 관리**에서 계열과 기본값을 확인합니다. Anima는 16 GB 이상에서 `default`, 작은 카드에서는 체크포인팅과 Unsloth 오프로딩을 켜는 `low_vram`부터 시도합니다. 고유한 이름을 정하고 항목과 추가 JSON을 저장한 뒤 상단에서 선택합니다. 레시피를 바꾸면 적용값을 다시 확인합니다.

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

항목 설명 창 ExplainFloat의 제목을 끌어 값을 가리지 않게 하고 번역과 TOML 키를 대조합니다. Esc를 누르거나 페이지를 옮기면 사라집니다. [설정](/settings)에서 언어를 바꿉니다.

## 2. 모델과 디스크 여유 공간 확인

[모델 목록](/models)에서 여유 공간이 **30 GB** 미만이면 용량 표시줄이 호박색으로 바뀝니다. 캐시와 체크포인트를 저장할 공간도 남겨 둡니다. Hugging Face 토큰은 로컬에서 확인합니다. SAM3처럼 접근이 제한된 모델은 권한을 받은 뒤 서버에서 `hf auth login`을 실행합니다.

![디스크 여유 공간과 토큰 확인 결과, 펼쳐 놓은 Anima 팩](/guide/02-models.png)

모델 계열을 고르고 전체, 설치됨, 미설치, 접근 제한으로 목록을 좁힙니다. 팩을 펼쳐 개별 항목을 고르거나 팩에서 **누락된 항목만 다운로드**를 선택합니다. 확인 창에서 파일 목록을 살펴봅니다. 목록을 열어도 다운로드는 자동으로 시작되지 않습니다.

### ComfyUI · `models_root` · `asset_paths`

[모델](/models)에서 카탈로그 하위 폴더를 담은 상위 경로를 루트로 지정합니다. ComfyUI 가중치는 팩을 펼쳐 해당 행에 실제 `.safetensors` 파일명까지 지정합니다. 폴더 항목은 디렉터리를 연결합니다. 새로 고친 뒤 경로와 크기를 대조합니다. 개별 경로가 우선하며 값을 비우면 루트 설정을 따릅니다.

> [!WARNING]
> 선택 사항인 CLI 심볼릭 링크는 `models/`를 사용자 루트에 연결합니다. 양쪽 경로를 확인하고 실제 디렉터리와 충돌하면 원본을 보존합니다. 개별 파일 지정은 링크에 반영되지 않습니다.

| 자산 | 용도와 의존성 |
| --- | --- |
| DiT · `anima_dit` | Base는 28층, Anima-2.9B는 40층입니다. 어댑터 깊이를 맞춥니다. |
| Qwen3 0.6B · Tokenizer | Tokenizer로 분할하고 텍스트 인코더와 `llm_adapter` 출력을 저장합니다. |
| QwenImage VAE | 이미지를 인코딩하고 테스트 때 디코딩합니다. |
| PE-Core / PE-Spatial | 전자는 CMMD 평가용 전체 특징, 후자는 REPA와 그룹화용 공간 특징을 만듭니다. |
| SAM3 Soft Prompt | 위치와 다중 시점 확인 시 피사체 탐지를 돕습니다. SAM3는 승인이 필요합니다. |

## 3. 이미지 선별과 캡션 편집

[데이터셋 정리 화면](/curation)에서 원본 폴더를 지정하고 다시 스캔합니다. 파일명이나 경로로 검색하고 전체, 캡션 있음, 캡션 없음, 제외됨, 마스크 있음 중에서 고릅니다. **제외**해도 원본 파일은 남습니다. **복원**을 누르면 다시 학습 대상에 포함됩니다.

![갤러리에서 선택한 이미지와 캡션 편집기의 태그](/guide/03-curation-gallery.png)

이미지를 선택하고 Danbooru 태그 칩으로 태그를 추가하거나 삭제합니다. 편집기가 `parse_caption`으로 위치를 설명하는 구절과 따옴표 안의 OCR 문구를 구분해 문장 안의 쉼표를 보존합니다. 마스크를 겹쳐 머리카락 윤곽을 살펴보고 다음 단계로 넘어가기 전에 캡션을 저장합니다.

### `num_repeats` · `N_concept`

```text
image_dataset/
  1_city/sky.png
  1_city/sky.txt
  4_pilot/helmet.webp
  4_pilot/helmet.txt
```

한 주제라면 `num_repeats = 1`을 유지합니다. 데이터셋의 `repeat_by_folder_name`은 기본으로 꺼져 있습니다. 켜면 `N_concept`의 N이 하위 세트 반복값을 덮어씁니다. 도시 80장과 조종사 20장이면 에포크당 1×80 + 4×20 = 160회입니다. `0_unused`는 제외합니다. 꺼 두면 일반 폴더명으로 처리합니다. 로그에서 횟수를 확인합니다.

Danbooru 태그는 메타 정보, 캐릭터, 작품, 작가, 일반 특징 순으로 씁니다. 트리거는 통일하고 바뀌는 옷과 동작을 적습니다. 관계는 자연어로 덧붙입니다. 자동 태깅 후 인물별로 확인합니다. `parse_caption`은 위치 절과 인용문 속 쉼표를 보존합니다.

```text
safe, 2girls, kitepilot, skyport, red jacket. On the left, kitepilot, blue eyes. English text reads as "Go, now".
```

### 필요한 단계 고르기

내장 `anime_tools` 패널에는 11개 단계가 있습니다. 시험 실행을 지원하는 단계에서는 먼저 보고서를 확인합니다.

| 단계 | 실행과 확인 |
| --- | --- |
| 1 · `resize` | 자르기 범위를 보고 작업용 사본을 만듭니다. |
| 2 · `autotag` | 빠진 캡션을 채우고 수동 태그를 덮기 전에 이름을 봅니다. |
| 3 · `position` | 인물이 겹칠 때 좌우 배치를 확인합니다. |
| 4 · `correct` | 교정한 결과에서 의도한 표기를 보존합니다. |
| 5 · `drop_groups` | 불필요한 그룹을 빼고 `keep_tags`로 트리거를 남깁니다. |
| 6 · `audit` | 여러 시점에 같은 인물이 나오는지 확인합니다. |
| 7 · `ocr` | 인용문과 그림 속 문구를 대조합니다. |
| 8 · `groups` / `build_groups` | 비슷한 묶음을 보고 중복을 제외합니다. |
| 9 · `masks_sam` | 머리카락과 손가락의 SAM3 경계를 살핍니다. |
| 10 · `masks_merge` / `merge_masks` | 합친 뒤 전경의 흑백 방향을 확인합니다. |
| 11 · `export` | 부속 파일을 내보내기 전에 원본 캡션을 백업합니다. |

![anime_tools 단계 선택과 작업 설정](/guide/03b-curation-stages.png)

편집을 마치면 **작업 공간 내보내기**를 누릅니다. 도구를 별도 화면에서 사용하려면 **외부 패널 열기**를 선택합니다.

## 4. 전처리와 자유 비율 버킷

[전처리 화면](/preprocess)에서 `target_res`에 쓸 해상도를 `512 / 768 / 896 / 1024 / 1280 / 1536`에서 고릅니다. 여러 개를 선택할 수 있습니다. Free-fit은 원본 가로세로 비율을 최대한 유지합니다. 자르기 기준점 9개 중 피사체를 살릴 위치를 고르고 버킷 분포 미리보기에서 가로나 세로로 긴 이미지부터 확인합니다.

```diagram
anima-pipeline
```

GPU를 쓰는 캡션 작업은 따로 켤 수 있습니다. `caption_autotag`는 빠진 캡션을 채우고 `caption_position_clauses`는 위치 설명을 추가합니다. `caption_ocr`는 이미지의 글자를 읽습니다. 저장 후 실행하고 콘솔에서 건너뛴 단계를 확인합니다.

![해상도와 자르기 기준점, GPU 캡션 처리 옵션](/guide/04-preprocess.png)

결과가 최신인 단계만 `--skip`으로 건너뜁니다. 해상도 항목을 뺐다면 `--reconcile`로 오래된 캐시 목록을 확인합니다. 경로를 확인한 뒤 삭제하려는 경우에만 `--delete`를 켭니다.

```bash
make preprocess ARGS="--skip ocr"
make preprocess ARGS="--reconcile"
```

`sky.png`라면 `post_image_dataset/resized/sky.txt`와 `post_image_dataset/lora/`의 다음 파일을 확인합니다. 캡션 변경 시 TE를 다시 만들고 자르기가 바뀌면 잠재 표현, 마스크, PE도 갱신합니다. 직접 편집한 캡션은 미리 백업합니다.

```text
sky_1024x1024_anima.npz
sky_anima_te.safetensors
sky_anima_pe.safetensors  (REPA)
```

### Free-fit · `torch.compile`

| `target_res` | 토큰 기준값 | Free-fit | `--compile_seq_bands` |
| --- | --- | --- | --- |
| 512 | 1008, 1024 | 983–1050 | 1 |
| 768 | 2160 | 2106–2214 | 1 |
| 896 | 3000, 3024 | 2925–3100 | 1 |
| 1024 | 4032, 4200 | 4032–4200 | 1 |
| 1280 | 6300 | 6142–6457 | 1 |
| 1536 | 8640 | 8424–8856 | 1 |

16 × 16 패치가 토큰 하나입니다. 로그 면적이 가까운 구간을 택하고 중간값도 사용합니다. `torch_compile`을 켜면 `compile_dynamic_seq`가 적용되며 실제 캐시와 샘플 크기로 그래프 수를 정합니다. 전처리 때 해상도를 고릅니다. 여백은 위에서 시계 방향으로 `2,0,2,0`처럼 백분율로 입력합니다. 9개 기준점에서 남길 쪽을 고르고 얼굴과 자막을 확인합니다.

끝 열은 `--compile_seq_bands` 사용 시 구간별 그래프 수입니다. 끄면 평가, 샘플, σ-demote를 포함한 실제 범위 전체를 씁니다. 도중에 추가한 범위 밖 샘플은 건너뛸 수 있습니다.

### Masked Loss · CJK Vocab Pack

크기 조정 후 승인받은 SAM3로 `make mask`를 실행하거나 정렬한 PNG를 `post_image_dataset/masks/`로 내보냅니다. 피사체는 흰색 255, 말풍선이나 불필요한 배경은 검은색 0으로 하고 `masked_loss`를 켭니다. 마스크가 없으면 전체를 학습합니다. 자르기를 바꾸면 다시 만들고 글자를 학습할 때는 글자도 흰색으로 둡니다.

> [!NOTE]
> `vocab_pack`은 T5 임베딩에 일본어, 한국어, 중국어 행을 추가합니다. JSON과 가중치를 짝지어 캐시, 학습, 추론에 같은 팩을 씁니다. 팩 변경은 캡션 수정 시각에 반영되지 않아 9장대로 TE를 다시 만듭니다.

## 5. 통합 학습 설정

[학습 화면](/train)에서 일반 Anima 설정을 확인합니다. `base.toml → presets.toml → methods/<method>.toml → CLI` 순서로 적용합니다. 같은 항목은 학습 방법의 설정이 프리셋보다 우선하므로 방법을 바꾸면 배치 크기와 교체할 블록 수를 다시 확인합니다.

![어댑터, 학습 레시피 및 TOML 키](/guide/05-train.png)

### 저장과 실행 전 점검

**어댑터**와 **학습 레시피**를 선택합니다. **기본 설정**에서 랭크, 알파, 출력 이름, 학습률, 에포크 수를 지정합니다. **고급 설정**은 그룹별로 펼칠 수 있습니다. 검색창에 키를 정확히 입력하면 해당 항목만 표시합니다. 값의 출처 배지는 항상 표시되며, **설명 표시**로 매개변수 설명 텍스트를 전환할 수 있습니다. 폼을 저장한 뒤 **소스**에서 TOML을 편집합니다. 샘플 프롬프트는 한 줄에 하나씩 입력합니다. 줄 안의 쉼표는 그대로 남습니다.

```toml
sample_prompts = ["a red kite, blue sky", "a red kite, sunset"]
```

저장한 뒤 실행 전 점검을 합니다. 캐시가 부족하면 **전처리 → 학습**을 선택합니다. 이어서 학습할 체크포인트가 있으면 새로 시작하기 전에 출력 폴더부터 확인합니다.

### 매개변수 사전 · LoRA 기준

`base.toml → presets.toml / user_presets.json → gui-methods/<variant>.toml → CLI`

| 키 | 값 또는 예 | 효과와 주의점 |
| --- | --- | --- |
| `network_dim` | 32 | 랭크입니다. 여러 자세에서 세부 묘사가 부족할 때 높입니다. 옵티마이저 메모리가 늘어납니다. |
| `network_alpha` | 128 | 일반 배율은 128/32 = 4입니다. 변경 시 학습률을 확인합니다. |
| `down_init` | `weight_svd` | 베이스 특이 벡터로 초기화합니다. 비교할 때 고정합니다. |
| `learning_rate` | 5e-5 | 초반부터 자세가 고정되면 낮춥니다. |
| `lr_scheduler` | `constant_with_warmup` | Scheduler가 예열 후 학습률을 유지합니다. |
| `optimizer_type` | AdamW | Anima 옵티마이저 키입니다. 재개할 때 상태를 유지합니다. |
| `max_train_epochs` | 8 | 반복분까지 포함한 순회 횟수입니다. 이전 저장본과 비교합니다. |
| `gradient_accumulation_steps` | 2 | GPU 한 장에서 배치 1이면 두 장마다 갱신합니다. |
| `max_grad_norm` / `clip_mode` | `median` | 고정 방식은 노름 상한을 씁니다. 이 레시피는 노이즈 구간별 중앙값의 두 배로 미니배치마다 제한합니다. |
| `blocks_to_swap` | 0 | 고정 블록을 RAM으로 옮깁니다. 전송량을 확인합니다. |
| `gradient_checkpointing` | true | 재계산으로 최대 VRAM을 줄입니다. |
| `unsloth_offload_checkpointing` | true | 체크포인팅을 켜고 활성값을 RAM으로 옮깁니다. |
| `int8` | off / fwd / full / stream | 고정 선형층을 양자화하고 같은 배치로 비교합니다. |
| `stream` | fp32 / bf16 | 잔차 정밀도에 따라 결과가 달라져 추론과 맞춥니다. |
| `channel_scaling_alpha` | 0.5 | 초기 입력 채널을 조정합니다. 0이면 끕니다. |
| `torch_compile` | true | 로드 후 블록을 컴파일합니다. 예열 시간을 잡습니다. |
| `caption_dropout_rate` | 0.1 | 일부 캡션을 비워 CFG에 대비합니다. |
| `use_shuffled_caption_variants` | true | 저장한 태그 순서 변형을 씁니다. |
| `masked_loss` | false | 마스크 정렬 후 켭니다. |
| `sigma_lowres` | false | `sigma_demote`로 작은 잠재 표현을 함께 만듭니다. |

`save_every_n_epochs`는 두 에포크마다 비교용 가중치를 저장합니다. `checkpointing_epochs`는 옵티마이저, Scheduler, 난수 상태를 포함한 복구본을 갱신합니다. 같은 출력으로 재개하고 로그에서 스텝을 봅니다. 랭크나 데이터를 바꾸면 새 이름을 쓰고 기존 상태를 보관합니다.

## 6. 학습법별 메모리와 배포

### 학습 방법 선택

| 그룹 | 선택 기준 |
| --- | --- |
| LoRA 계열 | 처음에는 `LoRA`와 기본 레시피를 선택합니다. 시간 단계에 따른 제어에는 `T-LoRA`를 사용합니다. `HydraLoRA`를 선택하면 오른쪽에서 전역 라우팅과 레이어별 MoE를 고를 수 있습니다. `REPA + AdaLN`에는 PE 특징이, `σ 해상도 감소`에는 같은 이미지의 저해상도 잠재 변수가 필요합니다. |
| [증류 & Soup](/experimental) | `Turbo 4-step`은 DP-DMD로 증류합니다. `Seed Soup`은 시드를 바꿔 학습한 결과를 합칩니다. |
| [EasyControl](/easycontrol) | 범용 `EasyControl`이나 준비한 이미지 쌍에 맞는 작업을 고릅니다. |
| 사용자 정의 변형 | 레시피를 복제하고 고유 ID를 붙입니다. LoKr와 LoHa는 [MOSS-Image · 학습 설정](/moss/train)에서 사용합니다. |

### T-LoRA / HydraLoRA / REPA / σ-demote

| 레시피 | 효과와 비용 | ComfyUI |
| --- | --- | --- |
| LoRA | 가벼운 기준이며 동적 라우팅은 없습니다. | LoraLoader |
| T-LoRA | 시간에 따라 랭크를 제한합니다. 메모리는 비슷하며 정적 결과와 비교합니다. | LoraLoader / Bake |
| HydraLoRA · Global | 전체 층이 경로를 공유합니다. 전문가 헤드 수만큼 상태가 늘어납니다. | Anima Adapter Loader |
| HydraLoRA · Per-Layer MoE | 층별로 전문가를 선택해 라우터와 활성값이 늘어납니다. | Anima Adapter Loader |
| LoRA · REPA + AdaLN | PE-Spatial과 표현을 맞추고 정규화 변조를 학습합니다. 특징 캐시와 손실 계산이 늘어납니다. | LoRA · AdaLN 키 확인 |
| LoRA · σ-demote | 일부 노이즈 구간에서 작은 사본으로 계산을 줄입니다. 디스크가 더 필요하고 원래 크기도 처리해야 합니다. | LoraLoader |

### DP-DMD Turbo · 4-step

[증류 & Soup](/experimental)의 Turbo로 CFG 4 교사를 네 스텝 학생으로 증류합니다. 소수의 프롬프트로 시작해 앵커와 학생 랭크, 반복 횟수를 확인합니다. 전용 설정을 사용하며 학습에 없는 문장으로 평가합니다. 저장한 LoRA에 `--infer_steps 4 --cfg 1.0`을 적용해 강한 유도를 두 번 걸지 않습니다.

```bash
make turbo
make test TURBO=1
```

### ΔW Soup · Seed Soup

![시드 결합 단계와 이번 실행 대상](/guide/10-experimental-soup.png)

[증류 & Soup](/experimental)에서 ΔW Soup을 열고 필수 항목인 `path_pattern`에 `kite/*`처럼 범위를 지정합니다. 이름을 붙이고 첫 실행은 `ft_args`를 비웁니다. 여러 번 학습하기 전에 선택한 이미지를 확인합니다.

1. `uncond_init` · 빈 캡션으로 초기화하는 선택 단계입니다. 기본 `no_uncond = true`로 건너뜁니다. `svd_slice`가 0이 아니면 그대로 둡니다.
2. `num_soup = 3` · 같은 베이스와 데이터로 시드만 바꿔 일반 LoRA 세 개를 학습합니다.
3. `ΔW` · 실제 가중치 변화량을 평균한 뒤 SVD로 랭크를 줄입니다. 시드별 편차가 클 때 쓰고 드문 특징이 남는지 확인합니다.

### EasyControl · 조건과 목표 이미지 쌍

![EasyControl 채색 작업과 학습 설정](/guide/05b-train-easycontrol.png)

직접 맞춘 쌍은 범용 [EasyControl](/easycontrol)을 씁니다. 조건은 블록별 어댑터와 `b_cond` 게이트를 통해 자기 어텐션에 들어갑니다. 작업별로 쌍을 준비하고 방향을 확인한 뒤 조건과 목표 VAE, TE를 인코딩합니다. 같은 이름이나 목록으로 대응시킵니다. 뒤바꾸면 반대 편집을 학습합니다.

| `TASK` | 조건 → 목표 |
| --- | --- |
| `colorize` | 흑백 페이지 → 컬러 원본, 색 태그 확인 |
| `inpaint` | 가린 이미지 → 같은 구도의 원본 |
| `near_twins` | 같은 작가의 유사 이미지 → 정렬한 변형 |
| `phash_edit` | 지각 해시로 찾은 원본 → 지시대로 편집한 결과 |
| `region` | SAM3 색 영역 → 위치 절이 있는 인물 |
| `sanitize` | 글자가 있는 그림 → 같은 그림의 무문자판 |
| `subject` | 참조 피사체 → 같은 피사체의 다른 그림 |
| `subject_edit` | 인물 참조 → 요청한 변경을 적용한 목표 |

```bash
make i2i-stage TASK=colorize
make i2i-preprocess TASK=colorize
make easycontrol EASYADAPTER=colorize
```

## 7. 작업 대기열과 VRAM 반환, 실시간 그래프

[대기열](/queue)에서 작업 ID를 선택합니다. 브라우저 탭을 닫아도 `anima_daemon`이 작업을 계속합니다. 잠시 멈출 때는 **일시 정지**, 다른 작업에 GPU가 필요할 때는 **일시 정지 및 VRAM 반환**을 선택합니다. 같은 행에서 작업을 재개합니다.

![데몬 작업 대기열의 상태와 제어 버튼](/guide/07-queue.png)

콘솔은 SSE로 로그를 실시간으로 받습니다. 손실과 학습률(LR) 그래프는 눈금이 다르므로 같은 학습 단계에서 값을 비교합니다. 여러 실행 결과를 비교하려면 [TensorBoard를 시작합니다](/tensorboard).

TensorBoard에서 로그 폴더를 선택하고 시작합니다. 새 탭에서 스텝을 맞추고 손실이 달라진 시점의 학습률을 확인합니다. 뷰어를 중단해도 대기열에서 학습을 관리할 수 있습니다.

```diagram
queue-pipeline
```

![새 파이프라인의 예약 시각과 출력 경로](/guide/07b-queue-pipeline.png)

**새 대기열 파이프라인**에서 계열과 레시피, 프리셋을 고르고 입력 범위를 좁혀 별도 출력 경로를 정합니다. Anima는 `chain_preprocess`, MOSS는 `chain_cache`를 켜고 `config_snapshot`을 확인합니다. 이후 화면에서 수정해도 등록한 설정은 유지됩니다. 디스크의 이미지와 캐시는 실행이 끝날 때까지 그대로 둡니다.

Anima는 전처리에 성공하면 저장해 둔 `chain_train`을 등록합니다. `chained_job_id`로 로그를 찾습니다. MOSS는 캐시, 필요한 교사 캐시, 학습을 각각 순서대로 등록합니다. ID별로 확인하고 캐시가 실패하면 대기열을 일시 정지해 후속 작업을 점검합니다.

> [!NOTE]
> `not_before`에는 `HH:MM` 또는 `YYYY-MM-DD HH:MM`을 씁니다. 서버 현지 시각으로 다음 23:30에 FIFO 끝에 들어가므로 앞 작업이 길면 늦게 시작합니다. 대기열 정지는 새 시작을 보류합니다. 일반 일시 정지는 VRAM을 유지합니다. 지원하는 `train.py` 작업에서 반환을 선택하고 응답을 기다립니다.

![콘솔의 작업별 샘플과 하드웨어 요약](/guide/11-console-samples-hw.png)

[대기열](/queue)에서 작업을 선택하고 콘솔에서 같은 스텝의 Loss와 LR을 비교합니다. 작업별 샘플에서 폴더를 확인한 뒤 같은 프롬프트의 결과를 에포크별로 비교합니다. 일치하는 폴더가 없으면 목록이 비어 있습니다. 샘플 주기와 로그를 먼저 확인하고 생성 시 VRAM도 기록합니다.

## 8. 가중치 병합과 SVD 추출

[병합 도구](/merge)에서 새 출력 경로를 지정해 원본을 보존합니다.

- **DiT에 반영** — 베이스와 어댑터를 고르고 호환성을 확인합니다. `--allow-partial`은 지원하지 않는 부분을 건너뛰므로 빠지는 항목부터 확인합니다.
- **여러 LoRA 병합** — 파일별로 배율을 지정하고 합산 또는 가중 평균을 선택합니다.
- **차이 추출** — 원본과 미세 조정한 체크포인트를 고릅니다. 차이를 분석한 뒤 SVD 랭크를 정하고 LoRA를 저장합니다.

![DiT 반영, 여러 LoRA 병합, 체크포인트 간 차이 추출](/guide/08-merge.png)

### Pixel Head · 조건을 맞춘 비교

```bash
make test NOLORA=1
make test
make test SPECTRUM=1
make test TURBO=1 PIXEL=1
make gen SPECTRUM=1
make merge ADAPTER_DIR=output/ckpt MULTIPLIER=0.8
```

시드, 샘플러, 크기, 시프트, 잔차 정밀도를 기록합니다. Euler shift 3에서 20–50스텝 또는 Turbo 네 스텝을 씁니다. `PIXEL=1`로 VAE 디코더를 바꾸고 `PIXEL_HEAD`로 파일을 지정합니다. ×1은 원본 크기, v2는 VAE에 가까운 결과, Sharp는 윤곽 강조, RGBA는 투명도 미리보기입니다. ×2는 픽셀 수가 네 배입니다.

### ComfyUI · UNETLoader / LoraLoader

UNETLoader로 DiT를, CLIPLoader로 텍스트 가중치를 불러오고 맞는 VAE를 연결합니다. LoRA와 T-LoRA는 `ComfyUI/models/loras/`에 두고 LoraLoader로 엽니다. 병합한 DiT는 UNETLoader로 한 번만 적용합니다. HydraLoRA는 `_moe` 파일도 보관하고 **Anima Adapter Loader** 전용 노드로 라우팅을 유지합니다. `make test HYDRA=1`과 대조합니다.

## 9. 문제 해결과 VRAM별 권장 설정 · OOM

| VRAM | 처음 시도할 설정 |
| --- | --- |
| 8 GB | `low_vram`, 배치 1, 512, 체크포인트 오프로딩 |
| 12 GB | 배치 1, 768, 그래디언트 체크포인팅 사용 |
| 16 GB | 896이나 1024에서 최대 사용량 확인 |
| 24 GB+ | 1024부터 시작해 배치 크기와 해상도를 번갈아 한 항목씩 올리기 |

> [!WARNING]
> 샘플이 검게 나오면 텍스트 인코더(TE) 출력이 잘렸는지 확인합니다. Anima는 학습과 추론 모두 최대 길이까지 패딩해야 합니다. 수정한 뒤 캐시를 다시 만듭니다.

CJK 어휘 팩을 바꾸거나 꺼도 캡션 파일의 수정 시각은 그대로입니다. 추론과 같은 어휘 설정으로 TE 캐시를 다시 만듭니다.

```bash
make preprocess-te ARGS="--only te"
```

`anime_tools`에서 내보낸 결과가 오래됐다고 알리면 편집한 캡션을 저장하고 오래된 변형을 다시 생성합니다. 작업 공간을 다시 내보낸 뒤 전처리를 시작합니다.

| 증상 | 조치 순서 |
| --- | --- |
| OOM | 다른 생성을 멈추고 배치 1, 체크포인팅, 오프로딩, 해상도 축소 후 재생성 순으로 진행합니다. 샘플 크기도 봅니다. |
| Black / CJK | 최대 패딩과 팩을 복구하고 TE를 새로 만든 뒤 베이스만 시험합니다. |
| `torch.compile` | 재컴파일이 반복되면 동적 길이, 샘플 크기, 이전 구간을 확인합니다. |
| HF 401 / 403 | 호스트 토큰과 같은 계정의 승인을 확인합니다. |
| Export | 저장, 내보내기, 작업 캡션 확인 후 TE를 갱신합니다. |
| Disk < 30 GB | 마운트를 확인하고 예전 샘플을 옮긴 뒤 복구 상태를 보존합니다. |
