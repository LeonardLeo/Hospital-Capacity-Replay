# Provider transfer and error investigation

## Fixed design

Sort all 134 provider codes by SHA-256 of the UTF-8 string prefixed with nhs-transfer-v1: and assign round-robin to five groups. The grouping is deterministic and does not use outcomes. For every calendar week and test group, train the existing beds-only ridge specification on all eligible earlier rows from the other groups. Fit centring, scaling and regression coefficients exclusively on those rows. The alpha remains 100. Exclude the entire held-out group at every training date, not just the provider currently being scored. No hyperparameter selection is performed.

Held-out providers still supply earlier occupancy and bed counts as forecast inputs. Thus the experiment tests transfer to providers excluded from model fitting, not forecasting a hospital with no historical observations. All dates refer to consolidated management information and publication-vintage availability is not established.

The model produces one held-out point prediction for each eligible provider-day. Score persistence, original pooled ridge and held-out ridge on their common nonmissing observations. The generated provider-transfer.json contains the provider assignment and training membership for every fit, the latest training target, each held-out forecast, and matched metrics by provider, group and month.

## Independent reconstruction

A separate calculation from the run-105 validated atlas used augmented least squares rather than the production normal-equation solver. It obtained the following fixed-snapshot results:

| Method | MAE (pp) | RMSE (pp) | Equal-provider MAE (pp) |
| --- | ---: | ---: | ---: |
| Persistence | 1.820545 | 4.707182 | 1.823932 |
| Original pooled ridge | 1.633122 | 4.123621 | 1.636294 |
| Provider-disjoint ridge | 1.647158 | 4.169118 | 1.650149 |

All five groups and all three months improve relative to persistence. Across 10,033 common observations, the held-out model reduces MAE by 9.52%. It improves 108 of 131 scored providers and worsens 23. Three original providers do not contribute common scored observations. The same winter and previously explored model specification remain limitations. These results do not establish independent-season generalisation, publication-aware performance or clinical suitability.

## Why some providers have worse forecasts

The original pooled model improves 110 providers and worsens 21. Pre-holdout profiles of these groups reveal differences, but the groups themselves are defined after observing holdout errors. Their medians cannot be used as a validated classifier or a causal explanation.

| Pre-holdout characteristic (median across providers) | Pooled improved | Pooled worsened |
| --- | ---: | ---: |
| Open beds | 678.5 | 473.0 |
| Mean occupancy | 93.90% | 96.35% |
| Mean absolute daily occupancy change | 1.675 pp | 1.032 pp |
| Holdout persistence MAE | 1.194 pp | 0.728 pp |

Persistence is especially difficult to improve on when occupancy changes very little. For example, The Christie NHS Foundation Trust (RBV) recorded eight occupied beds out of 179 on 20–22 February 2026, after 173 out of 179 on 19 February. On 27 February, both 26 and 27 February recorded 177 occupied beds out of 179. Pooled ridge continued adjusting its point forecasts after these abrupt changes and was worse than persistence on the subsequent flat observations. The largest additional error was on 21 February, with observed occupancy 4.47%, persistence 4.47% and pooled ridge approximately 35.26%. The source cells for 21 February are JM149 and JO149 in Adult G&A beds.

These are original source-recorded counts, not proof of a data error or the cause of a clinical event. No observations are deleted. The failure export records the top five additional pooled-model errors for each provider with their source cells, open and occupied counts, earlier values and both regression forecasts. This supports later source investigation without retrospectively improving reported accuracy.

## Acceptance boundaries

The provider-disjoint model is a research comparison, not a replacement for the leading pooled model. A provider-specific fallback rule would require a new prospectively specified study and independent data. An external winter and original publication vintages remain unresolved. BuildML 2.7.1 reproduced all held-out scored predictions in validation run 151. COVID patients and NHS 111 are now independently mapped for descriptive context only; no NHS 111 area is joined to an individual hospital.
