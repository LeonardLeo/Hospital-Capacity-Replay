import tempfile
import unittest
from pathlib import Path
from capacity.demo import generate
from capacity.forecast import shift

class DemoIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.data=generate(Path(tmp))
    def test_complete_calendar_and_models(self):
        self.assertEqual(self.data["kind"],"synthetic")
        self.assertEqual(len(self.data["trusts"]),3)
        for t in self.data["trusts"]:
            self.assertEqual(len(t["replays"]),362)
            self.assertEqual(len({(r["date"],r["mode"]) for r in t["replays"]}),362)
            for r in t["replays"]:
                self.assertEqual(r["pressure"]["window"][-1]["date"],r["date"])
                self.assertEqual(len(r["pressure"]["window"]),28)
                self.assertEqual(len(r["models"]),3)
                self.assertEqual(r["pressure"]["valid_days"]+r["pressure"]["unknown_days"],28)
    def test_published_replay_uses_frozen_forecasts(self):
        for t in self.data["trusts"]:
            evaluation={r["date"]:r for r in t["published_evaluation"]["predictions"]}
            for r in t["replays"]:
                if r["mode"]=="published" and shift(r["date"],1) in evaluation:
                    self.assertEqual(r["models"],evaluation[shift(r["date"],1)]["models"])
                    self.assertTrue(all(s["published_on"]<=r["date"] for h in r["history"] for s in h["sources"]))
    def test_default_date_publication_gap(self):
        r=next(r for r in self.data["trusts"][0]["replays"] if r["mode"]=="published" and r["date"]=="2026-01-12")
        self.assertEqual(r["pressure"]["data_age_days"],8)
        self.assertEqual(r["pressure"]["unknown_days"],8)
        self.assertIsNone(r["models"]["weekday"]["point"])
        self.assertEqual(r["models"]["latest_available"]["point"],r["pressure"]["latest_occupancy"])
