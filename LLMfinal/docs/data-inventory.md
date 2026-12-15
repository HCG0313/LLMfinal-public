# 제출 데이터와 사용 단계

채점용 실행 데이터, 멘토 학습 입력, 저장 평가, 후속 연구 자료를 구분했습니다. 아래 경로는 모두 `main/LLMfinal` 안에 있습니다.

| 단계 | 실제 포함 데이터 | 사용처와 확인 방법 |
| --- | --- | --- |
| 게임 사건 | [사건 카탈로그 64개](../package/Step19_게임_실행/game_runtime/shareholder_v5/case_catalog.json) · [로비·시나리오·참고 노트](../package/Step19_게임_실행/game_runtime/web/game-data.json) | 앱이 카탈로그를 읽습니다. CPU 시연은 SH17·SH01·SH41 세 사건을 사용합니다. |
| 시장 입력 | [88개 시장 날짜, 가상 종목 9개, 지수 4개와 뉴스 자료](../package/Step19_게임_실행/transfer_review_20261126/snapshot/project/data/market/) | 시세와 뉴스 해시를 확인한 뒤 기준일까지 확인 가능한 정보로 화면과 계좌 계산을 구성합니다. 가상 종목 가격은 데이터에 명시된 비교종목 시세에 비례하도록 조정됩니다. |
| 가상 재무제표 | [LUMI·MORW, 기업별 3개 연도](../package/Step19_게임_실행/game_runtime/fictional_financials.json) | 해당 사건의 날짜에 이미 공개된 가상 수치만 모델 맥락과 재무 화면에 넣습니다. 실제 기업 공시를 자유롭게 업로드하는 데이터 경로는 아닙니다. |
| V07 검색 근거 | [기본 카드 6개](../package/Step19_게임_실행/game_runtime/rag_runtime/DOCS.json) · [확장 카드 32개](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_DOCS.json) · [출처 점검](../package/Step19_게임_실행/game_runtime/rag_runtime/EXPANDED_SOURCE_AUDIT.json) | 질문 주제 또는 사건에 맞는 자료를 검색한 뒤 범위와 시점을 확인합니다. 검색 자료는 참고 근거이며, 게임 기업의 확인 사실이나 정답과는 다릅니다. |
| V10 학습과 가중치 | [문답 252개·학습 코드·V10 Epoch 1](../training/v10-epoch1/) | 현재 게임의 가치 중심 멘토에 사용합니다. 제출 검사 도구가 학습 자료와 실행 가중치의 해시를 검사합니다. |
| V04 학습 이력 | [기존 문답 48개](../training/TRAIN.json) · [입력 ZIP과 선행 체크포인트](../training/inputs/) | 과거 비교 및 복원 자료입니다. 현재 게임에서 로드하지 않습니다. |
| V04 평가 | [비교 코드와 응답·채점표](../package/모델_평가/) | 저장된 6문항 점수의 재계산과 CUDA로 답변을 새로 생성하는 절차는 별개입니다. |
| B12/V10 연구 | [코드·252개 문답·체크포인트 5개·격리 API 응답 8개](../research/2026-12-14/B12/) | 공개 ZIP의 993개 파일을 검사·추출할 수 있습니다. 그 자체로 최신 모델의 공개 게임 배포나 GPU 재실행을 의미하지 않습니다. |
| 발표 | [최종 발표 PPTX 22장](../presentation/final-presentation.pptx) | 공개 제출용 사본입니다. |

Qwen3-4B·E5·BGE 가중치 전체는 GitHub에 올리지 않았습니다. [게임 복원 절차](reproduce.md#3-실제-v07-게임-실행)에서 공개 모델 리비전과 SHA-256을 고정해 내려받으며, 기존 비공개 Drive에 로그인할 필요는 없습니다.
