# 실행 및 검증 안내

> **이 문서는 main의 채점용 V04 재현 기준을 남긴 기록입니다.** 현재 `game/v10-epoch1` 브랜치에서 아래에 적힌 `git clone --branch main`으로 별도 복제하면 그대로 재현할 수 있습니다. 현재 브랜치를 실행하려면 [V10 설치·실행 안내](../research/v10-game-preview/README.md)를 따르세요.

처음 실행할 때는 **1. 제출 파일 확인 → 2. CPU 게임·API 확인 → 3. CUDA 실제 답변 생성** 순서로 진행합니다. 각 단계의 성공 범위는 다릅니다. 최신 연구 V10은 [B12 별도 검증](../research/2026-12-14/B12/)이며, 3단계 실행 명령은 V04를 불러옵니다.

## 1. 파일 및 저장된 평가 검증

로그인 없이 접근 가능한 공개 제출용 사본입니다. Git과 Python 3.11 이상이 필요합니다. 게임 파일, 학습 문답 48개, 학습 입력 ZIP과 선행 체크포인트, 발표자료, 저장된 6문항 채점을 확인합니다. 외부 모델을 다운로드하거나 학습하지 않습니다.

```powershell
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

폴더 일부를 개별 다운로드하는 대신 저장소를 통째로 클론하세요. [B12 공개 연구 자료](../research/2026-12-14/B12/)는 이 V07 게임 실행 절차에서 자동으로 불러오지 않습니다.

## 2. CPU에서 게임과 API 재현

`LLMfinal-repo/LLMfinal`에서 실행합니다. 아래 `py -3.12` 또는 `python3.12`가 실행되지 않으면 먼저 64비트 Python 3.12를 설치합니다. 가상환경을 활성화할 필요는 없습니다.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv-cpu
$p = '.\.venv-cpu\Scripts\python.exe'
& $p -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
& $p -m pip install -r requirements-smoke.txt
& $p -X utf8 -B prepare_runtime.py smoke
& $p -X utf8 -B -m unittest -v test_public_game test_prepare_runtime
```

Linux:

```bash
python3.12 -m venv .venv-cpu
source .venv-cpu/bin/activate
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-smoke.txt
python -X utf8 -B prepare_runtime.py smoke
python -X utf8 -B -m unittest -v test_public_game test_prepare_runtime
```

`Ran 16 tests`와 `OK`가 성공 기준입니다. 실제 게임 코드와 데이터로 API, 시연 3개 사건, 거래 처리와 결과 집계를 점검합니다. AI 답변만 테스트용으로 대체하며, GPU 추론이나 실제 답변 품질을 검증하는 테스트는 아닙니다.

추가 명령은 **공개 앱 진입점 테스트 3개와 복원 도구 테스트 3개**를 실행합니다. 웹 파일과 재무 API를 실제 앱에서 요청하고, GPU 모델을 준비하지 않았을 때는 가짜 답변을 만들거나 거래하지 않는지 확인합니다. 이 추가 명령은 웹 브라우저에서 JavaScript를 실행하는 테스트가 아닙니다. Windows에서 `py -3.12`가 없다면 설치된 64비트 Python 3.12의 실행 파일을 지정하여 같은 방식으로 가상환경을 만드세요.

[제출 데이터 목록](data-inventory.md) · [2026-12-15 새 환경 점검](reproduction-audit-20261215.md)

## 3. 실제 V07 게임 실행

검증 환경 기록: Python 3.12.16, PyTorch 2.6.0+cu124, Transformers 4.53.3, PEFT 0.16.0, bitsandbytes 0.46.1, FastAPI 0.115.14, uvicorn 0.34.3. 호환 CUDA GPU가 필요합니다.

1. CPU 테스트와 별도의 Python 3.12 가상환경을 만든 뒤, 그 환경의 `python`으로 실행합니다. 위의 CPU 환경 생성 명령에서 `.venv-cpu`를 `.venv-gpu`로 바꾸고 Windows에서는 `.\.venv-gpu\Scripts\Activate.ps1`, Linux에서는 `source .venv-gpu/bin/activate`로 활성화합니다. Windows에서 활성화가 차단되면 각 명령의 `python` 대신 `.\.venv-gpu\Scripts\python.exe`를 사용합니다. 기존 검증 환경과 같은 CUDA 12.4 빌드 예시입니다.

```powershell
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r requirements-gpu.txt
python -X utf8 -B prepare_runtime.py preflight
```

