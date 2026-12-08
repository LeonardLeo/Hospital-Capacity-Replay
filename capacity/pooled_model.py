"""Fixed-design, pooled residual ridge forecasting on consolidated observations.

Weekly refits use targets strictly before the first target in each forecast week.
Inputs are lagged by at least one day. This is not a publication-aware model.
"""
from collections import defaultdict
from datetime import date, timedelta
from math import cos, sin, tau, sqrt
from statistics import mean
import numpy as np

BASELINES = ("persistence", "weekday", "mean7")
METHODS = (*BASELINES, "ridge_beds", "ridge_context")
BED_FEATURES = ("lag1", "lag2", "lag7", "mean7", "lag1_minus_lag2",
                "previous_open_beds_per_1000", "weekday_sin", "weekday_cos")
CONTEXT_FEATURES = ("remaining_per_100_open", "remaining_missing",
                    "handover_over60_pct", "handover_missing")
ALPHA = 100.0


def feature_rows(trusts):
    rows = []
    seen = set()
    for t in trusts:
        code = t["code"]
        if code == "ENG" or code in seen:
            raise ValueError("National aggregate or duplicate provider not allowed")
        seen.add(code)
        records = {date.fromisoformat(r["date"]): r for r in t["records"]}
        if len(records) != len(t["records"]):
            raise ValueError("Duplicate observation date")
        predictions = {r["date"]: r for r in t["evaluation"]["predictions"]}
        for day in sorted(records):
            ds = day.isoformat()
            previous = [records.get(day - timedelta(days=i), {}) for i in range(1, 8)]
            lag = [r.get("occupancy") for r in previous]
            if any(v is None for v in lag):
                continue
            p = predictions[ds]
            baseline = {m: p["models"][m]["point"] for m in BASELINES}
            if any(v is None for v in baseline.values()):
                continue
            last = previous[0]
            open_beds = last.get("open")
            if open_beds is None or open_beds <= 0:
                continue
            phase = tau * day.weekday() / 7
            bed = [lag[0], lag[1], lag[6], mean(lag), lag[0]-lag[1],
                   open_beds / 1000, sin(phase), cos(phase)]
            remaining = (last.get("discharge") or {}).get("remaining")
            remaining_ok = remaining is not None and remaining >= 0
            amb = last.get("ambulance") or {}
            known, over, total = amb.get("known"), amb.get("over60"), amb.get("all")
            ambulance_ok = (known is not None and known > 0 and over is not None and
                            total is not None and 0 <= over <= known <= total)
            ctx = [100*remaining/open_beds if remaining_ok else 0, int(not remaining_ok),
                   100*over/known if ambulance_ok else 0, int(not ambulance_ok)]
            rows.append({"provider": code, "date": ds, "actual": records[day].get("occupancy"),
                         "baselines": baseline, "beds": bed, "context": bed+ctx,
                         "remaining_available": remaining_ok, "ambulance_available": ambulance_ok,
                         "test": t["evaluation"]["start"] <= ds <= t["evaluation"]["end"]})
    return sorted(rows, key=lambda r: (r["date"], r["provider"]))


def fit(train, feature, alpha=ALPHA):
    if not train:
        raise ValueError("No training rows")
    x = np.asarray([r[feature] for r in train], dtype=float)
    y = np.asarray([r["actual"] - r["baselines"]["persistence"] for r in train])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    z = (x-center)/scale
    intercept = float(y.mean())
    coef = np.linalg.solve(z.T @ z + alpha*np.eye(z.shape[1]), z.T @ (y-intercept))
    return center, scale, intercept, coef


def predict(model, row, feature):
    center, scale, intercept, coef = model
    adjustment = intercept + float(((np.asarray(row[feature])-center)/scale) @ coef)
    return max(0., min(100., row["baselines"]["persistence"] + adjustment))


def score(rows):
    common = [r for r in rows if r["actual"] is not None and
              all(r["points"].get(m) is not None for m in METHODS)]
    result = {}
    for m in METHODS:
        errors = [r["points"][m]-r["actual"] for r in common]
        by_provider = defaultdict(list)
        for r, e in zip(common, errors):
            by_provider[r["provider"]].append(abs(e))
        high = [abs(e) for r,e in zip(common, errors) if r["actual"] >= 95]
        result[m] = {"mae": mean(map(abs, errors)) if errors else None,
                     "rmse": sqrt(mean(e*e for e in errors)) if errors else None,
                     "bias": mean(errors) if errors else None,
                     "macro_mae": mean(mean(v) for v in by_provider.values()) if by_provider else None,
                     "high_mae": mean(high) if high else None,
                     "issued": sum(r["points"].get(m) is not None for r in rows)}
    return {"common_n": len(common), "eligible_feature_rows": len(rows),
            "providers": len({r["provider"] for r in common}),
            "high_n": sum(r["actual"] >= 95 for r in common),
            "context_available": {k: sum(r[k] for r in common)
                                  for k in ("remaining_available", "ambulance_available")},
            "metrics": result}


def run(trusts):
    rows = feature_rows(trusts)
    test = [r for r in rows if r["test"]]
    weeks = defaultdict(list)
    for r in test:
        d = date.fromisoformat(r["date"])
        weeks[(d-timedelta(days=d.weekday())).isoformat()].append(r)
    results, manifest = [], []
    for week, targets in sorted(weeks.items()):
        cutoff = min(r["date"] for r in targets)
        train = [r for r in rows if r["date"] < cutoff and r["actual"] is not None]
        if len({r["date"] for r in train}) < 14:
            models = {}
        else:
            models = {m: fit(train, f) for m,f in (("ridge_beds","beds"),("ridge_context","context"))}
        manifest.append({"week": week, "first_target": cutoff,
                         "last_training_target": max((r["date"] for r in train), default=None),
                         "training_rows": len(train), "training_dates": len({r["date"] for r in train}),
                         "fit": bool(models)})
        for r in targets:
            points = dict(r["baselines"])
            for m,f in (("ridge_beds","beds"),("ridge_context","context")):
                points[m] = predict(models[m],r,f) if m in models else None
            results.append({k:r[k] for k in ("provider","date","actual","remaining_available","ambulance_available")} |
                           {"points": points, "fit_cutoff": cutoff})
    months = sorted({r["date"][:7] for r in results})
    return {"design": {"alpha": ALPHA, "minimum_training_dates": 14, "refit": "weekly expanding",
                       "target": "next-day occupancy minus persistence", "bed_features": BED_FEATURES,
                       "context_features": CONTEXT_FEATURES, "vintage": "retrospective consolidated",
                       "missing_context": "zero fill with explicit availability flags",
                       "fixed_exploratory": True},
            "overall": score(results), "months": {m:score([r for r in results if r["date"].startswith(m)]) for m in months},
            "complete_context": score([r for r in results if r["remaining_available"] and r["ambulance_available"]]),
            "fit_manifest": manifest, "predictions": results}
