# KoHaKuFurnace · 완전 규칙서 III · Qwen-Image-2.1 매뉴얼

Qwen-Image-2.1은 Anima 및 MOSS-Image와 동일한 Kohaku Gems 화면, 데몬 작업 대기열, 데이터 정리 워크스페이스를 공유하는 세 번째 네이티브 모델 라인입니다. Qwen3-VL 텍스트 인코더와 32픽셀 정렬 원본 비율 잠재 표현을 사용합니다.

## 1. Qwen-Image-2.1 전환과 로컬 가중치 경로 확인

좌측 상단의 **Anima | MOSS | Qwen** 스위치에서 **Qwen**을 선택하거나 `make gui LINE=qwen` / `.venv/bin/python -m gui --mode qwen` 명령으로 바로 실행할 수 있습니다. 좌측 메뉴는 세 모델 모두 동일한 정방향 워크플로우를 따릅니다: [워크벤치](/) → [데이터 정리](/curation) → [데이터 전처리](/qwen/preprocess) → [학습 설정](/qwen/train) → [테스트 생성](/qwen/test).

Qwen-Image-2.1은 표준 Diffusers 폴더 구조를 아래 우선순위로 해석합니다.

| 우선순위 | 지정 방식 | 설명 |
| --- | --- | --- |
| 1 | 고급 설정 `model_dir` | 현재 캐시·학습·테스트 단계에만 적용 |
| 2 | 환경 변수 `ANIMA_QWEN21_MODEL_DIR` | 셸 환경 또는 저장소 루트의 `.env`에 설정 |
| 3 | 기본 폴더 `models/qwen_image_2.1/` | `model_index.json`, `transformer/`, `text_encoder/`, `vae/`, `scheduler/` 필요 |

[모델 관리](/models) 페이지의 Qwen-Image-2.1 로컬 가중치 카드에서 실제 경로와 설치 여부를 확인할 수 있으며, `model_index.json`이 없으면 전처리·학습·테스트 상단에 호박색 안내 배너가 표시됩니다.

> [!NOTE]
> Qwen-Image-2.1과 Qwen3-VL은 용량이 크므로 백엔드가 모든 Qwen 데몬 작업에 `stall_timeout = 900`초를 적용해 최초 로딩 및 `torch.compile` 워밍업 중 오탐 중단을 방지합니다.

## 2. 캐시 인코딩, 32픽셀 크기 미리보기와 중복 파일명 방지

[데이터 전처리](/qwen/preprocess) 상단 카드에는 소스 폴더, 캐시 폴더 및 6개 스캔 지표(원본 이미지, 캐시된 잠재 표현, 유효 텍스트 캐시, 캡션 보유, 만료 텍스트 캐시, 중복 파일명)가 표시됩니다.

```diagram
moss-vs-anima
```

![다크 테마의 Qwen-Image-2.1 데이터 전처리 및 인코딩 크기 미리보기 화면](/guide/12-qwen-preprocess.png)

### 세 가지 핵심 캐시 규칙

1. **공유 데이터 정리 + 순수 캐시 단계**: `src` 기본값은 `post_image_dataset/resized`로, [데이터 정리](/curation)에서 준비한 이미지와 `.txt` 캡션을 그대로 사용합니다. 자동 태깅, 위치 설명, OCR, 리사이즈가 필요하면 먼저 데이터 정리에서 실행하세요.
2. **자르기 없음·패딩 없음·32픽셀 정렬**: `resolution`은 목표 픽셀 면적 상한(약 `resolution²`)을 의미하며 `calculate_dimensions(resolution², w/h)`로 원본 비율을 유지한 채 가로·세로를 **32의 배수**로 맞춥니다. 「이미지 및 해상도」 우측의 **크기 미리보기** 버튼을 누르면 오프라인 상태에서 해상도 분포 막대와 전후 크기 표를 바로 확인할 수 있습니다.
3. **평면 파일명 키(중복 금지)**: 캐시는 `output/qwen21/cache/` 아래에 `{stem}.te.safetensors`와 `{stem}.latent.safetensors`로 평면 저장됩니다. 하위 폴더 간 동일한 파일명이 있으면 산호색 경고가 표시되고 중복을 해결할 때까지 실행이 잠깁니다.

```text
output/qwen21/cache/
  bocchi_001.latent.safetensors   # packed (T, 64) 잠재 표현
  bocchi_001.te.safetensors       # Qwen3-VL 자연 길이 임베딩 + mask
```

### 주요 옵션과 단축 동작

- **축소 이미지 저장(`save_crops`)**: 잠재 표현 인코딩에 실제 사용된 리사이즈 이미지를 함께 저장해 구도와 선명도를 직접 확인할 수 있습니다.
- **잠재 건너뛰기 / 텍스트 건너뛰기 / 캐시 덮어쓰기**: `.txt`만 수정했을 때는 체크박스를 건드리지 않고 하단 바의 **텍스트 캐시만 다시 인코딩** 버튼으로 `.te.safetensors`만 갱신할 수 있습니다.
- **고급 설정**: 여유 VRAM에 맞춰 자동 계산되는 `te_blocks_to_swap`과 `model_dir`을 지정할 수 있습니다.

