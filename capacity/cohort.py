"""Matched-sample evaluation across providers, not a hospital league table."""
from collections import Counter
from statistics import mean
from math import sqrt

METHODS=("persistence","weekday","mean7")

def summarize(trusts,threshold=95):
    target_n=actual_n=common_n=common_cal_n=0
    aggregate={m:{"issued":0,"abs_errors":[],"sq_errors":[],"provider_mae":[],
                  "covered":[],"brier":[],"tp":0,"fp":0,"fn":0,"tn":0} for m in METHODS}
    quality_by_day={}
    included_providers=0
    for t in trusts:
        e=t["evaluation"]
        rows=[r for r in e["predictions"] if e["start"]<=r["date"]<=e["end"]]
        target_n+=len(rows)
        actual_n+=sum(r["actual"] is not None for r in rows)
        common=[r for r in rows if r["actual"] is not None and all(r["models"][m]["point"] is not None for m in METHODS)]
        calibrated=[r for r in common if all(r["models"][m]["probability"] is not None for m in METHODS)]
        common_n+=len(common)
        common_cal_n+=len(calibrated)
        included_providers+=bool(common)
        for m in METHODS:
            a=aggregate[m]
            a["issued"]+=sum(r["models"][m]["point"] is not None for r in rows)
            errors=[abs(r["actual"]-r["models"][m]["point"]) for r in common]
            a["abs_errors"].extend(errors)
            a["sq_errors"].extend(x*x for x in errors)
            if errors:a["provider_mae"].append(mean(errors))
            for r in calibrated:
                p=r["models"][m]
                event=r["actual"]>=threshold
                alert=p["probability"]>=.5
                a["covered"].append(p["lower"]<=r["actual"]<=p["upper"])
                a["brier"].append((p["probability"]-event)**2)
                a["tp" if alert and event else "fp" if alert else "fn" if event else "tn"]+=1
        for r in t["records"]:
            quality_by_day.setdefault(r["date"],Counter())[r["quality"]]+=1
    metrics={}
    for m,a in aggregate.items():
        metrics[m]={"issued":a["issued"],"issuance_rate":a["issued"]/target_n if target_n else None,
                    "pooled_mae":mean(a["abs_errors"]) if a["abs_errors"] else None,
                    "pooled_rmse":sqrt(mean(a["sq_errors"])) if a["sq_errors"] else None,
                    "macro_mae":mean(a["provider_mae"]) if a["provider_mae"] else None,
                    "coverage":mean(a["covered"]) if a["covered"] else None,
                    "brier":mean(a["brier"]) if a["brier"] else None,
                    **{k:a[k] for k in ("tp","fp","fn","tn")}}
    return {"providers":len(trusts),"providers_with_common_dates":included_providers,
            "target_n":target_n,"actual_n":actual_n,"common_n":common_n,"common_calibrated_n":common_cal_n,
            "metrics":metrics,"quality_by_day":{d:dict(v) for d,v in sorted(quality_by_day.items())}}
