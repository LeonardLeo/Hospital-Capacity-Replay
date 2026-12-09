"""Golden source checks, independently extracted from the supplied OOXML workbook.

This gate deliberately identifies the supplied source snapshot. If the original
source is replaced, review the new workbook and update the independently
calculated expectations rather than silently accepting different results.
"""
from math import isclose

def require(value,expected,label):
    if value!=expected:raise ValueError(f"{label}: expected {expected!r}, observed {value!r}")

def close(value,expected,label):
    if value is None or not isclose(value,expected,rel_tol=1e-9,abs_tol=1e-9):
        raise ValueError(f"{label}: expected {expected}, observed {value}")

def verify(monthly,daily):
    for k,v in {"files":24,"source_rows":202464,"provider_periods":3224,"provider_codes":135}.items():
        require(monthly["summary"][k],v,"monthly "+k)
    require(monthly["summary"]["provider_quality"],{"valid":3151,"zero open":73},"monthly quality")
    for k,v in {"providers":134,"dates":126,"provider_days":16884}.items():
        require(daily["summary"][k],v,"winter "+k)
    require(daily["summary"]["quality"],{"valid":16490,"zero open beds":388,"missing":6},"winter quality")
    a=daily["audit"]["beds"]
    require(a["consolidated_published_on"],"2026-04-02","workbook publication")
    require(a["header_row"],15,"bed metric row")
    require(a["first_date_columns"],{"open":"F","occupied":"H"},"first bed columns")
    require(a["source_rows"]["ENG"],16,"national source row")
    require(a["source_rows"]["RHM"],125,"Southampton source row")
    records={r["date"]:r for r in daily["national"]["records"]}
    for d,o,c in [("2025-11-24",94734,89652),("2026-01-14",98157,94628),("2025-12-25",92553,76908),("2026-03-29",94808,88180)]:
        require((records[d]["open"],records[d]["occupied"]),(o,c),"England "+d)
    rhm=next(t for t in daily["trusts"] if t["code"]=="RHM")
    records={r["date"]:r for r in rhm["records"]}
    for d in ("2026-02-01","2026-02-02","2026-02-03"):
        require((records[d]["open"],records[d]["occupied"],records[d]["occupancy"]),(0,0,None),"Southampton "+d)
    cohort=daily["cohort"]
    for k,v in {"target_n":10318,"actual_n":10075,"common_n":10033,"common_calibrated_n":10033,"providers_with_common_dates":131}.items():
        require(cohort[k],v,"cohort "+k)
    expected={
        "persistence":(10075,1.8205448438596248,1.8239322546259649,4.707182094594681,.8245788896641084,.09634880155377626),
        "weekday":(10075,2.1569177582866996,2.1638564488974628,5.421026536227307,.8956443735672281,.11491602076479633),
        "mean7":(10039,1.8550168413240133,1.8593526864358294,4.487820495457256,.8735173926044054,.10135745405924887),
    }
    for m,values in expected.items():
        for k,v in zip(("issued","pooled_mae","macro_mae","pooled_rmse","coverage","brier"),values):
            close(cohort["metrics"][m][k],v,m+" "+k)
    print("Independent NHS source checks passed: dates, source cells, quality counts and matched-cohort forecast metrics.")
