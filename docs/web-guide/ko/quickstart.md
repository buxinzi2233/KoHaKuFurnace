# KoHaKuFurnace · 빠른 시작 안내서 · 첫 LoRA 학습

> [!NOTE]
> 이미지와 가중치가 준비됐다면 10분 안에 작업을 등록하는 것이 목표입니다. 다운로드, 인코딩, 컴파일, 학습 시간은 별도입니다. 한 경로를 골라 작업 ID와 비교할 프롬프트를 기록합니다.

## 1. 60초 안에 모델 계열 선택

| 기준 | Anima | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 입력 | Danbooru + `.txt` | Layout-JSON / `text` | 자연어 `.txt` |
| 첫 실험 | 캐릭터, 태그 제어, 만화 마스크 | 화풍 전이, 구도, 이미지 쌍 편집 | 자연어 묘사 충실도 및 A/B 배율 비교 |
| VRAM | 8–12 GB · `low_vram` | 12–16 GB · int8 | 12–24 GB · `qwen_auto` 블록 스왑 |
| 어댑터 | LoRA / T-LoRA / HydraLoRA / EasyControl | LoRA / LoKr / LoHa | LoRA / LoKr / LoHa |
| 사용처 | ComfyUI · Anima DiT | ComfyUI · MOSS-Image | Diffusers / ComfyUI · Qwen-Image-2.1 |

생성에 사용할 베이스를 먼저 정합니다. 세 계열 모두 동일한 Kohaku Gems 정방향 워크플로우(워크벤치 → 데이터 정리 → 전처리 → 학습 설정 → 테스트 생성)와 [데이터 정리](/curation)를 공유하며, 캐시와 LoRA는 모델별로 따로 만듭니다. 이미지 쌍은 [EasyControl](/easycontrol) 또는 [MOSS i2i](/moss/i2i)를 참고합니다.

## 2. 5분 동안 작업 환경과 가중치 확인

> [!TIP]
> Lite Web Mode에서는 PyTorch가 없어도 전체 설정을 편집하고 TOML 문법을 확인할 수 있습니다. 버킷 분포를 미리 보고 로컬 모델 목록도 오프라인으로 확인할 수 있습니다.

처음 빌드할 때는 Python 3.13, uv, Node.js, pnpm을 설치하고 저장소 루트에서 다음 명령을 실행합니다. `make sync`는 선택한 PyTorch 구성을 유지합니다.

```bash
make sync
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
make gui
```

`http://127.0.0.1:7865/`에 접속해 왼쪽 위 **KoHaKuFurnace** 아래에서 모델 계열을 선택합니다. 화면이 좁으면 먼저 메뉴를 엽니다. 다음부터는 `make gui`로 시작합니다. 화면을 업데이트하면 의존성을 다시 설치하고 빌드합니다. 작업 등록 전에 GPU와 데몬 상태를 확인합니다.

![다크 테마의 Anima 워크벤치와 작업 바로가기](/guide/01-workbench.png)

![호스트와 GPU 사용량 및 준비된 파일 수](/guide/01c-telemetry.png)

[홈](/)에서 GPU 사용률과 VRAM 점유량을 따로 읽습니다. 메모리가 가득 찬 채 사용률이 0%라면 CPU 디코딩과 디스크 읽기를 확인합니다. 가장 큰 배치에서 온도와 소비 전력을 기록합니다. 오프로딩 전에 RAM과 스왑을 확인하고 스왑이 계속 늘면 한 번에 처리하는 분량을 줄입니다. 작업 폴더와 모델 폴더가 같은 디스크를 쓰면 여유 공간도 공유합니다.

준비 상태에서 이미지, Anima 잠재 표현, TE, PE, MOSS 캐시와 설치 파일 수를 확인합니다. 건수가 0인 단계부터 살펴봅니다. 해상도에 따라 한 이미지에서 여러 캐시가 생기며 건수가 같아도 캡션이 오래됐을 수 있습니다.

![디스크 여유 공간과 토큰 확인 결과, 펼쳐 놓은 Anima 팩](/guide/02-models.png)

### ComfyUI · `models_root` · `asset_paths`

