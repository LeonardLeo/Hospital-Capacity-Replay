"""Prequential empirical uncertainty for the five frozen point forecasts.

Use only earlier common scored holdout dates, never fitted residuals or same-day
outcomes from other providers. A provider-specific window is preferred when
sufficient, otherwise the same-date-safe pooled window is used for all methods.
"""
from collections import defaultdict, deque
from datetime import date, timedelta
from statistics import mean
import numpy as np
from .pooled_model import METHODS

WINDOW=28
MIN_DATES=14
MIN_POOLED=200
THRESHOLD=95.0
ALERT=.5


def rank_interval(point, sorted_errors):
    """Conservative finite-sample equal-tail ranks; no exchangeability claim."""
    n=len(sorted_errors)
    if n==0:
        raise ValueError("Empty residual sample")
    lower_rank=(n+1)//10
    upper_rank=(9*(n+1)+9)//10
    lower=0.0 if lower_rank==0 else float(np.clip(point+sorted_errors[lower_rank-1],0,100))
    upper=100.0 if upper_rank>n else float(np.clip(point+sorted_errors[upper_rank-1],0,100))
    return lower,upper


def calibrate(predictions, window=WINDOW, min_dates=MIN_DATES, min_pooled=MIN_POOLED):
    if not 1<=min_dates<=window or min_pooled<1:
        raise ValueError("Invalid calibration window")
    days=defaultdict(list)
    seen=set()
    for r in predictions:
        key=(r["provider"],r["date"])
        if key in seen or r["provider"]=="ENG":
            raise ValueError("Duplicate or national provider-date")
        seen.add(key)
        days[date.fromisoformat(r["date"])].append(r)
    history=deque()
    output=[]
    for day,rows in sorted(days.items()):
        while history and history[0][0]<day-timedelta(days=window):
            history.popleft()
        pool=[r for _,batch in history for r in batch]
        provider=defaultdict(list)
        for r in pool:
            provider[r["provider"]].append(r)
        def residuals(sample):
            return {m:np.sort(np.asarray([r["actual"]-r["points"][m] for r in sample],dtype=float)) for m in METHODS}
        pooled_ok=len(history)>=min_dates and len(pool)>=min_pooled
        pooled=residuals(pool) if pooled_ok else None
        local={}
        for r in sorted(rows,key=lambda r:r["provider"]):
            code=r["provider"]
            sample=provider[code]
            common_points=all(r["points"].get(m) is not None for m in METHODS)
            source="unavailable"
            arrays=None
            if common_points and len(sample)>=min_dates:
                if code not in local:
                    local[code]=residuals(sample)
                arrays=local[code]
                source="provider"
            elif common_points and pooled_ok:
                arrays=pooled
                source="pooled"
            estimates={}
            if arrays is not None:
                for m in METHODS:
                    point=r["points"][m]
                    errors=arrays[m]
                    lower,upper=np.quantile(errors,[.1,.9])
                    # For 0 < threshold <= 100, clipping does not change
                    # whether a simulated value crosses the threshold.
                    probability=(len(errors)-np.searchsorted(errors,THRESHOLD-point,side="left"))/len(errors)
                    rank_lower,rank_upper=rank_interval(point,errors)
                    estimates[m]={"rank_lower":rank_lower,"rank_upper":rank_upper,"lower":float(np.clip(point+lower,0,100)),
                                  "upper":float(np.clip(point+upper,0,100)),
                                  "probability":float(probability)}
            output.append({"provider":code,"date":r["date"],"actual":r["actual"],
                           "points":r["points"],"calibration":source,
                           "calibration_n":len(arrays[METHODS[0]]) if arrays is not None else 0,
                           "calibration_last_date":(sample[-1]["date"] if source=="provider" else history[-1][0].isoformat()) if arrays is not None else None,
                           "models":estimates})
        # Add this entire day only after every provider forecast is issued.
        batch=[r for r in rows if r["actual"] is not None and all(r["points"].get(m) is not None for m in METHODS)]
        if batch:
            history.append((day,batch))
    return output


def score(rows):
    scored=[r for r in rows if r["actual"] is not None and all(m in r["models"] for m in METHODS)]
    metrics={}
    for m in METHODS:
        pairs=[(r["actual"],r["models"][m]) for r in scored]
        bins=[[] for _ in range(10)]
        for a,p in pairs:
            bins[min(9,int(p["probability"]*10))].append((p["probability"],a>=THRESHOLD))
        tp=sum(a>=THRESHOLD and p["probability"]>=ALERT for a,p in pairs)
        fp=sum(a<THRESHOLD and p["probability"]>=ALERT for a,p in pairs)
        fn=sum(a>=THRESHOLD and p["probability"]<ALERT for a,p in pairs)
        tn=len(pairs)-tp-fp-fn
        metrics[m]={"coverage":mean(p["lower"]<=a<=p["upper"] for a,p in pairs) if pairs else None,
                    "mean_width_pp":mean(p["upper"]-p["lower"] for _,p in pairs) if pairs else None,
                    "rank_coverage":mean(p["rank_lower"]<=a<=p["rank_upper"] for a,p in pairs) if pairs else None,
                    "rank_mean_width_pp":mean(p["rank_upper"]-p["rank_lower"] for _,p in pairs) if pairs else None,
                    "rank_interval_score":mean((p["rank_upper"]-p["rank_lower"])+10*max(p["rank_lower"]-a,0)+10*max(a-p["rank_upper"],0) for a,p in pairs) if pairs else None,
                    "brier":mean((p["probability"]-(a>=THRESHOLD))**2 for a,p in pairs) if pairs else None,
                    "interval_score":mean((p["upper"]-p["lower"])+10*max(p["lower"]-a,0)+10*max(a-p["upper"],0) for a,p in pairs) if pairs else None,
                    "tp":tp,"fp":fp,"fn":fn,"tn":tn,
                    "sensitivity":tp/(tp+fn) if tp+fn else None,
                    "specificity":tn/(tn+fp) if tn+fp else None,
                    "reliability":[{"bin":i,"n":len(b),"mean_probability":mean(x for x,_ in b) if b else None,
                                    "observed_frequency":mean(y for _,y in b) if b else None} for i,b in enumerate(bins)]}
    return {"eligible_n":len(rows),"issued_n":sum(bool(r["models"]) for r in rows),"common_n":len(scored),
            "providers":len({r["provider"] for r in scored}),"events":sum(r["actual"]>=THRESHOLD for r in scored),
            "provider_calibrated":sum(r["calibration"]=="provider" for r in scored),
            "pooled_calibrated":sum(r["calibration"]=="pooled" for r in scored),
            "first_scored":min((r["date"] for r in scored),default=None),
            "last_scored":max((r["date"] for r in scored),default=None),"metrics":metrics}


def report(predictions):
    rows=calibrate(predictions)
    months=sorted({r["date"][:7] for r in rows})
    return {"design":{"window_days":WINDOW,"min_prior_dates":MIN_DATES,"min_pooled_rows":MIN_POOLED,
                      "interval_nominal":.8,"rank_alternative":"equal-tail order statistics at floor((n+1)/10) and ceil(9*(n+1)/10); support bounds if unavailable; exploratory after observing undercoverage","event_threshold":THRESHOLD,"alert_probability":ALERT,
                      "residual_source":"earlier common scored holdout predictions only",
                      "scope":"retrospective consolidated observations, not publication-vintage forecasts"},
            "overall":score(rows),"months":{m:score([r for r in rows if r["date"].startswith(m)]) for m in months},
            "predictions":rows}
