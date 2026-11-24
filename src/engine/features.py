"""The features layer: what could be known about a company at each moment, built from the clean layer.

features.ratios has the same rows as clean.fundamentals: one per company, per quarter, per version.
Name, ticker, type and industry are today's, as in clean.fundamentals, for finding and grouping companies.
Each ratio uses only numbers public by that row's public_at: the quarter's own version, and for the
quarters before it, the latest version public by then. The ratios known on a date are each company's
latest row public on or before it.
  - twelve month figures add up the last four quarters, and only when those span a year
  - returns divide by the average of the figure now and a year earlier, and stay empty when that is not positive
  - growth compares revenue with a year earlier, twice: the quarter with the same quarter (revenue_growth), and
    the last four quarters with the four before them (ttm_revenue_growth), which one odd quarter moves less.
    The twelve month one stays empty when the year before had no revenue or a negative one: no rate means anything then
Ratios that need a share price wait for a price source."""

import duckdb

TWELVE_MONTHS = ["revenue", "gross_profit", "operating_income", "net_income", "free_cash_flow", "interest_expense"]
FOUR_QUARTERS = "date_diff('day', p3.quarter_end, v.quarter_end) between 250 and 290"  # the last four span a year
YEAR_AGO = "date_diff('day', p4.quarter_end, v.quarter_end) between 340 and 390"  # the quarter a year back
# the four quarters before the last four: they end a year back and span a year themselves
YEAR_BEFORE = f"{YEAR_AGO} and date_diff('day', p7.quarter_end, p4.quarter_end) between 250 and 290"
QUARTERS_BACK = 7  # how many earlier quarters a row reads: three more for its twelve months, then the four before


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists features")
    sums = ",\n               ".join(
        f"case when {FOUR_QUARTERS} then v.{c} + p1.{c} + p2.{c} + p3.{c} end as ttm_{c}" for c in TWELVE_MONTHS
    )
    earlier = "\n        ".join(
        f"asof left join q p{n} on p{n}.cik = v.cik and p{n}.seq = v.seq_{n} and p{n}.public_at <= v.public_at"
        for n in range(1, QUARTERS_BACK + 1)
    )
    back = ", ".join(f"seq - {n} as seq_{n}" for n in range(1, QUARTERS_BACK + 1))
    con.execute(f"""
        create or replace temp table twelve_months as
        with q as (select *, dense_rank() over (partition by cik order by quarter_end) as seq from clean.fundamentals),
        v as (select *, {back} from q)
        select v.cik, v.name, v.ticker, v.type, v.industry, v.quarter_end, v.fiscal_year, v.fiscal_quarter, v.version, v.public_at,
               v.revenue, v.equity, v.current_assets, v.current_liabilities, v.current_debt, v.long_term_debt,
               -- rule: Adds up the last four quarters when they span a year
               {sums},
               -- rule: Takes the quarter a year back, for growth and averages
               case when {YEAR_AGO} then p4.revenue end as revenue_year_ago,
               case when {YEAR_BEFORE} then p4.revenue + p5.revenue + p6.revenue + p7.revenue end as ttm_revenue_year_ago,
               case when {YEAR_AGO} then (v.equity + p4.equity) / 2 end as equity_average,
               case when {YEAR_AGO} then (v.total_assets + p4.total_assets) / 2 end as assets_average
        from v
        -- rule: Uses each earlier quarter as it was known when this row went public
        {earlier}""")
    con.execute("""
        create or replace table features.ratios as
        select cik, name, ticker, type, industry, quarter_end, fiscal_year, fiscal_quarter, version, public_at,
               ttm_revenue, ttm_net_income,
               -- rule: Works out twelve month margins, returns and interest cover
               ttm_gross_profit / nullif(ttm_revenue, 0) as gross_margin,
               ttm_operating_income / nullif(ttm_revenue, 0) as operating_margin,
               ttm_net_income / nullif(ttm_revenue, 0) as net_margin,
               ttm_free_cash_flow / nullif(ttm_revenue, 0) as free_cash_flow_margin,
               ttm_net_income / case when equity_average > 0 then equity_average end as return_on_equity,
               ttm_net_income / case when assets_average > 0 then assets_average end as return_on_assets,
               ttm_revenue / case when assets_average > 0 then assets_average end as asset_turnover,
               ttm_operating_income / nullif(ttm_interest_expense, 0) as interest_coverage,
               -- rule: Takes current ratio and debt to equity at the quarter's end
               current_assets / nullif(current_liabilities, 0) as current_ratio,
               case when coalesce(current_debt, long_term_debt) is not null and equity > 0
                    then (coalesce(current_debt, 0) + coalesce(long_term_debt, 0)) / equity end as debt_to_equity,
               -- rule: Works out growth against a year earlier
               revenue / nullif(revenue_year_ago, 0) - 1 as revenue_growth,
               ttm_revenue / case when ttm_revenue_year_ago > 0 then ttm_revenue_year_ago end - 1 as ttm_revenue_growth
        from twelve_months""")
    # one row per company, quarter and version: a build that would double one stops here
    con.execute("create unique index ratios_key on features.ratios (cik, quarter_end, version)")
    print(f"features.ratios  {con.execute('select count(*) from features.ratios').fetchone()[0]:,} rows", flush=True)
