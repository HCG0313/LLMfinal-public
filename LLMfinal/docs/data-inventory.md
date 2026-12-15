# 제출 데이터와 사용 단계

채점용 실행 데이터, 멘토 학습 입력, 저장 평가, 후속 연구 자료를 구분했습니다. 아래 경로는 모두 `main/LLMfinal` 안에 있습니다.

| 단계 | 실제 포함 데이터 | 사용처와 확인 방법 |
| --- | --- | --- |
| 게임 사건 | [사건 카탈로그 64개](../package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json) · [로비·시나리오·참고 노트](../package/Step19_게임_실행/game_runtime/web/game-data.json) | 앱이 카탈로그를 읽습니다. CPU 시연은 SH17·SH01·SH41 세 사건을 사용합니다. |
| 시장 입력 | [88개 시장 날짜, 가상 종목 9개, 지수 4개와 뉴스 자료](../package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) | 시세와 뉴스 해시를 확인한 뒤 기준일까지 확인 가능한 정보로 화면과 계좌 계산을 구성합니다. 가상 종목 가격은 데이터에 명시된 비교종목 시세에 비례하도록 조정됩니다. |
| 가상 재무제표 | [LUMI·MORW, 기업별 3개 연도](../package/Step19_게임_실행/game_runtime/fictional_financials.json) | 해당 사건의 날짜에 이미 공개된 가상 수치만 모델 맥락과 재무 화면에 넣습니다. 실제 기업 공시를 자유롭게 업로드하는 데이터 경로는 아닙니다. |
| V07 검색 근거 | [기본 카드 6개](../package/Step19_게임_실행/game_runtime/rag_runtime/DOCS.json) · [확장 카드 32개](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_DOCS.json) · [출처 점검](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_SOURCE_AUDIT.json) | 질문 주제 또는 사건에 맞는 자료를 검색한 뒤 범위와 시점을 확인합니다. 검색 자료는 참고 근거이며, 게임 기업의 확인 사실이나 정답과는 다릅니다. |
| V10 학습과 가중치 | [문답 252개·학습 코드·V10 Epoch 1](../training/v10-epoch1/) | 현재 게임의 가치 중심 멘토에 사용합니다. 제출 검사 도구가 학습 자료와 실행 가중치의 해시를 검사합니다. |
| V04 학습 이력 | [기존 문답 48개](../training/TRAIN.json) · [입력 ZIP과 선행 체크포인트](../training/inputs/) | 과거 비교 및 복원 자료입니다. 현재 게임에서 로드하지 않습니다. |
| V04 평가 | [비교 코드와 응답·채점표](../package/모델_평가/) | 저장된 6문항 점수의 재계산과 CUDA로 답변을 새로 생성하는 절차는 별개입니다. |
| B12/V10 연구 | [코드·252개 문답·체크포인트 5개·격리 API 응답 8개](../research/2026-12-14/B12/) | 공개 ZIP의 993개 파일을 검사·추출할 수 있습니다. 그 자체로 최신 모델의 공개 게임 배포나 GPU 재실행을 의미하지 않습니다. |
| 발표 | [최종 발표 PPTX 22장](../presentation/final-presentation.pptx) | 공개 제출용 사본입니다. |

