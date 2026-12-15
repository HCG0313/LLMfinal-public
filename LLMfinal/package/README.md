# 게임 코드와 실행 데이터

현재 제출 게임은 **가치 중심 V10 Epoch 1 / 그림자 Qwen3-4B Base**를 사용합니다. `Step19_게임_실행`은 기존 게임 엔진 경로이며 멘토 모델의 버전명이 아닙니다.

| 역할 | 파일 |
| --- | --- |
| 게임 실행과 모델 로드 | [SCHOOL_GAME.py](Step19_게임_실행/game_runtime/SCHOOL_GAME.py) · [V10 가중치 검사](Step19_게임_실행/game_runtime/v10_preview.py) |
| 웹 화면과 사용자 선택 | [웹 UI](Step19_게임_실행/game_runtime/web/) · [API](Step19_게임_실행/game_runtime/investment_api.py) · [가상 계좌](Step19_게임_실행/game_runtime/investment_game.py) |
| 재무 계산과 참고 근거 검색 | [금융 계산](Step19_게임_실행/game_runtime/finance_runtime/) · [검색](Step19_게임_실행/game_runtime/rag_runtime/) · [입력 데이터 목록](../docs/data-inventory.md) |
| 기존 V04 비교의 코드와 결과 | [비교 보고서](모델_평가/MODEL_EVALUATION.md) · [저장 응답](모델_평가/actual_comparison.json) · [재채점 코드](모델_평가/score_comparison.py) |
| 파일 무결성 | [제출 패키지 해시](SHA256.json) · [게임 실행 매니페스트](Step19_게임_실행/MANIFEST.json) |

[현재 실행과 재현](../docs/reproduce.md) · [학습 데이터와 가중치](../training/v10-epoch1/) · [시스템 구조](../docs/architecture.md)

기존 결합 대장과 단계별 안내는 [정리 전 커밋](https://github.com/HCG0313/LLMfinal-public/tree/a9b3643c72fd1c1da50c878c46d5ad09f8693f1a/LLMfinal/package)에 보존합니다. 실제 실행·평가 파일과 원본 매니페스트는 유지했습니다.
