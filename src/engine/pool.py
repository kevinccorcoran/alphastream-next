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

Each company also gets a listing, whatever its type, so a REIT or a bank that left the exchange shows as delisted:
  listed            on Nasdaq or NYSE today
  another exchange  on some other exchange today
  delisted          on neither today, and once on an exchange
  over the counter  trades over the counter, and was never on an exchange
  never             was never on an exchange
A listed or delisted company keeps its first and last listed day. Only the ordinary ones are in the pool.

A dead company counts as once listed when it filed a form that only exchange listings file: a registration
(8-A12B, 10-12B) or a removal (25-NSE, 25, 15-12B). A member's years start at its first report or its first
registration, whichever came first: big companies also register bonds on an exchange, decades after their shares. One that left none of them is left out. Exchanges have
filed removals online since 2005 and the numbers start in 2009, so few are missed. The price source closes the gap.

The pool is decided while loading, because the companies it leaves out never reach the raw tables."""

import duckdb

EXCHANGES = ("Nasdaq", "NYSE")
REPORTS = ("10-K", "10-Q", "20-F", "40-F", "10-K/A", "10-Q/A", "20-F/A", "40-F/A")
ANNUAL = ("10-K", "20-F", "40-F")
LISTED = ("8-A12B", "8-A12B/A", "10-12B", "10-12B/A")  # a share class registered on an exchange
REMOVED = ("25-NSE", "25", "15-12B")  # a share class taken off an exchange
# "Ares Acquisition Corp", "Black Spade Acquisition III Co". Not "Merger Corp": a real company used that name
SPAC_NAME = r"(?i)\bacquisition\s+(corp|corporation|co|company|inc|ltd|limited|holdings|group|i|ii|iii|iv|v|vi)\b|blank check|\bspac\b"
TYPES = ["spac", "fund", "no_reports", "foreign", "reit", "bank", "ordinary"]
# Why a company of another type is out
OTHER_TYPES = {
    "spac": "a SPAC",
    "fund": "a fund or trust",
    "no_reports": "no financial reports",
    "foreign": "a foreign filer",
    "reit": "a REIT",
    "bank": "a bank, insurer or broker",
}
# Each listing, and how it reads as an ordinary company's reason. The first two that are once listed make the pool
LISTINGS = {
    "listed": "trades on Nasdaq or NYSE",
    "another exchange": "trades on another exchange",
    "delisted": "delisted, once on an exchange",
    "over the counter": "over the counter, never on an exchange",
    "never": "never on an exchange",
}
ONCE_LISTED = ("listed", "delisted")
TABLE = """cik integer, name varchar, type varchar, ticker varchar, exchange varchar, listed_from date,
           listed_until date, in_pool boolean, reason varchar, decided_at timestamptz,
           reported_from date, reported_until date, listing varchar"""
# Added after the first pools were saved. An older pool table gets them, empty, the next time it is written
LATER_COLUMNS = {"reported_from": "date", "reported_until": "date", "listing": "varchar"}


def _sql(values: tuple) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def _case(column: str, reads: dict) -> str:
    return f"case {column} " + " ".join(f"when '{value}' then '{text}'" for value, text in reads.items()) + " end"


def _later_columns(con: duckdb.DuckDBPyConnection) -> None:
    for column, kind in LATER_COLUMNS.items():
        con.execute(f"alter table clean.pool add column if not exists {column} {kind}")


def decide(con: duckdb.DuckDBPyConnection, companies: str, filings: str, tickers: str, known: bool = False) -> str:
    """Each company's type and listing, and whether it is in the pool and why, as one row per company in a
    temp table, whose name is returned. Reads three tables: the SEC's company records, their filings, and
    today's ticker list (cik, ticker, exchange).
    With known, a company the pool has decided before keeps what its full history showed: its first report,
    its listed days and that it was once listed. The daily run decides from recent filings only, and a busy
    filer's recent filings do not reach back that far."""
    if known:
        _later_columns(con)
    before = (
        "select cik, reported_from, reported_until, listed_from, listed_until from clean.pool"
        if known
        else "select null::integer as cik, null::date as reported_from, null::date as reported_until, "
        "null::date as listed_from, null::date as listed_until where false"
    )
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
                   arg_min(exchange, case when exchange in {_sql(EXCHANGES)} then 0
                                          when exchange = 'OTC' then 1 else 2 end) as exchange
            from {tickers}
            group by cik
        ),
        k as ({before}),
        typed as (
            select c.cik, c.name, c.tickers[1] as ticker, t.exchange, coalesce(f.removed, k.listed_until) as removed,
                   least(f.first_report, k.reported_from) as first_report,
                   greatest(f.last_report, k.reported_until) as last_report,
                   least(f.registered, f.first_report, k.reported_from, k.listed_from) as first_seen,
                   (f.registered is not null or f.removed is not null or k.listed_from is not null) as once_listed,
                   case when c.sic = '6770' or regexp_matches(c.name, '{SPAC_NAME}') then 'spac'
                        when c.entity_type = 'investment' or c.sic in ('6221', '6189') then 'fund'
                        when not coalesce(f.reports, false) and k.reported_from is null then 'no_reports'
                        when f.last_annual in ('20-F', '40-F') then 'foreign'
                        when c.sic = '6798' then 'reit'
                        when c.sic between '6000' and '6499' then 'bank'
                        else 'ordinary' end as type
            from {companies} c
            left join f using (cik)
            left join t using (cik)
            left join k using (cik)
        ),
        judged as (
            select *,
                   case when exchange in {_sql(EXCHANGES)} then 'listed'
                        when exchange <> 'OTC' then 'another exchange'
                        when once_listed then 'delisted'
                        when exchange = 'OTC' then 'over the counter'
                        else 'never' end as listing
            from typed
        )
        select cik, name, type, ticker, exchange,
               -- the listed days of every company once listed, whatever its type. A member is in the pool for them
               case when listing in {_sql(ONCE_LISTED)} then first_seen end as listed_from,
               case when listing = 'delisted' then coalesce(removed, last_report) end as listed_until,
               type = 'ordinary' and listing in {_sql(ONCE_LISTED)} as in_pool,
               case when type = 'ordinary' then {_case("listing", LISTINGS)}
                    else {_case("type", OTHER_TYPES)} end as reason,
               now() as decided_at,
               -- every company's first and last financial report, in the pool or not: how many of each type
               -- reported in a year. As of the decision
               first_report as reported_from, last_report as reported_until,
               listing
        from judged""")
    return "decided"


def save(con: duckdb.DuckDBPyConnection, decided: str, replace: bool = False) -> set[int]:
    """Write the decisions into clean.pool, whole or for just these companies. Returns the companies in."""
    con.execute("create schema if not exists clean")
    if replace:
        con.execute(f"create or replace table clean.pool ({TABLE})")
    else:
        con.execute(f"create table if not exists clean.pool ({TABLE})")
        _later_columns(con)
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
    """Keep every listing up to date from today's ticker list, whatever the company's type. One that left
    Nasdaq and NYSE is delisted from the last day it was seen there. Raw keeps ticker rows for the pool only,
    so a company outside it is delisted from today, the first day it is missing. One that came back is listed
    again. A member stays in the pool either way."""
    _later_columns(con)
    con.execute(f"""
        update clean.pool p
        set exchange = t.exchange,
            listing = case when t.listed then 'listed' else 'delisted' end,
            listed_until = case when t.listed then null
                                else coalesce(p.listed_until, s.last_seen, current_date) end,
            reason = case when p.type <> 'ordinary' then p.reason
                          when t.listed then '{LISTINGS["listed"]}' else '{LISTINGS["delisted"]}' end
        from (
            select m.cik, coalesce(bool_or(l.exchange in {_sql(EXCHANGES)}), false) as listed,
                   arg_min(l.exchange, case when l.exchange in {_sql(EXCHANGES)} then 0
                                            when l.exchange = 'OTC' then 1 else 2 end) as exchange
            from clean.pool m left join {tickers} l using (cik)
            where m.in_pool or m.listing in {_sql(ONCE_LISTED)}  -- a pool saved before listings has only members
            group by m.cik
        ) t
        left join (
            select cik, max(fetched_at)::date as last_seen from raw.sec_tickers
            where exchange in {_sql(EXCHANGES)} group by cik
        ) s using (cik)
        where p.cik = t.cik""")


def counts(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Companies per type, in and out of the pool."""
    return con.execute(
        "select type, count(*) filter (where in_pool), count(*) filter (where not in_pool) from clean.pool "
        "group by type order by list_position(?, type)",
        [TYPES],
    ).fetchall()
