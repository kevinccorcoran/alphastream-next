"""report.fundamentals_latest: each quarter's newest version, with its years back.

Its figures in dollars are in August 2012 dollars only (revenue_real): the figures as filed are in clean.fundamentals.
Shares and per share figures are no such dollars, so they stay as filed."""

import duckdb

from ..clean import MONEY

# Years back from each company's newest quarter: 0 for the twelve months to it, 1 for the twelve months before, and so
# on. Counted by dates, give or take six weeks, so a missing quarter never shifts the older years.
# A delisted company counts back from its last quarter
YEARS_AGO = "floor((date_diff('day', quarter_end, max(quarter_end) over (partition by cik)) + 45) / 365.25)::integer"


def newest(leave_out: list[str]) -> str:
    """The query behind each quarter's newest version, with its years back, without the columns in leave_out."""
    first = ["cik", "name", "ticker", "exchange", "industry", "type"]
    return f"""
        with newest as (
            select * from clean.fundamentals
            -- rule: Keeps each quarter's newest version
            qualify version = max(version) over (partition by cik, quarter_end)
        )
        select {", ".join(first)},
               -- rule: Counts the years back from the company's newest quarter
               {YEARS_AGO} as years_ago,
               -- rule: Shows the quarter's columns
               * exclude ({", ".join([*first, *leave_out])})
        from newest"""


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"create or replace view report.fundamentals_latest as {newest(leave_out=MONEY)}")
