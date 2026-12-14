# GitHub 제출 전 내부 작업 묶음

최신 V07 실행 코드·사건 데이터·저장된 검증 결과와 실제 멘토 평가 파일을 단계별로 정리했다. 계산기와 RAG 모듈은 참조 경로를 유지하기 위해 `Step19_게임_실행/game_runtime/` 내부에 둔다. Step15~18의 보관 원본은 각 단계 안내에서 찾을 수 있다.

`Step19_게임_실행/ORIGINAL_MANIFEST.json`은 수정 전 실행 ZIP의 해시다. 같은 폴더의 `MANIFEST.json`은 현재 실행 코드가 읽는 해시다. 전체 묶음의 해시는 루트 `SHA256.json`에 있다. 파일별 검사와 수정 내역은 별도 `GITHUB_REVIEW_20261210.zip`에 있다.

현재 실행 모드는 `Step19_게임_실행` 폴더에서 `python -X utf8 game_runtime/SCHOOL_GAME.py --model step19_7`이다. 기존 GPU 환경 또는 호환 자원이 필요하며 런타임에 `hashlib.file_digest`가 사용되므로 Python 3.11 이상 환경을 사용한다. `README_SCHOOL.txt`의 이전 모델 명령과 당시 상태는 개발 이력이다.

실제 확인한 환경은 Python 3.12.16, PyTorch 2.6.0+cu124, Transformers 4.53.3, PEFT 0.16.0, bitsandbytes 0.46.1, FastAPI 0.115.14, NumPy 2.5.5다. `MODEL_PINS.json`의 기반 모델과 V5 원본은 `~/LLM/step15-probe.iX9mF8xW/`, Step19.7 ZIP은 `~/LLM/outputs/`, 검색 모델은 `~/LLM/rag-model-cache/`에서 읽는다. 기존 해시와 일치하는 자원을 사용한다. GPU 실측은 별도 검토 ZIP의 `Gate1/검증_결과.json`에 있다.

기존 비교 점수 재현은 `모델_평가`에서 `python -X utf8 score_comparison.py report`로 실행한다. 새 모델 비교를 실행할 때에는 `python -X utf8 run_comparison.py --output 새_결과_폴더`로 별도 저장한다. 실행 코드 위치가 다르면 `--runtime`으로 `SCHOOL_GAME.py`가 있는 폴더를 지정한다.

이 ZIP은 내부 검토용이다. 실제 응답, 평가 메타데이터, 검색 자료와 시장 데이터가 들어 있으므로 공개 권한을 확인한 뒤 게시할 파일을 선별한다. 새 PC 실행에는 기반 모델, LoRA 가중치, 검색 모델 및 환경 설정이 필요하다.
