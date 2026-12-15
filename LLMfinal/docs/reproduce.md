# 실행 및 검증 안내

처음 실행할 때는 **1. 제출 파일 확인 → 2. CPU 게임·API 확인 → 3. CUDA 실제 답변 생성** 순서로 진행합니다. 현재 `main`의 3단계는 V10 Epoch 1과 그림자 기본 모델을 불러옵니다.

## 1. 파일 및 저장된 평가 검증

로그인 없이 접근 가능한 공개 제출용 사본입니다. Git과 Python 3.11 이상이 필요합니다. 게임 패키지 137개 파일과 현재 V10 학습 코드·문답 252개·어댑터를 확인합니다. V04 보존 문답 48개, 발표자료, 기존 6문항 채점도 별도로 확인합니다. 외부 모델을 다운로드하거나 학습하지 않습니다.

```powershell
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

폴더 일부를 개별 다운로드하는 대신 저장소를 통째로 클론하세요. 파일 검증은 현재 V10 어댑터·학습 코드·문답 252개와 V04 비교용 보존 자료를 각각 확인합니다.

## 2. CPU에서 게임과 API 재현

`LLMfinal-repo/LLMfinal`에서 실행합니다. 아래 `py -3.12` 또는 `python3.12`가 실행되지 않으면 먼저 64비트 Python 3.12를 설치합니다. 가상환경을 활성화할 필요는 없습니다.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv-cpu
$p = '.\.venv-cpu\Scripts\python.exe'
& $p -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
& $p -m pip install -r requirements-smoke.txt
& $p -X utf8 -B prepare_runtime.py smoke
& $p -X utf8 -B -m unittest -v test_v10_preview test_public_game test_prepare_runtime
```

Linux:

```bash
python3.12 -m venv .venv-cpu
source .venv-cpu/bin/activate
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-smoke.txt
python -X utf8 -B prepare_runtime.py smoke
python -X utf8 -B -m unittest -v test_v10_preview test_public_game test_prepare_runtime
```

`Ran 16 tests`와 `OK`가 성공 기준입니다. 실제 게임 코드와 데이터로 API, 시연 3개 사건, 거래 처리와 결과 집계를 점검합니다. AI 답변만 테스트용으로 대체하며, GPU 추론이나 실제 답변 품질을 검증하는 테스트는 아닙니다.

추가 명령은 공개 앱 진입점, V10 체크포인트·복원·기본 실행 경로, 가상 계좌 확인을 점검합니다. 브라우저에서 JavaScript를 실행하거나 GPU 답변을 생성하는 테스트는 아닙니다. Windows에서 `py -3.12`가 없다면 설치된 64비트 Python 3.12의 실행 파일을 지정하여 같은 방식으로 가상환경을 만드세요.

[제출 데이터 목록](data-inventory.md) · [2026-12-15 새 환경 점검](reproduction-audit-20261215.md)

## 3. 실제 V10 게임 실행

검증 환경 기록: Python 3.12.16, PyTorch 2.6.0+cu124, Transformers 4.53.3, PEFT 0.16.0, bitsandbytes 0.46.1, FastAPI 0.115.14, uvicorn 0.34.3. 호환 CUDA GPU가 필요합니다.

1. CPU 테스트와 별도의 Python 3.12 가상환경을 만든 뒤, 그 환경의 `python`으로 실행합니다. 위의 CPU 환경 생성 명령에서 `.venv-cpu`를 `.venv-gpu`로 바꾸고 Windows에서는 `.\.venv-gpu\Scripts\Activate.ps1`, Linux에서는 `source .venv-gpu/bin/activate`로 활성화합니다. Windows에서 활성화가 차단되면 각 명령의 `python` 대신 `.\.venv-gpu\Scripts\python.exe`를 사용합니다. 기존 검증 환경과 같은 CUDA 12.4 빌드 예시입니다.

```powershell
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r requirements-gpu.txt
python -X utf8 -B prepare_runtime.py preflight
```

`preflight`는 NVIDIA CUDA와 NF4 연산을 작은 텐서로 확인합니다. 통과하지 못하면 GPU·드라이버·설치한 PyTorch 빌드를 먼저 확인하세요. 이 명령은 모델을 받거나 실행하지 않습니다.

2. 저장소 밖에 **V10 전용 실행 폴더**를 정하고 `LLMfinal`에서 실행합니다. V04의 실행 작업 폴더와 세이브를 재사용하지 않습니다. 공개 모델 파일에 약 11 GB가 필요하므로 충분한 공간을 확보하세요.

```powershell
python -X utf8 -B prepare_runtime.py restore --workspace ../../llmfinal-main-v10-runtime --download-public
python -X utf8 -B prepare_runtime.py check --workspace ../../llmfinal-main-v10-runtime
python -X utf8 -B prepare_runtime.py launch --workspace ../../llmfinal-main-v10-runtime
```

`restore`는 [공개 B12 ZIP](../research/2026-12-14/B12/)에서 V10 Epoch 1 체크포인트를 골라 해시를 확인합니다. Qwen3-4B·E5·BGE는 고정 리비전과 SHA-256으로 복원하며 개인 Drive는 필요하지 않습니다. 학교 서버가 이미 가진 모델을 쓰려면 `--source-home`을 지정합니다. 검증에 실패하면 기존 파일을 덮어쓰거나 V04로 자동 전환하지 않습니다.

3. `MODEL READY`에서 V10과 그림자 기본 모델을 확인한 뒤 [로컬 시연](http://127.0.0.1:8768/?demo=1)을 엽니다. 사건 시작 → 두 답변 생성·확인 → A/B 선택 → 가상 계좌 변화 순서로 검증합니다. 원격 서버는 SSH로 로컬 포트 `8768`을 전달합니다. [학교 GPU 첫 사건 검증 절차](../research/v10-game-preview/README.md)와 [과거 V04의 GPU 시연 기록](v07-verification-20261210.json)은 별개입니다.

## 기존 V04 학습 입력 재실행

V04 학습은 현재 게임을 실행하기 위한 선행 단계가 아닙니다. [V04 보존 브랜치 안내](https://github.com/HCG0313/LLMfinal-public/blob/archive/v04-submission/LLMfinal/docs/reproduce.md)와 별도 작업 폴더를 사용하세요. 아래 명령은 그 이력의 재학습 예시입니다.

```text
python -X utf8 -B training/RUN_TRAIN.py training/inputs/STEP19_7_V5_GAME_CONTEXT_TRAINING_20261208_V04_LIGHT.zip --parent-zip training/inputs/BUFFETT_V5_STEP19_7_LIGHT_20261208_220957_756872.zip --execute-existing-data-training
```

이번에 검증한 것은 입력 파일과 계보입니다. 학습을 다시 돌리거나 하드웨어 간 결과 가중치의 바이트 단위 일치를 확인한 것은 아닙니다.

## 모델 평가와 연구 기록

저장된 V04 6문항의 점수 재계산에는 1단계의 `verify_submission.py`를 사용합니다. 아래 `evaluate`는 과거 V04 평가용입니다. [보존 브랜치 안내](https://github.com/HCG0313/LLMfinal-public/blob/archive/v04-submission/LLMfinal/docs/reproduce.md)로 준비한 별도 폴더를 사용하며, V10 작업 폴더를 사용하지 않습니다.

```bash
python -X utf8 -B prepare_runtime.py evaluate --workspace ../../llmfinal-runtime --output ../../llmfinal-new-eval
```

`research/`는 후속 연구 자료를 선별해 담은 곳으로, 모든 과거 후보 실험을 독립 재실행하는 패키지는 아닙니다.
