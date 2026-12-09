"""Paired retrospective diagnostics and a prequential baseline selector.

All candidate choices use only outcomes strictly earlier than the target date.
This is a consolidated-data experiment, not a publication-vintage backtest.
"""
from collections import defaultdict
from datetime import date, timedelta
from math import sqrt
from statistics import mean

METHODS = ("persistence", "weekday", "mean7")
CANDIDATES = (*METHODS, "adaptive28")


def evaluate_provider(trust):
    evaluation = trust["evaluation"]
    rows = sorted(evaluation["predictions"], key=lambda r: r["date"])
    if len({r["date"] for r in rows}) != len(rows):
        raise ValueError("Duplicate prediction date")
    history = []
    scored = []
    for row in rows:
        day = date.fromisoformat(row["date"])
        actual = row["actual"]
        points = {m: row["models"][m]["point"] for m in METHODS}
        prior = [e for d, e in history if day - timedelta(days=28) <= d < day]
        choice = min(METHODS, key=lambda m: mean(e[m] for e in prior)) if len(prior) >= 14 else "persistence"
        points["adaptive28"] = points[choice]
        if evaluation["start"] <= row["date"] <= evaluation["end"]:
            scored.append({"date": row["date"], "provider": trust["code"],
                           "actual": actual, "points": points, "selected": choice,
                           "selection_n": len(prior)})
        # Append only AFTER issuing the candidate forecast. Match all three
        # component baselines on the same earlier dates, including missingness.
        if actual is not None and all(points[m] is not None for m in METHODS):
            history.append((day, {m: abs(actual - points[m]) for m in METHODS}))
    return scored


def metrics(rows):
    common = [r for r in rows if r["actual"] is not None and
              all(r["points"][m] is not None for m in CANDIDATES)]
    output = {}
    for m in CANDIDATES:
        errors = [r["points"][m] - r["actual"] for r in common]
        by_provider = defaultdict(list)
        for r, error in zip(common, errors):
            by_provider[r["provider"]].append(abs(error))
        output[m] = {
            "issued": sum(r["points"][m] is not None for r in rows),
            "mae": mean(map(abs, errors)) if errors else None,
            "rmse": sqrt(mean(e * e for e in errors)) if errors else None,
            "bias": mean(errors) if errors else None,
            "macro_mae": mean(mean(e) for e in by_provider.values()) if by_provider else None,
            "high_occupancy_mae": mean(abs(e) for r, e in zip(common, errors) if r["actual"] >= 95)
                if any(r["actual"] >= 95 for r in common) else None,
        }
    wins = sum(abs(r["points"]["adaptive28"] - r["actual"]) <
               abs(r["points"]["persistence"] - r["actual"]) for r in common)
    losses = sum(abs(r["points"]["adaptive28"] - r["actual"]) >
                 abs(r["points"]["persistence"] - r["actual"]) for r in common)
    return {"target_n": len(rows), "common_n": len(common),
            "high_occupancy_n": sum(r["actual"] >= 95 for r in common),
            "providers": len({r["provider"] for r in common}), "metrics": output,
            "adaptive_vs_persistence": {"wins": wins, "losses": losses,
                                        "ties": len(common) - wins - losses}}


def report(trusts):
    if len({t["code"] for t in trusts}) != len(trusts):
        raise ValueError("Duplicate provider")
    rows = [r for t in trusts for r in evaluate_provider(t)]
    months = sorted({r["date"][:7] for r in rows})
    return {"design": {"window_days": 28, "minimum_common_history": 14,
                       "fallback": "persistence", "tie_break": list(METHODS),
                       "vintage": "retrospective consolidated",
                       "candidate_has_probability": False},
            "overall": metrics(rows),
            "by_month": {m: metrics([r for r in rows if r["date"].startswith(m)]) for m in months},
            "by_provider": {t["code"]: metrics([r for r in rows if r["provider"] == t["code"]])
                            for t in trusts},
            "choices": {m: sum(r["selected"] == m for r in rows) for m in METHODS}}
