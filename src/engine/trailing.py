"""clean.fundamentals_trailing: the twelve months ending at each quarter, as they could be known when it went public.

It has the same rows as clean.fundamentals, one per company, per quarter, per version, and the same columns in the same
order. So a formula written on a quarter reads a year here.
  - a figure that adds up over a period, such as revenue, is the last four quarters added up: the quarter's own
    version and, for the three quarters before it, the latest version public by then. It stays empty unless the four
    span a year and all four have the figure
  - a balance sheet figure, and the shares outstanding, are the quarter's end's
  - each figure in dollars has its twin in August 2012 dollars beside it (revenue_real), from the quarters' twins: the
    four added up, or the quarter end's. So a size means the same in any year
  - complete says whether the last four quarters span a year
Earnings per share and average share counts stay out: they do not add up across quarters.

A row uses only numbers public by its public_at, so a test reads it as it reads clean.fundamentals: a company's twelve
months on a date are those of its newest quarter public by then, in its latest version public by then. features.ranks
names that quarter and version for each month's end. For looking, report.fundamentals_trailing_years counts whole
years back from each company's newest quarter, from every quarter's newest numbers.

The features layer adds up its twelve months by the same rule, FOUR_QUARTERS (features.py)."""

import duckdb

NAME = "clean.fundamentals_trailing"
# The columns that say which company, quarter and version a row is, and when it went public: clean.fundamentals' own
ROW = [
    "cik",
    "name",
    "ticker",
    "exchange",
    "industry",
    "type",
    "quarter_end",
    "fiscal_year",
    "fiscal_quarter",
    "version",
    "public_at",
]
# The last four quarters span a year when the oldest ended 250 to 290 days before the newest
FOUR_QUARTERS = "date_diff('day', p3.quarter_end, v.quarter_end) between 250 and 290"
BACK = range(1, 4)  # the earlier quarters a row reads for its twelve months: p1 to p3
KNOWN = "p{n}.public_at <= v.public_at"  # an earlier quarter is read in its latest version public by the row's own
BUILT = "fundamentals_trailing_built"  # the rows wait here for their checks, so a build that fails keeps the last table


def lines() -> tuple[list[str], list[str]]:
    """The figures added up over the four quarters, and those taken at the quarter's end, each in clean.fundamentals'
    order."""
    from . import clean  # here, not at the top: the clean layer builds this table

    added = [c for c in [*clean.CONCEPTS, "free_cash_flow"] if c in clean.FLOWS]
    at_end = [c for c, (kind, _, _) in clean.CONCEPTS.items() if kind == "stock"]
    return added, at_end


def columns() -> list[str]:
    """The table's columns: clean.fundamentals' own in its order, with complete after them, and without the figures
    that do not add up."""
    from . import clean

    added, at_end = lines()
    kept = [c for c in [*clean.CONCEPTS, "free_cash_flow"] if c in added or c in at_end]
    return [*ROW, "complete", *kept, *(f"{c}_real" for c in clean.MONEY)]


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Build clean.fundamentals_trailing from clean.fundamentals. Either every check passes and the table is replaced,
    or the last one stays."""
    from . import clean

    added, at_end = lines()

    def year(c: str) -> str:
        return f"case when {FOUR_QUARTERS} then v.{c} + {' + '.join(f'p{n}.{c}' for n in BACK)} end as {c}"

    pad = ",\n                   "
    sums = pad.join(year(c) for c in added)
    ends = pad.join(f"v.{c}" for c in at_end)
    twins = pad.join(year(f"{c}_real") if c in added else f"v.{c}_real" for c in clean.MONEY)
    read = [f"p{n}_public_at" for n in BACK]  # when each earlier quarter it read went public, for the check below
    earlier = "\n            ".join(
        f"asof left join q p{n} on p{n}.cik = v.cik and p{n}.seq = v.seq_{n} and {KNOWN.format(n=n)}" for n in BACK
    )
    con.execute(f"""
        create or replace temp table {BUILT} as
        with q as (
            select *,
                   -- rule: Numbers each company's quarters in order, so a row finds the three before it
                   dense_rank() over (partition by cik order by quarter_end) as seq
            from clean.fundamentals
        ),
        v as (select *, {", ".join(f"seq - {n} as seq_{n}" for n in BACK)} from q),
        years as (
            select {", ".join(f"v.{c}" for c in ROW)},
                   -- rule: Says whether the last four quarters span a year
                   coalesce({FOUR_QUARTERS}, false) as complete,
                   -- rule: Adds up the last four quarters when they span a year and all four have the figure
                   {sums},
                   -- rule: Takes each balance sheet figure, and the shares, at the quarter's end
                   {ends},
                   -- rule: Adds up the four quarters' 2012 dollars, and takes a balance's at the quarter's end
                   {twins},

                   {", ".join(f"p{n}.public_at as p{n}_public_at" for n in BACK)}
            from v
            -- rule: Uses each earlier quarter as it was known when this row went public
            {earlier}
        )
        -- rule: Keeps the columns of clean.fundamentals, in its order
        select {", ".join(columns())}, {", ".join(read)}
        from years""")
    rows, keys, late = con.execute(f"""
        select count(*), count(distinct (cik, quarter_end, version)),
               count(*) filter (where {" or ".join(f"{c} > public_at" for c in read)})
        from {BUILT}""").fetchone()
    source = con.execute("select count(*) from clean.fundamentals").fetchone()[0]
    if rows != source:  # the same rows as clean.fundamentals: a join that would add or lose one stops here
        raise RuntimeError(f"{NAME}: {rows:,} rows, where clean.fundamentals has {source:,}")
    if keys != rows:  # one row per company, quarter and version
        raise RuntimeError(f"{NAME}: {rows - keys:,} rows double a company's quarter and version")
    if late:  # data rule 5: a row uses only what was public when it went public
        raise RuntimeError(f"{NAME}: {late:,} rows use numbers that went public after them")
    con.execute(f"""
        create or replace table {NAME} as
        select * exclude ({", ".join(read)}) from {BUILT}
        order by cik, quarter_end, version""")
    con.execute(f"create unique index fundamentals_trailing_key on {NAME} (cik, quarter_end, version)")
    con.execute(f"drop table {BUILT}")
    print(f"{NAME}  {rows:,} rows", flush=True)
