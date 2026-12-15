"""Real Chromium + loopback FastAPI integration, using synthetic mentor/encoder fixtures.

Never loads model weights, runs GPU inference, or uses an operational save directory.
Do not use these test outputs as evidence of actual LLM generation.
"""
import json
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = next((ROOT / "package").glob("Step19_*")) / "game_runtime"
sys.path.insert(0, str(RUNTIME))
from SCHOOL_GAME import SchoolGame, create_app
from expanded_rag import ExpandedGameRAG
from independent_mentors import analyze_independent
from rag_connection import retrieve_for_case
from test_expanded_rag import MultiCE
from test_game_rag import E5Stub
from test_independent_mentors import Fake
from v10_preview import PINS, V10_ARM, V10_NAME, V10_PORT

ORIGIN = f"http://127.0.0.1:{V10_PORT}"
GUARD = runpy.run_path(str(Path(__file__).with_name("verify_live.py")))


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


class FixtureService(Fake):
    def __init__(self):
        super().__init__()
        self.model_id = "Qwen/Qwen3-4B"
        self.loaded = {"buffett": V10_NAME, "shadow": "base"}
        self.role_metadata = {"buffett": {"adapter_sha256": PINS["adapter_model.safetensors"]}, "shadow": {}}
        self.ns = dict(self.ns, MODEL_REVISION7=GUARD["MODEL_REVISION"],
                       SELECTED_ADAPTER_FINAL=V10_NAME, ALL_ADAPTER_STATES_FINAL={V10_NAME: {}})
        self.rag = ExpandedGameRAG(E5Stub(), MultiCE())
        self.shadow_started = threading.Event()
        self.release_shadow = threading.Event()

    def generate(self, messages, adapter, **kwargs):
        if adapter == "base":
            self.shadow_started.set()
            require(self.release_shadow.wait(30), "fixture shadow release timeout")
        return dict(super().generate(messages, adapter, **kwargs),
                    brief_answer=False, prompt_sha256="a"*64,
                    input_tokens=100, generated_tokens=20)

    def analyze(self, case, reason="", response_format="problem_opinion", on_progress=None):
        require(response_format == "problem_opinion" and not reason, "fixture scope")
        case, report = retrieve_for_case(self.rag, case)
        result = analyze_independent(self, case, reason, on_progress)
        result.update(hybrid_rag=report, rag_context_provided=bool(report["notes"]),
                      financial_calculations=case["financial_calculations"])
        return result


