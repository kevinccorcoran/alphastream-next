"""Each data problem a fix closes, kept as the rows that showed it.

A fix names its ticket's problem here: the table whose rows show it, and a where that finds them in today's tables.
Its merge and deploy saves those rows as defects.t<ticket>_before once the new code is in, before production's numbers
are rebuilt with it. A saved table is never replaced, so it stays the problem as it was. After the rebuild the ticket
gets two queries, the rows before and the same rows now, so the problem and its fix can be read side by side in the
copy."""

from dataclasses import dataclass

import duckdb

SCHEMA = "defects"


@dataclass(frozen=True)
class Problem:
    about: str  # the problem in plain words, one sentence
    table: str  # the table whose rows show it
    key: tuple[str, ...]  # the columns that name one of its rows, as the map has them
    where: str  # the rows that show it, in today's tables
    reads: tuple[str, ...] = ()  # the other tables its where reads


# One entry per ticket, added with its fix and never removed, so the table it saved stays on the map
PROBLEMS = {
    134: Problem(
        "A rank read from a quarter that ended over 210 days before its date.",
        "features.ranks",
        ("cik", "decision_date"),
        "decision_date - quarter_end > 210",
    ),
    131: Problem(
        "A listed member's 10-K or 10-Q since July 2026 with no figures under it in raw, and none read in the clean "
        "layer.",
        "raw.sec_filings",
        ("cik", "accession_number"),
        "form in ('10-K', '10-Q') and filing_date >= date '2026-07-01' "
        "and cik in (select cik from clean.pool where in_pool and listed_until is null) "
        "and not exists (select 1 from raw.sec_facts x where x.cik = sec_filings.cik "
        "and x.accn = sec_filings.accession_number) "
        "and accession_number not in (select accn from clean.reported)",
        ("clean.pool", "raw.sec_facts", "clean.reported"),
    ),
}


def table(ticket: int) -> str:
    """Where a ticket's problem rows are kept."""
    return f"{SCHEMA}.t{ticket}_before"


def save(con: duckdb.DuckDBPyConnection) -> list[int]:
    """Keep the rows of each problem not kept yet, as they are now. Returns the tickets it kept."""
    con.execute(f"create schema if not exists {SCHEMA}")
    kept = {
        f"{SCHEMA}.{name}"
        for (name,) in con.execute(
            "select table_name from duckdb_tables() where database_name = current_database() and schema_name = ?",
            [SCHEMA],
        ).fetchall()
    }
    saved = []
    for ticket, problem in PROBLEMS.items():
        if table(ticket) in kept:
            continue  # the problem as it was: a later run must never replace it
        con.execute(f"""
            create table {table(ticket)} as
            select * from {problem.table}
            -- rule: Keeps the rows that show ticket #{ticket}'s problem, as they were before its fix
            where {problem.where}""")
        n = con.execute(f"select count(*) from {table(ticket)}").fetchone()[0]
        print(f"{table(ticket)}  {n:,} rows: #{ticket}'s problem as it is before its fix", flush=True)
        saved.append(ticket)
    return saved


def report(con: duckdb.DuckDBPyConnection, ticket: int) -> str | None:
    """The ticket's before and after, in Markdown for a comment on it: how many rows had the problem before its fix and
    how many have it now, and the queries that show both. None while its rows are not kept."""
    problem, name = PROBLEMS[ticket], table(ticket)
    try:
        before = con.execute(f"select count(*) from {name}").fetchone()[0]
    except duckdb.CatalogException:
        return None
    now = con.execute(f"select count(*) from {problem.table} where {problem.where}").fetchone()[0]
    same = " and ".join(f"b.{column} = n.{column}" for column in problem.key)
    return f"""## Before and after

**The problem:** {problem.about}

Before the fix went live, {before:,} rows of `{problem.table}` had it. They are kept in the warehouse as `{name}`, \
never changed. Now {now:,} rows have it. Each query below runs on the copy, in DBeaver too.

The problem before the fix:
```sql
select * from {name};
```

The same rows after the fix:
```sql
select n.*
from {problem.table} n
where exists (select 1 from {name} b where {same});
```

The problem now. Once the fix holds it reads no rows:
```sql
select * from {problem.table} where {problem.where};
```
"""
