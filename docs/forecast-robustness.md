# Paired forecast robustness and uncertainty

## Evaluation population

The fixed point-forecast comparison contains 10,033 valid matched provider-days from 131 providers. All differences below are reference absolute error minus candidate absolute error, so a positive gain favours the candidate. Neither the published England aggregate nor a missing outcome contributes to a matched error. All results concern the supplied consolidated winter. They do not establish real-time forecast availability or clinical utility.

## Paired sensitivity analysis

Resample entire provider clusters and contiguous blocks of calendar days separately (2,000 draws, fixed seed 20261208). The provider analysis preserves each sampled provider's full sequence; the date-block analysis preserves contemporaneous cross-provider observations and short-range dependence within seven- and fourteen-day blocks. Sampled sums and counts are retained to preserve provider-day weighting. These are conditional sensitivity intervals for frozen predictions, not joint population confidence intervals, and do not account for model selection or external distribution shift.

Beds-only ridge reduces MAE by 0.187422 percentage points relative to persistence. It improves 110 providers, worsens 21, and wins on 5,531 individual dates against 4,419 losses and 83 ties. The independent 5,000-resample analysis (seed 81) produced the following percentile intervals: provider clusters [0.1268, 0.2570], seven-day blocks [0.1545, 0.2215], fourteen-day blocks [0.1564, 0.2193]. Removing one provider from the scoring population at a time yields gains from 0.169799 to 0.199476. This is a scoring sensitivity analysis, not a leave-one-provider-out training experiment.

Adding operational context changes MAE by -0.006476 pp on the full cohort and +0.003846 pp on the complete-context subset (8,974 observations, 117 providers). The provider-cluster interval crosses zero in both populations. The incremental benefit is weak.

## Prequential forecast uncertainty

For each target date, use only earlier common scored forecasts from the preceding 28 calendar days. Prefer a provider's own residuals if at least 14 observations exist; otherwise use pooled residuals if at least 14 distinct days and 200 residual observations exist. Each day's outcomes enter history only after every forecast for that date has been issued. No training residuals or target-day outcomes are used. Every method uses the same residual sample and calibration eligibility rules. All five methods are evaluated on the same 8,199 calibrated observations between 26 January and 29 March 2026. In this source snapshot all scored observations use provider-specific calibration, although pooled fallback is implemented and tested.

The initial interval uses the interpolated 10th and 90th residual percentiles, added to the point prediction and clipped to [0,100]. Event probability is the fraction of simulated outcomes at or above 95% occupancy. A 50% predicted probability defines the research alert. The interval score uses alpha 0.2, so misses receive a penalty of ten times their distance outside the interval. The original intervals under-cover across all methods: beds-only ridge reaches 74.07% coverage with mean width 4.470 pp, against the nominal 80%. Its Brier score is 0.085318 versus persistence at 0.100572. It misses 446 threshold events versus 517 for persistence, with 525 false alerts versus 594.

### Exploratory finite-sample alternative

After observing undercoverage, add a conservative equal-tail order-statistic alternative. For n sorted residuals, use one-based lower rank floor((n+1)/10) and upper rank ceil(9(n+1)/10). Use the physical support boundary when a rank falls outside the sample. Keep the original intervals, point forecasts, probabilities and evaluation population unchanged. This is an exploratory correction on the same winter, not an independently tested change or a claim of conformal validity under temporal dependence.

An independent calculation on the frozen prediction export found 86.01% coverage and 6.194 pp mean width for beds-only ridge. The interval score increases from 7.971 to 8.378, reflecting wider intervals and the trade-off with sharpness. Do not select an interval simply by achieving a nominal coverage target. A future winter is needed for an honest prospective assessment.

## Reproduction

Run the existing atlas build. The generated forecast-robustness.json contains daily and provider paired differences, leave-one-provider-out scoring sensitivity and resampling intervals. forecast-uncertainty.json retains the complete issued probability and interval forecasts, calibration cutoff dates, matched metrics and reliability bins. The Research findings view provides both interval alternatives, selectable comparisons and filtered provider CSV export. Use the JSON artefacts for independent numerical reproduction.

## Remaining research gates

Publication vintages are not established. The source data covers a single winter and the same cohort used for exploratory model development. Provider-disjoint training has since been evaluated within this winter (see [provider transfer](provider-transfer.md)). No independent-season or prospective operational validation has been completed. Neither the 95% threshold nor the 50% alert rule should be treated as a clinical decision rule. The optional BuildML 2.7.1 parity proof subsequently passed for the pooled and provider-disjoint point forecasts. It does not cover the residual interval methods.
