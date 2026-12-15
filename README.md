# LLMfinal

**투자 판단 비교를 위한 LLM 기반 멘토링 시스템**

같은 가상 투자 사건에 대해 가치 중심 멘토와 위험 분석 멘토의 의견을 비교하고, 사용자가 직접 A/B를 선택하는 투자 학습 게임입니다. AI는 판단 근거를 제시하고, 거래는 사용자가 결정합니다.

홍찬기 · LLM 기말 프로젝트 | 학습 데이터 구성, LoRA 추가학습·평가, 게임 API 연동 및 실행 검증

[교수님 제출 폴더](LLMfinal/) · [실행 및 재현](#실행-및-재현) · [기말 발표 PPT](LLMfinal/presentation/final-presentation.pptx) · [대표 문제 해결 6가지](LLMfinal/docs/development-log.md#대표-문제-해결-사례)

> **현재 제출본:** V07 게임 엔진 + V10 Epoch 1 LoRA / Qwen3-4B Base. V04는 보존본, V12는 미적용 연구 후보입니다. 현재 V10의 새 CUDA 환경 통합 검증과 원본 재학습은 아직 완료되지 않았습니다. [검증 범위](LLMfinal/docs/reproduce.md#모델-버전과-검증-범위) · [학습 재현 한계](LLMfinal/training/v10-epoch1/#학습-재현-범위)

## 검증 결과와 한계

[현재 통합 실행 증거](LLMfinal/research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8) · [과거 실제 GPU 시연 및 두 멘토 원문](LLMfinal/research/v10-game-preview/#4-기존-실제-시연-증거와-현재-검증-범위) — 실제 GPU 기록과 합성 멘토를 사용한 현재 브라우저 회귀 검사를 구분합니다.

| 핵심 실험 | 기록된 결과 | 해석 |
| --- | --- | --- |
| [B12 판단 라벨·대조쌍](LLMfinal/research/2026-12-14/B12/) | V04 → V10 E1: **8/16 → 15/16**, 대조쌍 **2/8 → 7/8** | 통제 문항 결과. V10 자체 수치 일치는 2/7 |
| [B12 검색 평가](LLMfinal/docs/development-log.md#3-검색-정확도와-근거-범위) | 양성 65건 Hit@1 **49.23% → 95.38%** | 별도 어휘 검색 vs E5+BGE 실험. 격리 API의 실제 검색 성공은 2/4 사건 |
| [B9 응답 구조 개선](LLMfinal/research/2026-12-12/STEP_B9_4_3_SCHOOL_COMPACT_MENTOR/SUMMARY.json) | 평균 입력 토큰 76.63% 감소, JSON 15/20 → 20/20 | 입력·출력 계약 및 생성 설정을 함께 변경한 예비 실험 |
| [현재 게임 CPU·Chromium](https://github.com/HCG0313/LLMfinal-public/actions/runs/49540969850) | Windows 203/203, Linux 203/203 (합계 406회); ABA/BAB 세 사건 완료 2/2, 가상 체결 6/6 | 실제 UI·HTTP·거래 검사. 테스트 생성기 및 합성 인코더 사용, GPU 별도 |
| [이전 V10 제출 커밋의 실제 GPU 기록](LLMfinal/research/v10-game-preview/#10-이전-v10-커밋의-학교-gpu-기록) | SH17에서 가치 중심 V10과 그림자 Base 응답 2개, 실행 오류 없음 | 이전 커밋의 사용자 제공 로그. 최신 코드의 새 실행 및 실제 응답 이후 가상 계좌 검증은 아님 |
| [기존 V04 비교](LLMfinal/package/모델_평가/) | 동일 조건 6문항: Base 16/18, V04 10/18 | 추가학습 품질 개선을 확인하지 못한 실험 |
| [과거 V07/V04 재현](LLMfinal/docs/reproduction-audit-20261215.md) · [GPU 시연](LLMfinal/docs/v07-verification-20261210.json) | CPU 게임·API 16/16, 별도 SH17 실제 GPU·브라우저 가상 거래 기록 | 현재 V10 통합 결과가 아님. B12 격리 API의 8/8 기술 검사도 의미 검증과 별개 |

실험마다 평가 조건과 분모가 다릅니다. 모델의 금융 의미 정확성, 전체 시즌 플레이, 현재 V10의 새 GPU 통합 검증은 남아 있습니다. [미해결 이슈 #11](https://github.com/HCG0313/LLMfinal-public/issues/11) · [#14](https://github.com/HCG0313/LLMfinal-public/issues/14)

## 두 명의 멘토

| 역할 | 현재 실행 | 관점 |
| --- | --- | --- |
| 가치 중심 | Qwen3-4B + V10 Epoch 1 LoRA | 현금창출력, 사업의 질, 가격 대비 가치 |
| 그림자(위험 분석) | 동일 Qwen3-4B, 어댑터 비활성화 | 하방 위험, 불확실성, 확인할 조건 |

두 답변을 독립적으로 생성하며 서로 다른 결론을 강제하지 않습니다. 사용자가 두 의견을 확인한 뒤 선택합니다.

## 실행 및 재현

[GitHub Actions 자동 검증 상태](https://github.com/HCG0313/LLMfinal-public/actions/workflows/submission-checks.yml) · [검사 범위](LLMfinal/docs/reproduce.md#github-actions-자동-검증) (CPU·파일 검사, GPU 별도)

Git과 Python 3.11 이상으로 저장소를 복제하고, 먼저 GPU 없이 제출 파일을 확인합니다.

```bash
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

이 검증 도구는 패키지 137개 파일, V10 문답 252개·학습 코드·어댑터, V04 보존 자료와 PPT를 확인하고 기존 저장 평가 점수를 재계산합니다. 모델을 다운로드하거나 새로 학습하지 않습니다.

| 다음 작업 | 환경 | 안내 |
| --- | --- | --- |
| CPU 게임·API 테스트 | Python 3.12 / CPU PyTorch | [설치·테스트](LLMfinal/docs/reproduce.md#2-cpu에서-게임과-api-재현) |
| 현재 V10 실제 게임 | Python 3.12 / CUDA·BF16 / 공개 모델 약 11GB | [복원·실행·확인](LLMfinal/docs/reproduce.md#3-실제-v10-게임-실행) |
| B12 연구 자료 검사 | Python 3.11 이상 | [공개 ZIP 검증·추출](LLMfinal/research/2026-12-14/B12/#로컬에서-확인하기) |

## 게임 실행 구조

```mermaid
flowchart TB
    input["게임 화면 · 사건 및 선택지 표시"]
    api["FastAPI · 현재 사건과 질문 확인"]
    context["기준일 재무·시장 맥락과 RAG 근거 준비"]
    value["가치 중심 멘토 · V10 Epoch 1 LoRA"]
    risk["그림자 멘토 · 기본 모델"]
    check["두 응답의 기술 검사"]
    confirm["사용자가 두 의견을 각각 확인하고 A/B 선택"]
    engine["게임 엔진 · 선택 및 거래 가능 조건 검증"]
    outcome["가상 계좌, 사건 결과와 선택 기록 갱신"]
    blocked["가상 거래 차단 및 재요청 안내"]

    input -->|의견 요청| api --> context
    context --> value --> check
    context --> risk --> check
    check -->|두 응답 통과| confirm --> engine --> outcome
    check -->|생성 또는 검사 실패| blocked
```

GPU 한 작업에서 두 응답을 차례로 생성합니다. 기술 검사는 생성 완료·잘림·반복 등을 확인하지만 금융 판단의 정확성을 보증하지 않습니다.

### 기술 선택

| 기술 | 사용 이유 |
| --- | --- |
| Qwen3-4B · QLoRA/SFT · PEFT | 공통 기반 모델을 유지하고 가치 중심 멘토의 추가 가중치를 학습 |
| E5 · BGE · Hybrid RAG | 질문과 사건의 참고 근거 검색 및 순위 개선 |
| Python · Decimal 금융 계산 | 계산값과 생성 문장을 분리하여 검사 |
| FastAPI · HTML/CSS/JavaScript | 독립 생성 상태, 의견 확인, 가상 거래의 분리 |

[기술 선택의 대안과 제약](LLMfinal/README.md#구현과-기술-선택) · [API 시퀀스 다이어그램](LLMfinal/docs/architecture.md)

## 수업 제출 자료

채점 대상은 공개 `main/LLMfinal/`입니다. 아래는 해당 폴더의 실제 자료입니다.

| 항목 | 위치 |
| --- | --- |
| 코드·실행 데이터 | [실행 패키지](LLMfinal/package/) |
| 학습 문답·가중치·코드 | [현재 V10 학습 안내](LLMfinal/training/v10-epoch1/) |
| 데이터 목록·평가 | [데이터와 사용처](LLMfinal/docs/data-inventory.md) · [기존 V04 비교 평가](LLMfinal/package/모델_평가/) |
| 발표 | [기말 발표 PPTX 22장](LLMfinal/presentation/final-presentation.pptx) (발표 당시 공개 사본, V10 후속 업데이트 미반영) |
| 연구 이력 | [B12 및 버전별 연구](LLMfinal/research/) · [B13 V12 비교](B13-RESEARCH-20261215.md) |

<a href="LLMfinal/presentation/final-presentation.pptx"><img src="LLMfinal/presentation/presentation-cover.png" width="560" alt="기말 발표 표지: 투자 판단 비교를 위한 LLM 기반 멘토링 시스템"></a>

*기존 발표 표지입니다. 실제 게임의 최신 실행 화면은 아닙니다.*

## 날짜별 오류 해결

| 대표 이슈 | 조치와 확인 |
| --- | --- |
| [#3 Python 구문 오류](https://github.com/HCG0313/LLMfinal-public/issues/3) | 중첩 f-string 수정, Python 3.9 파싱 확인 |
| [#6 평가 결과 덮어쓰기](https://github.com/HCG0313/LLMfinal-public/issues/6) | 기존 출력 폴더 거부, 저장 응답 점수 재계산 |
| [#10 Windows 복원 오류](https://github.com/HCG0313/LLMfinal-public/issues/10) · [#13 이전 실행 복사본](https://github.com/HCG0313/LLMfinal-public/issues/13) | 파일 무결성 및 기존 파일 보호 |
| [#11 금융 수치 오류](https://github.com/HCG0313/LLMfinal-public/issues/11) · [#14 현재 GPU 검증](https://github.com/HCG0313/LLMfinal-public/issues/14) | 미해결 상태와 완료 조건 기록 |

[STAR 대표 사례 6개](LLMfinal/docs/development-log.md#대표-문제-해결-사례) · [날짜별 전체 기록](LLMfinal/docs/development-log.md) · [Issues](https://github.com/HCG0313/LLMfinal-public/issues?q=is%3Aissue)

## 검증 근거 및 출처

[현재 모델과 검증 범위](LLMfinal/docs/reproduce.md#모델-버전과-검증-범위) · [12월 13일 V04 감사](LLMfinal/docs/reproduction-audit-20261213.md) · [12월 15일 V04 공개 복제 감사](LLMfinal/docs/reproduction-audit-20261215.md) · [외부 모델 및 자료 고지](LLMfinal/docs/THIRD_PARTY_NOTICES.txt)
