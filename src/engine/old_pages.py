"""Old report pages: the core figures a 10-K or 10-Q printed, read from the page people read.

A company's quarters before its first report with a data file have no figures in the SEC's tables. Its 10-K and 10-Q
pages from then print them. This reads one such page (HTML, with any EX-13 annual report exhibit) and gives each
core figure for each period column of its three statements: the three months and the year to date in a 10-Q, the
year in a 10-K, and the balance sheet date. Only the statements are read, never selected data, the discussion of
results or a table of quarters.

A figure is left blank rather than guessed: a column whose period the page does not say, a column of changes or
percentages, a line the page names two ways, a balance sheet whose total assets differ from its bottom line. The one
figure worked out is total liabilities where the balance sheet prints no total: its bottom line less equity, the lines
between them and any minority interest printed among the liabilities, as the clean layer works it out from a data
file (clean.EQUITY_LINES). A report date the SEC's list gives at the filing date is no period: the page's own
headings settle it, or nothing is read.

Beside the core figures it reads more lines of the balance sheet and the cash flow statement (BALANCE_LINES,
CASH_LINES), each the line the clean layer reads under that column's names: only where the page prints one such line
plainly, in its part of the statement. A balance sheet line in its current assets or current liabilities, a cash flow
line among the operating, investing or financing lines above that part's total. They count for nothing in choosing
which statement to read, so the core figures stay as they were.

The cover gives one more figure: the count of common shares outstanding, at the day it says, with each class's count
summed where it gives every class's (cover_shares). Not a count of units or one not in whole shares. The clean layer
reads it as the SEC's tables give a cover's count (#317).
"""

from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date

FIGURES = (
    "revenue",
    "net_income",
    "pretax_income",
    "eps_basic",
    "eps_diluted",
    "shares_basic_average",
    "shares_diluted_average",
    "operating_cash_flow",
    "cash",
    "total_assets",
    "total_liabilities",
    "equity",
    "retained_earnings",
    "shares",
)
# The income statement's other lines, as the clean layer names them (clean.CONCEPTS). Read beside the core figures,
# and kept with them in raw.sec_old_page_figures
INCOME_LINES = (
    "cost_of_revenue",
    "gross_profit",
    "research_and_development",
    "selling_general_admin",
    "operating_expenses",
    "operating_income",
    "interest_expense",
    "income_tax",
)
# The balance sheet's and the cash flow statement's other lines, as the clean layer names them (clean.CONCEPTS)
BALANCE_LINES = (
    "short_term_investments",
    "receivables",
    "inventory",
    "current_assets",
    "property_plant_equipment",
    "goodwill",
    "intangibles",
    "accounts_payable",
    "current_debt",
    "current_liabilities",
    "long_term_debt",
)
CASH_LINES = (
    "depreciation_amortization",
    "stock_compensation",
    "capex",
    "investing_cash_flow",
    "financing_cash_flow",
    "dividends_paid",
    "buybacks",
)
# The lines the reader learned after the pages were first loaded, on 25 December 2026. sec-load-old-page-lines reads
# every page loaded before again for these alone and adds their rows: the rows it holds stay as they are. A later set
# of lines joins this list, and the job runs again
LATER_LINES = INCOME_LINES + BALANCE_LINES + CASH_LINES
# The core figures the reader learned more names of after the pages were first loaded, on 26 December 2026, and how a
# figure read by one of them says it was read (Figure.how). sec-load-old-page-names reads every page loaded before
# that gave none of them again, and adds the rows read by those names alone. The clean layer reads them since they
# passed their reading test (docs/old_pages_reading_test_6.md)
LATER_NAMES = ("retained_earnings",)
LATER_NAME = "name learned later"
# Payments, which the clean layer holds as what was paid: a page prints them in brackets or not
PAID = ("capex", "dividends_paid", "buybacks")
# Lines never below zero: a page that prints one so is read as giving none
NOT_BELOW_ZERO = (*BALANCE_LINES, "depreciation_amortization", "stock_compensation")
PER_SHARE = ("eps_basic", "eps_diluted")
SHARE_COUNTS = ("shares_basic_average", "shares_diluted_average", "shares")
SIGNED = (
    "net_income",
    "pretax_income",
    "retained_earnings",
    "equity",
    "eps_basic",
    "eps_diluted",
    "_net_income",
    "gross_profit",
    "operating_income",
    "_after_tax",
)
# Costs, never below zero (clean.NEVER_NEGATIVE): a page may print them in brackets, to take off
COSTS = (
    "cost_of_revenue",
    "research_and_development",
    "selling_general_admin",
    "operating_expenses",
    "interest_expense",
    "_selling",
    "_admin",
    "_cost_goods",
    "_cost_services",
)
# Two lines a page prints for one number the clean layer reads, with no total: added, as the clean layer adds them from
# a data file (clean.STAND_INS). Selling and marketing, or selling, plus general and administrative; the cost of goods or
# products plus the cost of services
SUMMED = {"selling_general_admin": ("_selling", "_admin"), "cost_of_revenue": ("_cost_goods", "_cost_services")}

# ---- Dates and periods in headings ----

MONTHS = {}
for _i, _names in enumerate(
    [
        "january jan",
        "february feb",
        "march mar",
        "april apr",
        "may",
        "june jun",
        "july jul",
        "august aug",
        "september sept sep",
        "october oct",
        "november nov",
        "december dec",
    ]
):
    for _n in _names.split():
        MONTHS[_n] = _i + 1
MONTH = r"(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
DATE = re.compile(r"\b" + MONTH + r"\s*(\d{1,2})\s*,?\s*((?:19|20)\d\d)?", re.I)
YEAR = re.compile(r"(?<![\d,.$])((?:19|20)\d\d)(?!\d|,\d)")
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "twenty-four": 24,
    "twenty four": 24,
    "twenty-six": 26,
    "twenty six": 26,
    "twenty-eight": 28,
    "twenty eight": 28,
    "thirty-six": 36,
    "thirty six": 36,
    "thirty-nine": 39,
    "thirty nine": 39,
    "forty": 40,
    "fifty-two": 52,
    "fifty two": 52,
    "fifty-three": 53,
    "fifty three": 53,
}
SPAN = re.compile(
    r"\b(\d{1,2}|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")[\s-]*(months?|weeks?|mos\.?|wks\.?)",
    re.I,
)
YEARLY = re.compile(r"\b(years?|fiscal|annual|twelve[\s-]+months|12[\s-]+months)\b", re.I)
QUARTERLY = re.compile(r"\b(quarters?|qtr\.?)\s+ended\b", re.I)


def _days(text: str, statement: str) -> int | None:
    """How many days a heading's period runs: "Three Months Ended" 91, "39 weeks" 273, "Year Ended" 365. A balance
    sheet's date runs none. None when the heading does not say."""
    if statement == "balance":
        return 0
    m = SPAN.search(text)
    if m:
        n = m.group(1).lower()
        n = int(n) if n.isdigit() else NUMBER_WORDS.get(n)
        if not n:
            return None
        return round(n * 30.44) if m.group(2).lower().startswith("mo") else n * 7
    if QUARTERLY.search(text):
        return 91
    if YEARLY.search(text):
        return 365
    return None


def _date_in(text: str) -> tuple[date | None, int | None]:
    """The last full date a heading gives, and its year, or the latest year it names."""
    found = None
    for m in DATE.finditer(text):
        if m.group(3):
            try:
                found = date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
            except ValueError:
                continue
    years = [int(y) for y in YEAR.findall(text)]
    return found, (found.year if found else (max(years) if years else None))


# ---- The page as lines and tables ----


@dataclass
class Cell:
    text: str
    col: int
    span: int

    @property
    def end(self) -> int:
        return self.col + self.span - 1


@dataclass
class Table:
    rows: list[list[Cell]]


TAGS = re.compile(r"<[^>]*>")
SPACES = re.compile(r"\s+")
ODD = str.maketrans({"\xa0": " ", "\u200b": "", "\x97": "—", "\x96": "–", "\x92": "'", "\u2019": "'"})


def _text(fragment: str) -> str:
    """A piece of a page as plain words: tags gone, entities read, spaces made one."""
    if "<" in fragment:
        fragment = TAGS.sub(" ", fragment)
    if "&" in fragment:
        fragment = html.unescape(fragment)
    return SPACES.sub(" ", fragment.translate(ODD)).strip()


BREAKS = re.compile(r"<\s*/?\s*(?:br|p|div|tr|td|th|h[1-6]|li|center|title|caption|table)\b[^>]*>", re.I)
PRE = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.I | re.S)
TABLE_TAG = re.compile(r"<(/?)table\b[^>]*>", re.I)
TR = re.compile(r"<tr\b[^>]*>", re.I)
END_TR = re.compile(r"</tr\b", re.I)
TD = re.compile(r"<t[dh]\b([^>]*)>", re.I)
COLSPAN = re.compile(r"colspan\s*=\s*[\"']?\s*(\d+)", re.I)


def _lines(fragment: str) -> list[str]:
    """The text outside tables, one line per paragraph or break. Text set as printed (<pre>) keeps its lines."""
    out, pos = [], 0
    for m in PRE.finditer(fragment):
        out += _plain_lines(fragment[pos : m.start()])
        out += [ln.rstrip() for ln in html.unescape(re.sub(r"<[^>]*>", "", m.group(1))).splitlines() if ln.strip()]
        pos = m.end()
    return out + _plain_lines(fragment[pos:])


def _plain_lines(fragment: str) -> list[str]:
    return [t for t in (_text(p) for p in BREAKS.sub("\n", fragment).split("\n")) if t]


def blocks(page: str) -> list[str | Table]:
    """The page in order: each line of text, and each table that holds no other table. A table holding others is
    only a frame: its own words are read as lines."""
    page = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1\s*>", " ", page, flags=re.I | re.S)
    stack, spans = [], []
    for m in TABLE_TAG.finditer(page):
        if not m.group(1):
            stack.append([m.start(), m.end(), None, None, False])
        elif stack:
            t = stack.pop()
            t[2], t[3] = m.start(), m.end()
            if stack:
                stack[-1][4] = True
            spans.append(t)
    out: list[str | Table] = []
    pos = 0
    for start, inner, close, end, framed in sorted(spans):
        if framed or start < pos:
            continue
        out += _lines(page[pos:start])
        table = _table(page[inner:close])
        if table.rows:
            out.append(table)
        pos = end
    return out + _lines(page[pos:])


def _table(fragment: str) -> Table:
    rows = []
    for part in TR.split(fragment)[1:]:
        pieces = TD.split(END_TR.split(part, 1)[0])
        cells, col = [], 0
        for i in range(1, len(pieces) - 1, 2):
            span = COLSPAN.search(pieces[i])
            n = max(1, min(int(span.group(1)), 50)) if span else 1
            cells.append(Cell(_text(pieces[i + 1]), col, n))
            col += n
        if any(c.text for c in cells):
            rows.append(cells)
    return Table(rows)


# ---- Numbers ----

DASH = re.compile(r"^[-–—‒―_]+$|^nil$|^none$", re.I)
NUMBER = re.compile(r"^(\(?)-?(\d{1,3}(?:,\d{3})+|\d+)?(\.\d+)?(\)?)$")
FOOTNOTE = re.compile(r"(\(\s*[a-z]\s*\)|\*+|†+|‡+)$", re.I)


@dataclass
class Value:
    val: float
    decimals: int
    col: int  # the grid column the number ends in
    bracketed: bool


def value(text: str) -> tuple[float, int, bool] | None:
    """A cell's number: its value, its decimals and whether it is in brackets or has a minus. "(8,257)" is -8,257
    and "—" is 0. A bracket may sit in the next cell: "(8" is -8. None when the cell holds no number."""
    t = text.replace("$", "").replace(" ", "").replace("\u2009", "")
    t = FOOTNOTE.sub("", t)
    if not t or "%" in t:
        return None
    if DASH.match(t):
        return 0.0, 0, False
    t = t.replace("−", "-").replace("–", "-").replace("—", "-")
    m = NUMBER.match(t)
    if not m or not (m.group(2) or m.group(3)):
        return None
    num = float((m.group(2) or "0").replace(",", "") + (m.group(3) or ""))
    neg = bool(m.group(1)) or bool(m.group(4)) or t.startswith("-") or t.startswith("(-")
    dec = len(m.group(3)) - 1 if m.group(3) else 0
    return (-num if neg else num), dec, neg


def _is_year(text: str) -> bool:
    """A year over a column, such as "2010" or "2009 (a)"."""
    return bool(re.fullmatch(r"\$?\s*(19|20)\d\d", FOOTNOTE.sub("", text.strip()).strip()))


@dataclass
class Row:
    label: str
    values: list[Value]
    table: int  # which table of its statement
    index: int  # its place among the statement's rows
    heading: str = ""  # the nearest line above with a name and no numbers, such as "Earnings per share:"


GOES_ON = re.compile(
    r"^(of|and|in|by|for|from|to|before|after|attributable|applicable|available|per|activities|"
    r"operating|operations|outstanding|\(?used|provided|\(loss\)|\(deficit\)|net\s+of)\b",
    re.I,
)


def _goes_on(label: str, above: str = "") -> bool:
    """Whether a line's name goes on from the line above: it starts with a small letter or a small word, as in
    "Net cash provided by" over "operating activities", or "WEIGHTED AVERAGE NUMBER" over "OF SHARES", or the line
    above ends with one: "Net loss attributable to" over "Capstone Therapeutic Corp. stockholders"."""
    if re.search(r"\b(to|by|of|in|for|from|and|before|after|per)\s*$", above, re.I):
        return True
    return label[:1].islower() or bool(GOES_ON.match(label))


def rows_of(table: Table, which: int, first_index: int = 0) -> tuple[list[Row], list[list[Cell]]]:
    """The table's lines with numbers, and its heading rows: those above its first line with numbers. A name that
    runs over two lines is joined: "Net cash provided by" and "operating activities"."""
    out, heads, seen_data = [], [], False
    pending, heading = "", ""
    for cells in table.rows:
        label_parts, vals, opened = [], [], False
        for c in cells:
            t = c.text
            if not t:
                continue
            if t in ("$", "(", "$(", "($", ")", "%", ")%", "$ (", "( $"):
                opened = opened or "(" in t
                continue
            v = value(t)
            if v is None:
                if not vals:
                    label_parts.append(t)
                continue
            num, dec, neg = v
            if opened and num > 0:
                num, neg = -num, True
            opened = False
            vals.append(Value(num, dec, c.end, neg))
        label = " ".join(label_parts).strip()
        if not seen_data and (not vals or all(_is_year(c.text) for c in cells if c.text and value(c.text))):
            heads.append(cells)
            continue
        if not vals:
            if label:
                if pending and _goes_on(label, pending):
                    pending = f"{pending} {label}"
                else:
                    heading, pending = (pending or heading), label
            continue
        seen_data = True
        if label and pending and _goes_on(label, pending):
            label = f"{pending} {label}"
        elif not label and pending:
            label = pending
        elif pending:
            heading = pending
        pending = ""
        out.append(Row(label, vals, which, first_index + len(out), heading))
        if not label or label.lower().startswith("total"):
            heading = ""  # a total closes the heading's block
    return out, heads


# ---- Statements ----

