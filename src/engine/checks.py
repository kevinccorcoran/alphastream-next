"""The checks: figures in the filings that cannot be right, found before the quarters are built. Each bad figure gets
one row in clean.bad_figures, with its kind and what the clean layer does with it (fix): the figure is turned back,
left out or emptied. So every table and view built from clean.reported does without it. A bad figure never drops the
company.

Each check uses only what was public when the figure went public: its own filing, and what the company filed before
it. A figure first filed wrong was used until a later one replaced it, as it was then, unless its own filing shows it.
  - wrong sign, shown by its own report: a cash flow statement adds up. Cash from operations, investing and financing,
    the effect of exchange rates and the cash of businesses sold come to the change in cash. PVH's report for the nine
    months to October 2021 gave its cash from operations as -583.2 million, and its other lines add up only with 583.2
    million. Such a figure is turned back. So is Nuvation Bio's first figure for the first quarter of 2021, 14.7
    million where its report's lines add up to -14.7 million, as the next year's report gave it. And Edgewell's for
    2023, which its annual report for 2025 gave as -216.1 million after 216.1 million. Of every hundred figures
    tested on staging, ninety-nine add up as filed
  - wrong sign, shown by its printed report: a net income figure filed with both signs is read on each report's page
    as people read it (src/engine/pages.py), in brackets, under a line named for a loss, or in words. Bionano
    Genomics' annual report for 2018 tagged its first quarter's net income as 3,847,362 above zero, and printed it
    under "Net Loss". Such a figure is turned back. On 20 flips read by hand, the page settled all 20. Where two
    pages print the same figure to the dollar, each with its own sign, one of them is wrong and nothing shows which:
    the figure is emptied, as before. Only a figure another report gave with the other sign is read this way alone. A
    page read for a figure no report ever turned was wrong about one time in ten on 2026-12-01: Avaya's annual report
    for 2020 prints 2,977 under "Net loss" for a period that earned it, and Kopin's for 2014 prints a profit of 21,634
    without brackets on a line named "Net loss". So such a figure is turned back only when the company's other
    figures, public by then, work it out at its size with the page's sign: a quarter as the year so far less the
    months before it, a longer period as the months a quarter shorter plus its last quarter. Every way must agree.
    Eco-Stim's fourth quarters and Coupa's quarterly table filed losses as profits that no report ever turned. And
    every place a page prints the figure must give the same sign
  - wrong sign, filed again: a figure filed again with its sign turned, when the later copy's own report does not show
    its sign. Where the earlier copy's report bears the earlier copy out, the later one is left out: Spirit
    AeroSystems' annual report for 2022 gave -394.6 million, which its lines add up to, and a quarterly report of 2024
    gave that year as 394.6 million with no lines to test it by. A later copy its own report bears out is the
    correction, never bad, as Heidrick & Struggles' -165.6 million for the first quarter of 2020 was a year after its
    165.6 million. Where no report shows either copy, the figure cannot be known: it is emptied from then on, and so
    is each quarter worked out from it. The first copy is no safer a guess. Of the cash flow figures filed both ways
    that a report settles, the first copy was the wrong one in four of ten. A single quarter is worked out from the
    year so far instead: Interpublic's report for 2016 gave its fourth quarter's net income as -336.9 million and the
    next year's as 336.9 million, and the year less nine months gives 317.6 million. Net income has no lines that
    show its sign, since the lines around it are too often filed with the wrong sign themselves, so a turned figure
    whose printed pages do not show it either is emptied: Centrus Energy's annual report for 2012 gave a loss of
    1,200.6 million, and a quarterly report of 2013 gave that year as 1,200 million above zero
  - wrong sign, a rounded copy: a figure that rounds an earlier one to two digits with its sign turned, when its own
    report does not show its sign. It comes from a report's notes, where cash used or a loss is written as a number
    above zero. Energy Focus's annual report gave its cash from operations for 2023 as -2,439,000 dollars, and its
    next quarterly report gave that year as 2,400,000 above zero. The exact figure stands, and no later copy is held
    against the rounded one. In each of the 33 cases a later exact copy settled on 2026-11-25, the exact figure was
    the right one. A net income copy is read on its printed page first, which settled every one on 2026-12-22
  - wrong scale, filed again: a figure filed again a thousand times smaller, a figure in thousands read as dollars.
    Magnachip's reports for 2026 gave its cash from operations for the first quarter of 2025 as a thousandth of the 4.7
    million it first filed. The figure as first filed stands. A figure filed again a thousand times larger is the
    correction, as Harley-Davidson's was: far more reports give a figure a thousand times too small than too big. The
    size each number had in the company's later years bears this rule out for nine pairs in ten on staging. The
    company's usual size and its total assets were both tried as the judge instead, and both did worse
  - wrong scale, too big: a figure above ten times the total assets its own filing gives, and above a billion dollars.
    L & L Energy's amended annual report gave its cash from operations as 30 trillion dollars. A report that is a
    thousand times too big throughout gives its assets too big as well, as Dyadic's for the first quarter of 2022
    did: total assets of 18.5 billion dollars after 21 million the quarter before, and cash from operations of -2,850
    million. So a figure from a report whose assets are about a thousand times those of the company's report before
    is held against the assets of the report before. A figure found too big is no yardstick for the copies that come
    after it: Dyadic's next report gave -2.85 million, which stands
  - wrong dates: a quarter's figure that is the year so far, as Spirit AeroSystems filed its second and third quarters
    of 2016. The quarter is worked out from the year so far instead. And a half year or nine months' net income the
    size of its whole year's, with the year public before it, when the figure's own months show another: Spirit's
    reports of May and August 2025 gave 2024's whole loss of 2,139.8 million as a profit of that size for its six and
    nine months, whose quarters add up to losses of 1,032.0 and 1,508.9 million, so its fourth quarter read twice the
    year's loss. An earlier version stands. A figure its own quarters add up to stands, whatever its year: SunEdison's
    restated half year of 2012, and Primo Water's of 2014, a loss of 10.0 million beside a year's profit of 10.0. With
    a quarter not filed, the figure for those months just before it is the test. With nothing to test it by it
    stands, as the 45 dollars Graf Global lost in 2023, all in its first half. Graded on all 57 such figures in
    production's numbers on 2026-12-02: 42 left out, each at least 7% from its quarters, and 15 stand
  - zero over a figure: a zero filed over a figure that was not zero. Dentsply Sirona's amended annual report for 2021
    gave its first quarter's cash from operations as zero, after 49 million. The figure stands
Before these checks run, each money figure's scale is judged on its own (src/engine/scale.py): one a thousand or a
million times off is put right by the exact step, and kept here as off scale. The scale checks above then see only
what that left.
A version that gives the figure as first filed again is never bad: Edgewell's report for 2026 turned 2024's back.

Cash from operations and net income take every check. Revenue takes only the scale checks, graded on every case in
production's figures on 2026-11-30:
  - its signs are settled in the clean layer, against the report's costs
  - a zero filed over revenue stands. Most are real: a business sold, or a reverse merger that replaced the company's
    history. bluebird bio's revenue for 2020, 250.7 million, became zero when its oncology business left in 2021. Of
    the zeros that could be judged, about 6 were errors and about 177 real
  - its quarter filed as the year so far is not checked yet
  - a copy filed again a thousand times smaller is left out, as Plexus's quarters of 2024, about a billion dollars
    each, were filed again in 2025 as a thousandth. Unless the smaller copy's own report shows a business sold for
    that period: RiskOn's revenue fell from 19.1 million to 17 thousand when its businesses went to discontinued
    operations. Or unless the earlier copy came from a report a thousand times too big throughout, its assets a
    thousand times those of the company's report before it or after it: Dyadic's first quarter of 2022 at 648 million,
    filed again a year on as the true 0.65 million
  - revenue above ten times the company's assets is real for sellers at thin margins: Murphy USA's is about ten times,
    A-Mark's twenty-five. So revenue is too big only when it is also a hundred times the company's own revenue a
    quarter in the year before, as known then: MKS's 554 billion dollars for the first quarter of 2018"""