[모델](/models)에서 카탈로그 하위 폴더를 담은 상위 경로를 루트로 지정합니다. ComfyUI 가중치는 팩을 펼쳐 해당 행에 실제 `.safetensors` 파일명까지 지정합니다. 폴더 항목은 디렉터리를 연결합니다. 새로 고친 뒤 경로와 크기를 대조합니다. 개별 경로가 우선하며 값을 비우면 루트 설정을 따릅니다.

> [!WARNING]
> 선택 사항인 CLI 심볼릭 링크는 `models/`를 사용자 루트에 연결합니다. 양쪽 경로를 확인하고 실제 디렉터리와 충돌하면 원본을 보존합니다. 개별 파일 지정은 링크에 반영되지 않습니다.

Anima는 DiT, Qwen3 0.6B, VAE, 어휘 팩을 확인합니다. MOSS는 Base와 int8 파일 두 개를 확인합니다. 누락한 항목만 선택합니다. 접근 제한 모델은 계정 승인 후 호스트에서 `hf auth login`을 실행합니다.

![모델 계열별 하드웨어 프리셋 관리](/guide/09-preset-manager.png)

**하드웨어 프리셋 관리**에서 계열과 기본값을 확인합니다. Anima는 16 GB 이상에서 `default`, 작은 카드에서는 체크포인팅과 Unsloth 오프로딩을 켜는 `low_vram`부터 시도합니다. 고유한 이름을 정하고 항목과 추가 JSON을 저장한 뒤 상단에서 선택합니다. 레시피를 바꾸면 적용값을 다시 확인합니다.

```json
{"gradient_checkpointing": true, "unsloth_offload_checkpointing": true}
```

## 3. 10분 안에 Anima 학습 등록

1. `image_dataset/`에 근접 사진과 전신 사진을 섞어 15–40장의 서로 다른 이미지와 같은 이름의 캡션을 둡니다. 학습에 없는 장면으로 시험합니다.
2. [데이터 정리](/curation)에서 다시 스캔하고 중복을 제외한 뒤 누락된 태그를 채웁니다. 트리거 표기를 통일하고 저장한 다음 작업 공간을 내보냅니다. 편집 후 다시 내보냅니다.
3. [전처리](/preprocess)에서 해상도 하나를 고르고 가장 넓은 이미지의 자르기 결과를 봅니다. 글자가 없으면 OCR을 끕니다. 저장하고 실행해 VAE와 TE 완료를 확인합니다.
4. [학습](/train)에서 LoRA와 출력명 `kite_a`, 랭크 32를 선택합니다. 아래 두 줄을 입력하고 저장한 뒤 사전 점검합니다. 캐시가 준비됐으면 학습을 시작합니다. 3번과 4번을 묶으려면 **전처리 → 학습**만 한 번 누릅니다. 학습 후에는 Anima [테스트 생성](/test)에서 결과를 바로 확인할 수 있습니다.

쉼표를 유지하고 한 줄에 한 문장씩 넣습니다. `kitepilot`을 실제 트리거로 바꿉니다. 등록 전에 `sample_every_n_epochs = 2`로 설정해 2, 4에포크를 비교합니다. 샘플 크기도 선택한 해상도에 맞춥니다.

```text
kitepilot, red jacket, close-up, cloudy sky
kitepilot, full body, walking through snow
```

![콘솔의 작업별 샘플과 하드웨어 요약](/guide/11-console-samples-hw.png)

[대기열](/queue)에서 작업을 선택하고 콘솔에서 같은 스텝의 Loss와 LR을 비교합니다. 작업별 샘플에서 폴더를 확인한 뒤 같은 프롬프트의 결과를 에포크별로 비교합니다. 일치하는 폴더가 없으면 목록이 비어 있습니다. 샘플 주기와 로그를 먼저 확인하고 생성 시 VRAM도 기록합니다.

## 4. 10분 안에 MOSS-Image 시작 · 캐시 → 학습 → 테스트

![라이트 테마의 MOSS 학습 설정과 항목별 키](/guide/06-moss-light.png)