def exercise(page, service, choices):
    calls_before = len(service.calls)
    errors, asset_errors = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda response: asset_errors.append(response.url)
            if response.request.resource_type in ("script", "stylesheet") and response.status >= 400 else None)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(ORIGIN + "/")
               else route.abort())
    api = page.request
    post = lambda path, body, origin=ORIGIN: api.post(ORIGIN + "/api/duel/" + path,
                                                    data=body, headers={"Origin": origin})
    # A new browser context has no session cookie yet.
    require(post("new", {"season_mode": "demo"}).status == 401, "missing cookie accepted")
    page.goto(ORIGIN + "/?demo=1", wait_until="domcontentloaded")
    expect(page.locator("#enter")).to_have_text("3상황 시연 시작", timeout=20000)
    expect(page.locator("#llm-runtime")).to_contain_text("V10 Epoch 1")
    require(post("new", {"season_mode": "demo"}, "https://invalid.example").status == 403,
            "foreign Origin accepted")
    page.locator("#enter").click()
    dialog = page.locator("#event-dialog")
    expect(dialog).to_be_visible(timeout=20000)
    expect(dialog).to_have_attribute("data-event-id", "SH17")
    sid = page.evaluate("localStorage.getItem('investor-three-case-demo-v1')")
    require(isinstance(sid, str) and len(sid) == 32, "demo session was not stored")

    def snapshot():
        r = api.get(ORIGIN + "/api/duel/session/" + sid)
        require(r.ok, "session read failed")
        return r.json()

    starting = snapshot()
    cases, advances, requests = [], [], []
    for index, (eid, choice) in enumerate(zip(GUARD["CASES"], choices)):
        service.shadow_started.clear()
        service.release_shadow.clear()
        state = snapshot()
        require(state["event"]["id"] == eid and state["day"] == GUARD["CASE_DAYS"][index] and
                state["seen"] == [] and state["mentor_job"]["status"] == "not_requested", "event not reset")
        initial = state["account"]
        ids = {"session_id": sid, "event_id": eid}
        trade = dict(ids, choice=choice, request_id=uuid4().hex)
        ack = lambda role: dialog.locator('[data-ack="' + role + '"]')
        option = dialog.locator('input[name="choice"][value="' + choice + '"]')
        commit = dialog.locator("#commit")
        expect(ack("buffett")).to_be_disabled()
        expect(ack("shadow")).to_be_disabled()
        expect(option).to_be_disabled()
        expect(commit).to_be_disabled()
        require(post("choose", trade).status == 400, "trade accepted before generation")

        dialog.locator("[data-generate]").click()
        require(service.shadow_started.wait(15), "fixture did not reach shadow")
        expect(dialog.locator("[data-generate]")).to_be_disabled()
        expect(ack("buffett")).to_be_disabled()
        expect(ack("shadow")).to_be_disabled()
        expect(commit).to_be_disabled()
        running = snapshot()
        require(running["mentor_job"]["status"] == "running" and running["account"] == initial,
                "running job or account state mismatch")
        service.release_shadow.set()
        expect(ack("buffett")).to_be_enabled(timeout=20000)
        expect(ack("shadow")).to_be_enabled(timeout=20000)
        ready = snapshot()
        require(ready["mentor_job"]["status"] == "ready" and ready["account"] == initial,
                "ready job or account state mismatch")
        result = ready["mentor_job"]["result"]
        finance = api.get(ORIGIN + "/api/duel/financials/" + sid)
        require(finance.ok, "finance read failed")
        mentors = GUARD["check_mentors"](result)
        evidence = GUARD["check_evidence"](result, ready["event"], finance.json())
        for role, selector in (("buffett", ".stage-left"), ("shadow", ".stage-right")):
            expect(dialog.locator(selector + " .argument")).to_contain_text(result["mentors"][role]["raw_answer"])
        expect(dialog.get_by_text("검색 참고 자료 및 재무 입력", exact=True)).to_have_count(2)
        expect(option).to_be_disabled()
        ack("buffett").click()
        expect(ack("buffett")).to_have_text("의견 확인 완료")
        expect(option).to_be_disabled()
        require(snapshot()["seen"] == ["buffett"] and post("choose", trade).status == 400,
                "one acknowledgement did not preserve trade gate")
        ack("shadow").click()
        expect(option).to_be_enabled()
        expect(commit).to_be_disabled()
        require(set(snapshot()["seen"]) == {"buffett", "shadow"}, "second acknowledgement missing")

        # Reload through the actual browser; restore the saved demo and retain acknowledgements.
        page.reload(wait_until="domcontentloaded")
        expect(dialog).to_be_visible(timeout=20000)
        expect(dialog).to_have_attribute("data-event-id", eid)
        expect(ack("buffett")).to_have_text("의견 확인 완료")
        expect(ack("shadow")).to_have_text("의견 확인 완료")
        expect(option).to_be_enabled()
        expect(commit).to_be_disabled()
        option.check()
        expect(commit).to_be_enabled()
        restored = snapshot()
        require(restored["id"] == sid and restored["account"] == initial and restored["decisions"] == state["decisions"],
                "reloading or selecting modified the ledger")
        # Capture the actual request emitted by the browser's commit button.
        with page.expect_response(lambda res: res.url == ORIGIN + "/api/duel/choose" and
                                  res.request.method == "POST") as submitted:
            commit.click()
        response = submitted.value
        require(response.ok, "browser trade failed")
        request = response.request.post_data_json
        require(request["choice"] == choice and request["session_id"] == sid and
                request["event_id"] == eid, "browser sent a different choice")
        after = response.json()
        reconciliation = GUARD["check_trade"](restored, after, choice)
        require(after["decisions"][-1]["request_id"] == request["request_id"], "request ID mismatch")
        expect(dialog).not_to_be_visible(timeout=20000)
        expect(page.locator(".journal-row")).to_have_count(index + 1)
        expect(page.locator(".journal-row strong").last).to_contain_text(choice + " ·")
        expect(page.locator(".outcome")).to_contain_text(str(reconciliation["quantity"]) + "주")
        for key in ("cash", "equity"):
            shown = "$" + format(GUARD["amount"](after["account"][key]), ",.2f")
            expect(page.locator(".account-totals")).to_contain_text(shown)
        require(snapshot() == after, "stored trade differs from browser response")
        duplicate = post("choose", request)
        require(duplicate.ok and duplicate.json() == after, "duplicate request changed state")
        conflict = post("choose", dict(request, choice="B" if choice == "A" else "A"))
        require(conflict.status == 409 and snapshot() == after, "conflicting request changed state")
        page.reload(wait_until="domcontentloaded")
        expect(page.locator(".journal-row")).to_have_count(index + 1, timeout=20000)
        require(snapshot() == after, "committed trade not preserved on reload")
        cases.append({"case": eid, "choice": choice, "outputs": mentors, "evidence": evidence,
                      "trade": reconciliation, "idempotent_replay": True,
                      "conflicting_request_rejected": True, "committed_trade_preserved_on_reload": True})
        requests.append(request)
        if index < len(choices) - 1:
            require(after["phase"] == "outcome" and after["summary"] is None, "premature completion")
            with page.expect_response(lambda res: res.url == ORIGIN + "/api/duel/advance" and
                                      res.request.method == "POST") as progressed:
                page.locator("#step").click()
            advancement = progressed.value
            require(advancement.ok, "browser advance failed")
            following = advancement.json()
            advances.append(GUARD["check_advance"](after, following, index + 1))
            expect(dialog).to_be_visible(timeout=20000)
            expect(dialog).to_have_attribute("data-event-id", GUARD["CASES"][index + 1])
            require(snapshot() == following, "advance persistence mismatch")
            stale = post("advance", {"session_id": sid, "revision": after["revision"]})
            require(stale.status == 409 and snapshot() == following, "stale advance changed state")
    final = snapshot()
    completion = GUARD["check_completion"](starting, final, choices)
    require(len({row["request_id"] for row in requests}) == 3, "browser reused a trade ID")
    summary = page.locator("#season-summary")
    expect(summary).to_be_visible(timeout=20000)
    expect(summary.locator(".summary-subtitle")).to_contain_text("3번의 선택")
    for key in ("initial_equity", "final_equity", "no_trade_equity", "initial_cash", "final_cash", "fees"):
        shown = "$" + format(GUARD["amount"](completion[key]), ",.2f")
        expect(summary).to_contain_text(shown)
    for key in ("total_pnl", "choice_effect", "realized_pnl", "unrealized_pnl"):
        value = GUARD["amount"](completion[key])
        shown = ("+" if value >= 0 else "-") + "$" + format(abs(value), ",.2f")
        expect(summary).to_contain_text(shown)
    expect(summary.locator(".summary-profile")).to_contain_text(completion["label"])
    expect(summary.locator(".summary-profile")).to_contain_text(
        f'매수 {completion["buy_count"]}회 · 매도 {completion["sell_count"]}회')
    expect(summary.locator("tbody tr")).to_have_count(len(final["summary"]["positions_changes"]))
    for row in final["summary"]["positions_changes"]:
        cells = summary.locator("tbody tr").filter(has_text=row["name"]).locator("td")
        expect(cells).to_have_text([row["name"], f'{row["initial_qty"]}주', f'{row["final_qty"]}주',
                                   ("+" if row["quantity_change"] > 0 else "") + f'{row["quantity_change"]}주'])
    require(post("advance", {"session_id": sid, "revision": final["revision"]}).status == 409,
            "advance accepted after completion")
    for request in requests:
        require(post("choose", request).json() == final, "historical retry changed final state")
    require(snapshot() == final, "completed ledger changed")
    summary.locator("#summary-close").click()
    expect(summary).not_to_be_visible()
    page.locator("#show-summary").click()
    expect(summary).to_be_visible()
    require(len(service.calls) - calls_before == 6, "unexpected fixture generation count")
    require(not errors and not asset_errors, "browser page or asset errors: " + repr(errors + asset_errors))
    return {"status": "BROWSER_CPU_THREE_CASE_PASS", "scope": "real Chromium / HTTP; synthetic generation and encoders",
            "choices": choices, "cases": cases, "advances": advances, "completion": completion,
            "role_fixture_calls": len(service.calls) - calls_before,
            "cookie_origin_checks": 2, "early_trade_rejections": 6, "acknowledgements": 6,
            "stale_advance_rejections": 2, "post_completion_advance_rejected": True,
            "historical_request_replays": 3, "summary_reopened": True,
            "page_errors": len(errors), "asset_errors": len(asset_errors),
            "gpu_inference_executed": False, "semantic_accuracy_verified": False,
            "production_approved": False}


