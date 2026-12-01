"""Report pages: what a company's own report prints for its net income, read from the page people read.

The SEC's tables sometimes give a net income figure with its sign turned: a loss tagged as a profit, or a profit as a
loss. Nothing else in the tables proves which sign is right: earnings per share, pretax income and the accumulated
deficit are often turned too. The report's printed page shows it. A loss is printed in brackets, (8,257,510), or
under a line named for it, "Net loss 3,847,362", or in words, "a net loss of approximately $4.2 million". On 20 flips
drawn at random from production on 2026-12-01, the page settled every one: the first copy was right in 12, the later
one in 8.

Each report page is fetched once, exactly as received, and kept whole on disk. Its lines that speak of net income or
net loss are kept word for word in raw.sec_page_lines: its table rows, its sentences, and on a page with the figures
tagged in it (inline XBRL, since about 2019) each tagged net income figure with the words around it. The clean build
reads them (printed_sign) to settle a flip."""

from __future__ import annotations

import functools
import html
import re

# The SEC's names that net income is read from (clean.CONCEPTS), as a page tags them
NAMES = ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic")
# Words that name net income or net loss: "Net income", "Net loss", "Net (loss) income", "net losses", "NET EARNINGS"
NET = re.compile(r"\bnet\s*\(?\s*(?:income|loss(?:es)?|earnings|profit)\b", re.I)
# A line about something else that carries those words: per share figures, comprehensive income, the part that
# belongs to minority owners, a margin, a figure before tax or an adjusted one, what a sold business earned, one
# class of shares' part, or a pension plan's "net loss (gain)"
OTHER = re.compile(
    r"per\s+(?:basic|diluted|common|ordinary|weighted|limited|unit|share)|per\s*share|comprehensive|"
    r"non-?controlling|minority|margin|%|before\s+(?:income\s+)?tax|adjusted|ebitda|discontinu|alloca|\bgains?\b",
    re.I,
)
# A line named for a loss with its profit in brackets: "Net loss (income)", "Net (income) loss", "Net loss (gain)"
INVERTED = re.compile(
    r"\bnet\s+loss(?:es)?\s*\(\s*(?:income|gain|earnings|profit)\s*\)|"
    r"\bnet\s*\(\s*(?:income|gain|earnings|profit)\s*\)\s*loss",
    re.I,
)
LOSS = re.compile(r"\bloss(?:es)?\b", re.I)
GAIN = re.compile(r"\b(?:income|earnings|profit|gain)\b", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")  # a printed number
MINUS = "-−–—"  # a hyphen, a minus, and the dashes some pages print as one
SAME = 0.005  # a printed number this close to the tagged figure is that figure
# Two net income figures for one period this close in size, one above zero and one below, are one figure with its sign
# turned, rounded or not
TURNED = 0.05
# A line found by its number alone needs this many digits that count, zeros at either end left out. A shorter number
# turns up on other lines by chance: graded on 2026-12-01 against the place each page tags the figure itself, a line
# found by one or two digits printed the other sign 1 time in 8, one found by three or more 1 time in 300
DIGITS = 3
WINDOW = 300  # characters of a sentence kept on each side of the words


def _text(fragment: str) -> str:
    """A piece of a page as plain words: tags gone, entities read, spaces made one."""
    words = html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", words).strip()


def _contexts(page: str) -> dict[str, tuple[str | None, str | None, bool]]:
    """Each inline XBRL context: its period's first and last day, and whether it is one part of the company."""
    found = {}
    for m in re.finditer(r"<(?:xbrli:)?context\b[^>]*\bid=\"([^\"]+)\"(.*?)</(?:xbrli:)?context>", page, re.S | re.I):
        body = m.group(2)
        start = re.search(r"<(?:xbrli:)?startDate>\s*([^<\s]+)", body, re.I)
        end = re.search(r"<(?:xbrli:)?endDate>\s*([^<\s]+)", body, re.I)
        found[m.group(1)] = (start and start.group(1), end and end.group(1), bool(re.search(r"segment", body, re.I)))
    return found


def _row_around(page: str, at: int) -> str:
    """The plain words of the table row a position sits in, or none."""
    start = page.rfind("<tr", 0, at)
    end = page.find("</tr>", at)
    if start < 0 or end < 0 or page.rfind("</tr>", start, at) >= 0:
        return ""
    return " | ".join(
        c for c in (_text(c) for c in re.findall(r"<t[dh]\b.*?</t[dh]>", page[start : end + 5], re.S | re.I)) if c
    )


def lines(page: str) -> list[dict]:
    """The lines of a report page that speak of net income or net loss, word for word, in page order: each table row
    (cells split by " | "), each tagged net income figure with the words around it and the row it sits in, and each
    sentence with a dollar figure."""
    found = []
    for m in re.finditer(r"<tr\b.*?</tr>", page, re.S | re.I):
        cells = [c for c in (_text(c) for c in re.findall(r"<t[dh]\b.*?</t[dh]>", m.group(0), re.S | re.I)) if c]
        row = " | ".join(cells)
        if cells and NET.search(row):
            found.append({"at": m.start(), "kind": "row", "text": row})
    contexts = _contexts(page)
    for m in re.finditer(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", page, re.S | re.I):
        attrs = m.group(1)
        name = re.search(r'\bname="(?:[\w-]+:)?([^"]+)"', attrs)
        if not name or name.group(1) not in NAMES:
            continue
        context = re.search(r'\bcontextRef="([^"]+)"', attrs)
        start, end, part = contexts.get(context.group(1) if context else "", (None, None, False))
        scale = re.search(r'\bscale="(-?\d+)"', attrs)
        found.append(
            {
                "at": m.start(),
                "kind": "fact",
                "tag": name.group(1),
                "period_start": start,
                "period_end": end,
                "segment": part,
                "sign": "-" if re.search(r'\bsign="-"', attrs) else "",
                "scale": int(scale.group(1)) if scale else 0,
                "text": _text(m.group(2)),
                "before": _text(re.sub(r"^[^<]*>", "", page[max(0, m.start() - 3000) : m.start()]))[-WINDOW:],
                "after": _text(re.sub(r"<[^>]*$", "", page[m.end() : m.end() + 3000]))[:30],
                "row": _row_around(page, m.start()),
            }
        )
    # the sentences outside the tables: a table's rows are read above, cell by cell
    words = _text(re.sub(r"<(script|style|table)\b.*?</\1>", " ", page, flags=re.S | re.I))
    last = -1
    for m in NET.finditer(words):
        if m.start() < last:
            continue
        stop = words.rfind(". ", 0, m.start())
        start = max(stop + 2 if stop >= 0 else 0, m.start() - WINDOW)
        end = words.find(". ", m.end())
        end = min(end if end >= 0 else len(words), m.end() + WINDOW)
        sentence = words[start:end]
        if "$" in sentence and re.search(r"\d", sentence):
            found.append({"at": None, "kind": "sentence", "text": sentence})
            last = end
    return found


def _forms(size: float) -> list[str]:
    """How a page may print a figure of this size: in dollars, in thousands, in millions whole or with one or two
    decimals, in billions with one or two decimals. Longest first, so 8,257,510 is found before 8,258."""
    out = {f"{size:,.0f}", f"{size / 1e3:,.0f}"}
    if size >= 1e5:
        out |= {f"{size / 1e6:,.1f}", f"{size / 1e6:,.2f}"}
    if size >= 1e6:
        out.add(f"{size / 1e6:,.0f}")  # a large company's statements: 2,977 for 2,977 million
    if size >= 1e8:
        out |= {f"{size / 1e9:,.1f}", f"{size / 1e9:,.2f}"}
    return sorted((f for f in out if f.strip("0.,")), key=len, reverse=True)


@functools.lru_cache(maxsize=4096)
def _number(form: str) -> re.Pattern:
    """A printed number of that form, not part of a longer one."""
    return re.compile(rf"(?<![\d.,]){re.escape(form)}(?![\d]|[.,]\d)")


def _bracketed(text: str, start: int, end: int) -> bool:
    """Whether the number at text[start:end] is printed in brackets or with a minus: "(8,257,510)", "$ (10.1 | )",
    "-6,316". A bracket may sit across the cell line, as pages split "(8,257,510" and ")" into two cells, and some
    pages drop the closing one: "( 1,857,430 | $"."""
    before = text[:start].rstrip(" $|")
    return before.endswith("(") or (
        bool(before) and before[-1] in MINUS and not before[:-1].rstrip().endswith(("|", "$"))
    )


def _signs_for(label: str) -> tuple[int, int]:
    """What a line's name says a number on it is: the sign of one printed plain, and of one in brackets. "Net income
    (loss)": a profit plain, a loss in brackets. "Net loss": a loss either way. "Net loss (income)": a loss plain, a
    profit in brackets."""
    if INVERTED.search(label):
        return -1, 1
    if LOSS.search(label) and not GAIN.search(label):
        return -1, -1
    return 1, -1


def _digits(form: str) -> int:
    """How many digits of a printed number count: 64.3 has three, 87,000 two, 0.4 one."""
    return len(re.sub(r"\D", "", form).strip("0"))


def _unclear(label: str, rest: str) -> bool:
    """Whether a line named for a loss alone prints some of its numbers in brackets and some not. Then nothing says
    which are the losses: "Net loss | 21,634 | (7,910) | (8,771)" printed a profit and two losses."""
    alone = LOSS.search(label) and not GAIN.search(label) and not INVERTED.search(label)
    return bool(alone) and len({_bracketed(rest, m.start(), m.end()) for m in NUMBER.finditer(rest)}) > 1


def _row_signs(row: str, size: float, tagged: str | None = None) -> list[int]:
    """Each sign the row prints the figure with. None when the row is about something else, or its name does not say
    how to read it. A row found by the figure's number alone needs a number long enough not to be another figure's.
    tagged: the number as printed where the page tags the figure as net income on this row. Then the row's name only
    says how to read it, and the number is the figure itself, however short."""
    cells = row.split(" | ")
    label = cells[0]
    if tagged is None and (not NET.search(label) or OTHER.search(label)):
        return []
    rest = " | ".join(cells[1:])
    if _unclear(label, rest):
        return []
    plain, bracketed = _signs_for(label)
    for form in [tagged] if tagged else [f for f in _forms(size) if _digits(f) >= DIGITS]:
        signs = [bracketed if _bracketed(rest, m.start(), m.end()) else plain for m in _number(form).finditer(rest)]
        if signs:
            return signs
    return []


def _fact_sign(fact: dict, size: float) -> int | None:
    """The sign a tagged figure is printed with. In a table row, the row says it: brackets, or a line named for a loss
    alone. In a sentence, the words before it do: "net losses of ... $4.9 million". None when neither shows it, when
    the row prints the figure both ways, or when a row named for a loss alone mixes brackets and none."""
    if fact["row"]:
        label, _, rest = fact["row"].partition(" | ")
        if _unclear(label, rest):
            return None
        signs = _row_signs(fact["row"], size, tagged=re.sub(r"[^\d.,]", "", fact["text"]).strip(".,") or None)
        if signs:
            return signs[0] if len(set(signs)) == 1 else None
        plain, bracketed = _signs_for(label)
        before, after = fact["before"].rstrip(" $|"), fact["after"].lstrip(" |")
        in_brackets = (before.endswith("(") and after.startswith(")")) or (before and before[-1] in MINUS)
        return bracketed if in_brackets else plain
    before, after = fact["before"].rstrip(" $"), fact["after"].lstrip()
    return _words_sign(fact["before"], (before.endswith("(") and after.startswith(")")) or before[-1:] in MINUS)


def _words_sign(before: str, in_brackets: bool) -> int | None:
    """The sign a sentence gives a figure: what the nearest words before it that name net income or a loss say, and
    whether it is in brackets. "a net loss of $4.2 million" is a loss, "net income (loss) of $8.1 million, $(3.8
    million)" a profit, then a loss. None when no such words come before it."""
    named = list(NET.finditer(before))
    if not named:
        return None
    plain, bracketed = _signs_for(before[named[-1].start() :])
    return bracketed if in_brackets else plain


def _sentence_sign(sentence: str, size: float) -> int | None:
    """The sign a sentence gives the figure, from the words before it. A figure in millions must say so: "4.2" alone
    is not 4.2 million."""
    for form in _forms(size):
        for m in _number(form).finditer(sentence):
            tail = sentence[m.end() : m.end() + 12].lower()
            if size >= 1e5 and "," not in form and not re.match(r"\s*\)?\s*(million|billion|thousand)", tail):
                continue
            sign = _words_sign(sentence[: m.start()], _bracketed(sentence, m.start(), m.end()))
            if sign:
                return sign
    return None


def printed_sign(
    found: list[dict], val: float, period_start: str | None = None, period_end: str | None = None
) -> int | None:
    """The sign the page prints a net income figure with: 1 or -1, or None when the page does not show it.
    Each place the page prints the figure says a sign: where it tags the figure for that period, and each table row
    named for net income or net loss that prints its number. Every place must say the same. One that differs may be
    another figure of the same size, or a line the report named wrongly, and nothing on the page says which, so the
    page then shows nothing. A row that prints the figure both ways, as a statement of equity moving it between
    columns can, says nothing. With no such place at all, the sentences that give the figure decide, as "a net loss
    of approximately $4.2 million" does, when they all agree."""
    size = abs(val)
    if not size:
        return None
    votes, rows_seen = [], set()
    for line in found:
        if line["kind"] == "fact":
            if line["period_start"] != period_start or line["period_end"] != period_end or line["segment"]:
                continue
            shown = re.sub(r"[^\d.]", "", line["text"])
            try:
                if abs(float(shown) * 10 ** line["scale"] - size) > SAME * size:
                    continue
            except ValueError:
                continue
            sign = _fact_sign(line, size)
            if sign:
                votes.append(sign)
            rows_seen.add(line["row"])
    for line in found:
        if line["kind"] == "row" and line["text"] not in rows_seen:
            signs = _row_signs(line["text"], size)
            if len(set(signs)) == 1:
                votes.append(signs[0])
    if not votes:
        said = (_sentence_sign(line["text"], size) for line in found if line["kind"] == "sentence")
        votes = [sign for sign in said if sign]
    return votes[0] if len(set(votes)) == 1 else None
