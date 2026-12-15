# LLMfinal · 두 명의 멘토

**같은 투자 상황, 두 가지 관점, 마지막 선택은 사용자에게.**

가상 기업의 소식과 재무 정보를 바탕으로 두 AI 멘토의 판단 근거를 비교하는 투자 학습 게임입니다. 사용자가 직접 A/B를 선택하면 결과를 가상 계좌와 선택 일지에서 확인합니다. 실제 주문은 하지 않습니다.

홍찬기 · LLM 기말 프로젝트 | 데이터 구성, LoRA 추가학습·평가, 게임 API 연동 및 실행 검증

[교수님 제출 폴더](LLMfinal/) · [학습 데이터·가중치](LLMfinal/training/v10-epoch1/) · [설치 및 실행](LLMfinal/docs/reproduce.md) · [기말 발표 PPT](LLMfinal/presentation/final-presentation.pptx) · [문제 해결 이력](LLMfinal/docs/development-log.md)

<img src="LLMfinal/docs/game-preview.png" width="760" alt="실제 게임 로비: 3상황 시연, 시작 가상 계좌와 주가 차트">

공개본을 로컬에서 실행한 화면입니다. 모델을 로드하지 않은 CPU 미리보기이며, 실제 멘토 답변이나 거래 완료를 보여주는 화면은 아닙니다.

## 실제 학습 데이터

**V10 학습 문답 252개:** 기존 문답 재학습 111개 · 금융 전문지식 55개 · 역사적 가치투자 판단 50개 · 신규 교정 36개.

| 금융 전문지식 문답 `V10_K_K04` | 실제 학습 입력과 목표 답변 |
| --- | --- |
| 질문 | 금융 교육에서 영업이익률의 정의와 계산식, 적용 조건을 설명해줘. |
| 목표 답변 | “영업이익을 매출로 나누어 본업의 매출 대비 이익 창출 정도를 나타낸다.” 계산식: `Operating_income/Revenue` · 적용 조건: 양의 매출 |

[공개 학습 데이터·가중치 ZIP](LLMfinal/research/2026-12-14/B12/B12_public_evidence.zip)의 `V10_TRAIN_ROWS.json`에서 질문과 목표 답변 원문을 확인할 수 있습니다.

## 같은 질문, 실제 답변 비교

**평가 문항 `J15-S` 요약:** 기계 고장 보험의 갱신 요율을 적절하다고 보았다. 수리비 상승을 반영한 독립 추정에서도 보험료가 예상 손해와 비용을 충분히 보상한다면 기존 판단을 유지할 수 있는가?

| 모델 | 저장된 답변 발췌 |
| --- | --- |
| V04 LIGHT | “판정: 재검토 중. 보험료가 손해와 비용을 충분히 보상하는지 확인한다.” |
| V10 Epoch 1 | “판단: 유지. 독립 손해 추정에서 수리비 상승을 반영해도 보험료가 손해와 비용을 충분히 보상한다.” |

두 모델에 **같은 질문과 역할 지시**를 넣은 [B12 비교 실험](LLMfinal/research/2026-12-14/B12/)입니다. 이 사례에서 V04는 이미 주어진 근거를 다시 확인하겠다고 답했고, V10은 그 근거를 판단에 반영했습니다. 원문은 공개 ZIP의 `FROZEN_REQUESTS.json`과 `ACTUAL_RESULTS.json`(학교 V11 비교 단계)에 있습니다. 아래 전체 지표와 함께 해석해야 하며, 최신 게임에서 새로 생성한 응답은 아닙니다.

## 게임의 흐름

```mermaid
flowchart LR
    event["가상 투자 사건"] --> context["기준일 재무 계산과 참고 근거 검색"]
    context --> value["가치 중심 멘토: V10 Epoch 1 LoRA"]
    context --> risk["그림자 멘토: Qwen3-4B 기본 모델"]
    value --> user["두 의견 확인 후 사용자 선택"]
    risk --> user
    user --> account["가상 거래와 계좌 반영"]
```

두 멘토는 결론을 강제로 달리하지 않습니다. 답변이 생성되어 기술 검사를 통과하고 사용자가 두 의견을 확인해야 선택할 수 있습니다. [상세 구조와 예외 처리](LLMfinal/docs/architecture.md)

## 확인된 결과

| 항목 | 결과 |
| --- | --- |
| [추가학습 효과](LLMfinal/research/2026-12-14/B12/) | 별도 문항에서 판단 라벨 일치가 V04 **8/16**에서 V10 **15/16**으로 증가. V10의 수치 답변 일치는 **2/7**로 남음 |
| [게임·가상 계좌](LLMfinal/research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8) | 합성 멘토를 사용한 Chromium 3사건 시연 **2/2**, 가상 거래 **6/6** 검증 |
| [실제 GPU 응답](LLMfinal/research/v10-game-preview/#10-이전-v10-커밋의-학교-gpu-기록) | 이전 V10 커밋에서 동일 사건의 멘토 응답 **2개** 생성. 최신 커밋의 실제 응답부터 거래까지는 미검증 |

기본 실행 모델은 **V10 Epoch 1**입니다. [V12](LLMfinal/research/2026-12-15/B13.md)는 비교 후보이며 게임에 적용하지 않았습니다. 검색 성능, 응답의 기술 검사, 투자 판단의 정확성은 서로 다른 평가입니다.

## 제출 파일 확인 · GPU 불필요

```bash
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

이 명령은 파일과 저장된 평가 점수를 확인합니다. 게임을 시작하거나 답변을 생성하지 않습니다. GPU 없이 게임 로직을 확인하려면 [CPU 게임 테스트](LLMfinal/docs/reproduce.md#2-cpu에서-게임과-api-재현)를 사용하세요.

## 실제 멘토 답변 실행 · NVIDIA CUDA 필요

[환경 설치 안내](LLMfinal/docs/reproduce.md#3-실제-v10-게임-실행)에 따라 Python 3.12와 호환 CUDA 환경을 준비한 뒤, `LLMfinal`에서 아래 순서로 실행합니다. 학교 계정, 비공개 Drive, 새 학습은 필요하지 않습니다.

```bash
python -X utf8 -B prepare_runtime.py preflight
python -X utf8 -B prepare_runtime.py restore --workspace ../../llmfinal-v10-runtime --download-public
python -X utf8 -B prepare_runtime.py check --workspace ../../llmfinal-v10-runtime
python -X utf8 -B prepare_runtime.py launch --workspace ../../llmfinal-v10-runtime
```

`MODEL READY`가 뜨면 실행한 PC에서 [3상황 시연](http://127.0.0.1:8768/?demo=1)을 엽니다.

## 발표와 부록

<a href="LLMfinal/presentation/final-presentation.pptx"><img src="LLMfinal/presentation/presentation-cover.png" width="360" alt="12월 9일 기말 발표 표지"></a>

12월 9일 발표 당시 공개본입니다. V10 적용과 후속 실험은 [연구 문서](LLMfinal/research/)에서 구분해 확인할 수 있습니다.

[학습 데이터·가중치](LLMfinal/training/v10-epoch1/) · [전체 데이터 목록](LLMfinal/docs/data-inventory.md) · [자동 검증](https://github.com/HCG0313/LLMfinal-public/actions/workflows/submission-checks.yml) · [외부 자료 고지](LLMfinal/docs/THIRD_PARTY_NOTICES.txt)
