# LLMfinal

## 두 명의 멘토

같은 가상 투자 사건에 대해 가치 중심 멘토와 위험 분석 멘토의 의견을 비교하고, 사용자가 직접 판단한 결과를 돌아보는 투자 학습 게임입니다.

**홍찬기 · LLM 기말 프로젝트** | 데이터 구성, 멘토 학습·비교 평가, 게임 연동 및 제출 재현을 담당했습니다.

**핵심 구현:** FastAPI 기반 가상 투자 게임 · 역할별 LLM 응답 · 재무 계산과 근거 검색

## 수업 제출 자료

채점용 코드와 데이터는 기본 브랜치 `main`의 최상위 [**`LLMfinal/`**](LLMfinal/)에 있습니다.

| 확인 항목 | 바로가기 |
| --- | --- |
| **코드** | [게임 웹·API 코드](LLMfinal/package/Step19_게임_실행/game_runtime/) · [학습 코드](LLMfinal/training/RUN_TRAIN.py) · [평가 코드](LLMfinal/package/모델_평가/score_comparison.py) |
| **데이터** | [게임 상황](LLMfinal/package/Step19_게임_실행/game_runtime/web/game-data.json) · [가상 재무제표](LLMfinal/package/Step19_게임_실행/game_runtime/fictional_financials.json) · [시장 입력](LLMfinal/package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) · [학습 문답 48개](LLMfinal/training/TRAIN.json) · [원본 학습 ZIP과 선행 체크포인트](LLMfinal/training/inputs/) |
| **실행·재현** | [실행 및 검증 안내](LLMfinal/docs/reproduce.md) · [검증 코드](LLMfinal/verify_submission.py) |
| **발표자료** | [최종 발표 PPTX](LLMfinal/presentation/final-presentation.pptx) |
| **12월 14일 추가 실험** | [B12 · V10 Epoch 1](LLMfinal/research/2026-12-14/B12/) · 추가학습 코드·데이터, 모델 비교, 학교 GPU 검증, 복원 명령 |

## 발표자료 미리보기

<a href="LLMfinal/presentation/final-presentation.pptx"><img src="LLMfinal/presentation/presentation-cover.png" width="560" alt="최종 발표 표지: 투자 판단 비교를 위한 LLM 기반 멘토링 시스템"></a>

최종 발표 자료의 첫 장입니다. 표지를 누르면 [전체 발표 자료(22장)](LLMfinal/presentation/final-presentation.pptx)를 열 수 있습니다.

## 실행 및 재현

공개 제출용 저장소입니다. GitHub 로그인 없이 열 수 있으며, 첫 검증에는 Git과 Python 3.11 이상만 필요합니다.

```bash
git clone https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

게임 패키지 135개 파일의 무결성, 학습 자료와 체크포인트, 발표자료를 검사하고 저장된 평가 점수를 재계산합니다. 우선 파일 검사를 완료한 뒤 아래에서 필요한 실행을 선택하세요.

| 실행 목적 | 필요 환경 | 확인할 수 있는 것 |
| --- | --- | --- |
| [CPU 게임·API 테스트](LLMfinal/docs/reproduce.md#2-cpu에서-게임과-api-재현) | Python 3.12, CPU용 PyTorch. 모델 다운로드 불필요 | 테스트용 멘토 답변으로 사건·거래·결과 집계 16개 확인 |
| [실제 V07 게임 실행](LLMfinal/docs/reproduce.md#3-실제-v07-게임-실행) | Python 3.12, NVIDIA CUDA, 공개 모델 약 11 GB | 실제 두 멘토 답변과 가상 거래. 환경 확인 → 모델 복원 → 실행 순서 |

이 사본은 발표 표지의 학번과 연구 기록의 서버 접속 정보를 제외하고 제출에 필요한 코드를 보존했습니다. [실행 검증 안내](LLMfinal/docs/reproduce.md)와 [제3자 고지](LLMfinal/docs/THIRD_PARTY_NOTICES.txt)를 참고하세요.

## 게임 흐름

```mermaid
flowchart TD
    A([가상 투자 사건 확인]) --> B[멘토 의견 요청]
    B --> C[재무 계산과 근거 검색]
    C --> D[두 멘토 의견 생성]
    D --> E{생성 검사 통과?}
    E -->|예| F[두 의견 확인 후 A 또는 B 선택]
    E -->|아니오| G[거래 없이 재요청 안내]
    G --> B
    F --> H([가상 거래 결과와 선택 기록 확인])
```

가치 중심 멘토는 장기 현금창출력과 가격 대비 가치를, 위험 분석 멘토는 하방 위험과 불확실성을 살핍니다. 두 멘토의 답변은 판단 근거이고, 가상 거래는 사용자의 선택으로만 처리합니다. [API 요청 순서와 처리 구조](LLMfinal/docs/architecture.md) · [구현과 기술 선택](LLMfinal/README.md#구현과-기술-선택)

## 검증 결과와 한계

- 제출 커밋에서 꺼낸 파일만으로 **CPU 게임·API 테스트 16개**를 통과했습니다. 시연 3개 사건과 가상 거래는 확인했지만, 이 테스트의 멘토 답변은 테스트용입니다.
- 기존 V04의 6문항 비교에서 기본 모델 **16/18점**, 추가학습 모델 **10/18점**이었습니다. [기존 비교 자료](LLMfinal/package/모델_평가/)
- [12월 14일 후속 B12 실험](LLMfinal/research/2026-12-14/B12/)에서는 V04 대비 V10 Epoch 1의 판단 라벨이 **8/16 → 15/16**, 대조 상황 쌍이 **2/8 → 7/8**로 개선됐습니다. 모델 자체 금융 수치는 **2/7**만 일치했습니다. 지표와 문항이 다른 위 6문항 시험과는 별개이며, B12는 게임 기본 실행본에 적용하지 않았습니다.
- [12월 10일 실제 GPU 시연 기록](LLMfinal/docs/v07-verification-20261210.json)은 단일 사건의 검증입니다. 새 채점 환경에서 전체 모델 복원과 CUDA 실행을 다시 검증한 것은 아닙니다.

## 개발 기록

[날짜별 문제 해결 기록](LLMfinal/docs/development-log.md)에서 문제, 원인, 조치, 검증 결과를 확인할 수 있습니다. [B12 후속 연구](LLMfinal/research/2026-12-14/B12/)는 실제로 학습·실험했으나 현재 게임의 기본 실행 모델에는 반영하지 않았습니다.
