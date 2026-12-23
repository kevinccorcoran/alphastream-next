"""Each data problem a fix closes, kept as the rows that showed it.

A fix names its ticket's problem here: the table whose rows show it, and a where that finds them in today's tables.
Its merge and deploy saves those rows as defects.t<ticket>_before once the new code is in, before production's numbers
are rebuilt with it. A saved table is never replaced, so it stays the problem as it was. After the rebuild the ticket
gets two queries, the rows before and the same rows now, so the problem and its fix can be read side by side in the
copy."""

from dataclasses import dataclass

import duckdb

from . import faulty
from .clean import ANCHORS, NEVER_NEGATIVE, QUARTER_DAYS, cost_agrees

SCHEMA = "defects"


@dataclass(frozen=True)
class Problem:
    about: str  # the problem in plain words, one sentence
    table: str  # the table whose rows show it
    key: tuple[str, ...]  # the columns that name one of its rows, as the map has them
    where: str  # the rows that show it, in today's tables
    reads: tuple[str, ...] = ()  # any other table the where reads, so the map shows it


# One entry per ticket, added with its fix and never removed, so the table it saved stays on the map
PROBLEMS = {
    134: Problem(
        "A rank read from a quarter that ended over 210 days before its date.",
        "features.ranks",
        ("cik", "decision_date"),
        "decision_date - quarter_end > 210",
    ),
    174: Problem(
        "Cost of revenue left blank where a quarter gives revenue and gross profit, at a company whose own cost agreed "
        "with revenue less gross profit or that never gave all three.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"cost_of_revenue is null and revenue > gross_profit and cik in ({cost_agrees()})",
        reads=("clean.quarter_values",),
    ),
    169: Problem(
        "A quarter's revenue left blank while its company files it under an industry's own name, such as a utility's "
        "operating revenue.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        "revenue is null and exists (select 1 from raw.sec_facts f where f.cik = fundamentals.cik "
        "and f.period_end = fundamentals.quarter_end and f.taxonomy = 'us-gaap' and f.unit = 'USD' "
        "and f.tag in ('RegulatedAndUnregulatedOperatingRevenue', 'OilAndGasRevenue', 'RevenueMineralSales', "
        "'ElectricUtilityRevenue'))",
        reads=("raw.sec_facts",),
    ),
    170: Problem(
        "A quarter with no revenue, though the company filed its sales under a name that came within 2% of its total.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """revenue is null and exists (
            select 1
            from raw.sec_facts f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            -- the companies whose sales of goods or of services came within 2% of their own total on 90% of the
            -- dates giving both, but within 1% on fewer
            join (
                select cik, tag
                from (
                    select g.cik, g.tag, g.accn, g.period_start, g.period_end, g.val, arg_min(t.val, c.priority) as total
                    from raw.sec_facts g
                    join raw.sec_facts t on t.cik = g.cik and t.accn = g.accn and t.period_start = g.period_start
                                        and t.period_end = g.period_end and t.unit = 'USD'
                    join clean.concepts c on c.concept = 'revenue' and not c.stand_in and c.taxonomy = t.taxonomy
                                         and c.tag = t.tag
                    where g.taxonomy = 'us-gaap' and g.tag in ('SalesRevenueGoodsNet', 'SalesRevenueServicesNet')
                      and g.unit = 'USD'
                    group by all
                )
                group by cik, tag
                having count(*) filter (where abs(val - total) <= 0.01 * abs(total)) < 0.9 * count(*)
                   and count(*) filter (where abs(val - total) <= 0.02 * abs(total)) >= 0.9 * count(*)
            ) n on n.cik = f.cik and n.tag = f.tag
            -- a quarter's own figure under that name, above zero, in a report public by the row's version
            where f.cik = fundamentals.cik and f.period_end = fundamentals.quarter_end and f.taxonomy = 'us-gaap'
              and f.unit = 'USD' and f.val > 0 and abs(date_diff('day', f.period_start, f.period_end) - 91) <= 20
              and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
        )""",
        reads=("raw.sec_facts", "raw.sec_filings", "clean.concepts"),
    ),
    111: Problem(
        "A fourth quarter left blank though its year is filed, and its three quarters or its six months and third "
        "quarter, with no nine months.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end) in (
            select y.cik, y.period_end
            from clean.reported y
            join clean.reported a on a.cik = y.cik and a.concept = y.concept and a.nq in (1, 2)
                                 and a.period_start = y.period_start
            join clean.reported c on c.cik = y.cik and c.concept = y.concept and c.nq = 1
                                 and abs(date_diff('day', c.period_end, y.period_end) - {QUARTER_DAYS}) <= 30
            left join clean.reported b on a.nq = 1 and b.cik = y.cik and b.concept = y.concept and b.nq = 1
                                      and b.period_start = a.period_end + 1 and c.period_start = b.period_end + 1
            where y.kind = 'flow' and y.nq = 4
              and (b.cik is not null or (a.nq = 2 and c.period_start = a.period_end + 1))
              and not exists (select 1 from clean.reported n where n.cik = y.cik and n.concept = y.concept
                              and n.kind = 'flow' and n.nq = 3 and n.period_start = y.period_start)
              and not exists (select 1 from clean.quarter_values v where v.cik = y.cik and v.concept = y.concept
                              and v.q_end = y.period_end)
              and not (y.concept in {NEVER_NEGATIVE} and y.val < a.val + coalesce(b.val, 0) + c.val))""",
        reads=("clean.reported", "clean.quarter_values"),
    ),
    178: Problem(
        "A fourth quarter, or a second or third given only in its year so far, with no basic average share count, "
        "though its year so far's count is filed and so is each quarter's before it.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""exists (
            select 1
            from raw.sec_facts y
            join clean.concepts c on c.taxonomy = y.taxonomy and c.tag = y.tag and c.unit = y.unit
            where y.cik = fundamentals.cik and y.period_end = fundamentals.quarter_end
              and y.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and round(date_diff('day', y.period_start, y.period_end) / {QUARTER_DAYS}) between 2 and 4
              and c.concept = 'shares_basic_average' and fundamentals.shares_basic_average is null
              and (select count(distinct p.quarter_end) from clean.fundamentals p
                   where p.cik = y.cik and p.quarter_end > y.period_start and p.quarter_end < y.period_end
                     and p.shares_basic_average is not null)
                  = round(date_diff('day', y.period_start, y.period_end) / {QUARTER_DAYS}) - 1)""",
        reads=("raw.sec_facts", "clean.concepts"),
    ),
    181: Problem(
        "A second or third quarter's buybacks or dividends left blank though its six or nine months are filed, "
        "because a quarter before it filed its cash flow but left the payment out.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end) in (
            select d.cik, d.period_end
            from clean.reported d
            join (values {", ".join(f"('{line}', '{anchor}')" for anchor, lines in ANCHORS.items() for line in lines)})
                 x (concept, anchor) on x.concept = d.concept
            join clean.reported a on a.cik = d.cik and a.concept = x.anchor and a.kind = 'flow' and a.nq = 1
                                 and a.period_start = d.period_start
            left join clean.reported b on d.nq = 3 and b.cik = d.cik and b.concept = x.anchor and b.kind = 'flow'
                                      and b.nq = 2 and b.period_start = d.period_start and b.period_end > a.period_end
            left join clean.reported p on p.cik = d.cik and p.concept = d.concept and p.kind = 'flow' and p.nq = 1
                                      and ((p.period_start = d.period_start and p.period_end = a.period_end)
                                           or (p.period_start = a.period_end + 1 and p.period_end = b.period_end))
            where d.kind = 'flow' and d.nq in (2, 3) and (d.nq = 2 or b.cik is not null)
              and abs(date_diff('day', coalesce(b.period_end, a.period_end), d.period_end) - {QUARTER_DAYS}) <= 30
              and not exists (select 1 from clean.reported n where n.cik = d.cik and n.concept = d.concept
                              and n.kind = 'flow' and n.nq = d.nq - 1 and n.period_start = d.period_start)
              and not exists (select 1 from clean.reported z where z.cik = d.cik and z.concept = d.concept
                              and z.kind = 'flow' and ((z.period_end = a.period_end and z.period_start <> d.period_start)
                                   or (z.period_end = b.period_end and z.period_start <> a.period_end + 1)))
              and not exists (select 1 from clean.quarter_values v where v.cik = d.cik and v.concept = d.concept
                              and v.q_end = d.period_end)
            group by d.cik, d.period_end, d.concept, d.val
            having not (d.concept in {NEVER_NEGATIVE}
                        and d.val < coalesce(max(p.val) filter (where p.period_start = d.period_start), 0)
                                    + coalesce(max(p.val) filter (where p.period_start <> d.period_start), 0)))""",
        reads=("clean.reported", "clean.quarter_values"),
    ),
    180: Problem(
        "A quarter with no total assets, though the company filed the total of its liabilities and equity for that "
        "date, which always equals them.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """total_assets is null and exists (
            select 1
            from raw.sec_facts f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            -- the bottom line above zero for the quarter's last day, in a report public by the row's version
            where f.cik = fundamentals.cik and f.period_end = fundamentals.quarter_end and f.taxonomy = 'us-gaap'
              and f.tag = 'LiabilitiesAndStockholdersEquity' and f.unit = 'USD' and f.period_start is null
              and f.val > 0 and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
        )""",
        reads=("raw.sec_facts", "raw.sec_filings"),
    ),
    179: Problem(
        "A quarter with no earnings per share or average shares, though the company, a partnership, filed them per "
        "unit for that quarter.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """exists (
            select 1
            from raw.sec_facts f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            -- a quarter's own figure per unit for a number the row lacks, in a report public by the row's version
            where f.cik = fundamentals.cik and f.period_end = fundamentals.quarter_end and f.taxonomy = 'us-gaap'
              and abs(date_diff('day', f.period_start, f.period_end) - 91) <= 20
              and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
              and ((fundamentals.eps_basic is null
                    and f.tag = 'NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax')
                   or (fundamentals.eps_diluted is null
                       and f.tag = 'NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted')
                   or (fundamentals.shares_basic_average is null
                       and f.tag = 'WeightedAverageLimitedPartnershipUnitsOutstanding'))
        )""",
        reads=("raw.sec_facts", "raw.sec_filings"),
    ),
    149: Problem(
        "A quarter's net income read from a later report that gave only the whole group's profit, after a report had "
        "given its owners' share.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """(cik, quarter_end, version) in (
            with income as (   -- each quarter's own net income as the clean layer read it, and until when it stood
                select r.cik, r.accn, r.period_start, r.period_end, r.val, r.public_at,
                       lead(r.public_at) over (partition by r.cik, r.period_start, r.period_end
                                               order by r.public_at, r.accn) as until
                from clean.reported r
                where r.concept = 'net_income' and r.kind = 'flow' and r.nq = 1
            ),
            owners as (   -- each report's owners' share of a period's profit
                select f.cik, f.accn, f.period_start, f.period_end, f.val,
                       s.acceptance_datetime::timestamptz as public_at
                from raw.sec_facts f
                join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
                where f.taxonomy = 'us-gaap' and f.tag = 'NetIncomeLoss' and f.unit = 'USD'
                  and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
            ),
            group_only as (   -- a figure from a report that gave no owners' share, after a report that gave one: a
                              -- zero is none, unless it is the figure read
                select i.*
                from income i
                where not exists (select 1 from owners o where o.cik = i.cik and o.accn = i.accn
                                  and o.period_start = i.period_start and o.period_end = i.period_end
                                  and (o.val <> 0 or o.val = i.val))
                  and exists (select 1 from owners o where o.cik = i.cik and o.period_start = i.period_start
                              and o.period_end = i.period_end and o.val <> 0 and o.public_at <= i.public_at)
            )
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join group_only g on g.cik = f.cik and g.period_end = f.quarter_end and f.public_at >= g.public_at
                             and (g.until is null or f.public_at < g.until)
        )""",
        reads=("clean.reported", "raw.sec_facts", "raw.sec_filings"),
    ),
    # the figures the checks on the numbers find wrong (src/engine/faulty.py), emptied from the version they went
    # public in
    71: Problem(
        "Cash from operations that turned the sign of the version before, the same size, with nothing to settle it.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.wrong("sign turned", "operating_cash_flow"),
        reads=("clean.quarter_values",),
    ),
    73: Problem(
        "Cash from operations a thousand times too big for the company's quarters before it and its own assets.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.wrong("too big", "operating_cash_flow"),
        reads=("clean.quarter_values",),
    ),
    75: Problem(
        "Net income that turned the sign of the version before, the same size, with nothing to settle it.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.wrong("sign turned", "net_income"),
        reads=("clean.quarter_values",),
    ),
    78: Problem(
        "Net income a thousand times too big for the company's quarters before it and its own assets.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.wrong("too big", "net_income"),
        reads=("clean.quarter_values",),
    ),
    107: Problem(
        "Revenue a thousand times too big for the company's quarters before it and its own assets.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.wrong("too big", "revenue"),
        reads=("clean.quarter_values",),
    ),
    108: Problem(
        "A report filed since 2012 the clean layer reads no figure from, since the SEC's tables hold none of its "
        "figures, though it came with a data file of its own.",
        "raw.sec_filings",
        ("cik", "accession_number"),
        """form in ('10-K', '10-Q', '10-K/A', '10-Q/A') and (is_xbrl or is_inline_xbrl)
            -- filed since 2012, as the ticket counts them and data files are read (sec.FILES_SINCE)
            and filing_date >= '2012-01-01'
            -- the SEC's tables hold none of its figures, under any company
            and accession_number not in (select accn from raw.sec_facts)
            -- and no other report they hold figures of gives its date
            and not exists (select 1 from raw.sec_filings o
                            where o.cik = sec_filings.cik and o.report_date = sec_filings.report_date
                              and o.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
                              and o.accession_number in (select accn from raw.sec_facts))
            -- and the clean layer reads none of its figures
            and accession_number not in (select accn from clean.reported)""",
        reads=("raw.sec_facts", "clean.reported"),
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
