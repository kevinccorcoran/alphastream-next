"""The features layer: what could be known about a company at each moment, built from the clean layer.

features.ratios_as_known has the same rows as clean.fundamentals: one per company, per quarter, per version. It is
named for what it holds: each ratio as it could be known when its row went public. The Try fix trials read it to
show what a fix changes, and the ranks and later tests read it. For looking, report.ratios_latest works the same
ratios out from each quarter's newest numbers.
Name, ticker, type and industry are today's, as in clean.fundamentals, for finding and grouping companies.
Each ratio uses only numbers public by that row's public_at: the quarter's own version, and for the
quarters before it, the latest version public by then. The ratios known on a date are each company's
latest row public on or before it.
  - twelve month figures add up the last four quarters, and only when those span a year
  - returns divide by the average of the figure now and a year earlier, and stay empty when that is not positive
  - growth compares revenue with a year earlier, twice: the quarter with the same quarter (revenue_growth), and
    the last four quarters with the four before them (ttm_revenue_growth), which one odd quarter moves less.
    The twelve month one stays empty when the year before had no revenue or a negative one: no rate means anything then
  - twelve month revenue and profit, and both growths, again in August 2012 dollars (ttm_revenue_real...), from
    the twins in clean.fundamentals, so a size means the same in any year and growth shows what is left once prices
    rose. Every price a twin uses was out by any decision date that uses it: the build stops if one was not
Ratios that need a share price wait for a price source.

features.ranks places each company in the pool on each decision date: each month's end, from RANKS_FROM in
targets.py to today. Before September 2012 most of the pool had no numbers yet, so a rank compared big companies only. Old dollars and today's are not the same size, and companies outgrew prices, so a figure is
compared only with the pool on the same day.
  - the pool on a date is the companies listed that day. Dead ones count for the years they traded. A subsidiary, or
    a member that reports another's figures, counts only before its day in clean.subsidiaries: it would be a duplicate.
    A company Kevin took out of the ranks, because most of its core figures are faulty, never counts (#188)
  - each company's figures are its newest quarter public by the end of that day in New York, in its latest version
    public by then. Never one public after it: the build stops if any is
  - a quarter dated after the day it went public is never the newest one. A few filings carry such a date, and one
    would hold a company's place still for years, until its real quarters passed that date
  - a company whose newest quarter ended more than NEWEST_AT_MOST_DAYS before the date gets no rank that day. It
    missed a report, and old numbers would stand beside everyone else's new ones: Daxor's last report covers 2011, and
    it was still ranked on it in 2026. It stays in the pool, with no quarter and no figures, until its next report
  - each figure's rank runs from 0, the lowest, to 1, the highest, beside the figure itself and how many companies
    it was taken among. An empty figure gets no rank and does not count
  - five size groups by twelve month revenue, 1 the smallest, and each figure's rank again inside its group"""

from datetime import date, timedelta

import duckdb

from engine import clean, price_index, targets

TWELVE_MONTHS = ["revenue", "gross_profit", "operating_income", "net_income", "free_cash_flow", "interest_expense"]
TWELVE_MONTHS_REAL = ["revenue", "net_income"]  # the twelve month figures also kept in 2012 dollars
FOUR_QUARTERS = "date_diff('day', p3.quarter_end, v.quarter_end) between 250 and 290"  # the last four span a year
YEAR_AGO = "date_diff('day', p4.quarter_end, v.quarter_end) between 340 and 390"  # the quarter a year back
# the four quarters before the last four: they end a year back and span a year themselves
YEAR_BEFORE = f"{YEAR_AGO} and date_diff('day', p7.quarter_end, p4.quarter_end) between 250 and 290"
QUARTERS_BACK = 7  # how many earlier quarters a row reads: three more for its twelve months, then the four before


