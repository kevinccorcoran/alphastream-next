"""The scale check: a money figure a thousand or a million times off its printed report, found and put right before the
other checks and the quarters are built. The SEC's tables give a table printed in thousands or millions as dollars
when the filing left its scale out, or give a figure times a thousand twice. Hill-Rom's annual report for 2019 gave its
quarter to December 2017 as revenue of 669.7, which it printed in millions. Its own report had given 669,700,000.

Each company's filings are read in the order they went public, each held only against what was public by then, with
the figures put right so far. So a wrong figure never becomes the yardstick for the next.
  - a figure and an earlier filing's for the same period are an exact step apart, a thousand or a million times within
    1%, with one sign: one of the two is off. The company's own usual figure, its median over the 400 days around the
    period, shows which: the right one is within thirty times of it, and the other is not
  - the filing's total assets show whether the whole filing is off, or this figure alone. Where they are the size of
    the company's earlier ones, the figure alone is off. Where they are off too, one side is wrong throughout, the
    filing or what came before it, and net income over EPS times the share count settles which: New Concept Energy's
    filings gave thousands as dollars for a year, so its first right one looked a thousand times too big. A filing too
    big throughout needs that proof. One too small throughout does not, unless its own EPS bears it out: far more
    reports give figures too small than too big
  - in a filing with three figures so found, each other figure that is off the company's usual one by the same step,
    within ten times, is off with them. Southwest's report for June 2011 gave a whole balance sheet in millions, which
    no other filing repeats
  - net income off its own EPS times the share count by a step, and off the company's usual one the same way, is off
Printed statements round to thousands, which tells two more: a figure that ends in 000 is in dollars already, and one
only ends in 000,000 when it was multiplied twice. So a figure alone is too big only above what the company's assets
allow, or where it ends so.
A figure found off is multiplied by the exact step. Where that only rounds what the earlier filing gave, up or down
to the unit it is printed to, the earlier filing's figure is taken, for a figure too small or too big: the exact figure
stands, and no new version comes of it. A figure nothing settles stays as filed.

Each figure put right is kept in clean.bad_figures as "off scale", with the figure as filed.
The old report pages count among a company's earlier figures, but none is put right here: their units are the reader's
(src/engine/old_pages.py)."""

from collections import Counter, defaultdict
from statistics import median

import duckdb
import pyarrow as pa

from . import checks

QUARTER_DAYS = 91.31  # as the clean layer counts them (clean.QUARTER_DAYS)
STEPS = (1e3, 1e6)  # a table in thousands or in millions, read as dollars
EXACT = 0.01  # two figures are a step apart within this share
USUAL_DAYS = 400  # the company's usual figure is its median over this many days around the period
NEAR = 30  # a figure is the company's size within this many times its usual one, about halfway to a thousand
FILINGS = 2  # the usual figure must come from this many filings, or WHOLE figures of the filing be off alike
WHOLE = 3  # this many figures found off by one step show the filing's others off by it
WHOLE_NEAR = 10  # and each such figure must come this near the company's usual one once put right
EPS_FIT = 2  # net income is right as filed where it is its EPS times the count within this many times
EPS_CLOSE = 0.1  # and off by a step only where the step puts it within this share of that, beyond EPS's rounding
EPS_ROUNDED = 0.005  # half a cent, which EPS is rounded to
# A figure is too big only above this many times total assets: most lines, a balance sheet's, and sales and costs
ABOVE_ASSETS = 1
ABOVE_ASSETS_SHEET = 1.5
ABOVE_ASSETS_SALES = 3
# And no figure is put right above this many times the assets of a filing that is not off itself
TOO_MUCH = 10
SALES = ("revenue", "cost_of_revenue", "gross_profit", "operating_expenses", "selling_general_admin")
# Statements are printed in thousands or finer. So a right figure mostly ends in 000, one a thousand times too small
# almost never does, and one a thousand times too big ends in 000,000
THOUSAND = 1e3
LEAST_COUNT = 1e6  # a smaller share count may be in thousands itself, and then shows nothing
OFF, RIGHT = "off", "right"
JUDGED = pa.schema(
    [
        ("cik", pa.int32()),
        ("accn", pa.string()),
        ("concept", pa.string()),
        ("period_start", pa.date32()),
        ("period_end", pa.date32()),
        ("filed", pa.float64()),
        ("verdict", pa.string()),
        ("now", pa.float64()),  # the figure put right
        ("against", pa.float64()),  # the figure it was held against
    ]
)
INCOME = ("NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss")
EPS = ("EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted", "EarningsPerShareDiluted")
COUNT = (
    "WeightedAverageNumberOfSharesOutstandingBasic",
    "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
    "WeightedAverageNumberOfDilutedSharesOutstanding",
)


