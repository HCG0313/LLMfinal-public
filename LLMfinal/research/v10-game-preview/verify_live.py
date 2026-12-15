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
CASE_DAYS = (3, 4, 8)
STARTING_EQUITY = Decimal("15000.00")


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


def amount(value, *, cents=False, nonnegative=False, positive=False):
    require(isinstance(value, (str, int, float)) and not isinstance(value, bool), "Invalid monetary type")
    try:
        result = Decimal(str(value))
        require(result.is_finite() and (not nonnegative or result >= 0) and
                (not positive or result > 0), "Invalid monetary value")
        require(not cents or result == money(result), "Non-cent account value")
    except ArithmeticError as exc:
        raise RuntimeError("Invalid monetary value") from exc
    return result


def money(value):
    return value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


def check_account(state, starting_equity):
    """Recompute all public account fields from quantities, bases and raw market closes."""
    account = state["account"]
    rows = account["positions"]
    positions = {row["symbol"]: row for row in rows}
    require(len(rows) == len(positions) and set(positions) == set(state["market"]),
            "Position inventory mismatch")
    values, bases, prices = {}, {}, {}
    for symbol, row in positions.items():
        qty = row["qty"]
        require(type(qty) is int and qty >= 0, "Invalid position quantity")
        basis = amount(row["basis"], cents=True, nonnegative=True)
        require(qty != 0 or basis == 0, "Zero holding has a remaining cost basis")
        price = amount(state["market"][symbol]["close"], positive=True)
        value = money(price * qty)
        require(amount(row["price"], cents=True) == money(price) and
                amount(row["value"], cents=True) == value and
                amount(row["unrealized_pnl"], cents=True) == value - basis,
                "Position valuation mismatch: " + symbol)
        require((row["average_cost"] is None if not qty else
                 amount(row["average_cost"], cents=True) == money(basis / qty)),
                "Average cost mismatch: " + symbol)
        values[symbol], bases[symbol], prices[symbol] = value, basis, price
    cash = amount(account["cash"], cents=True, nonnegative=True)
    realized = amount(account["realized_pnl"], cents=True)
    fees = amount(account["fees"], cents=True, nonnegative=True)
    market = sum(values.values(), Decimal(0))
    unrealized = market - sum(bases.values(), Decimal(0))
    equity = cash + market
    expected = {"market_value": market, "unrealized_pnl": unrealized, "equity": equity,
                "total_pnl": equity - starting_equity}
    require(all(amount(account[k], cents=True) == v for k, v in expected.items()) and
            realized + unrealized == equity - starting_equity, "Account reconciliation failed")
    require(fees == Decimal(len(state["decisions"])), "Cumulative fee mismatch")
    require(state["history"][-1]["day"] == state["day"] and
            state["history"][-1]["bars"] == state["market"], "Market snapshot mismatch")
    require(state["equity_history"][-1]["day"] == state["day"] and
            amount(state["equity_history"][-1]["equity"], cents=True) == equity,
            "Equity history mismatch")
    return positions, bases, prices


