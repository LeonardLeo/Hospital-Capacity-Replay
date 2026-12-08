"""Calendar-aligned, as-of capacity indicators for aggregate bed observations."""
from datetime import date
from math import ceil
from statistics import mean
from .core import day
from .forecast import shift

def pressure(history, cutoff, threshold=95, days=28):
    day(cutoff)
    if not 0 < threshold <= 100 or type(days) is not int or not 1 <= days <= 366:
        raise ValueError("Invalid pressure settings")
    by_date = {}
    for row in history:
        d = day(row["observed_on"])
        if d > cutoff or d in by_date:
            raise ValueError("Future or duplicate observation")
        by_date[d] = row
    window = []
    for i in range(days-1,-1,-1):
        d = shift(cutoff,-i)
        row = by_date.get(d)
        value = row.get("occupancy") if row else None
        window.append({"date":d,"occupancy":value,
                       "quality":row["quality"] if row else "not available",
                       "beds_open":row.get("beds_open") if row else None,
                       "beds_occupied":row.get("beds_occupied") if row else None})
    valid = [r for r in window if r["occupancy"] is not None]
    latest = max(by_date,default=None)
    last = by_date.get(latest,{})
    occupancy = last.get("occupancy")
    high = [r for r in valid if r["occupancy"] >= threshold]
    run = longest = 0
    for r in window:
        run = run+1 if r["occupancy"] is not None and r["occupancy"] >= threshold else 0
        longest = max(longest,run)
    free = last["beds_open"]-last["beds_occupied"] if occupancy is not None else None
    required = max(0,ceil(last["beds_occupied"]*100/threshold)-last["beds_open"]) if occupancy is not None else None
    return {"days":days,"threshold":threshold,"valid_days":len(valid),
            "high_days":len(high),"unknown_days":days-len(valid),"longest_high_run":longest,
            "mean_occupancy":mean(r["occupancy"] for r in valid) if valid else None,
            "peak_occupancy":max((r["occupancy"] for r in valid),default=None),
            "latest_date":latest,"data_age_days":(date.fromisoformat(cutoff)-date.fromisoformat(latest)).days if latest else None,
            "latest_occupancy":occupancy,"free_beds":free,"additional_beds_at_threshold":required,
            "window":window}
