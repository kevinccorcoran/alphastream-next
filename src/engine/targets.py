"""Which companies each environment holds, in one place, the way the old system's ingestion_targets.py did it.

dev      TICKERS_SUB: a few companies with their full history, so the pipeline rebuilds in seconds.
staging  TICKERS_FULL: the pool, ordinary companies on Nasdaq or NYSE and dead ones that once were (pool.py).
prod     TICKERS_FULL as well.

An entry is a ticker, or a CIK number for a company that no longer has one. Edit, then: make seed ENV=dev

The filters live here too: each choice that decides which rows the warehouse holds, as one value. The code that
applies a filter reads its value from this file, and the Map tab's Details view shows each one as a where on the
table it applies to (src/engine/catalog.py)."""

import logging

import duckdb

from engine import config

ALL = None  # every company the SEC has
POOL = "pool"  # the companies the model may pick from: src/engine/pool.py

# Small ticker subset for local development
TICKERS_SUB = [
    "AAPL",
    "MSFT",
    "NET",
    1418091,  # Twitter, delisted in 2022: keeps the delisted path in dev
]

# Tradable universe for staging and production
TICKERS_FULL = POOL

# ---- Filters ----
# The types of company in the pool. Of: spac, fund, no_reports, foreign, reit, bank, ordinary (src/engine/pool.py).
# A new value applies when the history is loaded again: make job JOB=sec-reload-history
POOL_TYPES = ("ordinary",)
# The exchanges a company in the pool trades on, or once did. Applies when the history is loaded again
POOL_EXCHANGES = ("Nasdaq", "NYSE")
# Companies left out of the pool, by CIK, each with its name: they report in another currency. The clean layer reads
# US dollars only, so their money figures would be blank. Kevin, 25 December 2026: 11 report in Canadian dollars, 3 in
# Chinese yuan, 2 in euros and 1 in pounds. Applies when the history is loaded again
POOL_OTHER_CURRENCY = {
    16875: "Canadian Pacific Kansas City",
    1737927: "Canopy Growth",
    1507964: "Corvus Gold",
    895728: "Enbridge",
    49938: "Imperial Oil",
    1506932: "Lone Pine Resources",
    1319009: "Midway Gold",
    844538: "Notox Technologies",
    1930021: "New Horizon Aircraft",
    795800: "NexMetals Mining",
    1345111: "Tim Hortons",
    1494558: "Ambow Education",
    1261888: "ChinaCast Education",
    28367: "Cogo Group",
    1041934: "EDAP TMS",
    1068084: "Private Media Group",
    1270400: "Virgin Media",
}
# The reports the numbers are read from. Their amendments count too. Applies at the next build of the clean layer
REPORT_FORMS = ("10-K", "10-Q")
# The reports a company files when it moves its year end, for the months from its old year end to its new one: Mosaic's
# 10-KT for the seven months to 2013-12-31 (#329). The clean layer reads them as it reads REPORT_FORMS, their
# amendments too. The SEC load already fetches a company that files one. Applies at the next build of the clean layer
TRANSITION_FORMS = ("10-KT", "10-QT")
# The first month end the ranks take. Before it most of the pool had no numbers yet: the SEC's own tables began with
# the biggest companies in 2009 and reached the rest in 2011, so an earlier rank compares big companies only.
# Move it back once older numbers fill the pool. Applies at the next build of the features layer
RANKS_FROM = "2012-09-30"
# A member is another member's subsidiary, never ranked, from the first year in which it files at least this share of
# its reports together with one company that usually holds their figures, its parent, and in every year after: Alabama
# Power files its reports with Southern Company. It stays in the pool and is fetched (src/engine/pool.py).
# Applies at the next build of the clean layer, and the ranks after it
SUBSIDIARY_SHARE = 0.5
# Members that report another member's figures, each with that member, by CIK: never ranked, from their first day in
# the pool. They stay in it and are fetched. Carnival plc reports Carnival Corporation's combined figures, and became
# its subsidiary when Carnival unified the two in May 2026. Applies at the next build of the clean layer, and the ranks
POOL_DUPLICATES = {1125259: 815097}
# Companies Kevin took out of the ranks, by CIK, each with its name: never ranked, from their first day in the pool.
# They stay in it, keep being fetched and keep their figures. Applies at the next build of the clean layer, and the
# ranks after it. #188: Kevin took out 210 on 24 December 2026, each faulty with no fix in at least half its quarters
# for at least half the core figures (faulty.py), and brought them all back on 25 December: each faulty figure is
# already left out on its own, and taking the whole company out hid its sound figures too
RANKS_TAKEN_OUT: dict[int, str] = {}


def tickers() -> list | str | None:
    """This environment's list, POOL, or ALL for every company."""
    env = config.environment()
    chosen = TICKERS_SUB if env == "dev" else TICKERS_FULL
    shown = "every company" if chosen is ALL else "the pool" if chosen == POOL else chosen
    logging.info("TARGETS: ENV=%r | TICKERS=%s", env, shown)
    return chosen


def resolve(con: duckdb.DuckDBPyConnection, raw: str = "raw") -> list[int] | None:
    """This environment's companies as CIKs, through the ticker lists and company records in that raw schema,
    the pool's members, or None for every company. An entry that matches nothing stops everything and is named. Nothing is guessed."""
    chosen = tickers()
    if chosen is ALL:
        return None
    if chosen == POOL:
        from engine import pool  # here, not at the top: the pool reads this file's filters

        return sorted(pool.members(con))
    known = con.execute(
        f"""select distinct upper(ticker), cik from (
                select ticker, cik from {raw}.sec_tickers
                union all select unnest(tickers), cik from {raw}.sec_companies)
            where ticker is not null"""
    ).fetchall()
    by_ticker: dict[str, set[int]] = {}
    for ticker, cik in known:
        by_ticker.setdefault(ticker, set()).add(cik)
    companies = {cik for (cik,) in con.execute(f"select distinct cik from {raw}.sec_companies").fetchall()}
    ciks, unknown = set(), []
    for entry in chosen:
        if isinstance(entry, int) and entry in companies:
            ciks.add(entry)
        elif isinstance(entry, str) and entry.upper() in by_ticker:
            ciks |= by_ticker[entry.upper()]
        else:
            unknown.append(str(entry))
    if unknown:
        raise RuntimeError(f"No company matches {', '.join(unknown)} in TICKERS_SUB. Fix src/engine/targets.py.")
    return sorted(ciks)
