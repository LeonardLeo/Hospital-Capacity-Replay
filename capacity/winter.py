"""Parse the consolidated winter workbook, retaining dates and source cells.

This is retrospective management information. It cannot establish historical
publication dates. No observations from the monthly files enter daily forecasts.
"""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
import re
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from .monthly import number
from .core import quality
from .cohort import summarize
from .forecast import shift, quantile
from statistics import mean
from math import sqrt

START, END = "2025-11-24", "2026-03-29"
DATES = [shift(START,i) for i in range((date.fromisoformat(END)-date.fromisoformat(START)).days+1)]
METHODS = ("persistence","weekday","mean7")

def text(value):
    return " ".join(str(value or "").split()).lower()

def parse_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value,str):
        s=" ".join(value.split())
        for candidate in (s,s.split()[-1] if s else ""):
            for fmt in ("%d-%b-%y","%d-%b-%Y","%d/%m/%Y","%d/%m/%y","%Y-%m-%d","%d %B %Y"):
                try:return datetime.strptime(candidate,fmt).date().isoformat()
                except ValueError:pass
    return None

def date_blocks(rows):
    """Require the exact 126-day calendar. Detect a repeated or merged date row."""
    candidates=[]
    for i,row in enumerate(rows[:20]):
        found=[(j,parse_date(v)) for j,v in enumerate(row) if parse_date(v) in DATES]
        starts=[]
        for j,d in found:
            if not starts or starts[-1][1]!=d:starts.append((j,d))
        if [d for j,d in starts]==DATES:
            widths=[b[0]-a[0] for a,b in zip(starts,starts[1:])]
            if len(set(widths))!=1:continue
            candidates.append((i,starts,widths[0]))
    if not candidates:raise ValueError("No exact daily calendar found")
    i,starts,width=candidates[0]
    if any((s,w)!=(starts,width) for _,s,w in candidates):raise ValueError("Ambiguous daily calendar")
    return i,starts,width

def bed_metric(s):
    # Reject percentages, void beds, subdivisions, and adjusted rates.
    if not s or any(w in s for w in ("rate","%","proportion","void","paediatric","pediatric","critical")):return None
    if ("core" in s or "escalation" in s) and not ("core" in s and "escalation" in s):return None
    if re.search(r"\b(available|open)\b",s):return "open"
    if re.search(r"\boccupied\b",s) or s.endswith("occ'd"):return "occupied"
    return None

def discharge_metric(s):
    return {"number of patients who no longer meet the criteria to reside":"not_meeting_criteria",
            "number of patients discharged":"discharged",
            "number of patients remaining in hospital who no longer meet the criteria to reside":"remaining"}.get(s)

def ambulance_metric(s):
    return {"handover time known":"known","over 60 minutes":"over60","all handovers":"all"}.get(s)

def map_columns(rows, classifier, required, group_limit=None):
    date_row,starts,width=date_blocks(rows)
    # Metric headings normally follow the date row. Some merged workbooks use two rows.
    options=[]
    for h in range(date_row+1,min(date_row+5,len(rows))):
        mapped={}
        for pos,d in starts:
            fields={}
            for j in range(pos,min(pos+width,len(rows[h]),pos+(group_limit or width))):
                field=classifier(text(rows[h][j]))
                if field:
                    if field in fields:break
                    fields[field]=j
            else:
                if set(fields)==set(required):
                    mapped[d]=fields
        if len(mapped)==len(DATES):options.append((h,mapped))
    if len(options)!=1:
        preview=[[text(v) for v in row[:15]] for row in rows[max(0,date_row-1):date_row+5]]
        raise ValueError(f"Unreviewed metric headers (date row {date_row+1}): {preview}")
    return options[0],starts[0][0]

def cell_count(v):
    if v is None:return None
    if isinstance(v,bool):raise ValueError("Boolean is not a count")
    if isinstance(v,str) and text(v) in ("","-","–","..","n/a","na","[z]","[x]","[c]","[u]","*","[s]"):return None
    x=number(str(v))
    if x is not None and int(x)!=x:raise ValueError(f"Fractional daily count {v!r}")
    return x

def extract_sheet(ws, providers, classifier, required, group_limit=None, national=False):
    rows=list(ws.values)
    (h,columns),identity_width=map_columns(rows,classifier,required,group_limit)
    records={}
    unexpected=Counter()
    matched=set()
    source_rows={}
    for i,row in enumerate(rows[h+1:],h+2):
        identity=[str(v).strip() for v in row[:identity_width] if v is not None]
        codes=set(identity)&set(providers)
        if national and 'ENGLAND (All Acute Trusts)' in identity:
            codes={'ENG'}
        if not codes:
            for val in identity:
                if re.fullmatch(r"R[A-Z0-9]{2,4}",val):unexpected[val]+=1
            continue
        if len(codes)!=1:raise ValueError(f"{ws.title}:{i}: ambiguous provider")
        code=next(iter(codes))
        if code in matched:raise ValueError(f"{ws.title}:{i}: duplicate provider {code}")
        matched.add(code)
        source_rows[code]=i
        for d,cols in columns.items():
            record={}
            for field,j in cols.items():
                try:record[field]=cell_count(row[j] if j<len(row) else None)
                except ValueError as e:raise ValueError(f"{ws.title}!{get_column_letter(j+1)}{i}: {e}") from e
            records[code,d]=record
    if not matched:raise ValueError(f"{ws.title}: no matched provider codes")
    return records,{"sheet":ws.title,"matched_providers":len(matched-{"ENG"}),"unmatched_provider_like_codes":dict(unexpected),
                    "header_row":h+1,"date_count":len(columns),"first_date_columns":{k:get_column_letter(v+1) for k,v in columns[START].items()},
                    "source_rows":source_rows,
                    "date_columns":{d:{k:get_column_letter(v+1) for k,v in fields.items()} for d,fields in columns.items()}}

