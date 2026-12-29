"""Old report pages set as plain text: their tables, found by where each number stands on its line.

Until 2009 many companies filed a report as plain text, with its statements laid out in spaces, and some web pages set
theirs the same way (<pre>). Such a page has no table for the reader to find (old_pages.blocks). This turns its lines
into the same lines and tables a web page gives, so the reader reads both by one set of rules:

  a line with numbers  ends in one or more of them, set apart from its name by two spaces or a row of dots
  a table              a run of such lines, with the names between them. A title, a unit, a sentence, or a heading
                       set over the numbers again ends it
  a column             the numbers of a table that end at the same place, give or take ENDS characters: a page sets
                       them to the right
  a heading            the lines just above the first number that stand over the columns. Each word over two columns
                       or more spans them, as "Three Months Ended" does

A line whose numbers fit no column, or of which two fit one, gives none: a figure is left blank rather than guessed."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from functools import cached_property

from engine import old_pages
from engine.old_pages import Cell, Table

ENDS = 2  # how many characters apart two numbers of one column may end
LONGEST = 8  # how many lines with no numbers may follow each other within a table
HEADINGS = 9  # how many lines above the first number may be its headings
FULL = 60  # how many characters long a line is at least, when its sentence goes on in the next
NEAR = 12  # how far from a column's middle a heading that stands over none may be

MARKUP = re.compile(r"</?[a-z][^>\n]*>", re.I)
MARKS = re.compile(r"^\s*(<(s|c|caption|fn|r|f\d+)>\s*)+$", re.I)
LEADERS = re.compile(r"(?:\s?\.){3,}|(?:\s?_){3,}(?=\s)")
RULE = re.compile(r"^(?=.*[-=_–—*]{4})[-=_–—\s*|+]+$")
RULED = re.compile(r"^[-=_–—]{4,}$")
PIECE = re.compile(r"\S+(?: \S+)*")
WORD = re.compile(r"\S+")
LAST = frozenset("0123456789)-–—‒―_*†‡.leLE")  # what a number may end with, a bracket, a dash or "nil" among them
SIGNS = ("$", "(", ")", "%", ")%", "$(", "($")
PAGE_NUMBER = re.compile(r"^\s*(?:page\s+)?[-–—]?\s*(?:F-?)?\d{1,3}\s*[-–—]?\s*$", re.I)
NOTES = re.compile(r"^\s*\(?(see|the)\b.*\bnotes\b|\baccompanying\s+notes\b|^\s*notes\s+to\b", re.I)
TAGGED = re.compile(r"<(?:tr|td|p|br|div)\b", re.I)


@dataclass
class Piece:
    """A word or words on a line, and where they stand."""

    text: str
    start: int
    end: int  # one past the last character

    @cached_property
    def number(self) -> bool:
        return self.text not in SIGNS and self.text[-1:] in LAST and old_pages.value(self.text) is not None

    @property
    def last_digit(self) -> int:
        """Where the number ends, its closing bracket or percent sign left aside."""
        return self.start + len(self.text.rstrip(")%* "))


def is_text(page: str) -> bool:
    """Whether a page is plain text: it holds no web page's lines or tables."""
    return not TAGGED.search(page)


def _clean(line: str) -> str:
    """A line as it shows: marks gone, each other character where it stands."""
    if MARKS.match(line):
        return ""
    line = MARKUP.sub("", line) if "<" in line else line
    line = html.unescape(line) if "&" in line else line
    return line.translate(old_pages.ODD).expandtabs(8).rstrip()


def _pieces(line: str) -> list[Piece]:
    """The line's pieces: words apart by two spaces or a row of dots, and each number of a run of numbers."""
    line = LEADERS.sub(lambda m: " " * len(m.group(0)), line)
    out = []
    for m in PIECE.finditer(line):
        whole = Piece(m.group(0), m.start(), m.end())
        words = [whole]
        if " " in whole.text and (whole.text[-1] in LAST or whole.text[-1] in "$%("):
            words = [Piece(w.group(0), m.start() + w.start(), m.start() + w.end()) for w in WORD.finditer(whole.text)]
        if len(words) > 1 and not all(w.text in SIGNS or w.number for w in words):
            words = [whole]
        out += [w for w in words if not RULED.match(w.text)]
    return out


def _years(pieces: list[Piece]) -> bool:
    """Whether a line's numbers are years over the columns."""
    numbers = [p for p in pieces if p.number]
    return bool(numbers) and all(old_pages._is_year(p.text) for p in numbers)


