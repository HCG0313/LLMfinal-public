# Step17·19 금융 계산과 게임 통합

1. 게임 화면에서 사건을 확인하고 직접 질문을 입력한다.
2. 계산 모듈이 가용 재무 입력에서 근거를 만들고 RAG가 질문과 관련된 투자 원칙을 검색한다.
3. 질문과 근거를 두 역할의 프롬프트로 구성해 각각 답변을 생성한다.
4. 화면에서 근거와 멘토 의견을 확인하고 사용자가 선택한다.

`game_runtime/SCHOOL_GAME.py`가 실행 진입점이다. 계산은 `game_runtime/finance_runtime/`, 검색은 `game_runtime/rag_runtime/`, 화면은 `game_runtime/web/`에 있다. 실행 ZIP 밖의 Qwen3-4B, 가중치 및 검색 모델 캐시는 별도 자원이다.

[V07 실행 원본](https://drive.google.com/file/d/1Nm3eZDW6fHxYAr_J3ow0_PW0zybwrfnU/view)
