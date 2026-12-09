"""Inspect the original winter workbook layouts before defining daily adapters."""
import argparse
import hashlib
import json
from pathlib import Path
from openpyxl import load_workbook

def inspect(root):
    reports=[]
    for path in sorted(root.glob("*.xlsx")):
        wb=load_workbook(path,read_only=True,data_only=True)
        try:
            sheets=[]
            for ws in wb.worksheets:
                preview=[]
                # Inspect header blocks, including wide date-column layouts.
                for i,row in enumerate(ws.iter_rows(min_row=1,max_row=18,max_col=18,values_only=True),1):
                    cells=[{"column":j,"value":str(v)} for j,v in enumerate(row,1) if v is not None]
                    if cells:preview.append({"row":i,"cells":cells})
                sheets.append({"name":ws.title,"max_row":ws.max_row,"max_column":ws.max_column,"header_preview":preview})
            reports.append({"file":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"sheets":sheets})
        finally:
            wb.close()
    if len(reports)!=5:
        raise ValueError("Expected the five uploaded winter workbooks")
    return reports

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("data/nhs_data_2"))
    p.add_argument("--output",type=Path,default=Path("results/workbook-layouts.json"))
    a=p.parse_args()
    reports=inspect(a.root)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(reports,indent=2),encoding="utf-8")
    for report in reports:
        print(report["file"])
        for sheet in report["sheets"]:
            print(sheet["name"],sheet["max_row"],sheet["max_column"],json.dumps(sheet["header_preview"][:5],ensure_ascii=False)[:1800])

if __name__=="__main__":
    main()