`preflight`는 NVIDIA CUDA와 NF4 연산을 작은 텐서로 확인합니다. 통과하지 못하면 GPU·드라이버·설치한 PyTorch 빌드를 먼저 확인하세요. 이 명령은 모델을 받거나 실행하지 않습니다.

2. 저장소 밖에 새 실행용 폴더를 정하고, `LLMfinal`에서 실행합니다. 아래 `../..`는 저장소와 같은 상위 폴더를 뜻합니다. 다른 제출 버전의 `v07-game` 실행 복사본이 있는 폴더를 재사용하지 마세요. 공개 모델 파일에 약 11 GB가 필요하므로 가상환경을 포함해 충분한 공간을 확보하세요.

```powershell
python -X utf8 -B prepare_runtime.py restore --workspace ../../llmfinal-runtime --download-public
python -X utf8 -B prepare_runtime.py check --workspace ../../llmfinal-runtime
python -X utf8 -B prepare_runtime.py launch --workspace ../../llmfinal-runtime
```

`restore`는 V04와 초기 V5를 제출본에서 복사하고, Qwen3-4B·E5·BGE 공개 모델은 [모델 핀](../package/Step19_게임_실행/MODEL_PINS.json)과 [검색 모델 핀](../package/Step19_게임_실행/game_runtime/rag_runtime/SEARCH_PINS.json)에 지정된 리비전과 SHA-256으로 복원합니다. 개인 Drive 접근은 필요하지 않습니다. 인터넷이 막힌 서버에서는 `--download-public` 대신 `--source-home /path/to/existing-home`을 지정합니다. 그 디렉터리 아래에 이미 `LLM/step15-probe.iX9mF8xW/base`와 `LLM/rag-model-cache`가 있어야 합니다. 기존 파일의 해시가 다르면 덮어쓰지 않고 실패 경로를 출력합니다.

3. [로컬 시연](http://127.0.0.1:8767/?demo=1)을 열고 사건 시작 → 멘토 답변 요청 → 두 의견 확인 → 가상 선택 순으로 진행합니다. 화면의 모델 준비가 끝난 뒤 질문합니다. 원격 GPU 서버를 쓰는 경우 서버의 로컬 포트 `8767`을 SSH로 전달해 브라우저에서 접속합니다. 실제 GPU와 브라우저에서 단일 사건을 확인한 증거는 12월 10일 [검증 기록](v07-verification-20261210.json)에 있습니다.

## 기존 V04 학습 입력 재실행

검증된 서비스는 위 V04 결과물을 그대로 씁니다. 학습 재실행은 필수가 아니며 모델 답변 확인을 위해 자동 실행되지 않습니다. 원본 V04 학습 입력 ZIP과 V03 선행 체크포인트 ZIP은 `training/inputs/`에 있습니다. Python 환경, 기본 모델, 초기 V5 입력이 맞는지 먼저 `verify_submission.py`와 `prepare_runtime.py check`로 확인합니다. GPU 학습 재실행 시 학습 스크립트는 `Path.home()/LLM`을 사용하므로, `HOME`(Linux) 또는 `USERPROFILE`(Windows)이 위 실행용 폴더를 가리키는 별도 셸에서만 다음 명령을 실행합니다. 결과는 그 폴더의 `LLM/outputs/`에 새로 기록되며 제출 어댑터를 교체하지 않습니다.

```text
python -X utf8 -B training/RUN_TRAIN.py training/inputs/STEP19_7_V5_GAME_CONTEXT_TRAINING_20261208_V04_LIGHT.zip --parent-zip training/inputs/BUFFETT_V5_STEP19_7_LIGHT_20261208_220957_756872.zip --execute-existing-data-training
```

이번에 검증한 것은 입력 파일과 계보입니다. 학습을 다시 돌리거나 하드웨어 간 결과 가중치의 바이트 단위 일치를 확인한 것은 아닙니다.

## 모델 평가와 연구 기록

저장된 6문항의 점수 재계산에는 1단계의 `verify_submission.py`를 사용합니다. 실제 답변을 다시 생성하려면 3단계에서 준비한 CUDA 환경과 모델을 이용해 다음을 실행합니다. 출력 폴더는 저장소 밖의 새 경로여야 하며, 기존 답변과 채점 파일은 덮어쓰지 않습니다. 이 명령은 답변을 생성하며 의미 평가를 자동으로 채점하지 않습니다.

```bash
python -X utf8 -B prepare_runtime.py evaluate --workspace ../../llmfinal-runtime --output ../../llmfinal-new-eval
```

`research/`는 후속 연구 자료를 선별해 담은 곳으로, 모든 과거 후보 실험을 독립 재실행하는 패키지는 아닙니다.
