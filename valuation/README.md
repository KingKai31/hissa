# valuation — `hissa_value`: P10–P90 land value band + backtest
- Inputs (CSV, see `hissa_value/schemas.py`): guidance/ready-reckoner rates, sale-deed comps (MH IGR Index-II / KA Kaveri fields), parcel features. Real files go in `data/raw/{guidance,comps}.csv` (never committed); the backtest uses them if present, else synthetic.
- Method: floor = guidance value; comps ratio-to-guidance, time-adjusted (capped at the revision rate), plot-size elasticity, irrigated/dry via guidance rates; village pool (>=5) else taluka pool.
- Band: split-conformal with village-grouped calibration (each calibration comp predicted from other villages only). Lender sees P10.
- Grades: A >=10 comps & P90/P10<=1.8; B P90/P10<=2.0; C up to 2.5; ABSTAIN if comps<5, P90/P10>2.5, non-ag/peri-urban, unresolved title, area mismatch >10%.
- Output always carries range + grade + reasons (`Valuation.as_dict()`).
- Run (from `valuation/`): `pip install -e .[dev]`, `python -m pytest`, `python -m backtest.run [--seed N]` -> `backtest/reports/report.{md,json}`.
- Backtest: temporal split (oldest 70% train) + leave-one-village-out; baseline = guidance value alone.
