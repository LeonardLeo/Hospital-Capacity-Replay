import unittest
from capacity.cohort import summarize, METHODS

def provider(code,actuals,errors):
    dates=["2026-01-12","2026-01-13","2026-01-14"]
    rows=[]
    for i,a in enumerate(actuals):
        models={}
        for m in METHODS:
            point=None if errors[i] is None or a is None else a+errors[i]
            models[m]={"point":point,"probability":.6 if point is not None else None,
                       "lower":point-10 if point is not None else None,"upper":point+10 if point is not None else None}
        rows.append({"date":dates[i],"actual":a,"models":models})
    return {"code":code,"evaluation":{"start":dates[0],"end":dates[-1],"predictions":rows},
            "records":[{"date":r["date"],"quality":"valid" if r["actual"] is not None else "missing"} for r in rows]}

class CohortTests(unittest.TestCase):
    def test_macro_and_micro_denominators(self):
        a=provider("A",[90,90,90],[1,1,1])
        b=provider("B",[95,None,None],[5,None,None])
        r=summarize([a,b])
        self.assertEqual(r["target_n"],6)
        self.assertEqual(r["common_n"],4)
        self.assertEqual(r["metrics"]["weekday"]["pooled_mae"],2)
        self.assertEqual(r["metrics"]["weekday"]["macro_mae"],3)
    def test_unscored_forecasts_still_issued(self):
        a=provider("A",[90,None,95],[0,None,0])
        a["evaluation"]["predictions"][1]["models"]["weekday"]["point"]=90
        r=summarize([a])
        self.assertEqual(r["target_n"],3)
        self.assertEqual(r["common_n"],2)
        self.assertEqual(r["metrics"]["weekday"]["issued"],3)
        self.assertEqual(r["metrics"]["weekday"]["tp"],1)
        self.assertEqual(r["metrics"]["weekday"]["fp"],1)
    def test_empty(self):
        r=summarize([])
        self.assertIsNone(r["metrics"]["weekday"]["pooled_mae"])
        self.assertEqual(r["common_n"],0)
