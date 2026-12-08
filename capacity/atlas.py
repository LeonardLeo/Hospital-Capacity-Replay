"""Build a self-contained browser research atlas from local NHS sources."""
import argparse
import json
import csv
from pathlib import Path
from .monthly import load as load_monthly
from .winter import load as load_winter
from .verify_source import verify
from .diagnostics import report as diagnostics_report
from .verify_context import verify_context
from .pooled_model import run as run_pooled
from .robustness import report as robust_report
from .uncertainty import report as uncertainty_report
from .verify_research import verify_research
from .transfer import run as run_transfer
from .failure_analysis import report as failure_report
from .additional_sources import load as load_additional

ROOT=Path(__file__).resolve().parents[1]

def portable_provenance(value, data_root):
    """Keep source references portable after all filesystem-based checks pass."""
    root=Path(data_root).resolve()
    def walk(node):
        if isinstance(node,dict):
            for key,item in node.items():
                if key in ("file","source","source_file") and isinstance(item,str):
                    try:
                        relative=Path(item).resolve().relative_to(root)
                    except ValueError:
                        continue
                    node[key]="data/"+relative.as_posix()
                else:
                    walk(item)
        elif isinstance(node,list):
            for item in node:
                walk(item)
    walk(value)
    return value


def build(data_root,output,monthly_only=False):
    monthly=load_monthly(data_root)
    daily=None if monthly_only else load_winter(data_root/"nhs_data_2",monthly)
    if daily:
        verify(monthly,daily)
        daily["context_verification"] = verify_context(daily)
        daily["diagnostics"] = diagnostics_report(daily["trusts"])
        pooled = run_pooled(daily["trusts"])
        if pooled["overall"]["common_n"] != daily["cohort"]["common_n"]:
            raise ValueError("Pooled model changed the matched comparison sample")
        daily["pooled_model"] = {k:v for k,v in pooled.items() if k != "predictions"}
        daily["robustness"] = robust_report(pooled["predictions"])
        uncertainty = uncertainty_report(pooled["predictions"])
        verify_research(pooled,daily["robustness"],uncertainty)
        daily["uncertainty"] = {k:v for k,v in uncertainty.items() if k != "predictions"}
        transfer = run_transfer(daily["trusts"],pooled)
        if transfer["overall"]["n"] != pooled["overall"]["common_n"]:
            raise ValueError("Transfer experiment changed the matched cohort")
        if abs(transfer["overall"]["mae"]["heldout"]-1.6471583352204175)>1e-9 or (transfer["improved"],transfer["worse"])!=(108,23):
            raise ValueError("Transfer results differ from independent calculations")
        for fold,expected in zip(range(5),(2071,2002,2079,1984,1897)):
            if transfer["folds"][str(fold)]["n"]!=expected:
                raise ValueError("Transfer fold cohort changed")
        daily["transfer"] = {k:v for k,v in transfer.items() if k not in ("predictions","fit_manifest")}
        daily["failure_analysis"] = failure_report(daily,transfer)
        daily["additional_sources"] = load_additional(data_root/"nhs_data_2",daily)
        if daily["robustness"]["overall"]["ridge_beds__persistence"]["n"] != pooled["overall"]["common_n"]:
            raise ValueError("Paired robustness sample differs from point experiment")
        if daily["diagnostics"]["overall"]["common_n"] != daily["cohort"]["common_n"]:
            raise ValueError("Diagnostics changed the matched comparison sample")
    payload=portable_provenance({"monthly":monthly,"daily":daily},data_root)
    out=Path(output)
    out.parent.mkdir(parents=True,exist_ok=True)
    template=(ROOT/"web/atlas.html").read_text(encoding="utf-8")
    js=(ROOT/"web/atlas.js").read_text(encoding="utf-8")
    out.write_text(template.replace("__DATA__",json.dumps(payload,allow_nan=False,separators=(",",":")).replace("<","\\u003c")).replace("__SCRIPT__",js),encoding="utf-8")
    print("Monthly:",json.dumps(monthly["summary"]))
    if daily:
        (out.parent/"forecast-diagnostics.json").write_text(json.dumps(daily["diagnostics"],indent=2,allow_nan=False),encoding="utf-8")
        (out.parent/"context-verification.json").write_text(json.dumps(daily["context_verification"],indent=2),encoding="utf-8")
        print("Context verification:",json.dumps(daily["context_verification"]))
        (out.parent/"pooled-model.json").write_text(json.dumps(pooled,indent=2,allow_nan=False),encoding="utf-8")
        (out.parent/"forecast-robustness.json").write_text(json.dumps(daily["robustness"],indent=2,allow_nan=False),encoding="utf-8")
        (out.parent/"forecast-uncertainty.json").write_text(json.dumps(uncertainty,indent=2,allow_nan=False),encoding="utf-8")
        for key,result in daily["robustness"]["overall"].items():
            print("Robustness",key,json.dumps({k:v for k,v in result.items() if k not in ("by_provider","by_date")}))
        print("Uncertainty:",json.dumps(daily["uncertainty"]["overall"]))
        (out.parent/"provider-transfer.json").write_text(json.dumps(transfer,indent=2,allow_nan=False),encoding="utf-8")
        (out.parent/"provider-failure-analysis.json").write_text(json.dumps(daily["failure_analysis"],indent=2,allow_nan=False),encoding="utf-8")
        print("Provider transfer:",json.dumps({k:v for k,v in transfer.items() if k not in ("predictions","fit_manifest","by_provider")}))
        additional=daily["additional_sources"]
        (out.parent/"additional-source-audit.json").write_text(json.dumps(additional,indent=2,allow_nan=False),encoding="utf-8")
        print("Additional COVID:",json.dumps({k:v for k,v in additional["covid"].items() if k not in ("dates","series","excluded_rows","staffing")}))
        print("Staff date conflicts:",json.dumps({k:{"status":v["status"],"count":v["count"]} for k,v in additional["covid"]["staffing"].items()}))
        print("Additional NHS111:",json.dumps({k:v for k,v in additional["iuc"].items() if k not in ("dates","areas","audit")}))
        print("Pooled model:",json.dumps(pooled["overall"]))
        print("Pooled complete context:",json.dumps(pooled["complete_context"]))
        print("Diagnostics:",json.dumps(daily["diagnostics"]["overall"]))
        (out.parent/"winter-audit.json").write_text(json.dumps({"summary":daily["summary"],"audit":daily["audit"]},indent=2),encoding="utf-8")
        (out.parent/"cohort-evaluation.json").write_text(json.dumps(daily["cohort"],indent=2,allow_nan=False),encoding="utf-8")
        with (out.parent/"provider-evaluation.csv").open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["provider","baseline","target_n","common_n","common_calibrated_n","issued","point_n","calibrated_n","mae","rmse","coverage","brier"])
            writer.writeheader()
            for t in daily["trusts"]:
                e=t["evaluation"]
                for model,metrics in e["metrics"].items():
                    writer.writerow({"provider":t["code"],"baseline":model,"target_n":e["target_n"],"common_n":e["common_n"],"common_calibrated_n":e["common_calibrated_n"],**metrics})
        print("Winter:",json.dumps(daily["summary"]))
        print("Cohort:",json.dumps({k:v for k,v in daily["cohort"].items() if k!="quality_by_day"}))
        for name,a in daily["audit"].items():
            print(name,json.dumps({k:v for k,v in a.items() if k not in ("source_rows","date_columns")},ensure_ascii=False))
    return payload

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=ROOT/"data")
    p.add_argument("--output",type=Path,default=ROOT/"results/atlas.html")
    p.add_argument("--monthly-only",action="store_true")
    a=p.parse_args()
    build(a.data,a.output,a.monthly_only)

if __name__=="__main__":main()
