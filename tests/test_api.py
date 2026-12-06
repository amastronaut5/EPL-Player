import json
import unittest

from fastapi.testclient import TestClient

from app.main import app
from ml.features import ROOT


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.player = cls.client.get("/api/v1/players/1").json()
        cls.payload = cls.player["profile"] | {"player_id": cls.player["id"]}

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_frontend_docs_and_health(self):
        html = self.client.get("/")
        self.assertIn("Touchline", html.text)
        self.assertIn("script-src 'self'", html.headers["content-security-policy"])
        self.assertEqual(self.client.get("/static/app.js").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)
        self.assertEqual(self.client.get("/healthz").json()["status"], "ready")

    def test_catalog_filters_and_bad_requests(self):
        result = self.client.get("/api/v1/players", params={"q": "arsenal", "limit": 2}).json()
        self.assertEqual(result["total"], 28)
        self.assertEqual(len(result["items"]), 2)
        self.assertTrue(all(item["club"] == "Arsenal" for item in result["items"]))
        keepers = self.client.get("/api/v1/players", params={"role": "goalkeeper"}).json()
        self.assertEqual(keepers["total"], 42)
        self.assertEqual(self.client.get("/api/v1/players/1000").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/players?limit=1000").status_code, 422)

    def test_estimate_conservation_intervals_and_peers(self):
        response = self.client.post("/api/v1/estimate", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertGreaterEqual(result["lower"], 0)
        self.assertLessEqual(result["lower"], result["estimate"])
        self.assertLessEqual(result["estimate"], result["upper"])
        self.assertAlmostEqual(result["estimate"], result["baseline"] +
                               sum(item["amount"] for item in result["contributions"]), places=8)
        self.assertEqual(len(result["contributions"]), 8)
        self.assertEqual(len(result["peers"]), 4)
        training = self.client.app.state.valuation.peer_rows.index
        for item in result["peers"]:
            self.assertNotEqual(item["id"], self.player["id"])
            self.assertEqual(item["role"], self.player["role"])
            self.assertIn(item["id"], training)

    def test_estimate_validates_inputs_and_flags_extrapolation(self):
        for invalid in [{"age": 14}, {"role": "invalid"}, {"fpl_sel": 120}, {"market_value": 99}]:
            response = self.client.post("/api/v1/estimate", json=self.payload | invalid)
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.post("/api/v1/estimate", json=self.payload | {"player_id": 990}).status_code, 404)
        response = self.client.post("/api/v1/estimate",
                                    content=json.dumps(self.payload | {"fpl_value": float("inf")}),
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        response = self.client.post("/api/v1/estimate", json=self.payload | {"age": 49})
        self.assertIn("Age", response.json()["outside_training_range"])

    def test_evaluation_endpoint_matches_export(self):
        report = self.client.get("/api/v1/model").json()
        reference = json.loads((ROOT / "artifacts/evaluation.json").read_text())
        self.assertEqual(report, reference)
        self.assertEqual(report["champion"], report["scores"][0]["name"])
        self.assertEqual(len(report["scores"]), 10)
        self.assertEqual(len(report["test_points"]), report["split"]["test"])


if __name__ == "__main__":
    unittest.main()
