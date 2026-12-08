# Hospital Capacity Replay

Hospital bed occupancy changes from one day to the next. A forecast can look accurate in hindsight if it uses information that had not yet been published at the time of the prediction.

Hospital Capacity Replay separates the observation date from the date on which the information became available. The workspace reconstructs a historical snapshot, produces a next-day baseline forecast and lets the researcher reveal the subsequent observation.

![Synthetic capacity replay example](docs/screenshots/desktop.png)

## Run the example

Python 3.11 or later. The engine and example generator use the standard library.

```bash
python -m capacity.demo
python -m http.server 8000 --bind 127.0.0.1
```

Open http://127.0.0.1:8000/demo/. The example uses three invented trusts and a reproducible random seed. No displayed values are NHS observations.

## Forecast evaluation

The first experiment compares the previous day, same weekday and seven-day mean baselines on common target dates. Earlier residuals provide an empirical interval and a threshold-exceedance estimate. The example uses 95% occupancy and a 50% probability alert threshold solely as research parameters.

![Baseline evaluation on generated observations](docs/screenshots/desktop-evaluation.png)

The daily simulation assumes retrospectively available observations were accessible on the day recorded. The publication-date mode instead excludes future and undated releases. Its residuals are reconstructed from the history available at the chosen cutoff, not from saved historical forecasts. A separate publication-aware experiment now freezes each prediction at its historical origin and calibrates it against outcomes available at the time. The generated `demo/published-evaluation.json` records predictions, data age, scoring vintage, source references and model-specific and common-date metrics. The existing browser evaluation still shows the retrospective experiment.

## Source data

- [NHS England bed availability and occupancy, 2024–25](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-2024-25/)
- [NHS England bed availability and occupancy, 2025–26](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-25-26/)
- [Winter urgent and emergency care reports, 2025–26](https://www.england.nhs.uk/statistics/statistical-work-areas/uec-sitrep/urgent-and-emergency-care-daily-situation-reports-2025-26/)

The intended metric is adult general and acute beds open and occupied at 8am. Do not combine different bed categories or incompatible definitions. See [data contract](docs/data-contract.md).

```bash
python -m capacity.acquire
pip install -r requirements-data.txt
python -m unittest discover -s tests -v
pip install -r requirements-dev.txt
playwright install chromium
PYTHONPATH=. python tests/browser.py
```

The catalogue discovery step records available file links. It does not assign publication dates from filenames. A reviewed mapping adapter now supports local CSV and row-oriented Excel sources, with a source hash and row-level provenance manifest. The NHS catalogue currently returns no downloadable links in automated checks. No genuine workbook has yet been inspected or normalized; see the data contract for the manual source mapping process. BuildML model integration and real-data evaluation are subsequent development tasks.

## Evaluate versioned releases

After importing releases into a SQLite database, run:

```bash
python -m capacity.backtest --db data/releases.sqlite --trust TRUST_CODE --start 2025-11-01 --end 2026-01-31 --scoring-as-of 2026-02-28 --output results/published.json
```

The date range describes forecast targets. Each prediction is made at the end of the preceding day. The scoring date fixes the version of the observed outcome used for evaluation. It must be at least as late as the last target date. The latest-available and available seven-day mean baselines use the most recent published observation, rather than assuming yesterday's report is already available. The weekday baseline retains its exact seven-day lag. The seven-day mean requires seven consecutive observed dates.

The default calibration window is 90 days with at least 30 previously published outcomes. Model-specific and common-date metrics are reported separately, so a method cannot appear more accurate simply by declining difficult forecasts. Point and calibrated sample counts are also separated. These are research estimates, not operational or clinical recommendations.