LEAD = r"^(?:(?:unaudited|condensed|consolidated|combined|interim|restated|company|corporation|and)\s+)*"
TITLES = {
    "balance": re.compile(
        LEAD + r"(?:balance\s+sheets?|statements?\s+of\s+(?:consolidated\s+)?(?:financial\s+(?:condition|position)|"
        r"condition))\b",
        re.I,
    ),
    "income": re.compile(
        LEAD + r"(?:statements?\s+of\s+(?:consolidated\s+)?(?:operations|(?:net\s+)?income|earnings|"
        r"(?:net\s+)?loss(?:es)?|(?:net\s+)?\(?loss\)?\s*(?:income|earnings)|(?:income|earnings)\s*\(?loss\)?|"
        r"revenues?\s+and\s+expenses|comprehensive\s+(?:income|loss))|income\s+statements?)\b",
        re.I,
    ),
    "cash": re.compile(
        LEAD + r"(?:statements?\s+of\s+(?:consolidated\s+)?cash\s+flows?|cash\s+flows?\s+statements?)\b", re.I
    ),
}
# A title of something else: the parent alone, the parts of the company, figures as if
OTHER_TITLE = re.compile(
    r"consolidating|guarantor|parent\s+company|registrant|pro\s*forma|unconsolidated|"
    r"selected|quarterly|summar|segment|\bonly\b|parenthetical|predecessor|successor|"
    r"\bby\s+(subsidiar|division|business|region)",
    re.I,
)
ANYWHERE = {k: re.compile(p.pattern.replace(LEAD, r"\b"), re.I) for k, p in TITLES.items()}
CONTENT = {
    "balance": (re.compile(r"total\s+assets", re.I), re.compile(r"liabilit", re.I)),
    "income": (re.compile(r"\bnet\s*\(?\s*(income|loss|earnings|profit)", re.I),),
    "cash": (re.compile(r"operat", re.I), re.compile(r"investing|financing", re.I)),
}


PROSE = re.compile(
    r"\b(were|was|are|is|has|have|had|be|been|includes?|included|reflects?|reflected|see|refer|"
    r"within|which|that|our|its|their)\b",
    re.I,
)


def _titled(line: str) -> bool:
    """Whether a line reads as a title, not a piece of a sentence: it starts with a capital or a number, ends with
    no full stop after a word, and has no verb."""
    t = line.strip(" -–—*")
    if not t or t[0].islower() or PROSE.search(t) or re.search(r"\$\s*\d|\bfollows\b", t, re.I):
        return False
    return not (t.endswith(".") and not re.search(r"\b(inc|corp|co|ltd|l\.?p|llc|n\.?a|s\.?a|plc)\.$", t, re.I))


def _title_of(line: str) -> str | None:
    """Which statement a line is the title of: balance, income or cash; other for a statement of something else;
    None for no title. What the title says in brackets (the unit, unaudited) is left aside. A short line may carry
    the company's name before the title."""
    if len(line) > 250 or not _titled(line):
        return None
    s = re.sub(r"\((?!\s*(loss|deficit|income)\b)[^()]*\)", " ", line, flags=re.I)
    s = re.sub(r"\s+", " ", re.sub(r"[^\w\s()'’]", " ", s)).strip()
    if re.search(r"\boff\s+balance|\bdata\b|arrangements|\binformation\b|highlights|discussion|analysis", s, re.I):
        return None
    for kind, pattern in TITLES.items():
        if pattern.search(s) or (len(s) <= 90 and ANYWHERE[kind].search(s)):
            if OTHER_TITLE.search(s):
                return "other"
            if (
                kind == "income"
                and re.search(r"comprehensive", s, re.I)
                and not re.search(r"operations|income\s+and|earnings\s+and|loss\s+and", s, re.I)
            ):
                return "other"
            return kind
    if re.match(
        r"^(?:consolidated\s+)?statements?\s+of\s+(?:changes\s+in\s+)?(?:stockholders|shareholders|"
        r"partners|members|owners)|^notes\s+to\s",
        s,
        re.I,
    ):
        return "other"
    return None


# Words in the lines just above a title that make its statement one of something else: the parent alone, the parts
# of a group
NOT_GROUP = re.compile(
    r"parent\s+only|parent\s+company|schedule\s+i\b|registrant|guarantor|consolidating|"
    r"condensed\s+financial\s+information|summarized|significant\s+subsidiar|investee|"
    r"equity\s+method|condensed\s+combined",
    re.I,
)


SELECTED = re.compile(r"selected\s+(consolidated\s+)?financial\s+data|quarterly\s+(financial\s+)?(data|results)", re.I)


@dataclass
class Statement:
    kind: str
    tables: list[Table]
    context: list[str]  # the lines above its first table: title, units, the period
    title_at: int = 0  # where the title is in context: the lines before it belong to what came before
    above: list[list[str]] = field(default_factory=list)  # the lines just above each of its tables


def statements(page_blocks: list[str | Table]) -> list[Statement]:
    """Each run of tables under a statement's title, in page order. A run ends at another title, the notes, or a
    paragraph of prose. A title repeated with "continued" goes on with the same run."""
    out: list[Statement] = []
    current: Statement | None = None
    since: list[str] = []
    prev = ""
    for b in page_blocks:
        if isinstance(b, str):
            kind = _title_of(b)
            if not kind and prev and len(prev) <= 60 and len(b) <= 60:
                kind = _title_of(f"{prev} {b}")  # a title set over two lines
            prev = b
            if kind:
                if current and kind == current.kind and (re.search(r"continued", b, re.I) or not current.tables):
                    current.context.append(b)
                    continue
                if kind != "other" and (
                    any(NOT_GROUP.search(x) for x in since[-3:]) or any(SELECTED.search(x) for x in since[-8:])
                ):
                    kind = "other"
                current = Statement(kind, [], since[-6:] + [b], len(since[-6:])) if kind != "other" else None
                if current:
                    out.append(current)
                since = [b]
                continue
            since.append(b)
            prose = len(b) > 300 or (len(b.split()) >= 8 and PROSE.search(b))
            if current and current.tables:
                if prose or re.match(r"^(see\s+)?(the\s+)?accompanying\s+notes|^notes\s+to\b", b, re.I):
                    current = None
            elif current and len(current.context) < 15:
                current.context.append(b)  # between the title and the table: "amounts are in thousands"
            continue
        prev = ""
        head_text = [" ".join(c.text for c in row if c.text) for row in b.rows[:6]]
        kind = None
        for t in head_text:
            kind = _title_of(t)
            if kind:
                if current and kind == current.kind and re.search(r"continued", t, re.I):
                    kind = None
                break
        if (
            kind
            and kind != "other"
            and (
                any(NOT_GROUP.search(x) for x in since[-3:] + head_text[:3])
                or any(SELECTED.search(x) for x in since[-8:])
            )
        ):
            kind = "other"
        if kind == "other":
            current = None
        elif kind and (current is None or current.kind != kind or current.tables):
            current = Statement(kind, [], since[-6:] + head_text, len(since[-6:]))
            out.append(current)
        elif current is not None and not current.tables:
            current.context += head_text
        if current is not None:
            current.tables.append(b)
            current.above.append(since[-6:])
        since = []
    return out


# ---- Units ----

UNIT = re.compile(
    r"\bin\s+(thousands|millions|billions)\b|\b(thousands|millions|billions)\s+of\s+(?:u\.?\s?s\.?\s+)?dollars|"
    r"\(\s*\$?\s*(000)['’]?s?\s*(?:omitted)?\s*\)|\$\s*(000)['’]?s?\s+omitted|\b(000)['’]?s\s+omitted|"
    r"\(\s*(thousands|millions|billions)\b|\bin\s+\$\s*(thousands|millions)|\$\s*in\s+(thousands|millions)|"
    r"\bin\s+(000)['’]?s\b|\b(thousands|millions)\s*,?\s+except\b|\(\s*(?:in\s+)?\$\s*(000)['’]?s?\b|"
    r"\bin\s+\$\s*(000)['’]?s?\b|\$\s*['’]?\s*(000)['’]?s?\b|\$\s*(thousand|million)s?\b|\badd\s+(000)\b|"
    r"\$\s*['’]\s*(m)\b",  # Shire heads its columns "March 31, 2008 $'M"
    re.I,
)
SCALE = {"thousands": 1e3, "000": 1e3, "millions": 1e6, "billions": 1e9, "thousand": 1e3, "million": 1e6, "m": 1e6}
EXCEPT_SHARES = re.compile(
    r"except\s+(?:for\s+)?(?:the\s+)?(?:number\s+of\s+)?(?:shares?|share\s+data|share\s+amounts|share\s+and|"
    r"per\s+share\s+and\s+share|per[\s-]+share\s+(?:amounts|data|information)\s+and\s+(?:number\s+of\s+)?shares|"
    r"share,|number\s+of\s+shares|units?|per\s+share\s+and\s+(?:number\s+of\s+)?shares?)",
    re.I,
)


def units(lines: list[str]) -> tuple[float | None, bool]:
    """The scale a statement's dollars are printed in, and whether its share counts are printed whole. None when no
    line says. A unit may run over two lines: "(In" and "thousands, except share data)"."""
    text = " ".join(lines)
    m = UNIT.search(text)
    if not m:
        return None, False
    word = next(g for g in m.groups() if g).lower()
    return SCALE[word], bool(EXCEPT_SHARES.search(text[m.start() : m.end() + 120]))


SHARE_UNIT = re.compile(r"\(\s*(?:in\s+)?(thousands|millions|000['’]?s)\s*\)|\bin\s+(thousands|millions)\b", re.I)


def _share_unit(row: Row) -> float | None:
    """The scale a line of share counts names for itself: "Average shares outstanding (thousands)"."""
    m = SHARE_UNIT.search(f"{row.heading} {row.label}")
    if not m:
        return None
    word = (m.group(1) or m.group(2)).lower()
    return 1e6 if word.startswith("million") else 1e3


# ---- Columns ----


@dataclass
class Column:
    col: int
    end: date | None
    days: int | None  # 0 for a balance sheet date
    year: int | None
    text: str
    since_start: bool = False  # the time since the company began, as a development stage company prints
    change: bool = False  # headed as a change from one period to another, or a percentage: never read


SINCE_START = re.compile(
    r"inception|cumulative|since|period\s+from|from\s+\w+\.?\s+\d{1,2},?\s+(19|20)\d\d\s+(to|through)", re.I
)
# A column heading that is no period: "2005 more (less) than 2004", "Increase (decrease)", "% change", "Percent"
CHANGE = re.compile(
    r"more\s*\(\s*less\s*\)|less\s*\(\s*more\s*\)|\bchanges?\b|\bincrease\b|\bdecrease\b|\bvariance\b|"
    r"\bdifference\b|%|\bpercent|\bvs\b\.?|\bversus\b|\bcompared\b|\bfavou?rable\b|\bunfavou?rable\b",
    re.I,
)


def _heading_cell(cells: list[Cell], c: int, cols: list[int]) -> Cell | None:
    """The heading cell over a column: the one whose span covers it, else the nearest within two cells that is no
    nearer another column."""
    for h in cells:
        if h.text and h.col <= c <= h.end:
            return h
    best, best_d = None, 3
    for h in cells:
        if not h.text:
            continue
        d = min(abs(c - h.col), abs(c - h.end))
        others = min((min(abs(o - h.col), abs(o - h.end)) for o in cols if o != c), default=99)
        if d < best_d and d < others:
            best, best_d = h, d
    return best


