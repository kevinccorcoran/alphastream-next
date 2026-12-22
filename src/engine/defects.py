"""Each data problem a fix closes, kept as the rows that showed it.

A fix names its ticket's problem here: the table whose rows show it, and a where that finds them in today's tables.
Its merge and deploy saves those rows as defects.t<ticket>_before once the new code is in, before production's numbers
are rebuilt with it. A saved table is never replaced, so it stays the problem as it was. After the rebuild the ticket
gets two queries, the rows before and the same rows now, so the problem and its fix can be read side by side in the
copy."""

from dataclasses import dataclass

import duckdb

from .pages import TURNED

SCHEMA = "defects"


@dataclass(frozen=True)
class Problem:
    about: str  # the problem in plain words, one sentence
    table: str  # the table whose rows show it
    key: tuple[str, ...]  # the columns that name one of its rows, as the map has them
    where: str  # the rows that show it, in today's tables
    reads: tuple[str, ...] = ()  # the other tables its where reads, for the map


# One entry per ticket, added with its fix and never removed, so the table it saved stays on the map
PROBLEMS = {
    134: Problem(
        "A rank read from a quarter that ended over 210 days before its date.",
        "features.ranks",
        ("cik", "decision_date"),
        "decision_date - quarter_end > 210",
    ),
    128: Problem(
        "A net income figure no report turned, in a report whose page is kept, that the company's other figures public "
        "by then work out at its size with the other sign.",
        "clean.reported",
        ("cik", "concept", "accn", "period_start", "period_end"),
        f"""(cik, concept, accn, period_start, period_end) in (
            with nets as (
                select cik, accn, period_start, period_end, nq, val, public_at
                from clean.reported
                where concept = 'net_income' and period_start is not null
            ),
            doubted as (   -- a figure no other report gave with the other sign
                select n.* from nets n
                where n.val <> 0 and n.accn in (select accession_number from raw.sec_page_lines)
                  and not exists (select 1 from nets x
                                  where x.cik = n.cik and x.accn <> n.accn and x.period_start = n.period_start
                                    and x.period_end = n.period_end and sign(x.val) = -sign(n.val)
                                    and abs(x.val + n.val) <= {TURNED} * greatest(abs(x.val), abs(n.val)))
            ),
            known as (   -- each nearby period's figure as known when the doubted one went public
                select d.cik, d.accn, d.period_start as d_start, d.period_end as d_end, d.nq as d_nq, d.val as d_val,
                       n.period_start, n.period_end, n.nq, arg_max(n.val, n.public_at) as val
                from doubted d
                join nets n on n.cik = d.cik and n.public_at <= d.public_at
                           and n.period_end between d.period_start - 400 and d.period_end
                           and not (n.period_start = d.period_start and n.period_end = d.period_end)
                group by all
            ),
            worked as (   -- a quarter as the year so far less the months before it, or months as shorter plus quarter
                select y.cik, y.accn, y.d_start, y.d_end, y.d_val, y.val - p.val as worked
                from known y
                join known p on p.cik = y.cik and p.accn = y.accn and p.d_start = y.d_start and p.d_end = y.d_end
                            and p.period_start = y.period_start and p.period_end = y.d_start - 1 and p.nq = y.nq - 1
                where y.d_nq = 1 and y.period_end = y.d_end and y.nq >= 2
                union all
                select p.cik, p.accn, p.d_start, p.d_end, p.d_val, p.val + q.val
                from known p
                join known q on q.cik = p.cik and q.accn = p.accn and q.d_start = p.d_start and q.d_end = p.d_end
                            and q.nq = 1 and q.period_end = q.d_end and q.period_start = p.period_end + 1
                where p.d_nq >= 2 and p.period_start = p.d_start and p.nq = p.d_nq - 1
            )
            select cik, 'net_income', accn, d_start, d_end
            from worked
            group by all
            having bool_and(abs(worked + d_val) <= {TURNED} * abs(d_val)))""",
        ("raw.sec_page_lines",),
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
