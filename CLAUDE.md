# alphastream-next

## What this is
A new model built on company fundamentals and trading volume.
It replaces the old alphastream model. That model found no proven edge over the pool it picked from.
Everything runs on this Mac. There is no server and no cloud database.

## Before you build
Ask Kevin which data sources to use and what the model should predict.
Do not guess either one.

## Stack
- Python 3.11 in `.venv`. Settings come from `.env` (copy `.env.example`).
- DuckDB, one file at `$DATA_DIR/warehouse.duckdb`.
- Raw pulls are Parquet files under `$DATA_DIR/raw/<source>/`, one file per pull.
- This one repo holds loading, features, the model, checks and reports.
- No Airflow at first. When a pull must run daily, add a launchd job that runs one script.
- The Python package is `engine`. It never carries the repo name, so a rename touches nothing in the code.

## Data rules
These come from the old system's mistakes. Each one cost it real money or a false result.
1. Keep every raw pull exactly as received. A new version is a new file. Never overwrite one.
2. Stamp every row with the time it arrived (`fetched_at`).
3. Stamp every fundamental with the time it became public (`public_at`, the filing's acceptance time).
4. A restated number keeps both versions. The model sees the version that was public on its decision date.
5. A check fails the build when any feature uses data from after its decision date.
6. Use trading days only. Never fill a weekend or holiday with the next session's value.
7. Returns include dividends and splits.
8. Keep delisted companies in every pool and every backtest.
9. A source that keeps no history starts collecting daily on day one. Missed days cannot be filled in honestly later.

## Judging the model
1. Write the test down before running it: the win condition, the holdout period and the readout date. Commit it first.
2. Compare against the plain pool the model picks from. Beating zero proves nothing.
3. Seal a holdout period and use it once.
4. When nothing beats the pool, say "no proven edge". Never say "random".

## The old system on this Mac
The old system now runs here from about 04:00 to 12:00 every day, on the local Postgres (database `staging`) with its own Airflow.
- Never write to its databases.
- Schedule heavy jobs outside that window.
- You may read its tables as a starting point. It already holds SEC filings and daily prices with volume. Copy what you use into this repo's own raw files, with the date you copied it.

## Limits
- DuckDB allows one writing program at a time. The pipeline writes. A dashboard reads a copy, or opens the file read only between runs.
- The disk is nearly full. Keep raw files compressed and check free space before a large pull.

## Working rules
- Work on a branch and merge with `--no-ff`. Never commit straight to main.
- No Claude attribution in commits or pull requests.
- Never commit `.env` or anything under `data/`.
- The GitHub repo stays private.
- Write for Kevin at a high level: short plain sentences, meaning before machinery, no dashes.

## Renaming
`tools/rename.sh <new-name>` renames the GitHub repo, points the remote at it and updates this file, the README and `pyproject.toml`. Then move the folder by hand.
