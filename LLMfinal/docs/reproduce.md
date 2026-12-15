# 실행 및 검증 안내

처음 실행할 때는 **1. 제출 파일 확인 → 2. CPU 게임·API 확인 → 3. CUDA 실제 답변 생성** 순서로 진행합니다. 현재 `main`의 3단계는 V10 Epoch 1과 그림자 기본 모델을 불러옵니다.

## 모델 버전과 검증 범위

| 구분 | 실행·학습 상태 | 검증 범위 |
| --- | --- | --- |
| 현재 제출 게임 | V07 게임 엔진 + V10 Epoch 1 LoRA / Qwen3-4B Base, 포트 8768 | [CPU·Chromium 전체 시연 2/2](../research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8) 확인. 새 CUDA 환경에서 실제 두 답변부터 가상 거래까지 이어지는 통합 검증은 미완료 |
| 과거 제출 게임 | V07 + V04 LIGHT, 포트 8767 | [12월 10일 단일 GPU 시연](v07-verification-20261210.json)과 [12월 15일 공개 복제 감사](reproduction-audit-20261215.md)의 대상. 현재 V10의 GPU 검증 결과가 아님 |
| B12 격리 연구 | V10 Epoch 1 / Shadow Base 별도 금융·검색 API | [4개 사건·8개 응답 기술 검사](../research/2026-12-14/B12/), 의미 검수와 현재 게임의 거래 검증은 별개 |
| B13 연구 | V12 Epoch 1 비교 후보 | [비교 결과](../research/2026-12-15/B13.md), 현재 게임 미적용 |

