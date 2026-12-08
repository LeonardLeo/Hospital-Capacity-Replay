import unittest
from copy import deepcopy
from datetime import date, timedelta
from capacity.pooled_model import feature_rows, run, fit, predict, METHODS


def trust(code="R01", n=60):
    start = date(2025, 12, 1)
    observations, predictions = [], []
    for i in range(n):
        d = (start+timedelta(days=i)).isoformat()
        value = 90 + (i%7)
        observations.append({"date": d, "occupancy": value, "open": 1000,
                             "discharge": {"remaining": 100+i},
                             "ambulance": {"known": 100, "over60": i, "all": 110}})
        predictions.append({"date":d, "models":{m:{"point": 90+((i-1)%7)} for m in METHODS[:3]}})
    return {"code":code, "records": observations,
            "evaluation":{"start": observations[35]["date"], "end":observations[-1]["date"],
                          "predictions":predictions}}


class PooledTests(unittest.TestCase):
    def test_lagged_target_day_context(self):
        t = trust()
        before = feature_rows([t])
        t["records"][35]["discharge"]["remaining"] = 999
        t["records"][35]["occupancy"] = 10
        after = feature_rows([t])
        self.assertEqual(before[28]["context"], after[28]["context"])
        self.assertNotEqual(before[29]["context"], after[29]["context"])

    def test_fit_cutoff_and_same_week_frozen(self):
        t = trust()
        first = run([t])
        t["records"][35]["occupancy"] = 10
        second = run([t])
        self.assertEqual(first["predictions"][0]["points"], second["predictions"][0]["points"])
        self.assertEqual(first["predictions"][0]["fit_cutoff"], second["predictions"][0]["fit_cutoff"])
        for fold in first["fit_manifest"]:
            self.assertLess(fold["last_training_target"],fold["first_target"])
        self.assertEqual(first["overall"]["common_n"],25)

    def test_missing_context_does_not_drop_row(self):
        t = trust()
        t["records"][34].pop("discharge")
        t["records"][34]["ambulance"]["over60"] = 101
        r = next(r for r in feature_rows([t]) if r["date"]==t["records"][35]["date"])
        self.assertEqual(r["context"][-4:], [0,1,0,1])
        self.assertEqual(run([t])["overall"]["common_n"],25)

    def test_aggregate_and_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            feature_rows([trust("ENG")])
        with self.assertRaises(ValueError):
            feature_rows([trust(),trust()])

    def test_missing_lag_is_not_imputed(self):
        t=trust()
        t["records"][34]["occupancy"]=None
        self.assertNotIn(t["records"][35]["date"],{r["date"] for r in feature_rows([t])})

    def test_reproducibility_and_bounds(self):
        a=run([trust(),trust("R02")])
        self.assertEqual(a,run([trust(),trust("R02")]))
        for r in a["predictions"]:
            for m in METHODS:
                self.assertTrue(0<=r["points"][m]<=100)
        self.assertEqual(sum(r["common_n"] for r in a["months"].values()),a["overall"]["common_n"])

    def test_fit_train_only_scaling(self):
        rows=feature_rows([trust()])
        train=rows[:20]
        model=fit(train,"beds")
        self.assertAlmostEqual(model[0][0],sum(r["beds"][0] for r in train)/len(train))
        self.assertTrue(0<=predict(model,rows[-1],"beds")<=100)
