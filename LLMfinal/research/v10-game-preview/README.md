# V10 Epoch 1 기본 게임 · 별도 실행 브랜치

교수님 제출본은 `main`의 V07 + V04 LIGHT입니다. 이 브랜치는 V07 게임 코드에 가치 중심 멘토의 V10 Epoch 1 체크포인트를 명시적으로 연결합니다. 그림자 멘토는 같은 Qwen3-4B 기반 모델을 어댑터 없이 사용합니다. UI 및 거래 엔진은 그대로이고, 이 경로는 **기존 V07 맥락과 RAG를 재사용**합니다. B12 격리 실험의 계산·검색 파이프라인을 그대로 배포한 것이 아닙니다.

일반 실행 명령인 `prepare_runtime.py launch`에 별도 모델 옵션 없이 V10을 사용합니다. B13의 V12는 가치투자 판단 점수가 V10과 같고 수치 문항 일치가 2/7에서 1/7로 줄어 기본값으로 선택하지 않았습니다. `evaluate`는 기존 V04 비교용으로 남아 있으며 V10 게임 폴더와 분리해야 합니다.

- V10 파일 두 개는 B12 공개 ZIP에서 선택 체크포인트의 SHA-256을 대조한 뒤 별도 폴더에 복원합니다. 잘못된 가중치나 합계가 다를 경우 멈추며 V04로 자동 전환하지 않습니다.
- 연구 실행은 `127.0.0.1:8768`과 전용 저장 폴더만 사용합니다. 이전 V07 세이브와 공유하지 않습니다. 새 시연의 거래는 **가상 계좌**에서만 실행합니다.
- 로컬에서는 V10 체크포인트 복원·손상 검출, 별도 포트, 모델 준비 전 차단, 게임 로직과 거래 정산을 확인했습니다. 학교 GPU로 실제 답변을 다시 생성하는 단계는 아직 미실행입니다. 기술 검사 통과는 의미 정확도나 배포 승인이 아닙니다.

## 1. 학교 GPU 접속 후 복원

학교 서버의 Bash에서 실행합니다. 명령에는 접속 정보가 필요하지 않습니다. 이미 받은 연구 브랜치가 있다면 아래와 다른 새 경로를 지정합니다. Python 3.12 또는 기존의 호환 GPU 환경과 CUDA/BF16을 사용합니다. 환경 설치는 [GPU 안내](../../docs/reproduce.md#3-실제-v07-게임-실행)를 참고합니다.

```bash
git clone --single-branch --branch game/v10-epoch1 https://github.com/HCG0313/LLMfinal-public.git "$HOME/llmfinal-v10-game"
cd "$HOME/llmfinal-v10-game/LLMfinal"
PY="$HOME/LLM/venv/bin/python"
WORK="$HOME/llmfinal-v10-game-runtime"
"$PY" -X utf8 -B prepare_runtime.py preflight
"$PY" -X utf8 -B prepare_runtime.py restore --workspace "$WORK" --source-home "$HOME"
"$PY" -X utf8 -B prepare_runtime.py check --workspace "$WORK"
```

기존 학교 모델 파일을 찾지 못하면 동일한 `restore`에 `--download-public`을 추가합니다. 기반 모델과 검색 모델은 기존 핀을 사용하며 추가 약 11 GB를 확보합니다. 복원과 점검이 각각 성공하면 `V10_PREPARE_OK`와 `V10_CHECK_OK`가 출력됩니다.

## 2. 별도 앱 시작

```bash
"$PY" -X utf8 -B prepare_runtime.py launch --workspace "$WORK"
```

이 터미널은 실행 중인 상태로 둡니다. `MODEL READY`에 `buffett_v10_financial_epoch1`과 `base`가 표시되는지 확인합니다. 브라우저에서는 본인의 학교 SSH 연결로 원격 포트 8768을 로컬에 전달한 뒤 [시연](http://127.0.0.1:8768/?demo=1)을 엽니다. 답변 요청 → 두 의견 각각 확인 → 직접 A/B 선택 → 가상 계좌 결과를 확인합니다.

## 3. API와 가상 계좌 검증

학교 서버의 두 번째 터미널에서 실행합니다. 먼저 한 사건만 실행하고, 통과한 뒤 새 세션으로 세 사건을 확인합니다. 코드에서 지정한 `A/B`는 실제 계좌 주문이 아닌 시연 선택입니다.

```bash
cd "$HOME/llmfinal-v10-game/LLMfinal"
PY="$HOME/LLM/venv/bin/python"
WORK="$HOME/llmfinal-v10-game-runtime"
"$PY" -X utf8 -B research/v10-game-preview/verify_live.py --choices A --output "$WORK/first-case.json"
"$PY" -X utf8 -B research/v10-game-preview/verify_live.py --choices ABA --output "$WORK/three-cases.json"
```

검사는 두 역할의 실제 로컬 생성과 V10 해시, 확인 전에 거래 차단, 확인 후 선택한 거래 1건, 거래 후 현금·보유 수량 일치, 중복 요청의 무변경, 세 사건 종료를 확인합니다. 하나라도 실패하면 성공으로 기록하지 않습니다. `three-cases.json`에는 생성 답변의 해시와 가상 거래 전후 값만 남습니다. 브라우저 확인과 답변의 의미 검수는 별도로 기록합니다.
