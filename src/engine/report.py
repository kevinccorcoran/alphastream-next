"""The report layer: views for looking at companies. The model never reads them.

Each quarter's newest version and the ratios worked out from the newest numbers, and each company's years counted
back from its newest quarter, also split by statement. Each year shows every money line twice: as filed, and in today's dollars beside it: each quarter's
twin in clean.fundamentals, in August 2012 dollars, raised to today's prices (price_index.py). The statements show the
same pairs. Today's dollars are for looking only: no decision date knew today's prices. A view is a saved query, so
it always shows what the tables under it hold now, corrections made later included. That is why the model reads the clean and features tables instead, where each number is the version that
was public on its decision date.

The clean and features jobs end by building these views again. Each view is built once the table it reads exists."""

import duckdb

from .clean import CONCEPTS, FLOWS, MONEY
from .features import RATIOS, twelve_months
from .price_index import BASE_OF, DOLLARS_OF

# Years back from each company's newest quarter: 0 for the twelve months to it, 1 for the twelve months before, and so
# on. Counted by dates, give or take six weeks, so a missing quarter never shifts the older years.
# A delisted company counts back from its last quarter
YEARS_AGO = "floor((date_diff('day', quarter_end, max(quarter_end) over (partition by cik)) + 45) / 365.25)::integer"
# The three statements of a report, each with a view of its years counted back. Every number is in exactly one
STATEMENTS = {
    "income_statement": [
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "research_and_development",
        "selling_general_admin",
        "operating_expenses",
        "operating_income",
        "interest_expense",
        "pretax_income",
        "income_tax",
        "net_income",
        "eps_basic",
        "eps_diluted",
        "shares_basic_average",
        "shares_diluted_average",
    ],
    "balance_sheet": [
        "cash",
        "short_term_investments",
        "receivables",
        "inventory",
        "current_assets",
        "property_plant_equipment",
        "goodwill",
        "intangibles",
        "total_assets",
        "accounts_payable",
        "current_debt",
        "current_liabilities",
        "long_term_debt",
        "total_liabilities",
        "retained_earnings",
        "equity",
        "shares",
    ],
    "cash_flow": [
        "operating_cash_flow",
        "depreciation_amortization",
        "stock_compensation",
        "capex",
        "investing_cash_flow",
        "financing_cash_flow",
        "dividends_paid",
        "buybacks",
        "free_cash_flow",
    ],
}
# Trailing years: a year is complete when it has four quarters spanning a year. A flow adds up the four, and stays
# empty unless all four have it. A balance sheet number is the year end's. Earnings per share and average share counts
# stay out: they do not add up across quarters, and the quarter that ends a fiscal year has none of its own
STOCKS = [c for c, (kind, _, _) in CONCEPTS.items() if kind == "stock"]
FULL_YEAR = "count(*) = 4 and date_diff('day', min(quarter_end), max(quarter_end)) between 250 and 290"
# Views no longer built, dropped wherever a warehouse still has them: where the views for looking sat before they
# moved here on 2026-11-23, each quarter's statement views, retired on 2026-11-24 because fundamentals_latest
# shows the same numbers, and the price rise, retired on 2026-11-30 when today's dollars moved into clean.fundamentals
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
    if "clean.fundamentals" in held:
        _latest(con)
        _trailing_years(con, "raw.price_index" in held)
        _ratios(con)


def _latest(con: duckdb.DuckDBPyConnection) -> None:
    """Each quarter's newest version with its years back."""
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


def _trailing_years(con: duckdb.DuckDBPyConnection, prices: bool = False) -> None:
    """One row per company and year back from its newest quarter, then one view per statement on top. A year here is
    any twelve months counted back, so it can end in another month than the company's fiscal year. Each money line
    comes twice: as filed, and in today's dollars beside it, from each quarter's twin, in whole dollars.
    prices: whether the warehouse holds the price index. Without it today's dollars stay empty."""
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
    keys = ["cik", "name", "ticker", "type", "industry", "years_ago", "year_end", "fiscal_year", "fiscal_quarter"]
    for statement, numbers in STATEMENTS.items():
        kept = [n for n in numbers if n in FLOWS or n in STOCKS]
        lines = ", ".join(f"y.{n}, y.{n}_today" if n in MONEY else f"y.{n}" for n in kept)
        con.execute(f"""
            create or replace view report.{statement}_trailing_years as
            -- rule: Keeps the {statement.replace("_", " ")} numbers, each in today's dollars beside it
            select {", ".join(f"y.{k}" for k in [*keys, "complete"])}, {lines}, y.todays_dollars_month
            from report.fundamentals_trailing_years y""")


def _ratios(con: duckdb.DuckDBPyConnection) -> None:
    """The ratios worked out from each quarter's newest numbers, with their years back. A later correction of an
    earlier quarter shows here, where features.ratios_as_known keeps it out of every row that went public before it."""
    con.execute(f"""
        create or replace view report.ratios_latest as
        with twelve_months as ({twelve_months("report.fundamentals_latest", as_known=False, extra="v.years_ago,")})
        select cik, name, ticker, type, industry, years_ago, quarter_end, fiscal_year, fiscal_quarter, version,
               public_at,
               {RATIOS}
        from twelve_months""")
