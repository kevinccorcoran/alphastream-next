"""The companies dev holds, from envs/dev-tickers.txt: a ticker per line, or a CIK for a company that no longer
has one. Production holds every company and staging all of production, so only dev reads this list."""

from pathlib import Path

import duckdb

from engine import config


def path() -> Path:
    return Path(config.setting("DEV_TICKERS_FILE") or config.ROOT / "envs" / "dev-tickers.txt")


def entries() -> list[str]:
    lines = (line.split("#", 1)[0].strip().upper() for line in path().read_text().splitlines())
    found = [line for line in lines if line]
    if not found:
        raise RuntimeError(f"{path()} lists no companies")
    return found


def resolve(con: duckdb.DuckDBPyConnection, raw: str = "raw") -> list[int]:
    """Each entry's company, through the ticker lists and company records in that raw schema.
    An entry that matches nothing stops everything and is named. Nothing is guessed."""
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
    for entry in entries():
        if entry.isdigit() and int(entry) in companies:
            ciks.add(int(entry))
        elif entry in by_ticker:
            ciks |= by_ticker[entry]
        else:
            unknown.append(entry)
    if unknown:
        raise RuntimeError(f"No company matches {', '.join(unknown)} in {path().name}. Fix the list and try again.")
    return sorted(ciks)
