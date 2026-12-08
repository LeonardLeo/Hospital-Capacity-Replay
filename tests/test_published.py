import csv
import tempfile
import unittest
from pathlib import Path
from capacity.core import connect, ingest, FIELDS
from capacity.forecast import shift
from capacity.published import evaluate_published, available_point

class PublishedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)

    def add(self, release, pub, observations):
        p = Path(self.tmp.name) / "release.csv"
        with p.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(FIELDS)
            w.writerows(("A", "Trust", d, 100, v) for d,v in observations)
        ingest(self.db, p, release, pub, "fixture", "synthetic")

    def daily(self, n=60, delay=2):
        for i in range(n):
            d = shift("2025-01-01", i)
            self.add(str(i), shift(d, delay), [(d, 80 + i % 7)])

    def run_eval(self, start="2025-02-10", end="2025-02-15", scoring="2025-03-10"):
        return evaluate_published(self.db, "A", start, end, scoring, minimum=3, window=30)

    def test_delay_and_latest_available(self):
        self.daily()
        row = self.run_eval()["predictions"][0]
        self.assertEqual(row["origin"], "2025-02-09")
        self.assertEqual(row["latest_available"], "2025-02-07")
        self.assertEqual(row["data_age_days"], 2)
        self.assertEqual(row["models"]["latest_available"]["point"], 82)

    def test_future_revision_changes_truth_not_prediction(self):
        self.daily()
        before = self.run_eval()
        self.add("revision", "2025-03-01", [("2025-02-10", 99), ("2025-02-07", 99)])
        after = self.run_eval()
        self.assertEqual([r["models"] for r in before["predictions"]],
                         [r["models"] for r in after["predictions"]])
        self.assertEqual(after["predictions"][0]["actual"], 99)
        self.assertNotEqual(before["predictions"][0]["actual"], 99)

    def test_scoring_vintage_excludes_late_revision(self):
        self.daily()
        self.add("revision", "2025-03-15", [("2025-02-10", 99)])
        self.assertNotEqual(self.run_eval()["predictions"][0]["actual"], 99)

    def test_no_published_outcome_no_calibration(self):
        self.add("first", "2025-01-01", [("2025-01-01", 80)])
        self.add("late", "2025-03-01", [("2025-02-10", 99)])
        row = self.run_eval()["predictions"][0]
        model = row["models"]["latest_available"]
        self.assertEqual(model["point"], 80)
        self.assertEqual(model["calibration_n"], 0)
        self.assertIsNone(model["probability"])

    def test_frozen_forecasts_not_reconstructed_from_revisions(self):
        self.add("first", "2025-01-01", [("2025-01-01", 80)])
        self.add("second", "2025-01-02", [("2025-01-02", 90)])
        self.add("third", "2025-01-03", [("2025-01-03", 92)])
        self.add("revision", "2025-01-04", [("2025-01-01", 99)])
        result = evaluate_published(self.db, "A", "2025-01-05", "2025-01-05",
                                    "2025-01-05", minimum=2, window=10)
        model = result["predictions"][0]["models"]["latest_available"]
        self.assertEqual(model["calibration_n"], 2)
        # Frozen predictions of 80 and 90 have residuals 10 and 2.
        self.assertAlmostEqual(model["lower"], 94.8)
        self.assertEqual(model["upper"], 100)

    def test_gap_not_bridged(self):
        history = [{"observed_on": shift("2025-01-01", i), "occupancy": 80}
                   for i in range(8) if i != 4]
        self.assertIsNone(available_point(history, "2025-01-10", "available_mean7"))

    def test_common_dates_and_denominators(self):
        self.daily()
        result = self.run_eval()
        self.assertEqual(result["target_n"], 6)
        self.assertEqual(result["common_point_n"], 6)
        self.assertEqual(result["common_calibrated_n"], 6)
        self.assertEqual(result["metrics"]["weekday"]["mae_pp"], 0)
        for m in result["metrics"].values():
            self.assertEqual(m["tp"] + m["tn"] + m["fp"] + m["fn"], m["calibrated_n"])

    def test_empty_trust(self):
        result = self.run_eval()
        self.assertEqual(result["actual_n"], 0)
        self.assertEqual(result["common_point_n"], 0)
        self.assertIsNone(result["metrics"]["weekday"]["mae_pp"])

    def test_invalid_dates_and_parameters(self):
        for start, end, scoring in [("2025-02-15","2025-02-10","2025-03-01"),
                                   ("2025-02-10","2025-02-15","2025-02-11")]:
            with self.assertRaises(ValueError):
                self.run_eval(start,end,scoring)
        with self.assertRaises(ValueError):
            evaluate_published(self.db,"A","2025-01-01","2025-01-02","2025-01-03",minimum=31,window=30)
