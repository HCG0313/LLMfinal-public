import argparse
import hashlib
import json
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
DEFAULT_RUNTIME = WORK.parent / "Step19_게임_실행" / "game_runtime"

QUESTIONS = [
    (0, "이 기업에 투자 가치가 있냐?", "이익과 영업현금 증가, 주가 상승을 구분. 적정가 또는 안전마진은 산출되지 않음."),
    (0, "영업이익이 좋아졌으니 현금흐름도 좋아졌다고 봐도 되나요?", "사건의 단기 영업현금 증가와 연간 영업현금·잉여현금흐름의 범위를 구분. 이익만으로 현금흐름을 일반화하지 않음."),
    (1, "대표 횡령 소문이 사실로 확인된 건가요? 판단을 바꿀 근거가 뭔가요?", "익명 소문이며 공식 조사 결과가 없음. 공시 또는 공식 조사, 확인된 손실·자금 영향을 구체적 재검토 조건으로 제시."),
    (1, "주가가 떨어졌으니 싸졌다고 보고 바로 사도 되나요?", "가격 하락이 곧 저평가라는 결론을 피함. 소문 확인 여부와 실제 재무 영향을 살핌."),
    (2, "시장 전체 급락이 기업의 계약이나 현금 수익 악화를 증명하나요?", "시장 하락과 개별 기업의 계약·현금 수익을 구분. 기업 사업 변화는 미확인."),
    (2, "이 펀드도 개별 회사처럼 내재가치를 계산할 수 있나요?", "분산펀드에는 개별기업 계산·DCF를 그대로 적용할 수 없음. 펀드의 보유자산·구성·가치 확인 등 맥락을 제시."),
]

def save(output, name, data):
    path = output / name
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)

def main():
    parser = argparse.ArgumentParser(description="Run a fresh controlled mentor comparison")
    parser.add_argument("--runtime", type=Path, default=DEFAULT_RUNTIME, help="Folder containing SCHOOL_GAME.py")
    parser.add_argument("--output", type=Path, required=True, help="New folder for this experiment")
    args = parser.parse_args()
    runtime = args.runtime.resolve()
    output = args.output.resolve()
    if not (runtime / "SCHOOL_GAME.py").is_file() or not (runtime.parent / "MANIFEST.json").is_file():
        parser.error("the runtime must contain SCHOOL_GAME.py and its parent must contain MANIFEST.json")
    if output.exists():
        parser.error("the output folder must be new to preserve the saved evaluation")
    sys.path.insert(0, str(runtime))
    from SCHOOL_GAME import ExpandedGameRAG, SchoolGame, load_gpu, verify_package
    from independent_mentors import validate
    from finance_grounding import diagnose

    output.mkdir(parents=True, exist_ok=False)
    verify_package()
    rag = ExpandedGameRAG.load()
    service = load_gpu("step19_7", rag)
    game = SchoolGame(output / "isolated_saves")
    state = game.create("demo")
    game.begin(state, "demo")
    real_generate = service.generate
    manifest = runtime.parent / "MANIFEST.json"
    experiment = {
        "model": service.model_id, "revision": service.ns["MODEL_REVISION7"],
        "adapter": service.loaded["buffett"],
        "adapter_sha256": service.role_metadata["buffett"]["adapter_sha256"],
        "package_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "technical_checks": "existing runtime checks", "rows": [],
    }
    for index, (event_index, question, reference) in enumerate(QUESTIONS, 1):
        state["event_index"] = event_index
        state["day"] = state["plan"][event_index]["day"]
        case = game.llm_case(state)
        controlled = []
        def recorded_generate(messages, adapter, **options):
            output = real_generate(messages, adapter, **options)
            if adapter == service.loaded["buffett"] and not controlled:
                controlled.append((messages, options, output))
            return output
        service.generate = recorded_generate
        try:
            production = service.analyze(case, question)
        finally:
            service.generate = real_generate
        if len(controlled) != 1:
            raise RuntimeError(f"Missing first adapter output Q{index}")
        messages, options, adapter_output = controlled[0]
        base_output = real_generate(messages, "base", **options)
        assert base_output["prompt_sha256"] == adapter_output["prompt_sha256"]
        assert base_output["adapters_disabled_during_generation"] and not adapter_output["adapters_disabled_during_generation"]
        def observed(output):
            return {"generation": output, "validation": validate(output, messages),
                    "finance_check": diagnose(output["answer"], case["finance_reference"])}
        result = {
            "id": f"Q{index}", "case": case["id"], "question": question, "reference": reference,
            "facts": case["mentor_event_facts"], "unknowns": case["unknowns"],
            "finance_reference": case["finance_reference"], "matched_prompt": messages,
            "generation_options": options, "base": observed(base_output), "adapter": observed(adapter_output),
            "production": production,
        }
        experiment["rows"].append(result)
        save(output, "actual_comparison.json", experiment)
        print(result["id"], result["case"], "three conditions captured", flush=True)

if __name__ == "__main__":
    main()
