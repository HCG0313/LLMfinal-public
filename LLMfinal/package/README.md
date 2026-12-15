# 채점용 실행 패키지와 평가

이 폴더는 **V07 게임 + V04 LIGHT**의 재현 자료입니다. 학교 서버 전용 경로를 직접 따라 하기보다 [공개 복원·실행 안내](../docs/reproduce.md)를 기준으로 실행합니다. [V10은 별도 게임 브랜치](https://github.com/HCG0313/LLMfinal-public/tree/game/v10-epoch1/LLMfinal)입니다.

| 위치 | 내용 |
| --- | --- |
| [게임 실행 파일](Step19_게임_실행/) | 웹·API, 사건과 재무 데이터, 시장 입력, 검색 근거 및 모델 핀 |
| [모델 비교 평가](모델_평가/) | 동일 입력에서 얻은 저장 답변, 채점 자료와 비교 코드 |
| [SHA256.json](SHA256.json) | 제출 게임·평가 파일의 검증 목록 |

실행 패키지의 [원본 기록](Step19_게임_실행/ORIGINAL_MANIFEST.json)과 [현재 실행 매니페스트](Step19_게임_실행/MANIFEST.json)는 구분합니다. 저장 답변의 재채점은 `python -X utf8 -B verify_submission.py`로 확인하며 실제 멘토 답변을 새로 생성하는 단계와는 별개입니다.
