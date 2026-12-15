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


def check_mentors(result):
    require(result.get("actual_llm_generations", 0) >= 2, "Two actual local generations required")
    require(result.get("opposition", {}).get("passed") is True, "Technical gate did not pass")
    require(not result.get("shadow_uses_generated_buffett_view"), "Shadow must generate independently")
    expected = {"buffett": (MODEL, ROLE_HASH), "shadow": ("base", None)}
    checked = {}
    for role, (name, pin) in expected.items():
        row = result["mentors"][role]
        require(row["adapter"] == name and row.get("adapter_sha256") == pin, f"Wrong model for {role}")
        require(row["generation"]["actual_local_llm_generation"] is True and
                row["validation"]["technical_checks_passed"] is True, f"Generation did not pass for {role}")
        output = row["raw_answer"].strip()
        require(bool(output), f"Empty answer: {role}")
        checked[role] = {"adapter": name, "adapter_sha256": pin,
                         "answer_sha256": hashlib.sha256(output.encode()).hexdigest()}
    return checked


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
        require(state["account"] == initial, "Generating opinions must not move the account")
        first = call("duel/ack", {**ids, "role": "buffett"})
        require(first["seen"] == ["buffett"], "First acknowledgement missing")
        call("duel/choose", trade, expected=400)
        before = call("duel/ack", {**ids, "role": "shadow"})
        state = call("duel/choose", trade)
        result = check_trade(before, state, choice)
        require(call("duel/choose", trade) == state, "Duplicate request changed the account")
        report.append({"case": eid, "outputs": mentors, "trade": result})
        print(f"PASS {eid}: two real mentors, two acknowledgements, one simulated trade", flush=True)
        if index < len(choices) - 1:
            state = call("duel/advance", {"session_id": sid, "revision": state["revision"]})
    if len(choices) == len(CASES):
        require(state["phase"] == "complete", "Three-case demo did not complete")
    return {"status": "PASS", "mode": "simulated_account", "cases": report, "phase": state["phase"],
            "semantic_accuracy_verified": False, "production_approved": False}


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
