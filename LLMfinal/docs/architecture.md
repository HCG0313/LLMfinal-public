# 게임 구조와 API 흐름

가상 투자 사건을 시작한 뒤 두 멘토의 의견을 확인하고, 사용자가 고른 A 또는 B가 가상 계좌에 반영되기까지의 흐름입니다. 현재 main은 기존 V07 게임 엔진과 V10 모델을 결합합니다. [입력 데이터](data-inventory.md) · [현재 실행 안내](reproduce.md)

## 구성 요소

| 구성 | 맡은 일 | 코드 확인 |
| --- | --- | --- |
| 웹 화면 | 사건과 멘토 답변, 선택 결과를 표시 | [웹 코드](../package/Step19_게임_실행/game_runtime/web/) |
| FastAPI | 사건 시작, 답변 요청과 상태 조회, 확인 및 선택 처리 | [API 코드](../package/Step19_게임_실행/game_runtime/investment_api.py) |
| 재무·검색 처리 | 기준일의 가상 재무·시장 맥락을 준비하고, 질문 주제 또는 사건에 맞는 참고 근거를 검색 | [실행 코드](../package/Step19_게임_실행/game_runtime/SCHOOL_GAME.py) · [검색 연동](../package/Step19_게임_실행/game_runtime/rag_connection.py) |
| 멘토 실행부 | Qwen3-4B에 역할별 입력을 전달해 가치 중심(V10 Epoch 1 LoRA)과 그림자(기본 모델) 의견을 차례로 독립 생성하고 기술 검사 | [생성·검사 코드](../package/Step19_게임_실행/game_runtime/independent_mentors.py) |
| 게임 엔진 | 게임 상태를 저장하고 사용자가 고른 거래를 가상 계좌에 반영 | [거래 및 상태 코드](../package/Step19_게임_실행/game_runtime/investment_game.py) |

## 입력부터 결과까지

| 순서 | 처리 | 산출물·실패 시 동작 |
| --- | --- | --- |
| 1. 사건 시작 | 서버가 설정된 시연 또는 본 게임의 현재 사건을 불러옵니다. | 사건 설명, 그날까지 공개된 차트·뉴스, A/B 선택지와 현재 계좌 상태 |
| 2. 계산과 검색 | 코드가 사건 기준일의 재무 지표·추세를 계산합니다. RAG는 사건 또는 질문 주제에서 참고 자료를 검색하고 범위를 확인합니다. | 재무 계산값과 선택된 근거를 입력에서 구분. 검색 결과가 없으면 확인된 기업 사실을 대신 만들어 넣지 않음 |
| 3. 역할별 생성 | 같은 기반 모델에서 가치 중심은 V10 Epoch 1 어댑터를 적용하고 그림자는 기본 모델로 생성합니다. | 서로를 인용하거나 반대 결론을 강제하지 않는 두 의견. 진행 상태는 별도 API로 확인 |
| 4. 기술 검사 | 시스템이 실제 생성 여부, 응답 완료, 반복·형식 오류 등을 검사합니다. | 두 응답이 통과해야 거래 선택을 진행. 실패 시 상태를 기록하고 수동 재요청 안내 |
| 5. 확인·거래 | 사용자가 두 답변을 확인하고 선택합니다. 게임 엔진이 현재 사건, 확인 여부, 잔고 및 보유 수량을 다시 확인합니다. | 선택 내역과 가상 계좌를 갱신하고, 다음 사건 또는 종료 집계로 진행 |

## 멘토 요청과 사용자 선택

```mermaid
sequenceDiagram
    actor U as 사용자
    participant W as 게임 화면
    participant A as FastAPI
    participant G as 게임 엔진
    participant M as 멘토 실행부
    U->>W: 가상 사건 시작
    W->>A: POST /api/duel/begin
    A-->>W: 사건과 초기 상태
    U->>W: 멘토 의견 요청 (질문은 선택)
    W->>A: POST /api/duel/mentors
    A->>G: 현재 사건 기준으로 재무 및 계좌 맥락 구성
    G-->>A: 사건 입력과 계산값
    Note over A: 현재 사건과 모델 준비 상태 확인 후 백그라운드 생성 시작
    par 서버에서 답변 생성
        A->>M: 사건 맥락과 질문 전달
        M->>M: 사건 또는 질문 주제로 RAG 근거 검색
        M->>M: 가치 중심 멘토 답변 생성 및 검사
        M->>M: 그림자 멘토 답변 생성 및 검사
        M-->>A: 두 역할의 응답과 기술 검사 결과
        A->>A: 두 응답 통과 시 ready, 그 외 error 기록
    and 화면에서 진행 상태 확인
        loop 생성 중 상태 조회
            W->>A: GET /api/duel/session/{sid}
            A-->>W: 진행 상태와 표시할 수 있는 의견
        end
    end
    alt 두 응답이 기술 검사 통과
        W-->>U: 두 의견을 확인할 수 있는 상태
        U->>W: 각 멘토의 의견 확인
        W->>A: POST /api/duel/ack (역할별 요청)
        A-->>W: 의견 확인 상태
        U->>W: 두 의견 확인 후 A 또는 B를 직접 선택
        W->>A: POST /api/duel/choose
        A->>G: 사건, 응답 검사, 확인 여부와 거래 가능 조건 재검증
        G-->>A: 거래 결과와 갱신된 계좌
        A-->>W: 선택 결과
    else 생성 또는 기술 검사 실패
        W-->>U: 가상 거래 차단 및 재요청 안내
    end
```

