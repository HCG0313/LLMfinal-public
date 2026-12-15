# 채점용 실행 패키지와 평가

현재 기본 모델은 **V10 Epoch 1 / 그림자 Qwen3-4B Base**입니다. `Step19_게임_실행`은 기존 게임 엔진의 경로이며 모델 버전 표시가 아닙니다. [공개 복원·실행](../docs/reproduce.md) · [현재 모델과 학습 입력](../training/v10-epoch1/) · [V04 보존본](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal).

| 위치 | 내용 |
| --- | --- |
| [게임 실행 파일](Step19_게임_실행/) | 웹·API, 사건과 재무 데이터, 시장 입력, 검색 근거 및 모델 핀 |
| [모델 비교 평가](모델_평가/) | 동일 입력에서 얻은 저장 답변, 채점 자료와 비교 코드 |
| [데이터 단계 안내](Step15_데이터/) · [모델 계보](Step16_18_19_모델/) · [금융 계산](Step17_금융_계산/) | 현재 실제 파일로 연결되는 안내 문서 (원본 Gate2 기록은 별도 보존) |
| [파일 결합 대장](파일_결합_대장.md) | 현재 제출 자료와 과거 결합 기록의 구분 |
| [SHA256.json](SHA256.json) | 제출 게임·평가 파일의 검증 목록 |

실행 패키지의 [원본 기록](Step19_게임_실행/ORIGINAL_MANIFEST.json)과 [현재 실행 매니페스트](Step19_게임_실행/MANIFEST.json)는 구분합니다. 저장 답변의 재채점은 `python -X utf8 -B verify_submission.py`로 확인하며 실제 멘토 답변을 새로 생성하는 단계와는 별개입니다.