def check_trade(before, after, choice):
    old, new = (obj["account"] for obj in (before, after))
    require(choice in ("A", "B") and before["phase"] == "debate" and
            after["phase"] in ("outcome", "complete") and
            before["id"] == after["id"] and before["season_mode"] == after["season_mode"] and
            before["event_index"] == after["event_index"] and
            after["revision"] == before["revision"] + 1 and
            after["day"] == min(before["day"] + 1, before["end_day"]),
            "Trade state transition mismatch")
    require(len(after["decisions"]) == len(before["decisions"]) + 1 and
            after["decisions"][:-1] == before["decisions"], "Trade history was not appended exactly once")
    trade = after["decisions"][-1]
    require(trade["choice"] == choice and trade["event_id"] == before["event"]["id"] and
            trade["day"] == before["day"] and trade["valuation_day"] == after["day"] and
            trade["mentor_analysis_id"] == before["mentor_job"]["result"]["analysis_id"],
            "Trade identity mismatch")
    require(set(before["seen"]) == {"buffett", "shadow"} and
            sorted(trade["mentor_acknowledgements"]) == ["buffett", "shadow"],
            "Both acknowledgements required")
    order = before["event"]["choices"][choice]
    symbol, quantity, side = (trade[k] for k in ("symbol", "quantity", "side"))
    require(order["available"] is True and type(quantity) is int and quantity > 0 and
            side == ("buy" if choice == "A" else "sell") and
            (symbol, quantity, side) == (order["symbol"], order["quantity"], order["side"]),
            "Trade differs from the selected scenario order")
    starting_equity = Decimal("15000.00")
    prior, old_basis, old_prices = check_account(before, starting_equity)
    current, new_basis, new_prices = check_account(after, starting_equity)
    require(prior.keys() == current.keys(), "Trade changed position inventory")
    price = amount(trade["price"], positive=True)
    fee = amount(trade["fee"], cents=True)
    require(price == amount(order["price"], positive=True) == old_prices[symbol] and
            fee == Decimal("1.00"), "Trade price or fee mismatch")
    gross = money(price * quantity)
    sign = 1 if side == "buy" else -1
    prior_qty, after_qty = prior[symbol]["qty"], current[symbol]["qty"]
    removed = Decimal(0)
    if side == "sell":
        require(quantity <= prior_qty, "Sale exceeds holdings")
        removed = (old_basis[symbol] if quantity == prior_qty else
                   money(old_basis[symbol] * quantity / prior_qty))
    basis_expected = old_basis[symbol] + (gross + fee if side == "buy" else -removed)
    realized_delta = gross - fee - removed if side == "sell" else Decimal(0)
    cash_expected = amount(old["cash"]) - sign * gross - fee
    require(amount(new["cash"]) == cash_expected and after_qty - prior_qty == sign * quantity and
            new_basis[symbol] == basis_expected, "Cash, holdings or cost basis do not reflect the trade")
    require(all(current[k]["qty"] == prior[k]["qty"] and new_basis[k] == old_basis[k]
                for k in prior if k != symbol), "Untraded holding changed")
    require(amount(new["realized_pnl"]) == amount(old["realized_pnl"]) + realized_delta and
            amount(new["fees"]) == amount(old["fees"]) + fee, "Realized P&L or fee mismatch")
    require(amount(trade["equity_before"]) == amount(old["equity"]) and
            amount(trade["equity_after"]) == amount(new["equity"]), "Recorded equity mismatch")
    # The counterfactual uses the same next-day closes with the pre-trade holdings.
    without = amount(old["cash"]) + sum((money(new_prices[k] * prior[k]["qty"])
                                      for k in prior), Decimal(0))
    outcome = after["last_result"]
    require(outcome["decision_day"] == before["day"] and outcome["valuation_day"] == after["day"] and
            amount(outcome["no_trade_equity"]) == without and
            amount(outcome["account_change"]) == amount(new["equity"]) - amount(old["equity"]) and
            amount(outcome["choice_difference"]) == amount(new["equity"]) - without and
            amount(outcome["realized_pnl"]) == amount(new["realized_pnl"]) and
            amount(outcome["unrealized_pnl"]) == amount(new["unrealized_pnl"]),
            "Trade outcome or no-trade counterfactual mismatch")
    buys = sum(row["side"] == "buy" for row in after["decisions"])
    sells = sum(row["side"] == "sell" for row in after["decisions"])
    require(after["profile"]["buy_count"] == buys and after["profile"]["sell_count"] == sells,
            "Choice profile count mismatch")
    return {"side": side, "choice": choice, "symbol": symbol, "quantity": quantity,
            "price": str(price), "gross": str(gross), "fee": str(fee),
            "cash_before": old["cash"], "cash_after": new["cash"],
            "qty_before": prior_qty, "qty_after": after_qty,
            "basis_before": str(old_basis[symbol]), "basis_after": str(new_basis[symbol]),
            "realized_pnl_delta": str(realized_delta), "realized_pnl": new["realized_pnl"],
            "unrealized_pnl": new["unrealized_pnl"], "equity_before": old["equity"],
            "equity_after": new["equity"], "no_trade_equity": str(without),
            "choice_difference": outcome["choice_difference"], "decision_day": before["day"],
            "valuation_day": after["day"], "account_reconciled": True}


def check_advance(before, after, next_index):
    require(next_index in (1, 2) and before["phase"] == "outcome" and
            after["phase"] == "debate" and before["id"] == after["id"] and
            before["season_mode"] == after["season_mode"] == "demo" and
            before["event_index"] == next_index - 1 and after["event_index"] == next_index and
            after["event"]["id"] == CASES[next_index] and after["day"] == CASE_DAYS[next_index] and
            after["revision"] == before["revision"] + 1 and after["end_day"] == 9 and
            after["event_count"] == 3 and after["seen"] == [] and
            after["mentor_job"] == {"status": "not_requested"} and after["summary"] is None,
            "Next event or reset contract mismatch")
    prior, bases, _ = check_account(before, STARTING_EQUITY)
    current, new_bases, _ = check_account(after, STARTING_EQUITY)
    require(after["decisions"] == before["decisions"] and after["profile"] == before["profile"] and
            all(after["account"][k] == before["account"][k] for k in ("cash", "fees", "realized_pnl")) and
            bases == new_bases and all(current[k]["qty"] == prior[k]["qty"] for k in prior),
            "Advancing the market changed the trade ledger")
    for key in ("history", "equity_history"):
        require(after[key][:len(before[key])] == before[key], "Historical prefix changed: " + key)
    days = list(range(before["day"] + 1, after["day"] + 1))
    added = after["equity_history"][len(before["equity_history"]):]
    require([r["day"] for r in added] == days, "Skipped or repeated valuation day")
    bars = {r["day"]: r["bars"] for r in after["history"]}
    for row in added:
        expected = amount(before["account"]["cash"]) + sum(
            (money(amount(bars[row["day"]][k]["close"], positive=True) * prior[k]["qty"])
             for k in prior), Decimal(0))
        require(amount(row["equity"]) == expected, "Inter-event valuation mismatch")
    return {"event": CASES[next_index], "day": after["day"], "valuations_checked": len(added),
            "trade_ledger_unchanged": True, "mentor_state_reset": True}


