"""Each data problem a fix closes, kept as the rows that showed it.

A fix names its ticket's problem here: the table whose rows show it, and a where that finds them in today's tables.
Its merge and deploy keeps those rows in defects.before, marked with the ticket, once the new code is in and before
production's numbers are rebuilt with it, and lists the problem in defects.problems. A listed problem is never kept
again, so its rows stay the problem as it was. After the rebuild the ticket gets two queries, the rows before and the
same rows now, so the problem and its fix can be read side by side in the copy.

The rows of every problem share the one table, so each fix adds rows and never a table. Its columns are those of each
table a problem is found in. A row fills the columns of its own table."""

import re
from dataclasses import dataclass

import duckdb

from . import faulty, pool
from .clean import (
    CONTINUING,
    CURRENT_DEBT,
    DATED_AT_FILING,
    FILE_FACTS,
    HELD_TO_YEAR_SO_FAR,
    LATER_FIGURES,
    LIKE_AGREED,
    LIKE_NAMES,
    MONTHS_RENAMED,
    NEAR_DAYS,
    NEVER_NEGATIVE,
    NONCURRENT_DEBT,
    ONE_NAME,
    OWN_REPORT_DAYS,
    PAGE_BALANCES,
    PAGE_FIGURES,
    PAGES_BEFORE,
    PER_UNIT_OTHER,
    QUARTER_DAYS,
    SHOWN,
    STAND_IN_AGREEMENT,
    STAND_IN_TOLERANCE,
    YEAR_RENAMED,
    ZONE,
    _listed,
    _rounded_to,
    cost_agrees,
    eps_agrees,
    eps_basis,
    eps_dated,
    file_facts,
    forms,
    joint_reports,
    own_retained,
    own_shares,
    page_facts,
    page_names,
    paged_dates,
    read_facts,
    renames,
    report_dates,
    still_barred,
)
from .pages import TURNED
from .pool import SPAC_NAME

SCHEMA = "defects"
KEPT = f"{SCHEMA}.problems"  # each kept problem once: what it was, and how many rows had it
BEFORE = f"{SCHEMA}.before"  # the rows that had each problem before its fix, marked with its ticket
OLD = re.compile(r"t(\d+)_before")  # the table of its own each fix kept its rows in, before they shared one


@dataclass(frozen=True)
class Problem:
    about: str  # the problem in plain words, one sentence
    table: str  # the table whose rows show it
    key: tuple[str, ...]  # the columns that name one of its rows, as the map has them
    where: str  # the rows that show it, in today's tables
    reads: tuple[str, ...] = ()  # any other table the where reads, listed with the problem when it is kept


# The name a basic count under a company's own name is read as (clean.own_shares), its diluted one the other: #286
BASIC_AVERAGE = "WeightedAverageNumberOfSharesOutstandingBasic"
# The payments #181's and #235's problems are about, with their statement's anchor: the lines clean.ANCHORS held when
# they were kept, so their rows stay the problem as it was
PAYMENTS = ("dividends_paid", "buybacks")
CASH_FLOW_ANCHOR = "operating_cash_flow"
# each payment worked out from its year so far with its statement's anchor, as SQL rows
_LINES = ", ".join(f"('{line}', '{CASH_FLOW_ANCHOR}')" for line in PAYMENTS)
# SQL: the version f holds a figure of the payment w names
_HELD = " or ".join(f"(w.concept = '{line}' and f.{line} is not null)" for line in PAYMENTS)
# the companies the pool leaves out, as the clean build leaves them out (clean.left_out): none of their figures is read
_OUTSIDE = "select cik from clean.pool where not in_pool"


# The EPS names #323 reads, CONTINUING's and PER_UNIT_OTHER's, as SQL
_EPS_NAMES = ", ".join(sorted({f"'{n}'" for names in (*CONTINUING.values(), *PER_UNIT_OTHER.values()) for n in names}))


def _own_statements(ciks: str, anchor: str = CASH_FLOW_ANCHOR) -> str:
    """The statement's anchor as each report gave it, with the report's own date as the clean build dates it
    (clean.report_dates), for the companies the query ciks gives, as SQL: cik, period_end, report_date, public_at.
    The reports are read as the clean build reads them, the data files' figures too, and none under a company the
    pool leaves out (clean.read_facts). A with before it gives the joint reports as joint_moved (clean.joint_reports).
    An old report's printed page files no statement whole, as the clean build counts it: only a report the SEC's tables
    or its own data file hold figures of counts."""
    # only those companies' figures, and those of the joint reports they own, before the joint reports move
    raw = (
        f"(select * from raw.sec_facts where cik in ({ciks})"
        f" or cik in (select from_cik from joint_moved where to_cik in ({ciks})))"
    )
    read = read_facts("joint_moved", f"({file_facts()})", raw, _OUTSIDE)
    facts = f"(select * from ({read}) where cik in ({ciks}))"
    return f"""
        select r.cik, r.period_end, s.report_date, r.public_at
        from clean.reported r
        join ({report_dates(facts)}) s on s.cik = r.cik and s.accession_number = r.accn
        where r.kind = 'flow' and r.concept in ('{anchor}') and r.cik in ({ciks})
          and r.accn in (select accn from {facts})"""


def _own_report(row: str, day: str) -> str:
    """SQL: the anchor row of _own_statements came from the report for the quarter ending that day, as the clean
    build counts it (clean.OWN_REPORT_DAYS)."""
    return (
        f"abs(date_diff('day', {row}.report_date, {day})) <= {OWN_REPORT_DAYS} "
        f"and abs(date_diff('day', {row}.period_end, {day})) <= {OWN_REPORT_DAYS}"
    )


def _left_blank(lines: tuple[str, ...], anchor: str) -> str:
    """SQL for #181's kind of problem, for these lines of one statement and its anchor: the quarters of
    clean.fundamentals whose line is blank though its six or nine months are filed, because a quarter before filed the
    statement but left the line out. Each quarter before gave the line, or its own report filed the statement
    (OWN_REPORT_DAYS), and the quarter does not come out below zero on a number that never is (NEVER_NEGATIVE)."""
    rows = ", ".join(f"('{line}', '{anchor}')" for line in lines)
    return f"""(cik, quarter_end) in (
            with blank as (   -- six or nine months with no months before it filed, its quarter blank, and the quarters
                              -- before it, ending e1 and e2
                select d.cik, d.concept, d.period_start as s, d.period_end as q_end, d.val, a.period_end as e1,
                       b.period_end as e2
                from clean.reported d
                join (values {rows}) x (concept, anchor) on x.concept = d.concept
                join clean.reported a on a.cik = d.cik and a.concept = x.anchor and a.kind = 'flow' and a.nq = 1
                                     and a.period_start = d.period_start
                left join clean.reported b on d.nq = 3 and b.cik = d.cik and b.concept = x.anchor and b.kind = 'flow'
                                          and b.nq = 2 and b.period_start = d.period_start and b.period_end > a.period_end
                where d.kind = 'flow' and d.nq in (2, 3) and (d.nq = 2 or b.cik is not null)
                  and abs(date_diff('day', coalesce(b.period_end, a.period_end), d.period_end) - {QUARTER_DAYS}) <= 30
                  and not exists (select 1 from clean.reported n where n.cik = d.cik and n.concept = d.concept
                                  and n.kind = 'flow' and n.nq = d.nq - 1 and n.period_start = d.period_start)
                  and not exists (select 1 from clean.reported z where z.cik = d.cik and z.concept = d.concept
                                  and z.kind = 'flow' and ((z.period_end = a.period_end and z.period_start <> d.period_start)
                                       or (z.period_end = b.period_end and z.period_start <> a.period_end + 1)))
                  and not exists (select 1 from clean.quarter_values v where v.cik = d.cik and v.concept = d.concept
                                  and v.q_end = d.period_end)
            ),
            joint_moved as materialized ({joint_reports(_OUTSIDE)}),
            own as ({_own_statements("select cik from blank", anchor)})
            select m.cik, m.q_end
            from blank m
            left join clean.reported p on p.cik = m.cik and p.concept = m.concept and p.kind = 'flow' and p.nq = 1
                                      and ((p.period_start = m.s and p.period_end = m.e1)
                                           or (p.period_start = m.e1 + 1 and p.period_end = m.e2))
            -- each quarter before gave the line, or its own report filed the line's statement (#235)
            where (exists (select 1 from clean.reported g where g.cik = m.cik and g.concept = m.concept
                           and g.kind = 'flow' and g.period_start = m.s and g.period_end = m.e1)
                   or exists (select 1 from own o where o.cik = m.cik and {_own_report("o", "m.e1")}))
              and (m.e2 is null
                   or exists (select 1 from clean.reported g where g.cik = m.cik and g.concept = m.concept
                              and g.kind = 'flow' and g.period_start = m.e1 + 1 and g.period_end = m.e2)
                   or exists (select 1 from own o where o.cik = m.cik and {_own_report("o", "m.e2")}))
            group by m.cik, m.q_end, m.concept, m.val
            having not (m.concept in {NEVER_NEGATIVE}
                        and m.val < coalesce(max(p.val) filter (where p.period_start = m.s), 0)
                                    + coalesce(max(p.val) filter (where p.period_start <> m.s), 0)))"""


