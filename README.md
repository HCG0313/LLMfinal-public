# LLMfinal

## 두 명의 멘토

**AI가 대신 결정하지 않고, 사용자가 두 판단 근거를 비교해 직접 선택하는 투자 학습 게임입니다.** 같은 가상 사건을 가치 중심 멘토와 위험 분석 멘토에게 묻고, 내 선택이 가상 계좌에 반영된 결과를 돌아봅니다.

**홍찬기 · LLM 기말 프로젝트** | 학습 데이터 구성, 멘토 추가학습과 비교 평가, 게임 API 연동 및 실행 검증을 담당했습니다.

[채점용 `LLMfinal` 폴더](LLMfinal/) · [실행 및 재현](#실행-및-재현) · [최종 발표 PPT](LLMfinal/presentation/final-presentation.pptx) · [현재 V10 검증 범위](LLMfinal/docs/reproduce.md) · [날짜별 오류 해결](#날짜별-오류-해결)

| 찾는 내용 | 바로 가기 |
| --- | --- |
| 과제에 제출할 주소 | [공개 main/LLMfinal](https://github.com/HCG0313/LLMfinal-public/tree/main/LLMfinal) |
| 게임·학습·발표 파일 | [실행 패키지](LLMfinal/package/) · [학습 원본](LLMfinal/training/) · [발표 폴더](LLMfinal/presentation/) |
| 실행 방법·최신 연구 | [문서와 검증 근거](LLMfinal/docs/) · [버전별 연구 자료](LLMfinal/research/) |

**현재 제출본의 기본 실행은 V10 Epoch 1 / 그림자 Qwen3-4B Base입니다.** 별도 브랜치 없이 [main의 실행 안내](LLMfinal/docs/reproduce.md)를 사용합니다. 기존 V04는 [보존 브랜치](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal)에 남겼습니다. [B13의 V12](B13-RESEARCH-20261215.md)는 비교 후보이며 적용하지 않았습니다. 새 CUDA에서 가상 거래까지 이어지는 통합 검증은 아직 미확인입니다.

## 수업 제출 자료

채점 자료는 기본 브랜치 `main` 최상위의 **`LLMfinal/`**에 있습니다. 로그인 없이 열 수 있습니다.

| 채점 항목 | 들어 있는 자료 |
| --- | --- |
| 코드 | [게임 웹·API](LLMfinal/package/Step19_게임_실행/game_runtime/) · [현재 V10 LoRA 학습 자료 및 재실행 한계](LLMfinal/training/v10-epoch1/) · [기존 V04 비교 평가 코드](LLMfinal/package/모델_평가/score_comparison.py) |
| 데이터 | [V10 학습 문답 252개와 체크포인트](LLMfinal/training/v10-epoch1/) · [가상 사건 64개](LLMfinal/package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json) · [가상 재무제표](LLMfinal/package/Step19_게임_실행/game_runtime/fictional_financials.json) · [시장 입력](LLMfinal/package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) · [전체 데이터 목록](LLMfinal/docs/data-inventory.md) |
| 실행·재현 | [환경별 실행 절차](LLMfinal/docs/reproduce.md) · [파일 및 저장된 평가 검증 코드](LLMfinal/verify_submission.py) |
| 발표자료 | [최종 PPT 22장](LLMfinal/presentation/final-presentation.pptx) · 첫 장 학번을 제외한 공개본 |
| 후속 실험 | [B12 · V10 Epoch 1](LLMfinal/research/2026-12-14/B12/) · [B13 · V12 Epoch 1 비교](B13-RESEARCH-20261215.md) |

<a href="LLMfinal/presentation/final-presentation.pptx"><img src="LLMfinal/presentation/presentation-cover.png" width="560" alt="최종 발표 표지: 투자 판단 비교를 위한 LLM 기반 멘토링 시스템"></a>

*표지를 누르면 전체 발표자료로 이동합니다.*

## 날짜별 오류 해결

개발 중 실제로 겪은 오류와 대응을 [GitHub Issues](https://github.com/HCG0313/LLMfinal-public/issues?q=is%3Aissue)에 등록했습니다. 각 이슈에는 **작업일(KST), 오류와 영향, 해결 방법, 검증 결과, 남은 작업**을 남겼습니다.

| 작업일 | 대표 이슈 | 해결 및 검증 |
| --- | --- | --- |
| 2026-12-10 | [#3 Python 구문 오류](https://github.com/HCG0313/LLMfinal-public/issues/3) | 중첩 f-string을 수정하고 Python 3.9 파싱을 확인했습니다. |
| 2026-12-10 | [#6 평가 결과 덮어쓰기](https://github.com/HCG0313/LLMfinal-public/issues/6) | 기존 출력 폴더를 거부하고, 원본 응답을 보존한 채 점수를 재계산했습니다. |
| 2026-12-13 | [#10 Windows 모델 복원 오류](https://github.com/HCG0313/LLMfinal-public/issues/10) | 파일 배치 방식을 고치고 복원 테스트 3개와 CPU 게임·API 테스트 16개를 통과했습니다. |
| 2026-12-14 | [#11 V10 금융 계산 오류](https://github.com/HCG0313/LLMfinal-public/issues/11) | 판단 라벨은 개선됐지만 모델 자체 수치 일치는 2/7이어서 이슈를 열어 두었습니다. |
| 2026-12-15 | [#12 제출 링크 접근 문제](https://github.com/HCG0313/LLMfinal-public/issues/12) | 공개 제출 사본을 마련하고 로그인 없이 채점 폴더와 PPT를 열 수 있음을 확인했습니다. |

[날짜순 이슈 목록](LLMfinal/docs/development-log.md) · [해결 기록](https://github.com/HCG0313/LLMfinal-public/issues?q=is%3Aissue+is%3Aclosed) · [추가 검증](https://github.com/HCG0313/LLMfinal-public/issues?q=is%3Aissue+is%3Aopen)

## 실행 및 재현

Git과 Python 3.11 이상이 있으면 모델 다운로드 없이 제출 파일과 저장된 평가 점수부터 확인할 수 있습니다.

```bash
git clone https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

이 명령은 게임 패키지 137개 파일, V10 학습 문답·코드·체크포인트, V04 보존 자료와 PPT의 무결성을 확인하고 저장된 V04 비교 점수를 재계산합니다. 이 명령은 GPU 게임 실행이나 V10 재학습을 검증하지 않습니다.

| 실행 목적 | 필요 환경 | 확인할 수 있는 것 |
| --- | --- | --- |
| [CPU 게임·API 테스트](LLMfinal/docs/reproduce.md#2-cpu에서-게임과-api-재현) | Python 3.12, CPU용 PyTorch | 실제 앱의 웹 파일·재무 API 확인, 테스트 답변으로 시연 3개 사건의 거래·결과 집계 확인 |
| [현재 V10 게임 실행](LLMfinal/docs/reproduce.md#3-실제-v10-게임-실행) | Python 3.12, NVIDIA CUDA/BF16, 공개 모델 약 11 GB | V10과 그림자 모델을 복원하고 실제 답변과 가상 거래를 검증 |
| [B12 저장 결과 확인](LLMfinal/research/2026-12-14/B12/#로컬에서-확인하기) | Python 3.11 이상 | 후속 실험의 공개 데이터·체크포인트·API 기록 확인 |

## 게임 실행 구조

현재 공개 제출본의 실행 구조입니다. 기존 V07 게임 엔진에 V10 가치 중심 멘토를 연결했습니다. LLM은 의견을 생성하고, 가상 거래는 사용자가 선택한 뒤 게임 엔진이 처리합니다.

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

두 화살표는 멘토별 입력을 뜻합니다. GPU 한 작업 안에서 두 답변을 **차례로** 생성하며, 그림자 멘토는 가치 중심 멘토의 답변을 입력으로 쓰지 않습니다. 기술 검사는 생성 완료와 잘림·반복 등을 확인합니다. **통과해도 금융 판단의 정확성이 검증된 것은 아닙니다.**

### 기술 선택

| 선택 | 이유 |
| --- | --- |
| **같은 Qwen3-4B 기반, 가치 중심 멘토만 LoRA 적용** | 전체 가중치를 다시 학습하지 않고 가치 중심 멘토의 추가 가중치만 학습했습니다. 가치 중심 멘토는 현금창출력과 가격 대비 가치를, 위험 분석 멘토는 하방 위험과 불확실성을 살핍니다. |
| **재무 계산·근거 검색을 답변 생성과 분리** | 계산값과 검색 근거를 따로 검증할 수 있습니다. 근거가 있어도 생성 답변의 오류 가능성은 남습니다. |
| **답변 생성과 가상 거래를 분리** | 멘토는 의견만 제시합니다. 서버는 두 의견을 확인한 사용자의 선택만 가상 계좌에 반영합니다. |

[API 시퀀스 다이어그램](LLMfinal/docs/architecture.md) · [기술 선택의 대안과 제약](LLMfinal/README.md#구현과-기술-선택)

## 검증 결과와 한계

| 무엇을 검증했나 | 결과 | 해석 범위 |
| --- | --- | --- |
| 과거 V07/V04 게임·API | **CPU 테스트 16개 통과** · [단일 사건 GPU 시연 기록](LLMfinal/docs/v07-verification-20261210.json) | CPU는 테스트용 답변을 사용했습니다. GPU 기록은 전체 시즌이 아닌 한 사건의 시연입니다. |
| [기존 V04 답변 비교](LLMfinal/package/모델_평가/) | 6문항에서 기본 **16/18점**, V04 **10/18점** | 이 평가에서는 추가학습이 답변 품질을 개선하지 못했습니다. |
| [V10 Epoch 1 후속 실험](LLMfinal/research/2026-12-14/B12/) | V04 대비 판단 라벨 **8/16 → 15/16**, 대조 상황 쌍 **2/8 → 7/8** | 위의 6문항 평가와는 다른 실험입니다. 모델 자체 금융 수치는 **2/7**만 일치했습니다. |
| [B12 격리 GPU 실험](LLMfinal/research/2026-12-14/B12/) | 4개 상황에서 생성한 응답 **8/8 기술 검사 통과** | 의미 정확도나 전체 게임 플레이의 검증은 아닙니다. |

**현재 main의 기본 게임은 V10 Epoch 1입니다.** 위의 V04 GPU 시연과 B12 격리 API 결과는 현재 main을 새 GPU에서 전체 실행한 결과가 아닙니다.

## 검증 근거 및 출처

[현재 모델과 검증 범위](LLMfinal/docs/reproduce.md#모델-버전과-검증-범위) · [12월 13일 V04 감사](LLMfinal/docs/reproduction-audit-20261213.md) · [12월 15일 V04 공개 복제 감사](LLMfinal/docs/reproduction-audit-20261215.md) · [외부 모델과 자료 출처](LLMfinal/docs/THIRD_PARTY_NOTICES.txt)
