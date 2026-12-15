from pathlib import Path
import runpy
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

    def test_live_gate_rejects_fixture_or_v04(self):
        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        self.assertEqual(guard["MODEL"], V10_NAME)
        self.assertEqual(guard["ROLE_HASH"], PINS["adapter_model.safetensors"])
        with self.assertRaisesRegex(RuntimeError, "actual local generations"):
            guard["check_mentors"]({})
        with self.assertRaisesRegex(RuntimeError, "Wrong model"):
            guard["check_mentors"]({"actual_llm_generations": 2, "opposition": {"passed": True},
                                    "mentors": {"buffett": {"adapter": "v04"}}})

    def test_live_ledger_check_accepts_an_engine_demo_trade(self):
        from investment_game import Game
        from test_investment_game import opposed_fixture

        game = Game(self.work)
        state = game.create("demo")
        game.begin(state, "demo")
        state["mentor_job"] = {"status": "ready", "result": opposed_fixture()}
        eid = game.event(state)["id"]
        for role in ("buffett", "shadow"):
            game.ack(state, eid, role)
        before = game.public(state)
        game.choose(state, eid, "A", "", "preview-ledger-test")
        after = game.public(state)
        guard = runpy.run_path(str(ROOT / "research/v10-game-preview/verify_live.py"))
        self.assertEqual(guard["check_trade"](before, after, "A")["side"], "buy")


if __name__ == "__main__":
    unittest.main()