import duckdb
import pyarrow as pa

from engine import pages

CHECKED = ("operating_cash_flow", "net_income", "revenue")  # the numbers checked so far
# The numbers checked for their scale only: no sign, zero or year so far checks. Revenue's signs are settled in the
# clean layer, against the report's costs, and a zero filed over revenue is most often a real restatement
SCALE_ONLY = ("revenue",)
# Two figures this close in size but opposite in sign are one figure with its sign turned
FLIPPED = 0.005
# A cash flow statement adds up when its other lines give cash from operations within this share of the figure
ADDS_UP = 0.005
# A figure filed again this many times smaller than an earlier one is in thousands, read as dollars
THOUSANDTH = (900, 1100)
# A cash flow or profit above this many times the total assets its own filing gives, and above this many dollars
ABOVE_ASSETS = 10
TOO_BIG = 1e9
# Revenue above ten times assets is real for a seller of fuel, groceries or gold at thin margins: Murphy USA's is about
# ten times its assets, A-Mark's twenty-five. So revenue is too big only when it is also this many times the company's
# own revenue a quarter in the year before, as known then. A company with no such year is not judged
OWN_PAST = 100
OWN_PAST_DAYS = 400
# A report whose total assets are this many times those of the company's report before is a thousand times too big
THOUSANDFOLD_REPORT = (300, 3000)
# The other lines of a cash flow statement by the SEC's names, a filing's first of each: the total, else the part
# from the businesses it keeps
INVESTING = (
    "NetCashProvidedByUsedInInvestingActivities",
    "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations",
)
FINANCING = (
    "NetCashProvidedByUsedInFinancingActivities",
    "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
)
RATES = (
    "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations",
    "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "EffectOfExchangeRateOnCashAndCashEquivalents",
    "EffectOfExchangeRateOnCash",
    "EffectOfExchangeRateOnCashAndCashEquivalentsContinuingOperations",
    "EffectOfExchangeRateOnCashContinuingOperations",
)
# The cash of businesses sold, closed or up for sale: one line for all of it, or one per kind of activity
SOLD = ("NetCashProvidedByUsedInDiscontinuedOperations",)
SOLD_OPERATING = (
    "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations",
    "CashProvidedByUsedInDiscontinuedOperationsOperatingActivities",
)
SOLD_INVESTING = (
    "CashProvidedByUsedInInvestingActivitiesDiscontinuedOperations",
    "CashProvidedByUsedInDiscontinuedOperationsInvestingActivities",
)
SOLD_FINANCING = (
    "CashProvidedByUsedInFinancingActivitiesDiscontinuedOperations",
    "CashProvidedByUsedInDiscontinuedOperationsFinancingActivities",
)
# The change in cash the lines add up to: after the effect of exchange rates, or before it
CHANGE = (
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
    "CashAndCashEquivalentsPeriodIncreaseDecrease",
    "CashPeriodIncreaseDecrease",
)
CHANGE_BEFORE_RATES = (
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
    "CashAndCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
    "CashPeriodIncreaseDecreaseExcludingExchangeRateEffect",
)
# The cash a filing gives at a date. The cash at a period's end less the cash at its start is the change in cash too
CASH = (
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "CashAndCashEquivalentsAtCarryingValue",
    "Cash",
)
# A net income figure no report turned whose page prints it with the other sign, and when it went public
DOUBTED = pa.schema(
    [
        ("cik", pa.int32()),
        ("accn", pa.string()),
        ("period_start", pa.date32()),
        ("period_end", pa.date32()),
        ("val", pa.float64()),
        ("nq", pa.int32()),
        ("public_at", pa.timestamp("us", tz="UTC")),
        ("sign", pa.int32()),
    ]
)
# What the clean layer does with a bad figure
TURNED_BACK = "turned back"  # its sign is turned back
LEFT_OUT = "left out"  # it is not read: an earlier version stands, or the quarter is worked out from the year so far
EMPTIED = "emptied"  # it cannot be known: the figure is empty from then on
PUT_RIGHT = "put right"  # it is read at the scale the company's own figures show
# The kinds an old report's printed page shows misread, found before the page fills anything (clean._page_misreads)
EPS_AS_INCOME = "page EPS as net income"
COUNT_OFF = "page count off its EPS"
OFF_SCALE = "off scale"  # found before the other checks run (src/engine/scale.py)
# Each kind of bad figure and what the clean layer does with it, in the order a figure takes them when several apply
KINDS = {
    OFF_SCALE: "A money figure a thousand or a million times off: a table printed in thousands or millions, read as "
    "dollars. An earlier filing's figure for the same period, the filing's other figures or its EPS show the exact "
    "step. Put right by it.",
    "wrong scale": "Filed again a thousand times smaller, or above ten times the company's assets and a billion "
    "dollars, and for revenue a hundred times the company's own the year before. An earlier version stands.",
    "wrong sign": "Its own report's cash totals add up only with the sign turned, or its printed page shows the other "
    "sign: turned back. Or filed again with its sign turned: left out when the first copy's report bears it out or "
    "when it only rounds the first copy, else emptied, and a quarter is worked out from the year so far.",
    "zero over a figure": "A zero filed over a figure that was not zero. The figure stands.",
    "wrong dates": "A quarter's figure that is the year so far: the quarter is worked out from the year so far. Or "
    "a half year or nine months' net income the size of the whole year's that its own quarters do not add up to: an "
    "earlier version stands.",
    EPS_AS_INCOME: "A net income an old report's printed page gives that is the page's EPS times its scale: the "
    "reader took the EPS line for it. Left out: the page fills nothing with it.",
    COUNT_OFF: "A share count an old report's printed page gives a thousand times off, either way, the page's own net "
    "income over its EPS: the reader took a count in thousands for shares, or shares for thousands. Left out: the "
    "page fills nothing with it.",
}


