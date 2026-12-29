"""The pool: the companies the model may pick from, and so the only companies production and staging hold.

A company is in when it is an ordinary company that trades on Nasdaq or NYSE today, or once did and was delisted.
Those are what Kevin can trade at his broker. The dead ones stay for the years they traded, because a backtest
without them sees only the survivors (data rule 8). Everything else stays in the raw files on disk and never
reaches the warehouse, so a later change of rule only needs a reload (sec-reload-history).

Each company gets one type. The first rule that matches wins:
  spac         industry code 6770, blank checks, or a SPAC's name: many list their target's industry instead
  fund         the SEC files it as an investment company, or a commodity pool (6221) or asset backed issuer (6189)
  no_reports   never filed a 10-K, 10-Q, 20-F or 40-F
  foreign      its latest annual report is a 20-F or 40-F
  reit         industry code 6798
  bank         banks, insurers and brokers: industry codes 6000 to 6499
  ordinary     everything else
A type is today's: a former SPAC that merged counts as the company it became.
An ordinary company that reports in another currency is left out too (POOL_OTHER_CURRENCY in targets.py): the clean
layer reads US dollars only, so its money figures would be blank. Canadian Pacific Kansas City and Enbridge report
in Canadian dollars.

A dead company counts as once listed when it filed a form that only exchange listings file: a registration
(8-A12B, 10-12B) or a removal (25-NSE, 25, 15-12B). A registration counts only when filed by the company's last
report: GlobalTech registered for an exchange on 23 December 2026, after its last report, while it still traded over
the counter, so none of its reports was a listed company's. A member's years start at its first report or its first
registration, whichever came first: big companies also register bonds on an exchange, decades after their shares. One that left none of them is left out. Exchanges have
filed removals online since 2005 and the numbers start in 2009, so few are missed. The price source closes the gap.

The pool is decided while loading, because the companies it leaves out never reach the raw tables. A co-filer
of a member's report is the one exception: raw keeps those reports of it, for the member's figures (sec.py).

A few members are another member's subsidiary, such as Alabama Power, Southern Company's. They came in through bonds or
preferred shares on an exchange, and file their reports together with their parent. And one member reports another's
figures: Carnival plc reports Carnival Corporation's (POOL_DUPLICATES in targets.py). Both stay in the pool and keep
being fetched, because the SEC files some parents' figures under their subsidiaries. But they are never ranked: they
would be duplicates. Nor is a company Kevin took out of the ranks because most of its core figures are faulty
(RANKS_TAKEN_OUT in targets.py, #188). It too stays in the pool and keeps its figures. clean.subsidiaries, built with
the clean layer, lists each with the day its ranks stop:
  subsidiary   its first report filed with its parent, when it filed at least SUBSIDIARY_SHARE of its reports with that
               parent in that year and in every year after, and the parent usually holds the figures of their reports
  duplicate    its first day in the pool
  taken out    its first day in the pool. One also a subsidiary or a duplicate keeps the member it belongs to"""

import duckdb

from engine import targets

EXCHANGES = targets.POOL_EXCHANGES  # a filter, set in src/engine/targets.py
REPORTS = ("10-K", "10-Q", "20-F", "40-F", "10-K/A", "10-Q/A", "20-F/A", "40-F/A")
ANNUAL = ("10-K", "20-F", "40-F")
LISTED = ("8-A12B", "8-A12B/A", "10-12B", "10-12B/A")  # a share class registered on an exchange
REMOVED = ("25-NSE", "25", "15-12B")  # a share class taken off an exchange
# "Ares Acquisition Corp", "Black Spade Acquisition III Co". Not "Merger Corp": a real company used that name
SPAC_NAME = r"(?i)\bacquisition\s+(corp|corporation|co|company|inc|ltd|limited|holdings|group|i|ii|iii|iv|v|vi)\b|blank check|\bspac\b"
TYPES = ["spac", "fund", "no_reports", "foreign", "reit", "bank", "ordinary"]
TABLE = """cik integer, name varchar, type varchar, ticker varchar, exchange varchar, listed_from date,
           listed_until date, in_pool boolean, reason varchar, decided_at timestamptz,
           reported_from date, reported_until date"""
