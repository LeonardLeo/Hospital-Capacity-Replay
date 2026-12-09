"""Cross-check the exact generated offline release and create its checksum manifest."""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

VIEWS=("monthly","daily","evaluation","research","transfer","winter-context","source")
DEVICES={"desktop":(1440,1000),"tablet":(768,1024),"mobile":(390,844)}

def require(condition,message):
    if not condition:
        raise ValueError(message)

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def read_atlas(path):
    text=path.read_text(encoding="utf-8")
    require(text.count("const DATA=")==1,"Atlas data marker missing or duplicated")
    data,end=json.JSONDecoder().raw_decode(text.split("const DATA=",1)[1])
    require(data.keys()=={"monthly","daily"},"Unexpected atlas payload")
    return data

def keyed(rows):
    result={}
    for row in rows:
        k=(row["provider"],row["date"])
        require(k not in result and k[0]!="ENG","Duplicate or national forecast row")
        result[k]=row
    return result

def image_size(path):
    with path.open("rb") as stream:
        header=stream.read(24)
    require(len(header)==24 and header[:8]==b"\x89PNG\r\n\x1a\n" and header[12:16]==b"IHDR",f"Not a PNG: {path.name}")
    return struct.unpack(">II",header[16:24])

def verify(root):
    root=Path(root)
    full=read_atlas(root/"atlas.html")
    month=read_atlas(root/"monthly-atlas.html")
    monthly=read_json(root/"monthly.json")
    daily=full["daily"]
    require(month["daily"] is None and monthly==month["monthly"]==full["monthly"],"Monthly-only and full payloads differ")
    require(daily is not None,"Missing daily data")
    for r in monthly["manifest"]:
        require(r["file"].startswith("data/"),"Nonportable monthly source")
    for r in monthly["records"]:
        require(r["source"].startswith("data/"),"Nonportable monthly source row")
    require({"summary":daily["summary"],"audit":daily["audit"]}==read_json(root/"winter-audit.json"),"Winter audit mismatch")
    for a in daily["audit"].values():
        require(a["file"].startswith("data/"),"Nonportable winter source")
    export_map={"cohort-evaluation.json":"cohort","context-verification.json":"context_verification",
                "forecast-diagnostics.json":"diagnostics","forecast-robustness.json":"robustness",
                "provider-failure-analysis.json":"failure_analysis","additional-source-audit.json":"additional_sources"}
    for file,key in export_map.items():
        require(read_json(root/file)==daily[key],f"Embedded data differs from {file}")
    pooled=read_json(root/"pooled-model.json")
    uncertainty=read_json(root/"forecast-uncertainty.json")
    transfer=read_json(root/"provider-transfer.json")
    for key,report,excluded in (("pooled_model",pooled,{"predictions"}),("uncertainty",uncertainty,{"predictions"}),("transfer",transfer,{"predictions","fit_manifest"})):
        require({k:v for k,v in report.items() if k not in excluded}==daily[key],f"Embedded {key} summary differs")
    a,b,c=[keyed(r["predictions"]) for r in (pooled,uncertainty,transfer)]
    require(a.keys()==b.keys()==c.keys(),"Forecast cohorts differ")
    scored=calibrated=0
    manifest={(x["week"],x["fold"]):x for x in transfer["fit_manifest"]}
    from datetime import date,timedelta
    for key,p in a.items():
        q,t=b[key],c[key]
        require(p["actual"]==q["actual"]==t["actual"],f"Outcome mismatch {key}")
        require(p["points"]==q["points"] and p["points"]["ridge_beds"]==t["pooled"],f"Point mismatch {key}")
        require(p["fit_cutoff"]<=p["date"] and t["fit_cutoff"]<=t["date"],"Fit cutoff after forecast date")
        if p["actual"] is not None and all(x is not None for x in p["points"].values()):
            scored+=1
            require(t["heldout"] is not None,"Missing matched transfer forecast")
        if q["models"]:
            require(q["calibration_last_date"]<q["date"],"Calibration leakage")
            require(all(0<=v["probability"]<=1 and 0<=v["rank_lower"]<=v["lower"]<=v["upper"]<=v["rank_upper"]<=100 for v in q["models"].values()),"Invalid interval/probability")
            calibrated+=q["actual"] is not None
        day=date.fromisoformat(t["date"])
        week=(day-timedelta(days=day.weekday())).isoformat()
        fit=manifest[(week,t["fold"])]
        require(t["provider"] in fit["excluded_providers"] and t["provider"] not in fit["training_providers"],"Provider membership leakage")
        require(fit["last_training_target"]<fit["first_target"],"Training target leakage")
    require(scored==10033 and calibrated==8199,"Unexpected scored or calibrated count")
    for fit in manifest.values():
        require(not set(fit["training_providers"])&set(fit["excluded_providers"]),"Training and held-out memberships overlap")
    extra=daily["additional_sources"]
    require(extra["covid"]["verified_cells"]+extra["iuc"]["verified_cells"]==35280,"Supplementary source coverage changed")
    require(all(v["count"]==126 for v in extra["covid"]["staffing"].values()),"Staff calendar audit changed")
    for key in ("covid","iuc"):
        require(extra[key]["file"].startswith("data/"),"Nonportable additional source")
    require(daily["failure_analysis"]["source_file"].startswith("data/"),"Nonportable source-cell trace")
    full_count=preview_count=0
    for device,(w,h) in DEVICES.items():
        for view in VIEWS:
            path=root/"atlas-screenshots"/f"{device}-{view}.png"
            aw,ah=image_size(path)
            require(aw==w and ah>=h,f"Full screenshot size mismatch: {path.name}")
            full_count+=1
            if device!="tablet":
                path=root/"atlas-screenshots"/"preview"/f"{device}-{view}.png"
                require(image_size(path)==(w,h),f"Preview size mismatch: {path.name}")
                preview_count+=1
    files={p.relative_to(root).as_posix():{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in sorted(root.rglob("*")) if p.is_file() and p.name!="release-manifest.json"}
    return {"scored_forecasts":scored,"calibrated_forecasts":calibrated,"issued_forecast_rows":len(a),
            "provider_disjoint_fits":len(manifest),"full_screenshots":full_count,"viewport_previews":preview_count,
            "files":files}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("results"))
    a=p.parse_args()
    report=verify(a.root)
    (a.root/"release-manifest.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("Release audit passed:",json.dumps({k:v for k,v in report.items() if k!="files"}))

if __name__=="__main__":
    main()