def columns(heads: list[list[Cell]], rows: list[Row], context: list[str], statement: str) -> list[Column]:
    """Each column of numbers and the period its heading gives it."""
    counts: dict[int, int] = {}
    for r in rows:
        for v in r.values:
            counts[v.col] = counts.get(v.col, 0) + 1
    if not counts:
        return []
    need = 1 if len(rows) <= 2 else max(2, len(rows) // 5)
    cols = sorted(c for c, n in counts.items() if n >= need)
    out = []
    for c in cols:
        parts, own = [], []
        for cells in heads:
            h = _heading_cell(cells, c, cols)
            if h is not None:
                parts.append(h.text)
                if h.col > 0 and (len(cols) == 1 or not (h.col <= cols[0] and h.end >= cols[-1])):
                    own.append(h.text)  # a heading over this column, not one over them all nor the lines' names
        text = " ".join(parts)
        change = bool(CHANGE.search(" ".join(own)))
        end, year = _date_in(text)
        if SINCE_START.search(text):
            out.append(Column(c, end, None, year, text, since_start=True, change=change))
            continue
        out.append(Column(c, end, _days(text, statement), year, text, change=change))
    # headings that sit apart from their columns: years read left to right when the counts agree
    if any(c.year is None for c in out):
        for cells in heads:
            ys = [int(m) for h in cells if h.text for m in YEAR.findall(h.text)]
            if len(ys) == len(out):
                for c, y in zip(out, ys, strict=True):
                    c.year = c.year or y
    open_cols = [c for c in out if not c.since_start]
    if any(c.days is None for c in open_cols):
        groups = [d for d in (_days(t, statement) for t in _spans_in(" ".join(context))) if d is not None]
        if len(groups) == 1:
            for c in open_cols:
                c.days = groups[0] if c.days is None else c.days
        elif groups and len(open_cols) % len(groups) == 0 and all(c.days is None for c in open_cols):
            size = len(open_cols) // len(groups)
            for i, c in enumerate(open_cols):
                c.days = groups[i // size]
    return out


def _spans_in(text: str) -> list[str]:
    """The periods a title names, in order: "three and nine months ended" gives three months, then nine."""
    words = "|".join(sorted(list(NUMBER_WORDS) + [str(i) for i in range(1, 54)], key=len, reverse=True))
    m = re.search(rf"\b({words})\s*(?:months?|weeks?)?\s+and\s+({words})\s+(months|weeks)\b", text, re.I)
    if m:
        return [f"{m.group(1)} {m.group(3)}", f"{m.group(2)} {m.group(3)}"]
    found = [x.group(0) for x in SPAN.finditer(text)]
    if not found and (YEARLY.search(text) or QUARTERLY.search(text)):
        found = ["quarter ended" if QUARTERLY.search(text) else "year"]
    return found[:1] if len(set(f.lower() for f in found)) == 1 else found


def _is_annual(form: str) -> bool:
    return form.upper().replace("-", "").startswith("10K")


def _report_years(report_date: date) -> set[int]:
    years = {report_date.year}
    if report_date.month <= 3:
        years.add(report_date.year - 1)  # a year ending in January to March may go by the year it began
    return years


def current(cols: list[Column], form: str, statement: str, report_date: date) -> dict[int, Column]:
    """The columns of the period the report covers: their end within 10 days of its date, or, where the heading
    gives only years, the latest year when it is the report's. A 10-K's flows run a year, a 10-Q's three to nine
    months. Two columns for one period, such as restated and as first reported, give neither, and so do an amount and
    a change or percentage headed by the same period. A column of changes is never given."""
    out = {}
    years = [x.year for x in cols if x.year is not None and not x.since_start]
    if statement != "balance" and _is_annual(form) and all(c.days is None for c in cols):
        # an annual report's statement headed by years alone: each column is a year
        cols = [replace(c, days=365) if c.year is not None else c for c in cols]
    for c in cols:
        if c.days is None or c.since_start:
            continue
        if c.end is not None:
            if abs((c.end - report_date).days) <= 10:
                out[c.col] = c
        elif c.year is not None and c.year == max(years) and c.year in _report_years(report_date):
            out[c.col] = c
    if statement != "balance":
        lo, hi = (330, 390) if _is_annual(form) else (75, 300)
        out = {k: c for k, c in out.items() if lo <= c.days <= hi}
    by_len: dict[int, list[int]] = {}
    for k, c in out.items():
        by_len.setdefault(round(c.days / 30.44), []).append(k)
    return {k: out[k] for ks in by_len.values() if len(ks) == 1 for k in ks if not out[k].change}


# ---- Lines ----


def _norm(label: str) -> str:
    s = label.lower().replace("’", "'").replace("`", "'").replace("–", "-").replace("—", "-")
    s = re.sub(r"\(\s*notes?\s*[\w,\s&-]*\)|\bnotes?\s+\d+[\w,\s&-]*$|\(\s*[a-z1-9]\s*\)$", " ", s)
    s = re.sub(r"[:.$*]+", " ", s)
    return re.sub(r"\s+", " ", s).strip(" -,")


REVENUE_TOTAL = re.compile(
    r"^total\s+(net\s+)?(operating\s+)?(revenues?|sales|net\s+sales|sales\s+and\s+(other\s+)?(operating\s+)?revenues?|"
    r"revenues?\s+and\s+sales)(\s*,?\s*net)?$"
)
REVENUE_ONE = re.compile(
    r"^(net\s+|gross\s+)?(operating\s+)?(revenues?|sales)(\s*,?\s*net)?$|^(net\s+)?sales\s+and\s+(other\s+)?(operating\s+)?"
    r"revenues?$|^revenues?\s*,?\s*net$|^sales\s*,?\s*net$"
)
NET_INCOME = re.compile(
    r"^net\s*\(?\s*(income|loss|earnings|profit)\s*\)?(\s*(and|/)?\s*\(?\s*(income|loss|earnings|profit)\s*\)?)?"
    r"(\s+for\s+the\s+(period|year|quarter))?$"
)
NET_ATTRIB = re.compile(
    r"^net\s*\(?\s*(income|loss|earnings|profit)\s*\)?(\s*\(?\s*(income|loss|earnings|profit)\s*\)?)?\s+"
    r"(attributable|applicable)\s+to\s+(?!non[\s-]?controlling|minority|participating|preferred|common)"
)
# The minority's share of net income, and the owners' share printed after it
MINORITY = re.compile(r"non[\s-]?controlling|minority|non[\s-]?redeemable\s+interest|redeemable\s+interest")
NET_OWNERS = re.compile(
    r"^net\s*\(?\s*(income|loss|earnings|profit)\s*\)?(\s*\(?\s*(income|loss|earnings|profit)\s*\)?)?\s+"
    r"(attributable|applicable|available)\s+to\s+(?!.*(non[\s-]?controlling|minority|participating|preferred))"
)
NOT_ATTRIB = re.compile(
    r"per\s+share|per\s+common|non[\s-]?controlling|minority|preferred|participating|continuing|"
    r"discontinued"
)
PRETAX = re.compile(
    r"before\s+(\(?(provision|benefit)\)?\s*(\(?(provision|benefit)\)?\s*)?(for|from)\s+)?"
    r"(federal\s+)?(income\s+)?tax"
)
NOT_PRETAX = re.compile(
    r"per\s+share|discontinued|cumulative|change\s+in\s+accounting|^(provision|benefit|income\s+tax)|"
    r"comprehensive|^portion"
)
OCF = re.compile(
    r"^net\s+cash\b.*\boperat|^cash\s+(provided|used|generated|flows?)\b.*\boperat|"
    r"^net\s+cash\s+(provided\s+by|from|used\s+in)\s+operations"
)
NOT_OCF = re.compile(r"disc\w*inued|continuing|investing|financing|before\s+changes|before\s+working")
CASH = re.compile(r"^(total\s+)?cash\s+and\s+(cash\s+)?equivalents$|^cash$")
TOTAL_ASSETS = re.compile(r"^total\s+assets$")
TOTAL_LIAB = re.compile(r"^total\s+liabilities$")
BOTTOM = re.compile(r"^total\s+liabilities\s*(,|and|&)\s*.*(equity|deficit|deficiency|capital|net\s+assets)")
EQUITY_PARENT = re.compile(
    r"^total\s+[\w.,&'\- ]*?(stockholders|shareholders|shareowners|share\s+owners|members|"
    r"partners|owners)'?\s*"
    r"\(?(equity|deficit|deficiency|investment)"
)
EQUITY_OWNERS = re.compile(
    r"^total\s+(equity|deficit|\(deficit\)\s+equity|equity\s+\(deficit\)|capital|deficiency)\s+"
    r"(attributable|applicable)\s+to\s+(?!.*(non[\s-]?controlling|minority))"
)
EQUITY_NAMED = re.compile(
    r"^total\s+(?!(stockholders|shareholders)\b)[\w.,&'\- ]+?\s+(equity|deficit|deficiency)"
    r"(\s*\(deficit\))?$"
)
EQUITY_ALL = re.compile(r"^total\s+(equity|\(deficit\)\s+equity|equity\s+\(deficit\)|deficit|capital\s+deficit)$")
NOT_EQUITY = re.compile(r"liabilities|non[\s-]?controlling|minority")
_RETAINED_NAMES = (
    r"retained\s+earnings|accumulated\s+deficit|deficit|retained\s+deficit|(accumulated\s+)?earnings\s+retained|"
    r"reinvested\s+earnings|accumulated\s+earnings|earnings\s+reinvested|accumulated\s+\(deficit\)\s+earnings|"
    r"\(accumulated\s+deficit\)\s+retained\s+earnings|deficit\s+accumulated\s+during\s+(the\s+)?development\s+stage|"
    r"accumulated\s+deficit\s+during\s+(the\s+)?development\s+stage"
)
_RETAINED_AS = r"(\s*\(\s*(accumulated\s+)?deficit\s*\))?(\s*\(\s*retained\s+earnings\s*\))?"
RETAINED = re.compile(rf"^({_RETAINED_NAMES}){_RETAINED_AS}$")
# Retained earnings by the names learned later (LATER_NAMES), read only where the page prints no line RETAINED finds:
# "Accumulated (deficit)", "Deficit accumulated during the exploration stage", "Earnings reinvested in the business",
# and a name RETAINED knows with more words after it, as Microsoft's "Retained deficit, including accumulated other
# comprehensive income of $1,364 and $1,229". Its data files of 2009 and 2010 give that line as its retained earnings
_DEFICIT = r"(deficits?|\(\s*deficits?\s*\))"
_STAGE = r"(the\s+)?(pre-?\s*exploration\s+and\s+exploration|pre-?\s*exploration|exploration|development)\s+stages?"
_INCLUDING = r"(\s*\(\s*including(?:[^()]|\([^()]*\))*\))?"
RETAINED_LATER = re.compile(
    rf"^(({_RETAINED_NAMES}){_RETAINED_AS}|accumulated\s+{_DEFICIT}|retained\s+{_DEFICIT}(\s+(earnings|income))?|"
    r"retained\s+earning|retained\s+income|accumulated\s+retained\s+earnings|retained\s+earnings\s+\(\s*loss\s*\)|"
    r"accumulated\s+loss(es)?|deficit\s+accumulated|"
    r"(retained\s+)?(earnings|income)(\s+\(\s*deficit\s*\))?\s+(reinvested|invested|retained|employed)"
    r"(\s+and\s+employed)?\s+(in|for\s+use\s+in)\s+(the\s+)?business|"
    rf"(accumulated\s+)?(\(\s*deficit\s*\)|deficit|(retained\s+)?earnings(\s+\(\s*deficit\s*\))?){_INCLUDING}\s+"
    rf"(accumulated\s+)?((during|in)\s+{_STAGE}|since\s+(its\s+)?(inception|formation))|"
    r"\(?\s*(retained\s+earnings|accumulated\s+deficit)\s*\)?\s*/\s*\(?\s*(retained\s+earnings|accumulated\s+deficit)\s*\)?)"
    r"(\s*,?\s+(including|net\s+of|since)\b.*|"
    r"\s*-\s*(since\s+(its\s+)?(inception|formation)|(the\s+)?development\s+stage))?$"
)
# A line that is only part of retained earnings: beside one, a line by a name learned later may be the other part.
# Arbitron printed "Net distributions to parent prior to March 30, 2001 spin-off" beside "Retained earnings subsequent
# to spin-off": its retained earnings were the two together, as its data files give them (the fifth reading test)
RETAINED_PART = re.compile(
    r"(before|prior\s+to)\s+(the\s+)?(re-?entering\s+(into\s+)?(the\s+)?)?(development|exploration)\s+stage|"
    r"at\s+formation|distributions\s+in\s+excess|appropriated|spin-?\s*off|distributions\s+to\s+(the\s+)?parent"
)
MEZZANINE = re.compile(r"minority\s+interest|non[\s-]?controlling\s+interest|redeemable|temporary\s+equity")
MINORITY_LINE = re.compile(r"\bminority\b|non[\s-]?controlling")
WITH_MORE = re.compile(r"liabilit|\band\b|&|deferred|\bother\b|credits?\b|reserves?\b|preferred|debt|payable")
EQUITY_START = re.compile(
    r"^(stockholders|shareholders|shareowners)'?\s*(equity|deficit)|^common\s+stock|"
    r"^preferred\s+stock|^(series|class)\s+\w+|^additional\s+paid|^capital\s+stock|^equity$|"
    r"^stockholders|^shareholders"
)
EPS_WORDS = re.compile(r"per\s+(common\s+|ordinary\s+)?share|per\s+unit|\beps\b|earnings\s+\(loss\)\s+per|loss\s+per")
BASIC = re.compile(r"\bbasic\b|\bprimary\b")
DILUTED = re.compile(r"\bdiluted?\b|assuming\s+dilution|fully\s+diluted")
WEIGHTED = re.compile(
    r"weighted|average\s+(number\s+of\s+)?(common\s+|ordinary\s+)?shares|shares\s+used|"
    r"average\s+shares|shares\s+outstanding"
)
NOT_EPS = re.compile(
    r"continuing|discontinued|extraordinary|cumulative|accounting\s+change|before|pro\s*forma|"
    r"dividend|class\s+[b-z]\b|preferred|operations$|participating"
)


# The income statement's other lines (INCOME_LINES): each the one line on the page that is the number the clean layer
# reads under that name from a data file. Two lines that could be it, or the parts of one with no total, give none
COST = re.compile(
    r"^(total\s+)?costs?\s+of\s+(net\s+)?(revenues?|sales|goods\s+sold|products?\s+sold|products|services|"
    r"goods\s+and\s+services(\s+sold)?|products\s+and\s+services(\s+sold)?|sales\s+and\s+services|"
    r"revenues?\s+and\s+sales|merchandise\s+sold)(\s*,?\s*net)?$"
)
COST_ANY = re.compile(r"^(total\s+)?costs?\s+of\b")
# costs that leave depreciation out are not the cost of revenue: OGE Energy's page of 2009 prints "Total cost of goods
# sold" under the heading "COST OF GOODS SOLD (exclusive of depreciation and amortization shown below)", the third
# reading test's one miss. Read in a cost line's own name and in the heading above it
NO_DEPRECIATION = re.compile(r"\b(exclusive\s+of|exclud(e|es|ing))\b[^()]*\bdepreciation")
GROSS = re.compile(
    r"^gross\s*\(?\s*(profit|margin|income|loss)\s*\)?(\s*\(?\s*(profit|margin|income|loss|deficit)\s*\)?)?$"
)
RESEARCH = re.compile(r"^(total\s+)?research\s+(and|&)\s+development(\s+(expenses?|costs?))?$")
RESEARCH_ANY = re.compile(r"research\s+(and|&)\s+development")
RESEARCH_OTHER = re.compile(r"in[\s-]process|acquired|purchased")
SGA = re.compile(
    r"^(total\s+)?((selling|sales|marketing)\s*,?\s*(general\s*,?\s*)?(and|&)?\s*administrative|"
    r"(selling|sales)\s*,?\s*administrative\s*,?\s*(and|&)\s*general|"
    r"general\s*,?\s*selling\s*,?\s*(and|&)\s*administrative)(\s+(expenses?|costs?))?$"
)
# the parts of selling, general and administrative costs: exactly one line of each, where no total is printed
SELLING = re.compile(
    r"^(selling|(selling|sales)\s*(and|&)\s*marketing|marketing\s*(and|&)\s*(selling|sales))(\s+(expenses?|costs?))?$"
)
SELLING_ANY = re.compile(r"^(selling|sales\s*(and|&)\s*marketing|marketing)\b")
ADMIN = re.compile(r"^(general\s*(and|&)\s*administrative|administrative\s*(and|&)\s*general)(\s+(expenses?|costs?))?$")
ADMIN_ANY = re.compile(r"^(general\s*(and|&)\s*administrative|administrative)\b")
# the parts of the cost of revenue: exactly one line of each, and no other cost line, where no total is printed
COST_GOODS = re.compile(
    r"^costs?\s+of\s+(goods(\s+sold)?|products?(\s+sold)?|products?\s+(revenues?|sales)|merchandise(\s+sold)?)"
    r"(\s*,?\s*net)?$"
)
COST_SERVICES = re.compile(
    r"^costs?\s+of\s+(services?|services?\s+(revenues?|sales|sold|provided|rendered))(\s*,?\s*net)?$"
)
OPEX = re.compile(r"^total\s+operating\s+expenses$|^operating\s+expenses\s*,?\s*total$")
OPERATING = re.compile(
    r"^operating\s*\(?\s*(income|profit|loss|earnings)\s*\)?(\s*\(?\s*(income|profit|loss|earnings)\s*\)?)?$|"
    r"^\(?\s*(income|loss|earnings|profit)\s*\)?(\s*\(?\s*(income|loss|earnings|profit)\s*\)?)?\s+from\s+operations$"
)
INTEREST = re.compile(
    r"^interest\s+expenses?(\s*,?\s*net\s+of\s+(amounts?\s+|interest\s+)?capitalized(\s+interest)?)?$"
)
INTEREST_TOTAL = re.compile(r"^total\s+interest\s+expenses?$")
INTEREST_ANY = re.compile(r"^interest\s+expense")
TAX = re.compile(
    r"^(provision|benefit|\(benefit\)|\(provision\))\s*(\(?\s*(for|from)?\s*(benefit|provision)\s*\)?\s*)?"
    r"(for|from)\s+(federal\s+(and\s+state\s+)?)?(income\s+)?tax(es)?$|"
    r"^(federal\s+(and\s+state\s+)?)?income\s+tax(es)?(\s+(expense|provision|benefit))?"
    r"(\s*\(?\s*(benefit|expense|provision|credit)\s*\)?)?$|"
    r"^income\s+tax(es)?\s+\(?\s*(benefit|expense|provision)\s*\)?(\s+(expense|benefit|provision))?$|"
    r"^taxes\s+on\s+income$"
)
TAX_TOTAL = re.compile(
    r"^total\s+(provision\s+for\s+)?income\s+tax(es)?(\s+(expense|provision))?(\s*\(\s*benefit\s*\))?$"
)


@dataclass
class Pick:
    row: Row
    how: str
    name: str  # the words that say how to read its sign: the line's name with its heading


def _first(rows: list[Row], pattern: re.Pattern, exclude: re.Pattern | None = None) -> Row | None:
    for r in rows:
        s = _norm(r.label)
        if pattern.search(s) and not (exclude and exclude.search(s)):
            return r
    return None


def _all(rows: list[Row], pattern: re.Pattern, exclude: re.Pattern | None = None) -> list[Row]:
    return [r for r in rows if pattern.search(_norm(r.label)) and not (exclude and exclude.search(_norm(r.label)))]


def pick_income(rows: list[Row]) -> dict[str, Pick]:
    out: dict[str, Pick] = {}
    totals = _all(rows, REVENUE_TOTAL)
    ones = _all(rows, REVENUE_ONE)
    if totals:
        out["revenue"] = Pick(totals[0], "total", totals[0].label)
    elif len(ones) == 1:
        nxt = next((r for r in rows if r.index > ones[0].index), None)
        if not (nxt and not _norm(nxt.label) and nxt.values):  # a nameless total below it: the line is a part
            out["revenue"] = Pick(ones[0], "one", ones[0].label)
    ni = _first(rows, NET_INCOME)
    if ni:
        out["net_income"] = Pick(ni, "net", ni.label)
        after = [r for r in rows if r.index > ni.index][:6]
        minority = next((r for r in after if MINORITY.search(_norm(r.label))), None)
        if minority:
            owners = next((r for r in after if r.index > minority.index and NET_OWNERS.search(_norm(r.label))), None)
            between = [r for r in after if ni.index < r.index < (owners.index if owners else 0)]
            if owners and not any(re.search(r"preferred|dividend", _norm(r.label)) for r in between):
                out["net_income"] = Pick(owners, "owners' share", owners.label)
            else:
                del out["net_income"]  # the owners' share is not printed plainly: no figure
        else:
            # "Net (loss) income attributable to Books-A-Million, Inc." a line or two below: the owners' share
            owners = next(
                (
                    r
                    for r in after[:3]
                    if NET_OWNERS.search(_norm(r.label))
                    and re.search(r"attributable", _norm(r.label))
                    and not re.search(r"\bcommon\b|preferred|available|per\s+share", _norm(r.label))
                ),
                None,
            )
            between = [r for r in after if ni.index < r.index < (owners.index if owners else 0)]
            if owners and not any(re.search(r"preferred|dividend", _norm(r.label)) for r in between):
                out["net_income"] = Pick(owners, "owners' share", owners.label)
    else:
        owners = _first(rows, NET_OWNERS, NOT_ATTRIB)
        if owners and re.search(r"attributable", _norm(owners.label)):
            out["net_income"] = Pick(owners, "owners' share", owners.label)
    pts = _all(rows, PRETAX, NOT_PRETAX)
    totals = [r for r in pts if re.match(r"(total|consolidated)\b", _norm(r.label))]
    pt = totals[0] if len(totals) == 1 else (pts[0] if pts else None)
    if pt:
        out["pretax_income"] = Pick(pt, "pretax", pt.label)
    out.update(_pick_per_share(rows))
    out.update(_pick_income_lines(rows, out))
    return out


def _only(rows: list[Row], pattern: re.Pattern, near: re.Pattern | None = None) -> Row | None:
    """The one line a pattern names, or none: none when two lines match, or another line near its name stands beside
    it, a part of the same number such as "Interest expense - related party"."""
    found = _all(rows, pattern)
    if len(found) != 1:
        return None
    if near and any(near.search(_norm(r.label)) for r in rows if r is not found[0]):
        return None
    return found[0]


def _pick_income_lines(rows: list[Row], core: dict[str, Pick]) -> dict[str, Pick]:
    """The income statement's other lines (INCOME_LINES), each where the page prints it as one line. Only adds:
    the core figures' picks (core) stay as they are, and give the lines their checks (checked)."""
    out: dict[str, Pick] = {}
    costs = [r for r in rows if COST_ANY.search(_norm(r.label))]
    totals = [r for r in costs if _norm(r.label).startswith("total") and COST.search(_norm(r.label))]
    if any(NO_DEPRECIATION.search(_norm(f"{r.heading} {r.label}")) for r in costs):
        pass  # the costs leave depreciation out: no cost of revenue
    elif len(totals) == 1:
        out["cost_of_revenue"] = Pick(totals[0], "total", totals[0].label)
    elif len(costs) == 1 and COST.search(_norm(costs[0].label)):
        out["cost_of_revenue"] = Pick(costs[0], "one", costs[0].label)
    elif not totals and len(costs) == 2:  # the cost of goods and the cost of services, added (checked)
        goods = [r for r in costs if COST_GOODS.search(_norm(r.label))]
        services = [r for r in costs if COST_SERVICES.search(_norm(r.label))]
        if len(goods) == 1 and len(services) == 1:
            out["_cost_goods"] = Pick(goods[0], "goods", goods[0].label)
            out["_cost_services"] = Pick(services[0], "services", services[0].label)
    gross = _only(rows, GROSS)
    if gross:
        out["gross_profit"] = Pick(gross, "gross", gross.label)
    research = [r for r in rows if RESEARCH_ANY.search(_norm(r.label)) and not RESEARCH_OTHER.search(_norm(r.label))]
    if len(research) == 1 and RESEARCH.search(_norm(research[0].label)):
        out["research_and_development"] = Pick(research[0], "research", research[0].label)
    sga = _only(rows, SGA)
    if sga:
        out["selling_general_admin"] = Pick(sga, "selling, general and admin", sga.label)
    elif not _all(rows, SGA):  # no total: selling and general and administrative, added (checked)
        selling = [r for r in rows if SELLING_ANY.search(_norm(r.label))]
        admin = [r for r in rows if ADMIN_ANY.search(_norm(r.label))]
        if (
            len(selling) == 1
            and len(admin) == 1
            and SELLING.search(_norm(selling[0].label))
            and ADMIN.search(_norm(admin[0].label))
        ):
            out["_selling"] = Pick(selling[0], "selling", selling[0].label)
            out["_admin"] = Pick(admin[0], "admin", admin[0].label)
    operating = _only(rows, OPERATING)
    if operating:
        out["operating_income"] = Pick(operating, "operating", operating.label)
    # operating expenses without the cost of revenue (OperatingExpenses): the total printed below gross profit, and
    # above operating income
    opex = _only(rows, OPEX)
    if opex and gross and gross.index < opex.index and (not operating or opex.index < operating.index):
        out["operating_expenses"] = Pick(opex, "total", opex.label)
    interest = _only(rows, INTEREST_TOTAL)
    if interest:
        out["interest_expense"] = Pick(interest, "total", interest.label)
    else:
        interest = _only(rows, INTEREST, INTEREST_ANY)
        if interest:
            out["interest_expense"] = Pick(interest, "one", interest.label)
    # income tax below pretax income: its sign comes from the two lines around it (checked)
    tax = _only(rows, TAX_TOTAL) or _only(rows, TAX)
    pretax = core.get("pretax_income")
    after = next((r for r in rows if tax and r.index > tax.index), None)
    if tax and pretax and pretax.row.index < tax.index and after:
        out["income_tax"] = Pick(tax, "tax", tax.label)
        out["_after_tax"] = Pick(after, "after tax", after.label)
    return out


def _pick_per_share(rows: list[Row]) -> dict[str, Pick]:
    """Earnings per share and average shares, basic and diluted. A line's name is read with the heading above it:
    "Basic" under "Net income per share", "Net income" under "Basic earnings per share"."""
    eps_rows, share_rows = [], []
    for r in rows:
        s = _norm(r.label)
        head = _norm(r.heading)
        if BASIC.search(s) or DILUTED.search(s):  # the line's own name says which: "Basic" under "Basic and diluted"
            head = DILUTED.sub(" ", BASIC.sub(" ", head))
        full = f"{head} {s}".strip()
        small = all(abs(v.val) < 1000 for v in r.values) and any(v.decimals >= 2 for v in r.values)
        if small and not WEIGHTED.search(s) and (EPS_WORDS.search(full) or BASIC.search(s) or DILUTED.search(s)):
            eps_rows.append((r, full))
        elif (
            not small
            and not EPS_WORDS.search(s)
            and (WEIGHTED.search(full))
            and (WEIGHTED.search(s) or BASIC.search(s) or DILUTED.search(s))
        ):
            share_rows.append((r, full))
    out = {}
    out.update(_choose(eps_rows, ("eps_basic", "eps_diluted"), NOT_EPS, plain_ok=True))
    plain = [(r, s) for r, s in share_rows if not BASIC.search(s) and not DILUTED.search(s)]
    if (
        len(plain) == 1
        and len(share_rows) == 1
        and out.get("eps_basic")
        and out["eps_basic"].how
        in (
            "basic and diluted",
            "per share",
        )
    ):
        # one average count beside one earnings per share for basic and diluted: the count is both
        r, words = plain[0]
        share_rows = [(r, f"{words} basic and diluted")]
    out.update(
        _choose(
            share_rows,
            ("shares_basic_average", "shares_diluted_average"),
            re.compile(r"pro\s*forma|class\s+[b-z]\b|preferred|participating"),
            plain_ok=False,
        )
    )
    return out


def _choose(found: list[tuple[Row, str]], names: tuple[str, str], exclude: re.Pattern, plain_ok: bool) -> dict:
    out = {}
    ok = [(r, s) for r, s in found if not exclude.search(s)]
    basic = [(r, s) for r, s in ok if BASIC.search(s) and not DILUTED.search(s)]
    diluted = [(r, s) for r, s in ok if DILUTED.search(s) and not BASIC.search(s)]
    both = [(r, s) for r, s in ok if BASIC.search(s) and DILUTED.search(s)]
    plain = [(r, s) for r, s in ok if not BASIC.search(s) and not DILUTED.search(s)]
    if len(basic) == 1:
        out[names[0]] = Pick(basic[0][0], "basic", basic[0][1])
    if len(diluted) == 1:
        out[names[1]] = Pick(diluted[0][0], "diluted", diluted[0][1])
    if len(both) == 1 and not basic and not diluted:
        out[names[0]] = out[names[1]] = Pick(both[0][0], "basic and diluted", both[0][1])
    if plain_ok and not basic and not diluted and not both and len(plain) == 1:
        out[names[0]] = Pick(plain[0][0], "per share", plain[0][1])
    return out


def pick_balance(rows: list[Row]) -> dict[str, Pick]:
    out: dict[str, Pick] = {}
    for name, pattern, exclude in (
        ("cash", CASH, None),
        ("total_assets", TOTAL_ASSETS, None),
        ("total_liabilities", TOTAL_LIAB, None),
        ("retained_earnings", RETAINED, None),
    ):
        found = _all(rows, pattern, exclude)
        if found:
            out[name] = Pick(found[0], name, found[0].label)
    if "retained_earnings" not in out:
        # by a name learned later: one line alone, and no line that is part of it
        later = _all(rows, RETAINED_LATER)
        if len({_norm(r.label) for r in later}) == 1 and not _all(rows, RETAINED_PART):
            out["retained_earnings"] = Pick(later[0], LATER_NAME, later[0].label)
    parent = (
        _first(rows, EQUITY_PARENT, NOT_EQUITY) or _first(rows, EQUITY_OWNERS) or _first(rows, EQUITY_NAMED, NOT_EQUITY)
    )
    whole = _first(rows, EQUITY_ALL, NOT_EQUITY)
    if parent and not EQUITY_OWNERS.search(_norm(parent.label)):
        # "Total shareowners' equity" just below the noncontrolling interests holds them: it is the whole
        above = [r for r in rows if r.index < parent.index][-1:]
        if above and MINORITY.search(_norm(above[0].label)):
            whole, parent = parent, None
    if whole and not parent:
        # "Baker Hughes members' equity", "Noncontrolling interests", "Total equity": the line above the minority's
        # is the owners' total
        above = [r for r in rows if r.index < whole.index][-2:]
        if (
            len(above) == 2
            and MINORITY.search(_norm(above[1].label))
            and re.search(r"(equity|deficit|deficiency|capital)(\s*\(deficit\))?$", _norm(above[0].label))
        ):
            parent = above[0]
    minority_in_equity = whole is not None and any(
        MINORITY.search(_norm(r.label)) and r.index < whole.index and (not parent or r.index > parent.index)
        for r in rows[-12:]
    )
    if parent:
        out["equity"] = Pick(parent, "equity", parent.label)
    elif whole and not minority_in_equity:
        out["equity"] = Pick(whole, "equity", whole.label)
    common = _all(rows, COMMON)
    if len(common) == 1:
        out["_common"] = Pick(common[0], "common", common[0].label)
    bottom = _first(rows, BOTTOM)
    if not bottom and "total_assets" not in out and (pair := _unlabeled_totals(rows)):
        out["total_assets"] = Pick(pair[0], "total_assets", "total assets, unlabeled")
        bottom = pair[1]
    if bottom:
        out["_bottom"] = Pick(bottom, "bottom", bottom.label)
        # what the bottom line holds besides liabilities: all of equity, and the lines between the two
        if whole and whole.index < bottom.index:
            out["_equity_all"] = Pick(whole, "equity", whole.label)
        elif parent and parent.index < bottom.index:
            out["_equity_all"] = Pick(parent, "equity", parent.label)
            for r in rows:
                if parent.index < r.index < bottom.index and MEZZANINE.search(_norm(r.label)):
                    out[f"_between_{r.index}"] = Pick(r, "after equity", r.label)
        # where equity starts: its first line, or the first under a heading such as "Common stock, $.01 par value:"
        start = next(
            (r.index for r in rows if EQUITY_START.search(_norm(r.label)) or EQUITY_START.search(_norm(r.heading))),
            None,
        )
        liab = [r.index for r in rows if "liabilit" in _norm(r.label) and r.index < bottom.index]
        if start is not None and liab:
            for r in rows:
                if (
                    max(liab) < r.index < start
                    and MEZZANINE.search(_norm(r.label))
                    and "liabilit" not in _norm(r.label)
                ):
                    out[f"_between_{r.index}"] = Pick(r, "between", r.label)
        # minority interest printed among the liabilities comes off too, as the clean layer takes the minority's
        # line off the bottom line wherever it stands. A line there that adds it to something else leaves no total,
        # unless it is a total over the minority's own line above.
        assets = out["total_assets"].row.index if "total_assets" in out else -1
        own = False
        for r in rows:
            s = _norm(r.label)
            if start is None or not assets < r.index < start or not MINORITY_LINE.search(s):
                continue
            if not WITH_MORE.search(s):
                out[f"_between_{r.index}"] = Pick(r, "minority", r.label)
                own = True
            elif s.startswith("total") and own:
                continue
            elif "liabilit" in s or (liab and r.index < max(liab)):
                out[f"_mixed_{r.index}"] = Pick(r, "minority with more", r.label)
    out.update(_pick_balance_lines(rows))
    return out


def _unlabeled_totals(rows: list[Row]) -> tuple[Row, Row] | None:
    """Total assets and the bottom line when a balance sheet prints them with no name: the last nameless line
    before the liabilities, and the last line, nameless too, with the same figures."""
    blank = [r for r in rows if not _norm(r.label) and r.values]
    liab = next((r.index for r in rows if "liabilit" in _norm(f"{r.heading} {r.label}")), None)
    if len(blank) < 2 or blank[-1] is not rows[-1] or liab is None or blank[0].index > liab:
        return None
    first, last = [r for r in blank if r.index < liab][-1], blank[-1]
    if [(v.col, v.val) for v in first.values] != [(v.col, v.val) for v in last.values]:
        return None
    return first, last


COMMON = re.compile(r"^(class\s+a\s+)?common\s+(stock|shares)|^capital\s+stock|^common\s+units|^ordinary\s+shares")
COUNT = r"(\d{1,3}(?:,\d{3})+|\d{4,})"


def outstanding_counts(label: str) -> list[tuple[int, date | None, int | None]]:
    """The share counts a common stock line says are outstanding, as printed, in order, each with the date or year
    the line ties it to: "issued and outstanding 3,978,348 and 3,620,000 shares at June 30, 2010 and December 31,
    2009, respectively" gives both with their dates; "14,373,185 issued and 14,349,635 outstanding at September 30,
    2016 and 13,572,989 issued and 13,566,050 outstanding at December 31, 2015" gives the two outstanding. Issued and
    authorized counts, par values and years are not counts. One class of several is not read."""
    text = label.lower().replace("’", "'")
    if re.search(r"\bclass\b|\bseries\b", text):
        return []
    text = re.sub(r"\$\s*[\d.,]+|\b\d+(\.\d+)?\s*(cents?|par)\b", " ", text)
    pair = COUNT + r"(?:\s+(?:and|&)\s+" + COUNT + r")?"
    found: list[tuple[int, list[int]]] = []
    for m in re.finditer(r"outstanding", text):
        before = re.search(
            pair + r"\s+(?:shares?\s+)?(?:of\s+common\s+stock\s+)?(?:issued\s+and\s+)?$",
            text[max(0, m.start() - 60) : m.start()],
        )
        after = re.match(r"\s*(?:shares?\s*)?[:,–—-]?\s*" + pair, text[m.end() : m.end() + 60])
        hit = before or after
        if hit:
            counts = [int(g.replace(",", "")) for g in hit.groups() if g]
            found.append((m.end(), [c for c in counts if not 1900 <= c <= 2100]))
    found = [(at, cs) for at, cs in found if cs]
    if not found:
        return []

    def dates_after(at: int, n: int) -> list[date]:
        out = []
        for d in DATE.finditer(text[at : at + 120]):
            if d.group(3):
                try:
                    out.append(date(int(d.group(3)), MONTHS[d.group(1).lower()], int(d.group(2))))
                except ValueError:
                    pass
        return out[:n]

    if len(found) == 1 and len(found[0][1]) == 2:
        at, counts = found[0]
        days = dates_after(at, 2)
        if len(days) == 2:
            return [(counts[0], days[0], None), (counts[1], days[1], None)]
        years = [int(y) for y in YEAR.findall(text[at : at + 120])]
        if "respectively" in text and len(years) >= 2 and years[0] != years[1]:
            return [(counts[0], None, years[0]), (counts[1], None, years[1])]
        return [(counts[0], None, None), (counts[1], None, None)]
    if all(len(cs) == 1 for _, cs in found) and len(found) <= 2:
        out = []
        for at, cs in found:
            days = dates_after(at, 1)
            out.append((cs[0], days[0] if days else None, None))
        return out
    return []


def pick_cash(rows: list[Row]) -> dict[str, Pick]:
    out: dict[str, Pick] = {}
    # "Cash flows from operating activities:" heads the section; a number on it is the first line's, not the total
    totals = [
        r
        for r in _all(rows, OCF, NOT_OCF)
        if not re.match(r"^cash\s+flows?\s+(from|provided)", _norm(r.label)) or not r.label.rstrip().endswith(":")
    ]
    totals = [r for r in totals if not re.search(r"disc\w*inued", _norm(r.heading))]  # under "discontinued operations"
    nets = [r for r in totals if _norm(r.label).startswith("net")]
    totals = nets or totals
    if totals:
        out["operating_cash_flow"] = Pick(totals[0], "total", totals[0].label)
    else:
        cont = [
            r
            for r in _all(rows, OCF, re.compile(r"discontinued|investing|financing"))
            if "continuing" in _norm(r.label)
        ]
        if len(cont) == 1:
            out["operating_cash_flow"] = Pick(cont[0], "continuing", cont[0].label)
    ni = _first(rows, NET_INCOME)
    if ni:
        out["_net_income"] = Pick(ni, "net", ni.label)
    ends = [r for r in rows if END_CASH.search(_norm(r.label)) and CASH_WORD.search(_norm(f"{r.heading} {r.label}"))]
    if len({_norm(r.label) for r in ends}) == 1:
        out["_end_cash"] = Pick(ends[0], "end cash", ends[0].label)
    out.update(_pick_cash_lines(rows, out["operating_cash_flow"].row if "operating_cash_flow" in out else None))
    return out


# The cash a cash flow statement ends its period with: "Cash and cash equivalents at end of year", or "End of year"
# under "Cash and cash equivalents:". Not the cash it starts with, nor restricted cash beside it
END_CASH = re.compile(r"^(?!.*(begin|restricted)).*(\bend\s+of\b|\bending\b)")
CASH_WORD = re.compile(r"(?<!non-)(?<!non )\bcash\b")


# ---- More lines of the balance sheet and the cash flow statement ----

# What may follow a line's name and leave it the same line: "net", "less allowance of $1,234", "at fair value"
TAIL = (
    r"(\s*[,-]?\s*(net|current|less\b.*|net\s+of\b.*|at\s+(cost|fair|market|lower|estimated)\b.*|\(.*|"
    r"available[\s-]+for[\s-]+sale|excluding\b.*|after\b.*))?$"
)
TOTAL_CURRENT_ASSETS = re.compile(r"^total\s+current\s+assets$")
TOTAL_CURRENT_LIAB = re.compile(r"^total\s+current\s+liabilities$")
CURRENT_ASSETS_HEAD = re.compile(r"\bcurrent\s+assets\b")
CURRENT_LIAB_HEAD = re.compile(r"\bcurrent\s+liabilities\b")
# Lines that mark the current assets as not first, or the current liabilities as not just after total assets
NOT_CURRENT_ASSETS = re.compile(
    r"property|plant|equipment|utility|investments?\s+in\b|non[\s-]?current|^total\s+(property|plant|utility|"
    r"investments|other\s+assets)"
)
NOT_CURRENT_LIAB = re.compile(r"equity|capitali[sz]ation|preferred|common\s+stock|^long[\s-]*term|^total\s+(?!current)")
SHORT_TERM_INVESTMENTS = re.compile(
    r"^(short[\s-]*term\s+(investments?|marketable\s+securities|investment\s+securities)|marketable\s+securities|"
    r"investments?\s*,\s*short[\s-]*term)" + TAIL
)
ACCOUNTS_RECEIVABLE = re.compile(
    r"^((trade\s+)?accounts?\s+receivables?(\s*[,-]\s*trade)?|trade\s+receivables?|receivables?\s*[,-]\s*trade)" + TAIL
)
RECEIVABLES = re.compile(r"^receivables?" + TAIL)
INVENTORY = re.compile(r"^(total\s+)?(merchandise\s+)?inventor(y|ies)" + TAIL)
GOODWILL = re.compile(r"^goodwill" + TAIL)
INTANGIBLES = re.compile(
    r"^((other|identifiable|purchased|acquired|amortizable|amortizing|finite[\s-]*lived|definite[\s-]*lived)\s+)?"
    r"(intangible\s+assets?|intangibles)" + TAIL
)
# Another intangible asset on a line of its own: then an intangibles line is only a part of them, as UniFirst's "Other
# intangible assets, net" beside its customer contracts
INTANGIBLE_LIKE = re.compile(
    r"intangible|trademark|trade\s*names?|brand|licen[cs]e|customer|patent|franchise|contracts?\b|relationship|"
    r"technolog|copyright|broadcast|spectrum|rights\b|software"
)
ACCOUNTS_PAYABLE = re.compile(
    r"^((trade\s+)?accounts\s+payable(\s*[,-]\s*trade)?|trade\s+(accounts\s+)?payables?)" + TAIL
)
# Property, plant and equipment net of depreciation: the line says net, or less the accumulated depreciation
PPE_NAME = (
    r"((property|properties)\s*,?\s*(plant\s*,?\s*)?(and|&)\s*equipment|plant\s+(and|&)\s+equipment|"
    r"premises\s+(and|&)\s+equipment|fixed\s+assets)"
)
PPE_NET = re.compile(
    rf"^(total\s+)?{PPE_NAME}(\s*[,-]?\s*at\s+cost)?\s*[,-]?\s*(net|less\b.*accumulated.*|net\s+of\b.*accumulated.*)$"
    rf"|^(total\s+)?net\s+{PPE_NAME}$"
)
# Current debt by the clean layer's names, in their order: all of it, the long-term debt due within the year, the
# short-term borrowings
DEBT_CURRENT = re.compile(
    r"^((short[\s-]*term\s+(debt|borrowings?)|notes\s+payable)\s*(,|and|&)\s*(the\s+)?current\s+(portion|maturities|"
    r"installments)\s+of\s+long[\s-]*term\s+(debt|borrowings)|current\s+(portion|maturities|installments)\s+of\s+"
    r"long[\s-]*term\s+(debt|borrowings)\s*(,|and|&)\s*(short[\s-]*term\s+(debt|borrowings?)|notes\s+payable)|"
    r"current\s+debt|debt\s+due\s+within\s+one\s+year)$"
)
LONG_TERM_DEBT_CURRENT = re.compile(
    r"^(current\s+(portion|maturities|installments)\s*(of|on|[,-])?\s*long[\s-]*term\s+(debt|borrowings)|"
    r"long[\s-]*term\s+debt\s*[,-]?\s*(current\s+portion|current\s+maturities|due\s+within\s+one\s+year|current))$"
)
SHORT_TERM_BORROWINGS = re.compile(r"^short[\s-]*term\s+(debt|borrowings?)$")
# Any line that may be long-term debt due within the year, which the clean layer reads before short-term borrowings.
# Leases are a number of their own
DUE_WITHIN_YEAR = re.compile(
    r"^(?!.*\blease)(?=.*(current\s+(portion|maturities|maturity|installments?)|long[\s-]*term\s+(debt|borrowings|"
    r"obligations|notes)|due\s+within\s+one\s+year))"
)
LONG_TERM_DEBT = re.compile(
    r"^long[\s-]*term\s+(debt|borrowings)(\s+(and|&)\s+capital\s+lease\s+obligations)?"
    r"(\s*[,-]?\s*(net|noncurrent|non-current(\s+portion)?|less\b.*|net\s+of\b.*|excluding\b.*|due\s+after\b.*|"
    r"\(.*))?$"
)
INVESTING = re.compile(
    r"^net\s+cash\b.*\binvesting|^cash\s+(provided|used|generated|flows?)\b.*\binvesting|"
    r"^net\s+cash\s+(provided\s+by|from|used\s+in)\s+investing"
)
FINANCING = re.compile(
    r"^net\s+cash\b.*\bfinancing|^cash\s+(provided|used|generated|flows?)\b.*\bfinancing|"
    r"^net\s+cash\s+(provided\s+by|from|used\s+in)\s+financing"
)
# A part of the investing or financing lines, not their total: "exclusive of vehicle programs"
NOT_INVESTING = re.compile(r"operat|financing|before|exclusive|excluding|except|other\s+than")
NOT_FINANCING = re.compile(r"operat|investing|before|exclusive|excluding|except|other\s+than")
DEPRECIATION_AMORTIZATION = re.compile(
    r"^(depreciation\s*,\s*depletion\s*,?\s*(and|&)\s*amortization|depreciation\s*(and|&)\s*amortization|"
    r"depreciation\s*,\s*amortization\s*,?\s*(and|&)\s*(depletion|accretion)|depletion\s*,\s*depreciation\s*,?\s*"
    r"(and|&)\s*amortization|depreciation\s*,\s*depletion\s*,\s*amortization\s*,?\s*(and|&)\s*accretion)"
    r"(\s+(expense|charges?))?$"
)
DEPRECIATION = re.compile(r"^depreciation(\s+(expense|charges?))?$")
STOCK_COMPENSATION = re.compile(
    r"^(non[\s-]?cash\s+)?(stock|share|equity)[\s-]*(based\s+)?(compensation|comp)(\s+(expense|costs?|charges?))?$"
)
CAPEX = re.compile(
    r"^(capital\s+expenditures?(\s+for\s+property\s*,?\s*(plant\s*,?\s*)?(and|&)\s*equipment)?|"
    r"(purchases?|additions?|acquisitions?|expenditures?|payments?|investments?)\s+(of|to|for|in)\s+"
    rf"{PPE_NAME})(\s*\(.*)?$"
)
DIVIDENDS = re.compile(
    r"^((cash\s+)?dividends?(\s+paid)?(\s+(to|on)\s+(common\s+)?(stockholders|shareholders|shareowners|common\s+"
    r"(stock|shares)))?|(payments?|payment)\s+of\s+(cash\s+)?dividends?(\s+(to|on)\s+(common\s+)?(stockholders|"
    r"shareholders|shareowners|common\s+(stock|shares)))?|(cash\s+)?dividends\s+paid\s+on\s+common\s+(stock|shares))$"
)
BUYBACKS = re.compile(
    r"^((purchases?|repurchases?|acquisitions?|payments?\s+for\s+(the\s+)?(repurchase|purchase)s?)\s+of\s+"
    r"(common\s+(stock|shares)|treasury\s+(stock|shares)|(company|capital)\s+stock|shares\s+of\s+common\s+stock)"
    r"(\s+(for|into)\s+(the\s+)?treasury)?|(common|treasury)\s+(stock|shares)\s+(repurchased|purchased|acquired)|"
    r"treasury\s+(stock|shares)\s+(purchases?|repurchases?))$"
)


def _part(rows: list[Row], total: Row | None, head: re.Pattern, not_in: re.Pattern, after: int = -1) -> list[Row]:
    """The lines of one part of a balance sheet, above its total: from the first line headed by its name, or else
    every line from after `after` when none of them shows another part among them."""
    if total is None:
        return []
    above = [r for r in rows if after < r.index < total.index]
    first = next((r for r in above if head.search(_norm(r.heading))), None)
    if first is not None:
        return [r for r in above if r.index >= first.index]
    return [] if any(not_in.search(_norm(r.label)) for r in above) else above


def _pick_balance_lines(rows: list[Row]) -> dict[str, Pick]:
    """The balance sheet's other lines (BALANCE_LINES), each where one line plainly is it. The current assets' lines
    only above their total, and the current liabilities' too; property, goodwill and intangibles above total assets;
    long-term debt below it, outside the current liabilities. Only adds: the core figures' picks stay as they are."""
    out: dict[str, Pick] = {}
    assets = _only(rows, TOTAL_ASSETS)
    current_assets = _only(rows, TOTAL_CURRENT_ASSETS)
    current_liab = _only(rows, TOTAL_CURRENT_LIAB)
    if current_assets:
        out["current_assets"] = Pick(current_assets, "current_assets", current_assets.label)
    if current_liab:
        out["current_liabilities"] = Pick(current_liab, "current_liabilities", current_liab.label)
    in_assets = _part(rows, current_assets, CURRENT_ASSETS_HEAD, NOT_CURRENT_ASSETS)
    for name, pattern in (
        ("short_term_investments", SHORT_TERM_INVESTMENTS),
        ("inventory", INVENTORY),
    ):
        if row := _only(in_assets, pattern):
            out[name] = Pick(row, name, row.label)
    receivable = _only(in_assets, ACCOUNTS_RECEIVABLE)
    if receivable is None and not _all(in_assets, ACCOUNTS_RECEIVABLE):
        receivable = _only(in_assets, RECEIVABLES)
    if receivable:
        out["receivables"] = Pick(receivable, "receivables", receivable.label)
    if assets:
        above = [r for r in rows if r.index < assets.index]
        for name, pattern in (("property_plant_equipment", PPE_NET), ("goodwill", GOODWILL)):
            if row := _only(above, pattern):
                out[name] = Pick(row, name, row.label)
        intangibles = _only(above, INTANGIBLES)
        later = [r for r in above if not current_assets or r.index > current_assets.index]
        others = [r for r in later if r is not intangibles and not GOODWILL.search(_norm(r.label))]
        if intangibles and not any(INTANGIBLE_LIKE.search(_norm(r.label)) for r in others):
            out["intangibles"] = Pick(intangibles, "intangibles", intangibles.label)
    in_liab = _part(rows, current_liab, CURRENT_LIAB_HEAD, NOT_CURRENT_LIAB, assets.index if assets else -1)
    if current_liab and not (assets and assets.index < current_liab.index):
        in_liab = []  # current liabilities above total assets: not a balance sheet read here
    if row := _only(in_liab, ACCOUNTS_PAYABLE):
        out["accounts_payable"] = Pick(row, "accounts_payable", row.label)
    debt = _only(in_liab, DEBT_CURRENT)
    if debt is None and not _all(in_liab, DEBT_CURRENT):
        # the long-term debt due within the year where no other line may be it, else short-term borrowings where none
        due = _all(in_liab, DUE_WITHIN_YEAR)
        named = _only(in_liab, LONG_TERM_DEBT_CURRENT)
        if named is not None and due == [named]:
            debt = named
        elif not due:
            debt = _only(in_liab, SHORT_TERM_BORROWINGS)
    if debt:
        out["current_debt"] = Pick(debt, "current_debt", debt.label)
    if assets:
        current = {r.index for r in in_liab}
        if current_liab:
            current |= {r.index for r in rows if r.index <= current_liab.index}
        below = [r for r in rows if r.index > assets.index and r.index not in current]
        if row := _only(below, LONG_TERM_DEBT):
            out["long_term_debt"] = Pick(row, "long_term_debt", row.label)
    return out


def _cash_total(rows: list[Row], pattern: re.Pattern, others: re.Pattern) -> Row | None:
    """A cash flow part's total, as cash from operations is found: a net line first, else its one continuing line.
    others: the words of the other parts, which no such total holds."""
    exclude = re.compile(rf"disc\w*inued|continuing|{others.pattern}")
    totals = [
        r
        for r in _all(rows, pattern, exclude)
        if not re.match(r"^cash\s+flows?\s+(from|provided|used)", _norm(r.label)) or not r.label.rstrip().endswith(":")
    ]
    totals = [r for r in totals if not re.search(r"disc\w*inued", _norm(r.heading))]
    nets = [r for r in totals if _norm(r.label).startswith("net")]
    totals = nets or totals
    if totals:
        return totals[0]
    cont = [
        r for r in _all(rows, pattern, re.compile(rf"discontinued|{others.pattern}")) if "continuing" in _norm(r.label)
    ]
    return cont[0] if len(cont) == 1 else None


def _pick_cash_lines(rows: list[Row], operating: Row | None) -> dict[str, Pick]:
    """The cash flow statement's other lines (CASH_LINES), each where one line plainly is it among the lines of its
    part: depreciation and stock compensation above cash from operations (operating), capital spending between it and
    the investing total, dividends and buybacks between the financing total and the total before it. Only adds."""
    out: dict[str, Pick] = {}
    investing = _cash_total(rows, INVESTING, NOT_INVESTING)
    financing = _cash_total(rows, FINANCING, NOT_FINANCING)
    if investing:
        out["investing_cash_flow"] = Pick(investing, "total", investing.label)
    if financing:
        out["financing_cash_flow"] = Pick(financing, "total", financing.label)
    totals = sorted(r.index for r in (operating, investing, financing) if r is not None)

    def part(total: Row | None) -> list[Row]:
        if total is None:
            return []
        before = max((i for i in totals if i < total.index), default=-1)
        return [r for r in rows if before < r.index < total.index]

    in_operating = part(operating)
    found = _only(in_operating, DEPRECIATION_AMORTIZATION)
    if found is None and not _all(in_operating, DEPRECIATION_AMORTIZATION):
        found = _only(in_operating, DEPRECIATION)
    if found:
        out["depreciation_amortization"] = Pick(found, "depreciation_amortization", found.label)
    if row := _only(in_operating, STOCK_COMPENSATION):
        out["stock_compensation"] = Pick(row, "stock_compensation", row.label)
    if row := _only(part(investing), CAPEX):
        out["capex"] = Pick(row, "capex", row.label)
    in_financing = part(financing)
    for name, pattern in (("dividends_paid", DIVIDENDS), ("buybacks", BUYBACKS)):
        if row := _only(in_financing, pattern):
            out[name] = Pick(row, name, row.label)
    return out


# A line named for a loss with its profit in brackets: "Net loss (income)", "Net (income) loss", "Deficit (retained
# earnings)"
INVERTED = re.compile(
    r"\bloss(?:es)?\s*\(\s*(?:income|gain|earnings|profit)\s*\)|\bnet\s*\(\s*(?:income|gain|earnings|profit)\s*\)\s*"
    r"loss|\bdeficit\s*\(\s*(?:retained|surplus)"
)
LOSS_WORDS = re.compile(r"\b(loss(es)?|deficit|deficiency)\b")
GAIN_WORDS = re.compile(r"\b(income|earnings|profit|gain|retained|surplus|equity)\b")


def _signed(name: str, words: str, val: float, bracketed: bool) -> float:
    """What a line's name says its number is. "Net loss 1,234" is a loss, "Net income (loss) (1,234)" too, and "Net
    loss (income) 1,234" a loss. "Net cash used in operating activities 1,234" is cash out. A payment is what was paid,
    in brackets or not."""
    s = _norm(words)
    if name in COSTS:
        return abs(val)
    if name in ("operating_cash_flow", "investing_cash_flow", "financing_cash_flow"):
        if re.search(r"\bused\b", s) and not re.search(r"provided|generated|\bfrom\b", s) and not bracketed:
            return -abs(val)
        return val
    if name in PAID:
        return abs(val)
    if name not in SIGNED:
        return val
    if INVERTED.search(s):
        return -val
    s = re.sub(r"\bincome\s+tax(es)?\b", "tax", s)  # "Loss before income taxes" names a loss
    if LOSS_WORDS.search(s) and not GAIN_WORDS.search(s) and not bracketed:
        return -abs(val)
    return val


# ---- Reading a page ----


@dataclass
class Figure:
    figure: str
    val: float
    end: date
    days: int  # 0 for a balance sheet date
    unit: float  # what one printed unit is worth: 1, 1,000 or 1,000,000 dollars or shares; 1 for per share figures
    decimals: int
    label: str
    statement: str
    how: str = ""
    known: bool = True  # whether the page names the unit; a share count's unit may be settled by its EPS instead
    guessed: bool = False  # a share count read in the dollars' unit: kept only if its EPS settles it
    parts: int = 1  # how many printed lines it adds (SUMMED), each with its own rounding


def read(documents: list[str], form: str, report_date: date, filed: date | None = None) -> list[Figure]:
    """The core figures one report page prints for the period it covers. documents: the main document first, then
    any EX-13. Each figure with its period end, length in days (0 for a balance sheet date), printed unit and
    decimals. filed: the filing date. A report date the SEC's list gives within 10 days of it is no period the
    report could cover: the page's own headings settle the period then, or nothing is read."""
    if filed is not None and (filed - report_date).days <= 10:
        settled = page_period(documents)
        if settled is None:
            return []
        report_date = settled
    found: dict[str, Statement] = {}
    titled: dict[str, Statement] = {}  # the part with the title, of a statement set over two pages
    for doc in documents:
        sts = statements(blocks(doc))
        i = 0
        while i < len(sts):
            st = sts[i]
            i += 1
            if st.kind in found:
                continue
            if _usable(st, form, report_date):
                found[st.kind] = st
            elif i < len(sts) and sts[i].kind == st.kind and not _usable(sts[i], form, report_date):
                # a statement set over two pages: the part with the title, then the rest
                merged = _merged(st, sts[i])
                if _usable(merged, form, report_date):
                    found[st.kind] = merged
                    if _holds_own_lines(st):
                        titled[st.kind] = st
                    i += 1
        if len(found) == 3:
            break
    # a statement set over two pages prints its unit with its title: the rest may be a note's table, or a page that
    # names a unit it does not print, as Advocat's cash flow statement of 2006 goes on "(in thousands)" in whole dollars.
    # Only where the part with the title holds the statement's own lines: Atrion's of September 2009 is a line of its
    # table of contents, and the statement's own page names thousands
    named = {kind: _units_of(titled.get(kind, st)) for kind, st in found.items()}
    scales = {u[0] for u in named.values() if u[0] is not None}
    got: dict[str, list[Figure]] = {}
    used: dict[str, tuple[float, bool]] = {}  # the scale each statement is read in, and whether its shares are whole
    borrowed = []
    for kind, st in found.items():
        scale, whole = named[kind]
        known = scale is not None
        if not known and len(scales) == 1:  # the page's other statements name one unit: this one shares it
            scale, whole = next(u for u in named.values() if u[0] is not None)
            known = True
            borrowed.append(kind)
        used[kind] = (scale or 1.0, whole)
        got[kind] = figures(st, form, report_date, scale or 1.0, whole, known)
    for kind in borrowed:
        # net income on the income statement and atop the cash flow statement: a thousand times apart, the borrowed
        # unit is wrong, and the statement printed whole dollars
        other = {"income": "cash", "cash": "income"}.get(kind)
        mine = [f for f in got[kind] if f.figure in ("net_income", "_net_income")]
        theirs = [f for f in got.get(other, []) if f.figure in ("net_income", "_net_income")]
        pairs = [(a, b) for a in mine for b in theirs if a.end == b.end and a.days == b.days and b.val]
        if pairs and all(990 <= a.val / b.val <= 1010 for a, b in pairs):
            used[kind] = (1.0, True)
            got[kind] = figures(found[kind], form, report_date, 1.0, True, True)
    if "balance" in got and named["balance"][0] is None and "cash" in got:
        # a balance sheet that names no unit of its own prints its cash in the unit of the cash flow statement, which
        # ends the period with the same cash. Streamline Health's of January 2011 prints 1,403,949 on both, in whole
        # dollars, though the table of results in its discussion names thousands
        scale = _scale_by_cash(got["balance"], got["cash"])
        if scale is not None and scale != used["balance"][0]:
            got["balance"] = figures(found["balance"], form, report_date, scale, used["balance"][1], True)
    return checked([f for figs in got.values() for f in figs])


def _scale_by_cash(sheet: list[Figure], flows: list[Figure]) -> float | None:
    """The scale a balance sheet's dollars are printed in, by its cash: where the cash flow statement prints the cash it
    ends the period with as the same number, the scale that statement is read in. None when they print no cash for one
    day, or not the same number: EnerJex printed its cash of June 2010 "92.799" on the one and 92,799 on the other."""
    fits = set()
    for b in sheet:
        if b.figure != "cash" or b.days or not b.val:
            continue
        for e in flows:
            if e.figure == "_end_cash" and e.end == b.end:
                fits.add(e.unit if math.isclose(b.val / b.unit, e.val / e.unit, rel_tol=1e-12) else None)
    return fits.pop() if len(fits) == 1 else None


def _merged(first: Statement, rest: Statement) -> Statement:
    """A statement set over two pages, as one: the part with the title, then the rest."""
    return Statement(
        first.kind, first.tables + rest.tables, first.context + rest.context, first.title_at, first.above + rest.above
    )


def page_period(documents: list[str]) -> date | None:
    """The period a page's own statements are headed by: the latest date over its first balance sheet's columns, when
    its first income statement has a column that ends within 10 days of it. None when the headings cannot settle it."""
    for doc in documents:
        sheet = income = None
        sts = statements(blocks(doc))
        i = 0
        while i < len(sts):
            st = sts[i]
            i += 1
            if st.kind == "cash" or (sheet if st.kind == "balance" else income) is not None:
                continue
            if not _holds(st) and i < len(sts) and sts[i].kind == st.kind:  # a statement set over two pages
                st = _merged(st, sts[i])
                i += 1
            if not _holds(st):
                continue
            ends = []
            for k, t in enumerate(st.tables):
                rows, heads = rows_of(t, k)
                cols = columns(heads, rows, st.context, st.kind)
                ends += [c.end for c in cols if c.end is not None and not c.since_start and not c.change]
            if not ends:
                continue
            if st.kind == "balance":
                sheet = max(ends)
            else:
                income = ends
            if sheet is not None and income is not None:
                return sheet if any(abs((e - sheet).days) <= 10 for e in income) else None
    return None


PICKS = {"balance": pick_balance, "income": pick_income, "cash": pick_cash}
# The lines a statement's own tables hold: a table after the last that holds one, as a note set in a table, is no part
# of the statement
OWN_LINES = (*FIGURES, "investing_cash_flow", "financing_cash_flow")
# A heading cell that starts with a unit: CPI Corp heads its label column "thousands", Cummins "Millions,"
BARE_UNIT = re.compile(r"\s*(thousands|millions)\b(?!\s+of\b)", re.I)


def _units_of(st: Statement) -> tuple[float | None, bool]:
    """The unit a statement names: below its title, in the heading rows of its own tables and in the lines just above
    each of them; then in the lines just above its title. Avista's balance sheet of 2006 sets its title in a table of
    its own and prints "Dollars in thousands" between that table and the next; Knoll's of March 2011 is read under the
    table of contents above it, as its own title prints "BALANCE SH EETS". Its own tables end at the last that holds one
    of its lines: Canterbury Park's cash flow statement of March 2011 runs on into notes set in tables, one "(in 000's)",
    though it prints whole dollars."""
    last = _last_table(st)
    heads = [[c.text for c in h if c.text] for i, t in enumerate(st.tables[: last + 1]) for h in rows_of(t, i)[1]]
    above = [line for lines in st.above[1 : last + 1] for line in lines]
    below = units(st.context[st.title_at :] + [" ".join(h) for h in heads] + above)
    if below[0] is None:
        bare = [(m[1].lower(), c) for h in heads for c in h if (m := BARE_UNIT.match(c))]
        below = (SCALE[bare[0][0]], bool(EXCEPT_SHARES.search(bare[0][1]))) if bare else below
    return below if below[0] is not None else units(st.context[: st.title_at])


def _last_table(st: Statement) -> int:
    """The last of a statement's tables that holds one of its own lines (OWN_LINES)."""
    picks = PICKS[st.kind](statement_rows(st))
    return max((p.row.table for name, p in picks.items() if name in OWN_LINES), default=0)


def _holds_own_lines(st: Statement) -> bool:
    """Whether a statement's tables hold any of its own lines (OWN_LINES): a line of a table of contents holds none."""
    return any(name in OWN_LINES for name in PICKS[st.kind](statement_rows(st)))


def another_company(report_date: date, first_filed: date, renamed: list[date], shell_ended: list[date]) -> bool:
    """Whether a page may hold another company's figures than the later reports under its company number: the
    company changed its name, or stopped being a shell, after the page's period and by its first data file. After a
    reverse merger the later reports give the history of the company that merged in, not the shell's. renamed: the
    days its former names ended; shell_ended: the days it reported it was no longer a shell."""
    return any(report_date < d <= first_filed for d in [*renamed, *shell_ended])


def _usable(st: Statement, form: str, report_date: date) -> bool:
    """Whether a statement holds what its title says and prints a core figure for the report's own period. A table of
    four years or more is selected data, not a statement."""
    for i, t in enumerate(st.tables):
        rows, heads = rows_of(t, i)
        if len({c.year for c in columns(heads, rows, st.context, st.kind) if c.year and not c.since_start}) >= 4:
            return False
        # revenue at 100 in every column: a table of percentages of revenue
        if any(REVENUE_TOTAL.search(_norm(r.label)) and r.values and all(v.val == 100 for v in r.values) for r in rows):
            return False
    # by the core figures alone: the other lines never change which statement is read
    return _holds(st) and any(f.figure in FIGURES for f in figures(st, form, report_date, 1.0, False, False))


def _holds(st: Statement) -> bool:
    """Whether a statement's lines are what its title says: a balance sheet's total assets and liabilities, an
    income statement's net income, a cash flow statement's operating and investing or financing lines."""
    rows = statement_rows(st)
    labels = " | ".join(r.label for r in rows)
    if st.kind == "balance" and rows and not CONTENT["balance"][0].search(labels) and _unlabeled_totals(rows):
        labels += " | total assets"
    return bool(rows) and all(p.search(labels) for p in CONTENT[st.kind])


def statement_rows(st: Statement) -> list[Row]:
    rows: list[Row] = []
    for i, t in enumerate(st.tables):
        rows += rows_of(t, i, len(rows))[0]
    return rows


def figures(st: Statement, form: str, report_date: date, scale: float, shares_whole: bool, known: bool) -> list[Figure]:
    """Each figure the statement prints for the report's own period, scaled to whole dollars and shares. known:
    whether the page names the unit its dollars are printed in."""
    all_rows: list[Row] = []
    current_cols: list[dict[int, Column]] = []
    carried: list[list[Cell]] = []
    for i, t in enumerate(st.tables):
        rows, heads = rows_of(t, i, len(all_rows))
        all_rows += rows
        if not rows:  # a table of headings alone, set above the numbers
            carried, heads = heads, []
            current_cols.append({})
            continue
        heads = carried + heads if not any(YEAR.search(c.text) for h in heads for c in h) else heads
        carried = []
        current_cols.append(current(columns(heads, rows, st.context, st.kind), form, st.kind, report_date))
    picks = PICKS[st.kind](all_rows)
    out = []
    if "_common" in picks:
        out += _printed_count(picks.pop("_common"), st, form, report_date)
    for name, pick in picks.items():
        cur = current_cols[pick.row.table]
        for v in pick.row.values:
            c = cur.get(v.col)
            if c is None:
                continue
            guessed = False
            if name in PER_SHARE:
                unit = 1.0
            elif name in SHARE_COUNTS:
                unit = _share_unit(pick.row) or (1.0 if shares_whole else scale)
                guessed = not _share_unit(pick.row) and not shares_whole and scale != 1.0
            else:
                unit = scale
            val = _signed(name, pick.name, v.val * unit, v.bracketed)
            if name in NOT_BELOW_ZERO and val < 0:
                continue
            out.append(
                Figure(
                    name,
                    val,
                    c.end or report_date,
                    c.days,
                    unit,
                    v.decimals,
                    pick.row.label,
                    st.kind,
                    pick.how,
                    known or name in PER_SHARE,
                    guessed,
                )
            )
    return out


def _shares_by_eps(figs: list[Figure]) -> list[Figure]:
    """Settles the scale of the average share counts by net income over earnings per share, which must come within a
    factor of two of the count: a page in thousands may print its shares whole or in thousands, and a page that names
    no unit prints its dollars and shares alike only if the two agree. Where no scale fits, the counts go, and a page
    that names no unit loses its dollars too. With no EPS to settle them, counts read in the dollars' unit go."""
    by = {(f.figure, f.days, f.end): f for f in figs if f.statement == "income"}
    votes = set()
    for (name, days, end), eps in by.items():
        half = 0.5 * 10.0**-eps.decimals  # the rounding of the printed cents
        if name != "eps_basic" or abs(eps.val) < 1.5 * half:
            continue
        ni, sh = by.get(("net_income", days, end)), by.get(("shares_basic_average", days, end))
        if not ni or not sh or not ni.val or not sh.val:
            continue
        low = abs(ni.val) / (abs(eps.val) + half) / 2
        high = abs(ni.val) / (abs(eps.val) - half) * 2
        printed = sh.val / sh.unit
        fits = [s for s in (1.0, 1e3, 1e6) if low <= printed * s <= high]
        votes.add(fits[0] if len(fits) == 1 else None)
    if not votes:
        return [f for f in figs if not (f.statement == "income" and f.guessed)]
    if len(votes) == 1 and None not in votes:
        s = votes.pop()
        out = []
        for f in figs:
            if f.statement == "income" and f.figure in SHARE_COUNTS:
                f = Figure(
                    f.figure, f.val / f.unit * s, f.end, f.days, s, f.decimals, f.label, f.statement, f.how, True
                )
            elif f.statement == "income" and not f.known and s == 1.0:
                f = Figure(f.figure, f.val, f.end, f.days, f.unit, f.decimals, f.label, f.statement, f.how, True)
            out.append(f)
        return out
    return [f for f in figs if not (f.statement == "income" and f.figure in SHARE_COUNTS)]


def _printed_count(pick: Pick, st: Statement, form: str, report_date: date) -> list[Figure]:
    """The shares outstanding at the balance sheet date, as the common stock line prints them. Its scale is settled
    later, by the average count (checked)."""
    found = outstanding_counts(pick.row.label)
    t = st.tables[pick.row.table]
    rows, heads = rows_of(t, pick.row.table)
    cols = [c for c in columns(heads, rows, st.context, st.kind) if not c.since_start]
    cur = current(cols, form, st.kind, report_date)
    if len(cur) != 1 or not found:
        return []
    c = next(iter(cur.values()))
    end = c.end or report_date
    count = None
    dated = [n for n, d, _ in found if d is not None and abs((d - end).days) <= 10]
    yeared = [n for n, _, y in found if y is not None and y == end.year]
    if dated:
        count = dated[0] if len(dated) == 1 else None
    elif any(d is not None for _, d, _ in found):
        count = None  # the line dates its counts, and none at the balance sheet's date
    elif yeared:
        count = yeared[0] if len(yeared) == 1 else None
    elif len(found) == len(cols) and all(y is None for _, _, y in found):
        count = found[cols.index(c)][0]
    if not count:
        return []
    return [Figure("_count", float(count), c.end or report_date, 0, 1.0, 0, pick.row.label, "balance", "printed count")]


def _settle_counts(figs: list[Figure]) -> list[Figure]:
    """Shares outstanding take the scale that brings them within a factor of two of the period's average count:
    a page may print 8,903 for 8,903 million. With no average count, or none or two scales fitting, no figure."""
    averages = [f for f in figs if f.figure == "shares_basic_average" and f.val > 0]
    out = []
    for f in figs:
        if f.figure != "_count":
            out.append(f)
            continue
        near = [a for a in averages if abs((a.end - f.end).days) <= 10]
        if not near:
            continue
        a = max(near, key=lambda x: x.days)
        fits = [s for s in (1.0, 1e3, 1e6) if 0.5 <= f.val * s / a.val <= 2]
        if len(fits) == 1:
            out.append(Figure("shares", f.val * fits[0], f.end, 0, fits[0], 0, f.label, f.statement, f.how))
    return out


def _rounding(*figs: Figure) -> float:
    """How far a sum of printed figures may be off from the total printed with them: half a printed unit each."""
    return sum(0.5 * f.unit * 10.0**-f.decimals * f.parts for f in figs) + 1e-6


def _summed(figs: list[Figure]) -> list[Figure]:
    """The numbers a page prints as two lines with no total (SUMMED), each the two added, for each period both give."""
    by: dict[tuple, Figure] = {}
    for f in figs:
        if f.statement == "income":
            by.setdefault((f.figure, f.days, f.end), f)
    out = []
    for name, (one, other) in SUMMED.items():
        for (figure, days, end), a in by.items():
            b = by.get((other, days, end)) if figure == one else None
            if b is not None:
                val, label = abs(a.val) + abs(b.val), f"{a.label} + {b.label}"
                decimals = min(a.decimals, b.decimals)
                out.append(
                    Figure(name, val, end, days, a.unit, decimals, label, "income", "two lines added", a.known, parts=2)
                )
    return out


def _income_checked(out: list[Figure], figs: list[Figure]) -> list[Figure]:
    """The income statement's other lines (INCOME_LINES) that agree with the figures the clean layer works out of them,
    within the pages' rounding. Gross profit is revenue less cost of revenue, and operating expenses gross profit less
    operating income (clean.DERIVED): where the page's lines disagree, as when the revenue read is a total over more
    than the sales, neither stands. Gross profit needs revenue, and above it is none; operating income above revenue is
    none either. Income tax takes its sign from pretax income and the line printed after it: pretax income less the tax
    is that line for an expense, plus the tax for a benefit. Where neither holds, as when an equity income line comes
    between, it is none. The core figures stay as they are."""
    by: dict[tuple, Figure] = {}
    for f in figs:
        if f.statement == "income":
            by.setdefault((f.figure, f.days, f.end), f)
    dropped: set[tuple] = set()
    signs: dict[tuple, float] = {}
    for days, end in {(f.days, f.end) for f in figs if f.figure in INCOME_LINES}:
        get = {name: by.get((name, days, end)) for name in (*INCOME_LINES, "revenue", "pretax_income", "_after_tax")}
        revenue, cost, gross = get["revenue"], get["cost_of_revenue"], get["gross_profit"]
        opex, operating, tax = get["operating_expenses"], get["operating_income"], get["income_tax"]
        if gross and (not revenue or gross.val > revenue.val + _rounding(revenue, gross)):
            dropped.add(("gross_profit", days, end))
        elif gross and cost and abs(revenue.val - cost.val - gross.val) > _rounding(revenue, cost, gross):
            dropped |= {("gross_profit", days, end), ("cost_of_revenue", days, end)}
        if operating and revenue and revenue.val > 0 and operating.val > revenue.val + _rounding(revenue, operating):
            dropped.add(("operating_income", days, end))
        if opex:
            gross_ok = gross is not None and ("gross_profit", days, end) not in dropped
            operating_ok = operating is not None and ("operating_income", days, end) not in dropped
            if not gross_ok or (
                operating_ok and abs(gross.val - opex.val - operating.val) > _rounding(gross, opex, operating)
            ):
                dropped.add(("operating_expenses", days, end))
        if tax:
            pretax, after = get["pretax_income"], get["_after_tax"]
            size, near = abs(tax.val), _rounding(pretax, tax, after) if pretax and after else 0.0
            expense = bool(pretax and after) and abs(pretax.val - size - after.val) <= near
            benefit = bool(pretax and after) and abs(pretax.val + size - after.val) <= near
            if size == 0 or (expense and not benefit):
                signs[(days, end)] = 1.0
            elif benefit and not expense:
                signs[(days, end)] = -1.0
            else:
                dropped.add(("income_tax", days, end))
    kept = []
    for f in out:
        key = (f.figure, f.days, f.end)
        if f.statement == "income" and key in dropped:
            continue
        if f.statement == "income" and f.figure == "income_tax":
            f = replace(f, val=signs[(f.days, f.end)] * abs(f.val))
        kept.append(f)
    return kept


# Each balance sheet line and the total it lies within: a line read from another row or column seldom fits
WITHIN = {
    "current_assets": "total_assets",
    "property_plant_equipment": "total_assets",
    "goodwill": "total_assets",
    "intangibles": "total_assets",
    "short_term_investments": "current_assets",
    "receivables": "current_assets",
    "inventory": "current_assets",
    "current_liabilities": "total_liabilities",
    "long_term_debt": "total_liabilities",
    "accounts_payable": "current_liabilities",
    "current_debt": "current_liabilities",
}


def _balance_checked(out: list[Figure]) -> list[Figure]:
    """The balance sheet's other lines (BALANCE_LINES) that lie within the total printed with them (WITHIN), within
    the page's rounding: a current asset within total current assets, those within total assets, a current liability
    within total current liabilities, and those and long-term debt within total liabilities. A line whose total is
    not there, or does not stand, lies within the total above it, and at last within total assets. The cash flow
    lines have no such total. The core figures stay as they are."""
    by = {(f.figure, f.end): f for f in out if f.statement == "balance" and f.days == 0}
    dropped: set[tuple] = set()
    for name in WITHIN:  # totals first, then their lines
        for (figure, end), f in by.items():
            if figure != name:
                continue
            whole, up = None, WITHIN[name]
            while whole is None and up:
                whole = by.get((up, end)) if (up, end) not in dropped else None
                up = WITHIN.get(up) or ("total_assets" if up != "total_assets" else None)
            if whole is not None and f.val > whole.val + _rounding(f, whole):
                dropped.add((figure, end))
    return [f for f in out if not (f.statement == "balance" and f.days == 0 and (f.figure, f.end) in dropped)]


def checked(figs: list[Figure]) -> list[Figure]:
    """Works out total liabilities where the balance sheet prints no total, and drops a balance sheet whose total
    assets differ from its bottom line. Adds the two lines a page prints for one number with no total (_summed). Keeps
    the income statement's other lines that agree with the figures worked out of them (_income_checked), and the
    balance sheet's that lie within their totals (_balance_checked). Helper lines go."""
    figs = _settle_counts(_shares_by_eps(figs))
    by: dict[tuple, Figure] = {}
    for f in figs:
        by.setdefault((f.figure, f.days, f.end), f)
    out = [f for f in figs if not f.figure.startswith("_")]
    for b in [f for f in figs if f.figure == "_bottom"]:
        assets = by.get(("total_assets", 0, b.end))
        if assets is None or abs(assets.val - b.val) > 0.5 * b.unit:
            out = [f for f in out if not (f.statement == "balance" and f.end == b.end)]
            continue
        if ("total_liabilities", 0, b.end) in by:
            continue
        whole = by.get(("_equity_all", 0, b.end))
        if whole is None or any(f.figure.startswith("_mixed_") and f.end == b.end for f in figs):
            continue
        between = sum(f.val for f in figs if f.figure.startswith("_between_") and f.end == b.end)
        val = b.val - whole.val - between
        if val > 0:
            out.append(
                Figure(
                    "total_liabilities",
                    val,
                    b.end,
                    0,
                    b.unit,
                    b.decimals,
                    f"{b.label} less equity",
                    "balance",
                    "worked out",
                )
            )
    sums = _summed(figs)
    return _balance_checked(_income_checked(out + sums, figs + sums))


# ---- The cover ----

# The cover's count of shares outstanding, a figure of its own, which the clean layer reads as a cover's count (#317)
COVER_SHARES = "cover_shares"
COVER = (COVER_SHARES,)
# where the cover starts, under the company's name, and where it ends: the heading of the report's first part, its
# first item or its index, or those words in capitals within a page printed as one paragraph. And its table of
# contents once the cover said what is outstanding: many pages link to it atop each printed page, the cover's second
COVER_START = re.compile(r"\bexact\s+name\s+of\b|\bcommission\s+file\s+n", re.I)
COVER_END = re.compile(r"^(?:part\s+(?:I|1)\b(?![\w'-])|item\s+1\b(?![\d.]\d)|index\b)", re.I)
COVER_END_IN = re.compile(r"\bINDEX\b|\bPART\s+(?:I|1)\b(?![\w'-])")
CONTENTS = re.compile(r"^table\s+of\s+contents\b", re.I)
COVER_LETTERS = 12_000  # a cover with no such end: its first letters
COVER_BLOCK = re.compile(r"<\s*/?\s*(?:br|p|div|tr|td|th|h[1-6]|li|center|title|table)\b[^>]*>", re.I)
ABBREVIATED = re.compile(  # and a month's, as "Aug. 3, 2009"
    r"(?:\b(?:inc|corp|co|ltd|no|nos|jr|sr|mr|ms|dr|st|vs|u\.s|n\.v|s\.a|l\.p|p\.l\.c"
    r"|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)|\b[a-z])$",
    re.I,
)
SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=[A-Z(\d])")
SHARES_SAID = re.compile(r"\boutstanding\b", re.I)
# a cover's full date, as "August 7, 2006" or "August 4 th , 2008", or in numbers, its month first, as "01/31/2010"
COVER_DATE = re.compile(r"\b" + MONTH + r"\s*,?\s*(\d{1,2})(?:\s*(?:st|nd|rd|th)\b)?\s*,?\s*((?:19|20)\d\d)\b", re.I)
COVER_DATE_IN_NUMBERS = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/((?:19|20)\d\d)(?![\d/])")
# a count on the cover: digits with thousands commas, or plain ones, apart from the words beside it
COVER_COUNT = re.compile(r"(?<![\w.,$/-])(\d{1,3}(?:,\d{3})+|\d+)(?![\w/-]|[.,]\d)")
ALONE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\s+shares)?", re.I)  # a count alone in its cell
SHARES_AFTER = re.compile(r"^\s*(?:shares|common\s+shares|ordinary\s+shares)\b", re.I)
# words after a count that say what it counts: its shares, or SunGame's "177,550,014 issued, 250,014 outstanding"
WORDS_AFTER = re.compile(r"^\s*(?:shares|common\s+shares|ordinary\s+shares|issued|outstanding)\b", re.I)
# a count a sentence leaves out, within the one it counts or apart from it: "excluding 43,637 shares held in treasury",
# "(excluding treasury shares of 3,207,854)", or "excluding amounts held in Treasury of 43,866,613"
LEFT_OUT = re.compile(
    r"(?:including|includes?|excluding|excludes?|exclusive\s+of|net\s+of|plus|less)"
    r"(?:\s+(?:[a-z]+\s+){0,3}?treasury(?:\s+(?:shares|stock))?\s+of)?\W*$",
    re.I,
)
# and each count within a parenthesis that leaves out what it holds: "(excluding 247,030 shares held in treasury and
# 341,703 shares of restricted stock)"
PAREN_LEFT_OUT = re.compile(
    r"\((?:not\s+)?(?:including|includes?|excluding|excludes?|exclusive\s+of|net\s+of|less)\b[^()|]*$", re.I
)
# shares in treasury within the count a sentence calls outstanding, which they are not: "60,906,690 shares ...
# outstanding ..., of which 6,445,827 shares are held as Treasury Stock", or "19,132,786 including 2,000,000 treasury
# shares"
TREASURY_IN = re.compile(
    r"[^|]*?\b(?:of\s+which|including|includes?)\s+(\d{1,3}(?:,\d{3})+)\s+(?:shares\s+)?(?:of\s+)?"
    r"(?:(?:are|were|is)\s+)?(?:held\s+(?:as|in)\s+)?treasury\b",
    re.I,
)
PART_OF = re.compile(r"\bof\s+which\W*$", re.I)  # after a count, a part of it: "40,000,000 shares, of which 2,000"
AUTHORIZED = re.compile(r"\bauthori[sz]ed(?:\s+to\s+issue)?(?:\s+up\s+to)?\W*$", re.I)  # "authorized to issue up to"
# a count split by a stray space, as "16, 652,016" or "3,703 ,520": joined. But not a day and a year cut short,
# as Macy's "Outstanding at August 29, 200", nor a month's day and its year
SPLIT_COUNT = re.compile(r"(?<![\d,.])(\d{1,3}(?:,\d{3})*)(?:,\s+|\s+,)(\d{3}(?:,\d{3})*)(?![\d,])")
ON_A_DAY = re.compile(r"\b" + MONTH + r"\s*$", re.I)
# a count split within a group of its digits, as "74,05 5,733": joined where the two parts make the group's three
SPLIT_GROUP = re.compile(r"(?<![\d,])(\d{1,3}(?:,\d{3})*,(\d{1,2}))\s+((\d{1,2})(?:,\d{3})+)(?![\d,])")
# a count run into the word after it, as TSS's "13,361,763shares", or the one before: a space between
RUN_INTO = re.compile(r"(?<![\d,])(\d{1,3}(?:,\d{3})+)(?=[a-z])", re.I)
RUN_FROM = re.compile(r"(?<=[a-z])(\d{1,3}(?:,\d{3})+)(?![\d,])", re.I)
UNITS = re.compile(r"\bunits\b", re.I)
# counts listed respectively after "of which", each of a class named before: "of which 25,385,377 and 2,358,250
# respectively are currently issued and outstanding", of Tianyin's Common Stock and its Series A Preferred Stock
RESPECTIVELY = re.compile(r"\bof\s+which\b.*\brespectively\b", re.I | re.S)
LETTER = re.compile(r"\bclass\s+([a-z])\b|\bseries\s+([a-z0-9]{1,3})\b", re.I)  # a class named by its letter
CLASS = re.compile(LETTER.pattern + r"|\b(special|non-?voting|voting|restricted)\b", re.I)
# words about the shares held by others than the company's insiders, for the cover's market value: not its count
MARKET = re.compile(
    r"affiliat|market\s+value|excludes\s+an\s+aggregate|held\s+by\s+(?:each\s+|its\s+|the\s+)?(?:executive\s+)?"
    r"(?:officers?|directors?)",
    re.I,
)
KIND = re.compile(CLASS.pattern + r"|\b(?:common|ordinary|capital)\s+(?:stock|shares)\b", re.I)  # a row of shares
TOTAL = re.compile(r"\btotal\b", re.I)
NOT_COMMON = re.compile(r"\bpreferred\b|\bpreference\b", re.I)
NOT_OUTSTANDING = re.compile(r"\bissued\b|\btreasury\b|\bauthori[sz]ed\b|\bheld\s+by\s+non-?affiliates\b", re.I)
# shares in treasury a count leaves out, which do not make it a count not outstanding: "excluding 117,900 treasury
# shares"
TREASURY_LEFT_OUT = re.compile(
    r"\b(?:excluding|excludes?|exclusive\s+of|net\s+of|not\s+including|less)\b[^|]*?\btreasury\b(?:\s+(?:shares|stock))?",
    re.I,
)
MONEY = re.compile(r"\$\s*$")
NONE_OF = re.compile(r"\bno\s+shares\b", re.I)  # "No shares of Class D or Class E common stock were outstanding"
# the report's own period, as "For the quarter ended March 31, 2010": not the day of a count
ENDED = re.compile(r"\bended\b", re.I)
# a count at the report's own date: "outstanding as of the close of the period covered by this report"
PERIOD_END = re.compile(
    r"\b(?:close|end)\s+of\s+the\s+(?:period|quarter|(?:fiscal\s+)?year)\s+covered\s+by\s+this\s+report", re.I
)


def _cover_text(page: str) -> list[str]:
    """The cover's sentences, in order: each paragraph or table cell of the page's words up to its table of contents or
    its first part, after the company's name, split at each sentence's end."""
    page = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1\s*>", " ", page[:400_000], flags=re.I | re.S)
    paragraphs, started, letters = [], False, 0
    for part in COVER_BLOCK.sub("\x00", page).split("\x00"):
        words = _text(part)
        if not words:
            continue
        start = COVER_START.search(words)
        said = any(SHARES_SAID.search(p) for p in paragraphs)
        if started and (COVER_END.search(words) or (said and CONTENTS.search(words))):  # a link above the cover: no end
            break
        end = COVER_END_IN.search(words, start.end() if start and not started else 0) if started or start else None
        started = started or bool(start)
        if end:
            paragraphs.append(words[: end.start()])
            break
        paragraphs.append(words)
        letters += len(words)
        if letters > COVER_LETTERS:
            break
    sentences = []
    for words in paragraphs:
        start = 0
        for m in SENTENCE_END.finditer(words):
            if ABBREVIATED.search(words[start : m.start() - 1]):  # Inc., No., U.S.: no end
                continue
            sentences.append(words[start : m.start()])
            start = m.end()
        sentences.append(words[start:])
    return [_mended(s) for s in sentences if s.strip()]


def _mended(sentence: str) -> str:
    """A sentence's counts made whole: one run into its word, as TSS's "13,361,763shares", one split by a stray space,
    as "16, 652,016", or one split within a group, as "74,05 5,733". A day and a year cut short stay apart: Macy's
    "Outstanding at August 29, 200" is no count of 29,200."""
    s = RUN_FROM.sub(r" \1", RUN_INTO.sub(r"\1 ", sentence.strip()))
    s = SPLIT_COUNT.sub(lambda m: m[0] if ON_A_DAY.search(m.string, 0, m.start()) else f"{m[1]},{m[2]}", s)
    return SPLIT_GROUP.sub(lambda m: m[1] + m[3] if len(m[2]) + len(m[4]) == 3 else m[0], s)


def _counts(sentence: str) -> list[re.Match]:
    """The share counts a sentence gives: numbers with thousands commas, or plain ones followed by shares, but no
    amount of money, date or year, nor a count it leaves out, as "excluding 20,548,963 shares held by" subsidiaries,
    or each count in "(excluding 247,030 shares held in treasury and 341,703 shares of restricted stock)", nor one it
    calls authorized, as "we are authorized to issue up to 50,000,000 shares". A count after "of which" is a part of
    the count before, unless that one is not said to be outstanding and this one is: then the count before counts
    more, as Coeur d'Alene Mines' "150,000,000 shares of common stock, par value of $0.01, of which 75,401,603 shares
    were issued and outstanding"."""
    masked = COVER_DATE.sub(lambda m: " " * len(m.group(0)), sentence)
    found = []
    for m in COVER_COUNT.finditer(masked):
        digits = m.group(1)
        if MONEY.search(masked[max(0, m.start() - 3) : m.start()]):
            continue
        before = masked[: m.start()]
        if LEFT_OUT.search(before[-45:]) or AUTHORIZED.search(before[-40:]) or PAREN_LEFT_OUT.search(before):
            continue
        if "," not in digits and not (SHARES_AFTER.match(masked[m.end() :]) and int(digits) > 0):
            continue
        if found and PART_OF.search(masked[: m.start()][-25:]):
            between, after = masked[found[-1].end() : m.start()], masked[m.end() :]
            if SHARES_SAID.search(between) or not SHARES_SAID.search(after):
                continue  # a part of the count before: "40,000,000 shares outstanding, of which 2,000,000 are held by"
            found.pop()  # the count before counts more: those authorized, or issued
        found.append(m)
    return found


def _classes(words: str, named: re.Pattern = CLASS) -> set[str]:
    """The classes of shares some words name: Class A, Series B, Special. named: LETTER, only those named by a letter."""
    return {"".join(m).upper().replace("-", "").replace("NON", "NON ") for m in named.findall(words)}


def _val(count: re.Match) -> float:
    return float(count.group(1).replace(",", ""))


def _day(text: str, at: int = 0) -> date | None:
    """The full date a cover's sentence gives nearest a place in it: "August 7, 2006", or Thor Industries'
    "Outstanding at 01/31/2010"."""
    days = []
    for m in COVER_DATE.finditer(text):
        try:
            days.append((abs(m.start() - at), date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))))
        except ValueError:
            continue
    for m in COVER_DATE_IN_NUMBERS.finditer(text):
        try:
            days.append((abs(m.start() - at), date(int(m.group(3)), int(m.group(1)), int(m.group(2)))))
        except ValueError:
            continue
    return min(days)[1] if days else None


