# 현재 V10 모델과 이전 학습 원본

**현재 게임은 [V10 Epoch 1 문답·코드·가중치](v10-epoch1/)를 사용합니다.** 아래 V04 파일은 기존 실험의 비교와 복원을 위한 원본이며, 현재 실행 모델이 아닙니다.

- [TRAIN.json](TRAIN.json): 실제 학습 문답 48개. [분류와 제외 규칙](DATA_SUMMARY.json)
- [학습 코드](RUN_TRAIN.py)와 [학습 입력 및 선행 체크포인트](inputs/).
- [V04 실행 어댑터 ZIP](BUFFETT_V5_STEP19_7_V04_LIGHT_20261208_223653_897276.zip) · [학습 결과](RESULT.json).
- [V10 학습·결과와 공개 ZIP](../research/2026-12-14/B12/)은 별도이며, V04 문답과 합산하지 않습니다.