기존 `README_SCHOOL.txt`와 원본 매니페스트는 과거 학교 실행 패키지의 보존 기록입니다. 현재 실행 방법으로 사용하지 않습니다. V10 학습 문답·코드·가중치는 공개 ZIP에서 확인할 수 있습니다. [통합 학습 재현 절차](../training/v10-epoch1/#통합-학습-재현-절차-step-14-10)에서 공개 저장 학습 기록 검사와 소유자 원본 GPU 재학습을 구분합니다. 원본 전체의 공개 독립 재학습 및 GPU 재실행은 아직 미완료입니다.

## 1. 파일 및 저장된 평가 검증

로그인 없이 접근 가능한 공개 제출용 사본입니다. Git 또는 [공개 ZIP](https://github.com/HCG0313/LLMfinal-public/archive/refs/heads/main.zip), Python 3.11 이상이 필요합니다. 게임 패키지, V10 학습 코드·문답 252개·어댑터를 확인합니다. V04 보존 문답 48개, 발표자료, 기존 6문항 채점도 별도로 확인합니다. 외부 모델을 다운로드하거나 학습하지 않습니다.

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

현재 smoke는 28개 테스트를 실행합니다. 모든 테스트가 실패·오류 없이 `OK`로 종료되어야 합니다. 실제 게임 코드와 데이터로 API, 시연 3개 사건, 거래 처리와 결과 집계를 점검합니다. AI 답변만 테스트용으로 대체하며, GPU 추론이나 실제 답변 품질을 검증하는 테스트는 아닙니다.

추가 명령은 36개 테스트로 공개 앱 진입점, V10 체크포인트·복원·기본 실행 경로, 모델 로딩 계약과 가상 계좌 확인을 점검합니다. 브라우저에서 JavaScript를 실행하거나 GPU 답변을 생성하는 테스트는 아닙니다. Windows에서 `py -3.12`가 없다면 설치된 64비트 Python 3.12의 실행 파일을 지정하여 같은 방식으로 가상환경을 만드세요.

[제출 데이터 목록](data-inventory.md) · [2026-12-15 새 환경 점검](reproduction-audit-20261215.md)

## 3. 실제 V10 게임 실행

검증 환경 기록: Python 3.12.16, PyTorch 2.6.0+cu124, Transformers 4.53.3, PEFT 0.16.0, bitsandbytes 0.46.1, FastAPI 0.115.14, uvicorn 0.34.3. 호환 CUDA GPU가 필요합니다.

1. CPU 테스트와 별도의 Python 3.12 가상환경을 만든 뒤, 그 환경의 `python`으로 실행합니다. 위의 CPU 환경 생성 명령에서 `.venv-cpu`를 `.venv-gpu`로 바꾸고 Windows에서는 `.\.venv-gpu\Scripts\Activate.ps1`, Linux에서는 `source .venv-gpu/bin/activate`로 활성화합니다. Windows에서 활성화가 차단되면 각 명령의 `python` 대신 `.\.venv-gpu\Scripts\python.exe`를 사용합니다. 기존 검증 환경과 같은 CUDA 12.4 빌드 예시입니다.

```powershell
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r requirements-gpu.txt
python -m pip check
python -X utf8 -B prepare_runtime.py preflight
```

`preflight`는 NVIDIA CUDA, BF16 지원 및 NF4 양자화·BF16 4비트 선형층의 실제 연산을 확인합니다. V10 실행 시에도 같은 검사를 적용합니다. 작은 텐서 검사이므로 전체 모델이나 사용 가능한 VRAM 용량, 실제 멘토 답변까지 보장하지 않습니다. BF16 지원 여부만 별도로 확인하려면 아래 명령을 사용하세요.

```bash
python -c "import torch; print(torch.cuda.is_available() and torch.cuda.is_bf16_supported())"
```

실패하면 GPU·드라이버·설치한 PyTorch 빌드를 확인하세요.

2. 저장소 밖에 **V10 전용 실행 폴더**를 정하고 `LLMfinal`에서 실행합니다. V04의 실행 작업 폴더와 세이브를 재사용하지 않습니다. 공개 모델 파일에 약 11 GB가 필요하므로 충분한 공간을 확보하세요.

```powershell
python -X utf8 -B prepare_runtime.py restore --workspace ../../llmfinal-main-v10-runtime --download-public
python -X utf8 -B prepare_runtime.py check --workspace ../../llmfinal-main-v10-runtime
python -X utf8 -B prepare_runtime.py launch --workspace ../../llmfinal-main-v10-runtime
```

`restore`는 [공개 B12 ZIP](../research/2026-12-14/B12/)에서 V10 Epoch 1 체크포인트를 골라 해시를 확인합니다. Qwen3-4B·E5·BGE는 고정 리비전과 SHA-256으로 복원하며, 교수님은 학교 계정·개인 Drive·기존 캐시 없이 위 명령을 그대로 실행할 수 있습니다. 이 단계는 GPU 없이도 실행할 수 있습니다. 기존 캐시를 쓰려면 `--source-home`을 옵션으로 지정합니다. `--download-public`을 함께 주면 캐시 해시가 틀린 파일은 원본을 건드리지 않고 공개 리비전에서 다시 받습니다. 실행 폴더에 이미 있는 파일이 틀리면 덮어쓰지 않으므로 새 실행 폴더를 지정하세요. V04로 자동 전환하지 않습니다.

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

기존 V04 평가 작업 복사본도 현재 제출 패키지의 실행 매니페스트와 등록된 파일 해시가 일치해야 재사용됩니다. 불일치 시 덮어쓰지 않고 중단하며 별도 새 작업 폴더를 요구합니다. V04 평가는 기존 CUDA/NF4 요구사항을 유지하고 V10용 BF16 사전 검사와 구분합니다.

`research/`는 후속 연구 자료를 선별해 담은 곳으로, 모든 과거 후보 실험을 독립 재실행하는 패키지는 아닙니다.

## GitHub Actions 자동 검증

[Submission checks 실행 기록](https://github.com/HCG0313/LLMfinal-public/actions/workflows/submission-checks.yml)에서 main 변경, main 대상 Pull Request 및 수동 실행의 상태를 확인합니다. 워크플로 파일이 있다는 것만으로 실제 통과를 의미하지 않습니다.

| 작업 | 검증 내용 |
| --- | --- |
| 무결성 (Ubuntu) | Git에 등록된 Python 구문·JSON 형식, 주요 문서 12개의 로컬 링크 및 Markdown 제목 앵커, 제출 파일·저장 평가, 공개 B12 ZIP |
| CPU (Ubuntu / Windows) | Python 3.12, CPU PyTorch 2.6.0, Node.js 22. 게임·API smoke, V10 및 복원, RAG, 금융 계산, 독립 생성, 과거 의견 계약, 차트·판단·V04 로더, UI 마크업 테스트 |

Python 및 Node 회귀 검사는 실제 GPU 생성, 실제 브라우저 화면 조작, 외부 모델 다운로드, 재학습 또는 금융 의미 채점이 아닙니다. 별도로 Ubuntu CI에서 [Chromium/API 통합 검사](../research/v10-game-preview/#6-chromium-및-api-통합-회귀-검사-step-15-5)와 [가상 체결 검사](../research/v10-game-preview/#7-가상-체결-및-계좌-재계산-step-15-6) 및 [세 사건 완료 검사](../research/v10-game-preview/#8-세-사건-연속-시연-및-최종-계좌-검증-step-15-7)를 수행하도록 구성했습니다. 실제 브라우저를 사용하지만 멘토 생성과 검색 점수는 테스트용이며 실제 GPU 시연은 아닙니다. 차트 테스트는 Node에서 브라우저용 계산 함수와 Python의 결과를 대조하고, 마크업 테스트는 Node VM에서 표시 함수를 격리 실행합니다. 외부 링크와 역사 문서의 링크는 자동 검사 범위에서 제외합니다. 패키지의 기존 해시를 자동으로 수정하거나 테스트 실패를 무시하지 않습니다.

로컬에서도 저장소 최상위에서 다음 명령으로 구문·JSON·주요 링크를 검사할 수 있습니다.

```bash
python -X utf8 -B .github/scripts/check_source.py
```

### 전체 CPU 회귀 검사 범위

현재 실행·복원 경로의 Python 테스트 모듈 19개와 JavaScript 검사 스크립트 2개를 대상으로 합니다. 보존된 연구 ZIP 내부의 스크립트 및 개별 학교 GPU 연구 실험까지 다시 실행하는 것이 아닙니다.

| Python 테스트 그룹 | 운영체제별 등록 테스트 |
| --- | ---: |
| 게임·API smoke | 28 |
| V10 체크포인트·공개 앱·복원 및 통합 근거·거래·전체 시연 검증 | 36 |
| RAG 검색·정책·근거 전달 | 41 |
| 금융 계산·재무제표·추세·가치평가·수치 진단 | 40 |
| 독립 생성·생성 품질·압축 문맥 | 26 |
| 과거 의견 계약(11)·차트(6)·판단(10)·V04 로더 및 표시(5) | 32 |
| 합계 | 203 |

위 수량은 실행 대상으로 등록된 테스트 메서드 수입니다. 2026-12-15 [PR #43 Actions](https://github.com/HCG0313/LLMfinal-public/actions/runs/49540969850)에서는 Windows 203/203, Linux 203/203 (합계 406회) 및 Ubuntu Chromium 두 시연 종료를 확인했습니다. [실행 증거와 한계](../research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8)에서 거래별 수치와 종료 요약을 확인할 수 있습니다. 이후 커밋의 성공 여부는 해당 Actions 로그에서 확인합니다. 과거 의견 계약 테스트의 강제 반대 선택은 보존된 이전 방식에 대한 검사이며, 현재 V10의 독립 생성은 같은 결론도 허용합니다.

로컬 전체 검사에서 2절의 두 명령을 실행한 다음, Node.js 22를 PATH에서 사용할 수 있게 설치하고 같은 Python 가상환경을 사용합니다. Windows에서 가상환경을 활성화하지 않았다면 `$p = (Resolve-Path $p).Path`로 2절의 실행 파일 경로를 절대 경로로 바꾸고 아래의 각 `python`을 `& $p`로 대체합니다. `LLMfinal`에서 다음을 실행합니다.

```bash
cd package/Step19_게임_실행/game_runtime
python -X utf8 -B -m unittest -v test_game_rag test_expanded_rag test_reviewed_rag_policy test_rag_connection
python -X utf8 -B -m unittest -v test_game_finance test_game_statements test_game_trends test_game_valuation test_finance_grounding
python -X utf8 -B -m unittest -v test_independent_mentors test_generation_quality test_compact_context
python -X utf8 -B -m unittest -v test_investment_game.OpinionTests test_game_market test_game_judgment test_step198
node test_finance_review_markup.cjs
node test_generation_review_markup.cjs
```

Python 검사 결과는 Windows와 Linux 각각의 실행으로 집계하며, Node 스크립트 2개는 별도 결과로 표시합니다. 합성 인코더·테스트 응답·모의 체크포인트를 실제 학습 및 추론 결과로 간주하지 않습니다. 로컬 테스트는 일부 임시 세이브를 만들 수 있으므로 실제 운영 세이브가 없는 별도 검증 복제본에서 실행하는 것을 권장합니다.