- **생성 요청:** 모델이 준비되지 않았거나 다른 생성 작업이 진행 중이면 새 작업을 시작하지 않고 다시 요청할 수 있는 상태를 반환합니다. 화면의 진행 상태 조회는 의견 생성 요청과 별개입니다.
- **두 멘토 의견:** 그림자 멘토는 가치 중심 멘토의 생성 답변을 입력으로 사용하지 않습니다. 서로 다른 관점을 제시하지만 결론이 같을 수 있으며, 멘토의 의견과 게임의 A/B 선택은 별개입니다.
- **거래 조건:** 생성 중이거나 일부 답변만 표시된 상태에서는 거래를 할 수 없습니다. 두 응답의 기술 검사와 사용자 확인이 끝난 뒤에도, 엔진은 현재 사건과 현금·보유 수량 등 거래 가능 조건을 다시 확인합니다.
- **검사 한계:** 기술 검사는 출력이 잘리거나 문장을 반복하는 등의 오류를 찾습니다. 모델 답변의 금융 판단이나 검색 근거의 해석이 맞다고 보증하지 않습니다.

## 검증 근거

- [공개 앱 진입점 테스트](../test_public_game.py): GPU 없이 실제 제출 앱의 웹 파일, 사건 카탈로그, 재무 API 및 모델 미준비 시 거래 차단을 확인합니다.
- [게임·API 테스트](../package/Step19_게임_실행/game_runtime/test_investment_game.py): 생성 진행 상태, 의견 확인 전 거래 차단, 시연 3개 사건과 종료 집계를 점검합니다. CPU 테스트는 멘토 답변을 대체합니다.
- [과거 V07/V04 GPU 시연 기록](v07-verification-20261210.json): 한 사건에서 멘토 의견 생성부터 브라우저 가상 거래까지 확인했습니다. 현재 V10의 GPU 통합 검증이나 전체 시연 재실행을 의미하지 않습니다.
- [실행 및 검증 안내](reproduce.md): 파일 무결성 검사, CPU 게임 검증, 실제 CUDA 실행을 분리했습니다.

## 기본 게임과 후속 모델

| 경로 | 모델 및 코드 | 재현 범위 |
| --- | --- | --- |
| 기본 게임 | `prepare_runtime.py launch` → `SCHOOL_GAME.py --model v10_epoch1` → V10 Epoch 1 / Shadow Base | 게임 웹·API와 가상 거래. 작업 폴더는 V04와 분리하며 이전 가중치로 자동 전환하지 않습니다. |
| [B12 격리 연구](../research/2026-12-14/B12/) | 금융 계산·검색·출력 검사를 결합한 별도 API → V10 Epoch 1 / Shadow Base | 공개 자료 검증 및 추출 가능. 학교 GPU의 네 사건·여덟 답변 기록은 기본 게임 전체의 검증 결과가 아닙니다. |

## 현재 게임의 Hybrid RAG 검색

현재 main에서 사용하는 구현은 [expanded_rag.py](../package/Step19_게임_실행/game_runtime/expanded_rag.py)입니다. 기본 노트 6개와 확장 노트 32개를 사용합니다. B12의 별도 금융 검색 실험과는 자료 및 평가 범위가 다릅니다.