def read_source(path,sheet,providers,classifier,required,group_limit=None,national=False):
    wb=load_workbook(path,read_only=True,data_only=True)
    try:
        ws=wb[sheet]
        records,audit=extract_sheet(ws,providers,classifier,required,group_limit,national)
        if sheet=='Adult G&A beds':
            if text(ws['B8'].value)!='published:':raise ValueError('Unreviewed publication metadata')
            published=parse_date(ws['C8'].value)
            if published is None:raise ValueError('Missing consolidated publication date')
            audit['consolidated_published_on']=published
    finally:wb.close()
    audit.update(file=str(path),sha256=sha256(path.read_bytes()).hexdigest())
    return records,audit

def retrospective(rows,start="2026-01-12",end=END,threshold=95):
    """Efficient calendar-based evaluation, same formulas as the original engine.

    Only earlier observations enter each point and residual window. The final
    consolidated data is assumed known on its observation date for this experiment.
    """
    values={r["date"]:r["occupancy"] for r in rows}
    def point(d,m):
        if m=="persistence":return values.get(shift(d,-1))
        if m=="weekday":return values.get(shift(d,-7))
        v=[values.get(shift(d,-i)) for i in range(1,8)]
        return mean(v) if all(x is not None for x in v) else None
    errors={m:[] for m in METHODS}
    predictions=[]
    for d in DATES:
        estimates={}
        actual=values.get(d)
        for m in METHODS:
            p=point(d,m)
            residuals=[e for when,e in errors[m] if shift(d,-91)<=when<d]
            entry={"point":p,"lower":None,"upper":None,"probability":None,"calibration_n":len(residuals)}
            if p is not None and len(residuals)>=30:
                clip=lambda x:max(0,min(100,x))
                entry.update(lower=clip(p+quantile(residuals,.1)),upper=clip(p+quantile(residuals,.9)),probability=mean(clip(p+e)>=threshold for e in residuals))
            estimates[m]=entry
            if p is not None and actual is not None:errors[m].append((d,actual-p))
        predictions.append({"date":d,"actual":actual,"models":estimates})
    test=[r for r in predictions if start<=r["date"]<=end]
    common=[r for r in test if r["actual"] is not None and all(r["models"][m]["point"] is not None for m in METHODS)]
    common_cal=[r for r in common if all(r["models"][m]["probability"] is not None for m in METHODS)]
    metrics={}
    for m in METHODS:
        pp=[(r["actual"],r["models"][m]) for r in common]
        cp=[(r["actual"],r["models"][m]) for r in common_cal]
        metrics[m]={"issued":sum(r["models"][m]["point"] is not None for r in test),"point_n":len(pp),"calibrated_n":len(cp),
                    "mae":mean(abs(a-p["point"]) for a,p in pp) if pp else None,
                    "rmse":sqrt(mean((a-p["point"])**2 for a,p in pp)) if pp else None,
                    "coverage":mean(p["lower"]<=a<=p["upper"] for a,p in cp) if cp else None,
                    "brier":mean((p["probability"]-(a>=threshold))**2 for a,p in cp) if cp else None}
    return {"start":start,"end":end,"target_n":len(test),"common_n":len(common),
            "common_calibrated_n":len(common_cal),"metrics":metrics,"predictions":predictions}

def load(root,monthly):
    providers={r["code"]:r["name"] for r in monthly["records"] if r["level"]=="Provider"}
    bed_path=next(root.glob("*UEC-Daily-SitRep*.xlsx"))
    beds,bed_audit=read_source(bed_path,"Adult G&A beds",providers,bed_metric,("open","occupied"),national=True)
    context={}
    audits={"beds":bed_audit}
    # These independent sources use documented column groups. Never infer a value
    # from another trust, a neighbouring date, or a higher geographic aggregate.
    for name,glob,sheet,fn,fields,limit in [
        ("discharge","*Acute-Discharge*.xlsx","Table 2",discharge_metric,("not_meeting_criteria","discharged","remaining"),None),
        ("ambulance","*Ambulance-Collection*.xlsx","Handovers",ambulance_metric,("known","over60","all"),7),
    ]:
        path=next(root.glob(glob))
        try:
            context[name],audits[name]=read_source(path,sheet,providers,fn,fields,limit)
        except ValueError as e:
            # An unreviewed supplementary layout must not corrupt validated bed data.
            audits[name]={"file":str(path),"status":"mapping rejected","reason":str(e)}
    trusts=[]
    national_record=None
    for code in sorted({c for c,d in beds}):
        records=[]
        for d in DATES:
            bed=beds.get((code,d),{})
            o,c=bed.get("open"),bed.get("occupied")
            q=quality(o,c)
            r={"date":d,"open":o,"occupied":c,"quality":q,"occupancy":100*c/o if q=="valid" else None}
            for k,values in context.items():
                r[k]=values.get((code,d))
            records.append(r)
        item={"code":code,"name":"England (All Acute Trusts)" if code=="ENG" else providers[code],"records":records,"evaluation":retrospective(records)}
        if code=="ENG":national_record=item
        else:trusts.append(item)
    if national_record is None:raise ValueError("Published England All Acute Trusts series absent")
    summary={"providers":len(trusts),"dates":len(DATES),"provider_days":len(trusts)*len(DATES),
             "quality":dict(Counter(r["quality"] for t in trusts for r in t["records"])),
             "context_sources":list(context)}
    return {"kind":"official-consolidated-daily","start":START,"end":END,"publication_vintage":"unverified",
            "trusts":trusts,"national":national_record,"audit":audits,"summary":summary,"cohort":summarize(trusts)}