def _step(times: float) -> float | None:
    """The step this many times is, exactly, either way: 0.001 for a figure a thousand times too big."""
    for step in STEPS:
        if abs(times / step - 1) <= EXACT:
            return step
        if abs(times * step - 1) <= EXACT:
            return 1 / step
    return None


def _apart(a: float, b: float) -> float:
    """How many times apart two sizes are, whichever is larger."""
    return max(a / b, b / a)


def _rounded(val: float, unit: float) -> bool:
    """Whether a figure is a whole number of this unit."""
    return abs(val) % unit == 0


def _slot(key: tuple, quarters: int) -> tuple:
    """A figure's period as two filings share it: its concept, end and length. Liberator Medical gave its quarter to
    December 2012 from the first of October in one report, and from the second in the next year's."""
    return key[0], key[2], quarters


def _fit(income: float, eps: float, count: float) -> float | None:
    """The step that puts net income at its EPS times the share count: 1 when it is near there as filed, none when
    nothing shows it. A step needs a close fit and one sign: Future FinTech's report for 2022 gave the 20,440 one of
    its companies lost as its own net income, beside an EPS of minus 0.95, and 20 million was no nearer the truth."""
    if not income or not eps or not count or count < LEAST_COUNT:
        return None
    if _apart(abs(eps * count / income), 1) <= EPS_FIT:
        return 1.0
    if eps * income < 0 or abs(eps) <= EPS_ROUNDED:
        return None
    least, most = ((abs(eps) + edge) * count / abs(income) for edge in (-EPS_ROUNDED, EPS_ROUNDED))
    for step in (*STEPS, *(1 / s for s in STEPS)):
        if least * (1 - EPS_CLOSE) <= step <= most * (1 + EPS_CLOSE):
            return step
    return None


class _Company:
    """What a company's filings had given by now, put right as far as it could be."""

    def __init__(self):
        self.known = defaultdict(list)  # slot: each earlier filing's figure and the filing
        self.sizes = defaultdict(dict)  # concept: {(slot, filing): (end, size a quarter)}
        self.fits = {}  # filing: the steps its own EPS shows its net income off by

    def usual(self, concept, end, slot=None):
        """The company's usual size of a figure around a date, and how many filings show it."""
        near = [
            (size, accn)
            for (k, accn), (at, size) in self.sizes[concept].items()
            if k != slot and abs((at - end).days) <= USUAL_DAYS
        ]
        return (median(s for s, _ in near), len({a for _, a in near})) if near else (None, 0)

    def agrees(self, slot, size, step):
        """Whether all the company's earlier figures, not only the year's around it, are nearer the figure once put
        right than as filed."""
        sizes = [s for (k, _), (_, s) in self.sizes[slot[0]].items() if k != slot]
        return bool(sizes) and _apart(size * step, median(sizes)) < _apart(size, median(sizes))

    def forget(self, slot, accn):
        """Drop a figure a later filing shows was off: it is no yardstick."""
        self.known[slot] = [(v, a) for v, a in self.known[slot] if a != accn]
        self.sizes[slot[0]].pop((slot, accn), None)

    def keep(self, slot, accn, val):
        self.known[slot].append((val, accn))
        self.sizes[slot[0]][(slot, accn)] = (slot[1], abs(val) / slot[2])


