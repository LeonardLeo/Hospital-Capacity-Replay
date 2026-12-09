"""Descriptive diagnostics, retaining every scored observation.

Pre-holdout profiles do not depend on holdout outcomes. Retrospective loss
groups and extreme changes are descriptive, not rules for choosing a model.
"""
from collections import defaultdict
from statistics import mean,median
from datetime import date,timedelta

def report(daily,transfer):
    trusts={t["code"]:t for t in daily["trusts"]}
    source=daily["audit"]["beds"]
    predictions=transfer["predictions"]
    scored=[r for r in predictions if r["actual"] is not None and all(r[k] is not None for k in ("persistence","pooled","heldout"))]
    by=defaultdict(list)
    for r in scored:by[r["provider"]].append(r)
    output=[]
    for p in transfer["by_provider"]:
        code=p["provider"]
        records={r["date"]:r for r in trusts[code]["records"]}
        losses=sorted(by[code],key=lambda r:(-(abs(r["pooled"]-r["actual"])-abs(r["persistence"]-r["actual"])),r["date"]))
        worst=[]
        for r in losses[:5]:
            loss=abs(r["pooled"]-r["actual"])-abs(r["persistence"]-r["actual"])
            if loss<=0:continue
            actual=records[r["date"]]
            previous_date=(date.fromisoformat(r["date"])-timedelta(days=1)).isoformat()
            prev=records.get(previous_date,{})
            cols=source["date_columns"][r["date"]]
            row=source["source_rows"][code]
            worst.append({"date":r["date"],"actual":r["actual"],"persistence":r["persistence"],"pooled":r["pooled"],"heldout":r["heldout"],"extra_error_pp":loss,
                         "open":actual["open"],"occupied":actual["occupied"],"previous_open":prev.get("open"),"previous_occupied":prev.get("occupied"),
                         "open_cell":cols["open"]+str(row),"occupied_cell":cols["occupied"]+str(row)})
        changes=[abs(r["actual"]-r["persistence"]) for r in by[code]]
        output.append({"provider":code,"name":trusts[code]["name"],"n":p["n"],"pooled_gain":p["pooled_gain"],"heldout_gain":p["gain"],
                       "pre_n":p["pre_n"],"pre_open":p["pre_open"],"pre_occupancy":p["pre_occupancy"],"pre_volatility":p["pre_volatility"],
                       "holdout_flat_days":sum(x<1e-9 for x in changes),"holdout_large_changes":sum(x>=20 for x in changes),"largest_extra_errors":worst})
    output.sort(key=lambda r:(r["pooled_gain"],r["provider"]))
    return {"design":{"groups":"Descriptive groups defined by original pooled MAE gain after scoring",
                      "large_change_threshold_pp":20,"flat_tolerance_pp":1e-9,
                      "source":"Original Adult G&A beds worksheet; no observations removed",
                      "interpretation":"Source-recorded changes are not evidence of reporting error, operational cause or quality of care"},
            "source_file":source["file"],"source_sheet":source["sheet"],"source_sha256":source["sha256"],
            "profiles":transfer["profiles"],"providers":output}