def cover_shares(page: str, filed: date | None = None, period: date | None = None) -> list[Figure]:
    """The count of common shares outstanding a report's cover gives, at the day it gives, as one figure (COVER_SHARES):
    Airgas's 10-Q for its quarter to 2006-06-30 says "Shares of common stock outstanding at August 7, 2006: 77,801,186
    shares". Classes are summed where the cover gives a count for each class it names, as 10,123,456 shares of Class A
    and 2,345,678 of Class B. None where the cover counts units, as a partnership's, or gives two counts that are not
    each a class's, as shares issued and shares outstanding, or names a class it gives no count for. filed: the day the
    report was filed, after which the cover gives no count, and the day of a count it gives with no date at all.
    period: the day the report's period ends, for a count the cover gives "as of the close of the period covered by this
    report"."""
    sentences = [
        MARKET.split(s)[0] if not re.search(r"\bof\s+which\b", MARKET.split(s)[0]) else s for s in _cover_text(page)
    ]  # up to its words on the market value, if any
    named = [NONE_OF.split(s)[0] for s in sentences]  # each less the classes it has no shares of, counted as none
    cover = " ".join(named)
    counted = " ".join(
        w
        for s, w in zip(sentences, named, strict=True)
        if SHARES_SAID.search(s) and _counts(w) and not NOT_COMMON.search(w)
    )
    read, undated = [], None  # undated: the first sentence that gives counts but no date, read if no other gives both
    for i, sentence in enumerate(sentences):
        if not SHARES_SAID.search(sentence):
            continue
        said, j = sentence, i + 1
        while not _counts(said) and j < min(len(sentences), i + 5):  # the question, then the answer, or a table's cells
            said, j = f"{said} | {sentences[j]}", j + 1
        if (
            not _counts(said)
            and i
            and ALONE.fullmatch(sentences[i - 1])
            and not (i > 1 and MONEY.search(sentences[i - 2]))
        ):
            said, j = f"{sentences[i - 1]} | {sentence}", i + 1  # else the count alone in the cell before, as Valmont's
        if not _counts(said):
            continue
        while True:  # each further class in a row of its own: its name, then its count, each cell short
            n = next((n for n in range(1, 5) if j + n <= len(sentences) and _counts(sentences[j + n - 1])), 0)
            cells = sentences[j : j + n]
            row = " ".join(cells)
            lettered = (
                n == 1
                and SHARES_SAID.search(row)
                and _classes(row, LETTER) - _classes(said, LETTER)
                and len(_counts(row)) == 1
                and _day(row) in (None, _day(said))
            )
            if not n or not KIND.search(row) or not (lettered or all(len(c) <= 80 for c in cells)):
                break  # or a longer row with the one count outstanding of a class named by letter, as Beasley's Class B
            said, j = " | ".join([said, *cells]), j + n
        counts = _counts(said)
        if j < len(sentences) and ALONE.fullmatch(sentences[j]) and len(_classes(said)) > len(counts):
            continue  # more classes named than counts, and another count alone after: each class's, not paired
        day = _day(said, counts[0].start()) if _day(said) else period if PERIOD_END.search(said) else None
        if day is None:
            if undated is None:  # a date set apart in a short cell beside, or one that says what is outstanding
                near = [
                    s
                    for s in sentences[max(0, i - 1) : i] + sentences[j : j + 3]
                    if (len(s) <= 40 or (len(s) <= 80 and SHARES_SAID.search(s))) and _day(s) and not ENDED.search(s)
                ]
                undated = (said, counts, _day(near[0]) if near else None)
            continue
        if filed is None or day <= filed:
            read.append((said, counts, day))
    # else the count with a date set apart, as "As of December 31, 2009" above it, or with none at all at the report's
    # filing, as Detroit Edison's "All of the registrant's 138,632,324 outstanding shares ... are owned by DTE Energy"
    day = undated[2] or filed if undated else None
    if not read and day and (filed is None or day <= filed):
        read.append((undated[0], undated[1], day))
    latest = max((day for *_, day in read), default=None)
    # the count at the latest day the cover gives: a 10-K's at the latest practicable date, not at its market value's
    return next((_counted(said, counts, cover, counted, day) for said, counts, day in read if day == latest), [])


