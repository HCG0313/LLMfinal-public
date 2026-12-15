# Step17·19 · 금융 계산과 게임 통합

현재 실행 진입점은 [SCHOOL_GAME.py](../Step19_게임_실행/game_runtime/SCHOOL_GAME.py)입니다. 사건의 기준일 재무·시장 입력을 계산하고, 질문이나 사건에 맞는 검색 근거를 두 멘토의 입력에 제공한 뒤 사용자의 선택을 가상 계좌에 반영합니다.

| 역할 | 실제 코드 |
| --- | --- |
| 금융 계산 및 입력 검증 | [finance_runtime/](../Step19_게임_실행/game_runtime/finance_runtime/) |
| 게임 재무·수치 연결 | [game_finance.py](../Step19_게임_실행/game_runtime/game_finance.py) · [finance_grounding.py](../Step19_게임_실행/game_runtime/finance_grounding.py) |
| 검색 및 범위 검사 | [rag_runtime/](../Step19_게임_실행/game_runtime/rag_runtime/) · [rag_connection.py](../Step19_게임_실행/game_runtime/rag_connection.py) |
| 멘토와 사용자 선택 | [independent_mentors.py](../Step19_게임_실행/game_runtime/independent_mentors.py) · [investment_game.py](../Step19_게임_실행/game_runtime/investment_game.py) |

[전체 시스템·API 구조](../../docs/architecture.md) · [실행 및 검증](../../docs/reproduce.md).

[12월 12일 B7-4-3 연구](../../research/2026-12-12/STEP_B7_4_3_SCHOOL_SCOPE_REGRESSION/)의 금융 계산 모듈과 요구사항 데이터는 당시 실험 증거를 보존하기 위한 별도 복사본입니다. 현재 게임은 위 실행 폴더의 모듈을 사용합니다. 연구 결과가 현재 게임 전체의 통합 검증을 뜻하지는 않습니다.

기존 V07 설명 및 원본 보관 위치는 [2026-12-10 Gate2 시스템 기록](../../docs/review-20261210/Gate2/03_시스템.md)에 보존합니다.
