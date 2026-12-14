# 게임 구조와 API 흐름

가상 투자 사건을 시작한 뒤 두 멘토의 의견을 확인하고, 사용자가 고른 A 또는 B가 가상 계좌에 반영되기까지의 흐름입니다. `V07` 제출 실행본을 기준으로 작성했습니다.

## 구성 요소

| 구성 | 맡은 일 | 코드 확인 |
| --- | --- | --- |
| 웹 화면 | 사건과 멘토 답변, 선택 결과를 표시 | [웹 코드](../package/Step19_게임_실행/game_runtime/web/) |
| FastAPI | 사건 시작, 답변 요청과 상태 조회, 확인 및 선택 처리 | [API 코드](../package/Step19_게임_실행/game_runtime/investment_api.py) |
| 멘토 실행부 | 사건·재무 맥락을 준비하고 근거를 검색해 역할별 답변 생성 | [실행 코드](../package/Step19_게임_실행/game_runtime/SCHOOL_GAME.py) · [검색 연동](../package/Step19_게임_실행/game_runtime/rag_connection.py) |
| 게임 엔진 | 게임 상태를 저장하고 사용자가 고른 거래를 가상 계좌에 반영 | [거래 및 상태 코드](../package/Step19_게임_실행/game_runtime/investment_game.py) |

## 멘토 요청과 사용자 선택

```mermaid
sequenceDiagram
    actor U as 사용자
    participant W as 게임 화면
    participant A as FastAPI
    participant M as 두 멘토 실행부
    participant G as 게임 엔진
    U->>W: 사건 시작과 의견 요청
    W->>A: POST /api/duel/begin
    A-->>W: 사건과 초기 상태
    W->>A: POST /api/duel/mentors
    A->>G: 사건과 재무 맥락 구성
    G-->>A: 멘토 입력
    A-->>W: 생성 진행 상태
    par 백그라운드 생성
        A->>M: 근거 검색과 의견 생성 작업
        M-->>A: 두 역할의 생성 결과
    and 화면에서 상태 조회
        loop 응답이 준비되거나 실패할 때까지
            W->>A: GET /api/duel/session/{sid}
            A-->>W: 현재 상태와 공개 가능한 의견
        end
    end
    alt 생성 검사 통과
        W-->>U: 두 멘토 의견 표시
        U->>W: 두 의견 확인 후 A 또는 B 선택
        W->>A: POST /api/duel/ack (역할별 요청)
        A-->>W: 의견 확인 상태
        W->>A: POST /api/duel/choose
        A->>G: 사건 및 확인 상태 검증 후 가상 거래
        G-->>A: 거래 결과와 갱신된 계좌
        A-->>W: 선택 결과
    else 생성 실패
        W-->>U: 재요청 안내, 가상 거래 미실행
    end
```

의견 생성과 화면의 상태 조회는 비동기로 진행됩니다. 서버는 두 의견의 생성 검사와 역할별 확인이 끝난 뒤에만 선택을 받아들입니다. 멘토 답변 자체가 거래를 실행하지 않으며, 거래 계산은 게임 엔진에서 처리합니다.

## 검증 근거

- [게임·API 테스트](../package/Step19_게임_실행/game_runtime/test_investment_game.py): 생성 진행 상태, 의견 확인 전 거래 차단, 시연 3개 사건과 종료 집계를 점검합니다. CPU 테스트는 멘토 답변을 대체합니다.
- [실제 GPU 시연 기록](v07-verification-20261210.json): 한 사건에서 멘토 의견 생성부터 브라우저 가상 거래까지 확인했습니다. 전체 시연 재실행을 의미하지 않습니다.
- [실행 및 검증 안내](reproduce.md): 파일 무결성 검사, CPU 게임 검증, 실제 CUDA 실행을 분리했습니다.
