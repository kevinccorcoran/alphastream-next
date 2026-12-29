# The engine

The pipeline's code. Each job is one command, `python -m engine <job>`, listed in `jobs.py` and in [docs/running.md](../../docs/running.md#jobs).
The files are listed in the order the data flows. A test fails when a file has no line here.
A layer in a folder has one file per table or view, named after it.

## Sources
- `sec.py`: fetches the SEC's filings, the history once and then each day's new ones, and loads them into the raw tables. It also loads the old report pages kept on disk.
- `pages.py`: reads a report's printed page, which settles the sign of a net income figure filed with both signs.
- `data_files.py`: reads a report's own data file, for a report whose figures the SEC's tables hold none of, or for its retained earnings or its average share counts under the company's own names.
- `old_pages.py`: reads the core figures and the other lines of the income statement, balance sheet and cash flow statement from an old report's printed page, for the quarters before its company's first report with figures in the SEC's tables.
- `text_pages.py`: finds the tables of an old report set as plain text, by where each number stands on its line, so `old_pages.py` reads them by the same rules.
- `price_index.py`: fetches the US consumer price index, which puts old dollars and new dollars on one scale.
- `massive.py`: fetches every US stock's daily bars from Massive, as traded, with the splits and dividends.
- `old_prices.py`: loads the old system's copy of the daily bars, back to 2003, exported once from its Postgres.

## The pool
- `pool.py`: decides which companies are in the pool, `clean.pool`, and so which companies' SEC data production holds.

## Clean
- `checks.py`: finds the figures that cannot be right, `clean.bad_figures`, before the quarters are built.
- `clean.py`: builds the clean layer: each company's figures for each quarter, every version as it became public.
- `trailing.py`: builds `clean.fundamentals_trailing`, the twelve months ending at each quarter, with the quarters'
  rows and columns: each as it could be known when it went public.
- `prices.py`: builds `clean.prices`, each stock's close for each session with the split and dividend since its last
  bar, tied to its company.
- `bars.py`: builds `clean.bars`, each stock's bars as traded: Massive's, and before them the old system's copy put
  back as traded.
- `faulty.py`: the checks on the numbers once built: empties each wrong figure and keeps every faulty figure, with its ticket and what is done with it, in `clean.faulty_records`.

## Features
- `features.py`: builds the ratios as they could be known at each moment, and each company's rank among the others.

## Report
- `report/`: the report views, for reading only, each in a file named after it. The models never read them.
- `report/fundamentals_latest.py`: each quarter's newest version, with its years back.
- `report/fundamentals_trailing_years.py`: each company's years counted back from its newest quarter, money in 2012 dollars.
- `report/income_statement_trailing_years.py`: the income statement's numbers of those years.
- `report/balance_sheet_trailing_years.py`: the balance sheet's numbers of those years.
- `report/cash_flow_trailing_years.py`: the cash flow statement's numbers of those years.
- `report/ratios_latest.py`: the ratios worked out from each quarter's newest numbers.

## The map
- `catalog.py`: saves the map at the end of every job: each table, what it is built from, its key and its filters.
- `map_versions.py`: keeps a dated version of the map each time it changes.

## Fixes
- `defects.py`: names each data problem's rows, so a fix keeps them as they were before it.
- `trial.py`: compares two copies of the warehouse cell by cell, to try a fix before it goes live.

## Running
- `__main__.py`: runs one job by its name. With no name it lists every job and what it does.
- `jobs.py`: every job, each a single command.
- `models_repo.py`: finds and runs the models repo's build, private, after each daily run, and gives the map its entries.
- `pipeline.py`: the daily run in Dagster: its schedule, its catch up and one asset per layer.
- `config.py`: where the data lives, the settings, and opening and swapping the warehouse.
- `seed.py`: fills dev or staging from production's copy.
- `backup.py`: sends the raw files and the map's versions off site, as a step of the daily run.

## Lists
- `targets.py`: the filters: which companies each environment holds, the pool's types and exchanges, the first month ranked.
- `models.py`: the models list, which the front end's Models tab reads.