```mermaid
flowchart TD
    context["서버 사건 맥락 및 허용된 질문 주제"]
    policy["검색 정책: 일반 또는 정확히 일치하는 검토 시연"]
    scope{"질의 범위, 길이, 기준일 유효?"}
    anchors["공개 가능 날짜 및 어휘 앵커 일치 후보"]
    candidates{"어휘 후보 존재?"}
    e5["E5 질의 임베딩과 유사도"]
    intent{"의도 게이트 통과, 잘림 없음?"}
    rrf["어휘 순위와 후보 내 의미 순위 RRF 결합"]
    shortlist["원칙·역사 계열별 최대 4개 후보"]
    bge["BGE 교차 인코더 재순위화"]
    accept{"잘림 없이 CE 기준 초과 후보 존재?"}
    matched["계열별 최대 1개, 총 최대 2개 노트"]
    blocked["blocked: 근거 없음"]
    noresult["no_match: 근거 없음"]

    context --> policy --> scope
    scope -->|아니오| blocked
    scope -->|예| anchors --> candidates
    candidates -->|아니오| noresult
    candidates -->|예| e5 --> intent
    intent -->|아니오| noresult
    intent -->|예| rrf --> shortlist --> bge --> accept
    accept -->|예| matched
    accept -->|아니오| noresult
```

| 구현 단계 | 실제 규칙 |
| --- | --- |
| 검색 입력 | 원시 사용자 질문을 그대로 검색하지 않음. 사건 입력, 허용된 질문 주제, 재무 추세에서 만든 주제 사용 |
| 범위·시점 | 빈 질의, 800자 초과 질의, 전체 1,000자 초과, 금지 범위 및 잘못된 기준일 차단 |
| 어휘 후보 | `eligible_from <= as_of`인 노트 중 서로 다른 앵커 일치 횟수로 정렬 |
| E5 | CPU에서 384차원 정규화 임베딩 사용. 의도 점수 및 보조 프로필 게이트 적용 |
| RRF | 어휘·의미 순위의 가중치는 각각 0.5, 순위 상수 20. 의미 순위는 어휘 후보 내에서 계산하므로 dense-only 후보를 추가하지 않음 |
| BGE | 원칙·역사 계열별 최대 4개씩 재순위화. 계열별 CE 점수가 기준을 초과하는 첫 노트만 선택 |
| CE 기준 | 일반 질의는 0.0, SH17·SH01·SH41의 정확히 일치하는 검토된 맥락만 -3.0. 이전 게이트는 유지 |
| 예외 | 검색 모델의 점수가 유한하지 않거나 반환 점수 집합이 다르면 예외 발생. 정상적인 no_match와 구분 |

[검색 범위 가드](../package/Step19_게임_실행/game_runtime/rag_runtime/scope_guard.py) · [E5 및 RRF 구현](../package/Step19_게임_실행/game_runtime/rag_runtime/HYBRID_SEARCH.py) · [검색 정책](../package/Step19_게임_실행/game_runtime/rag_review_policy.py) · [검색 모델 핀](../package/Step19_게임_실행/game_runtime/rag_runtime/SEARCH_PINS.json).

### 근거 전달 및 실패 처리

```mermaid
flowchart TD
    report["검색 결과: matched / no_match / blocked"]
    audit{"기준일, 정책, 순위, 점수, 본문 및 ID 일치?"}
    error["잘못된 보고서: 예외, 생성 경로 실패"]
    available{"matched 상태?"}
    notes["선택 근거와 전달 해시 기록"]
    empty["빈 근거 목록: 임의 대체 금지"]
    prompt["역할별 입력 구성, 참고 근거와 사건 사실 구분"]
    generation["두 멘토 독립 생성 및 기술 검사"]
    flags["전달 감사와 모델 사용·의미 검수 상태 기록"]

    report --> audit
    audit -->|불일치| error
    audit -->|일치| available
    available -->|예| notes --> prompt
    available -->|아니오| empty --> prompt
    prompt --> generation --> flags
```

[rag_connection.py](../package/Step19_게임_실행/game_runtime/rag_connection.py)는 요청당 한 번 검색하고 보고서를 검증합니다. 정상적인 검색 실패는 빈 목록을 전달하며, 부적절한 결과를 채워 넣지 않습니다. 검증된 본문 전달은 해당 근거가 올바르게 해석되었다는 증거가 아닙니다. 사용자 질문용 입력은 역할과 질문 주제에 맞춰 일부 근거를 선택할 수 있으므로 검색 결과의 모든 노트가 모든 답변에 쓰였다고 단정하지 않습니다.

