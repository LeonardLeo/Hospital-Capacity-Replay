import unittest
from copy import deepcopy
from unittest.mock import patch
from test_pooled_model import trust
from capacity.pooled_model import run as pooled_run
from capacity.transfer import assign, run, score, profile
from capacity.failure_analysis import report as failure_report

class TransferTests(unittest.TestCase):
    def fixture(self):
        return [trust("R"+str(i).zfill(2)) for i in range(10)]

    def test_assignment_deterministic_balanced_and_excludes_national(self):
        codes=[t["code"] for t in self.fixture()]
        self.assertEqual(assign(codes),assign(list(reversed(codes))))
        self.assertEqual(sorted(list(assign(codes).values())),[0,0,1,1,2,2,3,3,4,4])
        with self.assertRaises(ValueError):assign(codes+["ENG"])
        with self.assertRaises(ValueError):assign(codes+codes)

    def test_actual_fit_excludes_all_heldout_providers_and_future_dates(self):
        from capacity.pooled_model import fit
        trusts=self.fixture()
        calls=[]
        def audited_fit(train,feature):
            calls.append((set(r["provider"] for r in train),max(r["date"] for r in train)))
            return fit(train,feature)
        with patch("capacity.transfer.fit",side_effect=audited_fit):
            result=run(trusts,pooled_run(trusts))
        fitted=[m for m in result["fit_manifest"] if m["fit"]]
        self.assertEqual(len(calls),len(fitted))
        for (codes,last),m in zip(calls,fitted):
            self.assertFalse(codes & set(m["excluded_providers"]))
            self.assertEqual(codes,set(m["training_providers"]))
            self.assertLess(last,m["first_target"])
        self.assertEqual(result["overall"]["n"],250)
        self.assertEqual(sum(f["n"] for f in result["folds"].values()),250)
        self.assertEqual(result["overall"]["providers"],10)

    def test_heldout_training_targets_cannot_affect_heldout_predictions(self):
        trusts=self.fixture()
        before=run(trusts,pooled_run(trusts))
        assignment=assign([t["code"] for t in trusts])
        fold=assignment[trusts[0]["code"]]
        changed=deepcopy(trusts)
        for t in changed:
            if assignment[t["code"]]==fold:
                # Change the last target outcome only, not its historical inputs.
                t["records"][-1]["occupancy"]=1.0
        after=run(changed,pooled_run(changed))
        a=[r["heldout"] for r in before["predictions"] if r["fold"]==fold]
        b=[r["heldout"] for r in after["predictions"] if r["fold"]==fold]
        self.assertEqual(a,b)

    def test_profile_only_uses_pre_holdout_records(self):
        t=trust()
        original=profile(t)
        for r in t["records"]:
            if r["date"]>=t["evaluation"]["start"]:
                r["occupancy"]=1
                r["open"]=10
        self.assertEqual(profile(t),original)

    def test_missing_outcome_and_point_are_not_scored(self):
        rows=[{"provider":"R01","actual":90,"persistence":89,"pooled":88,"heldout":90},
              {"provider":"R01","actual":None,"persistence":89,"pooled":88,"heldout":90},
              {"provider":"R02","actual":90,"persistence":89,"pooled":88,"heldout":None}]
        self.assertEqual(score(rows)["n"],1)
        self.assertEqual(score(rows)["mae"]["heldout"],0)
        self.assertIsNone(score([])["mae"]["heldout"])

    def test_failure_trace_preserves_published_values_and_coordinates(self):
        t=trust("R01")
        day=t["records"][-1]["date"]
        actual=t["records"][-1]["occupancy"]
        for r in t["records"]:
            r["occupied"]=int(r["open"]*r["occupancy"]/100)
        daily={"trusts":[dict(t,name="Test")],"audit":{"beds":{"file":"source.xlsx","sheet":"Adult G&A beds",
              "sha256":"test","date_columns":{day:{"open":"AB","occupied":"AC"}},"source_rows":{"R01":12}}}}
        p={"provider":"R01","n":1,"pooled_gain":-10,"gain":-8,**profile(t)}
        transfer={"predictions":[{"provider":"R01","date":day,"actual":actual,"persistence":actual,
                 "pooled":actual-10,"heldout":actual-8}],"by_provider":[p],"profiles":{}}
        r=failure_report(daily,transfer)["providers"][0]["largest_extra_errors"][0]
        self.assertEqual(r["open_cell"],"AB12")
        self.assertEqual(r["occupied_cell"],"AC12")
        self.assertEqual(r["occupied"],t["records"][-1]["occupied"])
        self.assertEqual(r["extra_error_pp"],10)
