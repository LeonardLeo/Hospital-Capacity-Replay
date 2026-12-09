import unittest
from datetime import date, timedelta
from capacity.diagnostics import evaluate_provider, report, metrics, METHODS


def provider(code="A", n=40):
    rows = []
    for i in range(n):
        d = (date(2026, 1, 1) + timedelta(days=i)).isoformat()
        rows.append({"date": d, "actual": 96,
                     "models": {m: {"point": p} for m, p in zip(METHODS, (90, 96, 94))}})
    return {"code": code, "evaluation": {"start": rows[0]["date"],
            "end": rows[-1]["date"], "predictions": rows}}


class DiagnosticsTests(unittest.TestCase):
    def test_warmup_then_best_prior_method(self):
        rows = evaluate_provider(provider())
        self.assertEqual(rows[13]["selected"], "persistence")
        self.assertEqual(rows[14]["selected"], "weekday")
        self.assertEqual(rows[-1]["selection_n"], 28)

    def test_future_outcome_cannot_change_prediction(self):
        p = provider()
        before = evaluate_provider(p)
        for row in p["evaluation"]["predictions"][20:]:
            row["actual"] = 90
        after = evaluate_provider(p)
        self.assertEqual([r["points"] for r in before[:21]], [r["points"] for r in after[:21]])

    def test_common_dates_and_missing_outcomes(self):
        p = provider()
        p["evaluation"]["predictions"][0]["models"]["mean7"]["point"] = None
        p["evaluation"]["predictions"][1]["actual"] = None
        r = report([p])["overall"]
        self.assertEqual(r["common_n"], 38)
        self.assertEqual(r["metrics"]["persistence"]["issued"], 40)
        self.assertEqual(r["metrics"]["mean7"]["issued"], 39)
        self.assertEqual(r["high_occupancy_n"], 38)

    def test_matched_denominator_and_direction(self):
        r = report([provider()])
        overall = r["overall"]
        self.assertEqual(overall["metrics"]["persistence"]["bias"], -6)
        self.assertEqual(overall["metrics"]["weekday"]["mae"], 0)
        self.assertEqual(overall["adaptive_vs_persistence"], {"wins": 26, "losses": 0, "ties": 14})
        self.assertEqual(sum(x["common_n"] for x in r["by_month"].values()), 40)
        self.assertEqual(sum(r["choices"].values()), 40)

    def test_empty_is_unavailable(self):
        self.assertIsNone(metrics([])["metrics"]["adaptive28"]["mae"])

    def test_duplicate_date_rejected(self):
        p = provider()
        p["evaluation"]["predictions"].append(p["evaluation"]["predictions"][0])
        with self.assertRaises(ValueError):
            evaluate_provider(p)

    def test_duplicate_provider_rejected(self):
        with self.assertRaises(ValueError):
            report([provider(), provider()])

    def test_tie_break_and_calendar_window(self):
        p = provider()
        for row in p["evaluation"]["predictions"]:
            for model in METHODS:
                row["models"][model]["point"] = 95
        self.assertEqual(evaluate_provider(p)[-1]["selected"], "persistence")
        p["evaluation"]["predictions"] = p["evaluation"]["predictions"][:14] + p["evaluation"]["predictions"][-1:]
        self.assertEqual(evaluate_provider(p)[-1]["selection_n"], 3)
        self.assertEqual(evaluate_provider(p)[-1]["selected"], "persistence")