현재 검색 노트는 배포 승인되지 않은 개발용 자료이고 확장 게이트 전체는 보정되지 않았습니다. [출처 및 데이터 사전](data-inventory.md#4-실행-rag-근거) · [검색 경로 테스트](../package/Step19_게임_실행/game_runtime/test_expanded_rag.py) · [전달 무결성 테스트](../package/Step19_게임_실행/game_runtime/test_rag_connection.py) · [검토된 시연 정책 테스트](../package/Step19_게임_실행/game_runtime/test_reviewed_rag_policy.py).

## 금융 계산과 모델 입력의 분리

```mermaid
flowchart TD
    source["가상 재무제표와 사건 기준일"]
    visible["기준일까지 공개된 재무 데이터"]
    calc["금융 계산 엔진"]
    trend["재무제표 및 추세 계산"]
    market["가상 시장 차트와 가치평가 맥락"]
    verify{"종목, 기준일, 공개 상태, 수치 일치?"}
    stop["불일치: 예외"]
    ref["finance_reference: 확인된 계산값 및 미산출 상태"]
    role["역할별 멘토 입력"]
    answer["생성 답변"]
    diagnostic["제한된 명명 지표 및 단위 패턴 진단"]
    tech["생성 기술 검사 별도"]
    user["두 의견 확인 후 사용자 선택"]
    trade["거래 엔진의 상태 및 가상 계좌 검사"]

    source --> visible
    visible --> calc --> verify
    visible --> trend --> verify
    market --> verify
    verify -->|실패| stop
    verify -->|통과| ref --> role --> answer
    answer --> diagnostic
    answer --> tech
    tech -->|두 답변 통과| user --> trade
```

[finance_grounding.py](../package/Step19_게임_실행/game_runtime/finance_grounding.py)는 계산값과 재무 추세를 교차 검사합니다. 예를 들어 FCF는 CFO와 음수 CAPEX의 합, 이자보상배율은 영업이익/이자비용이며, 백만 가상 달러·%·배 단위를 구분합니다. 실제 내재가치나 실제 안전마진이 산출되지 않은 경우에는 해당 값이 미산출 상태로 남습니다.

생성 후 수치 진단은 `literal_match_only`, `review_required`, `no_explicit_metric_detected` 등의 상태를 기록합니다. 이 진단은 답변을 다시 쓰거나 모든 의미 오류를 찾는 장치가 아니며, 일반적인 수치 진단 결과만으로 거래 허용 여부를 결정하지 않습니다. 기술 검사와 사용자 확인, 거래 가능 조건을 별도로 적용합니다.

[재무 스냅샷](../package/Step19_게임_실행/game_runtime/game_statements.py) · [계산 엔진](../package/Step19_게임_실행/game_runtime/finance_runtime/) · [멘토 생성 및 수치 진단 연동](../package/Step19_게임_실행/game_runtime/independent_mentors.py) · [금융 근거 테스트](../package/Step19_게임_실행/game_runtime/test_finance_grounding.py).

## V10 학습과 현재 실행

```mermaid
flowchart LR
    data["검증된 V10 학습 문답 252개"] --> tok["채팅 템플릿과 답변 토큰 마스크"]
    parent["V09 선행 어댑터"] --> fit["QLoRA 지도 미세조정"]
    tok --> fit
    fit --> e1["V10 Epoch 1 · 게임 기본값"]
    fit --> e2["V10 Epoch 2 · 비교 보존"]
    e1 --> game["가치 중심 멘토 추론"]
    base["Qwen3-4B · 어댑터 비활성화"] --> shadow["그림자 멘토 독립 추론"]
```

그림은 보존된 학습 및 현재 실행 관계를 나타냅니다. [CPU 토크나이저 재현](../training/v10-epoch1/#학교-서버-없이-검증한-토크나이저)은 입력 일치를 확인한 것이며, 새 가중치 학습이 아닙니다. V12는 별도 연구 후보입니다.

## 모델 평가 구조

### 기존 V04 동일 조건 비교

2026-12-09의 실제 비교 스크립트는 V04 LoRA의 첫 가치 중심 응답과 동일 입력·생성 조건의 Base 응답을 대조합니다. 게임 역할 비교는 최종 응답을 사용하며 역할별 프롬프트와 가중치가 함께 달라집니다.

```mermaid
flowchart TD
    questions["시연 사건 3개 · 고정 질문 6개"]
    live["V04 가치 중심 / 그림자 Base의 게임 응답"]
    first["첫 가치 중심 호출의 입력 및 생성 옵션"]
    base["동일 조건 Base 생성, LoRA 비활성화"]
    adapter["기록한 V04 첫 생성"]
    hash{"입력 해시 일치 및 어댑터 상태 확인?"}
    stop["불일치: 비교 중단"]
    saved["actual_comparison.json"]
    rubric["grades.json: 내부 평가자의 저장 채점"]
    score["score_comparison.py: 의미 점수 및 기술 검사 재집계"]
    result["동일 조건 6문항: Base 16/18, V04 10/18"]

    questions --> live --> first
    first --> base --> hash
    first --> adapter --> hash
    hash -->|실패| stop
    hash -->|통과| saved
    live --> saved
    saved --> score
    rubric --> score --> result
```

6문항 × 4개 평가 조건의 저장 채점은 24개입니다. 각 의미 점수는 질문 대응·사실 보존·판단 근거를 0/1로 채점한 합계이며, 중대 오류와 기술 검사는 별도 집계합니다. 같은 출력이 동일 조건 비교와 게임 역할 비교에 포함될 수 있으므로 24개 독립 생성이라고 해석하지 않습니다.

[비교 실행 코드](../package/모델_평가/run_comparison.py) · [루브릭](../package/모델_평가/RUBRIC.md) · [저장 응답](../package/모델_평가/actual_comparison.json) · [저장 채점](../package/모델_평가/grades.json) · [집계 코드](../package/모델_평가/score_comparison.py) · [기존 결과](../package/모델_평가/MODEL_EVALUATION.md).

### B12 연구 및 현재 게임의 검증 구분

```mermaid
flowchart TD
    model["B12 모델 자체 평가: RAG 및 계산기 미사용"]
    labels["판단 라벨, 대조쌍, EOS, 수치 문자열 검사"]
    meaning["실제 수치 확인 및 별도 의미 채점"]
    search["B12 별도 검색 평가: 85건"]
    retrieval["양성 검색 순위, 음성 차단, 범위 검사"]
    finance["B7 금융 계산 및 범위 회귀"]
    system["B12 격리 API: 4개 사건, 8개 응답"]
    delivery["검색 연결 및 응답 기술 검사"]
    selection["모델 선정 근거: 현재 V10 E1 유지"]
    pending["현재 V10 새 CUDA 게임 통합 검증 필요"]
    ledger["두 실제 응답, 사용자 확인, 가상 거래 및 계좌 검증"]

    model --> labels --> selection
    model --> meaning --> selection
    search --> retrieval --> system
    finance --> system --> delivery
    selection --> pending
    delivery -.-> pending
    pending --> ledger
```

| 검증 층위 | 저장된 결과 | 해석 한계 |
| --- | --- | --- |
| B12 모델 자체 | 76문항(금융 48·가치 판단 보존 28), Base는 48문항만, 어댑터 6종은 각 76문항, 합계 504응답 | 기존 응답 재사용 포함. V10 판단 라벨 15/16, 대조쌍 7/8과 의미 점수는 별개 |
| B12 검색 | 85건(양성 65·음성 12·차단 8), Hit@1 49.23% → 95.38%, Hit@5 78.46% → 100%, MRR@10 0.620812 → 0.971795 | 양성 65건 비교. 현재 게임 38개 노트의 검색 성능이 아님 |
| 고정 검색 게이트 | 양성 62/65 유지, 음성 12/12 차단 | 검색 단계의 결과이지 모델 답변의 정확도 아님 |
| B7 금융 계산 | 신규 수치 49/49, 범위 회귀 416/416 | 계산기 검증. V10 모델 자체 수치 2/7과 구분 |
| B12 격리 API | 기술 검사 8/8, 실제 Hybrid RAG 연결 2/4 사건 | 나머지 2개 사건의 정성 근거 대체는 검색 성공이 아님. 현재 게임의 계좌 반영 결과도 아님 |
| 현재 게임 | [verify_live.py](../research/v10-game-preview/verify_live.py)가 모델명·어댑터 해시·독립 생성·확인 전 거래 차단·계좌 변동 및 중복 요청 등을 검증하도록 구현 | 새 CUDA 통합 실행 기록은 미완료. 이 도구도 의미 정확성을 자동 승인하지 않음 |

[실제 B12 평가 보고](../research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md) · [B7-4-3 계산 결과](../research/2026-12-12/STEP_B7_4_3_SCHOOL_SCOPE_REGRESSION/SUMMARY.json) · [V10 모델 선택](../training/v10-epoch1/#모델-선택과-실행-연결) · [현재 검증 범위](reproduce.md#모델-버전과-검증-범위).

위 구조도는 실제 소스와 저장된 연구 보고의 처리 관계를 설명합니다. 이번 문서 작성에서 검색 모델 실행, 평가 재채점, GPU 추론, 게임 실행을 새로 수행하지 않았습니다.
