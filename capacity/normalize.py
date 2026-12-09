"""Normalize a reviewed trust-level source layout without guessing its meaning."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from .core import FIELDS, day

SCOPE = "adult general and acute beds at 08:00, core plus escalation"
REQUIRED = {"trust_code", "trust_name", "observed_on", "beds_open", "beds_occupied"}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def source_rows(path, raw, sheet):
    if path.suffix.lower() == ".csv":
        if sheet is not None:
            raise ValueError("CSV has no sheet")
        yield from csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    elif path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        try:
            if sheet not in book.sheetnames:
                raise ValueError("Select an exact workbook sheet")
            yield from book[sheet].iter_rows(values_only=True)
        finally:
            book.close()
    else:
        raise ValueError("Expected CSV or XLSX")

def normalize(path, profile):
    path = Path(path)
    raw = path.read_bytes()
    if profile.get("scope") != SCOPE or not profile.get("mapping_evidence"):
        raise ValueError("Review the source definition and document mapping evidence")
    if profile.get("source_sha256") != digest(raw):
        raise ValueError("Profile must identify exact source bytes")
    columns = profile["columns"]
    if set(columns) != REQUIRED:
        raise ValueError("Map all canonical fields")
    for key in ("trust_code", "trust_name", "observed_on"):
        if not isinstance(columns[key], str):
            raise ValueError("Identity/date must use one exact header")
    for key in ("beds_open", "beds_occupied"):
        if not isinstance(columns[key], list) or not columns[key] or not all(isinstance(x,str) for x in columns[key]):
            raise ValueError("Map bed counts to one or more explicitly additive columns")
    if len(columns["beds_open"]) != len(columns["beds_occupied"]):
        raise ValueError("Open and occupied mappings must have matching component counts")
    flat = [columns[k] for k in ("trust_code","trust_name","observed_on")] + columns["beds_open"] + columns["beds_occupied"]
    if len(set(flat)) != len(flat):
        raise ValueError("Mapped headers must be distinct")
    trust_codes = profile["trust_codes"]
    if not isinstance(trust_codes,list) or not trust_codes or not all(isinstance(c,str) and re.fullmatch(r"[A-Z0-9]{3,5}",c) for c in trust_codes):
        raise ValueError("Supply reviewed ODS trust codes, not region or England totals")
    allowed = set(trust_codes)
    header_row = profile["header_row"]
    last_row = profile.get("last_row")
    if type(header_row) is not int or header_row < 1 or (last_row is not None and (type(last_row) is not int or last_row <= header_row)):
        raise ValueError("Invalid row range")
    missing = profile.get("missing_markers", [""])
    if not isinstance(missing,list) or not all(isinstance(m,str) for m in missing):
        raise ValueError("Missing markers must be explicit strings")
    if any(m.strip().isdigit() for m in missing):
        raise ValueError("Numeric counts cannot be missing markers")
    def parse_count(value):
        if value is None or (isinstance(value,str) and value.strip() in missing):
            return None
        if type(value) in (int,float) and math.isfinite(value) and value >= 0 and int(value)==value:
            return int(value)
        if isinstance(value,str) and re.fullmatch(r"[0-9]+",value.strip()):
            return int(value.strip())
        raise ValueError(f"Unexpected count {value!r}")
    def parse_date(value):
        if isinstance(value,datetime):
            if value.time() != datetime.min.time():
                raise ValueError("Unexpected time in date cell")
            return value.date().isoformat()
        if isinstance(value,date):
            return value.isoformat()
        if not isinstance(value,str):
            raise ValueError("Date must be text or Excel date")
        return datetime.strptime(value.strip(),profile["date_format"]).date().isoformat()
    output = io.StringIO(newline="")
    writer = csv.writer(output,lineterminator="\n")
    writer.writerow(FIELDS)
    seen = set()
    provenance = []
    excluded = {}
    index = None
    sheet = profile.get("sheet")
    for i,row in enumerate(source_rows(path,raw,sheet),1):
        if i < header_row:
            continue
        if i == header_row:
            headers = [str(v).strip() if v is not None else "" for v in row]
            if any(headers.count(h)!=1 for h in flat):
                raise ValueError("Mapped header missing or ambiguous")
            index = {h:headers.index(h) for h in flat}
            continue
        if last_row is not None and i > last_row:
            break
        if not any(v is not None and str(v).strip() for v in row):
            continue
        try:
            def cell(h):
                j=index[h]
                return row[j] if j<len(row) else None
            code = str(cell(columns["trust_code"]) or "").strip()
            if code not in allowed:
                excluded[code] = excluded.get(code,0)+1
                continue
            name = str(cell(columns["trust_name"]) or "").strip()
            observed = parse_date(cell(columns["observed_on"]))
            if not name or (code,observed) in seen:
                raise ValueError("Blank name or duplicate trust/date")
            seen.add((code,observed))
            def total(key):
                counts=[parse_count(cell(h)) for h in columns[key]]
                return None if any(v is None for v in counts) else sum(counts)
            writer.writerow((code,name,observed,total("beds_open"),total("beds_occupied")))
            provenance.append({"normalized_row":len(provenance)+2,"source_row":i,"trust_code":code,"observed_on":observed})
        except (ValueError,TypeError,KeyError) as e:
            raise ValueError(f"Source row {i}: {e}") from e
    if not provenance:
        raise ValueError("No matched trust observations")
    canonical=output.getvalue().encode("utf-8")
    return canonical, {"source_file":path.name,"source_sha256":digest(raw),
                       "normalized_sha256":digest(canonical),"profile":profile,
                       "source_columns":{h:index[h]+1 for h in flat},
                       "rows":provenance,"excluded_codes":excluded}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--profile",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    a=p.parse_args()
    profile=json.loads(a.profile.read_text(encoding="utf-8"))
    canonical,manifest=normalize(a.source,profile)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    (a.output_dir/"observations.csv").write_bytes(canonical)
    (a.output_dir/"provenance.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(f"Normalized {len(manifest['rows'])} observations; excluded {sum(manifest['excluded_codes'].values())} non-selected rows")

if __name__=="__main__":
    main()