def _listed(values) -> str:
    """Values as SQL reads a list."""
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def _first(names) -> str:
    """The first of these names a filing gives a period's figure under, as SQL."""
    return "coalesce(" + ", ".join(f"max(val) filter (where tag = '{name}')" for name in names) + ")"


def _two_digits(figure: str) -> str:
    """A figure's size rounded to two digits, as SQL: 1,027,000 gives 1,000,000. A zero gives none."""
    return f"round(abs({figure}), 1 - cast(floor(log10(nullif(abs({figure}), 0))) as integer))"


def _own_report(con: duckdb.DuckDBPyConnection, source: str, facts: str = "raw.sec_facts") -> None:
    """The temp table own_report: for each cash from operations figure, whether its own filing's cash flow statement
    adds up with it as filed (adds_up) and with its sign turned (adds_up_turned). facts: where the SEC's figures are
    read, the clean layer's view of them in a build."""
    lines = (
        *INVESTING,
        *FINANCING,
        *RATES,
        *SOLD,
        *SOLD_OPERATING,
        *SOLD_INVESTING,
        *SOLD_FINANCING,
        *CHANGE,
        *CHANGE_BEFORE_RATES,
    )
    con.execute(f"""
        create or replace temp table own_report as
        with figures as (
            select distinct cik, accn, period_start, period_end, val
            from {source}
            where concept = 'operating_cash_flow' and period_start is not null and val <> 0
        ),
        lines as (   -- the other lines of each filing's cash flow statement, for each period it gives
            select cik, accn, period_start, period_end,
                   {_first(INVESTING)} as investing, {_first(FINANCING)} as financing, {_first(RATES)} as rates,
                   {_first(SOLD)} as sold, {_first(SOLD_OPERATING)} as sold_operating,
                   {_first(SOLD_INVESTING)} as sold_investing, {_first(SOLD_FINANCING)} as sold_financing,
                   {_first(CHANGE)} as change, {_first(CHANGE_BEFORE_RATES)} as change_before_rates
            from {facts}
            where taxonomy = 'us-gaap' and unit = 'USD' and period_start is not null and tag in {_listed(lines)}
            group by all
        ),
        cash as (   -- the cash each filing gives at each date, under each name
            select cik, accn, period_end as at, tag, max(val) as val
            from {facts}
            where taxonomy = 'us-gaap' and unit = 'USD' and period_start is null and tag in {_listed(CASH)}
            group by all
        ),
        changes as (   -- each change in cash a filing gives for a period, and whether exchange rates are in it
            select cik, accn, period_start, period_end, change, true as after_rates from lines where change is not null
            union all
            select cik, accn, period_start, period_end, change_before_rates, false from lines
            where change_before_rates is not null
            union all
            -- rule: Takes the cash at a period's end less the cash at its start as its change in cash too
            select f.cik, f.accn, f.period_start, f.period_end, e.val - s.val, true
            from figures f
            join cash e on e.cik = f.cik and e.accn = f.accn and e.at = f.period_end
            join cash s on s.cik = f.cik and s.accn = f.accn and s.tag = e.tag and s.at = f.period_start - 1
        ),
        must_be as (
            -- rule: Works out what cash from operations must be for the filing's own statement to add up
            select f.cik, f.accn, f.period_start, f.period_end, f.val,
                   c.change - coalesce(l.investing, 0) - coalesce(l.financing, 0)
                   - case when c.after_rates then coalesce(l.rates, 0) else 0 end
                   -- with the cash of businesses sold left out, on one line, or on a line per kind of activity
                   - unnest([0, coalesce(l.sold, 0),
                             coalesce(l.sold_investing, 0) + coalesce(l.sold_financing, 0),
                             coalesce(l.sold_operating, 0) + coalesce(l.sold_investing, 0)
                             + coalesce(l.sold_financing, 0)]) as needed
            from figures f
            join changes c using (cik, accn, period_start, period_end)
            left join lines l using (cik, accn, period_start, period_end)
        )
        select cik, accn, period_start, period_end,
               bool_or(abs(needed - val) <= {ADDS_UP} * abs(val)) as adds_up,
               bool_or(abs(needed + val) <= {ADDS_UP} * abs(val)) as adds_up_turned
        from must_be
        group by all""")


