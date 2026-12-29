"""A report's own data file: its figures as filed, each tagged with its name, period and unit.

The SEC's tables (raw.sec_facts) are made from these files. For a few reports they hold none of the figures, though
the report came with its file: Clorox's annual report of August 2026 is one. For those reports alone the file is read
(sec.pull_files). A filing's folder lists its files. The data file is its instance document: for a report that tags
its figures in its own page (inline, since about 2019) the one the SEC made from that page, <name>_htm.xml, and for an
older one the .xml file beside the schema and its link files.

Only the figures the SEC's tables would hold are kept: the company's own, with no dimension such as a segment or a
class of shares, in dollars, shares or dollars per share, under the standard names (us-gaap, dei, srt, ifrs-full,
invest). A file filed for several companies at once gives its figures with no dimension for the first of them, and
the others' under a dimension: a company only named in it gets none of them. A figure given twice keeps its most exact
value. Two values just as exact that disagree keep neither.

A report the tables hold is read for one line alone, its retained earnings under a name of the company's own, when its
balance sheet there gives none (sec.retained_files_to_read). The tables hold only the standard names, and Microsoft's
reports from December 2010 to June 2012 gave its retained deficit only as
msft:RetainedEarningsAccumulatedDeficitAndAccumulatedOtherComprehensiveIncomeLossNetOfTax. Then only the company's own
names that begin with the standard one (RETAINED) are kept, by the same rules.

A report the tables hold is read too for its weighted average share counts under names of the company's own, when its
statements there give an EPS and no average count for a period ending on its date (sec.share_files_to_read). Hudson
Pacific's 10-Q for its quarter to June 2013 gave its count, 56,075,747, only as
hpp:WeightedAverageNumberSharesOutstandingBasicAndDiluted. Then only the company's own names that begin with
AVERAGE_SHARES are kept, by the same rules: the clean layer chooses among them.

The file is read with expat alone, and a file that declares a document type or an entity is refused, so nothing in it
can make the reader fetch anything or grow without end."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.parsers import expat

INSTANCE = "http://www.xbrl.org/2003/instance"
ISO4217 = "http://www.xbrl.org/2003/iso4217"
NIL = "http://www.w3.org/2001/XMLSchema-instance nil"  # an attribute's name as the reader gives it
# Where each standard name lives, as the SEC's tables name its taxonomy. A company's own names are not in them
TAXONOMIES = [
    (re.compile(r"^http://fasb\.org/us-gaap/|^http://xbrl\.us/us-gaap/"), "us-gaap"),
    (re.compile(r"^http://xbrl\.sec\.gov/dei/|^http://xbrl\.us/dei/"), "dei"),
    (re.compile(r"^http://fasb\.org/srt/"), "srt"),
    (re.compile(r"^https?://xbrl\.ifrs\.org/taxonomy/[^/]+/ifrs-full$"), "ifrs-full"),
    (re.compile(r"^http://xbrl\.sec\.gov/invest/"), "invest"),
]
# The standard bodies' own homes, beside TAXONOMIES: no company's own name lives there
STANDARD = re.compile(r"^https?://(www\.)?(fasb\.org|xbrl\.sec\.gov|xbrl\.us|xbrl\.org|xbrl\.ifrs\.org|w3\.org)/")
# Retained earnings' standard name. A company's own name for its retained earnings that is read begins with it
RETAINED = "RetainedEarningsAccumulatedDeficit"
# The start of a weighted average share count's names, standard or a company's own, spelled out or cut short as
# WeightedAvg: Hudson Pacific's hpp:WeightedAverageNumberSharesOutstandingBasicAndDiluted
AVERAGE_SHARES = "WeightedAv"
USD, SHARES = (ISO4217, "USD"), (INSTANCE, "shares")
# The files beside the data file: its schema's link files, the SEC's own summary of the filing, and in a folder of 2009
# to 2013 the pages of the SEC's old viewer (R1.xml, R2.xml and so on) with their list of references (defnref.xml)
NOT_DATA = re.compile(r"_(cal|def|lab|pre|ref)\.xml$|^FilingSummary\.xml$|^R\d+\.xml$|^defnref\.xml$", re.I)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
# The report's fiscal year and period, as its cover names them
YEAR, PERIOD = "DocumentFiscalYearFocus", "DocumentFiscalPeriodFocus"


def data_file(names: list[str]) -> str | None:
    """The data file among a filing folder's files: the one the SEC made from an inline report's page, or else the
    only .xml file that is not a link file. None when the folder holds no such file, or more than one."""
    inline = [n for n in names if n.lower().endswith("_htm.xml")]
    if inline:
        return inline[0] if len(inline) == 1 else None
    other = [n for n in names if n.lower().endswith(".xml") and not NOT_DATA.search(n)]
    return other[0] if len(other) == 1 else None


@dataclass
class Read:
    """What a data file holds for one company: its figures, each (taxonomy, tag, unit, period_start, period_end,
    val, decimals), its fiscal year and period, and how many figures were left out, and why."""

    figures: list[tuple] = field(default_factory=list)
    fy: int | None = None
    fp: str | None = None
    other_company: int = 0  # figures with no dimension, of a company other than the one read for
    disagree: int = 0  # figures given twice, with two values just as exact that disagree


def _taxonomy(uri: str) -> str | None:
    return next((name for pattern, name in TAXONOMIES if pattern.match(uri)), None)


def _unit(parts: list[list[tuple]]) -> str | None:
    """A unit as the SEC's tables name it, from its measures: one part, or a numerator and a denominator."""
    if len(parts) == 1 and len(parts[0]) == 1:
        return {USD: "USD", SHARES: "shares"}.get(parts[0][0])
    if parts == [[USD], [SHARES]]:
        return "USD/shares"
    return None


