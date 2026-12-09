import unittest
from copy import deepcopy
from datetime import date,timedelta
from capacity.robustness import report as robust, matched
from capacity.uncertainty import calibrate, score, rank_interval
from capacity.pooled_model import METHODS


def fixture(n=35, providers=3):
    return [{"provider":f"R{i:02d}","date":(date(2026,1,12)+timedelta(days=j)).isoformat(),
             "actual":96.0 if j%2 else 94.0,
             "points":dict(zip(METHODS,(90.,91.,92.,94.,95.))),
             "remaining_available":i!=0,"ambulance_available":True}
            for j in range(n) for i in range(providers)]


class RobustTests(unittest.TestCase):
    def test_pair_direction_and_denominator(self):
        r=robust(fixture(),n=100)["overall"]["ridge_beds__persistence"]
        self.assertEqual(r["n"],105)
        self.assertEqual(r["provider_improved"],3)
        self.assertAlmostEqual(r["gain_pp"],4)
        self.assertAlmostEqual(r["date_blocks"]["7"]["lower"],4)
        self.assertAlmostEqual(r["provider_cluster"]["upper"],4)
        self.assertAlmostEqual(r["leave_one_provider_out"]["min"],4)

    def test_subset_and_reproducibility(self):
        rows=fixture()
        a=robust(rows,n=100)
        self.assertEqual(a,robust(list(reversed(rows)),n=100))
        self.assertEqual(a["complete_context"]["ridge_beds__persistence"]["n"],70)

    def test_no_fake_interval_small_sample(self):
        r=robust(fixture(3,1),n=100)["overall"]["ridge_beds__persistence"]
        self.assertIsNone(r["provider_cluster"])
        self.assertIsNone(r["date_blocks"]["7"])
        self.assertIsNone(r["leave_one_provider_out"]["min"])

    def test_duplicate_rejected(self):
        rows=fixture()
        with self.assertRaises(ValueError):
            matched(rows+[rows[0]])

    def test_missing_actual_not_scored(self):
        rows=fixture()
        rows[0]["actual"]=None
        self.assertEqual(robust(rows,n=100)["overall"]["ridge_beds__persistence"]["n"],104)


class CalibrationTests(unittest.TestCase):
    def test_warmup_and_strict_date_cutoff(self):
        r=calibrate(fixture(),min_dates=14,min_pooled=200)
        self.assertFalse(r[41]["models"])
        self.assertEqual(r[42]["calibration"],"provider")
        self.assertEqual(r[42]["calibration_n"],14)
        self.assertLess(r[42]["calibration_last_date"],r[42]["date"])
        self.assertEqual(r[-1]["calibration_n"],28)

    def test_same_day_and_future_outcomes_cannot_leak(self):
        rows=fixture()
        baseline=calibrate(rows)
        for row in rows[42:]:
            row["actual"]=0.
        altered=calibrate(rows)
        self.assertEqual([x["models"] for x in baseline[:45]],[x["models"] for x in altered[:45]])

    def test_pooled_fallback_and_no_current_actual_required(self):
        rows=fixture()
        for row in rows[:42]:
            if row["provider"]=="R00":
                row["actual"]=None
        rows[42]["actual"]=None
        result=calibrate(rows,min_pooled=20)
        self.assertEqual(result[42]["calibration"],"pooled")
        self.assertEqual(result[42]["calibration_n"],28)
        self.assertIsNone(result[42]["actual"])
        self.assertTrue(result[42]["models"])

    def test_probability_bounds_and_reliability_counts(self):
        result=calibrate(fixture())
        s=score(result)
        self.assertEqual(s["common_n"],63)
        for model,m in s["metrics"].items():
            self.assertEqual(sum(b["n"] for b in m["reliability"]),63)
            self.assertEqual(m["tp"]+m["tn"]+m["fp"]+m["fn"],63)
            self.assertTrue(0<=m["brier"]<=1)
        for r in result:
            for p in r["models"].values():
                self.assertTrue(0<=p["lower"]<=p["upper"]<=100)
                self.assertTrue(0<=p["probability"]<=1)

    def test_invalid_window_and_duplicate(self):
        with self.assertRaises(ValueError):
            calibrate([],window=7,min_dates=14)
        rows=fixture()
        with self.assertRaises(ValueError):
            calibrate(rows+[rows[0]])

    def test_rank_correction_and_support_bounds(self):
        self.assertEqual(rank_interval(50,[0]),(0.0,100.0))
        self.assertEqual(rank_interval(50,list(range(14))),(50.0,63.0))
        result=calibrate(fixture())
        for row in result:
            for p in row["models"].values():
                self.assertLessEqual(p["rank_lower"],p["lower"])
                self.assertGreaterEqual(p["rank_upper"],p["upper"])
        for m in score(result)["metrics"].values():
            self.assertGreaterEqual(m["rank_coverage"],m["coverage"])

    def test_calendar_gaps_not_row_count(self):
        rows=fixture(35,1)
        rows=[r for i,r in enumerate(rows) if i%3==0]
        result=calibrate(rows,window=14,min_dates=7,min_pooled=1)
        self.assertTrue(all(not r["models"] for r in result))