def twelve_months(source: str, as_known: bool = True, extra: str = "") -> str:
    """The query behind each row's twelve month figures, the year before's and the averages, from source.
    as_known: source holds every version, and each earlier quarter is taken as it was known when the row went public.
    Otherwise source holds each quarter once, its newest numbers, and so do the earlier quarters.
    extra: more of source's columns to keep, each followed by a comma."""
    sums = ",\n               ".join(
        f"case when {FOUR_QUARTERS} then v.{c} + p1.{c} + p2.{c} + p3.{c} end as ttm_{c}"
        for c in TWELVE_MONTHS + [f"{t}_real" for t in TWELVE_MONTHS_REAL]
    )
    if as_known:
        rule = "Uses each earlier quarter as it was known when this row went public"
        earlier = "\n        ".join(
            f"asof left join q p{n} on p{n}.cik = v.cik and p{n}.seq = v.seq_{n} and p{n}.public_at <= v.public_at"
            for n in range(1, QUARTERS_BACK + 1)
        )
    else:
        rule = "Uses each earlier quarter's newest numbers"
        earlier = "\n        ".join(
            f"left join q p{n} on p{n}.cik = v.cik and p{n}.seq = v.seq_{n}" for n in range(1, QUARTERS_BACK + 1)
        )
    back = ", ".join(f"seq - {n} as seq_{n}" for n in range(1, QUARTERS_BACK + 1))
    return f"""
        with q as (select *, dense_rank() over (partition by cik order by quarter_end) as seq from {source}),
        v as (select *, {back} from q)
        select v.cik, v.name, v.ticker, v.type, v.industry, {extra} v.quarter_end, v.fiscal_year, v.fiscal_quarter,
               v.version, v.public_at,
               v.revenue, v.revenue_real, v.equity, v.current_assets, v.current_liabilities, v.current_debt,
               v.long_term_debt,
               -- rule: Adds up the last four quarters when they span a year
               {sums},
               -- rule: Takes the quarter a year back, for growth and averages
               case when {YEAR_AGO} then p4.revenue end as revenue_year_ago,
               case when {YEAR_BEFORE} then p4.revenue + p5.revenue + p6.revenue + p7.revenue end as ttm_revenue_year_ago,
               case when {YEAR_AGO} then p4.revenue_real end as revenue_year_ago_real,
               case when {YEAR_BEFORE} then p4.revenue_real + p5.revenue_real + p6.revenue_real + p7.revenue_real
                    end as ttm_revenue_year_ago_real,
               case when {YEAR_AGO} then (v.equity + p4.equity) / 2 end as equity_average,
               case when {YEAR_AGO} then (v.total_assets + p4.total_assets) / 2 end as assets_average
        from v
        -- rule: {rule}
        {earlier}"""


# The ratios, worked out from the twelve month figures. features.ratios_as_known and report.ratios_latest both use them
RATIOS = """ttm_revenue, ttm_net_income,
               -- rule: Takes twelve month revenue and profit in 2012 dollars too
               ttm_revenue_real, ttm_net_income_real,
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
               ttm_revenue / case when ttm_revenue_year_ago > 0 then ttm_revenue_year_ago end - 1 as ttm_revenue_growth,
               -- rule: Works out growth again in 2012 dollars: what is left once prices rose
               revenue_real / nullif(revenue_year_ago_real, 0) - 1 as revenue_growth_real,
               ttm_revenue_real / case when ttm_revenue_year_ago_real > 0 then ttm_revenue_year_ago_real end - 1
                   as ttm_revenue_growth_real"""


def build(con: duckdb.DuckDBPyConnection) -> None:
    base, first = date.fromisoformat(price_index.BASE_OF), date.fromisoformat(targets.RANKS_FROM)
    # a month's prices come out by the end of the next one at the latest: 30 October for September 2013, in a shutdown
    if (base.replace(day=28) + timedelta(days=40)).replace(day=1) - timedelta(days=1) > first:
        # data rule 5: every decision date must know the month all twins are measured at
        raise RuntimeError(f"features: {base:%B %Y}'s prices came out after the first decision date, {first}")
    con.execute("create schema if not exists features")
    con.execute("drop table if exists features.ratios")  # the table's name until 2026-11-30
    con.execute(f"create or replace temp table twelve_months as {twelve_months('clean.fundamentals')}")
    con.execute(f"""
        create or replace table features.ratios_as_known as
        select cik, name, ticker, type, industry, quarter_end, fiscal_year, fiscal_quarter, version, public_at,
               {RATIOS}
        from twelve_months""")
    # one row per company, quarter and version: a build that would double one stops here
    con.execute("create unique index ratios_as_known_key on features.ratios_as_known (cik, quarter_end, version)")
    early = con.execute(f"""
        select count(*) from features.ratios_as_known
        where coalesce(ttm_revenue_real, ttm_net_income_real, revenue_growth_real, ttm_revenue_growth_real) is not null
          and date_trunc('month', timezone('{ZONE}', public_at))
              <= date_trunc('month', quarter_end - interval {clean.LAST_MONTH_BACK} day)""").fetchone()[0]
    if early:  # data rule 5: a twin's prices must be out by the first decision date that uses it
        raise RuntimeError(
            f"features.ratios_as_known: {early:,} rows use prices that came out after the row went public"
        )
    print(
        f"features.ratios_as_known  {con.execute('select count(*) from features.ratios_as_known').fetchone()[0]:,} rows",
        flush=True,
    )
    rank(con)


# the figures ranked on each decision date, size first
RANKED = [
    "ttm_revenue",
    "ttm_revenue_growth",
    "gross_margin",
    "operating_margin",
    "net_margin",
    "free_cash_flow_margin",
    "return_on_assets",
    "return_on_equity",
    "asset_turnover",
    "debt_to_equity",
    "current_ratio",
    "interest_coverage",
]
SIZE_GROUPS = 5
ZONE = "America/New_York"  # a filing counts on a date when it was public by the end of that day here
# A company that files on time is never further behind than this. The SEC gives a year's report at most 90 days after
# the year ends, and 15 more to a company that asks for them (Rule 12b-25). A 53 week year's last quarter runs 98 days,
# so the quarter before it ended at most 203 days back, a few more when a deadline falls on a weekend. On production's
# ranks of 2026-12-02, 12 rows of 615,052 sat between 201 and 210 days and 10,885 beyond
NEWEST_AT_MOST_DAYS = 210