def _has_numbers(pieces: list[Piece]) -> bool:
    """Whether a line ends in numbers set apart from its name, and they are no years."""
    if not pieces or _years(pieces):
        return False
    tail = [p for p in pieces if p.text not in SIGNS]
    return bool(tail) and tail[-1].number and (len(tail) > 1 or tail[0].start >= 20)


def _ends_table(line: str) -> bool:
    """Whether a line with no numbers is no part of a table: a title, a unit, the notes or a sentence."""
    s = line.strip()
    if (
        old_pages._title_of(s)
        or NOTES.search(s)
        or re.match(r"^\(?\s*(amounts?\s+)?(dollars\s+)?in\s+\$?\s*\w", s, re.I)
    ):
        return bool(old_pages._title_of(s) or NOTES.search(s) or old_pages.UNIT.search(s))
    return len(s) > 60 and "   " not in s and bool(old_pages.PROSE.search(s)) and len(s.split()) >= 8


def _columns(rows: list[list[Piece]]) -> list[tuple[int, int, int]]:
    """Each column of a table: where its numbers end, and from where to where they stand."""
    ends: dict[int, int] = {}
    for pieces in rows:
        for p in pieces:
            if p.number and p is not pieces[0] or (p.number and p.start >= 20):
                ends[p.last_digit] = ends.get(p.last_digit, 0) + 1
    groups: list[list[int]] = []
    for e in sorted(ends):
        if groups and e - groups[-1][-1] <= ENDS:
            groups[-1].append(e)
        else:
            groups.append([e])
    out = []
    for g in groups:
        at = max(g, key=lambda e: ends[e])
        starts = [
            p.start
            for pieces in rows
            for p in pieces
            if p.number and p is not pieces[0] and p.last_digit in range(g[0], g[-1] + 1)
        ]
        out.append((at, min(starts, default=at - 1), g[-1] + 1))
    return out


def _column_of(p: Piece, columns: list[tuple[int, int, int]]) -> int | None:
    """The column a number ends in."""
    near = [(abs(p.last_digit - at), i) for i, (at, _, _) in enumerate(columns)]
    d, i = min(near, default=(99, 0))
    return i if d <= 2 * ENDS else None


def _split_name(pieces: list[Piece], columns: list[tuple[int, int, int]]) -> list[Piece]:
    """A line whose name runs up to its first number with one space between: the two set apart, when that number ends
    in a column the line holds no other number for."""
    first = pieces[0]
    m = re.match(r"^(.*\S) (\$ ?)?(\(?[\d,]*\.?\d+\)?)$", first.text)
    if not m or not re.search(r"[A-Za-z]", m.group(1)):
        return pieces
    number = Piece(m.group(3), first.start + m.start(3), first.end)
    column = _column_of(number, columns)
    if not number.number or column is None or abs(number.last_digit - columns[column][0]) > ENDS:
        return pieces
    if column in {_column_of(p, columns) for p in pieces[1:] if p.number}:
        return pieces
    return [Piece(m.group(1), first.start, first.start + m.end(1)), number, *pieces[1:]]


def _row(pieces: list[Piece], columns: list[tuple[int, int, int]]) -> list[Cell]:
    """A line's name and numbers as cells: the name in the first, each number in its column's. Two numbers in one
    column, or one in none, and the line gives its name alone."""
    pieces = _split_name(pieces, columns)
    name, numbers, bracket = [], {}, ""
    fits = True
    for i, p in enumerate(pieces):
        if p.text in SIGNS:
            bracket = "(" if "(" in p.text else ""
            continue
        if p.number and (i or p.start >= 20):
            column = _column_of(p, columns)
            if column is None or column in numbers:
                fits = False
                continue
            numbers[column] = p.text if p.text.startswith("(") else bracket + p.text
        elif not numbers:
            name.append(p.text)
        bracket = ""
    cells = [Cell(" ".join(name), 0, 1)] if name else []
    return cells + ([Cell(text, column + 1, 1) for column, text in sorted(numbers.items())] if fits else [])


def _over(p: Piece, columns: list[tuple[int, int, int]]) -> list[int]:
    """The columns a heading stands over, or the one it is nearest."""
    over = [i for i, (_, start, end) in enumerate(columns) if p.start < end and p.end > start]
    if over:
        return over
    middle = (p.start + p.end) / 2
    d, i = min((abs(middle - (start + end) / 2), i) for i, (_, start, end) in enumerate(columns))
    return [i] if d <= NEAR else []


