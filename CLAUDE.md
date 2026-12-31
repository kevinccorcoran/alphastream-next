# alphastream-next

## What this is
The data system for a new model built on company fundamentals and trading volume. The model itself is built in the private repo `alphastream-next-models`.
It replaces the old alphastream model. That model found no proven edge over the pool it picked from.
It runs in Docker with DuckDB: on Kevin's Mac today, on a Linux server later. There is no cloud database.

## Decisions that stay Kevin's
The data sources, what the model predicts, and each test's win condition, holdout and readout date.
Ask Kevin before building on any of them. Do not guess.

## Sources
- Fundamentals: the SEC, chosen 2026-11-03. The history loads once from its nightly bulk files (`sec-fetch-history`). Daily updates come from its API (`sec-fetch-daily`), which also saves a dated copy of the ticker list each run.
- Report pages: the SEC archive's pages of the reports that gave a net income figure with both signs, chosen 2026-12-01 (`sec-fetch-pages` once, then each daily run after its pull). Only the printed page shows which sign is right (`src/engine/pages.py`). Each page stays whole on disk, and its lines about net income are kept word for word in `raw.sec_page_lines`.
- Data files: a report's own data file, from the SEC archive, for each report filed since 2012 whose figures the SEC's tables hold none of, chosen 2026-12-22 (`sec-fetch-files` once, then each daily run after its pull). Only when no other report the tables hold figures of gives its date. Each file stays whole on disk, and its figures with no dimension go to `raw.sec_file_facts` (`src/engine/data_files.py`). The clean layer reads them only for those reports, and only the period each report covers. Also read, from 2026-12-26 (#282): the data file of each report the tables hold whose balance sheet there gives equity and no retained earnings, at a company that gives it by the standard name before and after. Only its lines under a name of the company's own that begins with the standard one are kept, as Microsoft's retained deficit from December 2010 to June 2012. The clean layer reads one as the report's retained earnings only where it is a balance on the report's own date, the only such line that day, under the standard name or the standard name and another line, and the tables give the report none that day (`clean.own_retained`). Each figure so taken equals its printed balance sheet's line (`docs/retained_own_names_test.md`: 10 of 10). And from 2026-12-27 (#286): the data file of each report the tables hold whose statements there give an EPS and no weighted average share count on the same basis, for its longest period ending on its date. Only its lines under a name of the company's own that begins with `WeightedAv` are kept, as Hudson Pacific's count in 2013. The clean layer reads one as the report's average count on a basis only where it is in shares, over a quarter or the year so far ending on the report's own date, its name says that basis and not one its EPS is not worked on (`Antidilut`, `Participat`), the tables give the report no count on that basis for that period, no report gives that period a count on that basis more than 1% apart (another share basis, as after a split), and net income over it gives the report's EPS on that basis, one fine enough to check it, within half its last digit (`clean.own_shares`). It names no fiscal year or quarter. Each count so taken equals its printed income statement's line (`docs/own_share_counts_test.md`: 43 of 43 at the second reading).
- Old report pages: the printed pages of the 10-Ks and 10-Qs filed since 2006 before each company's first report with figures in the SEC's tables, chosen 2026-12-24 (#91). The reader passed its second reading test (`docs/old_pages_reading_test_2.md`): 356 of 356 figures equal the page. They were fetched once, each filing's main document and any EX-13 as they came inside it, into `data/old_pages`, outside `raw/` (`config.old_pages_dir`). `sec-load-old-pages` reads each one once and keeps its core figures in `raw.sec_old_page_figures` (`src/engine/old_pages.py`). The clean layer reads them only for reports the SEC's tables and data files hold none of, and they only fill: a page's figure stands only where the build from the filings alone has none at that moment. A balance sheet a thousand or a million times off the company's own before and after it is read in their unit (`clean._sheet_units`). Each such page prints that unit, and each of its figures equals the page (`docs/old_pages_beside_check.md`: 9 pages, 90 of 90 figures).
- Every SEC request carries `SEC_USER_AGENT` from `.env`. Stay under 10 requests a second.
- The SEC's acceptance time (`acceptanceDateTime`) is true UTC. Filing headers show the same moment in US Eastern. Checked on 2026-11-03.
- Price index: the US consumer price index (CPI-U, all items, not seasonally adjusted), from FRED, chosen 2026-11-30 (`price-index-fetch`, in the daily run). It makes old dollars and new ones the same size: every figure in dollars in `clean.fundamentals` has a twin beside it (`revenue_real`), at August 2012's prices (`BASE_OF` in `src/engine/price_index.py`), the last month whose prices every decision date knew, so the ratios get them too. `clean.fundamentals_trailing`, the twelve months ending at each quarter, and the report views carry the same 2012 dollars under the same names: one inflation-free figure everywhere, chosen 2026-12-29. The report views show only those: the figures as filed are in the clean layer. Per share figures stay as filed. Requests to FRED carry no name or email.
- Prices and volume: Massive's grouped daily bars, chosen 2026-12-22 (`massive-fetch`, in the daily run): every US stock's bars for each session, as traded (`adjusted=false`), with volume from every US venue, plus its splits and dividends. Its free plan is enough: 5 requests a minute, 2 years back. The key, `MASSIVE_API_KEY` in `.env`, goes only in a header, never in a URL, because the notes go off site. A session is fetched once it is the next day in New York.
- Prices and volume before Massive's daily bars: the old system's copy, back to 2003, exported once from its Postgres on 2026-12-22 (`tools/export_old_prices.py`, then `old-prices-load`). Its bars were adjusted for each split up to the day it fetched them; `clean.bars` puts them back as traded with Massive's full list of splits (`massive-fetch-history`). Before 2021 it holds about 3,000 stocks a session. A source for the rest is Kevin's call.

## Commands
- `make setup` once, `make check` before every push (it is what CI runs), `make` alone lists the rest.
- One command per job: `docker compose run --rm job <job>`, or `make job JOB=<job>`. `make job` alone lists them.
- Packages change only with `uv add` or `uv lock`, and `uv.lock` is committed with them. `.python-version` pins Python for `.venv`, CI and the image alike.

## Stack
- The engine runs in Docker, the same here and on a server. Python 3.11. `.venv` holds the tests and tools. It never opens the live warehouse.
- Settings come from `.env` (copy `.env.example`). What differs between machines lives there: quiet hours, CPU and memory caps, the image to run. Unset means none.
- DuckDB. The live warehouse sits in the Docker volume `engine_warehouse`. Only the engine opens it.
- Each job that writes ends by swapping a fresh copy into `$DATA_DIR/warehouse.duckdb`. Everything else opens that copy read only.
- Raw pulls stay exactly as received under `$DATA_DIR/raw/<source>/`, one folder per pull. Each file sits beside a note of its URL, arrival time and checksum.
- The warehouse has one schema per layer. `raw` holds each source's data as received. Then come `clean`, `features`, `predictions` and `backtest`.
  `report` holds views for looking only, such as each quarter's newest numbers. They show corrections made later, so the model never reads them.
  `defects` holds each fixed problem's rows from before its fix, kept once and never changed (`src/engine/defects.py`).
  `main` holds the warehouse's map of itself (`src/engine/catalog.py`): what each table and view is built from, each table's key and the columns that point at another table. What each one holds is saved as its own comment.
  Each job also saves the statements it ran to make each table and view (`main.steps`), read from DuckDB's query log.
  Each rule a table's or view's code follows is written beside that code in plain words, on a comment line of its own: `-- rule: Keeps only annual and quarterly reports`. It explains the lines under it, up to a blank line, the next rule or the end of its block. The tests check every table and view has them.
  The filters, the choices that decide which rows a table holds, are each one value in `src/engine/targets.py`: the pool's types and exchanges, the reports the numbers come from, each environment's companies, the first month ranked, the share of its reports a subsidiary files with its parent, and the members that report another's figures. The code that applies a filter reads its value there. Every job saves them (`main.filters`) and counts the rows that break each one. The Map tab's Details view draws each as a where on the table it applies to. A new filter needs its entry in `catalog.filters`.
  Every job saves the map and counts the rows that repeat each key, so each copy carries a checked map. The front end's Map tab draws it.
  Each job also keeps a dated version of the map in `$DATA_DIR/map/` when what the Map tab draws has changed (`src/engine/map_versions.py`). Counts alone never make one. A version is never changed, so the Map tab can draw the map as it was on any date.
  A new table or view needs its entries there, and the tests say so. One without them is flagged on the Map tab. A map that cannot be saved never fails its job.
- This repo holds loading, features, checks and reports. The models live in `alphastream-next-models`.
  Once a daily run succeeds, the engine runs that repo's build on the live warehouse (`models-build`, `src/engine/models_repo.py`), as the old system's pipeline ran its private dbt project after its own.
  It adds that repo's own layers, such as `metrics`, and their entries on the map. Their names and formulas stay in that repo.
  The repo is mounted read only where `MODELS_DIR` points. Unset, make points it at the folder beside the main checkout,
  also from a worktree, where compose alone would mount an empty folder. Production builds only its main branch. A build that fails leaves the daily run's work as it is.
- Dagster runs the pipeline, chosen 2026-11-03 instead of Airflow. `src/engine/pipeline.py` makes each layer an asset built by one engine job.
  `docker compose up -d` starts it in two containers from one image: the daemon keeps the schedule and the catch-up and runs the jobs; the webserver shows them at http://localhost:3000 and never opens the warehouse.
  A run still going after 4 hours is cancelled, so a run cut off by a restart cannot hold the one slot forever.
  All of as-next's data is in DuckDB. Dagster keeps only its own run log, a small SQLite file in the `engine_dagster` volume. No Postgres.
  It runs one job at a time, because DuckDB allows one writer. `sec-fetch-daily` runs at 06:30 Amsterdam time, at night, while the Mac is not in use.
  When the machine was off at 06:30 or the run failed, the `catch_up` sensor starts it once the machine is back, never inside the quiet hours (`QUIET_HOURS`: 9-2 on the Mac, so it waits for the next night). One run fetches every day missed since the last one. The ticker list can't be caught up, so a missed day loses that day's copy.
- The status page is the `status_page` package (Dash) at http://localhost:8060, its own service on the same image.
  It reads only the copy, opened fresh after each swap, and the raw folder. It never opens the live warehouse.
- The compose project is always named `alphastream-data-job` (dev and staging add `-dev` or `-staging`), so an `up` from any checkout replaces the containers instead of doubling them. Both volumes are external, so no compose command can delete them.
- The containers run as a plain user, uid 1000, which owns the data folder, the live warehouse and Dagster's run log.

## Environments
- Production is the default: the schedule, the SEC pulls, the Massive fetch and the backup run only there. Add `ENV=dev` or `ENV=staging` to any `make` command to act on another.
- Each has its own warehouse volume, data folder, run log, ports and image, set in `envs/<env>.env`. Prod 3000 and 8060, staging 3001 and 8061, dev 3002 and 8062.
- Which companies each environment holds lives in `src/engine/targets.py`, like the old system's `ingestion_targets.py`: `TICKERS_SUB` for dev, each with its full history, and `TICKERS_FULL`, the pool, for staging and production. An entry that matches nothing stops the seed. Staging is a full copy of production, made before a risky change and dropped after.
- Both are filled from production's copy with `make seed ENV=<env>`, never from its live warehouse. In them the daily job rebuilds only clean and features. An SEC pull needs `ALLOW_SEC=1` and a Massive fetch `ALLOW_MASSIVE=1`, while production is not fetching.
- The pool (`src/engine/pool.py`, table `clean.pool`) is what the model picks from: ordinary companies on Nasdaq or NYSE, which Kevin can trade, and dead ones that once were, for the years they traded. Production and staging hold only those companies' SEC data, and of each co-filer, a company outside the pool on a member's report, only those reports: since July 2026 the SEC often puts their figures under it. Massive's bars hold every US stock: the pool applies when they are read. The raw files on disk stay whole, so a change of rule needs only `sec-reload-history`.
  A member that is another member's subsidiary, filing its reports with its parent, or that reports another member's figures, stays in the pool and keeps being fetched, but is never ranked from that day on: it would be a duplicate. `clean.subsidiaries` lists each, built with the clean layer.
- Production deploys only from main: `make deploy`. Try a risky change first with `make deploy ENV=staging`.
- A fix is tried before production with `tools/try_fix.sh <pull request> <columns>`: staging becomes a copy of production, is rebuilt with the pull request's code, and the two copies are compared cell by cell (`src/engine/trial.py`).
  Each change lands in the ticket's columns, in what is built from them, or outside. A fix with anything outside does more than its tickets say.
  The front end's Try fix button asks for one by a file in `.trials/requests`, which launchd watches (`tools/launchd`).
  Its Merge and deploy button then puts a tried fix in production, after Kevin confirms: `tools/merge_deploy.sh` merges it,
  deploys main and rebuilds production's numbers, then builds dev from the same main and refills it from production's
  copy, so the two never drift apart. It refuses code its trial did not try, a trial with anything outside,
  code whose unit tests fail once merged into main, and a busy production.
  A deploy goes as soon as it is asked for, by day too: a fix that is ready never waits for the night.
  Trials are heavy, so they run only at night: one asked in the quiet hours waits until they end. While production is
  busy both wait, and `tools/trial_runner.sh` takes them once it is free. A fix a night agent finished goes live as soon as its trial
  is clean, with no click: its request says "live". One that changes the trial, the deploy or their checks never does. A trial Kevin asks
  for runs last, from 07:00, and no other follows it that night, so it is never voided before he can deploy it.
- The raw pulls and the map's versions go off site in the daily run, right after the fetch, with restic (encrypted, versioned, never pruned). Settings in `.env`; empty means no backup.
  The warehouse is not backed up: it can be rebuilt from the raw pulls.
- The Python packages are `engine` and `status_page`. Neither carries the repo name. The front end, the requirement tests and the launchd file name the repo's folder, so a rename touches them too (see Renaming).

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

## Limits
- DuckDB allows one writing program at a time, and its file lock does not reach from the host into Docker. So nothing outside Docker opens the live warehouse. Everything outside the engine reads the copy.
- Keep raw files compressed and check free space before a large pull.

## Working rules
- Work on a branch, open a pull request, and merge it with a merge commit (`--no-ff`). Never commit straight to main.
- A fix for a data problem keeps the problem as it was. Its pull request names the ticket's problem in `src/engine/defects.py`: the table and a where that finds its rows in today's tables. The merge and deploy keeps those rows as `defects.t<ticket>_before` before production's numbers are rebuilt, then posts on the ticket the queries for before and after, with both counts. A kept table is never replaced. A ticket's later fix adds its rows once, by its entry in `LATER`. The merge and deploy refuses a fix for a data problem that names no rows.
- A pull request says in its description which tickets it fixes: `Fixes #N` for the whole ticket, so GitHub closes it when the pull request is merged, and `Part of #N` when some is left. Any other mention changes nothing on the Issues tab. A dash pull request writes `kevinccorcoran/alphastream-next#N`.
- No AI attribution in commits or pull requests.
- Never commit `.env` or anything under `data/`.
- The GitHub repo is public since 2026-12-16, to show the work.
- The models Kevin builds stay private, in `kevinccorcoran/alphastream-next-models`: their tables, formulas, cut-offs and test results. None of that comes here, in code, tickets, pull requests or commit messages. The models list here holds only the investors' rules from books.
- Write plainly: short sentences, meaning before machinery.
- Use one word for each thing: the words in @docs/words.md.

## Renaming
`tools/rename.sh <new-name>` renames the GitHub repo, points the remote at it and updates this file, the README and `pyproject.toml`. Then move the folder by hand, point the front end's `NEXT_*` settings and the requirement tests at it, and install the launchd file again (`tools/launchd`).
