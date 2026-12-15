# LLMfinal

**교수님 제출용 · 투자 판단 비교를 위한 LLM 기반 멘토링 시스템**

홍찬기 · LLM 기말 프로젝트

[공개 채점 폴더](https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal) · [재현 명령](#재현) · [기말 발표 PPTX](presentation/final-presentation.pptx) · [대표 문제 해결 사례](docs/development-log.md#대표-문제-해결-사례)

## 두 명의 멘토

가상 투자 사건을 가치 중심 멘토와 위험 분석 멘토가 각각 분석하고, 사용자가 의견을 비교한 뒤 직접 선택합니다. 현재 기본 실행은 **V07 게임 엔진 + V10 Epoch 1 LoRA / Qwen3-4B Base**입니다. [기존 V04 보존본](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal)과 [V12 비교 연구](../B13-RESEARCH-20261215.md)는 현재 기본 모델과 구분합니다.

## 수업 제출 자료

| 교수님 확인 항목 | 제출 위치 | 확인 범위 |
| --- | --- | --- |
| 폴더명 | `main/LLMfinal/` | 채점 대상 경로 유지 |
| 실행 코드 | [게임 웹·API·계산·검색](package/Step19_게임_실행/game_runtime/) | 현재 V10 로더 및 게임 실행 코드 |
| 실행 데이터 | [사건 카탈로그](package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json) · [가상 재무제표](package/Step19_게임_실행/game_runtime/fictional_financials.json) · [시장 자료](package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) | 게임에서 사용하는 실제 파일 |
| 학습 코드·데이터·가중치 | [V10 학습 자료 안내](training/v10-epoch1/) · [공개 연구 ZIP](research/2026-12-14/B12/B12_public_evidence.zip) | 252문답·원본 학습 코드·체크포인트 포함. 소유자 백업에서 원본 선행 파일 82개 복원, 공개 원본 의존성은 남음 |
| 평가 자료 | [V04 비교 평가](package/모델_평가/) · [B12 후속 실험](research/2026-12-14/B12/) · [B13 비교](../B13-RESEARCH-20261215.md) | 비교 조건·저장 응답·채점 자료 또는 공개 연구 요약 |
| 발표 | [기존 발표 PPTX 22장](presentation/final-presentation.pptx) · [V10 최신본 생성·다운로드 안내](presentation/) | 기존본 보존, 최신 22장 별도 생성. CPU·Chromium과 GPU 결과 구분 |
| 검증 | [제출 검증 스크립트](verify_submission.py) · [실행 및 재현 절차](docs/reproduce.md) | 파일 확인, CPU 테스트, 새 GPU 실행을 분리 |
| 출처·문제 해결 | [제3자 고지](docs/THIRD_PARTY_NOTICES.txt) · [개발 이력](docs/development-log.md) | 자체 산출물과 외부 구성요소, 확인된 오류와 남은 문제 구분 |

**현재 제한:** V10의 새 CUDA 환경에서 실제 두 멘토 답변부터 가상 거래까지 연결하는 통합 검증은 미완료입니다. 소유자 백업에서 V10 원본 학습 선행 자료를 복원했으나 개인정보 경로를 포함한 원본 전체는 공개하지 않았고 GPU 재학습도 아직 수행하지 않았습니다. [원본 입력 복원 기록](training/v10-epoch1/#원본-입력-복원-2026-12-15)을 확인하세요. 상세 내용은 [학습 재현 범위](training/v10-epoch1/#학습-재현-범위)와 [연구 공개 범위](research/)를 참고하세요.

## 재현

처음 확인할 때는 일부 파일만 받지 말고 저장소 전체를 새 폴더에 복제합니다. Git과 Python 3.11 이상이 필요합니다.

```bash
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

이미 복제한 경우 저장소 안의 `LLMfinal`에서 마지막 명령만 실행하면 됩니다. GPU 없이 패키지 해시, 학습 자료와 저장된 평가 점수를 확인하는 절차입니다.

| 검증 단계 | 확인 방법 | 결과의 범위 |
| --- | --- | --- |
| 1. 제출 파일·저장 점수 | 위 명령 | 패키지 137개 파일의 해시, V10·V04 자료, PPT 및 V04 6문항 점수 재계산 |
| 2. CPU 게임·API | [Windows/Linux 설치와 테스트](docs/reproduce.md#2-cpu에서-게임과-api-재현) | 실제 게임 코드 및 가상 거래 처리, 테스트용 멘토 답변 사용 |
| 3. CUDA 실제 V10 게임 | [환경·모델 복원·실행](docs/reproduce.md#3-실제-v10-게임-실행) · [실제 답변·거래 검증](research/v10-game-preview/) | 호환 CUDA/BF16 GPU 필요. 현재 통합 검증은 미완료 |
| 4. 연구 원본 학습 | [통합 학습 재현 절차](training/v10-epoch1/#통합-학습-재현-절차-step-14-10) · [B12 공개 ZIP 검증](research/2026-12-14/B12/#로컬에서-확인하기) | 공개 저장 학습 기록 검사와 소유자 원본 복원·GPU 재학습 구분. 공개 독립 재학습은 제한 |

## 데이터 구성

| 용도 | 단위 및 구성 | 파일 |
| --- | --- | --- |
| 게임 사건 | 가상 사건 64개 | [case_catalog.json](package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json) |
| 시장·재무 | 시장 날짜 88개, 가상 종목 9개·지수 4개, 가상 재무 2개 기업 각 3개 연도 | [시장 자료](package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) · [재무제표](package/Step19_게임_실행/game_runtime/fictional_financials.json) |
| 게임 RAG | 기본 6개 + 확장 32개 개발 근거 | [기본](package/Step19_게임_실행/game_runtime/rag_runtime/DOCS.json) · [확장](package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_DOCS.json) |
| V04 학습 이력 | 게임 맥락 12, 조건 변경 12, 기존 문답 재사용 24: 총 48개 | [TRAIN.json](training/TRAIN.json) · [분류](training/DATA_SUMMARY.json) |
| V10 학습 | V09 재학습 111, 금융 전문지식 55, 역사적 가치투자 판단 50, 신규 교정 36: 총 252개 | [학습 자료·코드 위치](training/v10-epoch1/) |
| V04 비교 평가 | 동일 역할 지시·생성 조건의 질문 6개 | [입력·답변·채점](package/모델_평가/) |

수집한 원천 자료, 학습 문답, 게임 사건 및 평가 문항은 서로 다른 단위이므로 합산하지 않습니다. [전체 데이터 목록 및 사용처](docs/data-inventory.md)

## 구현과 기술 선택

| 구성 | 선택 이유 | 대안과 제약·증거 |
| --- | --- | --- |
| Qwen3-4B / QLoRA·SFT | 전체 가중치 대신 가치 중심의 LoRA 가중치를 학습 | 역할 지시만 사용하는 대안과 비교. 품질 개선 보장은 없음. [V10 핀](package/Step19_게임_실행/game_runtime/v10_preview.py) · [기반 모델·V04 핀](package/Step19_게임_실행/MODEL_PINS.json) |
| Hybrid RAG / E5·BGE | 어휘·임베딩 순위 결합과 재순위화로 참고 근거 검색 | 검색 정확성과 답변 의미 정확성은 다름. [검색 코드](package/Step19_게임_실행/game_runtime/expanded_rag.py) · [출처 검토](package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_SOURCE_AUDIT.json) |
| Python / Decimal 계산 | LLM의 계산 오류를 줄이기 위해 계산값을 별도로 관리·검사 | 별도 계산 코드와 입력 관리 필요. [금융 계산](package/Step19_게임_실행/game_runtime/finance_runtime/) · [수치 진단](package/Step19_게임_실행/game_runtime/finance_grounding.py) |
| FastAPI / HTML·CSS·JS | 두 멘토 독립 생성, 사용자 확인, 가상 거래를 분리 | API·거래 상태를 별도 관리. [API](package/Step19_게임_실행/game_runtime/investment_api.py) · [거래 엔진](package/Step19_게임_실행/game_runtime/investment_game.py) · [웹 UI](package/Step19_게임_실행/game_runtime/web/) |
| 파일·CPU·GPU 검증 분리 | GPU 실행 없이 파일 누락 및 게임 로직을 먼저 점검 | CPU 검사만으로 실제 모델 품질을 확인할 수 없음. [검증 안내](docs/reproduce.md) |

[전체 게임 구조와 API 시퀀스](docs/architecture.md)

## 검증 결과와 한계

[현재 CPU·Chromium 실행 증거](research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8) · [과거 실제 GPU 시연 및 두 멘토 원문](research/v10-game-preview/#4-기존-실제-시연-증거와-현재-검증-범위) · [현재 V10 시연에서 수집할 증거](research/v10-game-preview/#현재-v10의-새-시연에서-수집할-증거)

| 기록 | 결과 | 현재 제출본과의 관계 |
| --- | --- | --- |
| [기존 V04 평가](package/모델_평가/) | Base 16/18, V04 10/18 (6문항) | V04가 개선되지 않은 실험. V10 성적 아님 |
| [12월 10일 V07/V04 검증](docs/v07-verification-20261210.json) | Python 회귀 130개·Node 검사 2개, SH17 실제 GPU·브라우저 가상 거래 기록 | 과거 단일 사건, 전체 시즌 미검증 |
| [12월 15일 V04 공개 복제](docs/reproduction-audit-20261215.md) | CPU 게임·API 16/16, 앱 진입점 3/3, 복원 3/3 | V10 전환 전 점검. GPU 생성 없음 |
| [B9-4-3 연구](research/2026-12-12/STEP_B9_4_3_SCHOOL_COMPACT_MENTOR/SUMMARY.json) | JSON 15/20 → 20/20, 구조 5/20 → 7/20 | 입력·생성 조건을 함께 변경 |
| [B12 V10 연구](research/2026-12-14/B12/) | 판단 라벨 8/16 → 15/16, 대조쌍 2/8 → 7/8, 격리 API 기술 검사 8/8 | 실제 수치 2/7, 전체 의미 검수 및 현재 게임 GPU 통합 미완료 |
| [현재 게임 통합 검사](https://github.com/HCG0313/LLMfinal-public/actions/runs/49540969850) | Windows 203/203, Linux 203/203 (합계 406회); Chromium 2/2 종료, 6/6 체결 | 현재 코드의 CPU·UI·API·계좌 검증, 실제 GPU 답변 미생성 |
| [B13 V12 연구](../B13-RESEARCH-20261215.md) | 신규 합성 판단 V10·V12 각각 5/16, 수치 일치 2/7 → 1/7 | 비교 후보, 기본 게임 미적용 |

[대표 문제 해결 6가지](docs/development-log.md#대표-문제-해결-사례) · [현재 버전과 검증 범위](docs/reproduce.md#모델-버전과-검증-범위) · [공개 이슈](https://github.com/HCG0313/LLMfinal-public/issues?q=is%3Aissue)

## 폴더별 안내

| 위치 | 역할 |
| --- | --- |
| [package/](package/) | 현재 실행 패키지와 기존 V04 비교 평가 |
| [training/](training/) | 현재 V10 및 과거 V04 학습 원본 안내 |
| [research/](research/) | 별도 연구 기록과 공개 범위 |
| [docs/](docs/) | 실행, 검증, 개발 이력, 출처 |
| [presentation/](presentation/) | 기말 발표 공개 사본 |

공개 열람은 외부 자료와 기반 모델의 재배포 권한을 부여하지 않습니다. [제3자 고지](docs/THIRD_PARTY_NOTICES.txt)
