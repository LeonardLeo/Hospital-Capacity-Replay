# Hospital Capacity Replay

Hospital bed occupancy is easy to describe after the event. Forecasting it is more difficult, particularly when the underlying reports are published or revised after the date they describe.

This project explores both problems. The NHS research atlas examines actual English hospital capacity and tests next-day occupancy forecasts. A separate synthetic replay demonstrates the difference between observation dates and the dates when information becomes available.

## What the research found

On 10,033 matched provider-day observations from 131 hospitals, a simple pooled regression improved on yesterday's occupancy as a forecast. Excluding each tested hospital from model fitting retained most of that improvement.

| Point forecast | MAE (percentage points) |
| --- | ---: |
| Previous day | 1.8205 |
| Same weekday | 2.1569 |
| Seven-day mean | 1.8550 |
| Adaptive baseline selection | 1.8326 |
| Beds-only ridge regression | 1.6331 |
| Ridge with operational context | 1.6396 |
| Provider-disjoint ridge | 1.6472 |

The beds-only model reduced MAE by 10.29% overall and improved 110 of 131 providers. The provider-disjoint experiment reduced MAE by 9.52%, with improvement in each of its five groups and all three evaluation months. Adding discharge and ambulance features did not improve overall MAE.

Across a separate matched calibration population of 8,199 observations, beds-only ridge reduced the Brier score from 0.10057 to 0.08532. The original nominal 80% intervals covered 74.07% of outcomes. A conservative rank alternative covered 86.01% but produced wider intervals and a worse interval score. Both alternatives remain available.

These are retrospective findings from one consolidated winter, not independent-season or real-time validation. The pressure and alert thresholds are experimental parameters, not clinical recommendations.

## Explore the atlas

The browser application is self-contained and does not need a running web server.

| View | What to explore |
| --- | --- |
| Monthly capacity | Compare national, regional, ICB and provider-level occupancy and capacity across 24 reporting months. |
| Winter replay | Inspect original daily observations, forecast baselines, capacity sensitivity and operational context. |
| Forecast evaluation | Compare matched baseline, adaptive and pooled-regression errors by date and provider. |
| Research findings | Examine paired error gains, cluster and calendar-block sensitivity intervals, reliability plots and prediction interval alternatives. |
| Provider transfer | Compare models fitted without the test providers, investigate deterioration and trace additional forecast errors to original workbook cells. |
| Winter context | Explore confirmed COVID-19 bed counts and separately scoped NHS 111 contact volumes and response rates. |
| Source register | Review workbook mappings, file hashes, coverage and source definitions. |

Generated full-page browser screenshots, runnable HTML, research exports and a checksum manifest are available in the `nhs-source-audit` artefact from the [validation workflow](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/workflows/validate.yml). The viewport previews below are published only after validation.

<!-- ATLAS_SCREENSHOTS_START -->

### Monthly capacity

![Monthly capacity, England and reporting month](docs/atlas-screenshots/desktop-monthly.png)

### Research findings

![Paired forecast error research and sensitivity intervals](docs/atlas-screenshots/desktop-research.png)

### Winter context

![Confirmed COVID patient trends across the winter](docs/atlas-screenshots/desktop-winter-context.png)

[All seven desktop and mobile views](docs/atlas-screenshots/gallery.md) · [Screenshot provenance](docs/atlas-screenshots/manifest.json)

<!-- ATLAS_SCREENSHOTS_END -->

## Run the NHS atlas

Python 3.11 or later. The original NHS files are included under `data/`.

```bash
python -m pip install -r requirements-data.txt
python -m capacity.atlas
```

Open `results/atlas.html` in a browser. The build checks source mappings, independently calculated forecast metrics and the fixed evaluation populations before writing the research artefacts.

A separate monthly-only build is available:

```bash
python -m capacity.atlas --monthly-only --output results/monthly-atlas.html
```

## Data and timing

The monthly series contains 24 original CSV files and 202,464 source rows. It uses published adult general and acute bed totals, preserving the original geographic reporting levels. Monthly summaries are not used as daily forecast observations.

The winter workbook covers 24 November 2025 to 29 March 2026, with 134 providers and 126 reporting dates. The adult general and acute metric refers to open and occupied beds at 8am. The national All Acute Trusts row remains separate from the training cohort. Discharge and ambulance mappings are checked against 92,232 original supplementary source cells. The COVID patient series covers all 134 providers plus England. NHS 111 includes 28 service areas plus England. A further 35,280 source counts are independently checked. Both sources are descriptive context only; they are not joined into forecasting. The staff-absence worksheets have 252 conflicting date headings and are quarantined.