def check_completion(initial, final, choices):
    require(len(choices) == 3 and set(choices) <= {"A", "B"} and
            initial["phase"] == "debate" and initial["event"]["id"] == CASES[0] and
            initial["day"] == CASE_DAYS[0] and initial["decisions"] == [] and
            initial["id"] == final["id"] and initial["season_mode"] == final["season_mode"] == "demo" and
            final["phase"] == "complete" and final["day"] == final["end_day"] == 9 and
            final["event_index"] == 2 and final["event_count"] == 3,
            "Demo completion contract mismatch")
    rows = final["decisions"]
    require(len(rows) == 3 and [r["event_id"] for r in rows] == list(CASES) and
            [r["choice"] for r in rows] == list(choices) and [r["day"] for r in rows] == list(CASE_DAYS) and
            [r["valuation_day"] for r in rows] == [d + 1 for d in CASE_DAYS] and
            len({r["request_id"] for r in rows}) == len({r["id"] for r in rows}) == 3 and
            all(sorted(r["mentor_acknowledgements"]) == ["buffett", "shadow"] for r in rows),
            "Final decision inventory mismatch")
    prior, _, _ = check_account(initial, STARTING_EQUITY)
    current, _, prices = check_account(final, STARTING_EQUITY)
    require(amount(initial["account"]["cash"]) == Decimal("5000.00") and
            {k: r["qty"] for k, r in prior.items() if r["qty"]} == {"LUMI": 80, "MORW": 60, "WIDE": 20},
            "Initial demo holdings mismatch")
    qty = {k: r["qty"] for k, r in prior.items()}
    for row in rows:
        qty[row["symbol"]] += row["quantity"] * (1 if row["choice"] == "A" else -1)
    require(qty == {k: r["qty"] for k, r in current.items()}, "Cumulative holding changes mismatch")
    old, new = initial["account"], final["account"]
    cash = amount(old["cash"])
    equity = amount(new["equity"])
    without = cash + sum((money(prices[k] * prior[k]["qty"]) for k in prior), Decimal(0))
    expected = {"initial_equity": STARTING_EQUITY, "final_equity": equity,
                "total_pnl": equity - STARTING_EQUITY, "initial_cash": cash,
                "final_cash": amount(new["cash"]), "cash_change": amount(new["cash"]) - cash,
                "no_trade_equity": without, "choice_effect": equity - without,
                "market_only_change": without - STARTING_EQUITY,
                "realized_pnl": amount(new["realized_pnl"]), "unrealized_pnl": amount(new["unrealized_pnl"]),
                "fees": Decimal("3.00")}
    summary = final["summary"]
    require(all(amount(summary[k], cents=True) == v for k, v in expected.items()) and
            amount(summary["total_return_pct"]) == Decimal(str(round(float((equity - STARTING_EQUITY) / STARTING_EQUITY * 100), 2))),
            "Final summary reconciliation failed")
    buys, sells = choices.count("A"), choices.count("B")
    label = "공격적 선택 우세" if buys > sells else "수비적 선택 우세"
    require(all(obj["buy_count"] == buys and obj["sell_count"] == sells and obj["label"] == label
                for obj in (summary, final["profile"])), "Final choice profile mismatch")
    changes = {r["symbol"]: r for r in summary["positions_changes"]}
    require(len(changes) == len(summary["positions_changes"]) and
            set(changes) == {k for k in prior if prior[k]["qty"] or current[k]["qty"]} and
            all((r["initial_qty"], r["final_qty"], r["quantity_change"], r["name"]) ==
                (prior[k]["qty"], current[k]["qty"], current[k]["qty"] - prior[k]["qty"], current[k]["name"])
                for k, r in changes.items()), "Final position summary mismatch")
    return {**{k: str(v) for k, v in expected.items()}, "buy_count": buys, "sell_count": sells,
            "label": label, "decision_count": 3, "final_day": 9, "summary_reconciled": True}


def run(choices, wait_seconds):
    call = api_client()
    model = wait_for(lambda: call("model"), lambda x: x["status"] in {"ready", "error"}, wait_seconds)
    require(model["status"] == "ready", "Model failed to start: " + model.get("detail", ""))
    require(model["active_role_models"] == {"buffett": MODEL, "shadow": "base"}, "Refusing a different runtime")
    sid = call("duel/new", {"season_mode": "demo"})["id"]
    state = call("duel/begin", {"season_mode": "demo", "session_id": sid})
    starting = state
    report, advances = [], []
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
            following = call("duel/advance", {"session_id": sid, "revision": state["revision"]})
            advances.append(check_advance(state, following, index + 1))
            state = following
    completion = None
    if len(choices) == len(CASES):
        completion = check_completion(starting, state, choices)
        call("duel/advance", {"session_id": sid, "revision": state["revision"]}, expected=409)
        require(call("duel/session/" + sid) == state, "Completed session changed after rejected advance")
    return {"status": "PASS", "mode": "simulated_account", "cases": report, "phase": state["phase"],
            "advances": advances, "completion": completion,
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