# Added after the first pools were saved. An older pool table gets them, empty, the next time it is written
LATER_COLUMNS = {"reported_from": "date", "reported_until": "date"}
# clean.subsidiaries: each member never ranked from a day on (since), the member it belongs to, and why
SUBSIDIARIES = "cik integer, parent_cik integer, since date, reason varchar"
SUBSIDIARY = "files its reports with its parent"
DUPLICATE = "reports another member's figures"
TAKEN_OUT = "most of its core figures are faulty"
OTHER_CURRENCY = "reports in another currency"  # left out of the pool, by targets.POOL_OTHER_CURRENCY


def _sql(values: tuple) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def _ciks(companies: dict) -> str:
    """The companies' CIKs, as SQL a list reads. null when there are none, so the list matches no one."""
    return ", ".join(str(int(cik)) for cik in companies) or "null"


def decide(con: duckdb.DuckDBPyConnection, companies: str, filings: str, tickers: str) -> str:
    """Each company's type, and whether it is in the pool and why, as one row per company in a temp table,
    whose name is returned. Reads three tables: the SEC's company records, their filings, and today's
    ticker list (cik, ticker, exchange)."""
    con.execute(f"""
        create or replace temp table decided as
        with f as (
            select cik,
                   bool_or(form in {_sql(REPORTS)}) as reports,
                   arg_max(form, filing_date) filter (where form in {_sql(ANNUAL)}) as last_annual,
                   min(filing_date) filter (where form in {_sql(LISTED)}) as registered,
                   max(filing_date) filter (where form in {_sql(REMOVED)}) as removed,
                   min(filing_date) filter (where form in {_sql(REPORTS)}) as first_report,
                   max(filing_date) filter (where form in {_sql(REPORTS)}) as last_report
            from {filings}
            group by cik
        ),
        t as (
            select cik,
                   -- rule: Takes each company's best exchange: Nasdaq or NYSE first
                   arg_min(exchange, case when exchange in {_sql(EXCHANGES)} then 0
                                          when exchange = 'OTC' then 1 else 2 end) as exchange
            from {tickers}
            group by cik
        ),
        typed as (
            select c.cik, c.name, c.tickers[1] as ticker, t.exchange, f.registered, f.removed, f.first_report,
                   f.last_report,
                   least(f.registered, f.first_report) as first_seen,
                   -- rule: Gives each company one type: SPAC by industry code or name, fund, REIT, bank or ordinary
                   case when c.sic = '6770' or regexp_matches(c.name, '{SPAC_NAME}') then 'spac'
                        when c.entity_type = 'investment' or c.sic in ('6221', '6189') then 'fund'
                        when not coalesce(f.reports, false) then 'no_reports'
                        when f.last_annual in ('20-F', '40-F') then 'foreign'
                        when c.sic = '6798' then 'reit'
                        when c.sic between '6000' and '6499' then 'bank'
                        else 'ordinary' end as type
            from {companies} c
            left join f using (cik)
            left join t using (cik)
        ),
        judged as (
            select *,
                   -- rule: Says where each ordinary company trades, or once traded
                   case when type not in {_sql(targets.POOL_TYPES)} then null
                        -- rule: Leaves out a company that reports in another currency, named in targets.py
                        when cik in ({_ciks(targets.POOL_OTHER_CURRENCY)}) then '{OTHER_CURRENCY}'
                        when exchange in {_sql(EXCHANGES)} then 'trades on Nasdaq or NYSE'
                        when exchange <> 'OTC' then 'trades on another exchange'
                        -- rule: Once listed: a removal, or a registration filed by the company's last report
                        when removed is not null or registered <= last_report then 'delisted, once on an exchange'
                        when exchange = 'OTC' then 'over the counter, never on an exchange'
                        else 'never on an exchange' end as listing
            from typed
        )
        select cik, name, type, ticker, exchange,
               -- rule: Keeps each delisted member for the years it traded
               case when in_pool then first_seen end as listed_from,
               case when in_pool and exchange is distinct from 'Nasdaq' and exchange is distinct from 'NYSE'
                    then coalesce(removed, last_report) end as listed_until,

               in_pool,
               coalesce(listing, case type when 'spac' then 'a SPAC' when 'fund' then 'a fund or trust'
                                           when 'no_reports' then 'no financial reports'
                                           when 'foreign' then 'a foreign filer' when 'reit' then 'a REIT'
                                           when 'bank' then 'a bank, insurer or broker' end) as reason,
               now() as decided_at,
               -- every company's first and last financial report, in the pool or not: how many of each type
               -- reported in a year. As of the decision
               first_report as reported_from, last_report as reported_until
        -- rule: Takes in ordinary companies on Nasdaq or NYSE, or once on an exchange
        from (select *, coalesce(listing in ('trades on Nasdaq or NYSE', 'delisted, once on an exchange'), false) as in_pool
              from judged)""")
    return "decided"