def _exact(decimals: str | None) -> float:
    """How exact a value is: its decimals, INF for exact. One that does not say counts least."""
    if decimals is not None and decimals.strip().upper() == "INF":
        return float("inf")
    try:
        return int(decimals)
    except (TypeError, ValueError):
        return float("-inf")


def read(data: bytes, cik: int, own: str | None = None) -> Read:
    """The figures a data file gives for the company cik: only figures with no dimension, of that company, in a unit
    the SEC's tables hold, under a standard name. own: instead, only those under a name of the company's own that
    begins with it, such as RETAINED, each under the prefix the file gives the company's names: msft for Microsoft's."""
    contexts: dict[str, dict] = {}
    units: dict[str, list[list[tuple]]] = {}
    facts: list[tuple] = []  # taxonomy, tag, context, unit, decimals, value
    names: dict[str, list[str]] = {}  # each prefix's namespaces, innermost last
    now = {"context": None, "unit": None, "fact": None, "at": None, "text": []}

    def refuse(*_):
        raise ValueError("A data file that declares a document type or an entity is not read.")

    def named(prefix, uri):
        names.setdefault(prefix or "", []).append(uri)

    def unnamed(prefix):
        names[prefix or ""].pop()

    def mine(uri):
        """The prefix the file gives a namespace of the company's own names, or None for a standard one."""
        if _taxonomy(uri) or STANDARD.match(uri):
            return None
        prefixes = sorted(prefix for prefix, uris in names.items() if prefix and uris and uris[-1] == uri)
        return prefixes[0] if prefixes else uri

    def start(name, attrs):
        uri, _, local = name.rpartition(" ")
        now["text"] = []
        if uri == INSTANCE:
            if local == "context":
                now["context"] = attrs.get("id")
                contexts[now["context"]] = {"dims": False}
            elif local in ("segment", "scenario") and now["context"]:
                contexts[now["context"]]["dims"] = True
            elif local == "unit":
                now["unit"] = attrs.get("id")
                units[now["unit"]] = [[]]
            elif local == "unitDenominator" and now["unit"]:
                units[now["unit"]].append([])
            return
        taxonomy = _taxonomy(uri)
        if own is not None and not (taxonomy == "dei" and local in (YEAR, PERIOD)):
            taxonomy = mine(uri) if local.startswith(own) else None
        wanted = "unitRef" in attrs or (taxonomy == "dei" and local in (YEAR, PERIOD))
        if taxonomy and wanted and "contextRef" in attrs and attrs.get(NIL) not in ("true", "1"):
            now["fact"] = (taxonomy, local, attrs["contextRef"], attrs.get("unitRef"), attrs.get("decimals"))
            now["at"] = name

    def text(data):
        now["text"].append(data)

    def end(name):
        uri, _, local = name.rpartition(" ")
        said = "".join(now["text"]).strip()
        now["text"] = []
        if uri == INSTANCE:
            context = contexts.get(now["context"]) if now["context"] else None
            if local == "context":
                now["context"] = None
            elif local == "unit":
                now["unit"] = None
            elif context is not None and local in ("identifier", "startDate", "endDate", "instant"):
                context[local] = said
            elif local == "measure" and now["unit"]:
                prefix, _, measure = said.rpartition(":")
                home = names[prefix][-1] if names.get(prefix) else None
                units[now["unit"]][-1].append((home, measure))
        elif now["fact"] and name == now["at"]:
            facts.append((*now["fact"], said))
            now["fact"] = None

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    parser.ExternalEntityRefHandler = refuse
    parser.StartNamespaceDeclHandler = named
    parser.EndNamespaceDeclHandler = unnamed
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    try:
        parser.Parse(data, True)
    except expat.ExpatError as e:
        raise ValueError(f"Not a data file that can be read: {e}") from e

    found = Read()
    given: dict[tuple, list[tuple]] = {}  # each figure's values, with how exact each is
    for taxonomy, tag, context_id, unit_id, decimals, said in facts:
        context = contexts.get(context_id)
        if context is None or context["dims"]:
            continue
        try:
            whose = int(context.get("identifier", ""))
        except ValueError:
            whose = None
        if taxonomy == "dei" and tag in (YEAR, PERIOD):
            if whose == cik and tag == YEAR and said.isdigit():
                found.fy = int(said)
            elif whose == cik and tag == PERIOD and said:
                found.fp = said
            continue
        unit = _unit(units.get(unit_id, []))
        if unit is None:
            continue
        if whose != cik:
            found.other_company += 1
            continue
        try:
            val = float(said)
        except ValueError:
            continue
        instant = context.get("instant")
        begins, ends = (None, instant) if instant else (context.get("startDate"), context.get("endDate"))
        if not ends or not DATE.match(ends) or (begins is not None and not DATE.match(begins)):
            continue
        key = (taxonomy, tag, unit, begins[:10] if begins else None, ends[:10])
        given.setdefault(key, []).append((_exact(decimals), val, decimals))
    for key, values in given.items():
        most = max(exact for exact, _, _ in values)
        kept = sorted({(val, decimals or "") for exact, val, decimals in values if exact == most})
        if len({val for val, _ in kept}) > 1:
            found.disagree += 1
            continue
        val, decimals = kept[0]
        found.figures.append((*key, val, decimals or None))
    found.figures.sort(key=lambda f: tuple("" if v is None else str(v) for v in f))
    return found