1. 왼쪽 위에서 **MOSS**로 전환하고 상단에서 **기본 int8**을 선택합니다. 사이드바의 [데이터 전처리](/moss/preprocess)에서 `src`에 이미지와 캡션이 있는 폴더를 지정합니다. `out`은 `post_image_dataset/moss/kite`, `caption_format`은 `layout_json`으로 설정하고 **크기 미리보기**로 인코딩 해상도를 확인한 뒤 저장하고 **전처리 실행**을 누릅니다(캡션만 수정했다면 하단 **텍스트 캐시만 다시 인코딩** 사용).
2. 캐시 생성이 끝나면 [학습 설정](/moss/train)을 엽니다. Base에서 **어댑터**는 LoRA, **학습 레시피**는 기본으로 선택합니다. 선택적 레시피는 후반 블록에서 화풍을 학습하고 자기 증류는 필요할 때 교사 캐시를 추가합니다. `cache`를 앞의 `out`과 맞추고 별도 `.safetensors` 출력 경로를 지정한 뒤 하단의 **학습 시작**을 누릅니다.
3. 저장이 끝나면 [테스트 생성](/moss/test)에서 `lora`에 가중치 파일을 지정합니다. `prompt_format`, `text_encoder`, `prompt_tail`을 맞추고 시드 42로 **테스트 생성 시작**을 누릅니다. 갤러리를 새로 고쳐 다른 자세에서 인물과 배경을 비교합니다.

### Qwen-Image-2.1 · 캐시 → 학습 → A/B 테스트

왼쪽 위에서 **Qwen**으로 전환하면 동일한 3단계로 진행할 수 있습니다. [모델 관리](/models)에서 `models/qwen_image_2.1`(또는 `ANIMA_QWEN21_MODEL_DIR`)을 확인하고, [데이터 전처리](/qwen/preprocess)에서 32픽셀 정렬 크기 미리보기와 중복 파일명 없음을 점검한 뒤 캐시를 실행하고, [학습 설정](/qwen/train)의 `qwen_auto` 프리셋으로 학습한 다음 [테스트 생성](/qwen/test)의 A/B 갤러리에서 배율별 결과를 비교합니다.

> [!WARNING]
> 상단 **하드웨어 프리셋**에서 int8 또는 bf16을 선택하고 학습 설정의 **VRAM 및 엔진** 카드에서 적용값을 확인합니다. int8 프리셋을 적용하면 테스트 생성에 `int8 = "on"`과 `blocks_to_swap = 0`이 자동으로 설정됩니다. LoHa는 학습과 테스트 모두 bf16을 씁니다.

## 5. 권장 시작값과 최대 사용량 확인

| GPU | Anima · batch 1 | MOSS-Image | Qwen-Image-2.1 |
| --- | --- | --- | --- |
| 8 GB | `low_vram` · 512 | `moss_low_vram` · 512 · TE 먼저 확인 | `qwen_auto` · 768 · 블록 스왑 |
| 12 GB | `low_vram` · 768 | int8 · 768 | `qwen_auto` · 768 / 1024 |
| 16 GB | `default` · 896 / 1024 | int8 · 1024 | `qwen_auto` · 1024 |
| 24 GB+ | `default` · 1024 → 1280 | int8 / bf16 · 1024 | `qwen_auto` · 1024 → 1280 |

> [!TIP]
> 캐릭터는 일반 LoRA로 의상과 배경을 바꿉니다. 화풍은 여러 소재에 작가 태그를 통일하고 MOSS에서 LoRA와 Selective를 비교합니다. 같은 세부 묘사가 반복되면 이전 체크포인트부터 비교합니다.

### 대기열을 떠나기 전 확인

대기열 실행 상태를 확인합니다. Anima는 전처리 성공 후 학습을 등록하고 MOSS는 단계별로 등록합니다. 실패하면 다시 등록하기 전에 로그 끝부분을 읽습니다. 브라우저는 다시 연결할 수 있지만 호스트는 절전 상태로 두지 않습니다. 완료 후 `output/ckpt/` 또는 `output/ckpt_moss/`의 파일명, 프롬프트, 시드를 기록합니다.

```text
kite_a · seed 42 · 768 × 768
A · base · multiplier 0
B · epoch 2 · multiplier 1
C · epoch 4 · multiplier 1
```

### 전체 기본 규칙서

[I · Anima LoRA](/guidebook?book=anima) · [II · MOSS-Image](/guidebook?book=moss) · [III · Qwen-Image-2.1](/guidebook?book=qwen) · [IV · 시스템 구성과 CLI 부록](/guidebook?book=architecture)
