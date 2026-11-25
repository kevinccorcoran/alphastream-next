"""The checks: figures in the filings that cannot be right, found before the quarters are built. Each bad figure gets
one row in clean.bad_figures, with its kind, and the clean layer leaves it out of clean.reported. So every table and
view built from it does without that figure: the quarter keeps an earlier version, is worked out from the year so far,
or stays empty. A bad figure never drops the company.

Each check uses only what was public when the figure went public: its own filing, and the versions of the same number
for the same period filed before it. A figure first filed wrong was used until a later one replaced it, as it was then.
  - wrong sign: a figure filed again with its sign turned. Which one is right, the figure cannot say. A quarter is
    worked out from the year so far: Interpublic's report for 2016 gave its fourth quarter's net income as -336.9
    million and the next year's as 336.9 million, and the year less nine months gives 317.6 million. Where the year
    so far is not there, and for a longer period, the figure as first filed stands, as it was then. Edgewell's annual
    report for 2025 gave its cash from operations for 2023 as -216.1 million, after 216.1 million in its own report
  - wrong scale: a figure filed again a thousand times smaller, a figure in thousands read as dollars. Magnachip's
    reports for 2026 gave its cash from operations for the first quarter of 2025 as a thousandth of the 4.7 million it
    first filed. The figure as first filed stands. A figure filed again a thousand times larger is the correction
  - wrong scale too: a figure above ten times the total assets its own filing gives, and above a billion dollars.
    L & L Energy's amended annual report gave its cash from operations as 30 trillion dollars
  - wrong dates: a quarter's figure that is the year so far, as Spirit AeroSystems filed its second and third quarters
    of 2016. The quarter is worked out from the year so far instead
  - zero over a figure: a zero filed over a figure that was not zero. Dentsply Sirona's amended annual report for 2021
    gave its first quarter's cash from operations as zero, after 49 million. The figure stands
A version that gives the figure as first filed again is never bad: Edgewell's report for 2026 turned 2024's back.
Only cash from operations and net income are checked so far."""

import duckdb

CHECKED = ("operating_cash_flow", "net_income")  # the numbers checked so far
# Two figures this close in size but opposite in sign are one figure with its sign turned
FLIPPED = 0.005
# A figure filed again this many times smaller than an earlier one is in thousands, read as dollars
THOUSANDTH = (900, 1100)
# A cash flow or profit above this many times the total assets its own filing gives, and above this many dollars
ABOVE_ASSETS = 10
TOO_BIG = 1e9
# Each kind of bad figure and what the clean layer does with it, in the order a figure takes them when several apply
KINDS = {
    "wrong scale": "Filed again a thousand times smaller, or above ten times the company's assets and a billion "
    "dollars. An earlier version stands.",
    "wrong sign": "Filed again with its sign turned. A quarter is worked out from the year so far. Otherwise the "
    "figure as first filed stands.",
    "zero over a figure": "A zero filed over a figure that was not zero. The figure stands.",
    "wrong dates": "A quarter's figure that is the year so far. The quarter is worked out from the year so far.",
}


def _listed(values) -> str:
    """Values as SQL reads a list."""
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def find(con: duckdb.DuckDBPyConnection, source: str = "reported_all") -> None:
    """Write clean.bad_figures: one row per bad figure in source, every reported number one row per change, with the
    kind that found it and the figure it was tested against. Prints how many each kind found."""
    low, high = THOUSANDTH
    order = "[" + ", ".join(f"'{kind}'" for kind in KINDS) + "]"
    con.execute(f"""
        create or replace table clean.bad_figures as
        with checked as (
            -- rule: Checks cash from operations and net income, each version in the order it went public
            select cik, concept, period_start, period_end, nq, val, accn, form, public_at,
                   row_number() over w as n, first_value(val) over w as first_val
            from {source}
            where concept in {_listed(CHECKED)} and period_start is not null
            window w as (partition by cik, concept, period_start, period_end order by public_at, accn)
        ),
        again as (   -- each version beside each version of the same period filed before it
            select b.*, a.val as before
            from checked b
            join checked a on a.cik = b.cik and a.concept = b.concept and a.period_start = b.period_start
                          and a.period_end = b.period_end and a.n < b.n
            -- rule: Never finds bad a version that gives the figure as first filed again
            where abs(b.val - b.first_val) > {FLIPPED} * abs(b.first_val)
        ),
        filed_again as (
            select cik, concept, period_start, period_end, nq, accn, form, public_at, val, before as against,
                   case
                        -- rule: Finds a figure filed again with its sign turned
                        when before <> 0 and abs(val + before) <= {FLIPPED} * abs(before) then 'wrong sign'
                        -- rule: Finds a figure filed again a thousand times smaller
                        when val <> 0 and abs(before / val) between {low} and {high} then 'wrong scale'
                        -- rule: Finds a zero filed over a figure that was not zero
                        when val = 0 and before <> 0 then 'zero over a figure'
                   end as kind
            from again
        ),
        assets as (   -- the total assets each filing gives, at the latest date it gives them
            select cik, accn, arg_max(val, period_end) as assets
            from {source}
            where concept = 'total_assets'
            group by all
        ),
        too_big as (
            select c.cik, c.concept, c.period_start, c.period_end, c.nq, c.accn, c.form, c.public_at, c.val,
                   a.assets as against, 'wrong scale' as kind
            from checked c
            join assets a on a.cik = c.cik and a.accn = c.accn
            -- rule: Finds a figure above ten times its filing's total assets and above a billion dollars
            where abs(c.val) > {TOO_BIG} and a.assets > 0 and abs(c.val) > {ABOVE_ASSETS} * a.assets
        ),
        year_so_far as (
            select q.cik, q.concept, q.period_start, q.period_end, q.nq, q.accn, q.form, q.public_at, q.val,
                   y.val as against, 'wrong dates' as kind
            from checked q
            join checked y on y.cik = q.cik and y.concept = q.concept and y.accn = q.accn
                          and y.period_end = q.period_end and y.nq > 1
            -- rule: Finds a quarter's figure that is the year so far its own filing gives
            where q.nq = 1 and q.val <> 0 and q.val = y.val
              -- rule: Only when the months before that quarter were not zero, as known then
              and exists (select 1 from checked p
                           where p.cik = y.cik and p.concept = y.concept and p.period_start = y.period_start
                             and p.nq = y.nq - 1 and p.public_at <= q.public_at and p.val <> 0)
        ),
        found as (
            select * from filed_again where kind is not null
            union all by name
            select * from too_big
            union all by name
            select * from year_so_far
        )
        select cik, concept, kind, period_start, period_end, nq, accn, form, public_at, val, against
        from found
        -- rule: Gives each bad figure one row, under the first kind that finds it
        qualify row_number() over (partition by cik, concept, accn, period_start, period_end
                                   order by list_position({order}, kind), abs(against) desc, against) = 1""")
    counts = dict(con.execute("select kind, count(*) from clean.bad_figures group by kind").fetchall())
    said = ", ".join(f"{counts.get(kind, 0):,} {kind}" for kind in KINDS)
    print(f"clean.bad_figures  {sum(counts.values()):,} rows: {said}", flush=True)
