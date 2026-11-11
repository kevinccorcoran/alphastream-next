# alphastream-next

## What this is
A new model built on company fundamentals and trading volume.
It replaces the old alphastream model. That model found no proven edge over the pool it picked from.
Everything runs on this Mac. There is no server and no cloud database.

## Before you build
Ask Kevin which data sources to use and what the model should predict.
Do not guess either one.

## Sources
- Fundamentals: the SEC, chosen 2026-11-03. The history loads once from its nightly bulk files (`sec-fetch-history`). Daily updates come from its API (`sec-fetch-daily`), which also saves a dated copy of the ticker list each run.
- Every SEC request carries `SEC_USER_AGENT` from `.env`. Stay under 10 requests a second.
- The SEC's acceptance time (`acceptanceDateTime`) is true UTC. Filing headers show the same moment in US Eastern. Checked on 2026-11-03.
- Prices and volume: not chosen yet.

## Stack
- The engine runs in Docker, here and later on a server. One command per job: `docker compose run --rm engine <job>`.
- Python 3.11. `.venv` holds the tests and tools. It never opens the live warehouse.
- Settings come from `.env` (copy `.env.example`).
- DuckDB. The live warehouse sits in the Docker volume `engine_warehouse`. Only the engine opens it.
- Each job that writes ends by swapping a fresh copy into `$DATA_DIR/warehouse.duckdb`. DBeaver and notebooks open that copy read only.
- Raw pulls stay exactly as received under `$DATA_DIR/raw/<source>/`, one folder per pull. Each file sits beside a note of its URL, arrival time and checksum.
- The warehouse has one schema per layer. `raw` holds each source's data as received. Then come `clean`, `features`, `predictions` and `backtest`.
- This one repo holds loading, features, the model, checks and reports.
- Dagster runs the pipeline, chosen 2026-11-03 instead of Airflow. `src/engine/pipeline.py` makes each layer an asset built by one engine job.
  `docker compose up -d` starts it in two containers from one image: the daemon keeps the schedule and the catch-up and runs the jobs; the webserver shows them at http://localhost:3000 and never opens the warehouse.
  A run still going after 4 hours is cancelled, so a run cut off by a restart cannot hold the one slot forever.
  All of as-next's data is in DuckDB. Dagster keeps only its own run log, a small SQLite file in the `engine_dagster` volume. No Postgres.
  It runs one job at a time, because DuckDB allows one writer. `sec-fetch-daily` runs at 13:00 Amsterdam time, after the old system's window.
  When the Mac was off at 13:00 or the run failed, the `catch_up` sensor starts it once the Mac is back, never inside the old system's window. One run fetches every day missed since the last one. The ticker list can't be caught up, so a missed day loses that day's copy.
- The dashboard is the `app` package (Dash) at http://localhost:8060, its own service on the same image.
  It reads only the copy, opened fresh after each swap, and the raw folder. It never opens the live warehouse.
  The compose project is always named `engine`, so an `up` from any checkout replaces the containers instead of doubling them.
- The raw pulls go off site each night after the fetch, with restic (encrypted, versioned, never pruned). Settings in `.env`; empty means no backup.
  The warehouse is not backed up: it can be rebuilt from the raw pulls.
- The Python packages are `engine` and `app`. Neither carries the repo name, so a rename touches nothing in the code.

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
- Its Postgres is not part of the new system. Do not read from it or build on its tables.

## Limits
- DuckDB allows one writing program at a time, and its file lock does not reach from the Mac into Docker. So nothing on the Mac opens the live warehouse. Everything outside the engine reads the copy.
- The disk is nearly full. Keep raw files compressed and check free space before a large pull.

## Working rules
- Work on a branch and merge with `--no-ff`. Never commit straight to main.
- No Claude attribution in commits or pull requests.
- Never commit `.env` or anything under `data/`.
- The GitHub repo stays private.
- Write for Kevin at a high level: short plain sentences, meaning before machinery, no dashes.

## Renaming
`tools/rename.sh <new-name>` renames the GitHub repo, points the remote at it and updates this file, the README and `pyproject.toml`. Then move the folder by hand.