# the numbers with a name in SHOWN when #120 was kept, before the like names joined them, and those names, as
# clean.concepts holds them (concept:taxonomy:tag)
_SHOWN_120 = {concept: names for concept, names in SHOWN.items() if concept not in LIKE_NAMES}
_SHOWN_NUMBERS = ", ".join(f"'{c}'" for c in _SHOWN_120)
_SHOWN_NAMES = ", ".join(f"'{c}:{name}'" for c, names in _SHOWN_120.items() for name in names)
# their figures in raw.sec_facts, under any of their names
_SHOWN_FACTS = f"""(select * from raw.sec_facts
          where tag in (select tag from clean.concepts where concept in ({_SHOWN_NUMBERS})))"""


# the like names a company reads once it has shown they agree (clean.LIKE_NAMES), as SQL rows: figure, taxonomy, tag
_LIKE = ", ".join(
    f"('{c}', '{n.split(':')[0]}', '{n.split(':')[1]}')" for c, names in LIKE_NAMES.items() for n in names
)
_LIKE_NUMBERS = "(" + ", ".join(f"'{c}'" for c in LIKE_NAMES) + ")"
# SQL for the figure of the like name g names in the version f
_LIKE_FIGURE = "case g.figure " + " ".join(f"when '{c}' then f.{c}" for c in LIKE_NAMES) + " end"
# the balances in raw.sec_facts under a like name, or any name of the figures they are like
_LIKE_FACTS = f"""(select * from raw.sec_facts where period_start is null
          and (tag in (select tag from clean.concepts where concept in {_LIKE_NUMBERS})
               or tag in ({", ".join(f"'{n.split(':')[1]}'" for names in LIKE_NAMES.values() for n in names)})))"""


# the sums that give a quarter its row though no report is dated on it (clean._later_quarters), as SQL
_LATER = ", ".join(f"'{c}'" for c in LATER_FIGURES)


