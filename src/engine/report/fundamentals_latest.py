"""report.fundamentals_latest: each quarter's newest version, with its years back."""

import duckdb

# Years back from each company's newest quarter: 0 for the twelve months to it, 1 for the twelve months before, and so
# on. Counted by dates, give or take six weeks, so a missing quarter never shifts the older years.
# A delisted company counts back from its last quarter
YEARS_AGO = "floor((date_diff('day', quarter_end, max(quarter_end) over (partition by cik)) + 45) / 365.25)::integer"


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        create or replace view report.fundamentals_latest as
        with newest as (
            select * from clean.fundamentals
            -- rule: Keeps each quarter's newest version
            qualify version = max(version) over (partition by cik, quarter_end)
        )
        select cik, name, ticker, exchange, industry, type,
               -- rule: Counts the years back from the company's newest quarter
               {YEARS_AGO} as years_ago,
               * exclude (cik, name, ticker, exchange, industry, type)
        from newest""")
