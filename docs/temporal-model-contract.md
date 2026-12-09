# Pooled forecast experiment

## Research question

Can a model trained across hospitals improve the next-day occupancy forecast beyond persistence? Does lagged operational context add value beyond bed history?

The previous adaptive experiment had a mean absolute error of 1.8326 percentage points against persistence at 1.8205 on 10,033 matched provider-days. It reduced bias but did not improve average error. The new experiment retains that negative result and compares two fixed-design ridge models.

## Feature and timing contract

| Feature group | Input | Earliest assumed availability |
| --- | --- | --- |
| Bed history | Occupancy at lags 1, 2 and 7, mean of seven prior days, lag 1 minus lag 2 | Observation day in the retrospective experiment |
| Capacity | Previous day's open beds divided by 1,000 | Previous observation day |
| Calendar | Sine and cosine encoding of target weekday | Known before origin |
| Discharge | Previous day's remaining patients who no longer meet criteria to reside per 100 previous-day open beds | Previous observation day |
| Ambulance | Previous day's handovers over 60 minutes / known-time handovers | Previous observation day |
| Missingness | Explicit flags for each unavailable operational feature | Previous observation day |

Calendar days are exact, not previous available rows. Seven consecutive valid occupancy observations are required. The contextual model does not drop a row because of an unavailable operational feature. It uses zero with a separate missingness flag. An ambulance ratio is unavailable if the numerator, denominator or total fails the reviewed count relationship. No same-day operational values, monthly aggregates, provider identifiers or England aggregate enter the training features.

This is a consolidated-data simulation. The assumed availability of a lagged observation does not establish that it had actually been published by that date. The separate synthetic vintage experiment demonstrates how a genuine publication-aware workflow would operate.

## Fit and evaluation

The target is the observed occupancy minus persistence, in percentage points. Ridge regularization is fixed at 100. A new model is fitted at the first target date in each calendar week. Training includes all eligible provider observations strictly before that date, including earlier holdout weeks as their outcomes become historically observable in the simulation. At least 14 distinct training dates are required. Standardization and coefficients are fitted on training data alone. Forecasts are clipped to 0–100%. No hyperparameter search is performed on this winter.

The fixed evaluation interval is 12 January to 29 March 2026. The five-model comparison is scored on the same dates. It reports pooled MAE, RMSE, signed bias, equal-provider MAE and MAE during observed occupancy of at least 95%. The operational-context subset is a separate sensitivity analysis, not a replacement for the full cohort. Issuance in this experiment is counted among eligible seven-lag feature rows, not all target dates. The earlier three-baseline cohort report retains all 10,318 target opportunities. The ridge candidates are point forecasts only.

The generated JSON includes each issued point prediction and weekly fit cutoffs for independent reproduction. The atlas refuses to publish the full experiment if its scored cohort differs from the verified baseline cohort. The [uncertainty experiment](forecast-robustness.md) separately applies strictly earlier residual calibration.

## BuildML numerical parity

The optional BuildML 2.7.1 proof uses externally injected train/test memberships, training-only standardisation and a scikit-learn Ridge estimator with the same regularisation. Validation run [151](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48172878976) reproduced all 10,033 scored pooled predictions and all 10,033 provider-disjoint predictions across 11 and 55 fits respectively. Maximum point differences were below 3e-13 percentage points. This establishes point-forecast parity for these fixed experiments, not general compatibility across every BuildML workflow. The NumPy implementation remains the reference; the atlas does not need BuildML.

## Source scope

The independently mapped discharge and ambulance worksheets represent different reporting populations. Provider code joins are explicit. Missing coverage is not zero. The COVID patient and NHS 111 series are independently mapped and presented as separate descriptive context under the [additional source contract](additional-winter-sources.md). They do not enter the models. The staff-absence dates remain quarantined. The full results are exploratory and cannot establish prospective generalisation or clinical utility.
