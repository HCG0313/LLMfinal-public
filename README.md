# LLMfinal · 두 명의 멘토

**같은 투자 상황, 두 가지 관점, 마지막 선택은 사용자에게.**

가상 기업의 소식과 재무 정보를 바탕으로 두 AI 멘토의 판단 근거를 비교하는 투자 학습 게임입니다. 사용자가 직접 A/B를 선택하면 결과를 가상 계좌와 선택 일지에서 확인합니다. 실제 주문은 하지 않습니다.

홍찬기 · LLM 기말 프로젝트 | 데이터 구성, LoRA 추가학습·평가, 게임 API 연동 및 실행 검증

[교수님 제출 폴더](LLMfinal/) · [설치 및 실행](LLMfinal/docs/reproduce.md) · [기말 발표 PPT](LLMfinal/presentation/final-presentation.pptx) · [문제 해결 이력](LLMfinal/docs/development-log.md)

<a href="LLMfinal/presentation/final-presentation.pptx"><img src="LLMfinal/presentation/presentation-cover.png" width="560" alt="기말 발표 표지: 투자 판단 비교를 위한 LLM 기반 멘토링 시스템"></a>

12월 9일 발표 당시 공개본입니다. 발표 이후의 V10 개선은 [연구 문서](LLMfinal/research/)에서 확인할 수 있습니다.

## 게임의 흐름

```mermaid
flowchart LR
    event["가상 투자 사건"] --> context["기준일 재무 계산과 참고 근거 검색"]
    context --> value["가치 중심 멘토: V10 Epoch 1 LoRA"]
    context --> risk["그림자 멘토: Qwen3-4B 기본 모델"]
    value --> user["두 의견 확인 후 사용자 선택"]
    risk --> user
    user --> account["가상 거래와 계좌 반영"]
```

두 멘토는 결론을 강제로 달리하지 않습니다. 답변이 생성되어 기술 검사를 통과하고 사용자가 두 의견을 확인해야 선택할 수 있습니다. [상세 구조와 예외 처리](LLMfinal/docs/architecture.md)

## 확인된 결과

| 항목 | 결과 |
| --- | --- |
| [추가학습 효과](LLMfinal/research/2026-12-14/B12/) | 별도 문항에서 판단 라벨 일치가 V04 **8/16**에서 V10 **15/16**으로 증가. V10의 수치 답변 일치는 **2/7**로 남음 |
| [게임·가상 계좌](LLMfinal/research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8) | 합성 멘토를 사용한 Chromium 3사건 시연 **2/2**, 가상 거래 **6/6** 검증 |
| [실제 GPU 응답](LLMfinal/research/v10-game-preview/#10-이전-v10-커밋의-학교-gpu-기록) | 이전 V10 커밋에서 동일 사건의 멘토 응답 **2개** 생성. 최신 커밋의 실제 응답부터 거래까지는 미검증 |

기본 실행 모델은 **V10 Epoch 1**입니다. [V12](LLMfinal/research/2026-12-15/B13.md)는 비교 후보이며 게임에 적용하지 않았습니다. 검색 성능, 응답의 기술 검사, 투자 판단의 정확성은 서로 다른 평가입니다.

## 처음 실행하기

```bash
git clone --branch main https://github.com/HCG0313/LLMfinal-public.git LLMfinal-repo
cd LLMfinal-repo/LLMfinal
python -X utf8 -B verify_submission.py
```

첫 명령 묶음은 GPU 없이 제출 파일과 저장된 평가를 확인합니다. [CPU 게임 테스트](LLMfinal/docs/reproduce.md#2-cpu에서-게임과-api-재현)와 [CUDA 실제 응답 실행](LLMfinal/docs/reproduce.md#3-실제-v10-게임-실행)은 별도입니다. CUDA 실행에 학교 계정이나 비공개 Drive는 필요하지 않습니다.

[학습 데이터·가중치](LLMfinal/training/v10-epoch1/) · [전체 데이터 목록](LLMfinal/docs/data-inventory.md) · [자동 검증](https://github.com/HCG0313/LLMfinal-public/actions/workflows/submission-checks.yml) · [외부 자료 고지](LLMfinal/docs/THIRD_PARTY_NOTICES.txt)
