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

The daily simulation assumes retrospectively available observations were accessible on the day recorded. The publication-date mode instead excludes future and undated releases. Its residuals are reconstructed from the history available at the chosen cutoff, not from saved historical forecasts. A complete publication-date walk-forward evaluation requires actual versioned releases and is not yet implemented.

## Source data

- [NHS England bed availability and occupancy, 2024–25](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-2024-25/)
- [NHS England bed availability and occupancy, 2025–26](https://www.england.nhs.uk/statistics/statistical-work-areas/bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-25-26/)
- [Winter urgent and emergency care reports, 2025–26](https://www.england.nhs.uk/statistics/statistical-work-areas/uec-sitrep/urgent-and-emergency-care-daily-situation-reports-2025-26/)

The intended metric is adult general and acute beds open and occupied at 8am. Do not combine different bed categories or incompatible definitions. See [data contract](docs/data-contract.md).

```bash
python -m capacity.acquire
python -m unittest discover -s tests -v
pip install -r requirements-dev.txt
playwright install chromium
PYTHONPATH=. python tests/browser.py
```

The catalogue discovery step records available file links. It does not assign publication dates from filenames. The first version has not yet inspected or normalized a genuine NHS workbook. BuildML model integration and real-data evaluation are subsequent development tasks.
