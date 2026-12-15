# 연구 자료와 게임 버전

| 항목 | 확인 위치 | 게임 적용 범위 |
| --- | --- | --- |
| V04 LIGHT | [V04 학습 파일](../training/) · [보존 브랜치](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal) | 과거 실행·비교 기준 |
| V10 Epoch 1 | [B12 공개 자료](2026-12-14/B12/) · [main V10 실행](v10-game-preview/README.md) | 현재 제출본의 기본 모델. 새 GPU에서 답변부터 거래까지의 검증은 미완료 |
| V12 Epoch 1 | [B13 연구 비교 요약](https://github.com/HCG0313/LLMfinal-public/blob/main/B13-RESEARCH-20261215.md) | 추가학습한 비교 후보. 기본 게임 가중치로 배포하지 않음 |

[12월 12일 실험 자료](2026-12-12/)는 이전 비교와 오류 이력입니다. 저장 답변 검증, 실제 GPU 답변 재생성, 사용자 선택의 가상 거래 실행은 서로 다른 검증입니다.

## 실행본과 연구 보존본의 구분

현재 게임은 [실행 패키지의 finance_runtime/](../package/Step19_게임_실행/game_runtime/finance_runtime/)를 사용합니다. [B7-4-3 연구 폴더](2026-12-12/STEP_B7_4_3_SCHOOL_SCOPE_REGRESSION/)에는 동일한 금융 계산 모듈 8개와 요구사항 JSON 1개가 별도 보존되어 있습니다. 2026-12-15 공개 main의 Git blob ID와 양쪽 매니페스트의 기록 해시를 대조했을 때 해당 9개 파일은 서로 일치했습니다. 게임은 자체 폴더의 계산 모듈을, 연구 브리지도 자체 폴더의 계산 모듈을 import하므로 역사적 실험 증거를 유지하기 위해 중복을 제거하지 않습니다.

기존 Gate2 문서 4개는 [당시 검토 기록](../docs/review-20261210/Gate2/)에 보존하고 [package 안내](../package/)에서 현재 실제 파일로 연결합니다.

## 12월 12일 연구 자료의 공개 범위

아래 표는 공개 파일 트리와 각 연구 매니페스트의 경로를 대조한 결과입니다. 매니페스트는 당시 실험 기록으로 유지합니다. 포함된 파일 수는 경로 존재 여부이며 전체 SHA-256 재검증이나 재실행 결과가 아닙니다.

| 연구 | 원본 목록 중 공개 경로 | 공개본에 없는 경로 |
| --- | ---: | --- |
| [B7-4-3](2026-12-12/STEP_B7_4_3_SCHOOL_SCOPE_REGRESSION/) | 25/26 | `SOURCE_PINS.json` |
| [B8-3-4-4](2026-12-12/STEP_B8_3_4_4_SCHOOL_EXTENDED_LINEAGE/) | 8/9 | `SOURCE_PINS.json` |
| [B9-4-3](2026-12-12/STEP_B9_4_3_SCHOOL_COMPACT_MENTOR/) | 9/12 | `SOURCE_PINS.json`, `V04_LIGHT_ADAPTER/adapter_config.json`, `V04_LIGHT_ADAPTER/adapter_model.safetensors` |

이 다섯 경로는 공개 연구 스냅샷의 누락이며, 현재 게임 실행 매니페스트의 누락과는 별개입니다. 원본 출처 핀과 어댑터를 확인하지 않고 대체 파일로 채우거나 원본 매니페스트를 수정하지 않습니다. 따라서 이 세 연구 폴더는 독립 재실행이 완료된 패키지로 표현하지 않습니다.
