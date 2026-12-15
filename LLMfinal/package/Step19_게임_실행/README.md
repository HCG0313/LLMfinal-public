# 현재 제출 게임 · V10 Epoch 1

이 폴더의 `Step19`는 **게임 엔진의 기존 경로**입니다. 현재 `main/LLMfinal`에서 실행하면 가치 중심 멘토에 V10 Epoch 1, 그림자 멘토에 Qwen3-4B Base를 사용합니다. V04 체크포인트는 현재 기본 실행에 필요하지 않습니다.

- [설치와 재현](../../docs/reproduce.md): `prepare_runtime.py restore`, `check`, `launch` 순서.
- [V10 어댑터 로더](game_runtime/v10_preview.py) · [게임 서버](game_runtime/SCHOOL_GAME.py) · [웹 UI](game_runtime/web/).
- [현재 V10 학습 입력과 체크포인트](../../training/v10-epoch1/).

[ORIGINAL_MANIFEST.json](ORIGINAL_MANIFEST.json)과 이전 학교 실행 기록은 개발 이력입니다. 현재 런타임은 [MANIFEST.json](MANIFEST.json)으로 검증합니다.
