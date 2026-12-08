"""Paired error sensitivity on the frozen consolidated-winter predictions.

Positive differences mean the candidate has smaller absolute error. Whole
provider clusters and contiguous calendar-date blocks are resampled separately.
Neither interval is a guarantee about future winters or unseen hospitals.
"""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean
import numpy as np

COMPARISONS = (("ridge_beds", "persistence"), ("ridge_context", "ridge_beds"))


def matched(rows):
    seen = set()
    out = []
    for r in rows:
        key = (r["provider"], r["date"])
        if key in seen:
            raise ValueError("Duplicate provider-date forecast")
        seen.add(key)
        if r["provider"] == "ENG":
            raise ValueError("National aggregate not eligible")
        date.fromisoformat(r["date"])
        if r["actual"] is not None and all(r["points"].get(k) is not None for k in
                                          ("persistence", "ridge_beds", "ridge_context")):
            out.append(r)
    return sorted(out, key=lambda r: (r["date"], r["provider"]))


def groups(rows, candidate, reference, key):
    result = defaultdict(list)
    for r in rows:
        a = r["actual"]
        result[r[key]].append(abs(r["points"][reference]-a)-abs(r["points"][candidate]-a))
    return result


def interval(draws):
    if not len(draws):
        return None
    lo, hi = np.quantile(draws, [.025, .975])
    return {"lower": float(lo), "upper": float(hi),
            "positive_fraction": float(np.mean(np.asarray(draws)>0))}


def cluster_bootstrap(g, rng, n):
    if len(g)<2:
        return None
    values = np.array([(sum(v),len(v)) for _,v in sorted(g.items())], dtype=float)
    ids = rng.integers(0,len(values),size=(n,len(values)))
    sampled = values[ids].sum(axis=1)
    return interval(sampled[:,0]/sampled[:,1])


def calendar_bootstrap(g, rng, n, length):
    if not g:
        return None
    first,last = date.fromisoformat(min(g)),date.fromisoformat(max(g))
    days = (last-first).days+1
    if days<2*length:
        return None
    # Preserve the cross-provider dependence within each sampled calendar day.
    # Use non-circular moving blocks, truncate the last block to the horizon.
    values = np.array([(sum(g.get((first+timedelta(days=i)).isoformat(),[])),
                        len(g.get((first+timedelta(days=i)).isoformat(),[]))) for i in range(days)],dtype=float)
    blocks=(days+length-1)//length
    starts=rng.integers(0,days-length+1,size=(n,blocks))
    ids=(starts[:,:,None]+np.arange(length)).reshape(n,-1)[:,:days]
    sampled=values[ids].sum(axis=1)
    good=sampled[:,1]>0
    return interval(sampled[good,0]/sampled[good,1])


def compare(rows, candidate, reference, n=2000, seed=20261208):
    if n<100:
        raise ValueError("At least 100 resamples required")
    by_provider=groups(rows,candidate,reference,"provider")
    by_date=groups(rows,candidate,reference,"date")
    delta=[v for values in by_provider.values() for v in values]
    total=sum(delta)
    provider_results=[]
    for code,values in sorted(by_provider.items()):
        selected=[r for r in rows if r["provider"]==code]
        a=mean(abs(r["actual"]-r["points"][reference]) for r in selected)
        b=mean(abs(r["actual"]-r["points"][candidate]) for r in selected)
        provider_results.append({"provider":code,"n":len(values),"reference_mae":a,
                                 "candidate_mae":b,"gain_pp":a-b,
                                 "leave_one_out_gain_pp":(total-sum(values))/(len(delta)-len(values))
                                 if len(delta)>len(values) else None})
    provider_means=[mean(v) for v in by_provider.values()]
    lopo=[p["leave_one_out_gain_pp"] for p in provider_results if p["leave_one_out_gain_pp"] is not None]
    gains=[p["gain_pp"] for p in provider_results]
    rng=np.random.default_rng(seed)
    return {"candidate":candidate,"reference":reference,"n":len(delta),
            "providers":len(by_provider),"gain_pp":mean(delta) if delta else None,
            "equal_provider_gain_pp":mean(provider_means) if provider_means else None,
            "provider_improved":sum(x>1e-10 for x in gains),
            "provider_worse":sum(x< -1e-10 for x in gains),
            "provider_tied":sum(abs(x)<=1e-10 for x in gains),
            "daily_wins":sum(x>1e-10 for x in delta),"daily_losses":sum(x< -1e-10 for x in delta),
            "daily_ties":sum(abs(x)<=1e-10 for x in delta),
            "provider_cluster":cluster_bootstrap(by_provider,rng,n),
            "date_blocks":{str(k):calendar_bootstrap(by_date,rng,n,k) for k in (7,14)},
            "leave_one_provider_out":{"min":min(lopo) if lopo else None,"max":max(lopo) if lopo else None},
            "by_provider":provider_results,
            "by_date":[{"date":k,"n":len(v),"gain_pp":mean(v)} for k,v in sorted(by_date.items())]}


def report(predictions, n=2000):
    rows=matched(predictions)
    complete=[r for r in rows if r["remaining_available"] and r["ambulance_available"]]
    return {"design":{"resamples":n,"seed":20261208,"interval":"95% percentile sensitivity interval",
                     "date_block_lengths":[7,14],"direction":"reference MAE minus candidate MAE",
                     "scope":"conditional on frozen forecasts from this consolidated winter; no external validation"},
            "overall":{c+"__"+r:compare(rows,c,r,n=n) for c,r in COMPARISONS},
            "complete_context":{c+"__"+r:compare(complete,c,r,n=n) for c,r in COMPARISONS}}
