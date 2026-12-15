# 현재 게임 모델 · V10 Epoch 1

기본 실행 명령은 [V10 Epoch 1 게임 안내](../../research/v10-game-preview/README.md)에 있습니다. 그림자 멘토는 Qwen3-4B Base입니다. 패키지의 `Step19_게임_실행`은 원래 게임 엔진에서 유지하는 경로이며, 현재 로드할 어댑터 버전은 이 이름으로 결정하지 않습니다.

[B12 공개 자료](../../research/2026-12-14/B12/) 안에 기본 실행에 쓰는 V10 Epoch 1 체크포인트, 실제 V10 학습 문답 252개와 학습 코드가 들어 있습니다. 파일을 중복 보관하지 않기 위해 검증된 원본 ZIP에서 읽습니다. 제출 파일 확인 도구는 문답·학습 코드와 체크포인트 해시를 검사하며, 실행 복원 도구는 해당 어댑터만 골라 해시 확인 후 배치합니다.

[V04 보존 제출본](https://github.com/HCG0313/LLMfinal-public/tree/archive/v04-submission/LLMfinal)은 과거 평가 및 비교에 남겨두었습니다. V12는 비교 연구 후보이며 현재 게임에는 적용하지 않았습니다.

## V10 학습 과정

아래 구조도는 B12의 공개 연구 보고에 기록된 학습 경로입니다. V10 원본 학습 코드와 데이터는 공개 ZIP 내부에 있으며, 이번 문서 작업에서 ZIP을 추출하거나 학습을 실행하지 않았습니다. V04의 selective loss 구현이 V10에서도 동일하다고 가정하지 않습니다.

```mermaid
flowchart TD
    replay["V09 재학습 111"]
    finance["금융 전문지식 55"]
    history["역사적 가치투자 판단 50"]
    correction["신규 교정 36"]
    rows[("V10_TRAIN_ROWS.json · 252문답")]
    check["기존 평가 고유 문항 184개와 중복 대조"]
    tokenize["Assistant-only 학습 토큰, EOS 포함"]
    base["Qwen3-4B · NF4 이중 양자화, BF16"]
    v09["V09 어댑터 계승"]
    lora["LoRA 학습 · AdamW"]
    e1[("Epoch 1 체크포인트")]
    e2[("Epoch 2 체크포인트")]
    base11["Base 신규 LoRA · V11 대조 실험"]
    results11[("V11 Epoch 1 및 2")]

    replay --> rows
    finance --> rows
    history --> rows
    correction --> rows
    rows --> check --> tokenize --> lora
    base --> lora
    v09 --> lora
    lora --> e1 --> e2
    tokenize --> base11 --> results11
    base --> base11
```

| 항목 | B12 V10 기록 |
| --- | --- |
| 학습 문답 | 252개, 최대 길이 3,991토큰 |
| Assistant-only 토큰 | EOS 포함 21,853개/epoch, 전체 43,706개 |
| 학습 설정 | NF4 이중 양자화, BF16, AdamW, LR 2e-5, microbatch 1, accumulation 4 |
| 학습 파라미터 및 변경 텐서 | 2,949,120개, LoRA 텐서 144/144 변경 |
| 학습 완료 | 2 epoch, 총 126회 optimizer 업데이트, 두 체크포인트 보존 |
| 데이터 대조 | 알려진 평가 고유 문항 184개와 직접·고유사도 중복 0건(당시 기록). 전체 의미 누출 검증 미완료 |

V10과 V11은 동일한 252문답과 학습 순서를 사용했지만 초기 어댑터 계보가 다릅니다. 현재 선택된 V10 Epoch 1은 총 2 epoch 실험 중 첫 체크포인트입니다. [B12 학습 설정·Loss·결과](../../research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md) · [공개 ZIP 검증 코드](../../research/2026-12-14/B12/verify_public_b12.py).

## 모델 선택과 실행 연결

```mermaid
flowchart TD
    candidates["V04, V09, V10 E1/E2, V11 E1/E2 비교"]
    evaluation["B12 모델 자체 평가: RAG 및 계산기 미사용"]
    selection["V10 E1 잠정 선택: 판단 라벨, 대조쌍, EOS 및 신규 수치"]
    research["B13 V12 추가학습 비교"]
    keep["V10 E1 유지, V12는 연구 보존"]
    zip[("B12 공개 ZIP")]
    hash{"V10 설정 및 가중치 SHA-256 일치?"}
    restore["V10 전용 실행 폴더에 복원"]
    run["V07 게임 엔진 + V10 E1 / Shadow Base"]
    pending["새 CUDA에서 두 실제 응답 및 가상 거래 검증 필요"]
    reject["복원 실패 · 기존 파일 유지, 자동 V04 전환 금지"]

    candidates --> evaluation --> selection
    selection --> research --> keep
    keep --> zip --> hash
    hash -->|일치| restore --> run --> pending
    hash -->|불일치| reject
```

| 평가 항목 | V04 | V10 E1 | V10 E2 | V12 E1 |
| --- | ---: | ---: | ---: | ---: |
| 기존 판단 라벨 | 8/16 | 15/16 | 15/16 | 15/16 |
| 대조 상황 쌍 | 2/8 | 7/8 | 7/8 | 7/8 |
| EOS 종료 | 74/76 | 76/76 | 76/76 | 76/76 |
| B12 신규 수치 문자열 검출 | 2/7 | 2/7 | 1/7 | — |
| 실제 수치 일치 (V10·V12 확인) | — | 2/7 | — | 1/7 |

V10 E1과 V12의 신규 합성 상황 참고 판단 일치는 각각 5/16입니다. 문자열 검출과 실제 수치 일치는 동일한 의미 평가가 아니며, V10 전체 의미 점수와 독립 검수는 아직 완료되지 않았습니다. 선택은 잠정 연구 결과에 따른 현재 실행 설정이지 모델의 금융 정확성이나 배포 승인을 보증하지 않습니다.

[실제 V10 체크포인트 핀·검사 코드](../../package/Step19_게임_실행/game_runtime/v10_preview.py) · [현재 실행·검증 안내](../../docs/reproduce.md#모델-버전과-검증-범위) · [B13 비교 보고](../../../B13-RESEARCH-20261215.md).

## 학습 재현 범위

공개 ZIP에서 실제 학습 문답, 원본 학습 코드, 선행 V09 및 결과 V10 어댑터를 열고 해시를 검증할 수 있습니다. 저장된 V10 어댑터로 게임을 실행하는 데 재학습은 필요하지 않습니다.

원본 `RUN_V10_TRAINING.py`는 학교 서버의 `~/LLM` 경로 및 원래 검증 매니페스트를 사용합니다. 그 매니페스트에서 요구하는 `B11_5_3_RETENTION_REVIEW_20261214_191923_FmlSyB.zip`은 공개 ZIP의 구성원이 아닙니다. 따라서 공개본만으로 원본 학습 스크립트를 그대로 재실행할 수 있다고 보지 않습니다. 원본 검사를 끄거나 대체 데이터를 넣어 실행한 결과를 동일 실험으로 기록하지 않습니다.
