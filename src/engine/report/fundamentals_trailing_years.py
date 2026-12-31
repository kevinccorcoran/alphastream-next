"""report.fundamentals_trailing_years: one row per company and year back from its newest quarter.

A year here is any twelve months counted back, so it can end in another month than the company's fiscal year. Each
money line is in August 2012 dollars (revenue_real), from each quarter's twin in clean.fundamentals, in whole dollars.
The figures as filed are in the clean layer. Each statement's view splits it by statement, with split below.

These years are every quarter's newest numbers, for looking. A test reads clean.fundamentals_trailing, where each
quarter's twelve months are as they could be known when it went public (trailing.py)."""

import duckdb

from ..clean import CONCEPTS, FLOWS, MONEY
from ..price_index import BASE_OF

# Trailing years: a year is complete when it has four quarters spanning a year. A flow adds up the four, and stays
# empty unless all four have it. A balance sheet number is the year end's. Earnings per share and average share counts
# stay out: they do not add up across quarters, and the quarter that ends a fiscal year has none of its own
STOCKS = [c for c, (kind, _, _) in CONCEPTS.items() if kind == "stock"]
FULL_YEAR = "count(*) = 4 and date_diff('day', min(quarter_end), max(quarter_end)) between 250 and 290"


def shown(figure: str) -> str:
    """The column a figure has in the report views: its 2012 dollars, or the figure itself when it is no money."""
    return f"{figure}_real" if figure in MONEY else figure


def build(con: duckdb.DuckDBPyConnection) -> None:
    flows = ",\n                   ".join(
        f"case when {FULL_YEAR} and count({c}) = 4 then sum({c}) end as {c}" for c in map(shown, FLOWS)
    )
    stocks = ",\n                   ".join(f"max({c}) filter (where is_year_end) as {c}" for c in map(shown, STOCKS))
    whole = ", ".join(f"round({c}_real)::bigint as {c}_real" for c in MONEY)
    con.execute(f"""
        create or replace view report.fundamentals_trailing_years as
        with q as (
            select l.*, l.quarter_end = max(l.quarter_end) over (partition by l.cik, l.years_ago) as is_year_end
            from report.fundamentals_latest l
        ),
        years as (
            select cik, any_value(name) as name, any_value(ticker) as ticker, any_value(type) as type,
                   any_value(industry) as industry, years_ago, max(quarter_end) as year_end,
                   max(fiscal_year) filter (where is_year_end) as fiscal_year,
                   max(fiscal_quarter) filter (where is_year_end) as fiscal_quarter,
                   count(*) as quarters, {FULL_YEAR} as complete,
                   -- rule: Adds up four quarters into one year, only when all four are there
                   {flows},
                   -- rule: Takes balance sheet numbers from the year's last quarter
                   {stocks},
                   -- rule: Names the month whose prices the 2012 dollars are at
                   date '{BASE_OF}' as real_dollars_month
            from q
            -- rule: Makes one row per company and year, counted back from its newest quarter
            group by cik, years_ago
        )
        -- rule: Rounds 2012 dollars to whole dollars: the price change leaves fractions of a cent
        select * replace ({whole})
        from years""")


def split(con: duckdb.DuckDBPyConnection, statement: str, numbers: list[str]) -> None:
    """One statement's view of these years: its numbers, each money line in 2012 dollars."""
    keys = ["cik", "name", "ticker", "type", "industry", "years_ago", "year_end", "fiscal_year", "fiscal_quarter"]
    lines = ", ".join(f"y.{shown(n)}" for n in numbers if n in FLOWS or n in STOCKS)
    con.execute(f"""
            create or replace view report.{statement}_trailing_years as
            -- rule: Keeps the {statement.replace("_", " ")} numbers, money in 2012 dollars
            select {", ".join(f"y.{k}" for k in [*keys, "complete"])}, {lines}, y.real_dollars_month
            from report.fundamentals_trailing_years y""")