# One entry per ticket, added with its fix and never removed, so its kept rows keep their problem
PROBLEMS = {
    134: Problem(
        "A rank read from a quarter that ended over 210 days before its date.",
        "features.ranks",
        ("cik", "decision_date"),
        "decision_date - quarter_end > 210",
    ),
    28: Problem(
        "A company named as a SPAC whose type is not SPAC, because only its industry code was read.",
        "clean.pool",
        ("cik",),
        f"type <> 'spac' and regexp_matches(name, '{SPAC_NAME}')",
    ),
    113: Problem(
        "A member ranked as a company of its own though it is another member's subsidiary or reports its figures.",
        "features.ranks",
        ("cik", "decision_date"),
        f"""(cik, decision_date) in (
            select r.cik, r.decision_date
            from features.ranks r
            join ({pool.found()}) s on s.cik = r.cik and s.since <= r.decision_date)""",
        ("clean.pool", "raw.sec_filings", "raw.sec_facts"),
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
    128: Problem(
        "A net income figure no report turned, in a report whose page is kept, that the company's other figures public "
        "by then work out at its size with the other sign.",
        "clean.reported",
        ("cik", "concept", "accn", "period_start", "period_end", "public_at"),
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
        _left_blank(PAYMENTS, CASH_FLOW_ANCHOR),
        reads=(
            "clean.reported",
            "clean.quarter_values",
            "raw.sec_facts",
            "raw.sec_file_facts",
            "raw.sec_filings",
            "clean.pool",
        ),
    ),
    235: Problem(
        "A second or third quarter's buybacks or dividends that count a quarter before them as nothing, though no "
        "report of that quarter's own filed its cash flow.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            with alone as (   -- six or nine months with no months before it filed, and the quarters before it, ending
                              -- e1 and e2, as the clean build finds them
                select d.cik, d.concept, d.period_start as s, d.period_end as q_end, min(d.public_at) as known,
                       a.period_end as e1, b.period_end as e2
                from clean.reported d
                join (values {_LINES}) x (concept, anchor) on x.concept = d.concept
                join clean.reported a on a.cik = d.cik and a.concept = x.anchor and a.kind = 'flow' and a.nq = 1
                                     and a.period_start = d.period_start
                left join clean.reported b on d.nq = 3 and b.cik = d.cik and b.concept = x.anchor and b.kind = 'flow'
                                          and b.nq = 2 and b.period_start = d.period_start and b.period_end > a.period_end
                where d.kind = 'flow' and d.nq in (2, 3) and (d.nq = 2 or b.cik is not null)
                  and abs(date_diff('day', coalesce(b.period_end, a.period_end), d.period_end) - {QUARTER_DAYS}) <= 30
                  and not exists (select 1 from clean.reported n where n.cik = d.cik and n.concept = d.concept
                                  and n.kind = 'flow' and n.nq = d.nq - 1 and n.period_start = d.period_start)
                  and not exists (select 1 from clean.reported z where z.cik = d.cik and z.concept = d.concept
                                  and z.kind = 'flow' and ((z.period_end = a.period_end and z.period_start <> d.period_start)
                                       or (z.period_end = b.period_end and z.period_start <> a.period_end + 1)))
                group by d.cik, d.concept, d.period_start, d.period_end, a.period_end, b.period_end
                qualify row_number() over (partition by d.cik, d.concept, d.period_start, d.period_end,
                                                        coalesce(b.period_end, a.period_end)
                                           order by a.period_end) = 1
            ),
            parts as (   -- each quarter before, from its first day to its last
                select cik, concept, q_end, known, s as first_day, e1 as last_day from alone
                union
                select cik, concept, q_end, known, e1 + 1, e2 from alone where e2 is not null
            ),
            open as (   -- each quarter before that had not given the line when the year so far went public, and when
                        -- it first gave it
                select w.cik, w.concept, w.q_end, w.first_day, w.last_day, min(g.public_at) as given
                from parts w
                left join clean.reported g on g.cik = w.cik and g.concept = w.concept and g.kind = 'flow'
                                          and g.period_start = w.first_day and g.period_end = w.last_day
                group by w.cik, w.concept, w.q_end, w.known, w.first_day, w.last_day
                having coalesce(min(g.public_at) > w.known, true)
            ),
            joint_moved as materialized ({joint_reports(_OUTSIDE)}),
            own as ({_own_statements("select cik from open")}),
            nothing as (   -- when its own report first filed its cash flow, and when the quarter first gave the line
                           -- on its own
                select w.cik, w.concept, w.q_end, w.given, min(o.public_at) as filed, min(q.public_at) as quarter_given
                from open w
                left join own o on o.cik = w.cik and {_own_report("o", "w.last_day")}
                left join clean.reported q on q.cik = w.cik and q.concept = w.concept and q.kind = 'flow' and q.nq = 1
                                          and q.period_end = w.q_end
                group by w.cik, w.concept, w.q_end, w.first_day, w.last_day, w.given
            )
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join nothing w on w.cik = f.cik and w.q_end = f.quarter_end
            where ({_HELD})
              -- by the version's moment the quarter before had given neither the line nor, in its own report, its
              -- cash flow, and the quarter had not given the line on its own
              and coalesce(w.given > f.public_at, true)
              and coalesce(w.filed > f.public_at, true)
              and coalesce(w.quarter_given > f.public_at, true))""",
        reads=("clean.reported", "raw.sec_facts", "raw.sec_file_facts", "raw.sec_filings", "clean.pool"),
    ),
    198: Problem(
        "A second or third quarter's income tax left blank though its six or nine months are filed, because a quarter "
        "before it filed its income statement, with net income, but left the line out.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        _left_blank(("income_tax",), "net_income"),
        reads=(
            "clean.reported",
            "clean.quarter_values",
            "raw.sec_facts",
            "raw.sec_file_facts",
            "raw.sec_filings",
            "clean.pool",
        ),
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
    145: Problem(
        "A quarter's dividends paid left blank while its company files them as ordinary dividends for a period ending "
        "that quarter, in a report public by then.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """dividends_paid is null and exists (
            select 1
            from raw.sec_facts f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            where f.cik = fundamentals.cik and f.period_end = fundamentals.quarter_end and f.period_start is not null
              and f.taxonomy = 'us-gaap' and f.tag = 'PaymentsOfOrdinaryDividends' and f.unit = 'USD' and f.val > 0
              and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
        )""",
        reads=("raw.sec_facts", "raw.sec_filings"),
    ),
    146: Problem(
        "A quarter's debt left blank while its balance sheet gives debt for that date under another name, such as "
        "notes payable, in a report public by then.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""exists (
            select 1
            from raw.sec_facts f
            join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
            where f.cik = fundamentals.cik and f.period_end = fundamentals.quarter_end and f.period_start is null
              and f.taxonomy = 'us-gaap' and f.unit = 'USD' and f.val > 0
              and ((fundamentals.current_debt is null and f.tag in {CURRENT_DEBT})
                   or (fundamentals.long_term_debt is null and f.tag in {NONCURRENT_DEBT}))
              and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
        )""",
        reads=("raw.sec_facts", "raw.sec_filings"),
    ),
    251: Problem(
        "A share count at or below zero, an average one or the shares outstanding, or an EPS worked out over one: no "
        "company that files its numbers has none.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """shares_basic_average <= 0 or shares_diluted_average <= 0 or shares <= 0
            or not isfinite(eps_basic) or not isfinite(eps_diluted)""",
    ),
    260: Problem(
        "A share count a thousand or a million times too small, a count in thousands or millions read as shares, or "
        "an EPS worked out over one.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        faulty.still_wrong("too small", (*faulty.CHECKS["too small"].figures, *faulty.EPS)),
        reads=("clean.quarter_values", "clean.reported"),
    ),
    188: Problem(
        "A company ranked though most of its core figures are faulty: one Kevin took out of the ranks.",
        "features.ranks",
        ("cik", "decision_date"),
        f"""(cik, decision_date) in (
            select r.cik, r.decision_date
            from features.ranks r
            join ({pool.taken_out()}) t on t.cik = r.cik and t.since <= r.decision_date)""",
        ("clean.pool",),
    ),
    120: Problem(
        "A figure that came, on its version's own day, from a judgement that used a report filed after that day: "
        "debt or revenue read under another name the company showed agrees with its own only in a later report.",
        "clean.reported",
        ("cik", "concept", "accn", "period_start", "period_end", "public_at"),
        # a balance has no start: the day before any start stands for it, which an in can match
        f"""(cik, concept, accn, coalesce(period_start, date '0001-01-01'), period_end, public_at) in (
            with joint_moved as materialized ({joint_reports(_OUTSIDE)}),
            figures as materialized (   -- each figure of a number with a name in SHOWN, under any of its names, as
                                        -- the clean build reads the SEC's numbers
                select f.cik, c.concept, c.taxonomy || ':' || c.tag as name, c.stand_in,
                       c.concept || ':' || c.taxonomy || ':' || c.tag in ({_SHOWN_NAMES}) as shown,
                       f.accn, f.period_start, f.period_end, f.val
                from ({read_facts("joint_moved", f"({file_facts()})", _SHOWN_FACTS, _OUTSIDE)}) f
                join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit
                where c.concept in ({_SHOWN_NUMBERS})
            ),
            accepted as (   -- when each of their filings went public
                select accession_number as accn, min(acceptance_datetime::timestamptz) as public_at
                from raw.sec_filings
                where acceptance_datetime is not null and accession_number in (select accn from figures)
                group by all
            ),
            beside as (   -- when the company first gave each name in SHOWN beside a figure under the number's own
                          -- names, not zero, in one filing for one period: before then it had shown nothing
                select s.cik, s.concept, s.name, min(a.public_at) as since
                from figures s
                join figures o on o.cik = s.cik and o.concept = s.concept and o.accn = s.accn
                              and o.period_end = s.period_end and o.period_start is not distinct from s.period_start
                              and not o.stand_in and o.val <> 0
                join accepted a on a.accn = s.accn
                where s.shown
                group by all
            )
            select r.cik, r.concept, r.accn, coalesce(r.period_start, date '0001-01-01'), r.period_end, r.public_at
            from clean.reported r
            join figures s on s.cik = r.cik and s.concept = r.concept and s.accn = r.accn and s.shown
                          and s.period_end = r.period_end and s.period_start is not distinct from r.period_start
                          and s.val = r.val
            left join beside b on b.cik = s.cik and b.concept = s.concept and b.name = s.name
            -- read under a name in SHOWN: no other name gives the figure in its filing for its period
            where not exists (select 1 from figures o where o.cik = r.cik and o.concept = r.concept and o.accn = r.accn
                                and o.period_end = r.period_end and o.period_start is not distinct from r.period_start
                                and not o.shown and o.val = r.val)
            group by all
            -- before any report public by then gave one of those names beside the company's own figure
            having bool_and(b.since is null or b.since > r.public_at))""",
        reads=("clean.concepts", "clean.pool", "raw.sec_facts", "raw.sec_file_facts", "raw.sec_filings"),
    ),
    226: Problem(
        "A quarter with no retained earnings, though its old report's printed page gives it by a name the reader "
        'learned later, as "Accumulated (deficit)" or "Earnings reinvested in the business".',
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """retained_earnings is null and exists (
            select 1
            from raw.sec_old_page_figures g
            join raw.sec_filings s on s.cik = g.cik and s.accession_number = g.accession_number
            -- the page's figure for the quarter's last day, in a report public by the row's version
            where g.cik = fundamentals.cik and s.report_date = fundamentals.quarter_end
              and g.figure = 'retained_earnings' and g.how = 'name learned later'
              and s.acceptance_datetime::timestamptz <= fundamentals.public_at
        )""",
        reads=("raw.sec_filings", "raw.sec_old_page_figures"),
    ),
    277: Problem(
        "A quarter with no fiscal year or quarter: its first report came before the company's first data file, so the "
        "SEC's data names it nothing.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        "fiscal_year is null or fiscal_quarter is null",
    ),
    282: Problem(
        "A quarter with no retained earnings, though its own report's data file gives it under a name of the "
        "company's own, as Microsoft's quarters from December 2010 to March 2012 do.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join ({own_retained()}) o on o.cik = f.cik and o.period_end = f.quarter_end
            join raw.sec_filings s on s.cik = o.cik and s.accession_number = o.accn
            -- the report's own line for the quarter's last day, in a report public by the row's version
            where f.retained_earnings is null and s.acceptance_datetime::timestamptz <= f.public_at)""",
        reads=("raw.sec_file_facts", "raw.sec_filings", "raw.sec_facts"),
    ),
    286: Problem(
        "A quarter with no weighted average share count, basic or diluted, though its own report's data file gives "
        "the quarter's count under a name of the company's own, as Hudson Pacific's quarter to June 2013 does.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join ({own_shares()}) o on o.cik = f.cik and o.period_end = f.quarter_end
            join raw.sec_filings s on s.cik = o.cik and s.accession_number = o.accn
            -- the report's own count for the quarter, in a report public by the row's version, on a basis the row
            -- gives none for. A count for the year so far is not the quarter's: one is worked out from it only
            -- where the months before are known
            where s.acceptance_datetime::timestamptz <= f.public_at
              and round(date_diff('day', o.period_start, o.period_end) / {QUARTER_DAYS}) = 1
              and case o.tag when '{BASIC_AVERAGE}' then f.shares_basic_average
                             else f.shares_diluted_average end is null)""",
        reads=("raw.sec_file_facts", "raw.sec_filings", "raw.sec_facts"),
    ),
    320: Problem(
        "A quarter whose own old report's printed page the clean layer holds but does not read, so its figures stay "
        "blank and their faulty records say the company filed nothing: a rename that only changes the spelling, "
        'spacing or legal form of its name bars it, as "KFORCE  INC" to KFORCE INC barred Kforce\'s pages back to 2006. '
        "Not a page dated at its filing, nor one of a company still barred: those stay barred.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end) in (
                with first_filed as (   -- the day each company's first report the clean layer reads figures of went
                                        -- public, as clean.page_facts finds it
                    select cik, min(timezone('{ZONE}', acceptance_datetime::timestamptz)::date) as day
                    from raw.sec_filings
                    where form in {forms(amended=True)}
                      and accession_number in (select accn from raw.sec_facts
                                               union select accession_number from {FILE_FACTS} where tag is not null)
                    group by all
                ),
                changes as (   -- each day a company's name changed, only in spelling or to a new name, or it was no
                               -- longer a shell (8-K 5.06)
                    select cik, day, same from ({renames()})
                    union all
                    select cik, filing_date, false from raw.sec_filings where form like '8-K%' and items like '%5.06%'
                ),
                pages as (   -- each old report page held, filed before 2012 under one company alone, whose figures
                             -- neither the SEC's tables nor its data file give, and the clean layer reads none of
                    select distinct s.cik, s.report_date
                    from raw.sec_filings s
                    join {PAGE_FIGURES} g on g.cik = s.cik and g.accession_number = s.accession_number
                    where g.figure is not null and s.form in {forms()} and s.filing_date < date '{PAGES_BEFORE}'
                      and s.accession_number not in (select accn from raw.sec_facts)
                      and s.accession_number not in (select accession_number from {FILE_FACTS} where tag is not null)
                      and s.accession_number not in (select accession_number from raw.sec_filings
                                                     group by all having count(distinct cik) > 1)
                      and s.accession_number not in (select accn from clean.reported
                                                     union select accn from clean.bad_figures)
                      -- dated at the end of its period, of a company not still barred (clean.page_facts)
                      and date_diff('day', s.report_date, s.filing_date) > {DATED_AT_FILING}
                      and s.cik not in {still_barred()}
                )
                select p.cik, p.report_date
                from pages p
                join first_filed m on m.cik = p.cik
                join changes c on c.cik = p.cik and c.day > p.report_date and c.day <= m.day
                group by all
                -- barred by such renames alone
                having bool_and(c.same)
            )""",
        reads=(
            "raw.sec_companies",
            "raw.sec_filings",
            "raw.sec_facts",
            "raw.sec_file_facts",
            "raw.sec_old_page_figures",
            "clean.reported",
            "clean.bad_figures",
        ),
    ),
    283: Problem(
        "A quarter whose figures from an old report's printed page are a thousand or a million times too big or too "
        'small: the reader missed the unit the statement prints, as "(add 000)" or "$\'M", or took the thousands of '
        "another table.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        """exists (
            with read as (   -- each figure the clean layer read from such a page, or found bad there
                select cik, accn, concept, period_start, period_end from clean.reported
                where accn in (select accession_number from raw.sec_old_page_replaced)
                union
                select cik, accn, concept, period_start, period_end from clean.bad_figures
                where accn in (select accession_number from raw.sec_old_page_replaced)
            ),
            changed as (   -- each figure of a page sec-load-old-page-units replaced that it reads otherwise now, or
                           -- only before or only now: as it was, as it is, its period (its report's date, as the clean
                           -- layer dates it, and its days) and when the page went public
                select coalesce(o.cik, n.cik) as cik, coalesce(o.figure, n.figure) as figure, s.report_date as q_end,
                       coalesce(o.days, n.days) as days, o.val as was, n.val as now,
                       min(s.acceptance_datetime::timestamptz) as public_at
                from (select * from raw.sec_old_page_replaced where figure is not null) o
                full join (select * from raw.sec_old_page_figures
                           where figure is not null
                             and accession_number in (select accession_number from raw.sec_old_page_replaced)) n
                     on n.cik = o.cik and n.accession_number = o.accession_number and n.figure = o.figure
                    and n.period_end = o.period_end and n.days = o.days
                join raw.sec_filings s on s.cik = coalesce(o.cik, n.cik)
                     and s.accession_number = coalesce(o.accession_number, n.accession_number)
                left join read r on r.cik = s.cik and r.accn = s.accession_number and r.concept = o.figure
                     and r.period_end = s.report_date
                     and (case when o.days = 0 then r.period_start is null
                               else abs(date_diff('day', r.period_start, r.period_end) + 1 - o.days) <= 10 end)
                where o.val is distinct from n.val
                  -- rule: Takes a figure the clean layer read as it was, or found bad, or one read only now from a
                  -- page it reads
                  and (r.cik is not null
                       or (o.figure is null and s.accession_number in (select accn from read)))
                group by all
            ),
            again as (   -- each later report that gives such a figure's period again: when, and what
                select g.cik, g.figure, g.q_end, g.days, g.public_at as page_at, r.public_at, r.val, g.now
                from changed g
                join clean.reported r on r.cik = g.cik and r.concept = g.figure and r.period_end = g.q_end
                     and r.public_at > g.public_at
                     and (case when g.days = 0 then r.period_start is null
                               else abs(date_diff('day', r.period_start, r.period_end) + 1 - g.days) <= 10 end)
            ),
            stands as (   -- each such figure, until the first later report gives its period again
                select g.cik, g.figure, g.q_end, g.days, g.was, g.now, g.public_at, min(a.public_at) as until
                from changed g
                left join again a on a.cik = g.cik and a.figure = g.figure and a.q_end = g.q_end
                     and a.page_at = g.public_at
                group by all
            ),
            quarters as (   -- each quarter's figures at those companies: the one before, when it came, and when the
                            -- next came
                select *, lag(val) over w as val_before, lag(public_at) over w as came_after,
                       lead(public_at) over w as known_until
                from clean.quarter_values
                where cik in (select cik from changed)
                window w as (partition by cik, concept, q_end order by public_at)
            ),
            given as (   -- each quarter a report gives a single quarter's figure for, from when
                select cik, concept, period_end, min(public_at) as public_at
                from clean.reported
                where nq = 1 and cik in (select cik from changed)
                group by all
            ),
            moved as (   -- each quarter's figure that came while such a page's stood for it, and what it comes to now
                select v.*, v.val + g.now - g.was as now, v.val * g.now / nullif(g.was, 0) as scaled
                from stands g
                join quarters v on v.cik = g.cik and v.concept = g.figure
                -- for the quarter the page ends
                where v.q_end = g.q_end and v.public_at >= g.public_at and (g.until is null or v.public_at < g.until)
                union all
                -- or for the next quarter, its year so far less the page's, where no report gives the quarter
                select v.*, v.val - g.now + g.was, null
                from stands g
                join quarters v on v.cik = g.cik and v.concept = g.figure
                left join given r on r.cik = v.cik and r.concept = v.concept and r.period_end = v.q_end
                where g.days between 1 and 299 and v.public_at >= g.public_at
                  and (g.until is null or v.public_at < g.until)
                  and date_diff('day', g.q_end, v.q_end) between 80 and 100
                  and (r.public_at is null or r.public_at > v.public_at)
                union all
                -- or the quarter's EPS, worked out over its average count from the page's year so far on
                select v.*, null, null
                from stands g
                join quarters v on v.cik = g.cik and v.q_end = g.q_end and v.public_at >= g.public_at
                     and v.concept = case g.figure when 'shares_basic_average' then 'eps_basic'
                                                   when 'shares_diluted_average' then 'eps_diluted' end
            ),
            came as (   -- each figure that came at a moment of a quarter: whether such a page moves the one known
                        -- just before it, and whether it is what that one comes to now: as moved, as it was where
                        -- nothing moved it, or as the later report that gives the page's period again gives it,
                        -- the page's figure read right
                select w.cik, w.concept, w.q_end, w.public_at, bool_or(m.cik is not null or a.cik is not null) as moves,
                       coalesce(bool_or(abs(w.val - m.now) <= 1e-9 * abs(w.val)
                                        or abs(w.val - m.scaled) <= 1e-9 * abs(w.val)), false)
                       or (bool_or(m.cik is not null) is not true
                           and coalesce(abs(w.val - w.val_before) <= 1e-9 * abs(w.val), false))
                       or coalesce(bool_and(abs(a.val - a.now) <= 1e-9 * abs(a.val)), false) as moved_to
                from quarters w
                left join moved m on m.cik = w.cik and m.concept = w.concept and m.q_end = w.q_end
                     and m.public_at = w.came_after
                left join again a on a.cik = w.cik and a.figure = w.concept and a.public_at = w.public_at
                     -- for the quarter the page ends, or the next, from its year so far
                     and (a.q_end = w.q_end
                          or (a.days between 1 and 299 and date_diff('day', a.q_end, w.q_end) between 80 and 100))
                group by w.cik, w.concept, w.q_end, w.public_at, w.val, w.val_before
            ),
            goes as (   -- each moment of a quarter that brought nothing else, where such a page moved something
                select cik, q_end, public_at from came group by all
                having bool_and(moved_to) and bool_or(moves)
            ),
            found as (
                -- each version that holds such a figure: the quarter's as known then
                select f.cik, f.quarter_end, f.public_at
                from clean.fundamentals f
                join moved m on m.cik = f.cik and m.q_end = f.quarter_end and m.public_at <= f.public_at
                     and (m.known_until is null or f.public_at < m.known_until)
                union
                -- and each that goes into the one before it, as it brings nothing that differs from that one now
                select cik, q_end, public_at from goes
                union
                -- and each from such a page on whose EPS is blank, which the count read again may work out
                select f.cik, f.quarter_end, f.public_at
                from clean.fundamentals f
                join stands g on g.cik = f.cik and g.q_end = f.quarter_end and g.public_at <= f.public_at
                     and g.now > 0
                where (g.figure = 'shares_basic_average' and f.eps_basic is null)
                   or (g.figure = 'shares_diluted_average' and f.eps_diluted is null)
            )
            select 1
            from found s
            where s.cik = fundamentals.cik and s.quarter_end = fundamentals.quarter_end
              and s.public_at = fundamentals.public_at
        )""",
        reads=(
            "clean.bad_figures",
            "clean.quarter_values",
            "clean.reported",
            "raw.sec_filings",
            "raw.sec_old_page_figures",
            "raw.sec_old_page_replaced",
        ),
    ),
    315: Problem(
        "A quarter blank though a name like the figure's gives it, at a company where that name agreed with its own "
        "figure: NiSource's net equipment for September 2011, filed only under a utility's name for it.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            with joint_moved as materialized ({joint_reports(_OUTSIDE)}),
            names(figure, taxonomy, tag) as (values {_LIKE}),
            figures as materialized (   -- each balance under a like name or the figure's own names, as the clean
                                        -- build reads the SEC's numbers, with when its filing went public
                select f.cik, coalesce(n.figure, c.concept) as figure, f.taxonomy, f.tag, n.tag is not null as alike,
                       c.stand_in, c.priority, f.accn, f.period_end, f.val, min(s.acceptance_datetime::timestamptz) as since
                from ({read_facts("joint_moved", f"({file_facts()})", _LIKE_FACTS, _OUTSIDE)}) f
                join raw.sec_filings s on s.accession_number = f.accn and s.acceptance_datetime is not null
                left join names n on n.taxonomy = f.taxonomy and n.tag = f.tag and f.unit = 'USD'
                left join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit
                                          and c.concept in {_LIKE_NUMBERS}
                where n.tag is not null or c.tag is not null
                group by all
            ),
            pairs as (   -- each like name's figure beside the company's own for its date, in its filing from then
                         -- and in any other from when both were public
                select s.cik, s.figure, s.taxonomy, s.tag, s.accn, s.period_end, s.val, m.priority, m.val as total,
                       case when m.accn = s.accn then s.since else greatest(s.since, m.since) end as known
                from figures s
                join figures m on m.cik = s.cik and m.figure = s.figure and m.period_end = s.period_end
                              and not m.alike and not m.stand_in
                where s.alike
            ),
            beside as (   -- each like figure at each such moment, against the own figure ranked first and newest then
                select m.cik, m.figure, m.taxonomy, m.tag, m.accn, m.period_end, m.val, m.known as moment,
                       first(p.total order by p.priority, p.known desc, p.total) as total
                from (select distinct cik, figure, taxonomy, tag, accn, period_end, val, known from pairs) m
                join pairs p on p.cik = m.cik and p.figure = m.figure and p.tag = m.tag and p.accn = m.accn
                            and p.period_end = m.period_end and p.val = m.val and p.known <= m.known
                group by all
            ),
            moves as (   -- how each changed its name's counts: a total above zero, and within 1% of it
                select cik, figure, taxonomy, tag, moment,
                       counts::integer - coalesce(lag(counts::integer) over r, 0) as beside,
                       agrees::integer - coalesce(lag(agrees::integer) over r, 0) as agreed
                from (select *, total > 0 as counts,
                             total > 0 and abs(val - total) <= {STAND_IN_TOLERANCE} * abs(total) as agrees
                      from beside)
                window r as (partition by cik, figure, taxonomy, tag, accn, period_end, val order by moment)
            ),
            trust as (   -- how often each like name agreed by each moment
                select cik, figure, taxonomy, tag, moment, sum(beside) over w as beside, sum(agreed) over w as agreed
                from (select cik, figure, taxonomy, tag, moment, sum(beside) as beside, sum(agreed) as agreed
                      from moves group by all)
                window w as (partition by cik, figure, taxonomy, tag order by moment)
            ),
            lines as (   -- each filing's date where two of a figure's stand-ins give different figures: two parts
                select cik, figure, accn, period_end
                from figures
                where alike or stand_in
                group by all
                having max(val) - min(val) > {STAND_IN_TOLERANCE} * max(abs(val))
            ),
            read as (   -- each like figure the clean build reads: above zero, in a report it reads, for a day by
                        -- then, alone in its filing, before another of the figure's names gave that day, and for a
                        -- day no old report's page gives
                select g.*
                from figures g
                join raw.sec_filings s on s.cik = g.cik and s.accession_number = g.accn
                where g.alike and g.val > 0 and s.form in {forms(amended=True)}
                  and g.period_end <= timezone('{ZONE}', s.acceptance_datetime::timestamptz)::date
                  and not exists (select 1 from lines l where l.cik = g.cik and l.figure = g.figure and l.accn = g.accn
                                    and l.period_end = g.period_end)
                  and not exists (select 1 from figures o join raw.sec_filings t on t.cik = o.cik
                                                                    and t.accession_number = o.accn
                                  where o.cik = g.cik and o.figure = g.figure and o.period_end = g.period_end
                                    and not o.alike and t.form in {forms(amended=True)}
                                    and o.period_end <= timezone('{ZONE}', t.acceptance_datetime::timestamptz)::date
                                    and t.acceptance_datetime::timestamptz <= s.acceptance_datetime::timestamptz)
                  and not exists (select 1 from ({paged_dates()}) p
                                  where p.cik = g.cik and p.concept = g.figure and p.period_end = g.period_end)
            )
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            -- the like name gives the quarter's last day, in a report public by the version, and the version holds
            -- no figure for it
            join read g on g.cik = f.cik and g.period_end = f.quarter_end and g.since <= f.public_at
            asof join trust t on t.cik = g.cik and t.figure = g.figure and t.taxonomy = g.taxonomy and t.tag = g.tag
                             and t.moment <= f.public_at
            -- by then the name had agreed with the company's own figure nearly always, and at least twice
            where ({_LIKE_FIGURE}) is null
              and t.agreed >= {STAND_IN_AGREEMENT} * t.beside and t.agreed >= {LIKE_AGREED})""",
        reads=(
            "clean.concepts",
            "clean.pool",
            "raw.sec_facts",
            "raw.sec_file_facts",
            "raw.sec_filings",
            "raw.sec_old_page_figures",
        ),
    ),
    323: Problem(
        "A quarter's basic or diluted EPS left blank while its report gives it from continuing operations, with no "
        "business sold, or under a partnership's other names per unit.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            with basis as ({eps_basis("raw.sec_facts", f"select accn from raw.sec_facts where tag in ({_EPS_NAMES})")}),
            sold as (   -- the periods each filing shows a business sold, closed or up for sale in
                select distinct cik, accn, period_end from raw.sec_facts
                where tag ilike '%DiscontinuedOperation%' and val <> 0
            ),
            read as (   -- each quarter's EPS under one of those names as the build reads them, and when first public:
                        -- for a date its report prints, where its net income over its count agrees (clean.eps_dated,
                        -- clean.eps_agrees), and from continuing operations only where it shows no business sold
                select f.cik, f.tag, f.period_end, min(s.acceptance_datetime::timestamptz) as public_at
                from raw.sec_facts f
                join raw.sec_filings s on s.cik = f.cik and s.accession_number = f.accn
                join basis b on b.cik = f.cik and b.accn = f.accn and b.period_start = f.period_start
                            and b.period_end = f.period_end
                where f.taxonomy = 'us-gaap' and f.unit = 'USD/shares' and f.tag in ({_EPS_NAMES})
                  and abs(date_diff('day', f.period_start, f.period_end) - {QUARTER_DAYS}) <= 20
                  and s.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
                  and {eps_dated("f.period_end", "s.report_date")} and {eps_agrees("b", "f")}
                  and not (f.tag in ({", ".join(sorted({f"'{n}'" for ns in CONTINUING.values() for n in ns}))})
                           and exists (select 1 from sold d where d.cik = f.cik and d.accn = f.accn
                                         and d.period_end = f.period_end))
                group by all
            )
            -- the quarter's own EPS under one of those names for a figure left blank, in a report public by the row's
            -- version
            select x.cik, x.quarter_end, x.version
            from clean.fundamentals x
            join read r on r.cik = x.cik and r.period_end = x.quarter_end and r.public_at <= x.public_at
            where (x.eps_basic is null
                   and r.tag in ({", ".join(f"'{n}'" for n in (*PER_UNIT_OTHER["eps_basic"], *CONTINUING["eps_basic"]))}))
               or (x.eps_diluted is null
                   and r.tag in ({", ".join(f"'{n}'" for n in (*PER_UNIT_OTHER["eps_diluted"], *CONTINUING["eps_diluted"]))}))
        )""",
        reads=("raw.sec_facts", "raw.sec_filings"),
    ),
    325: Problem(
        "A quarter with no total liabilities, though its own old report page, which the clean layer reads, prints the "
        "total: the test meant for worked-out totals dropped it with them, as Emmis's for August 2010.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join raw.sec_old_page_figures g on g.cik = f.cik
            join raw.sec_filings s on s.cik = g.cik and s.accession_number = g.accession_number
            -- the total the quarter's own page prints, not one worked out from its bottom line, for a balance sheet of
            -- the report's own date, of a page the clean layer reads, public by the row's version
            where f.total_liabilities is null
              and g.figure = 'total_liabilities' and g.days = 0 and g.how is distinct from 'worked out' and g.val > 0
              and abs(date_diff('day', g.period_end, s.report_date)) <= {OWN_REPORT_DAYS}
              and s.report_date = f.quarter_end and s.acceptance_datetime::timestamptz <= f.public_at
              and g.accession_number in (select accn from clean.reported))""",
        reads=("clean.reported", "raw.sec_filings", "raw.sec_old_page_figures"),
    ),
    329: Problem(
        "A 10-KT or 10-QT, the report a company files when it moves its year end, whose figures the SEC's tables hold, "
        "with no quarter of the company ending near its date: the clean layer read only 10-Ks and 10-Qs.",
        "raw.sec_filings",
        ("cik", "accession_number"),
        """form in ('10-KT', '10-QT')
            -- the SEC's tables hold its figures
            and accession_number in (select accn from raw.sec_facts)
            -- of a company in the pool
            and cik in (select cik from clean.pool where in_pool)
            -- and no quarter of the company ends within 10 days of its date
            and not exists (select 1 from clean.fundamentals f where f.cik = sec_filings.cik
                            and abs(date_diff('day', f.quarter_end, sec_filings.report_date)) <= 10)""",
        reads=("clean.fundamentals", "clean.pool", "raw.sec_facts"),
    ),
    335: Problem(
        "A quarter on the day the SEC's index gives an old report's page, the day it was filed, not on the period the "
        "page gives: Pool Corp's revenue for its quarter to 2007-09-30 sits on 2007-10-30.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            select f.cik, f.quarter_end, max(f.version)
            from clean.fundamentals f
            join raw.sec_filings s on s.cik = f.cik and s.report_date = f.quarter_end
            join (select cik, accession_number, max(period_end) as day from raw.sec_old_page_figures
                  where figure is not null group by all) g
              on g.cik = s.cik and g.accession_number = s.accession_number
            -- a quarter's newest version on the index date of a page the SEC's tables hold none of, the day it was
            -- filed, off the day the page's figures end
            where s.form in {forms()} and abs(date_diff('day', s.report_date, s.filing_date)) <= {NEAR_DAYS}
              and g.day <> s.report_date and s.accession_number not in (select accn from raw.sec_facts)
              -- and no page of the company gives a period that ends that day: then the quarter is that page's own,
              -- as a 10-K filed on the last day of the next quarter
              and not exists (select 1 from raw.sec_old_page_figures o
                              where o.cik = f.cik and o.period_end = f.quarter_end and o.figure is not null)
            group by all)""",
        reads=("raw.sec_filings", "raw.sec_old_page_figures", "raw.sec_facts"),
    ),
    292: Problem(
        "A quarter that does not add up with its year so far, because its figure is another line's. Either it is filed "
        "under a lesser name than its own report's year so far, as Bristol-Myers Squibb's depreciation and amortization "
        "for September 2024, 166 million from a note on property, where its nine months less its six give 2,592. Or it "
        "is a year so far less months before of another name, though one of their reports gives both under one: Ark "
        "Restaurants' depreciation and amortization for September 2014, a note's year less the cash flow statement's nine "
        "months.",
        "clean.quarter_values",
        ("cik", "concept", "q_end", "public_at"),
        f"""(cik, concept, q_end, public_at) in (
            with named as (   -- each flow a report gives, under each of the number's own names
                select f.cik, c.concept, c.priority, f.period_start as s, f.period_end as e,
                       round(date_diff('day', f.period_start, f.period_end) / {QUARTER_DAYS})::integer as nq, f.val,
                       f.accn, r.acceptance_datetime::timestamptz as public_at
                from raw.sec_facts f
                join clean.concepts c on c.taxonomy = f.taxonomy and c.tag = f.tag and c.unit = f.unit
                join raw.sec_filings r on r.cik = f.cik and r.accession_number = f.accn
                where c.concept in {_listed(ONE_NAME)} and not c.stand_in and r.form in {forms(amended=True)}
                  and abs(date_diff('day', f.period_start, f.period_end)
                          - round(date_diff('day', f.period_start, f.period_end) / {QUARTER_DAYS}) * {QUARTER_DAYS}) <= 20
            ),
            lesser as (   -- a quarter its report gives under a lesser name than its year so far
                select q.cik, q.concept, q.e, q.val, q.public_at, q.priority, y.s, y.val as so_far, y.nq, y.accn,
                       y.priority as better
                from named q
                join named y on y.cik = q.cik and y.concept = q.concept and y.accn = q.accn and y.e = q.e
                            and y.nq between 2 and 4 and y.priority < q.priority
                where q.nq = 1 and q.concept in {_listed(HELD_TO_YEAR_SO_FAR)}
                  -- not where both names give the year so far the same figure: one line, two names
                  and not exists (select 1 from named o where o.cik = y.cik and o.concept = y.concept
                                    and o.s = y.s and o.e = y.e and o.priority = q.priority
                                    and abs(o.val - y.val) <= {STAND_IN_TOLERANCE} * abs(y.val))
            ),
            filed as (   -- beside the months before under the better name, as known then
                select l.*, arg_max(p.val, p.public_at) as before
                from lesser l
                join named p on p.cik = l.cik and p.concept = l.concept and p.s = l.s and p.nq = l.nq - 1
                            and p.priority = l.better and p.public_at <= l.public_at
                group by all
            ),
            two_names as (   -- a year so far and the months before under two names, where a report of one gives it
                             -- under the other's name too
                select y.cik, y.concept, y.e, y.val - p.val as val, greatest(y.public_at, p.public_at) as public_at
                from named y
                join named p on p.cik = y.cik and p.concept = y.concept and p.s = y.s and p.nq = y.nq - 1
                            and p.priority <> y.priority
                where y.nq between 2 and 4
                  and exists (select 1 from named o
                              where o.cik = y.cik and o.concept = y.concept and o.s = y.s and o.val <> 0
                                and ((y.concept in {_listed(MONTHS_RENAMED)} and o.accn = p.accn and o.e = p.e
                                      and o.priority = y.priority
                                      -- under no lesser name than the months', or within 1% of them
                                      and (o.priority < p.priority
                                           or abs(o.val - p.val) <= {STAND_IN_TOLERANCE} * abs(p.val))
                                      and abs(o.val - p.val) >= greatest({_rounded_to("o.val")}, {_rounded_to("p.val")}))
                                     or (y.concept in {_listed(YEAR_RENAMED)} and o.accn = y.accn and o.e = y.e
                                         and o.priority = p.priority
                                         and (o.priority < y.priority
                                              or abs(o.val - y.val) <= {STAND_IN_TOLERANCE} * abs(y.val))
                                         and abs(o.val - y.val)
                                             >= greatest({_rounded_to("o.val")}, {_rounded_to("y.val")}))))
            )
            select v.cik, v.concept, v.q_end, v.public_at
            from clean.quarter_values v
            join filed f on f.cik = v.cik and f.concept = v.concept and f.e = v.q_end and f.public_at <= v.public_at
                        and f.val = v.val
            -- more than 1% from the year so far less the months before, which leave something of it
            where f.so_far > f.before
              and abs(v.val - (f.so_far - f.before))
                  > {STAND_IN_TOLERANCE} * greatest(abs(v.val), abs(f.so_far - f.before))
            union
            select v.cik, v.concept, v.q_end, v.public_at
            from clean.quarter_values v
            join two_names t on t.cik = v.cik and t.concept = v.concept and t.e = v.q_end
                            and t.public_at <= v.public_at and abs(t.val - v.val) < 0.5
            -- no report gives the quarter itself so, and no one name gives the two it comes from
            where not exists (select 1 from named q where q.cik = v.cik and q.concept = v.concept and q.e = v.q_end
                                and q.nq = 1 and q.val = v.val)
              and not exists (select 1 from named y
                              join named p on p.cik = y.cik and p.concept = y.concept and p.s = y.s
                                          and p.nq = y.nq - 1 and p.priority = y.priority
                              where y.cik = v.cik and y.concept = v.concept and y.e = v.q_end
                                and abs(y.val - p.val - v.val) < 0.5))""",
        reads=("clean.concepts", "raw.sec_facts", "raw.sec_filings"),
    ),
    77: Problem(
        "A quarter that other reports give the net income, revenue, pretax income or cash from operations of, with no "
        "row of its own between two the company has, because no 10-K or 10-Q is dated on it: Super Micro's 10-K of "
        "December 2019 gives all four quarters of its fiscal 2018, and none had a row.",
        "clean.quarter_values",
        ("cik", "concept", "q_end", "public_at"),
        f"""concept in ({_LATER}) and val is not null and (cik, q_end) in (
            with gaps as (   -- each two of a company's quarters in a row that end more than a quarter apart
                select cik, quarter_end as before,
                       lead(quarter_end) over (partition by cik order by quarter_end) as after
                from (select distinct cik, quarter_end from clean.fundamentals)
                qualify date_diff('day', before, after) > 1.5 * {QUARTER_DAYS}
            )
            select v.cik, v.q_end
            from gaps g
            join clean.quarter_values v on v.cik = g.cik and v.q_end > g.before and v.q_end < g.after
            where v.concept in ({_LATER}) and v.val is not null
              -- whole quarters from both: a period that ends the day a company was bought is no quarter
              and round(date_diff('day', g.before, v.q_end) / {QUARTER_DAYS}) >= 1
              and round(date_diff('day', v.q_end, g.after) / {QUARTER_DAYS}) >= 1
              and abs(date_diff('day', g.before, v.q_end)
                      - round(date_diff('day', g.before, v.q_end) / {QUARTER_DAYS}) * {QUARTER_DAYS}) <= {NEAR_DAYS}
              and abs(date_diff('day', v.q_end, g.after)
                      - round(date_diff('day', v.q_end, g.after) / {QUARTER_DAYS}) * {QUARTER_DAYS}) <= {NEAR_DAYS})""",
        reads=("clean.fundamentals",),
    ),
}

# What a ticket's later fix closes, where an earlier one's rows are kept already: its rows join them, each version once,
# and its words and its where join the ticket's in the list. The rows kept first stay as they were
LATER = {
    283: Problem(
        "And one whose balance sheet, from a page that names no unit the reader finds, is a thousand or a million times "
        "off the company's own before it and after it: lululemon's total assets of 155 billion dollars for February "
        "2008, printed 155,092,142.",
        "clean.fundamentals",
        ("cik", "quarter_end", "version"),
        f"""(cik, quarter_end, version) in (
            with sheets as (   -- each page whose balance sheet the clean layer reads in another unit than the reader
                select distinct p.cik, p.accn, p.period_end
                from ({page_facts()}) p
                join (values {page_names()}) n(figure, taxonomy, tag, unit)
                     on n.taxonomy = p.taxonomy and n.tag = p.tag and n.unit = p.unit
                join {PAGE_FIGURES} g on g.cik = p.cik and g.accession_number = p.accn and g.figure = n.figure
                where g.days = 0 and p.period_start is null and g.val <> p.val
            )
            -- each version of the quarter that holds a figure of that balance sheet as the reader read it
            select f.cik, f.quarter_end, f.version
            from clean.fundamentals f
            join sheets s on s.cik = f.cik and abs(date_diff('day', s.period_end, f.quarter_end)) <= {OWN_REPORT_DAYS}
            join {PAGE_FIGURES} g on g.cik = s.cik and g.accession_number = s.accn and g.days = 0 and g.val <> 0
            where {" or ".join(f"(g.figure = '{c}' and f.{c} = g.val)" for c in PAGE_BALANCES)})""",
        reads=(
            "raw.sec_companies",
            "raw.sec_facts",
            "raw.sec_file_facts",
            "raw.sec_filings",
            "raw.sec_old_page_figures",
        ),
    ),
}


def save(con: duckdb.DuckDBPyConnection) -> list[int]:
    """Keep the rows of each problem not listed yet, as they are now, and list it. Returns the tickets it kept.
    A listed ticket's later problem (LATER) adds its rows once.
    A table a fix kept its rows in before the rows shared one moves in first, unchanged, and goes."""
    con.execute(f"create schema if not exists {SCHEMA}")
    con.execute(f"""
        create table if not exists {KEPT} (
            ticket integer primary key, about varchar, table_name varchar, key_columns varchar[], where_sql varchar,
            reads varchar[], rows_kept bigint)""")
    con.execute(f"create table if not exists {BEFORE} (ticket integer)")
    held = [
        f"{schema}.{name}"
        for schema, name in con.execute(
            "select schema_name, table_name from duckdb_tables() where database_name = current_database()"
        ).fetchall()
    ]
    found = [problem.table for problem in PROBLEMS.values()]
    for name in sorted(dict.fromkeys(found), key=lambda name: -found.count(name)):  # the most used table's first
        if name in held:
            _fit(con, name)  # every problem's columns, so each copy's table has the same ones, keys included
    olds = [
        (int(m[1]), name)
        for name in held
        if name.startswith(f"{SCHEMA}.") and (m := OLD.fullmatch(name[len(SCHEMA) + 1 :]))
    ]
    for ticket, old in sorted(olds):
        if ticket not in PROBLEMS or ticket in _kept(con):
            print(f"{old}: left as it is, as #{ticket} has no problem here or is listed already", flush=True)
            continue
        n = _keep(
            con,
            ticket,
            f"-- rule: Moves in the rows a fix kept in a table of its own, unchanged\nselect * from {old}",
            old,
        )
        print(f"{old}: its {n:,} rows moved into {BEFORE} as #{ticket}'s, unchanged", flush=True)
    kept, saved = _kept(con), []
    for ticket, problem in PROBLEMS.items():
        if ticket in kept:
            continue  # the problem as it was: a later run must never replace it
        n = _keep(
            con,
            ticket,
            f"""select * from {problem.table}
            -- rule: Keeps the rows that show ticket #{ticket}'s problem, as they were before its fix
            where {problem.where}""",
        )
        print(f"{BEFORE}  {n:,} rows: #{ticket}'s problem as it is before its fix", flush=True)
        saved.append(ticket)
    for ticket, problem in LATER.items():
        listed = con.execute(f"select about, where_sql from {KEPT} where ticket = ?", [ticket]).fetchone()
        # Joined already when the list holds its words, or its where: the where is built from the clean layer's own
        # code, so it reads otherwise after any change there, and its words must then say it is in
        if listed is None or problem.about in listed[0] or problem.where in listed[1]:
            continue  # nothing to join, or joined already: a later run must never add to it
        n = _keep_later(con, ticket)
        print(f"{BEFORE}  {n:,} rows joined #{ticket}'s: what its later fix closes, as it is before it", flush=True)
        if ticket not in saved:
            saved.append(ticket)
    return saved


def _kept(con: duckdb.DuckDBPyConnection) -> set[int]:
    return {ticket for (ticket,) in con.execute(f"select ticket from {KEPT}").fetchall()}


def _columns(con: duckdb.DuckDBPyConnection, name: str) -> dict[str, str]:
    schema, table = name.split(".")
    return dict(
        con.execute(
            "select column_name, data_type from duckdb_columns() where database_name = current_database() "
            "and schema_name = ? and table_name = ? order by column_index",
            [schema, table],
        ).fetchall()
    )


def _fit(con: duckdb.DuckDBPyConnection, name: str) -> None:
    """Give the kept rows' table each column of that table it lacks, of the same type."""
    have = _columns(con, BEFORE)
    for column, kind in _columns(con, name).items():
        if column not in have:
            con.execute(f'alter table {BEFORE} add column "{column}" {kind}')


