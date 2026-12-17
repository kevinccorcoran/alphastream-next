"""report.fundamentals_trailing_years: one row per company and year back from its newest quarter.

A year here is any twelve months counted back, so it can end in another month than the company's fiscal year. Each
money line comes twice: as filed, and in today's dollars beside it, from each quarter's twin, in whole dollars. Each
statement's view splits it by statement, with split below."""

import duckdb

from ..clean import CONCEPTS, FLOWS, MONEY
from ..price_index import BASE_OF, DOLLARS_OF

# Trailing years: a year is complete when it has four quarters spanning a year. A flow adds up the four, and stays
# empty unless all four have it. A balance sheet number is the year end's. Earnings per share and average share counts
# stay out: they do not add up across quarters, and the quarter that ends a fiscal year has none of its own
STOCKS = [c for c, (kind, _, _) in CONCEPTS.items() if kind == "stock"]
FULL_YEAR = "count(*) = 4 and date_diff('day', min(quarter_end), max(quarter_end)) between 250 and 290"


def build(con: duckdb.DuckDBPyConnection, prices: bool = False) -> None:
    """prices: whether the warehouse holds the price index. Without it today's dollars stay empty."""
    rise = (
        f"""(select max(value) filter (where month = date '{DOLLARS_OF}')
                    / max(value) filter (where month = date '{BASE_OF}')
             from (select month, arg_max(value, fetched_at) as value from raw.price_index group by month))"""
        if prices
        else "null::double"
    )
    today = ",\n                   ".join(f"l.{c}_real * p.rise as {c}_today" for c in MONEY)
    flows = ",\n               ".join(
        f"case when {FULL_YEAR} and count({c}) = 4 then sum({c}) end as {c}"
        + (
            f",\n               case when {FULL_YEAR} and count({c}_today) = 4 then sum({c}_today) end as {c}_today"
            if c in MONEY
            else ""
        )
        for c in FLOWS
    )
    stocks = ",\n               ".join(
        f"max({c}) filter (where is_year_end) as {c}"
        + (f", max({c}_today) filter (where is_year_end) as {c}_today" if c in MONEY else "")
        for c in STOCKS
    )
    whole = ", ".join(f"round({c}_today)::bigint as {c}_today" for c in MONEY)
    con.execute(f"""
        create or replace view report.fundamentals_trailing_years as
        with prices as (
            -- rule: Takes how much prices rose from the twins' month, BASE_OF, to today's, DOLLARS_OF
            select {rise} as rise
        ),
        q as (
            select l.*, l.quarter_end = max(l.quarter_end) over (partition by l.cik, l.years_ago) as is_year_end,
                   -- rule: Turns each quarter's 2012 dollars into today's
                   {today}
            from report.fundamentals_latest l, prices p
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
                   -- rule: Names the month whose prices today's dollars are at
                   date '{DOLLARS_OF}' as todays_dollars_month
            from q
            -- rule: Makes one row per company and year, counted back from its newest quarter
            group by cik, years_ago
        )
        -- rule: Rounds today's dollars to whole dollars: the price change leaves fractions of a cent
        select * replace ({whole})
        from years""")


def split(con: duckdb.DuckDBPyConnection, statement: str, numbers: list[str]) -> None:
    """One statement's view of these years: its numbers, each money line with today's dollars beside it."""
    keys = ["cik", "name", "ticker", "type", "industry", "years_ago", "year_end", "fiscal_year", "fiscal_quarter"]
    kept = [n for n in numbers if n in FLOWS or n in STOCKS]
    lines = ", ".join(f"y.{n}, y.{n}_today" if n in MONEY else f"y.{n}" for n in kept)
    con.execute(f"""
            create or replace view report.{statement}_trailing_years as
            -- rule: Keeps the {statement.replace("_", " ")} numbers, each in today's dollars beside it
            select {", ".join(f"y.{k}" for k in [*keys, "complete"])}, {lines}, y.todays_dollars_month
            from report.fundamentals_trailing_years y""")
