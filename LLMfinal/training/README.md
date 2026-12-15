# 현재 V10 모델과 이전 학습 원본

**현재 게임은 [V10 Epoch 1](v10-epoch1/)을 사용합니다.** 실제 학습 문답 252개, 학습 코드와 LoRA 가중치는 [공개 B12 ZIP](../research/2026-12-14/B12/B12_public_evidence.zip)에 들어 있습니다. 저장된 모델을 불러오는 데 재학습은 필요하지 않습니다.

## V04 비교 보존 자료

아래 V04 파일은 과거 실험의 비교와 복원용이며, 현재 기본 실행에 사용하지 않습니다.

- [TRAIN.json](TRAIN.json): 실제 학습 문답 48개. [분류와 제외 규칙](DATA_SUMMARY.json)
- [학습 코드](RUN_TRAIN.py)와 [학습 입력 및 선행 체크포인트](inputs/).
- [V04 실행 어댑터 ZIP](BUFFETT_V5_STEP19_7_V04_LIGHT_20261208_223653_897276.zip) · [학습 결과](RESULT.json).
- [V10 학습·결과와 공개 ZIP](../research/2026-12-14/B12/)은 별도이며, V04 문답과 합산하지 않습니다.

## 원천 자료와 학습 문답

수집 자료와 실제 학습 입력을 구분하는 개발 과정입니다. 수집·중복 제거 집계는 당시 파일 단위 기록이고, 아래 두 학습 데이터셋은 각각의 준비 기록에서 확인한 문답 단위 집계입니다. 전체 553개 파일이 모두 학습에 사용되었다는 의미가 아닙니다.

```mermaid
flowchart TD
    source["주주서한 등 원천 자료와 자체 작성 교육용 상황"]
    collect["과거 수집 기록: 원천 파일 700개"]
    dedup["동일 바이트 147개 제외: 553개"]
    review["선별 후보, 사용 범위 및 학습 입력 구분"]
    oldset["V04: 게임 맥락 12 + 조건 변경 12 + 재사용 24"]
    newset["V10: V09 재학습 111 + 금융 지식 55 + 역사 판단 50 + 교정 36"]
    data04[("TRAIN.json · 48문답")]
    data10[("V10_TRAIN_ROWS.json · 252문답")]
    held["검수용 후보 및 제외 자료: 학습 입력과 별도"]

    source --> collect --> dedup --> review
    review -.-> oldset --> data04
    review -.-> newset --> data10
    review -.-> held
```

점선은 자료 선정과 학습 구성의 관계를 나타냅니다. 원천 파일 553개에서 각 문답까지의 전체 일대일 계보가 검증됐다는 의미는 아닙니다. V10의 252개 문답은 공개 B12 ZIP에 포함되고, V04의 참고 근거는 수동 선택한 노트입니다. [실제 데이터 사전](../docs/data-inventory.md) · [수집 중복 기록 #1](https://github.com/HCG0313/LLMfinal-public/issues/1) · [V04 구성 기록](DATA_SUMMARY.json) · [V10 학습 자료](v10-epoch1/).

## V04 LIGHT 학습 코드

V04는 [RUN_TRAIN.py](RUN_TRAIN.py) 및 [SELECTIVE_LOSS.py](SELECTIVE_LOSS.py)의 실제 구현을 기준으로 설명합니다. 전체 Qwen3-4B 가중치를 업데이트하지 않고, 선행 V03 어댑터에서 상위 12개 레이어의 LoRA만 학습했습니다.

```mermaid
flowchart TD
    data["48문답: system / question / answer"]
    template["채팅 템플릿 적용, 토큰화 및 길이 검사"]
    labels["입력과 패딩 -100 마스킹, 답변과 EOS만 학습"]
    base["Qwen3-4B NF4 이중 양자화, FP16 연산"]
    parent["선행 V03 LIGHT 어댑터"]
    layers["상위 12개 레이어 LoRA만 학습 가능"]
    parity{"Selective Loss 일치 및 메모리 사전검사 통과?"}
    optimize["SFT 1 epoch, AdamW, 12회 업데이트"]
    saved[("V04 어댑터 및 RESULT.json")]
    stop["학습 중단"]

    data --> template --> labels --> parity
    base --> layers
    parent --> layers --> parity
    parity -->|통과| optimize --> saved
    parity -->|실패| stop
```

| 항목 | V04 실제 기록 |
| --- | --- |
| 학습 대상 | 48개 LoRA 텐서, 983,040개 학습 파라미터, 레이어 24~35 |
| 변경·보존 | 학습 텐서 48개 변경, 동결 어댑터 텐서 96개 불변 |
| 토큰 | 전체 54,966개, Assistant 6,423개, 최대 3,991개 |
| 학습 설정 | microbatch 1, gradient accumulation 4, 1 epoch, LR 1e-5, seed 42 |
| Loss | shifted logits에서 정답 위치만 계산. 실제 코드의 full/selective parity 검사 통과 |

[실제 학습 결과](RESULT.json)는 학습 완료와 위 수치를 기록합니다. 학습 문답 재호출 및 Loss는 일반화 평가가 아닙니다. 별도 [V04 비교 평가](../package/모델_평가/)에서는 Base 16/18, V04 10/18이었습니다. 현재 V10의 학습 설정과 동일시하지 않습니다.

## 모델 버전 계보

```mermaid
flowchart TD
    base["Qwen3-4B Base"]
    v5["기존 가치 중심 V5 및 선행 어댑터 계보"]
    v04["V04 LIGHT · 48문답"]
    v09["V09 · 111문답, 1 epoch"]
    v10["V10 · 252문답, 2 epoch"]
    v11["V11 · Base 신규 LoRA, 동일 252문답과 학습 순서"]
    e1["V10 Epoch 1"]
    e2["V10 Epoch 2"]
    v12["V12 Epoch 1 · 324문답, 81회 업데이트"]
    current["현재 기본 가치 중심 멘토"]
    shadow["현재 그림자 멘토 · Base"]
    archived["과거 비교용 보존"]
    compare["비교 연구 후보 · 기본 게임 미적용"]

    base --> v5 --> v04 --> v09 --> v10
    base --> v11 --> compare
    v10 --> e1
    v10 --> e2 --> compare
    e1 --> v12 --> compare
    v04 --> archived
    e1 --> current
    base --> shadow
```

화살표는 어댑터 계보와 체크포인트 선택을 단순화한 것입니다. V5와 V04 사이의 모든 선행 체크포인트를 열거하지는 않습니다. V11은 V09 계승이 아니라 Base에서 신규 LoRA를 학습한 대조 실험입니다. 현재 그림자 멘토는 학습 어댑터를 사용하지 않습니다.

[B12 학습 비교 및 결과](../research/2026-12-14/B12/B12_FINAL_RESULTS_20261214.md) · [B13 V12 비교](../research/2026-12-15/B13.md) · [V10 학습과 모델 선정 과정](v10-epoch1/#v10-학습-과정).
