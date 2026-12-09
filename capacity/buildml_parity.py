"""Optional BuildML proof of equivalence to the fixed reference ridge experiment.

The main application keeps its NumPy reference. The proof uses the public
Session interface, with each training and testing membership specified outside
the library, and checks every issued scored prediction.
"""
from collections import defaultdict
from datetime import date,timedelta
from importlib.metadata import version
from pathlib import Path
import argparse
import json
import numpy as np
from .pooled_model import feature_rows, BED_FEATURES, ALPHA
from .transfer import assign

EXPECTED_VERSION="2.7.1"

def verify(trusts,pooled,transfer):
    import pandas as pd
    from sklearn.linear_model import Ridge
    from buildml import Session
    if version("buildml")!=EXPECTED_VERSION:
        raise ValueError("Unexpected BuildML version")
    rows=feature_rows(trusts)
    weeks=defaultdict(list)
    for r in rows:
        if r["test"] and r["actual"] is not None:
            d=date.fromisoformat(r["date"])
            weeks[(d-timedelta(days=d.weekday())).isoformat()].append(r)
    codes=assign([t["code"] for t in trusts])
    refs={"pooled":{(r["provider"],r["date"]):r["points"]["ridge_beds"] for r in pooled["predictions"]},
          "heldout":{(r["provider"],r["date"]):r["heldout"] for r in transfer["predictions"]}}
    results={}
    for mode in refs:
        errors=[]
        manifest=[]
        for week,targets in sorted(weeks.items()):
            # The cutoff is the beginning of the calendar week; the fixed test
            # starts on Monday. Derive it from all eligible rows, not outcomes.
            cutoff=week
            for fold in ([None] if mode=="pooled" else range(5)):
                train=[r for r in rows if r["date"]<cutoff and r["actual"] is not None and
                       (fold is None or codes[r["provider"]]!=fold)]
                test=[r for r in targets if (fold is None or codes[r["provider"]]==fold) and
                      refs[mode][r["provider"],r["date"]] is not None]
                if not test:continue
                if max(r["date"] for r in train)>=min(r["date"] for r in test):raise ValueError("Temporal overlap")
                if fold is not None and {r["provider"] for r in train}&{r["provider"] for r in test}:raise ValueError("Provider overlap")
                data=pd.DataFrame([r["beds"] for r in train+test],columns=BED_FEATURES)
                data["residual"]=[r["actual"]-r["baselines"]["persistence"] for r in train+test]
                roles={**{k:"feature" for k in BED_FEATURES},"residual":"target"}
                a,b=list(range(len(train))),list(range(len(train),len(data)))
                session=Session.ingest(data).set_roles(roles).inject_split(train_indices=a,test_indices=b)
                if list(session.split_plan.train_indices)!=a or list(session.split_plan.test_indices)!=b:
                    raise ValueError("BuildML split differs")
                session.scale(method="standard",columns=list(BED_FEATURES))
                np.testing.assert_allclose(session.scale_plan.scaler.mean_,data.iloc[a][list(BED_FEATURES)].mean().to_numpy(),rtol=1e-10,atol=1e-10)
                session.fit(Ridge(alpha=ALPHA,solver="svd"),task="regression")
                estimates=session.predict(partition="test")
                if list(estimates.index)!=b:raise ValueError("BuildML prediction order differs")
                points=np.clip(estimates.to_numpy()+np.array([r["baselines"]["persistence"] for r in test]),0,100)
                expected=np.array([refs[mode][r["provider"],r["date"]] for r in test])
                np.testing.assert_allclose(points,expected,rtol=0,atol=1e-8)
                errors.extend(np.abs(points-expected).tolist())
                manifest.append({"week":week,"fold":fold,"train_n":len(a),"test_n":len(b),"max_delta_pp":float(np.max(np.abs(points-expected)))})
        if len(errors)!=pooled["overall"]["common_n"]:raise ValueError("Parity cohort changed")
        results[mode]={"n":len(errors),"fits":len(manifest),"maximum_absolute_delta_pp":max(errors),"manifest":manifest}
    return {"buildml_version":version("buildml"),"scikit_learn_version":version("scikit-learn"),"numpy_version":version("numpy"),
            "scope":"Scored point forecast parity only; original reference engine unchanged","results":results}

def main():
    from .monthly import load as monthly
    from .winter import load as winter
    from .pooled_model import run
    from .transfer import run as transfer_run
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=Path("data"))
    p.add_argument("--output",type=Path,default=Path("results/buildml-parity.json"))
    a=p.parse_args()
    d=winter(a.data/"nhs_data_2",monthly(a.data))
    pooled=run(d["trusts"])
    transfer=transfer_run(d["trusts"],pooled)
    report=verify(d["trusts"],pooled,transfer)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print("BuildML parity:",json.dumps({k:{x:y for x,y in v.items() if x!="manifest"} for k,v in report["results"].items()}))

if __name__=="__main__":main()