The evaluation period begins on 12 January 2026. Models use earlier observations and weekly expanding training windows. The consolidated workbook states a publication date of 2 April 2026. That does not establish when individual earlier observations first became available. The real-data model evaluation therefore assumes daily availability retrospectively.

Original sources: [2024–25 bed availability](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-2024-25/), [2025–26 bed availability](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-25-26/) and [winter urgent and emergency care reports](https://www.england.nhs.uk/statistics/statistical-work-areas/uec-sitrep/urgent-and-emergency-care-daily-situation-reports-2025-26/).

## Research outputs and methodology

| Generated file | Contents |
| --- | --- |
| `monthly.json`, `winter-audit.json` | Source mappings, counts, provenance and file hashes |
| `context-verification.json` | Independently checked discharge and ambulance values |
| `cohort-evaluation.json`, `provider-evaluation.csv` | Matched baseline performance |
| `forecast-diagnostics.json`, `pooled-model.json` | Adaptive diagnostics, regression forecasts and training cutoffs |
| `forecast-robustness.json`, `forecast-uncertainty.json` | Paired error sensitivity, calibration and interval forecasts |
| `provider-transfer.json` | Provider group membership, fit manifests and held-out predictions |
| `provider-failure-analysis.json` | Provider characteristics and original source-cell references for additional errors |
| `additional-source-audit.json` | Verified COVID and NHS 111 values, source coordinates and staff date conflicts |
| `buildml-parity.json` (optional proof) | Version-pinned chronological and provider-disjoint point forecast parity |

For reproduction details, read the [data contract](docs/data-contract.md), [winter source verification](docs/winter-verification.md), [temporal model contract](docs/temporal-model-contract.md), [robustness and uncertainty methodology](docs/forecast-robustness.md) , [provider transfer experiment](docs/provider-transfer.md), and [additional winter source review](docs/additional-winter-sources.md).

## BuildML compatibility proof

The NumPy reference model remains the main forecasting engine. A separate executable proof uses the public BuildML Session API, explicitly injected training and test memberships, training-only standardization, and the same ridge estimator. It compares scored point predictions for the pooled and provider-disjoint experiments. No new library dependency is required to open or build the atlas.

```bash
python -m pip install -r requirements-data.txt "buildml==2.7.1" "scikit-learn==1.6.1" "pandas==2.2.3"
python -m capacity.buildml_parity
```

The proof passed in [validation run 151](https://github.com/LeonardLeo/Hospital-Capacity-Replay/actions/runs/48172878976): 11 pooled fits and 55 provider-disjoint fits reproduced 20,066 scored point forecasts. The largest absolute difference was below 3e-13 percentage points. This establishes equivalence for the fixed point-forecast experiments, not other BuildML workflows.

## Publication-aware replay

The original demonstration uses three invented hospitals, a reproducible random seed and versioned synthetic reports. Unlike the consolidated NHS atlas, it can freeze the historical information available at the prediction date.

```bash
python -m capacity.demo
python -m http.server 8000 --bind 127.0.0.1
```

Open http://127.0.0.1:8000/demo/. The generated HTML can also be opened directly in a browser.

For reviewed versioned releases imported into SQLite, run:

```bash
python -m capacity.backtest --db data/releases.sqlite --trust TRUST_CODE --start 2025-11-01 --end 2026-01-31 --scoring-as-of 2026-02-28 --output results/published.json
```

Each target forecast is frozen at the end of the previous day. The scoring date fixes the version of the observed outcome used for evaluation and must be at least as late as the last target date. The latest-available and available seven-day mean methods use published observations rather than assuming yesterday's report is already available. The seven-day mean requires seven consecutive observed dates. Calibration uses at least 30 earlier available outcomes in a 90-day window.

## Tests

```bash
python -m pip install -r requirements-data.txt
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
playwright install chromium
python -m capacity.demo
python -m capacity.atlas
PYTHONPATH=. python tests/browser.py
PYTHONPATH=. python tests/browser_atlas.py
PYTHONPATH=. python tests/browser_accessibility.py
python -m capacity.monthly
python -m capacity.atlas --monthly-only --output results/monthly-atlas.html
python -m capacity.release_audit
```

`python -m capacity.acquire` records discovered source links without inferring publication dates. `python -m capacity.monthly` and `python -m capacity.inspect_workbooks` reproduce source audits independently of the browser.

Source attribution: contains information from NHS England published under the Open Government Licence, where applicable. See [source attribution and release boundaries](docs/source-attribution.md).

This is an independent research prototype using aggregate NHS England statistics. It is not an NHS product, live capacity feed or clinical decision tool.
