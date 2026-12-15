"""Drive only the loopback V10 demo API; refuse fixtures, other models and real trading."""

import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
from http.cookiejar import CookieJar
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4


ORIGIN = "http://127.0.0.1:8768"
MODEL = "buffett_v10_financial_epoch1"
MODEL_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"
ROLE_HASH = "c7ccc4a72ee84156c4f425f2a22c0ee1360c7f917bba8919eed09d6b4519fb0e"
CASES = ("SH17", "SH01", "SH41")


def require(value, message):
    if not value:
        raise RuntimeError(message)


def api_client():
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    with opener.open(ORIGIN + "/?demo=1", timeout=20):
        pass

    def call(path, payload=None, expected=200):
        data = None if payload is None else json.dumps(payload).encode()
        req = Request(ORIGIN + "/api/" + path, data, {"Content-Type": "application/json", "Origin": ORIGIN})
        try:
            response = opener.open(req, timeout=20)
        except HTTPError as exc:
            response = exc
        with response:
            body = json.load(response)
            require(response.status == expected, f"{path}: HTTP {response.status}: {body.get('error', '')}")
        return body

    return call


def wait_for(read, state, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        obj = read()
        if state(obj):
            return obj
        time.sleep(1)
    raise RuntimeError("Timed out waiting for model or mentor job")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def check_mentors(result):
    require(result.get("actual_llm_generations", 0) >= 2, "Two actual local generations required")
    require(result.get("opposition", {}).get("passed") is True, "Technical gate did not pass")
    require(result.get("shadow_uses_generated_buffett_view") is False, "Shadow must generate independently")
    expected = {"buffett": (MODEL, ROLE_HASH), "shadow": ("base", None)}
    checked = {}
    for role, (name, pin) in expected.items():
        row = result["mentors"][role]
        require(row["adapter"] == name and row.get("adapter_sha256") == pin, f"Wrong model for {role}")
        require(row["generation"]["actual_local_llm_generation"] is True and
                row["validation"]["technical_checks_passed"] is True, f"Generation did not pass for {role}")
        generation = row["generation"]
        require(row.get("role") == role and row.get("assigned_choice") is None and
                generation.get("independent_generation") is True and
                generation.get("adapters_disabled_during_generation") is (role == "shadow") and
                generation.get("generation_limit_reached") is False and
                generation.get("stopped_by_eos") is True and generation.get("brief_answer") is False and
                generation.get("opposing_prefix_constrained") is False and
                generation.get("debate_choice_assigned_by_game") is None,
                f"Role or generation contract mismatch: {role}")
        output = row["raw_answer"]
        require(isinstance(output, str) and bool(output.strip()), f"Empty answer: {role}")
        attempts = row["generation_attempts"]
        require(1 <= len(attempts) <= 2 and attempts[-1]["raw_answer"] == output and
                attempts[-1]["generation"] == generation and attempts[-1]["validation"] == row["validation"],
                f"Final attempt mismatch: {role}")
        checked[role] = {"adapter": name, "adapter_sha256": pin,
                         "answer_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
                         "prompt_token_sha256": generation["prompt_sha256"],
                         "input_tokens": generation["input_tokens"],
                         "generated_tokens": generation["generated_tokens"],
                         "attempts": len(attempts)}
    require(result.get("model_id") == "Qwen/Qwen3-4B" and result.get("model_revision") == MODEL_REVISION and
            result.get("opposition_contract_version") == 3 and result.get("runtime_errors") == {} and
            result.get("prewritten_answer_substitution") is False and
            result.get("shadow_input_buffett_view") is None, "Runtime identity or independent generation mismatch")
    require(type(result["actual_llm_generations"]) is int and
            result["actual_llm_generations"] == sum(x["attempts"] for x in checked.values()),
            "Generation count does not match attempts")
    return checked


def check_evidence(result, event, finance):
    """Verify the delivered no-question evidence against API snapshots and recorded messages.
    This checks consistency of reported data, not semantic accuracy or independent provenance.
    """
    require(result["case_id"] == event["id"], "Case identity mismatch")
    market = result["market_analysis"]
    ref = result["finance_reference"]
    scope = (event["symbol"], finance["as_of"])
    require((market["symbol"], market["as_of"]) == scope and
            (ref["symbol"], ref["as_of"]) == scope and ref["status"] == finance["status"],
            "Financial scope mismatch")
    sections = ("financial_statements", "financial_trends", "valuation_analysis")
    require(result["financial_calculations"] == {k: v for k, v in finance.items() if k not in sections} and
            all(result[k] == finance[k] for k in sections), "Finance API snapshot mismatch")
    require(ref["actual_intrinsic_value"] is None and ref["actual_margin_pct"] is None and
            ref["semantic_correctness_verified"] is False, "Unverified valuation or semantic claim")
    report, audit = result["hybrid_rag"], result["rag_delivery_audit"]
    notes = report["notes"]
    ids = [n["id"] for n in notes]
    require(report["status"] in ("matched", "no_match", "blocked") and
            (report["status"] == "matched") == bool(notes) and len(ids) == len(set(ids)) and
            all(n["eligible_from"] <= scope[1] for n in notes), "RAG selection scope mismatch")
    require(report["as_of"] == audit["as_of"] == scope[1] and
            report["status"] == audit["status"] and audit["selected_note_ids"] == ids and
            audit["selected_notes_sha256"] == digest(notes) and audit["report_sha256"] == digest(report) and
            audit["canonical_delivery_verified"] is True and audit["model_use_verified"] is False and
            audit["semantic_relevance_verified"] is False and result["rag_context_provided"] is bool(notes),
            "RAG delivery audit mismatch")
    expected_notes = [{"title": n["title"], "body": n["body"],
                       "source_year": n.get("source_year"), "lane": n.get("lane", "principle")} for n in notes]
    user_hashes = set()
    for role in ("buffett", "shadow"):
        row = result["mentors"][role]
        for attempt in row["generation_attempts"]:
            a = attempt["prompt_audit"]
            messages = a["messages"]
            require(len(messages) == 2 and [m["role"] for m in messages] == ["system", "user"] and
                    a["full_messages_sha256"] == digest(messages) and
                    a["user_message_sha256"] == digest(messages[1]) and
                    a["selected_notes_sha256"] == audit["selected_notes_sha256"] and
                    a["model_use_verified"] is False, "Prompt audit mismatch")
            user_hashes.add(a["user_message_sha256"])
            payload = json.loads(messages[1]["content"].splitlines()[0])
            require(payload["사용자 질문"] == "" and payload["참고 원칙(기업 사실 아님)"] == expected_notes and
                    payload["공개 재무 범위"] == result["statement_fact_provided"] and
                    payload.get("계산된 핵심 재무 추세") == result.get("trend_fact_provided") and
                    payload["가치평가 상태"] == result["valuation_fact_provided"] and
                    payload["시점별 차트 근거"] == result["market_fact_provided"],
                    "Prompt evidence differs from delivered snapshots")
    require(len(user_hashes) == 1, "Mentors did not receive the same event evidence")
    return {"finance_snapshot_sha256": digest(finance), "finance_reference_sha256": digest(ref),
            "as_of": scope[1], "symbol": scope[0], "rag_status": report["status"],
            "rag_note_ids": ids, "rag_report_sha256": audit["report_sha256"],
            "common_user_message_sha256": next(iter(user_hashes)),
            "semantic_accuracy_verified": False}


def check_trade(before, after, choice):
    old, new = (obj["account"] for obj in (before, after))
    trade = after["decisions"][-1]
    require(len(after["decisions"]) == len(before["decisions"]) + 1 and trade["choice"] == choice,
            "Exactly one selected trade must be committed")
    require(set(trade["mentor_acknowledgements"]) == {"buffett", "shadow"}, "Both acknowledgements required")
    order = before["event"]["choices"][choice]
    symbol, quantity, side = (trade[k] for k in ("symbol", "quantity", "side"))
    require((symbol, quantity, side) == (order["symbol"], order["quantity"], order["side"]),
            "Trade differs from the selected scenario order")
    sign = 1 if side == "buy" else -1
    prior_qty, after_qty = [next(p["qty"] for p in x["positions"] if p["symbol"] == symbol) for x in (old, new)]
    gross = (Decimal(trade["price"]) * quantity).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    cash_expected = Decimal(old["cash"]) - sign * gross - Decimal(trade["fee"])
    require(Decimal(new["cash"]) == cash_expected and after_qty - prior_qty == sign * quantity,
            "Cash and holdings do not reflect the trade")
    return {"side": side, "choice": choice, "quantity": quantity,
            "cash_before": old["cash"], "cash_after": new["cash"],
            "qty_before": prior_qty, "qty_after": after_qty}


def run(choices, wait_seconds):
    call = api_client()
    model = wait_for(lambda: call("model"), lambda x: x["status"] in {"ready", "error"}, wait_seconds)
    require(model["status"] == "ready", "Model failed to start: " + model.get("detail", ""))
    require(model["active_role_models"] == {"buffett": MODEL, "shadow": "base"}, "Refusing a different runtime")
    sid = call("duel/new", {"season_mode": "demo"})["id"]
    state = call("duel/begin", {"season_mode": "demo", "session_id": sid})
    report = []
    for index, choice in enumerate(choices):
        eid = state["event"]["id"]
        require(eid == CASES[index], "Demo case order differs")
        ids = {"session_id": sid, "event_id": eid}
        initial = state["account"]
        trade = {**ids, "choice": choice, "request_id": uuid4().hex}
        call("duel/choose", trade, expected=400)
        call("duel/mentors", {**ids, "request_id": uuid4().hex})
        state = wait_for(lambda: call("duel/session/" + sid),
                         lambda x: x["mentor_job"]["status"] in {"ready", "error"}, wait_seconds)
        job = state["mentor_job"]
        require(job["status"] == "ready", f"{eid}: {job.get('error')}")
        mentors = check_mentors(job["result"])
        finance = call("duel/financials/" + sid)
        evidence = check_evidence(job["result"], state["event"], finance)
        require(state["account"] == initial, "Generating opinions must not move the account")
        first = call("duel/ack", {**ids, "role": "buffett"})
        require(first["seen"] == ["buffett"], "First acknowledgement missing")
        call("duel/choose", trade, expected=400)
        before = call("duel/ack", {**ids, "role": "shadow"})
        state = call("duel/choose", trade)
        result = check_trade(before, state, choice)
        require(call("duel/choose", trade) == state, "Duplicate request changed the account")
        report.append({"case": eid, "outputs": mentors, "evidence": evidence, "trade": result})
        print(f"PASS {eid}: two real mentors, two acknowledgements, one simulated trade", flush=True)
        if index < len(choices) - 1:
            state = call("duel/advance", {"session_id": sid, "revision": state["revision"]})
    if len(choices) == len(CASES):
        require(state["phase"] == "complete", "Three-case demo did not complete")
    return {"status": "PASS", "mode": "simulated_account", "cases": report, "phase": state["phase"],
            "semantic_accuracy_verified": False, "independent_execution_provenance_verified": False,
            "production_approved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--choices", required=True, help="one to three explicit A/B choices in a new demo")
    parser.add_argument("--output", required=True, type=Path, help="new verification report file")
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    if not 1 <= len(args.choices) <= 3 or set(args.choices) - {"A", "B"} or args.timeout < 1:
        parser.error("provide 1-3 A/B choices and positive timeout")
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("use a new output file in an existing folder")
    report = run(args.choices, args.timeout)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    main()
