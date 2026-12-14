"""Test the submitted web app entry point without loading a GPU model."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parent
RUNTIME = next((ROOT / "package").glob("Step19_*")) / "game_runtime"
ORIGIN = "http://127.0.0.1:8767"


class PublicGameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(RUNTIME))
        cls.addClassCleanup(sys.path.remove, str(RUNTIME))
        from SCHOOL_GAME import SchoolGame, create_app

        directory = cls.enterClassContext(TemporaryDirectory(prefix="llmfinal-public-game-"))
        cls.game = SchoolGame(directory)
        cls.client = cls.enterClassContext(TestClient(
            create_app(start_gpu=False, game=cls.game), base_url=ORIGIN
        ))
        response = cls.client.get("/")
        response.raise_for_status()
        cls.index = response.text

    def post(self, route, payload):
        return self.client.post("/api/duel/" + route, json=payload, headers={"Origin": ORIGIN})

    def begin_demo(self):
        new = self.post("new", {"season_mode": "demo"})
        new.raise_for_status()
        started = self.post("begin", {"session_id": new.json()["id"], "season_mode": "demo"})
        started.raise_for_status()
        return started.json()

    def test_public_entry_serves_the_game_ui_and_catalog(self):
        self.assertIn('data-mode="demo"', self.index)
        for filename in ("/duel.js", "/duel.css", "/fictional-financials.js"):
            with self.subTest(filename=filename):
                response = self.client.get(filename)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.content)
        catalog = self.client.get("/api/duel/catalog").json()
        self.assertEqual(len(catalog), 64)
        self.assertEqual(len({case["id"] for case in catalog}), 64)
        self.assertEqual(self.client.get("/api/model").json()["status"], "loading")

    def test_demo_reads_finance_and_builds_the_mentor_context(self):
        state = self.begin_demo()
        self.assertEqual(state["event_count"], 3)
        self.assertEqual(state["event"]["id"], "SH17")
        response = self.client.get(f"/api/duel/financials/{state['id']}")
        response.raise_for_status()
        for key in ("financial_statements", "financial_trends", "valuation_analysis"):
            self.assertIn(key, response.json())
        context = self.game.llm_case(self.game.load(state["id"]))
        self.assertEqual(context["id"], "SH17")
        self.assertTrue(context["rag_query"])
        self.assertTrue(context["financial_statements"])
        self.assertEqual(context["financial_calculations"]["status"], response.json()["status"])

    def test_unavailable_model_does_not_create_fake_output_or_trade(self):
        state = self.begin_demo()
        payload = {"session_id": state["id"], "event_id": state["event"]["id"]}
        request = self.post("mentors", {**payload, "request_id": "public-audit-mentor"})
        request.raise_for_status()
        job = request.json()["mentor_job"]
        self.assertEqual(job["status"], "not_requested")
        self.assertFalse(job.get("result"))
        self.assertEqual(self.post("ack", {**payload, "role": "buffett"}).status_code, 400)
        choice = self.post("choose", {**payload, "choice": "A", "request_id": "public-audit-trade"})
        self.assertEqual(choice.status_code, 400)
        after = self.client.get("/api/duel/session/" + state["id"]).json()
        self.assertEqual(after["account"], state["account"])
        self.assertEqual(after["decisions"], [])


if __name__ == "__main__":
    unittest.main()
