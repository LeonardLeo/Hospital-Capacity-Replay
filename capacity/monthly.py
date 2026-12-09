"""Read NHS England monthly bed returns without treating periods as daily dates."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

HEADERS = ["Period","Level","Region","ICB","Org Code","Org Name","Metric","Type","Value"]
METRICS = {
    "Adult G&A beds available":"open",
    "Adult G&A beds occupied":"occupied",
    "Adult G&A occupancy rate":"published_rate",
    "Adult core beds available":"core_open",
    "Adult escalation beds available":"escalation_open",
    "Adult G&A covid void beds":"covid_void",
    "Adult critical care beds available":"critical_open",
    "Adult critical care beds occupied":"critical_occupied",
    "Number of G&A beds occupied by patients with a length of stay of - 7 or more days":"los7_all_ages",
    "Number of G&A beds occupied by patients with a length of stay of - 14 or more days":"los14_all_ages",
    "Number of G&A beds occupied by patients with a length of stay of - 21 or more days":"los21_all_ages",
}

def number(s):
    s=s.strip()
    if s in ("","[z]","[x]","[c]","[u]"):
        return None
    try:
        v=Decimal(s)
    except InvalidOperation as e:
        raise ValueError(f"Unreviewed source value {s!r}") from e
    if not v.is_finite() or v<0 or not math.isfinite(float(v)):
        raise ValueError(f"Invalid source value {s!r}")
    return int(v) if v==v.to_integral_value() else float(v)

def read_month(path):
    raw=path.read_bytes()
    rows=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""))
    header=next(rows)
    if header[:9]!=HEADERS or any(h.strip() for h in header[9:]):
        raise ValueError(f"{path.name}: unreviewed header")
    grouped={}
    periods=set()
    levels=Counter()
    metrics=Counter()
    raw_count=0
    for row in rows:
        line=rows.line_num
        if not any(x.strip() for x in row):
            continue
        raw_count+=1
        if len(row)<9 or any(x.strip() for x in row[9:]):
            raise ValueError(f"{path.name}:{line}: unexpected row")
        d,level,region,icb,code,name,metric,kind,value=row[:9]
        date=datetime.strptime(d,"%d/%m/%Y").date()
        if date.day!=1 or date.strftime("%Y%m")!=path.name[:6]:
            raise ValueError(f"{path.name}:{line}: invalid monthly period")
        period=date.strftime("%Y-%m")
        periods.add(period)
        levels[level]+=1
        metrics[metric]+=1
        if level not in ("National","Region","ICB","Provider"):
            raise ValueError(f"{path.name}:{line}: unknown level")
        if metric not in METRICS:
            continue
        # Aggregates publish Type 1 and All Type. Never add them.
        if level!="Provider" and kind!="All Type":
            continue
        if level=="Provider" and kind not in ("Type 1","Other","All Type"):
            raise ValueError(f"{path.name}:{line}: unknown provider type")
        if not code.strip() or not name.strip():
            raise ValueError(f"{path.name}:{line}: missing organisation")
        key=(level,code)
        item=grouped.setdefault(key,{"period":period,"level":level,"code":code,"name":name,
                                    "region":region,"icb":icb,"type":kind,"source":str(path),
                                    "source_rows":{}})
        field=METRICS[metric]
        if field in item or item["type"]!=kind:
            raise ValueError(f"{path.name}:{line}: duplicate or inconsistent series")
        item[field]=number(value)
        item["source_rows"][field]=line
    if len(periods)!=1:
        raise ValueError(f"{path.name}: expected one period")
    records=[]
    for item in grouped.values():
        o,c=item.get("open"),item.get("occupied")
        q="missing" if o is None or c is None else "zero open" if o==0 else "occupied exceeds open" if c>o else "valid"
        item["quality"]=q
        item["occupancy_pct"]=100*c/o if q=="valid" else None
        item["free_beds"]=o-c if q=="valid" else None
        rate=item.get("published_rate")
        item["rate_difference_pp"]=(item["occupancy_pct"]-100*rate if q=="valid" and rate is not None else None)
        # Published component totals can differ because of reporting coverage or rounding.
        core,esc=item.get("core_open"),item.get("escalation_open")
        item["component_difference"]=o-core-esc if None not in (o,core,esc) else None
        records.append(item)
    if not any(r["level"]=="National" and r["code"]=="ENG" for r in records):
        raise ValueError(f"{path.name}: England All Type series absent")
    report={"file":str(path),"sha256":hashlib.sha256(raw).hexdigest(),"period":next(iter(periods)),
            "source_rows":raw_count,"levels":dict(levels),"metrics":dict(metrics),
            "records":len(records),"provider_records":sum(r["level"]=="Provider" for r in records),
            "quality":dict(Counter(r["quality"] for r in records)),
            "component_discrepancies":sum(r["component_difference"] not in (0,None) for r in records)}
    return records,report

def month_sequence():
    return [f"{y}-{m:02d}" for y,m in [(2024,m) for m in range(4,13)]+[(2025,m) for m in range(1,13)]+[(2026,m) for m in range(1,4)]]

def load(root):
    files=sorted([p for folder in ("nhs_data","nhs_data_1") for p in (root/folder).glob("*.csv")])
    records,manifest=[],[]
    for path in files:
        data,report=read_month(path)
        records.extend(data)
        manifest.append(report)
    if sorted(r["period"] for r in manifest)!=month_sequence():
        raise ValueError("Expected exactly 24 monthly periods from April 2024 to March 2026")
    records.sort(key=lambda r:(r["period"],r["level"],r["code"]))
    provider=[r for r in records if r["level"]=="Provider"]
    return {"kind":"official-monthly","period_granularity":"month","publication_vintage":"unverified",
            "scope":"Adult general and acute beds, published monthly counts",
            "periods":month_sequence(),"manifest":manifest,"records":records,
            "summary":{"files":len(manifest),"source_rows":sum(r["source_rows"] for r in manifest),
                       "provider_periods":len(provider),"provider_codes":len({r["code"] for r in provider}),
                       "provider_quality":dict(Counter(r["quality"] for r in provider))}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("data"))
    p.add_argument("--output",type=Path,default=Path("results/monthly.json"))
    a=p.parse_args()
    result=load(a.root)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,allow_nan=False,separators=(",",":")),encoding="utf-8")
    print(json.dumps(result["summary"],indent=2))
    print("Monthly England series:")
    for r in result["records"]:
        if r["level"]=="National" and r["code"]=="ENG":
            print(r["period"],r.get("open"),r.get("occupied"),r["occupancy_pct"])

if __name__=="__main__":
    main()