def _keep(con: duckdb.DuckDBPyConnection, ticket: int, rows: str, old: str | None = None) -> int:
    """All at once or not at all: the rows into the kept rows' table marked with the ticket, the problem into the list,
    and the old table gone when they moved from one, once it is sure every row arrived."""
    problem = PROBLEMS[ticket]
    con.execute("begin")
    try:
        _fit(con, old or problem.table)
        con.execute(f"insert into {BEFORE} by name\nselect {ticket} as ticket, *\nfrom (\n{rows}\n)")
        n = con.execute(f"select count(*) from {BEFORE} where ticket = ?", [ticket]).fetchone()[0]
        if old and n != con.execute(f"select count(*) from {old}").fetchone()[0]:
            raise RuntimeError(f"{old}: not every row arrived in {BEFORE}")
        con.execute(
            f"insert into {KEPT}\n-- rule: Lists each problem once, with how many rows had it before its fix\nvalues (?, ?, ?, ?, ?, ?, ?)",
            [ticket, problem.about, problem.table, list(problem.key), problem.where, list(problem.reads), n],
        )
        if old:
            con.execute(f"drop table {old}")
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise
    return n


def _keep_later(con: duckdb.DuckDBPyConnection, ticket: int) -> int:
    """All at once or not at all: a listed ticket's later rows into the kept rows' table beside its first, but none it
    kept already, and its words, its where and its count in the list. Returns how many rows it added."""
    problem = LATER[ticket]
    same = " and ".join(f"b.{column} is not distinct from {problem.table}.{column}" for column in problem.key)
    count = f"select count(*) from {BEFORE} where ticket = ?"
    con.execute("begin")
    try:
        _fit(con, problem.table)
        had = con.execute(count, [ticket]).fetchone()[0]
        con.execute(f"""insert into {BEFORE} by name
            select {ticket} as ticket, *
            from {problem.table}
            -- rule: Keeps the rows that show what ticket #{ticket}'s later fix closes, as they were before it
            where ({problem.where})
              -- rule: Adds no row its first fix kept
              and not exists (select 1 from {BEFORE} b where b.ticket = {ticket} and {same})""")
        n = con.execute(count, [ticket]).fetchone()[0]
        about, where, reads = _whole(ticket)
        con.execute(
            f"update {KEPT}\n-- rule: Lists a ticket's later problem with its first, and every row kept for both\n"
            "set about = ?, where_sql = ?, reads = ?, rows_kept = ? where ticket = ?",
            [about, where, reads, n, ticket],
        )
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise
    return n - had