def _filing(company: _Company, accn: str, figures: dict, fits: dict, sold: set) -> dict:
    """One filing's figures judged: {key: (verdict, step, the figure it was held against, the earlier filing)}.
    figures: {(concept, start, end): (value, quarters)}. fits: {(start, end): the step net income's own EPS shows}.
    sold: the figures a business sold may explain."""
    company.fits[accn] = set(fits.values())
    # the filing's own total assets beside the company's earlier ones: is the whole filing off, or one figure
    whole = None
    ends = [k[2] for k in figures if k[0] == "total_assets"]
    if ends:
        own = abs(figures[("total_assets", None, max(ends))][0])
        before, _ = company.usual("total_assets", max(ends))
        whole = None if not before else _apart(own, before) > NEAR
        assets = before if before and whole else own
    else:
        assets, _ = company.usual("total_assets", max(k[2] for k in figures))
    found, thin = {}, {}
    # most of its figures end in 000: it gives thousands as dollars rightly, whatever came before. Xenonics' did, and its
    # old report pages were read a thousand times too big
    in_dollars = sum(_rounded(val, THOUSAND) for val, _ in figures.values()) * 2 > len(figures)

    def above(key, val):
        """Whether a figure is above what the company's assets allow, as one too big must be."""
        most = ABOVE_ASSETS_SALES if key[0] in SALES else ABOVE_ASSETS_SHEET if key[1] is None else ABOVE_ASSETS
        return bool(assets) and abs(val) > most * assets

    def may_be(key, step, earlier=None):
        """Whether the figure may be off by this step: one too big only above the company's assets, where it ends in
        000,000, or where the filing's own EPS shows its net income too big by the same step. And its whole history
        must bear it out."""
        val, quarters = figures[key]
        if step < 1 and step not in fits.values() and not above(key, val) and not _rounded(val, THOUSAND / step):
            return False
        # one that ends in 000 is in dollars already, as EZCORP's income of 363,000: unless its whole filing is off, or
        # it only rounds a finer figure, as Southcross's liabilities of 614,000 round 614,260,000
        if (
            step > 1
            and (not whole or in_dollars)
            and _rounded(val, THOUSAND)
            and _rounded(earlier or 0, THOUSAND * step)
        ):
            return False
        if step > 1 and assets and not whole and abs(val) * step > TOO_MUCH * assets:
            return False
        return company.agrees(_slot(key, quarters), abs(val) / quarters, step)

    for key, (val, quarters) in figures.items():
        size = abs(val) / quarters
        pair = None
        for earlier, source in reversed(company.known[_slot(key, quarters)]):
            step = _step(earlier / val) if earlier * val > 0 else None
            if step:
                pair = (step, earlier, source)
                break
            if abs(earlier / val - 1) <= EXACT:
                break
        if pair:
            step, earlier, source = pair
            usual, filings = company.usual(key[0], key[2], _slot(key, quarters))
            near = usual and _apart(size, usual) <= NEAR
            earlier_near = usual and _apart(size * step, usual) <= NEAR
            source_off = 1 / step in company.fits.get(source, ())  # the earlier filing's own EPS shows it off
            # a filing its own EPS bears out may still give its balance sheet alone in thousands, as Atrion's of 2024
            borne_out = 1.0 not in fits.values() or 1.0 in company.fits.get(source, ())
            if usual and near and not earlier_near:
                # the earlier one was off: too small, or too big where the company's assets show it so
                if step < 1 or source_off or above(key, earlier) or _rounded(earlier, THOUSAND * step):
                    found[key] = (RIGHT, step, earlier, source)
            elif source_off and step not in fits.values():
                found[key] = (RIGHT, step, earlier, source)
            elif whole is not False and step not in fits.values() and (step < 1 or not borne_out):
                continue  # one side is off throughout, and nothing shows which
            elif usual and earlier_near and not near and may_be(key, step, earlier):
                (found if filings >= FILINGS and key not in sold else thin)[key] = (OFF, step, earlier, source)
        elif key[0] == "net_income" and fits.get(key[1:], 1.0) != 1:
            step = fits[key[1:]]
            usual, filings = company.usual(key[0], key[2], _slot(key, quarters))
            shown = filings >= FILINGS and _apart(size * step, usual) <= NEAR < _apart(size, usual)
            if shown and may_be(key, step):
                found[key] = (OFF, step, usual * quarters, None)
    steps = Counter(step for verdict, step, *_ in found.values() if verdict == OFF)
    thin_steps = Counter(step for _, step, *_ in thin.values())
    # a figure one filing alone stands behind, or a business sold may explain, counts where the filing has others off alike
    found |= {k: v for k, v in thin.items() if steps[v[1]] + thin_steps[v[1]] >= WHOLE}
    steps = Counter(step for verdict, step, *_ in found.values() if verdict == OFF)
    # the lengths of the periods found off by each step: a table of quarters in thousands says nothing of the year
    lengths = {(step, figures[key][1]) for key, (verdict, step, *_) in found.items() if verdict == OFF}
    for step, times in steps.items():
        if times < WHOLE:
            continue
        for key, (val, quarters) in figures.items():
            if (
                key in found
                or not (whole or (step, quarters) in lengths)
                or any(abs(v / val - 1) <= EXACT for v, _ in company.known[_slot(key, quarters)])
            ):
                continue
            usual, filings = company.usual(key[0], key[2], _slot(key, quarters))
            near = filings >= FILINGS and _apart(abs(val) * step / quarters, usual) <= WHOLE_NEAR
            if near and may_be(key, step):
                found[key] = (OFF, step, usual * quarters, None)
    return found


