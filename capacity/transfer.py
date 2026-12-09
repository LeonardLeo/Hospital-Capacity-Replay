"""Provider-disjoint, chronological transfer experiment; frozen design."""
from collections import defaultdict
from datetime import date,timedelta
from hashlib import sha256
from statistics import mean,median
from math import sqrt
from .pooled_model import feature_rows,fit,predict

KEYS=("persistence","pooled","heldout")
def assign(codes):
    if len(set(codes))!=len(codes) or "ENG" in codes:
        raise ValueError("Duplicate or national provider")
    ordered=sorted(codes,key=lambda c:(sha256(("nhs-transfer-v1:"+c).encode()).hexdigest(),c))
    return {c:i%5 for i,c in enumerate(ordered)}

def score(rows):
    common=[r for r in rows if r["actual"] is not None and all(r[k] is not None for k in KEYS)]
    grouped=defaultdict(list)
    for r in common:grouped[r["provider"]].append(r)
    def mae(rs,k):return mean(abs(r[k]-r["actual"]) for r in rs) if rs else None
    return {"n":len(common),"providers":len(grouped),
            "mae":{k:mae(common,k) for k in KEYS},
            "rmse":{k:sqrt(mean((r[k]-r["actual"])**2 for r in common)) if common else None for k in KEYS},
            "macro_mae":{k:mean(mae(rs,k) for rs in grouped.values()) if grouped else None for k in KEYS}}

def profile(t):
    start=t["evaluation"]["start"]
    rows={date.fromisoformat(r["date"]):r for r in t["records"] if r["date"]<start}
    valid=[r for r in rows.values() if r["occupancy"] is not None]
    changes=[abs(r["occupancy"]-rows[d-timedelta(days=1)]["occupancy"]) for d,r in rows.items()
             if r["occupancy"] is not None and d-timedelta(days=1) in rows
             and rows[d-timedelta(days=1)]["occupancy"] is not None]
    return {"pre_n":len(valid),"pre_open":median(r["open"] for r in valid) if valid else None,
            "pre_occupancy":mean(r["occupancy"] for r in valid) if valid else None,
            "pre_volatility":mean(changes) if changes else None}

def run(trusts,pooled):
    folds=assign([t["code"] for t in trusts])
    rows=feature_rows(trusts)
    weeks=defaultdict(list)
    for r in rows:
        if r["test"]:
            d=date.fromisoformat(r["date"])
            weeks[(d-timedelta(days=d.weekday())).isoformat()].append(r)
    originals={(r["provider"],r["date"]):r for r in pooled["predictions"]}
    if len(originals)!=len(pooled["predictions"]):raise ValueError("Duplicate pooled forecast")
    predictions,manifest=[],[]
    for week,targets in sorted(weeks.items()):
        cutoff=min(r["date"] for r in targets)
        for fold in range(5):
            test=[r for r in targets if folds[r["provider"]]==fold]
            train=[r for r in rows if r["date"]<cutoff and r["actual"] is not None and folds[r["provider"]]!=fold]
            if not test:continue
            train_codes=sorted({r["provider"] for r in train})
            heldout_codes=sorted(c for c,f in folds.items() if f==fold)
            if set(train_codes)&set(heldout_codes):raise ValueError("Provider leakage")
            days=len({r["date"] for r in train})
            model=fit(train,"beds") if days>=14 else None
            manifest.append({"week":week,"fold":fold,"first_target":cutoff,"last_training_target":max((r["date"] for r in train),default=None),
                             "training_rows":len(train),"training_dates":days,"training_providers":train_codes,
                             "excluded_providers":heldout_codes,"fit":model is not None})
            for r in test:
                original=originals[(r["provider"],r["date"])]
                if original["actual"]!=r["actual"]:raise ValueError("Outcome mismatch")
                predictions.append({"provider":r["provider"],"date":r["date"],"fold":fold,"actual":r["actual"],
                    "persistence":r["baselines"]["persistence"],"pooled":original["points"]["ridge_beds"],
                    "heldout":predict(model,r,"beds") if model else None,"fit_cutoff":cutoff})
    predictions.sort(key=lambda r:(r["date"],r["provider"]))
    overall=score(predictions)
    profiles={t["code"]:profile(t) for t in trusts}
    by_provider=[]
    for c in sorted(folds):
        s=score([r for r in predictions if r["provider"]==c])
        if not s["n"]:continue
        m=s["mae"]
        by_provider.append({"provider":c,"fold":folds[c],"n":s["n"],**profiles[c],**m,
                            "gain":m["persistence"]-m["heldout"],"pooled_gain":m["persistence"]-m["pooled"]})
    cohorts={}
    for name,selected in (("pooled_improved",[r for r in by_provider if r["pooled_gain"]>1e-10]),
                          ("pooled_worse",[r for r in by_provider if r["pooled_gain"]< -1e-10])):
        cohorts[name]={"providers":len(selected),"medians":{k:median([r[k] for r in selected if r[k] is not None]) if any(r[k] is not None for r in selected) else None
                   for k in ("pre_open","pre_occupancy","pre_volatility","persistence","pooled","heldout")}}
    return {"design":{"folds":5,"assignment":"sort SHA256(nhs-transfer-v1: + provider code), round robin",
                      "refit":"weekly expanding, entire held-out fold excluded from all training dates",
                      "features":"beds only; held-out provider historical inputs allowed",
                      "scope":"same consolidated winter, exploratory not external season"},
            "overall":overall,"improved":sum(r["gain"]>1e-10 for r in by_provider),
            "worse":sum(r["gain"]< -1e-10 for r in by_provider),
            "folds":{str(f):score([r for r in predictions if r["fold"]==f]) for f in range(5)},
            "months":{m:score([r for r in predictions if r["date"].startswith(m)]) for m in sorted({r["date"][:7] for r in predictions})},
            "profiles":cohorts,"by_provider":by_provider,"fit_manifest":manifest,"predictions":predictions}
