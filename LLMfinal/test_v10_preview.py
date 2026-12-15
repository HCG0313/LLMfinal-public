from pathlib import Path
import runpy
import copy
import hashlib
import json
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from prepare_v10_preview import ROOT, extract_adapter, prepare_stage, run_preview, validate_adapter
from v10_preview import PINS, V10_ARM, V10_NAME, V10_PORT


class V10PreviewTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.archive = ROOT / "research" / "2026-12-14" / "B12" / "B12_public_evidence.zip"

    def test_extracts_the_exact_v10_epoch1_and_rejects_changed_weights(self):
        directory = self.work / "adapter"
        self.assertEqual(extract_adapter(self.archive, directory), directory)
        self.assertEqual(validate_adapter(directory), directory)
        weights = directory / "adapter_model.safetensors"
        with weights.open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            extract_adapter(self.archive, directory)
        self.assertTrue(weights.read_bytes().endswith(b"changed"))

    def test_refuses_stale_runtime_files(self):
        stage = prepare_stage(self.work)
        self.assertEqual(prepare_stage(self.work), stage)
        (stage / "game_runtime" / "v10_preview.py").write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "source files differ"):
            prepare_stage(self.work)

    def test_default_launch_refuses_missing_adapter_even_with_cuda(self):
        with (patch("prepare_v10_preview.gpu_preflight", return_value=True),
              patch("prepare_v10_preview.launch") as launch):
            with self.assertRaisesRegex(ValueError, "Missing or unsafe V10 file"):
                run_preview("launch", self.work)
        launch.assert_not_called()

    def test_launch_requires_bf16_preflight(self):
        with (patch("prepare_v10_preview.gpu_preflight", return_value=False) as preflight,
              patch("prepare_v10_preview.launch") as launch):
            self.assertEqual(run_preview("launch", self.work), 1)
            preflight.assert_called_once_with(require_bf16=True)
            launch.assert_not_called()
            self.assertFalse((self.work / "v10-preview-game").exists())

    def test_check_does_not_recreate_a_missing_runtime(self):
        extract_adapter(self.archive, self.work / "v10-epoch1-adapter")
        with self.assertRaisesRegex(ValueError, "runtime is missing"):
            run_preview("check", self.work)
        self.assertFalse((self.work / "v10-preview-game").exists())

    def test_research_app_requires_explicit_arm_and_isolated_origin(self):
        from SCHOOL_GAME import SchoolGame, create_app

        with self.assertRaises(ValueError):
            create_app(V10_ARM, start_gpu=False)
        demo = create_app(V10_ARM, start_gpu=False, game=SchoolGame(self.work), v10_adapter=self.work)
        with TestClient(demo, base_url=f"http://127.0.0.1:{V10_PORT}") as client:
            self.assertEqual(client.get("/?demo=1").status_code, 200)
            self.assertIn("V10 Epoch 1", client.get("/api/model").json()["model"])
            self.assertEqual(client.get("/api/model").json()["status"], "loading")
            self.assertEqual(client.get("/api/model", headers={"Host": "127.0.0.1:8767"}).status_code, 403)

    def test_invalid_model_request_is_rejected_before_loading(self):
        from SCHOOL_GAME import load_gpu

        for arm, adapter in (("unknown", None), (V10_ARM, None), ("step19_7", self.work)):
            with self.subTest(arm=arm, adapter=adapter):
                with self.assertRaisesRegex(ValueError, "explicit adapter"):
                    load_gpu(arm, None, adapter)

    def test_tokenizer_contract_rejects_invalid_ids_and_template(self):
        from SCHOOL_GAME import verify_tokenizer

        tokenizer = SimpleNamespace(eos_token_id=0, pad_token_id=151643, chat_template="invalid")
        with self.assertRaisesRegex(RuntimeError, "special token IDs"):
            verify_tokenizer(tokenizer)
        tokenizer.eos_token_id = 151645
        for template in (None, "invalid"):
            tokenizer.chat_template = template
            with self.assertRaisesRegex(RuntimeError, "template hash"):
                verify_tokenizer(tokenizer)

    def test_loaded_adapter_contract_rejects_wrong_tensors_and_layers(self):
        from SCHOOL_GAME import verify_loaded_adapter

        weights = {str(i): i for i in range(144)}
        layers = [object()] * 72
        equal = lambda a, b: a == b
        verify_loaded_adapter(weights, dict(weights), layers, equal)
        with self.assertRaisesRegex(RuntimeError, "Saved adapter differs"):
            verify_loaded_adapter({}, {}, layers, equal)
        with self.assertRaisesRegex(RuntimeError, "Saved adapter differs"):
            verify_loaded_adapter(weights, dict(weights, extra=0), layers, equal)
        with self.assertRaisesRegex(RuntimeError, "LoRA layers"):
            verify_loaded_adapter(weights, weights, layers[:-1], equal)

    def test_model_initialization_failure_does_not_publish_partial_service(self):
        from SCHOOL_GAME import initialize_model_state

        state = {"v5": object(), "rag": object(), "status": "old"}
        with (patch("SCHOOL_GAME.verify_corpus", return_value={}),
              patch("SCHOOL_GAME.ExpandedGameRAG.load", return_value=object()),
              patch("SCHOOL_GAME.load_gpu", side_effect=RuntimeError("fixture failure")),
              patch("SCHOOL_GAME.traceback.print_exc")):
            initialize_model_state(state, V10_ARM, self.work)
        self.assertTrue(state["error"])
        self.assertIn("fixture failure", state["status"])
        self.assertNotIn("v5", state)
        self.assertNotIn("rag", state)

    def test_model_initialization_publishes_only_complete_service(self):
        from SCHOOL_GAME import initialize_model_state

        state = {"error": True, "status": "old"}
        rag, service = object(), object()
        with (patch("SCHOOL_GAME.verify_corpus", return_value={}),
              patch("SCHOOL_GAME.ExpandedGameRAG.load", return_value=rag),
              patch("SCHOOL_GAME.load_gpu", return_value=service) as load):
            initialize_model_state(state, V10_ARM, self.work)
        load.assert_called_once_with(V10_ARM, rag, self.work)
        self.assertIs(state["rag"], rag)
        self.assertIs(state["v5"], service)
        self.assertNotIn("error", state)

    def test_live_gate_rejects_fixture_or_v04(self):
        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        self.assertEqual(guard["MODEL"], V10_NAME)
        self.assertEqual(guard["ROLE_HASH"], PINS["adapter_model.safetensors"])
        with self.assertRaisesRegex(RuntimeError, "actual local generations"):
            guard["check_mentors"]({})
        with self.assertRaisesRegex(RuntimeError, "Wrong model"):
            guard["check_mentors"]({"actual_llm_generations": 2, "opposition": {"passed": True},
                                    "shadow_uses_generated_buffett_view": False,
                                    "mentors": {"buffett": {"adapter": "v04"}}})

    def integrated_evidence_fixture(self):
        # Test only: real case/finance/RAG wiring, synthetic encoders and generation.
        from SCHOOL_GAME import SchoolGame
        from expanded_rag import ExpandedGameRAG
        from test_game_rag import E5Stub
        from test_expanded_rag import MultiCE
        from test_independent_mentors import Fake
        from independent_mentors import analyze_independent
        from rag_connection import retrieve_for_case
        game = SchoolGame(self.work)
        session = game.create("demo")
        game.begin(session, "demo")
        event = game.event(session)
        case, report = retrieve_for_case(ExpandedGameRAG(E5Stub(), MultiCE()), game.llm_case(session))
        service = Fake()
        service.model_id = "Qwen/Qwen3-4B"
        service.loaded = {"buffett": V10_NAME, "shadow": "base"}
        service.role_metadata = {"buffett": {"adapter_sha256": PINS["adapter_model.safetensors"]}, "shadow": {}}
        service.ns = dict(service.ns, MODEL_REVISION7="1cfa9a7208912126459214e8b04321603b3df60c",
                          SELECTED_ADAPTER_FINAL=V10_NAME, ALL_ADAPTER_STATES_FINAL={V10_NAME: {}})
        original = service.generate
        def generate(messages, adapter, **kwargs):
            return dict(original(messages, adapter, **kwargs), brief_answer=False,
                        prompt_sha256="a"*64, input_tokens=100, generated_tokens=20)
        service.generate = generate
        result = analyze_independent(service, case)
        result.update(hybrid_rag=report, rag_context_provided=bool(report["notes"]),
                      financial_calculations=case["financial_calculations"])
        finance = copy.deepcopy(case["financial_calculations"])
        for key in ("financial_statements", "financial_trends", "valuation_analysis"):
            finance[key] = copy.deepcopy(case[key])
        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        return guard, result, event, finance

    def test_live_evidence_contract_on_real_case_with_stub_generation(self):
        guard, result, event, finance = self.integrated_evidence_fixture()
        checked = guard["check_mentors"](result)
        self.assertEqual(set(checked), {"buffett", "shadow"})
        self.assertEqual(checked["buffett"]["answer_sha256"],
                         hashlib.sha256(result["mentors"]["buffett"]["raw_answer"].encode()).hexdigest())
        evidence = guard["check_evidence"](result, event, finance)
        self.assertEqual(evidence["rag_note_ids"], result["rag_delivery_audit"]["selected_note_ids"])
        self.assertFalse(evidence["semantic_accuracy_verified"])

    def test_live_gate_rejects_role_and_attempt_tampering(self):
        guard, result, event, finance = self.integrated_evidence_fixture()
        for change in (
            lambda x: x["mentors"]["shadow"]["generation"].update(adapters_disabled_during_generation=False),
            lambda x: x["mentors"]["buffett"].update(raw_answer="changed answer"),
            lambda x: x.update(actual_llm_generations=3),
            lambda x: x.update(model_revision="different"),
            lambda x: x.update(prewritten_answer_substitution=True),
        ):
            altered = copy.deepcopy(result)
            change(altered)
            with self.assertRaises(RuntimeError):
                guard["check_mentors"](altered)

    def test_live_evidence_rejects_rag_and_prompt_tampering(self):
        guard, result, event, finance = self.integrated_evidence_fixture()
        for change in (
            lambda x: x["rag_delivery_audit"].update(report_sha256="changed"),
            lambda x: x["rag_delivery_audit"].update(selected_notes_sha256="changed"),
            lambda x: x["mentors"]["shadow"]["generation_attempts"][0]["prompt_audit"].update(user_message_sha256="changed"),
            lambda x: x["finance_reference"].update(as_of="2099-01-01"),
            lambda x: x.update(case_id="SH99"),
        ):
            altered = copy.deepcopy(result)
            change(altered)
            with self.assertRaises(RuntimeError):
                guard["check_evidence"](altered, event, finance)

    def test_live_evidence_rejects_finance_snapshot_mismatch(self):
        guard, result, event, finance = self.integrated_evidence_fixture()
        finance["financial_trends"]["as_of"] = "2099-01-01"
        with self.assertRaisesRegex(RuntimeError, "Finance API snapshot"):
            guard["check_evidence"](result, event, finance)

    def ledger_fixture(self, choice):
        from investment_game import Game
        from test_investment_game import opposed_fixture

        game = Game(self.work)
        state = game.create("demo")
        game.begin(state, "demo")
        state["mentor_job"] = {"status": "ready", "result": opposed_fixture()}
        eid = game.event(state)["id"]
        for role in ("buffett", "shadow"):
            game.ack(state, eid, role)
        before = copy.deepcopy(game.public(state))
        game.choose(state, eid, choice, "", "preview-ledger-test")
        after = copy.deepcopy(game.public(state))
        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        return guard, before, after

    def test_live_ledger_check_accepts_an_engine_demo_trade(self):
        guard, before, after = self.ledger_fixture("A")
        result = guard["check_trade"](before, after, "A")
        self.assertEqual(result["side"], "buy")
        self.assertTrue(result["account_reconciled"])
        self.assertEqual(result["realized_pnl_delta"], "0")

    def test_live_ledger_check_reconciles_sale(self):
        guard, before, after = self.ledger_fixture("B")
        result = guard["check_trade"](before, after, "B")
        self.assertEqual(result["side"], "sell")
        self.assertTrue(result["account_reconciled"])
        self.assertLess(result["qty_after"], result["qty_before"])

    def test_live_ledger_rejects_modified_order_or_identity(self):
        guard, before, after = self.ledger_fixture("A")
        for key, value in (("price", "1.00"), ("fee", "2.00"), ("event_id", "SH99"),
                           ("quantity", True), ("side", "hold"), ("mentor_analysis_id", "wrong"),
                           ("equity_after", "1.00"), ("valuation_day", 99)):
            with self.subTest(key=key):
                modified = copy.deepcopy(after)
                modified["decisions"][-1][key] = value
                with self.assertRaises(RuntimeError):
                    guard["check_trade"](before, modified, "A")

    def test_live_ledger_rejects_corrupt_account_or_market(self):
        guard, before, after = self.ledger_fixture("B")
        for key, value in (("cash", "NaN"), ("equity", "1.00"), ("market_value", "1.00"),
                           ("realized_pnl", "Infinity"), ("total_pnl", "0.001"),
                           ("fees", "2.00"), ("unrealized_pnl", "NaN")):
            with self.subTest(key=key):
                modified = copy.deepcopy(after)
                modified["account"][key] = value
                with self.assertRaises(RuntimeError):
                    guard["check_trade"](before, modified, "B")
        for key, value in (("qty", True), ("basis", "-1.00"), ("price", "0.00"),
                           ("average_cost", "99.00"), ("value", "1.00")):
            with self.subTest(position=key):
                modified = copy.deepcopy(after)
                row = next(r for r in modified["account"]["positions"] if r["symbol"] == "LUMI")
                row[key] = value
                with self.assertRaises(RuntimeError):
                    guard["check_trade"](before, modified, "B")

    def test_live_ledger_rejects_counterfactual_or_history_tampering(self):
        guard, before, after = self.ledger_fixture("A")
        for change in (
            lambda x: x["last_result"].update(no_trade_equity="1.00"),
            lambda x: x["last_result"].update(choice_difference="999.00"),
            lambda x: x["equity_history"][-1].update(equity="1.00"),
            lambda x: x["profile"].update(buy_count=9),
            lambda x: x.update(revision=x["revision"] + 1),
            lambda x: x["decisions"].append(copy.deepcopy(x["decisions"][-1])),
        ):
            modified = copy.deepcopy(after)
            change(modified)
            with self.assertRaises(RuntimeError):
                guard["check_trade"](before, modified, "A")


    def completed_demo_fixture(self, choices):
        from investment_game import Game
        from test_investment_game import opposed_fixture

        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        game = Game(self.work)
        state = game.create("demo")
        game.begin(state, "demo")
        initial = copy.deepcopy(game.public(state))
        transitions = []
        for index, choice in enumerate(choices):
            eid = game.event(state)["id"]
            state["mentor_job"] = {"status": "ready", "result": opposed_fixture()}
            for role in ("buffett", "shadow"):
                game.ack(state, eid, role)
            before = copy.deepcopy(game.public(state))
            game.choose(state, eid, choice, "", "three-case-request-" + str(index))
            after = copy.deepcopy(game.public(state))
            guard["check_trade"](before, after, choice)
            if index < 2:
                game.advance(state, state["revision"])
                following = copy.deepcopy(game.public(state))
                guard["check_advance"](after, following, index + 1)
                transitions.append((after, following, index + 1))
        return guard, initial, after, transitions

    def test_all_eight_demo_paths_reconcile_final_summary(self):
        from itertools import product
        for path in product("AB", repeat=3):
            choices = "".join(path)
            with self.subTest(choices=choices):
                guard, initial, final, _ = self.completed_demo_fixture(choices)
                report = guard["check_completion"](initial, final, choices)
                self.assertTrue(report["summary_reconciled"])
                self.assertEqual(report["fees"], "3.00")

    def test_demo_advance_rejects_reset_or_valuation_tampering(self):
        guard, _, _, transitions = self.completed_demo_fixture("ABA")
        before, after, index = transitions[-1]
        for change in (
            lambda x: x.update(seen=["buffett"]),
            lambda x: x["mentor_job"].update(status="ready"),
            lambda x: x["account"].update(cash="1.00"),
            lambda x: x["equity_history"][-2].update(equity="1.00"),
            lambda x: x["history"][0].update(day=99),
            lambda x: x["decisions"][0].update(reason="changed"),
        ):
            modified = copy.deepcopy(after)
            change(modified)
            with self.assertRaises(RuntimeError):
                guard["check_advance"](before, modified, index)

    def test_demo_completion_rejects_summary_or_decision_tampering(self):
        guard, initial, final, _ = self.completed_demo_fixture("BAB")
        for change in (
            lambda x: x["summary"].update(no_trade_equity="1.00"),
            lambda x: x["summary"].update(choice_effect="1.00"),
            lambda x: x["summary"].update(market_only_change="1.00"),
            lambda x: x["summary"].update(total_return_pct=99),
            lambda x: x["summary"].update(buy_count=3),
            lambda x: x["summary"]["positions_changes"][0].update(quantity_change=99),
            lambda x: x["decisions"][1].update(event_id="SH17"),
            lambda x: x["decisions"][2].update(request_id=x["decisions"][0]["request_id"]),
        ):
            modified = copy.deepcopy(final)
            change(modified)
            with self.assertRaises(RuntimeError):
                guard["check_completion"](initial, modified, "BAB")


if __name__ == "__main__":
    unittest.main()