def _printed(con: duckdb.DuckDBPyConnection, source: str) -> None:
    """The temp table printed: for each net income figure whose report page was read, the sign the page prints it with
    (1 or -1). A page that does not show it gives no row. For a figure no report turned, the page is wrong about one
    time in ten, so it gives a row only when the company's other figures, public by then, work the figure out at its
    size with the page's sign."""
    con.execute(
        "create or replace temp table printed (cik integer, accn varchar, period_start date, period_end date, sign integer)"
    )
    if not con.execute(
        "select count(*) from duckdb_tables() where schema_name = 'raw' and table_name = 'sec_page_lines'"
    ).fetchone()[0]:
        return
    lines: dict[str, list[dict]] = {}
    for accn, kind, text, tag, start, end, segment, sign, scale, before, after, row in con.execute(f"""
            select accession_number, kind, text, tag, period_start::varchar, period_end::varchar, segment, sign, scale,
                   before, after, row
            from raw.sec_page_lines
            where line > 0 and accession_number in (select accn from {source} where concept = 'net_income')
            order by accession_number, line""").fetchall():
        lines.setdefault(accn, []).append(
            dict(
                kind=kind,
                text=text,
                tag=tag,
                period_start=start,
                period_end=end,
                segment=segment,
                sign=sign,
                scale=scale,
                before=before,
                after=after,
                row=row,
            )
        )
    found, doubted = [], []
    for cik, accn, start, end, val, nq, public_at, flipped in con.execute(f"""
            select distinct r.cik, r.accn, r.period_start, r.period_end, r.val, r.nq, r.public_at,
                   -- another report gave the figure with the other sign, at about its size
                   exists (select 1 from {source} x
                           where x.concept = 'net_income' and x.cik = r.cik and x.accn <> r.accn
                             and x.period_start = r.period_start and x.period_end = r.period_end
                             and sign(x.val) = -sign(r.val)
                             and abs(x.val + r.val) <= {pages.TURNED} * greatest(abs(x.val), abs(r.val))) as flipped
            from {source} r
            -- rule: Reads the page for each net income figure of a report whose page we keep
            where r.concept = 'net_income' and r.period_start is not null and r.val <> 0
              and r.accn in (select accession_number from raw.sec_page_lines)""").fetchall():
        if accn in lines:
            sign = pages.printed_sign(lines[accn], val, str(start), str(end))
            if sign and flipped:
                found.append((cik, accn, start, end, sign))
            elif sign and sign != (1 if val > 0 else -1):
                doubted.append((cik, accn, start, end, val, nq, public_at, sign))
    schema = pa.schema(
        [
            ("cik", pa.int32()),
            ("accn", pa.string()),
            ("period_start", pa.date32()),
            ("period_end", pa.date32()),
            ("sign", pa.int32()),
        ]
    )
    con.register(
        "signs", pa.Table.from_pylist([dict(zip(schema.names, row, strict=True)) for row in found], schema=schema)
    )
    con.register(
        "doubted",
        pa.Table.from_pylist([dict(zip(DOUBTED.names, row, strict=True)) for row in doubted], schema=DOUBTED),
    )
    con.execute(f"""
        insert into printed
        with nets as (
            select cik, period_start, period_end, nq, val, public_at
            from {source}
            where concept = 'net_income' and period_start is not null
        ),
        known as (   -- each nearby period's figure as known when the doubted one went public, the doubted one left out
            select d.cik, d.accn, d.period_start as d_start, d.period_end as d_end, d.nq as d_nq, d.val as d_val,
                   n.period_start, n.period_end, n.nq, arg_max(n.val, n.public_at) as val
            from doubted d
            -- rule: Works a doubted figure out only from figures public when it went public
            join nets n on n.cik = d.cik and n.public_at <= d.public_at
                       and n.period_end between d.period_start - 400 and d.period_end
                       and not (n.period_start = d.period_start and n.period_end = d.period_end)
            group by all
        ),
        worked as (
            -- rule: Works out a quarter as the year so far less the months before it
            select y.cik, y.accn, y.d_start, y.d_end, y.d_val, y.val - p.val as worked
            from known y
            join known p on p.cik = y.cik and p.accn = y.accn and p.d_start = y.d_start and p.d_end = y.d_end
                        and p.period_start = y.period_start and p.period_end = y.d_start - 1 and p.nq = y.nq - 1
            where y.d_nq = 1 and y.period_end = y.d_end and y.nq >= 2
            union all
            -- rule: Works out a longer period as the months a quarter shorter plus its last quarter
            select p.cik, p.accn, p.d_start, p.d_end, p.d_val, p.val + q.val
            from known p
            join known q on q.cik = p.cik and q.accn = p.accn and q.d_start = p.d_start and q.d_end = p.d_end
                        and q.nq = 1 and q.period_end = q.d_end and q.period_start = p.period_end + 1
            where p.d_nq >= 2 and p.period_start = p.d_start and p.nq = p.d_nq - 1
        ),
        agreed as (
            select cik, accn, d_start, d_end
            from worked
            group by all
            -- rule: Turns a figure no report turned when every way of working it out gives it turned
            having bool_and(abs(worked + d_val) <= {pages.TURNED} * abs(d_val))
        )
        select s.cik, s.accn, s.period_start, s.period_end, s.sign from signs s
        -- rule: Reads a net income figure's sign from its report's page, as kept word for word
        where s.accn in (select accession_number from raw.sec_page_lines)
        union all
        -- rule: Reads it for a figure no report turned only when it is worked out so
        select d.cik, d.accn, d.period_start, d.period_end, d.sign
        from doubted d
        join agreed a on a.cik = d.cik and a.accn = d.accn and a.d_start = d.period_start and a.d_end = d.period_end""")
    con.unregister("signs")
    con.unregister("doubted")