def _printed_to(val: float) -> float:
    """The unit a figure is printed to, by the zeros it ends in: 100,000 for 300,000, one dollar for 301,756."""
    whole, unit = round(abs(val)), 1
    while whole and whole == abs(val) and whole % (unit * 10) == 0:
        unit *= 10
    return unit


def _put_right(val: float, step: float, earlier: float, source: str | None) -> float:
    """The figure at its printed scale: the earlier filing's where the figure only rounds it, up or down, to the unit
    it is printed to. One too small is printed to its step or coarser: Hologic's annual report for 2018 gave a
    quarter's revenue as 800,000, for the 806.1 million its own report had given, and Palatin's annual report gave a
    quarter's loss as 3,564 for 3,564,662. One too big is printed to the zeros it ends in: Uni-Pixel's report for March 2014
    gave the depreciation of a year before as 219 billion, from a note that says $219,000, where its cash flow
    statement prints 218,871, as the report before had. A whole unit apart is another figure, and stands."""
    now = round(val * step if step > 1 else val / round(1 / step), 2)
    return earlier if source and abs(now - earlier) < max(step, _printed_to(now)) else now


def judge(filings: list, fits: dict, sold: dict | None = None) -> dict:
    """One company's filings, oldest first, each (filing, {(concept, start, end): (value, quarters)}), judged:
    {(filing, key): (verdict, the figure put right, the figure it was held against)}. fits: {filing: {(start, end):
    the step its net income is off its own EPS by}}. sold: {filing: its revenue figures of periods it shows a business
    sold in}: RiskOn's fell from 19.1 million to 17 thousand when its businesses went to discontinued operations."""
    company, judged = _Company(), {}
    for accn, figures in filings:
        found = _filing(company, accn, figures, fits.get(accn, {}), (sold or {}).get(accn, set()))
        for key, (val, quarters) in figures.items():
            if key in found:
                verdict, step, against, source = found[key]
                if verdict == OFF:
                    val = _put_right(val, step, against, source)
                else:
                    for earlier, a in list(company.known[_slot(key, quarters)]):
                        if _step(earlier / val):
                            company.forget(_slot(key, quarters), a)
                judged[(accn, key)] = (verdict, val, against)
            company.keep(_slot(key, quarters), accn, val)
    return judged


