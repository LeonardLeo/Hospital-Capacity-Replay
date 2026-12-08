"""Reviewed COVID patient and NHS 111 source mappings, kept out of forecasts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from .winter import DATES, parse_date, cell_count, text
from .verify_context import sheet_cells, count, header_date

COVID_HASH="f0ac9c1699be862de4c29e140fbee1d4ed5358a1a96cf53d5882d9d46f433485"
IUC_HASH="31274cca1cd704f050c1943face749de59a3b942e0ac64c01f9189c2615e34f9"

def snapshot(root, pattern, digest):
    paths=list(root.glob(pattern))
    if len(paths)!=1:raise ValueError(f"Expected one {pattern}")
    if sha256(paths[0].read_bytes()).hexdigest()!=digest:raise ValueError("Supplementary snapshot changed")
    return paths[0]

def at(rows,r,c):
    return rows[r-1][c-1] if r<=len(rows) and c<=len(rows[r-1]) else None

def covid_source(path, codes):
    book=load_workbook(path,read_only=True,data_only=True)
    try:
        ws=book["Covid Total Patients"]
        rows=list(ws.values)
        if text(at(rows,13,2))!="total beds - occupied by confirmed covid-19 patients (as at 08:00)":raise ValueError("Unreviewed COVID patient metric")
        if [text(at(rows,15,c)) for c in (2,3,4)]!=["nhs england region","code","name"]:raise ValueError("COVID identity headings changed")
        for row in (14,15):
            if [parse_date(at(rows,row,c)) for c in range(5,131)]!=DATES:raise ValueError("COVID patient calendar mismatch")
        direct=sheet_cells(path,ws.title)
        series={}
        excluded=[]
        verified=0
        for r in range(16,len(rows)+1):
            raw=str(at(rows,r,3) or "").strip()
            name=str(at(rows,r,4) or "").strip()
            code="ENG" if name=="ENGLAND" and not raw else raw
            if code not in codes and code!="ENG":
                if name or raw:excluded.append({"row":r,"code":raw,"name":name})
                continue
            if code in series:raise ValueError(f"Duplicate COVID provider {code}")
            if not name:raise ValueError("Missing COVID provider name")
            values=[]
            for i,d in enumerate(DATES,5):
                ref=f"{get_column_letter(i)}{r}"
                value=cell_count(at(rows,r,i))
                if header_date(direct[f"{get_column_letter(i)}15"])!=d or count(direct.get(ref))!=value:raise ValueError(f"Independent COVID source mismatch {ref}")
                values.append(value)
                verified+=1
            series[code]={"code":code,"name":name,"row":r,"values":values}
        national=series.get("ENG",{}).get("values",[])
        if not national or (national[0],national[-1],max(national))!=(807,372,876):raise ValueError("COVID England golden series mismatch")
        if len(series)!=135 or verified!=17010 or any(v is None for s in series.values() for v in s["values"]):raise ValueError("COVID source coverage changed")
        conflicts={}
        for sheet in ("Total Absences","Covid Absences"):
            rs=list(book[sheet].values)
            diffs=[]
            for c in range(5,131):
                a,b=(parse_date(at(rs,i,c)) for i in (14,15))
                if a!=b:diffs.append({"column":get_column_letter(c),"row14":a,"row15":b})
            conflicts[sheet]={"status":"quarantined: conflicting calendar headings" if diffs else "unreviewed",
                              "date_conflicts":diffs,"count":len(diffs)}
        return {"file":str(path),"sha256":COVID_HASH,"sheet":ws.title,"date_row":15,"first_column":"E",
                "metric":"Total beds occupied by confirmed COVID-19 patients at 08:00",
                "dates":DATES,"series":series,"verified_cells":verified,
                "matched_providers":len(series)-1,"unmatched_bed_providers":sorted(codes-set(series)),
                "excluded_rows":excluded,"staffing":conflicts}
    finally:book.close()

# Each seven-day group is followed by a separator. The repeated metric labels
# sit above the dates. Abandonment denominator follows the source summary.
IUC_LAYOUT={
 "Calls Received":(8,{"received":(0,"a01: number of calls received")}),
 "Calls Answered in 60s":(16,{"answered":(0,"a03: number of answered calls"),"within60":(8,"b01: number of calls answered within 60 seconds")}),
 "Calls Abandoned":(24,{"answered_check":(0,"a03: number of calls answered"),"abandoned":(8,"b02: number of calls abandoned")})
}
def iuc_columns(rows,stride,fields):
    if [text(at(rows,13,c)) for c in (2,3,4)]!=["region","code","nhs 111 area name"]:raise ValueError("IUC identity headings changed")
    mapped={}
    for metric,(offset,label) in fields.items():
        columns=[]
        for week in range(18):
            first=6+week*stride+offset
            actual=text(at(rows,13,first))
            # Abandonment workbook uses 'calls answered' without 'number of' in some headings.
            if actual!=label:raise ValueError(f"IUC metric heading mismatch {metric}: {actual!r}")
            columns.extend(range(first,first+7))
        if [parse_date(at(rows,14,c)) for c in columns]!=DATES:raise ValueError(f"IUC date mismatch {metric}")
        mapped[metric]=columns
    return mapped

def iuc_source(path):
    book=load_workbook(path,read_only=True,data_only=True)
    try:
        areas={}
        audits={}
        identities=None
        for sheet,(stride,fields) in IUC_LAYOUT.items():
            rows=list(book[sheet].values)
            columns=iuc_columns(rows,stride,fields)
            direct=sheet_cells(path,sheet)
            seen=set()
            excluded=[]
            verified=0
            for r in range(15,len(rows)+1):
                raw=str(at(rows,r,3) or "").strip()
                name=str(at(rows,r,4) or "").strip()
                region=str(at(rows,r,2) or "").strip()
                if raw.lower()=="eng" and name.lower()=="england":code="ENG"
                elif re.fullmatch(r"111[A-Z0-9]+",raw) and name:code=raw
                else:
                    if raw or name:excluded.append({"row":r,"code":raw,"name":name})
                    continue
                if code in seen:raise ValueError(f"Duplicate NHS 111 area {code}")
                seen.add(code)
                area=areas.setdefault(code,{"code":code,"name":name,"region":region,"rows":{},"metrics":{}})
                if (area["name"],area["region"])!=(name,region):raise ValueError("IUC area identity mismatch")
                area["rows"][sheet]=r
                for metric,cols in columns.items():
                    values=[]
                    for d,c in zip(DATES,cols):
                        letter=get_column_letter(c)
                        v=cell_count(at(rows,r,c))
                        if header_date(direct[f"{letter}14"])!=d or count(direct.get(f"{letter}{r}"))!=v:raise ValueError(f"IUC independent source mismatch {sheet}!{letter}{r}")
                        values.append(v)
                        verified+=1
                    area["metrics"][metric]=values
            if identities is not None and seen!=identities:raise ValueError("IUC area populations differ")
            identities=seen
            audits[sheet]={"columns":{k:[get_column_letter(c) for c in v] for k,v in columns.items()},
                           "verified_cells":verified,"excluded_rows":excluded}
        if "ENG" not in areas:raise ValueError("Missing published England NHS 111 series")
        quality=Counter({"area_days":0,"incomplete":0,"within60_exceeds_answered":0})
        for area in areas.values():
            m=area["metrics"]
            if m.pop("answered_check")!=m["answered"]:raise ValueError("Repeated answered counts differ across sheets")
            for i in range(len(DATES)):
                a,b,c=(m[k][i] for k in ("answered","within60","abandoned"))
                quality["area_days"]+=1
                if a is None or b is None or c is None or m["received"][i] is None:quality["incomplete"]+=1
                if a is not None and b is not None and b>a:quality["within60_exceeds_answered"]+=1
        national=areas["ENG"]["metrics"]
        for field,expected in (("received",391672),("answered",360276),("within60",270701),("abandoned",17597)):
            # Independent published summary, week ending 29 March.
            if any(v is None for v in national[field][-7:]) or sum(national[field][-7:])!=expected:raise ValueError(f"IUC last-week summary mismatch {field}")
        if len(areas)!=29 or sum(a["verified_cells"] for a in audits.values())!=18270 or quality["incomplete"] or quality["within60_exceeds_answered"]:
            raise ValueError("NHS 111 source coverage or count relationships changed")
        for field,expected in (("received",7187410),("answered",6664893),("within60",5200508),("abandoned",288964)):
            if sum(national[field])!=expected:raise ValueError(f"NHS 111 full-period checksum mismatch {field}")
        return {"file":str(path),"sha256":IUC_HASH,"dates":DATES,"areas":areas,"audit":audits,
                "area_count":len(areas)-1,"quality":dict(quality),
                "verified_cells":sum(a["verified_cells"] for a in audits.values()),
                "geography":"NHS 111 service areas; no hospital-provider joins",
                "rate_definitions":{"within60":"B01 / A03","abandoned":"B02 / (B02 + A03)"}}
    finally:book.close()

def load(root,daily):
    root=Path(root)
    covid=covid_source(snapshot(root,"*Covid-Acute*.xlsx",COVID_HASH),{t["code"] for t in daily["trusts"]})
    iuc=iuc_source(snapshot(root,"*NHS111*.xlsx",IUC_HASH))
    return {"covid":covid,"iuc":iuc,"scope":"Descriptive context only; no new features enter forecasting."}
