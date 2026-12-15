# LLMfinal · 과제 제출 자료

**투자 판단 비교를 위한 LLM 기반 멘토링 시스템** · 홍찬기

같은 가상 투자 사건을 가치 중심 멘토와 그림자 멘토가 독립적으로 분석합니다. 사용자는 두 의견을 확인하고 직접 선택하며, 선택 결과는 가상 계좌에 반영됩니다.

| 교수님 확인 항목 | 제출 자료 |
| --- | --- |
| 실행 코드 | [게임 웹·API·금융 계산·검색](package/) |
| 실행 데이터 | [가상 사건 64개, 시장 입력, 가상 재무제표, 검색 근거](docs/data-inventory.md) |
| 학습과 모델 | [V10 문답 252개·학습 코드·LoRA 가중치](training/v10-epoch1/) |
| 초기 참고 자료 | [참고 카드 19개 원문·출처](package/Step19_게임_실행/game_runtime/shareholder_v5/evidence_cards.json): 버크셔 해서웨이 주주서한 기반 해설 14개와 Investor.gov 기반 교육 해설 5개. V10 학습 문답 252개와 별도 집계입니다. |
| 평가와 답변 | [같은 질문의 V04·V10 답변 전문과 채점 기준](research/2026-12-14/B12/response-example.md) · [V10 전체 평가](research/2026-12-14/B12/) · [실행 증거](research/v10-game-preview/) · [과거 V04 비교](package/모델_평가/MODEL_EVALUATION.md) |
| 발표자료 | [기말 발표 PPTX 22장](presentation/final-presentation.pptx) · [발표 안내](presentation/) |
| 개발 이력과 출처 | [날짜별 문제 해결](docs/development-log.md) · [외부 구성요소와 자료 고지](docs/THIRD_PARTY_NOTICES.txt) |

## 재현

저장소 전체를 내려받은 뒤 `LLMfinal`에서 아래 명령을 실행합니다. Git을 쓸 수 없는 환경에서는 [공개 ZIP](https://github.com/HCG0313/LLMfinal-public/archive/refs/heads/main.zip)을 내려받아 압축을 풀어도 됩니다.

```bash
python -X utf8 -B verify_submission.py
```

| 단계 | 무엇을 확인하나 |
| --- | --- |
| **제출 파일** | 위 명령으로 게임·학습·가중치·PPT의 무결성과 저장된 비교 점수를 확인합니다. GPU나 모델 다운로드가 필요하지 않습니다. |
| **CPU** | [Windows/Linux 테스트](docs/reproduce.md#2-cpu에서-게임과-api-재현)로 게임, API, 가상 거래를 확인합니다. 멘토는 테스트 답변을 사용합니다. |
| **CUDA** | [복원과 실행](docs/reproduce.md#3-실제-v10-게임-실행)으로 실제 멘토 답변을 생성합니다. 기본 실행은 가치 중심 **V10 Epoch 1 LoRA**, 그림자 **Qwen3-4B Base**입니다. |
| **학습 기록** | [공개 학습 기록 검사](training/v10-epoch1/#통합-학습-재현-절차-step-14-10)로 데이터와 저장 이력을 대조합니다. 원본 독립 GPU 재학습과는 별개입니다. |

이전 V10 커밋에서 학교 GPU 실제 응답 2개가 생성됐습니다. **최신 커밋에서 실제 답변 생성부터 가상 계좌 반영까지 이어지는 새 GPU 검증은 미완료**입니다. [검증 범위](docs/reproduce.md#모델-버전과-검증-범위) · [공개 재현 이슈](https://github.com/HCG0313/LLMfinal-public/issues/14)

## 구현과 기술 선택

- **QLoRA 지도학습:** 기반 모델 전체를 다시 학습하지 않고, 가치 중심 멘토가 쓰는 LoRA 가중치만 학습했습니다.
- **검색과 계산 분리:** E5·BGE 검색으로 참고 근거를 찾고, 재무 수치는 별도 계산 코드에서 산출합니다. 답변의 정확성을 보증하지는 않습니다.
- **사용자 선택과 거래 분리:** AI는 의견을 제시하고, 사용자의 선택만 게임 엔진이 가상 거래로 처리합니다.

[게임·API 구조](docs/architecture.md) · [현재 모델과 이전 버전](research/) · [과거 V04 제출 보존본](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal)