def _clauses(said: str, counts: list[re.Match], after: bool) -> list[str]:
    """The words that say what each count counts: those after it up to the next count, as "12,345 shares of Class A",
    or those before it from the count before, as "Class A: 12,345". In a table, the nearest cell, and the one beside
    it if that is short, as "Class A" over "Common stock, $0.01 par"."""
    out = []
    for k, m in enumerate(counts):
        if after:
            cells = said[m.end() : counts[k + 1].start() if k + 1 < len(counts) else len(said)].split(" | ")
        else:
            cells = said[counts[k - 1].end() if k else 0 : m.start()].split(" | ")[::-1]
        near = [c for c in cells if c.strip()][:2]  # its own cell, and the one beside it if that is short
        out.append(" ".join(near[:1] + [c for c in near[1:] if len(c) <= 80]))
    return out


def _counted(said: str, counts: list[re.Match], cover: str, counted: str, day: date) -> list[Figure]:
    """The cover's figure from the sentence that gives its counts: one count, or each class's summed. Each count's
    words read first as those after it where shares follow it, or the word issued or outstanding, as SunGame's
    "177,550,014 issued, 250,014 outstanding", else as those before it. The shares in treasury a count holds come off
    it: Wolverine World Wide's 60,906,690 "of which 6,445,827 shares are held as Treasury Stock" are 54,460,863
    outstanding. cover: the cover's words, for the classes it names; counted: its sentences that count shares
    outstanding, for the classes they count. See cover_shares."""
    if UNITS.search(said) or (len(counts) > 1 and RESPECTIVELY.search(said)):
        return []  # units, or counts listed respectively after "of which": not paired with their classes
    after = bool(WORDS_AFTER.match(said[counts[0].end() :]))
    for words_after in (after, not after):
        kept = [
            (m, c) for m, c in zip(counts, _clauses(said, counts, words_after), strict=True) if not NOT_COMMON.search(c)
        ]
        if len(kept) > 1:
            outstanding = [(m, c) for m, c in kept if not NOT_OUTSTANDING.search(TREASURY_LEFT_OUT.sub(" ", c))]
            if len(outstanding) == 1:  # shares issued, and those outstanding: the one outstanding
                kept = outstanding
        if not kept:
            continue
        total = [(m, c) for m, c in kept if 2 * _val(m) == sum(_val(n) for n, _ in kept)]
        if total and (len(kept) > 2 or TOTAL.search(total[0][1])):  # a count, then its classes, or a total row
            kept = total
        classes = [_classes(NONE_OF.split(c)[0]) for _, c in kept]  # not a class it has no shares of
        named = set().union(*classes)
        if len(kept) > 1 and (
            sum(not c for c in classes) > 1
            or any(len(c) > 1 for c in classes)
            or len({frozenset(c) for c in classes}) < len(kept)
        ):
            continue  # two counts, not each of a class of its own
        if _classes(cover, LETTER) - named and (named or len(kept) > 1):
            continue  # a class the cover names, but gives no count for
        if _classes(counted, LETTER) - named:
            continue  # a class the cover counts elsewhere, as a row of its own
        val = sum(_val(m) for m, _ in kept)
        treasury = TREASURY_IN.match(said, kept[0][0].end()) if len(kept) == 1 else None
        if treasury:
            val -= float(treasury.group(1).replace(",", ""))
            if val <= 0:
                return []
        how = f"{len(kept)} classes summed" if len(kept) > 1 else ""
        return [Figure(COVER_SHARES, val, day, 0, 1.0, 0, said[:200], "cover", how)]
    return []


if __name__ == "__main__":  # a page by hand: python old_pages.py 10-Q 2008-09-30 page.htm [ex13.htm]
    import sys

    form, day, *paths = sys.argv[1:]
    docs = [open(p, encoding="latin-1").read() for p in paths]
    for f in read(docs, form, date.fromisoformat(day)):
        print(
            f"{f.figure:24} {f.val:>20,.2f} {f.end} {f.days:>4} unit={f.unit:g} dec={f.decimals} [{f.statement}/{f.how}] {f.label[:60]}"
        )
