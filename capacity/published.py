"""Walk-forward forecasts using only releases available at each origin."""
from datetime import date
from statistics import mean
from math import sqrt
from .core import day, snapshot
from .forecast import shift, quantile, point

METHODS = ("weekday", "latest_available", "available_mean7")

def available_point(history, target, method):
    if method == "weekday":
        return point(history, target, method)
    values = {r["observed_on"]: r["occupancy"] for r in history
              if r["occupancy"] is not None and r["observed_on"] < target}
    if not values:
        return None
    latest = max(values)
    if method == "latest_available":
        return values[latest]
    if method == "available_mean7":
        window = [values.get(shift(latest, -i)) for i in range(7)]
        return mean(window) if all(v is not None for v in window) else None
    raise ValueError("Unknown method")

def calibrated(estimate, residuals, threshold, minimum):
    result = {"point": estimate, "lower": None, "upper": None,
              "probability": None, "calibration_n": len(residuals)}
    if estimate is not None and len(residuals) >= minimum:
        clip = lambda x: max(0, min(100, x))
        result.update(lower=clip(estimate + quantile(residuals, .1)),
                      upper=clip(estimate + quantile(residuals, .9)),
                      probability=mean(clip(estimate + e) >= threshold for e in residuals))
    return result

def metrics(rows, method, threshold, alert_probability):
    pairs = [(r["actual"], r["models"][method]) for r in rows
             if r["actual"] is not None and r["models"][method]["point"] is not None]
    calibrated_pairs = [(a, p) for a, p in pairs if p["probability"] is not None]
    errors = [a - p["point"] for a, p in pairs]
    return {
        "point_n": len(pairs), "calibrated_n": len(calibrated_pairs),
        "mae_pp": mean(map(abs, errors)) if errors else None,
        "rmse_pp": sqrt(mean(e*e for e in errors)) if errors else None,
        "interval_coverage": mean(p["lower"] <= a <= p["upper"] for a,p in calibrated_pairs) if calibrated_pairs else None,
        "brier": mean((p["probability"] - (a >= threshold))**2 for a,p in calibrated_pairs) if calibrated_pairs else None,
        "tp": sum(a >= threshold and p["probability"] >= alert_probability for a,p in calibrated_pairs),
        "fp": sum(a < threshold and p["probability"] >= alert_probability for a,p in calibrated_pairs),
        "fn": sum(a >= threshold and p["probability"] < alert_probability for a,p in calibrated_pairs),
        "tn": sum(a < threshold and p["probability"] < alert_probability for a,p in calibrated_pairs),
    }

def evaluate_published(db, trust, start, end, scoring_as_of, *,
                       threshold=95, alert_probability=.5, minimum=30,
                       window=90):
    """Dates are target dates. Origin is the preceding calendar day's end.

    Freeze each point forecast at its origin. At later origins, calibrate using
    frozen forecasts whose outcomes are published by that origin, using the
    revision then available. Score against the explicit scoring vintage.
    """
    for d in (start, end, scoring_as_of):
        day(d)
    if start > end or scoring_as_of < end:
        raise ValueError("Invalid evaluation or scoring dates")
    if not 0 <= threshold <= 100 or not 0 <= alert_probability <= 1:
        raise ValueError("Invalid threshold")
    if type(window) is not int or type(minimum) is not int or not 1 <= minimum <= window:
        raise ValueError("Invalid calibration settings")
    truth = {r["observed_on"]: r for r in snapshot(db, trust, scoring_as_of)}
    frozen = {m: {} for m in METHODS}
    rows = []
    target = shift(start, -window)
    while target <= end:
        origin = shift(target, -1)
        history = snapshot(db, trust, origin)
        available = {r["observed_on"]: r["occupancy"] for r in history
                     if r["occupancy"] is not None}
        forecasts = {}
        for m in METHODS:
            old = frozen[m]
            residuals = [available[d] - p for d,p in old.items()
                         if shift(target, -window) <= d < target and d in available and p is not None]
            estimate = available_point(history, target, m)
            forecasts[m] = calibrated(estimate, residuals, threshold, minimum)
            old[target] = estimate
            expired = shift(target, -window)
            old.pop(expired, None)
        if target >= start:
            actual = truth.get(target, {})
            latest = max(available, default=None)
            rows.append({"date": target, "origin": origin,
                         "latest_available": latest,
                         "data_age_days": (date.fromisoformat(origin) - date.fromisoformat(latest)).days if latest else None,
                         "actual": actual.get("occupancy"),
                         "actual_sources": actual.get("sources", []),
                         "models": forecasts})
        target = shift(target, 1)
    common = [r for r in rows if r["actual"] is not None and
              all(p["point"] is not None for p in r["models"].values())]
    common_calibrated = [r for r in common if all(p["probability"] is not None for p in r["models"].values())]
    summarize = lambda data: {m: metrics(data, m, threshold, alert_probability) for m in METHODS}
    return {"mode": "published", "trust": trust, "start": start, "end": end,
            "scoring_as_of": scoring_as_of, "threshold": threshold,
            "alert_probability": alert_probability, "calibration_window": window,
            "minimum_calibration": minimum, "target_n": len(rows),
            "actual_n": sum(r["actual"] is not None for r in rows),
            "common_point_n": len(common), "common_calibrated_n": len(common_calibrated),
            "metrics": summarize(rows), "common_point_metrics": summarize(common),
            "common_calibrated_metrics": summarize(common_calibrated), "predictions": rows}