def main():
    service = FixtureService()
    with tempfile.TemporaryDirectory(prefix="v10-browser-cpu-") as directory:
        root = Path(directory)
        game = SchoolGame(root / "sessions")

        def initialize(state, arm, adapter):
            require(arm == V10_ARM, "wrong fixture app arm")
            state.update(v5=service, rag=service.rag, status="CPU test fixture; no GPU")

        # Only the model initializer is replaced. All HTTP routes, assets and session
        # operations are those of the actual V10 application.
        with patch("SCHOOL_GAME.initialize_model_state", side_effect=initialize):
            app = create_app(V10_ARM, game=game, v10_adapter=root / "fixture-adapter")
            server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=V10_PORT, log_level="error"))
            worker = threading.Thread(target=server.run, daemon=True)
            worker.start()
            try:
                deadline = time.monotonic() + 20
                while not server.started and worker.is_alive() and time.monotonic() < deadline:
                    time.sleep(.05)
                require(server.started, "isolated loopback server did not start")
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    try:
                        reports = []
                        for choices in ("ABA", "BAB"):
                            # Two independent complete paths; both directions at every event.
                            context = browser.new_context(viewport={"width": 1440, "height": 1000},
                                                          reduced_motion="reduce")
                            try:
                                reports.append(exercise(context.new_page(), service, choices))
                            finally:
                                context.close()
                        report = {"status": "BROWSER_CPU_THREE_CASE_INTEGRATION_PASS",
                                  "independent_demo_sessions": len(reports), "sessions": reports,
                                  "gpu_inference_executed": False, "production_approved": False}
                    finally:
                        browser.close()
                print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
            finally:
                service.release_shadow.set()
                server.should_exit = True
                worker.join(timeout=10)
                require(not worker.is_alive(), "fixture server did not stop")


if __name__ == "__main__":
    main()