def save(con: duckdb.DuckDBPyConnection, decided: str, replace: bool = False) -> set[int]:
    """Write the decisions into clean.pool, whole or for just these companies. Returns the companies in."""
    con.execute("create schema if not exists clean")
    if replace:
        con.execute(f"create or replace table clean.pool ({TABLE})")
    else:
        con.execute(f"create table if not exists clean.pool ({TABLE})")
        for column, kind in LATER_COLUMNS.items():
            con.execute(f"alter table clean.pool add column if not exists {column} {kind}")
        con.execute(f"delete from clean.pool where cik in (select cik from {decided})")
    con.execute(f"insert into clean.pool by name select * from {decided}")
    return {cik for (cik,) in con.execute(f"select cik from {decided} where in_pool").fetchall()}


def exists(con: duckdb.DuckDBPyConnection) -> bool:
    """Whether this warehouse holds a pool yet. A copy seeded before the pool existed has none."""
    found = con.execute(
        "select count(*) from information_schema.tables "
        "where table_catalog = current_database() and table_schema = 'clean' and table_name = 'pool'"
    ).fetchone()
    return found[0] > 0


def members(con: duckdb.DuckDBPyConnection) -> set[int]:
    """The companies in the pool."""
    try:
        return {cik for (cik,) in con.execute("select cik from clean.pool where in_pool").fetchall()}
    except duckdb.CatalogException:
        raise RuntimeError(
            "No pool yet, so nothing says which companies to keep. Build it from the SEC's history: "
            "make job JOB=sec-fetch-history, or JOB=sec-reload-history when a bulk pull is on disk."
        ) from None


def follow_listings(con: duckdb.DuckDBPyConnection, tickers: str) -> None:
    """Keep each member's listing up to date from today's ticker list. A member that left Nasdaq and NYSE
    is in the pool until the last day it was seen there. One that came back is listed again."""
    con.execute(f"""
        update clean.pool p
        set exchange = t.exchange,
            listed_until = case when t.listed then null
                                else coalesce(p.listed_until, s.last_seen, current_date) end,
            reason = case when t.listed then 'trades on Nasdaq or NYSE' else 'delisted, once on an exchange' end
        from (
            select m.cik, coalesce(bool_or(l.exchange in {_sql(EXCHANGES)}), false) as listed,
                   arg_min(l.exchange, case when l.exchange in {_sql(EXCHANGES)} then 0
                                            when l.exchange = 'OTC' then 1 else 2 end) as exchange
            from clean.pool m left join {tickers} l using (cik)
            where m.in_pool
            group by m.cik
        ) t
        left join (
            select cik, max(fetched_at)::date as last_seen from raw.sec_tickers
            where exchange in {_sql(EXCHANGES)} group by cik
        ) s using (cik)
        where p.cik = t.cik""")


def subsidiaries(con: duckdb.DuckDBPyConnection) -> None:
    """Write clean.subsidiaries: each member never ranked from a day on (since), the member it belongs to (parent_cik)
    and why. The clean build makes it, so a rebuild applies a new rule or value. Left out while there is no pool."""
    if not exists(con):
        print("clean.subsidiaries  left out: no pool yet", flush=True)
        return
    con.execute(f"create or replace table clean.subsidiaries ({SUBSIDIARIES})")
    con.execute(f"""
        insert into clean.subsidiaries by name
        select cik,
               -- rule: Keeps the member a subsidiary or a duplicate belongs to, when Kevin also took it out
               max(parent_cik) as parent_cik,
               -- rule: Keeps one row a member, from the earliest day any list gives, the older reason on a tie
               min(since) as since, arg_min(reason, struct_pack(day := since, taken := reason = '{TAKEN_OUT}')) as reason
        from (select * from ({found()}) union all by name select * from ({taken_out()}))
        group by cik""")
    print(
        f"clean.subsidiaries  {con.execute('select count(*) from clean.subsidiaries').fetchone()[0]:,} rows", flush=True
    )