> [!WARNING]
> Qwen-Image-2.1은 프롬프트를 최대 길이로 패딩하지 않습니다. 만료 텍스트 캐시(`stale_text`)가 0보다 크면 디스크의 `.txt`가 캐시보다 최신이므로 학습 전에 **텍스트 캐시만 다시 인코딩**을 실행하세요.

## 3. 학습 설정, 어댑터 선택과 블록 스왑

[학습 설정](/qwen/train)은 Anima·MOSS와 동일한 화면 구조를 갖추고 있습니다. 상단 카드에서 어댑터(`lora`, `lokr`, `loha`)와 출력 경로 및 안내를 확인하고, 중앙 탭 카드에서 **기본 / 고급 / 소스**를 전환하며, 하단 고정 바에서 저장·대기열 예약·전처리 후 학습·학습 시작을 수행합니다.

![Qwen-Image-2.1 학습 설정과 어댑터 선택 화면](/guide/12b-qwen-train.png)

| 항목 | 권장 시작값 | 역할과 주의사항 |
| --- | --- | --- |
| `algo` | `lora` (비교용 `lokr` / `loha`) | `lora`는 `kaiming` 및 `weight_svd` 초기화를 지원하며, `lokr`은 `factor`를 조정할 수 있음 |
| `rank` / `alpha` | `16` / 미지정(`= rank`) | 단일 캐릭터는 `16`으로 시작하고 화풍·대규모 데이터셋은 `32`로 확장 |
| `epochs` | `8` | 전체 캐시 순회 횟수. 중간 체크포인트 저장과 함께 비교 |
| `blocks_to_swap` | 상단 `qwen_auto` 프리셋으로 자동 결정 | Transformer 블록을 호스트 RAM으로 오프로드해 12–16 GB VRAM에 맞춤 |
| `compile_seq` | `bounded` 또는 `dynamic` | 가변 이미지 토큰 수와 자연어 길이에 맞춰 `torch.compile` 성능 최적화 |

상단 **하드웨어 프리셋** 메뉴에서 기본 프리셋을 선택하거나 **프리셋 관리**에서 Qwen 전용 사용자 프리셋을 별도로 저장할 수 있습니다(`gui/user_presets.json`의 `qwen` 영역).

> [!TIP]
> 첫 실행은 `qwen_auto` 프리셋으로 1에포크만 돌려 하단 [콘솔](/queue)에서 VRAM 피크와 스텝 속도를 확인하세요. 호스트 RAM 사용량이 높으면 `blocks_to_swap`을 줄이거나 `resolution`을 낮춰 조정합니다.

## 4. A/B 배율 테스트 생성과 비교 갤러리

체크포인트가 저장되면 [테스트 생성](/qwen/test)을 엽니다. Anima·MOSS와 동일한 UI로 LoRA 경로, 프롬프트, 해상도, 스텝 수, 시드, 출력 폴더를 설정할 수 있습니다.

- **자연어 프롬프트 권장**: 쉼표 태그 나열보다 피사체, 의상, 표정, 조명, 배경을 자연스러운 문장으로 서술할 때 가장 높은 품질을 보입니다.
- **A/B 배율 비교(`multipliers`)**: 같은 시드와 프롬프트로 `0.0`(베이스)과 `1.0`(LoRA 적용)을 함께 생성하면 하단 **최근 Qwen 테스트 출력** 갤러리가 `manifest.json`을 읽어 `×0`과 `×1`을 나란히 배치하고 라이트박스 확대를 제공합니다.

```text
An anime illustration of a character in a red jacket standing under soft morning light at a quiet train platform, clean linework, rich atmospheric depth.
```

## 5. 문제 해결 및 CLI 요약

| 증상 | 점검 항목 |
| --- | --- |
| 상단에 모델 미준비 경고 표시 | `ANIMA_QWEN21_MODEL_DIR` 또는 `models/qwen_image_2.1/model_index.json` 존재 여부 확인 |
| 중복 파일명 경고로 제출 버튼 잠김 | 하위 폴더 간 같은 이름(`a/01.png`, `b/01.png`)을 변경한 뒤 **다시 스캔** 클릭 |
| 캡션 수정이 학습에 반영되지 않음 | 상단 만료 텍스트 수치를 확인하고 하단 **텍스트 캐시만 다시 인코딩** 실행 |
| 첫 스텝 시작 전 긴 대기 시간 | Qwen3-VL 초기 로딩과 동적 컴파일에 수 분이 걸릴 수 있으므로 콘솔 로그를 확인하고 중복 제출 금지 |

CLI에서도 `anima_daemon`을 통해 동일한 단계를 실행할 수 있습니다.

```bash
make gui LINE=qwen
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/cache.py --src post_image_dataset/resized --out output/qwen21/cache --resolution 1024"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/train.py --cache output/qwen21/cache --output output/qwen21/qwen21_lora.safetensors --epochs 8"
make daemon-run ARGS="--stall-timeout 900 scripts/qwen21/generate.py --lora output/qwen21/qwen21_lora.safetensors"
```
