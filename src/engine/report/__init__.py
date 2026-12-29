"""The report layer: views for looking at companies. The model never reads them.

Each quarter's newest version and the ratios worked out from the newest numbers, and each company's years counted
back from its newest quarter, also split by statement. Each year shows every money line twice: as filed, and in
August 2012 dollars beside it (revenue_real), from each quarter's twin in clean.fundamentals (price_index.py). The
statements show the same pairs. So the views and the tables under them name the same figure the same way. A view is
a saved query, so it always shows what the tables under it hold now, corrections made later included. That is why the
model reads the clean and features tables instead, where each number is the version that was public on its decision
date: clean.fundamentals for a quarter, clean.fundamentals_trailing for the twelve months ending at it.

The clean and features jobs end by building these views again. Each view is built once the table it reads exists.
Each view is built in a file of its own, named after it."""

import duckdb

from . import (
    balance_sheet_trailing_years,
    cash_flow_trailing_years,
    fundamentals_latest,
    fundamentals_trailing_years,
    income_statement_trailing_years,
    ratios_latest,
)

# The three statements of a report, each with a view of its years counted back. Every number is in exactly one
STATEMENTS = {
    "income_statement": income_statement_trailing_years.NUMBERS,
    "balance_sheet": balance_sheet_trailing_years.NUMBERS,
    "cash_flow": cash_flow_trailing_years.NUMBERS,
}
# Views no longer built, dropped wherever a warehouse still has them: where the views for looking sat before they
# moved here on 2026-11-23, each quarter's statement views, retired on 2026-11-24 because fundamentals_latest
# shows the same numbers, and the price rise, retired on 2026-11-30 when the twins moved into clean.fundamentals
DROPPED = [
    "clean.fundamentals_latest",
    "clean.income_statement_latest",
    "clean.balance_sheet_latest",
    "clean.cash_flow_latest",
    "features.ratios_latest",
    "features.fundamentals_yearly",
    "features.income_statement_yearly",
    "features.balance_sheet_yearly",
    "features.cash_flow_yearly",
    "report.income_statement_latest",
    "report.balance_sheet_latest",
    "report.cash_flow_latest",
    "report.price_rise",
]


def build(con: duckdb.DuckDBPyConnection) -> None:
    for name in DROPPED:
        con.execute(f"drop view if exists {name}")
    held = {name for (name,) in con.execute("select schema_name || '.' || table_name from duckdb_tables()").fetchall()}
    if "clean.fundamentals" not in held:
        return
    con.execute("create schema if not exists report")
    # each view after the ones it reads
    fundamentals_latest.build(con)
    fundamentals_trailing_years.build(con)
    income_statement_trailing_years.build(con)
    balance_sheet_trailing_years.build(con)
    cash_flow_trailing_years.build(con)
    ratios_latest.build(con)