def found() -> str:
    """The query behind clean.subsidiaries, from raw.sec_filings, raw.sec_facts and clean.pool. A ticket's problem
    rows read it too, before the table is built."""
    from engine import clean  # here, not at the top: the clean layer reads the pool

    duplicate = DUPLICATE.replace("'", "''")  # as SQL writes it
    return f"""
        with {clean.joint_holders()},
        reports as (   -- each member's reports, with the day each was filed
            select distinct s.cik, s.accession_number as accn, s.filing_date
            from raw.sec_filings s
            join clean.pool p on p.cik = s.cik and p.in_pool
            where s.form in {clean.forms(amended=True)}
        ),
        years as (   -- how many reports each member filed each year
            select cik, year(filing_date) as year, count(*) as reports
            from reports
            group by all
        ),
        together as (   -- how many of them it filed with each company that usually holds the figures of the two
            select r.cik, year(r.filing_date) as year, u.other as parent_cik, u.other_held, count(*) as filed,
                   min(r.filing_date) as first_filed
            from reports r
            join pairs p on p.one = r.cik and p.accn = r.accn
            join usual u on u.one = p.one and u.other = p.other
            group by all
        ),
        counted as (   -- each member's years, each with the one it filed enough of that year's reports with, if any
            select y.cik, y.year, t.parent_cik, t.first_filed
            from years y
            -- rule: Counts a year when it filed at least SUBSIDIARY_SHARE of its reports with one parent
            left join together t on t.cik = y.cik and t.year = y.year and t.filed >= {targets.SUBSIDIARY_SHARE} * y.reports
            -- rule: Takes the one holding the most, when two could be its parent
            qualify row_number() over (partition by y.cik, y.year order by t.other_held desc nulls last, t.parent_cik) = 1
        ),
        broken as (   -- each member's last year that did not count
            select cik, max(year) filter (where parent_cik is null) as year from counted group by cik
        ),
        subsidiary as (
            select c.cik, arg_max(c.parent_cik, c.year) as parent_cik, arg_min(c.first_filed, c.year) as since,
                   '{SUBSIDIARY}' as reason
            from counted c
            join broken b on b.cik = c.cik
            -- rule: Makes it a subsidiary from its first report with its parent, if each year since counts
            where c.year > coalesce(b.year, 0)
            group by c.cik
        ),
        duplicate as (
            select p.cik, d.parent_cik, p.listed_from as since, '{duplicate}' as reason
            from {_duplicates()}
            -- rule: Lists each member POOL_DUPLICATES names, from its first day in the pool
            join clean.pool p on p.cik = d.cik and p.in_pool
        )
        select * from (select * from subsidiary union all by name select * from duplicate)
        -- rule: Keeps one row a member, from the earliest day either gives
        qualify row_number() over (partition by cik order by since, reason) = 1"""


def taken_out() -> str:
    """The companies RANKS_TAKEN_OUT names, each from its first day in the pool, as a query with clean.subsidiaries'
    columns. #188's problem rows read it too, before the table holds them."""
    rows = ", ".join(f"({int(cik)})" for cik in targets.RANKS_TAKEN_OUT)
    if not rows:
        return "select null::integer as cik, null::integer as parent_cik, null::date as since, null::varchar as reason where false"
    return f"""
        select p.cik, null::integer as parent_cik, p.listed_from as since, '{TAKEN_OUT}' as reason
        from (values {rows}) t(cik)
        -- rule: Lists each company Kevin took out of the ranks, from its first day in the pool
        join clean.pool p on p.cik = t.cik and p.in_pool"""


def _duplicates() -> str:
    """The members POOL_DUPLICATES names, each with the member whose figures it reports, as a table SQL reads: d."""
    rows = ", ".join(f"({int(cik)}, {int(parent)})" for cik, parent in targets.POOL_DUPLICATES.items())
    if not rows:
        return "(select null::integer as cik, null::integer as parent_cik where false) d"
    return f"(values {rows}) d(cik, parent_cik)"


def counts(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Companies per type, in and out of the pool."""
    return con.execute(
        "select type, count(*) filter (where in_pool), count(*) filter (where not in_pool) from clean.pool "
        "group by type order by list_position(?, type)",
        [TYPES],
    ).fetchall()