def put_right(con: duckdb.DuckDBPyConnection, concepts: list[str], facts: str, pages: bool = False) -> None:
    """Puts each money figure found off scale right, in reported_all and turned, before the other checks read them.
    The temp table scale_judged keeps each one as filed, with what it became, and each figure an earlier filing gave a
    step apart that was right itself: the other checks never hold it against that one. concepts: the money figures.
    facts: where the filings' figures are read. pages: the old report pages' figures (page_figures) count among the
    company's earlier ones, and stay as read: a small company's first report in the SEC's tables, of June 2011, has no
    other past to be held against."""
    money = "(" + ", ".join(f"'{c}'" for c in concepts) + ")"

    def first(names, unit):
        return "coalesce(" + ", ".join(f"max(val) filter (where tag = '{t}' and unit = '{unit}')" for t in names) + ")"

    con.execute(f"""
        create or replace temp table scale_figures as
        select cik, accn, concept, period_start, period_end, val, greatest(coalesce(nq, 1), 1) as quarters, public_at,
               false as page, concept = 'revenue' and coalesce(business_sold, false) as sold
        from reported_all
        where concept in {money} and val <> 0""")
    if pages:
        con.execute(f"""
            insert into scale_figures
            select p.cik, p.accn, c.concept, case when c.kind <> 'stock' then p.period_start end, p.period_end, p.val,
                   case when c.kind = 'stock' then 1
                        else greatest(round(date_diff('day', p.period_start, p.period_end) / {QUARTER_DAYS}), 1) end,
                   a.since, true, false
            from page_figures p
            join clean.concepts c on c.taxonomy = p.taxonomy and c.tag = p.tag and c.unit = p.unit
            join accepted a on a.accn = p.accn
            where c.concept in {money} and p.val <> 0 and (c.kind = 'stock' or p.period_start is not null)
            -- rule: Counts an old report page's figure among the company's earlier ones, by its best name
            qualify row_number() over (partition by p.cik, p.accn, c.concept, p.period_start, p.period_end
                                       order by c.priority, p.val) = 1""")
    con.execute(f"""
        create or replace temp table scale_companies as
        select distinct cik
        from (select cik from scale_figures
              -- rule: Judges a company's money figures where two filings give one a thousand times apart
              group by cik, concept, period_end, quarters
              having max(abs(val)) >= {STEPS[0] * (1 - EXACT)} * min(abs(val)))""")
    columns = "cik, accn, taxonomy, tag, unit, period_start, period_end, val"
    read = f"(select {columns} from {facts}{f' union all select {columns} from page_figures' if pages else ''})"
    fits = defaultdict(lambda: defaultdict(dict))
    for cik, accn, start, end, income, eps, count in con.execute(f"""
        select cik, accn, period_start, period_end, {first(INCOME, "USD")}, {first(EPS, "USD/shares")},
               {first(COUNT, "shares")}
        from {read}
        where cik in (select cik from scale_companies) and taxonomy = 'us-gaap' and period_start is not null
          and tag in {INCOME + EPS + COUNT}
        group by all""").fetchall():
        step = _fit(income, eps, count)
        if step:
            fits[cik][accn][(start, end)] = step
    companies, paged, sold = defaultdict(dict), set(), defaultdict(lambda: defaultdict(set))
    for cik, accn, concept, start, end, val, quarters, page, business_sold in con.execute("""
        select cik, accn, concept, period_start, period_end, val, quarters, page, sold
        from scale_figures
        where cik in (select cik from scale_companies)
        order by cik, public_at, accn, concept, period_start, period_end""").fetchall():
        companies[cik].setdefault(accn, {})[(concept, start, end)] = (val, int(quarters))
        if page:
            paged.add(accn)
        if business_sold:
            sold[cik][accn].add((concept, start, end))
    found = [
        (cik, accn, *key, filings[accn][key][0], *verdict)
        for cik, filings in companies.items()
        for (accn, key), verdict in judge(list(filings.items()), fits[cik], sold[cik]).items()
        if accn not in paged
    ]
    con.register("judged", pa.Table.from_pylist([dict(zip(JUDGED.names, row, strict=True)) for row in found], JUDGED))
    con.execute("create or replace temp table scale_judged as select * from judged")
    con.unregister("judged")
    con.execute("drop table scale_companies")
    con.execute("drop table scale_figures")
    for table in ("reported_all", "turned"):
        con.execute(f"""
            update {table} r
            -- rule: Puts a figure a thousand or a million times off right by the exact step
            set val = s.now, largest = r.largest * (s.now / s.filed)
            from scale_judged s
            where s.verdict = '{OFF}' and s.cik = r.cik and s.concept = r.concept and s.accn = r.accn
              and s.period_start is not distinct from r.period_start and s.period_end = r.period_end
              and s.filed = r.val""")


def keep(con: duckdb.DuckDBPyConnection) -> None:
    """Adds each figure put right to clean.bad_figures, as filed, beside the figure it was held against. Reads
    reported_all, so it runs before that table goes."""
    con.execute(f"""
        insert into clean.bad_figures by name
        select r.cik, r.concept, '{checks.OFF_SCALE}' as kind, '{checks.PUT_RIGHT}' as fix, r.period_start,
               r.period_end, r.nq, r.accn, r.form, r.public_at, s.filed as val, s.against
        from scale_judged s
        join reported_all r on r.cik = s.cik and r.concept = s.concept and r.accn = s.accn
                             and r.period_start is not distinct from s.period_start and r.period_end = s.period_end
        where s.verdict = '{OFF}'
          -- rule: Keeps one row a figure: another check that found it too has its row
          and not exists (select 1 from clean.bad_figures b
                           where b.cik = s.cik and b.concept = s.concept and b.accn = s.accn
                             and b.period_start is not distinct from s.period_start and b.period_end = s.period_end)""")
    figures, filings, companies = con.execute(
        f"select count(*), count(distinct accn), count(distinct cik) from scale_judged where verdict = '{OFF}'"
    ).fetchone()
    print(
        f"off scale: {figures:,} money figures of {filings:,} filings at {companies:,} companies put right", flush=True
    )