def _whole(ticket: int) -> tuple[str, str, list[str]]:
    """A ticket's problem in words, its where and the tables that reads, with its later one's (LATER) if it has one."""
    first, later = PROBLEMS[ticket], LATER.get(ticket)
    if later is None:
        return first.about, first.where, list(first.reads)
    reads = sorted({*first.reads, *later.reads})
    return f"{first.about} {later.about}", f"({first.where}) or ({later.where})", reads


def report(con: duckdb.DuckDBPyConnection, ticket: int) -> str | None:
    """The ticket's before and after, in Markdown for a comment on it: how many rows had the problem before its fix and
    how many have it now, and the queries that show both. None while its problem is not listed."""
    problem = PROBLEMS[ticket]
    about, where, _ = _whole(ticket)
    try:
        if not con.execute(f"select count(*) from {KEPT} where ticket = ?", [ticket]).fetchone()[0]:
            return None
    except duckdb.CatalogException:
        return None
    before = con.execute(f"select count(*) from {BEFORE} where ticket = ?", [ticket]).fetchone()[0]
    now = con.execute(f"select count(*) from {problem.table} where {where}").fetchone()[0]
    same = " and ".join(f"b.{column} is not distinct from n.{column}" for column in problem.key)  # a balance: no start
    return f"""## Before and after

**The problem:** {about}

Before the fix went live, {before:,} rows of `{problem.table}` had it. They are kept in the warehouse in `{BEFORE}`, \
marked with ticket {ticket}, never changed. Now {now:,} rows have it. Each query below runs on the copy, in DBeaver too.

The problem before the fix:
```sql
select * from {BEFORE} where ticket = {ticket};
```

The same rows after the fix:
```sql
select n.*
from {problem.table} n
where exists (select 1 from {BEFORE} b where b.ticket = {ticket} and {same});
```

The problem now. Once the fix holds it reads no rows:
```sql
select * from {problem.table} where {where};
```
"""
