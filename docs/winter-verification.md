# Independent winter source verification

Source: `data/nhs_data_2/Web-File-Timeseries-UEC-Daily-SitRep-2526-ed389pw.xlsx`, Git blob `f7dba08ae1cb88dc7e493dcfdf22855766accff6`.

The workbook was independently decoded from its original OOXML ZIP structure. The adult G&A worksheet (sheet 5) contains 126 dates in row 14, with three columns per date. Row 15 identifies the open-bed count, COVID void count and occupied-bed count. The latter uses the abbreviation `occ'd`. The first open/occupied pair is F/H; the intervening void count is excluded. The printed consolidated publication date is 2 April 2026.

The provider cohort is the intersection of workbook organisation codes and provider codes in the supplied monthly source files. The independent check using the first and last monthly releases found 135 known provider codes, of which 134 matched unique rows in the daily sheet, with no unmatched provider-like codes. The national All Acute Trusts row is a separate published aggregate.

| Check | Value |
|---|---:|
| Calendar days | 126 |
| Matched provider rows | 134 |
| Provider-days | 16,884 |
| Valid occupancy | 16,490 |
| Zero open beds | 388 |
| Missing counts | 6 |
| Evaluation period | 12 Jan – 29 Mar 2026 |
| Target provider-days | 10,318 |
| Valid outcomes | 10,075 |
| Common scored and calibrated provider-days | 10,033 |
| Providers with common scores | 131 |

Independently calculated matched-sample results:

| Model | Pooled MAE (pp) | Provider-mean MAE (pp) | RMSE (pp) | Coverage | Brier |
|---|---:|---:|---:|---:|---:|
| Previous day | 1.820545 | 1.823932 | 4.707182 | 82.4579% | 0.096349 |
| Same weekday | 2.156918 | 2.163856 | 5.421027 | 89.5644% | 0.114916 |
| Seven-day mean | 1.855017 | 1.859353 | 4.487820 | 87.3517% | 0.101357 |

Each prediction uses only earlier observations; empirical intervals use prior residuals. These are retrospective daily-availability simulations, not publication-aware real-time forecasts. The Python atlas checks these results against the separately calculated expectations in `capacity/verify_source.py`. RHM's zero/zero records on 1–3 February remain unscorable, not zero percent occupancy. The gate is specific to the supplied workbook version.
