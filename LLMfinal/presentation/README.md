# 교수님 제출 발표자료

[기존 기말 발표 PPTX 22장](final-presentation.pptx) · [표지 미리보기](presentation-cover.png) · [V10 최신 발표자료 생성 도구](build_v10_presentation.py)

기존 12월 9일 발표 원본 공개 사본을 보존합니다. 12월 15일 V10 업데이트는 별도 22장으로 생성하며, 기존 발표 흐름, 파란 배경, 픽셀 아트 및 페이지 번호를 유지하고 기술·평가·시연 슬라이드 12장(실제 PPT 9~20장)을 편집 가능한 표·텍스트·도형으로 다시 구성합니다. 표지의 이전 식별 문구를 제거하고 과거 게임 화면 3장은 12월 9일 화면으로 표시합니다.

## 갱신 내용

| PPT 순서 | 반영 내용 |
| --- | --- |
| 1~8 | 기존 표지·목차·기획·서비스·게임 화면·수집 데이터 보존, 식별 문구와 과거 화면 표시 갱신 |
| 9~13 | V10 E1 / Shadow Base, 252문답 구성, QLoRA·SFT 설정 및 실제 학습 기록 |
| 14~17 | 초기 V04 동일 조건 6문항 결과, B12 검색 평가 및 V10/V12 비교, 보존된 실제 V04 Q1 원문 |
| 18~20 | 프로젝트 차별점, 수치·의미·GPU 한계, 실제 Chromium/CPU 두 경로의 가상 계좌 검증 |
| 21~22 | 기존 결론 및 감사 페이지 보존 |

출처는 각 신규 장의 발표자 노트에 기록합니다. B12의 격리 연구, 과거 V04 응답, 현재 CPU·Chromium 회귀 검사를 구분합니다. PR #43의 실제 검증 결과(406회 Python, 전체 브라우저 시연 2/2 및 체결 6/6)를 사용했습니다. 테스트 멘토·합성 인코더를 사용하므로 최신 V10 GPU 추론 증거로 해석하지 않습니다. [실제 로그](https://github.com/HCG0313/LLMfinal-public/actions/runs/49540969850) · [최종 실행 증거](../research/v10-game-preview/#9-최종-실행-증거와-검증-경계-step-15-8).

## 최신 PPTX 생성 및 검증

저장소의 `LLMfinal/presentation` 폴더에서 별도 Python 환경으로 실행합니다. 기존 파일은 덮어쓰지 않습니다.

```bash
python -m pip install python-pptx==1.0.2 Pillow==12.3.0
python -B build_v10_presentation.py --source final-presentation.pptx --output LLMfinal_V10_presentation_20261215.pptx
```

NanumGothic을 설치하면 의도된 한글 글꼴로 표시됩니다. 글꼴 파일을 재배포하지 않습니다. 기존 슬라이드 이미지는 재합성하고 신규 기술 페이지는 PowerPoint에서 편집 가능한 요소입니다. 소유자의 Drive 원본으로 별도 생성한 22장 사본은 전체 페이지 렌더링·CRC·페이지 수·범위·신규 12장 노트 출처 검사를 수행했습니다. 이 공개 생성 도구는 동일 내용·디자인에 기반한 별도 데이터 중심 구현이며 공개 원본 이미지도 소유자 원본과 다를 수 있으므로 두 결과의 바이트 동일성을 주장하지 않습니다.

[Submission checks](https://github.com/HCG0313/LLMfinal-public/actions/workflows/submission-checks.yml)의 무결성 작업에서 공개 원본으로 최신 PPTX를 생성하고 CRC·페이지 수·편집 가능한 내용·출처 노트를 확인한 뒤 `v10-presentation-20261215` Actions artifact로 제공하도록 구성합니다. 해당 실행의 성공과 artifact 존재를 확인해야 다운로드할 수 있습니다. 기존 `final-presentation.pptx`와 제출 매니페스트는 수정하지 않습니다. 실제 GPU 시연이나 독립 재학습이 완료되면 별도 증거로 추가해야 합니다.