def _heading(pieces: list[Piece], columns: list[tuple[int, int, int]]) -> list[Cell] | None:
    """A line above a table's numbers as heading cells, or None when it is no heading of its columns: it stands over
    none, or one piece stands over them all beside the page's middle, as a title does."""
    cells, stands = [], False
    for p in pieces:
        over = _over(p, columns)
        if not over or (p.start < 20 and p.end < columns[0][1]):
            cells.append(Cell(p.text, 0, 1))
            continue
        if len(pieces) == 1 and len(columns) > 2 and len(over) == len(columns):
            return None
        if len(pieces) == 1 and p.start < columns[0][1] - 2 * NEAR:
            return None
        stands = True
        marks = [m.start() for m in old_pages.DATE.finditer(p.text)]
        if len(marks) != len(over):
            marks = [m.start() for m in old_pages.YEAR.finditer(p.text)]
        if len(over) > 1 and len(marks) == len(over) and marks[0] == 0:
            for column, a, b in zip(over, marks, [*marks[1:], None], strict=True):
                cells.append(Cell(p.text[a:b].strip(), column + 1, 1))
        else:
            cells.append(Cell(p.text, over[0] + 1, over[-1] - over[0] + 1))
    return cells if stands else None


def _sentences(lines: list[str]) -> dict[int, str]:
    """Each line that reads as a statement's title but starts a sentence, with that sentence: "Condensed unaudited
    balance sheets for the years ended September 30," goes on "2006 and 2005 ... are as follows:". The line fills the
    page, and the next goes on at the left edge."""
    out: dict[int, str] = {}
    for k, line in enumerate(lines[:-1]):
        if len(line) < FULL or not old_pages._title_of(line.strip()):
            continue
        end = k + 1
        while end < len(lines) and len(lines[end - 1]) >= FULL and re.match(r"\s{0,2}[^\s(<-]", lines[end]):
            end += 1
        whole = " ".join(x.strip() for x in lines[k:end])
        if not old_pages._title_of(whole):
            out[k] = whole
    return out


def blocks(text: str) -> list[str | Table]:
    """A plain text page in order: each line of text, and each table."""
    lines = [_clean(line) for line in text.splitlines()]
    pieces = [[] if RULE.match(line) else _pieces(line) for line in lines]
    data = [_has_numbers(p) and not PAGE_NUMBER.match(line) for p, line in zip(pieces, lines, strict=True)]
    out: list[str | Table] = []
    sentences = _sentences(lines)
    done = 0  # the lines before this one are read
    i = 0
    while i < len(lines):
        if not data[i]:
            i += 1
            continue
        last, quiet, j = i, 0, i + 1
        while j < len(lines) and quiet <= LONGEST:
            if data[j]:
                last, quiet = j, 0
            elif lines[j].strip() and not RULE.match(lines[j]) and not PAGE_NUMBER.match(lines[j]):
                again = _years(pieces[j]) or bool(old_pages.DATE.search(lines[j]) and lines[j][:20].strip() == "")
                if _ends_table(lines[j]) or again:
                    break
                quiet += 1
            j += 1
        body = [k for k in range(i, last + 1) if pieces[k] and not PAGE_NUMBER.match(lines[k])]
        columns = _columns([pieces[k] for k in body if data[k]])
        heads: list[list[Cell]] = []
        top = i
        for k in range(i - 1, max(done, i - HEADINGS * 2) - 1, -1):
            if not lines[k].strip() or RULE.match(lines[k]):
                continue
            if k in sentences:
                break
            standing = any(c.col for row in heads for c in row)
            unit = old_pages.UNIT.search(lines[k]) and not old_pages._title_of(lines[k].strip())
            if unit and not standing and len(lines[k].strip()) <= 100:
                heads.append([Cell(lines[k].strip(), 0, 1)])  # the unit set below the headings
                top = k
                continue
            if len(heads) == HEADINGS or (_ends_table(lines[k]) and not _years(pieces[k])):
                break
            cells = _heading(pieces[k], columns)
            if cells is None:
                if pieces[k][-1].end < columns[0][1] and not standing:
                    heads.append([Cell(lines[k].strip(), 0, 1)])  # a name above the first number, such as "ASSETS"
                    top = k
                    continue
                break
            heads.append(cells)
            top = k
        out += [
            sentences.get(k, lines[k].strip())
            for k in range(done, top)
            if lines[k].strip() and not RULE.match(lines[k])
        ]
        rows = heads[::-1] + [_row(pieces[k], columns) if data[k] else [Cell(lines[k].strip(), 0, 1)] for k in body]
        out.append(Table([row for row in rows if row]))
        done = i = last + 1
    rest = range(done, len(lines))
    return out + [sentences.get(k, lines[k].strip()) for k in rest if lines[k].strip() and not RULE.match(lines[k])]