def rank(con: duckdb.DuckDBPyConnection) -> None:
    """Build features.ranks from features.ratios_as_known, clean.pool and clean.subsidiaries. Left out when the
    warehouse has no pool yet."""
    held = {
        name
        for (name,) in con.execute(
            "select table_name from duckdb_tables() where database_name = current_database() "
            "and schema_name = 'clean' and table_name in ('pool', 'subsidiaries')"
        ).fetchall()
    }
    if "pool" not in held:
        print("features.ranks  left out: no pool yet", flush=True)
        return
    if "subsidiaries" not in held:  # a clean layer built before the list: the ranks would take in duplicates
        raise RuntimeError(
            "features.ranks: no clean.subsidiaries yet, so subsidiaries would be ranked. "
            "Build the clean layer first: make job JOB=clean-build"
        )
    con.execute(f"""
        create or replace temp table decision_dates as
        with first as (select min(timezone('{ZONE}', public_at))::date as day from features.ratios_as_known)
        -- rule: Takes each month's end, from the first month ranked to today
        select last_day(m)::date as decision_date,
               timezone('{ZONE}', (last_day(m)::date + 1)::timestamp) as known_by
        from first, unnest(generate_series(date_trunc('month', greatest(first.day, date '{targets.RANKS_FROM}')),
                                           current_date, interval 1 month)) as t(m)
        where first.day is not null and last_day(m) <= current_date""")
    con.execute(f"""
        create or replace temp table known as
        -- rule: As each filing goes public, picks the company's newest quarter in its latest version
        select distinct cik, public_at,
               max(struct_pack(quarter_end, public_at, version)) over (partition by cik order by public_at) as pick
        from features.ratios_as_known
        -- rule: Leaves out a quarter dated after the day it went public
        where quarter_end <= timezone('{ZONE}', public_at)::date""")
    figures = ", ".join(f"r.{f}" for f in RANKED)
    con.execute(f"""
        create or replace temp table listed as
        with pool as (
            select d.decision_date, d.known_by, p.cik
            from decision_dates d join clean.pool p
            -- rule: Keeps the pool's companies listed on the date, dead ones for the years they traded
              on p.in_pool and p.listed_from <= d.decision_date
             and (p.listed_until is null or p.listed_until >= d.decision_date)
            -- rule: Leaves out a subsidiary, a duplicate or one taken out, from its day in clean.subsidiaries
            where not exists (select 1 from clean.subsidiaries s where s.cik = p.cik and s.since <= d.decision_date))
        select l.decision_date, l.known_by, l.cik, r.quarter_end, r.version, r.public_at, {figures}
        from pool l
        -- rule: Takes the pick public by the end of the decision date in New York, never a later one
        asof left join known k on k.cik = l.cik and l.known_by > k.public_at
        left join features.ratios_as_known r
               on r.cik = k.cik and r.quarter_end = k.pick.quarter_end and r.version = k.pick.version
              -- rule: Ranks no company on a quarter that ended over {NEWEST_AT_MOST_DAYS} days before the date
              and l.decision_date - k.pick.quarter_end <= {NEWEST_AT_MOST_DAYS}""")
    pool_ranks = ",\n               ".join(
        f"{f}, case when {f} is not null then percent_rank() over "
        f"(partition by decision_date, {f} is null order by {f}) end as {f}_rank, "
        f"count({f}) over (partition by decision_date) as {f}_among"
        for f in RANKED
    )
    size_ranks = ",\n               ".join(
        f"case when size_group is not null and {f} is not null then percent_rank() over "
        f"(partition by decision_date, size_group, {f} is null order by {f}) end as {f}_size_rank, "
        f"case when size_group is not null then count({f}) over (partition by decision_date, size_group) end "
        f"as {f}_size_among"
        for f in RANKED
    )
    con.execute(f"""
        create or replace table features.ranks as
        with sized as (
            select *,
                   -- rule: Splits each date's pool into five size groups by revenue, 1 the smallest
                   case when ttm_revenue is not null then ntile({SIZE_GROUPS}) over
                        (partition by decision_date, ttm_revenue is null order by ttm_revenue, cik) end as size_group
            from listed)
        select cik, decision_date, quarter_end, version, public_at, size_group,
               -- rule: Ranks each figure from 0 to 1 against that day's pool. An empty one gets no rank
               {pool_ranks},
               -- rule: Ranks each figure again inside its size group
               {size_ranks}
        from sized""")
    # one row per company and decision date: a build that would double one stops here
    con.execute("create unique index ranks_key on features.ranks (cik, decision_date)")
    late = con.execute(
        "select count(*) from features.ranks r join decision_dates d using (decision_date) "
        "where r.public_at >= d.known_by or r.quarter_end > r.decision_date"
    ).fetchone()[0]
    if late:  # data rule 5: no feature may use what was public after its decision date, or a quarter not over by it
        raise RuntimeError(f"features.ranks: {late:,} rows use numbers from after their decision date")
    rows, dates = con.execute("select count(*), count(distinct decision_date) from features.ranks").fetchone()
    print(f"features.ranks  {rows:,} rows over {dates:,} decision dates", flush=True)