Qwen3-4B·E5·BGE 가중치 전체는 GitHub에 올리지 않았습니다. [게임 복원 절차](reproduce.md#3-실제-v10-게임-실행)에서 공개 모델 리비전과 SHA-256을 고정해 내려받으며, 기존 비공개 Drive에 로그인할 필요는 없습니다.

## 데이터 출처와 계보

| 자료 계열 | 출처 및 가공 | 검증 범위와 제한 |
| --- | --- | --- |
| 게임 사건·가상 재무 | 프로젝트가 작성한 교육용 사건과 재무 입력. 실제 기업 사건·공시가 아님 | 사건 카탈로그의 `authored`, `fictional` 표시 및 재무 보고서의 `synthetic` 표시를 확인 |
| 과거 시장 가격 | `prices.json`에 기록된 실제 비교 종목·지수의 과거 관측값. 게임용 종목 가격은 기준 종가와 가상 시작 가격으로 환산 | 2026년 11월에 가져온 과거 자료이며 2022년 당시 보존된 시점별 원본은 아님. 공개 폴더에는 가격 공급처 URL·원시 응답·수집 스크립트가 없으므로 원천 수집의 독립 재현 및 재배포 권한은 미확인 |
| 공식 발표 뉴스 | 미국 연준 5개, 미국 노동통계국 4개 발표를 한국어로 요약. 각 행에 원문 URL 및 발표 시각 기록 | 저장된 출처 표기 확인. 이번 점검에서 외부 원문과 요약의 사실 일치 및 이용 조건을 새로 확인하지 않음 |
| 초기 참고 카드 | 버크셔 해서웨이 주주서한과 Investor.gov 기반 프로젝트 해설 19개 | 직접 인용문이나 개인 투자 권고로 취급하지 않음. [참고 카드](../package/Step19_게임_실행/game_runtime/shareholder_v5/evidence_cards.json)의 URL과 유형 확인 |
| 실행 RAG | 자체 개발 노트 6개 및 기존 학습 계보의 한국어 해설 32개 | [출처 감사](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_SOURCE_AUDIT.json)의 원본 아카이브 해시와 제외 기준을 사용. 외부 전문가 검수 및 배포 승인 미완료 |
| V04·V10 학습 | 자체 작성 교정·가상 상황 문답과 기존 학습 문답의 재사용, 역사적 가치투자 사례 및 금융 전문지식 | V04는 [구성 기록](../training/DATA_SUMMARY.json), V10은 [B12 보고](../research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md)를 확인. 모든 역사적 원천과 이용 허락의 독립 검증은 미완료 |

원천 수집 건수, 중복 제거 후 파일 수, 후보 문답, 실제 학습 문답, 평가 문항은 서로 다른 단위입니다. [당시 데이터 이슈 #1](https://github.com/HCG0313/LLMfinal-public/issues/1)은 원천 700개에서 바이트가 같은 147개를 제외한 553개를 기록했지만, 이를 실제 학습 문답 수로 사용하지 않습니다.

## 데이터 사전

아래는 공개 main의 기존 JSON과 해당 로더를 대조하여 정리한 주요 필드입니다. 현재 자료를 설명하는 사전이며 새로운 필수 스키마를 정의하거나 기존 데이터를 수정하지 않습니다.

### 1. 게임 사건과 참고 카드

[case_catalog.json](../package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json)은 64개 객체의 배열입니다. 64개 고유 ID와 64개 고유 family ID, 객체당 17개 필드를 확인했습니다.

| 필드 | 자료형 | 의미 |
| --- | --- | --- |
| `id`, `family_id` | 문자열 | 사건 및 사건 계열 식별자 |
| `title`, `category`, `company` | 문자열 | 사건명, 분류, 가상 기업 |
| `facts`, `unknowns` | 문자열 배열 | 확인된 사건 설정과 아직 확인되지 않은 내용 |
| `buffett_view`, `buffett_plan` | 문자열 | 작성 당시 가치 중심 관점과 확인 계획 |
| `shadow_view`, `shadow_plan` | 문자열 | 작성 당시 위험 분석 관점과 확인 계획 |
| `buffett_evidence`, `shadow_evidence` | 문자열 배열 | 초기 참고 카드 ID |
| `bad_reason` | 문자열 | 부적절한 판단 이유의 교육용 예시 |
| `split` | 문자열 | 기존 카탈로그의 train/dev/test 분류 |
| `fictional`, `authored` | 불리언 | 가상 사건·자체 작성 표시 |

카테고리 CEO·공시·실적·자본배분·사업사건·시장·포트폴리오·판단습관은 각각 8개입니다. 카탈로그의 split은 train 48, dev 8, test 8입니다. **카탈로그의 train 48개는 V04의 추가학습 문답 48개와 다른 집계**이며, 이 분류만으로 V10의 학습/평가 분리나 미노출성을 증명하지 않습니다. 현재 게임에서는 카탈로그를 사건 입력으로 사용하며 저장된 관점 문구를 실제 모델 생성 답변으로 간주하지 않습니다.

[초기 참고 카드](../package/Step19_게임_실행/game_runtime/shareholder_v5/evidence_cards.json)는 `id`, `statement`, `source_url`, `kind`로 구성된 19개 객체입니다. 사건에 기록된 참고 ID는 모두 해당 카드에 존재합니다. 초기 카드 19개와 현재 Hybrid RAG의 38개 검색 노트는 별도 자료입니다.

### 2. 시장 가격과 공식 뉴스

[prices.json](../package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/prices.json)의 관측 기간은 2021-12-10~2022-04-18, 게임 기간은 2022-01-03~2022-04-18입니다. 수집 시각은 2026-11-20 09:17:41 KST입니다.

| 필드 | 자료형 | 의미 |
| --- | --- | --- |
| `id`, `retrieved_at_kst` | 문자열 | 시장 데이터 버전 및 실제 수집 시각 |
| `anchor_date` | 날짜 문자열 | 게임 가격 환산 기준일(2022-01-03) |
| `start_day`, `end_day` | 정수 | 게임 상대 일자(0~72) |
| `dates` | 날짜 문자열 배열 | 전체 거래일 88개(게임 시작 전 기록 포함) |
| `assets` | 객체 | 가상 종목별 이름, 비교 종목 코드·이름, 가상 시작 가격 |
| `indices` | 객체 | 4개 지수의 이름과 실제 비교 지수 코드 |
| `observations[symbol][date]` | 객체 | `open`, `high`, `low`, `close`, `volume`의 실제 비교 대상 관측값 |
| `boundary` | 문자열 | 과거 데이터 및 가상 시뮬레이션의 사용 한계 |

9개 가상 종목의 비교 대상은 SPY, QQQ, SHY, NVDA, MSFT, COST, UNP, XOM, JNJ이며, 지수는 S&P 500, Nasdaq Composite, Dow Jones Industrial Average, VIX입니다. 13개 계열 × 88일 = 1,144개 관측 행, OHLCV 5개 항목 기준 5,720개 셀입니다.

[게임 엔진](../package/Step19_게임_실행/game_runtime/investment_game.py)은 가상 종목의 OHLC에 다음 환산 계수를 적용합니다.

```text
환산 계수 = 가상 시작 가격 / 비교 종목의 기준일 종가
가상 OHLC = 실제 비교 종목의 OHLC × 환산 계수
```

표시 가격의 단위는 주당 가상 달러입니다. 거래량은 실제 비교 종목 거래량이며 가상 기업의 거래량이 아닙니다. 배당, 환율, 주식분할에 따른 보유수량 회계 및 실제 주문 체결을 구현한 시장 데이터가 아닙니다. [시장 맥락 코드](../package/Step19_게임_실행/game_runtime/game_market.py)는 해당 일자까지의 차트만 사용합니다.

[news.json](../package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/news.json)은 9개 객체이며 `id`, `published_at`, `source`, `url`, `title`, `body`를 포함합니다. 발표 시각 범위는 2021-12-15~2022-04-12이고 미국 동부 시각의 UTC 오프셋을 보존합니다. 게임은 날짜 및 당일 17:00 기준으로 노출을 제한합니다. 뉴스의 발표일은 관측 대상 경제지표의 월과 구분합니다.

[VERIFIED.json](../package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/VERIFIED.json)은 이전 수집 검증 기록으로, 가격·뉴스 SHA-256 및 집계를 제공합니다. 공개본에는 원시 공급처 응답이 없으므로 `raw_source_hashes_checked` 기록을 이번 독립 원천 검증으로 해석하지 않습니다.

### 3. 가상 재무제표

[fictional_financials.json](../package/Step19_게임_실행/game_runtime/fictional_financials.json)은 LUMI(한빛반도체)·MORW(다온클라우드)의 2019~2021년 연간 자료 6개 객체입니다. 각 객체에 46개 필드가 있으며 수치는 실제 기업 공시가 아닌 교육용 가상 값입니다.

| 필드 그룹 | 실제 필드 | 단위와 해석 |
| --- | --- | --- |
| 기준 시점 | `year`, `published` | 회계연도, 공개일(YYYY-MM-DD) |
| 손익 | `revenue`, `cost`, `gross`, `opex`, `operating`, `interest`, `pretax`, `tax`, `net` | 백만 가상 달러 |
| 자산·부채·자본 | `cash`, `receivables`, `inventory`, `current_assets`, `ppe`, `assets`, `payables`, `short_debt`, `long_debt`, `liabilities`, `equity` 등 | 백만 가상 달러 |
| 현금흐름 | `depreciation`, `working_capital`, `cfo`, `capex`, `cfi`, `cff`, `cash_change`, `opening_cash`, `fcf` 등 | 백만 가상 달러, 원본의 부호 유지 |
| 화면 핵심 지표 | `operating_margin`, `net_margin`, `roe`, `debt_ratio`, `current_ratio` | 백분율(%), 원본 제공값 |

전체 표시 필드와 한글 명칭은 [statement_layout.json](../package/Step19_게임_실행/game_runtime/statement_layout.json)에서 확인합니다. 2019·2020·2021년 공개일은 각각 2020-02-21, 2021-02-19, 2022-02-18입니다. [재무 스냅샷 코드](../package/Step19_게임_실행/game_runtime/game_statements.py)는 `published <= as_of`인 연도만 사용합니다.

다른 가상 기업에 이 두 기업의 수치를 전용하지 않습니다. 미공개 재무는 `not_disclosed` 등 상태로 구분하며, 확인되지 않은 발행주식수·미래 현금흐름·할인율·유지보수 설비투자는 실제 내재가치로 단정하지 않습니다.

### 4. 실행 RAG 근거

| 필드 | 적용 자료 | 의미 |
| --- | --- | --- |
| `id`, `title`, `anchor`, `body` | 기본·확장 | 고유 카드 ID, 제목, 어휘 검색 앵커, 한국어 근거 본문 |
| `sha256`, `source_type` | 기본·확장 | 본문 해시 및 자료 유형 |
| `production_approved` | 기본·확장 | 배포 승인 표시. 현재 38개 모두 false |
| `lane` | 확장 | principle 21개, historical 11개 |
| `source_year`, `eligible_from`, `source_group` | 확장 | 원천 연도, 검색 사용 가능 기준일, 원천 그룹 |
| `training_row_id`, `training_archive_sha256`, `origin` | 확장 | 학습 문답·원천 아카이브 계보와 변환 및 검토 정보 |

[기본 노트](../package/Step19_게임_실행/game_runtime/rag_runtime/DOCS.json) 6개와 [확장 노트](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_DOCS.json) 32개는 총 38개 고유 ID입니다. 확장 원천 연도는 1990~2017년이며, `eligible_from`은 원천 연도+2년의 1월 1일을 사용하는 보수적 대리 기준이지 검증된 실제 출판일이 아닙니다. 확장 32개 모두 `origin.independent_review=false`입니다.

[검색 핀](../package/Step19_게임_실행/game_runtime/rag_runtime/SEARCH_PINS.json)은 E5와 BGE의 리비전 및 각 7개 파일 해시, 검색 게이트 설정을 기록합니다. [출처 감사](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_SOURCE_AUDIT.json)는 2개 원천 아카이브와 4개 제외 행을 기록합니다. [전달 검증 코드](../package/Step19_게임_실행/game_runtime/rag_connection.py)는 근거 ID, 본문 및 검색 범위를 검사합니다. 현재 실행 RAG의 38개 근거와 B12 별도 금융 검색 평가의 자료를 혼용하지 않습니다.

### 5. 학습 문답과 평가 데이터

[V04 TRAIN.json](../training/TRAIN.json)의 48개 고유 문답은 다음 구조입니다.

| 필드 | 자료형 | 의미 |
| --- | --- | --- |
| `id` | 문자열 | 문답 고유 식별자 |
| `kind` | 문자열 | game_full_context 12개, counterfactual_application 12개, replay 24개 |
| `system`, `question`, `answer` | 문자열 | 역할 지시, 입력 문답의 질문, 학습 목표 답변 |
| `origin` | 객체 | 작성 근거, 재사용 계보 또는 가상 게임 입력의 출처 |
| `decision_label` | 문자열(선택) | 신규 24개에만 존재: hold 6, defer 11, reduce 3, buy 3, sell 1 |

V04의 참고 자료는 수동 선택·날짜 제한을 적용한 기존 계보 노트이며 실제 E5/BGE 검색 실행 결과로 만든 문답이 아닙니다. [DATA_SUMMARY.json](../training/DATA_SUMMARY.json)은 데이터 준비 시점의 상태를, [RESULT.json](../training/RESULT.json)은 이후 실제 학습 완료 결과를 기록합니다. 준비 시점의 `actual_gpu_training_completed=false`와 실제 학습 결과를 혼동하지 않습니다.

V10의 252개 문답은 공개 B12 ZIP 안의 `outputs/STEP_B11_6_1_*/V10_TRAIN_ROWS.json`에서 확인합니다. 구성은 V09 재학습 111, 금융 지식 55, 역사적 가치투자 판단 50, 교정 36입니다. [B12 보고](../research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md)의 기록상 Assistant-only 학습 토큰은 EOS 포함 21,853개/epoch, 최대 길이 3,991토큰입니다. 알려진 평가 고유 문항 184개와의 직접·고유사도 중복 0건은 당시 검사 기록이며 모든 역사적 학습 및 의미적 누출을 배제한 결과가 아닙니다.

V10 ZIP의 전체 행 스키마는 이번 GitHub 텍스트 검사에서 직접 열지 않았으므로 V04와 동일하다고 단정하지 않습니다. [공개 ZIP 검증 코드](../research/2026-12-14/B12/verify_public_b12.py)는 파일 해시와 V10 고유 ID 252개 등을 검사합니다. [원본 학습 재현 한계](../training/v10-epoch1/#학습-재현-범위)도 함께 확인해야 합니다.

[actual_comparison.json](../package/모델_평가/actual_comparison.json)은 모델·리비전·어댑터 해시와 V04 비교 질문 6개(`rows`)를 포함합니다.

| 필드 | 의미 |
| --- | --- |
| `rows[].id`, `case`, `question` | 질문 ID, 사건 ID 및 질문 |
| `facts`, `unknowns`, `reference` | 채점에 사용하는 사실, 미확인 정보 및 기대 근거 |
| `finance_reference` | 해당 질문의 재무 근거 기록 |
| `matched_prompt`, `generation_options` | Base·V04의 동일 조건 비교용 입력 및 설정 |
| `base`, `adapter`, `production` | 저장 생성 및 검증 기록, 게임 역할별 응답 기록 |

[grades.json](../package/모델_평가/grades.json)은 6문항 × 4조건의 24개 채점 레코드이며, 각 값은 질문 대응·사실 보존·판단 근거·중대 오류(각 0/1) 및 설명의 5항목입니다. [점수 계산](../package/모델_평가/score_comparison.py)은 앞의 3개 항목을 의미 점수로 합산하고 기술 검사는 별도 집계합니다. 저장 점수 재계산은 새 모델 응답 생성 또는 독립 재채점과 다릅니다.

## 무결성 검사와 남은 확인

| 검사 대상 | 확인 방법 |
| --- | --- |
| 실행 패키지 | [SHA256.json](../package/SHA256.json), [실행 매니페스트](../package/Step19_게임_실행/MANIFEST.json), [제출 검증](../verify_submission.py) |
| 시장·뉴스 | 시장 폴더의 VERIFIED.json 및 게임 엔진의 파일 해시 검사 |
| 학습·RAG | 학습 입력·가중치와 RAG 본문·원천 해시, 고정 리비전 검사 |
| B12 연구 ZIP | [검증·추출 명령](../research/2026-12-14/B12/#로컬에서-확인하기) |
| 역사적 연구 스냅샷 | [공개 범위 및 누락 경로](../research/README.md) |

이번 데이터 사전 작성에서는 공개 JSON의 구조와 집계 및 로더의 처리 규칙을 확인했습니다. 전체 ZIP 추출, 원시 시장 가격 재수집, 원문 요약 사실 확인, 권리 확인, 의미 중복 검사 및 CUDA 학습을 수행하지 않았습니다. V10 재학습 선행 ZIP 및 이전 연구 자료의 일부 경로 누락은 별도 복원 과제로 유지합니다.

[외부 모델·자료 출처와 고지](THIRD_PARTY_NOTICES.txt) · [실행 및 검증](reproduce.md)
