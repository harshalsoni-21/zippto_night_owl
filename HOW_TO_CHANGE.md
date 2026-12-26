# How to change the project

Line numbers below refer to the current files and can move after edits.

## Settings and filters

- Launch date: `common.py:16`.
- Night start and end: `common.py:17-18`.
- The five hour bands: `common.py:23`.
- Input and output file names: `common.py:8-15`.
- Main chart colours: `common.py:19-22`; Streamlit theme and font: `.streamlit/config.toml`.
- City, hour band, week, and experiment-group filters: `app.py:322-325`.

## Dashboard

- The six filtered KPIs are built in `app.py:124-141`.
- Overview charts and their short explanations are in `app.py:167-230`.
- Experiment charts are in `app.py:232-293`.
- Order-level drill-down and forecast are in `app.py:295-312`.
- The three tabs are created in `app.py:331`.

## Analysis and report

- The per-order margin formula is in `common.py:68-78`.
- Fixed night-store cost and city margin calculations are in `analysis.py:81-118` and `analysis.py:285-319`.
- Experiment checks, confidence intervals, and p-values are in `analysis.py:120-282`.
- All 12 answers are printed by `answers.py`; `report.py` calculates and writes the project report to `README.md`.
- Goods margin, packaging, and night-store cost inputs are in `cost_sheet.json:2-4`; hourly rider costs are in `cost_rider_by_hour.csv`.
- Cleaning rules are in `clean.py`; shared city names and hour bands are in `common.py`.

After changing an input or cleaning rule, run `py clean.py`, `py answers.py`, `py experiment.py`, and `py report.py`, then start the dashboard with `py -m streamlit run app.py`.