def find(
    con: duckdb.DuckDBPyConnection,
    source: str = "reported_all",
    facts: str = "raw.sec_facts",
    into: str = "table clean.bad_figures",
    judged: str | None = None,
) -> None:
    """Write clean.bad_figures: one row per bad figure in source, every reported number one row per change, with the
    kind that found it, what the clean layer does with it and the figure it was tested against. Prints how many each
    kind found. into: the table written, as SQL creates it, such as a temp table for the old report pages read alone.
    judged: the figures whose scale was judged before (scale.put_right), none by default."""
    low, high = THOUSANDTH
    least, most = THOUSANDFOLD_REPORT
    right = (
        ""
        if judged is None
        else f"""
              -- rule: Nor one a thousandth of an earlier one that was a thousand times too big itself
              and not (abs(before / nullif(val, 0)) between {low} and {high}
                       and exists (select 1 from {judged} s
                                    where s.verdict = 'right' and s.cik = again.cik and s.concept = again.concept
                                      and s.accn = again.accn and s.period_start is not distinct from again.period_start
                                      and s.period_end = again.period_end))"""
    )
    order = "[" + ", ".join(f"'{kind}'" for kind in KINDS) + "]"
    fixes = f"['{LEFT_OUT}', '{TURNED_BACK}', '{EMPTIED}']"
    _own_report(con, source, facts)
    _printed(con, source)
    con.execute(f"""
        create or replace {into} as
        with checked as (
            -- rule: Checks cash from operations, net income and revenue, each version as it went public
            select r.cik, r.concept, r.period_start, r.period_end, r.nq, r.accn, r.form, r.public_at, r.val as filed,
                   coalesce(r.business_sold, false) as business_sold,
                   -- its own report's cash totals add up only with the sign turned, or its page prints the other
                   coalesce(o.adds_up_turned and not o.adds_up, false) or coalesce(p.sign = -sign(r.val), false)
                       as turned,
                   -- its own report's cash totals or its printed page show its sign, as filed or turned back
                   coalesce(o.adds_up <> o.adds_up_turned, false) or p.sign is not null as shown,
                   -- rule: Turns back a figure its own report's cash totals add up to only with the sign turned
                   case when o.adds_up_turned and not o.adds_up then -r.val
                        -- rule: Turns back a net income figure its report's page prints with the other sign
                        when p.sign = -sign(r.val) then -r.val
                        else r.val end as val
            from {source} r
            left join own_report o on r.concept = 'operating_cash_flow' and o.cik = r.cik and o.accn = r.accn
                                  and o.period_start = r.period_start and o.period_end = r.period_end
            left join printed p on r.concept = 'net_income' and p.cik = r.cik and p.accn = r.accn
                               and p.period_start = r.period_start and p.period_end = r.period_end
            where r.concept in {_listed(CHECKED)} and r.period_start is not null
        ),
        versions as (
            select *, row_number() over w as n, first_value(val) over w as first_val
            from checked
            window w as (partition by cik, concept, period_start, period_end order by public_at, accn)
        ),
        assets as (   -- the total assets each filing gives, at the latest date it gives them
            select cik, accn, arg_max(val, period_end) as assets, min(public_at) as public_at
            from {source}
            where concept = 'total_assets'
            group by all
        ),
        sized as (   -- each filing's total assets beside those of the company's filings before and after it
            select *, lag(assets) over w as before, lead(assets) over w as after, lead(public_at) over w as after_at
            from assets
            window w as (partition by cik order by public_at, accn)
        ),
        own_past as (   -- each large revenue figure beside the company's revenue a quarter in the year before it
            select c.cik, c.accn, c.period_start, c.period_end,
                   median(abs(p.val) / greatest(coalesce(p.nq, 1), 1)) as usual
            from versions c
            -- rule: Takes the company's revenue a quarter in the year before, from what was public by then
            join versions p on p.cik = c.cik and p.concept = 'revenue' and p.public_at < c.public_at and p.val <> 0
                           and p.period_end < c.period_end
                           and p.period_end >= c.period_end - interval {OWN_PAST_DAYS} day
            where c.concept = 'revenue' and abs(c.val) > {TOO_BIG}
            group by all
        ),
        too_big as (
            select c.cik, c.concept, c.period_start, c.period_end, c.nq, c.accn, c.form, c.public_at, c.filed as val,
                   case when abs(c.val) > {ABOVE_ASSETS} * a.assets then a.assets else a.before end as against,
                   'wrong scale' as kind, '{LEFT_OUT}' as fix
            from versions c
            join sized a on a.cik = c.cik and a.accn = c.accn
            left join own_past u on u.cik = c.cik and u.accn = c.accn and u.period_start = c.period_start
                                and u.period_end = c.period_end
            -- rule: Finds a figure above ten times its filing's total assets and above a billion dollars
            where abs(c.val) > {TOO_BIG} and a.assets > 0
              -- rule: Finds revenue only when it is also a hundred times the company's own the year before
              and (c.concept <> 'revenue' or abs(c.val) / greatest(coalesce(c.nq, 1), 1) > {OWN_PAST} * u.usual)
              and (abs(c.val) > {ABOVE_ASSETS} * a.assets
                   -- rule: Holds it against the assets of the filing before when its own are a thousand times those
                   or (a.before > 0 and a.assets / a.before between {least} and {most}
                       and abs(c.val) > {ABOVE_ASSETS} * a.before))
        ),
        rounded as (   -- a round figure filed after the exact one it rounds, with its sign turned
            select b.cik, b.concept, b.period_start, b.period_end, b.nq, b.accn, b.form, b.public_at, b.filed as val,
                   arg_max(a.val, a.n) as against, 'wrong sign' as kind, '{LEFT_OUT}' as fix
            from versions b
            join versions a on a.cik = b.cik and a.concept = b.concept and a.period_start = b.period_start
                           and a.period_end = b.period_end and a.n < b.n
            -- rule: Finds a figure that rounds an earlier one to two digits with its sign turned
            where b.concept not in {_listed(SCALE_ONLY)} and b.val * a.val < 0 and abs(b.val) <> abs(a.val)
              and abs(b.val) = {_two_digits("a.val")} and not b.shown
            group by all
        ),
        again as (   -- each version beside each version of the same period filed before it
            select b.*, a.val as before, a.shown as before_shown,
                   -- a version that gives the figure as first filed again
                   abs(b.val - b.first_val) <= {FLIPPED} * abs(b.first_val) as as_first_filed,
                   -- the earlier one's report gave assets a thousand times those of the company's report before it,
                   -- or of the one after it public by now: a report a thousand times too big throughout
                   coalesce(s.assets / nullif(s.before, 0) between {least} and {most}
                            or (s.after_at <= b.public_at and s.assets / nullif(s.after, 0) between {least} and {most}),
                            false) as before_too_big_report
            from versions b
            join versions a on a.cik = b.cik and a.concept = b.concept and a.period_start = b.period_start
                           and a.period_end = b.period_end and a.n < b.n
            left join sized s on s.cik = a.cik and s.accn = a.accn
            -- rule: Holds no figure against an earlier one found too big, or one that only rounds a figure
            where not exists (select 1 from (select * from too_big union all by name select * from rounded) t
                               where t.cik = a.cik and t.concept = a.concept and t.accn = a.accn
                                 and t.period_start = a.period_start and t.period_end = a.period_end)
        ),
        turned_back as (
            select cik, concept, period_start, period_end, nq, accn, form, public_at, filed as val, val as against,
                   'wrong sign' as kind, '{TURNED_BACK}' as fix
            from versions
            where turned
        ),
        filed_again as (
            select cik, concept, period_start, period_end, nq, accn, form, public_at, filed as val, before as against,
                   case
                        -- rule: Finds a figure filed again with its sign turned that its own report does not show
                        when concept not in {_listed(SCALE_ONLY)} and before <> 0
                             and abs(val + before) <= {FLIPPED} * abs(before) and not shown then 'wrong sign'
                        -- rule: Finds net income two printed pages give at one size, each with its own sign
                        when concept = 'net_income' and before <> 0 and val = -before and shown and before_shown
                             then 'wrong sign'
                        -- rule: Finds a figure filed again a thousand times smaller
                        when val <> 0 and abs(before / val) between {low} and {high}
                             -- rule: Not revenue whose report shows a business sold, or after a report too big
                             and (concept not in {_listed(SCALE_ONLY)} or not (business_sold or before_too_big_report))
                             then 'wrong scale'
                        -- rule: Finds a zero filed over a figure that was not zero
                        when concept not in {_listed(SCALE_ONLY)} and val = 0 and before <> 0
                             then 'zero over a figure'
                   end as kind,
                   -- rule: Empties a turned figure unless the earlier copy's own report shows that copy
                   case when before <> 0 and abs(val + before) <= {FLIPPED} * abs(before)
                             and (not before_shown or (concept = 'net_income' and val = -before and shown))
                        then '{EMPTIED}' else '{LEFT_OUT}' end as fix
            from again
            -- rule: Never finds bad a version that gives the figure as first filed again
            where not as_first_filed{right}
        ),
        year_so_far as (
            select q.cik, q.concept, q.period_start, q.period_end, q.nq, q.accn, q.form, q.public_at, q.filed as val,
                   y.val as against, 'wrong dates' as kind, '{LEFT_OUT}' as fix
            from versions q
            join versions y on y.cik = q.cik and y.concept = q.concept and y.accn = q.accn
                           and y.period_end = q.period_end and y.nq > 1
            -- rule: Finds a quarter's figure that is the year so far its own filing gives
            where q.nq = 1 and q.val <> 0 and q.val = y.val and q.concept not in {_listed(SCALE_ONLY)}
              -- rule: Only when the months before that quarter were not zero, as known then
              and exists (select 1 from versions p
                           where p.cik = y.cik and p.concept = y.concept and p.period_start = y.period_start
                             and p.nq = y.nq - 1 and p.public_at <= q.public_at and p.val <> 0)
        ),
        year_sized as (   -- a half year or nine months' net income beside a whole year of its size, public by then
            select m.cik, m.concept, m.period_start, m.period_end, m.nq, m.accn, m.form, m.public_at, m.n, m.filed,
                   m.val, y.val as year_val
            from versions m
            join versions y on y.cik = m.cik and y.concept = m.concept and y.period_start = m.period_start
                           and y.nq = 4 and y.public_at <= m.public_at
            -- rule: Finds six or nine months' net income the size of its year's, public before it
            where m.concept = 'net_income' and m.nq in (2, 3) and m.val <> 0 and abs(m.val) = abs(y.val)
            qualify row_number() over (partition by m.cik, m.accn, m.period_start, m.period_end
                                       order by y.public_at desc, y.accn desc) = 1
        ),
        own_quarters as (   -- the single quarters such a figure spans, each as known when it went public, added up
            select cik, accn, period_start, period_end, count(*) as quarters, sum(val) as total
            from (select c.cik, c.accn, c.period_start, c.period_end, q.val
                  from year_sized c
                  join versions q on q.cik = c.cik and q.concept = c.concept and q.nq = 1
                                 and q.period_start >= c.period_start and q.period_end <= c.period_end
                                 and q.public_at <= c.public_at
                  qualify row_number() over (partition by c.cik, c.accn, c.period_start, c.period_end, q.period_end
                                             order by q.public_at desc, q.accn desc, q.period_start desc) = 1)
            group by all
        ),
        whole_year as (
            select c.cik, c.concept, c.period_start, c.period_end, c.nq, c.accn, c.form, c.public_at, c.filed as val,
                   c.year_val as against, 'wrong dates' as kind, '{LEFT_OUT}' as fix
            from year_sized c
            left join own_quarters o on o.cik = c.cik and o.accn = c.accn and o.period_start = c.period_start
                                    and o.period_end = c.period_end
            left join versions b on b.cik = c.cik and b.concept = c.concept and b.period_start = c.period_start
                                and b.period_end = c.period_end and b.n = c.n - 1
            -- rule: Only when its own quarters, as known then, add up to another figure
            where case when o.quarters = c.nq then abs(o.total - c.val) > {ADDS_UP} * abs(c.val)
                       -- rule: Or, with a quarter not filed, when it replaced a different figure for its months
                       else coalesce(abs(b.val - c.val) > {ADDS_UP} * abs(c.val), false) end
        ),
        found as (
            select * from turned_back
            union all by name
            select * from filed_again where kind is not null
            union all by name
            select * from too_big
            union all by name
            select * from rounded
            union all by name
            select * from year_so_far
            union all by name
            select * from whole_year
        )
        select cik, concept, kind, fix, period_start, period_end, nq, accn, form, public_at, val, against
        from found
        -- rule: Gives each bad figure one row, under the first kind that finds it
        qualify row_number() over (partition by cik, concept, accn, period_start, period_end
                                   order by list_position({order}, kind), list_position({fixes}, fix),
                                            abs(against) desc, against) = 1""")
    con.execute("drop table own_report")
    con.execute("drop table printed")
    table = into.split()[-1]
    counts = dict(con.execute(f"select kind, count(*) from {table} group by kind").fetchall())
    said = ", ".join(f"{counts.get(kind, 0):,} {kind}" for kind in KINDS)
    print(f"{table}  {sum(counts.values()):,} rows: {said}", flush=True)
