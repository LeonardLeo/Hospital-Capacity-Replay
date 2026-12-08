"""Regression checks independently calculated from the frozen NHS prediction export.

These checks deliberately target the supplied winter snapshot rather than
pretending the exploratory models have been externally validated.
"""
from math import isclose


def close(value, expected, label):
    if value is None or not isclose(value, expected, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(f"{label}: expected {expected}, observed {value}")


def verify_research(pooled, robustness, uncertainty):
    expected_mae={"persistence":1.8205448438596321,"ridge_beds":1.6331224709300194,
                  "ridge_context":1.6395983461576873}
    for method,value in expected_mae.items():
        close(pooled["overall"]["metrics"][method]["mae"],value,method+" MAE")
    checks=[
        ("overall","ridge_beds__persistence",10033,131,.18742237292961253,110,21),
        ("overall","ridge_context__ridge_beds",10033,131,-.006475875227667845,77,54),
        ("complete_context","ridge_beds__persistence",8974,117,.13149606901681757,99,18),
        ("complete_context","ridge_context__ridge_beds",8974,117,.003845613806829663,71,46),
    ]
    for pop,comparison,n,providers,gain,better,worse in checks:
        r=robustness[pop][comparison]
        for key,value in (("n",n),("providers",providers),("provider_improved",better),
                          ("provider_worse",worse),("gain_pp",gain)):
            close(r[key],value,pop+" "+comparison+" "+key)
    r=uncertainty["overall"]
    for key,value in (("common_n",8199),("providers",131),("events",4897),
                      ("provider_calibrated",8199),("pooled_calibrated",0)):
        close(r[key],value,"calibration "+key)
    if (r["first_scored"],r["last_scored"])!=("2026-01-26","2026-03-29"):
        raise ValueError("Unexpected calibration evaluation dates")
    expected={
        "persistence":(.7374070008537627,.10057157815003638,.8526649591413586,6.940076035923299,9.570536524114695,517,594),
        "weekday":(.7221612391755092,.1194158307717339,.8376631296499573,7.57217133756938,10.740266724248631,634,708),
        "mean7":(.721063544334675,.10573813928787763,.8355897060617149,7.037504043596,9.334605792740819,488,754),
        "ridge_beds":(.7407000853762654,.0853182423106196,.8601048908403464,6.1943287525261255,8.378391527826983,446,525),
        "ridge_context":(.7415538480302476,.08578474146584546,.8614465178680327,6.179739040762293,8.357179498265882,454,524),
    }
    for method,values in expected.items():
        for key,value in zip(("coverage","brier","rank_coverage","rank_mean_width_pp",
                              "rank_interval_score","fn","fp"),values):
            close(r["metrics"][method][key],value,method+" "+key)
    print("Independent forecast research checks passed: paired gains, provider counts, calibration cohort, probabilities and both interval methods.")
