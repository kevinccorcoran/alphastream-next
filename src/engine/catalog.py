"""The warehouse's map of itself: what each table and view holds, what it is built from, the columns that name
each table's rows, and the columns that point at another table. The dashboard's Map tab draws it.

What the warehouse can say for itself, it does: its tables, views and columns are read from it, and a view's
sources come from its own SQL. The rest is written down here, because DuckDB keeps no SQL for a table and the
warehouse declares no keys. Every job ends by saving the map into the warehouse, so each copy carries the map of
what it holds: each description as the table's or view's own comment, the rest in the main schema.

Three things keep it true. The tests check each table's sources against the statements that built it, and that
every table and view has its entries here. Every job checks each key against the data again and saves how many
rows repeat it. And a table with no entry here gets no row in the saved map, so the Map tab flags it.

Each job also saves the statements it ran to make each table, the temp tables behind it included, with the rules
its code states in plain words.

And each job saves the filters: the choices that decide which rows a table holds, each one value in one file
(src/engine/targets.py for most). The Map's Details view draws each as a where on the table it applies to. Every
job checks each filter against the data and saves how many rows break it, so a value changed in the code but not
yet applied to the data shows.

And each job saves how many bad figures the checks found, per kind (src/engine/checks.py), beside the count at the
build before, so a jump shows."""

import json
import re
import time

import duckdb

from engine import checks, clean, defects, models_repo, pool, targets

LAYERS = {  # what each layer holds, said on the map
    "raw": "the SEC's data, the price index, Massive's daily bars and the old system's copy of them, exactly as "
    "received",
    "clean": "each company's quarters and the twelve months ending at each, every version as it went public, and "
    "each stock's bars as traded, with its splits and dividends",
    "features": "ratios as they could be known at each moment, and each company's place in the pool",
    "report": "views for looking only, with each quarter's newest numbers. The model never reads them",
    "defects": "each problem a fix closed, as the rows that had it before the fix, kept once and never changed",
}

ABOUT = {  # what each table and view holds, saved as its comment
    "raw.sec_companies": "Who each company is, as the SEC lists it. One row per company.",
    "raw.sec_filings": "Every filing each company made, with the time the SEC accepted it.",
    "raw.sec_facts": "Every number each company reported, one row per filing it appeared in. "
    "A restated number appears again under the later filing.",
    "raw.sec_tags": "The SEC's name for each kind of number, with its label and what it means.",
    "raw.sec_tickers": "A dated copy of the SEC's ticker list for each day fetched: "
    "which company held which ticker, on which exchange.",
    "raw.sec_daily": "Each day the daily job has fetched, and how many companies filed a report that day.",
    "raw.sec_page_lines": "The lines of report pages that speak of net income or net loss, word for word: table "
    "rows, sentences, and figures tagged in the page. Only for reports that gave a net income figure another report "
    "gave with the other sign. Line 0 says the page was read. The pages stay whole on disk.",
    "raw.sec_file_facts": "The figures of a report's own data file, one row per figure: only for reports whose "
    "figures the SEC's tables hold none of, and only figures with no dimension, in dollars, shares or dollars per share. "
    "For a report the tables hold whose balance sheet there gives equity and no retained earnings, only its retained "
    "earnings under a name of the company's own, its taxonomy the company's prefix, such as msft. "
    "For a report the tables hold whose statements there give an EPS and no average share count, only its weighted "
    "average share counts under names of the company's own, such as hpp. "
    "A row with no tag says the report was read, and names its data file: its taxonomy WeightedAv when read for the "
    "average share counts alone. The files stay whole on disk.",
    "raw.sec_old_page_figures": "The figures an old report's printed page gives, one row per figure: the core "
    "figures, such as revenue, net income and total assets, and the other lines of its income statement, balance sheet "
    "and cash flow statement, such as cost of revenue, inventory and capital spending, for the period the report covers. For 10-Ks and 10-Qs filed before the company's first "
    "report with figures in the SEC's tables. A row with no figure says the page was read. The pages stay on disk.",
    "raw.sec_old_page_replaced": "The rows of raw.sec_old_page_figures that a page read again replaced, as they "
    "were, with when: each page whose figures the reader came to read in another unit, whole, as first read.",
    "raw.price_index": "The US consumer price index each month, from FRED: what the same basket of everyday goods "
    "costs, with 1982 to 1984 at 100. A month is added again only when its value changes.",
    "raw.massive_daily": "Every US stock's open, high, low, close and volume for each session, from Massive: prices "
    "as traded, never adjusted for a later split or dividend, and volume from every US venue. A session is fetched "
    "until it has bars, for a week at most, so a later correction to a bar is not caught.",
    "raw.massive_splits": "Each stock split Massive lists, with the day it takes effect and its ratio. A split is "
    "added again only when what it says changes. One Massive withdraws stays.",
    "raw.massive_dividends": "Each dividend Massive lists, with its ex-dividend day and the cash paid per share as "
    "paid. A dividend is added again only when what it says changes. One Massive withdraws stays.",
    "raw.old_bars": "The old system's copy of Massive's daily bars for the stocks it followed, back to 2003, as "
    "exported once from its Postgres: prices adjusted for each split up to the day it fetched them, and most volumes "
    "stored as an integer's raw bits. processed_at is when it fetched each, on Amsterdam's clock.",
    "raw.old_delisted_bars": "The same for the stocks it followed that were delisted.",
    "raw.old_splits": "The splits the old system kept, a small part of Massive's list.",
    "raw.old_dividends": "The dividends the old system kept.",
    "raw.old_tickers": "The delisted tickers the old system knew, with each one's company (cik) where it had one, "
    "exchange, type and the days it was listed and delisted, as it last saw them.",
    "clean.bars": "Each stock's open, high, low, close and volume for each session, as traded: Massive's daily bars, "
    "and before them the old system's copy put back as traded. source says which. A ticker is as the source gives "
    "it, not yet tied to a company.",
    "clean.prices": "Each stock's close for each session it traded, with its last close before, the split and the "
    "dividend between the two, the pool's member that held the ticker that day, when it was known, and what to look "
    "at: a split the price does not show, left out, or a jump with no split.",
    "clean.concepts": "The numbers the warehouse keeps, such as revenue, and the SEC names each one is read from, "
    "in priority order.",
    "clean.pool": "Every company's type, and whether it is in the pool the model picks from, and why.",
    "clean.subsidiaries": "Each member of the pool the model never ranks from a day on, with the member it belongs to "
    "and why: a subsidiary that files its reports with its parent, a member that reports another's figures, or a "
    "company Kevin took out of the ranks because most of its core figures are faulty. Each stays in the pool, keeps "
    "being fetched and keeps its figures.",
    "clean.reported": "Every reported number the warehouse uses, under the number it stands for, "
    "with the time it became public.",
    "clean.bad_figures": "Each figure a check found that cannot be right, with its kind, the figure it was "
    "tested against and what the clean layer does with it: turned back, left out or emptied. "
    "So the model never reads it as filed.",
    "clean.quarter_values": "Each number for one single quarter, every version: "
    "year to date figures turned into quarters. A quarter is empty from the moment a figure behind it cannot be known.",
    "clean.fundamentals": "One row per company, quarter and version, with every number as known "
    "when that version became public, and each figure in dollars again in August 2012 dollars beside it, "
    "the same size in every year.",
    "clean.fundamentals_trailing": "The twelve months ending at each quarter, with clean.fundamentals' rows and "
    "columns: one row per company, quarter and version. A figure that adds up, such as revenue, is the last four "
    "quarters added up, each as known when the row went public, and empty unless the four span a year. A balance is "
    "the quarter's end's. Each figure in dollars again in August 2012 dollars beside it.",
    "clean.faulty_records": "Each faulty figure the checks on the numbers found: a company's quarter whose figure is "
    "wrong, emptied in clean.fundamentals, or blank where its reports do not explain it. With the check that found it, "
    "its ticket, what is done with it (fixable, look or remove record), the approved fix whose rule fills it, whether "
    "taking the company out is proposed, and the figure as it stood.",
    "features.ratios_as_known": "Margins, returns and growth per company, quarter and version, "
    "as they could be known at that moment. Size and growth also in August 2012 dollars. "
    "Try fix and later tests read it. For looking at the newest numbers, use report.ratios_latest.",
    "features.ranks": "Each company's place in the pool at each month's end, from 0 to 1 for each figure, "
    "against that day's pool and inside its size group, from the numbers public by then.",
    "report.fundamentals_latest": "Each quarter's newest version, with how many years back it is. "
    "Money in August 2012 dollars only: clean.fundamentals has it as filed. For looking only: the model uses the version public on its decision date.",
    "report.ratios_latest": "The ratios worked out from each quarter's newest numbers, corrections made later "
    "included, with how many years back it is. Size and growth in August 2012 dollars only. For looking only: the model uses the ratios as known on its "
    "decision date.",
    "report.fundamentals_trailing_years": "One row per company and year counted back from its newest quarter: "
    "four quarters added up, and the balance at the year's end, money in August 2012 dollars. "
    "Not the fiscal year. Every quarter's newest numbers, for looking: a test reads clean.fundamentals_trailing.",
    "report.income_statement_trailing_years": "The income statement's numbers per year counted back, "
    "in August 2012 dollars.",
    "report.balance_sheet_trailing_years": "The balance sheet's numbers per year counted back, in August 2012 dollars.",
    "report.cash_flow_trailing_years": "The cash flow statement's numbers per year counted back, "
    "in August 2012 dollars.",
}

# What each table is built from. An empty list says nothing in the warehouse feeds it: the raw tables hold the
# SEC's files, and clean.concepts holds the engine's own list of names. A view has no entry: its SQL says it.
BUILT_FROM = {
    "raw.sec_companies": [],
    "raw.sec_filings": [],
    "raw.sec_facts": [],
    "raw.sec_tags": [],
    "raw.sec_tickers": [],
    "raw.sec_daily": [],
    "raw.sec_page_lines": [],
    "raw.sec_file_facts": [],
    "raw.sec_old_page_figures": [],
    "raw.sec_old_page_replaced": ["raw.sec_old_page_figures"],  # its rows, as they were before a page was read again
    "raw.price_index": [],
    "raw.massive_daily": [],
    "raw.massive_splits": [],
    "raw.massive_dividends": [],
    "raw.old_bars": [],
    "raw.old_delisted_bars": [],
    "raw.old_splits": [],
    "raw.old_dividends": [],
    "raw.old_tickers": [],
    "clean.concepts": [],
    # decided from the SEC's company records, their filings and the day's ticker list, also saved in raw.sec_tickers
    "clean.pool": ["raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"],
    # the members' reports filed together with another company, and who the SEC's tables put their figures under
    "clean.subsidiaries": ["raw.sec_filings", "raw.sec_facts", "clean.pool"],
    # each reads the SEC's numbers with a co-filer's under its member, and none of a company the pool leaves out. And
    # the old report pages' figures, each company's former names telling a page that may be another company's
    "clean.bad_figures": [
        "raw.sec_facts",
        "raw.sec_file_facts",
        "raw.sec_old_page_figures",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_page_lines",
        "clean.concepts",
        "clean.pool",
    ],
    # and the old report pages' numbers, after the checks the pages take on their own, which read the printed sign
    "clean.reported": [
        "raw.sec_facts",
        "raw.sec_file_facts",
        "raw.sec_old_page_figures",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_page_lines",
        "clean.concepts",
        "clean.bad_figures",
        "clean.pool",
    ],
    # and each average share count as its own year's reports gave it, read from each filing's readings (#120), the
    # old report pages' counts among them after the checks the pages take on their own
    "clean.quarter_values": [
        "clean.reported",
        "raw.sec_facts",
        "raw.sec_file_facts",
        "raw.sec_old_page_figures",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_page_lines",
        "clean.concepts",
        "clean.bad_figures",
        "clean.pool",
    ],
    # and the old report pages' figures, which only fill where the filings give none, and the quarters a filing
    # gives its own EPS for, which judge a share count far too small (#260); and what the checks on the numbers read,
    # which correct or empty a filing's share count that only the pages' figures show too small
    "clean.fundamentals": [
        "clean.quarter_values",
        "clean.reported",
        "clean.pool",
        "raw.price_index",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_facts",
        "raw.sec_file_facts",
        "raw.sec_old_page_figures",
        "raw.sec_page_lines",
        "clean.concepts",
        "clean.bad_figures",
    ],
    # and the wrong figures among the versions the old report pages add, worked out from counts after the checks
    "clean.faulty_records": [
        "clean.fundamentals",
        "clean.quarter_values",
        "clean.reported",
        "clean.concepts",
        "clean.bad_figures",
        "raw.sec_facts",
        "raw.sec_file_facts",
        "raw.sec_old_page_figures",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_page_lines",
        "clean.pool",
    ],
    "clean.fundamentals_trailing": ["clean.fundamentals"],
    "features.ratios_as_known": ["clean.fundamentals"],
    "features.ranks": ["features.ratios_as_known", "clean.pool", "clean.subsidiaries"],
    "clean.bars": [
        "raw.massive_daily",
        "raw.massive_splits",
        "raw.old_bars",
        "raw.old_delisted_bars",
        "raw.old_splits",
    ],
    "clean.prices": [
        "clean.bars",
        "clean.pool",
        "raw.massive_splits",
        "raw.massive_dividends",
        "raw.old_splits",
        "raw.old_dividends",
        "raw.old_tickers",
    ],
}

# The columns that name one row of each table. Only clean.fundamentals, clean.fundamentals_trailing and the features
# tables enforce theirs, with an index. Every job counts the rows that repeat each of the others, and the map says so. raw.sec_facts has no key.
KEYS = {
    "raw.sec_companies": ["cik"],
    "raw.sec_filings": ["cik", "accession_number"],  # the SEC lists a few filings twice, row for row
    "raw.sec_tags": ["taxonomy", "tag"],
    "raw.sec_tickers": ["fetched_at", "ticker"],  # one copy of the ticker list a day
    "raw.sec_daily": ["day"],
    "raw.sec_page_lines": ["accession_number", "line"],
    # a figure once per report, and one row with no tag per company that read the report
    "raw.sec_file_facts": ["cik", "accession_number", "taxonomy", "tag", "unit", "period_start", "period_end"],
    # a figure once per page and period, and one row with no figure per company the page was read for
    "raw.sec_old_page_figures": ["cik", "accession_number", "figure", "period_end", "days"],
    # a page's rows once, as first read: a page replaced again keeps its first rows here
    "raw.sec_old_page_replaced": ["cik", "accession_number", "figure", "period_end", "days"],
    "raw.price_index": ["month", "fetched_at"],  # a month again only when its value changed
    "raw.massive_daily": ["ticker", "day", "fetched_at"],  # a session fetched again adds only bars new or changed
    "raw.massive_splits": ["id", "fetched_at"],  # Massive's own id for each event
    "raw.massive_dividends": ["id", "fetched_at"],
    "raw.old_bars": ["ticker", "date"],  # one copy of the old system's tables, exported once
    "raw.old_delisted_bars": ["ticker", "date"],
    "raw.old_splits": ["id"],
    "raw.old_dividends": ["id"],
    "raw.old_tickers": ["ticker"],
    "clean.pool": ["cik"],
    "clean.bars": ["ticker", "day"],
    "clean.prices": ["ticker", "day"],
    "clean.subsidiaries": ["cik"],
    "clean.concepts": ["concept", "priority"],
    # a period's figure again from each moment a judgement behind it changed, under the filing it came from (#120)
    "clean.reported": ["cik", "concept", "accn", "period_start", "period_end", "public_at"],
    "clean.bad_figures": ["cik", "concept", "accn", "period_start", "period_end"],
    "clean.quarter_values": ["cik", "concept", "q_end", "public_at"],
    "clean.fundamentals": ["cik", "quarter_end", "version"],
    "clean.fundamentals_trailing": ["cik", "quarter_end", "version"],
    "clean.faulty_records": ["cik", "quarter_end", "figure", "version", "found_by"],
    "features.ratios_as_known": ["cik", "quarter_end", "version"],
    "features.ranks": ["cik", "decision_date"],
}

# Columns that point at another table: the table, its columns, the table they point at and the columns there
LINKS = [
    ("raw.sec_filings", ["cik"], "raw.sec_companies", ["cik"]),
    ("raw.sec_facts", ["cik", "accn"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.sec_facts", ["taxonomy", "tag"], "raw.sec_tags", ["taxonomy", "tag"]),
    ("raw.sec_tickers", ["cik"], "raw.sec_companies", ["cik"]),
    ("raw.sec_page_lines", ["cik", "accession_number"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.sec_file_facts", ["cik", "accession_number"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.sec_old_page_figures", ["cik", "accession_number"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.sec_old_page_replaced", ["cik", "accession_number"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.old_delisted_bars", ["ticker"], "raw.old_tickers", ["ticker"]),
    ("clean.pool", ["cik"], "raw.sec_companies", ["cik"]),
    ("clean.subsidiaries", ["cik"], "clean.pool", ["cik"]),
    ("clean.subsidiaries", ["parent_cik"], "clean.pool", ["cik"]),
    ("clean.concepts", ["taxonomy", "tag"], "raw.sec_tags", ["taxonomy", "tag"]),
    ("clean.reported", ["cik", "accn"], "raw.sec_filings", ["cik", "accession_number"]),
    ("clean.reported", ["concept"], "clean.concepts", ["concept"]),
    ("clean.bad_figures", ["cik", "accn"], "raw.sec_filings", ["cik", "accession_number"]),
    ("clean.bad_figures", ["concept"], "clean.concepts", ["concept"]),
    ("clean.quarter_values", ["cik"], "clean.pool", ["cik"]),
    ("clean.quarter_values", ["concept"], "clean.concepts", ["concept"]),
    ("clean.fundamentals", ["cik"], "clean.pool", ["cik"]),
    (
        "clean.fundamentals_trailing",
        ["cik", "quarter_end", "version"],
        "clean.fundamentals",
        ["cik", "quarter_end", "version"],
    ),
    ("clean.fundamentals_trailing", ["cik"], "clean.pool", ["cik"]),
    ("clean.prices", ["ticker", "day"], "clean.bars", ["ticker", "day"]),
    ("clean.prices", ["cik"], "clean.pool", ["cik"]),
    (
        "clean.faulty_records",
        ["cik", "quarter_end", "version"],
        "clean.fundamentals",
        ["cik", "quarter_end", "version"],
    ),
    ("clean.faulty_records", ["figure"], "clean.concepts", ["concept"]),
    (
        "features.ratios_as_known",
        ["cik", "quarter_end", "version"],
        "clean.fundamentals",
        ["cik", "quarter_end", "version"],
    ),
    ("features.ranks", ["cik"], "clean.pool", ["cik"]),
    (
        "features.ranks",
        ["cik", "quarter_end", "version"],
        "features.ratios_as_known",
        ["cik", "quarter_end", "version"],
    ),
]

# Each problem a fix closed, listed once, and the rows that had it, marked with its ticket (src/engine/defects.py).
# Every problem's rows share one table, so a fix adds rows and never a box. It reads each table a problem is found
# in or its where reads.
ABOUT |= {
    defects.KEPT: "Each problem a fix closed, once: the problem in one sentence, the table and the where that found "
    "its rows, and how many rows had it when its fix went live.",
    defects.BEFORE: "The rows that had each problem before its fix went live, marked with its ticket, kept as they "
    "were and never changed. A row fills the columns of the table its problem was found in.",
}
BUILT_FROM |= {
    defects.KEPT: [],
    defects.BEFORE: sorted(
        {name for p in (*defects.PROBLEMS.values(), *defects.LATER.values()) for name in (p.table, *p.reads)}
    ),
}
KEYS |= {
    defects.KEPT: ["ticket"],
    defects.BEFORE: ["ticket", *dict.fromkeys(column for p in defects.PROBLEMS.values() for column in p.key)],
}
LINKS.append((defects.BEFORE, ["ticket"], defects.KEPT, ["ticket"]))

TABLES = {  # the map's own tables, in the main schema
    "layers": "name varchar, about varchar",
    # one row per source. A table or view that nothing in the warehouse feeds has one row, with no source.
    # One with no row at all is not on the map yet
    "lineage": "name varchar, source varchar",
    # repeated: the rows that share their key with an earlier row, counted by this job. Empty when it could not count
    "keys": "name varchar, columns varchar[], repeated bigint",
    "links": "name varchar, columns varchar[], refers_to varchar, refers_columns varchar[]",
    # the statements behind each table and view, in the order they ran: each temp table it reads, then its own. made:
    # what that statement made. A job that only adds rows adds its statements after the ones that made the table.
    # Each rule the code follows is written in it in plain words, as a comment of its own: "-- rule: Keeps ..."
    "steps": "name varchar, step integer, made varchar, sql varchar, written_at timestamptz",
    # the filters on each table, in the order they apply. condition: the filter as a where, in words. variable,
    # value, set_in: the value behind it, as written, and its file. applies: when a new value takes effect.
    # broken: the rows that break it, counted by this job. Empty when it could not count
    "filters": "name varchar, place integer, condition varchar, variable varchar, value varchar, set_in varchar, "
    "applies varchar, broken bigint",
    # the bad figures the checks found, per kind, and the companies they are in. figures_before: the count the build
    # before found, so a jump shows. Empty at the first build
    "checks": "kind varchar, about varchar, figures bigint, companies bigint, figures_before bigint",
}
TARGETS = "src/engine/targets.py"
AT_LOAD = "A new value applies when the history is loaded again."
AT_BUILD = "A new value applies at the next daily run."
AT_SEED = "A new value applies when the environment is seeded again."
LOADED = (
    "raw.sec_companies",
    "raw.sec_filings",
    "raw.sec_facts",
    "raw.sec_tickers",
    "raw.sec_page_lines",
    "raw.sec_file_facts",
    "raw.sec_old_page_figures",
    "raw.sec_old_page_replaced",
)  # held for the chosen companies only
BY_TICKER = (  # every stock, by ticker alone
    "raw.massive_daily",
    "raw.massive_splits",
    "raw.massive_dividends",
    "raw.old_bars",
    "raw.old_delisted_bars",
    "raw.old_splits",
    "raw.old_dividends",
)
# a statement that makes or fills a table or view: its name, then what it is made from
MAKES = re.compile(
    r"^\s*(?:create\s+(?:or\s+replace\s+)?(?P<temp>temp(?:orary)?\s+)?(?P<kind>table|view)\s+"
    r"(?P<kept>if\s+not\s+exists\s+)?|insert\s+into\s+)(?P<name>[\w.]+)\s*(?:by\s+name\s+)?(?P<rest>.*)$",
    re.I | re.S,
)
# a view's stored SQL: its name, maybe its column names, then the query
VIEW_SQL = re.compile(
    r"^\s*create\s+(?:or\s+replace\s+)?view\s+\S+?\s*(?:\([^)]*\))?\s+as\s+(?P<query>.*)$", re.I | re.S
)


def sources(con: duckdb.DuckDBPyConnection, query: str) -> set[str]:
    """The tables and views one query reads: schema.name when it names the schema, the bare name when not.
    The query's own steps (its with clauses) are left out. Read with DuckDB's own parser."""
    parsed = json.loads(con.execute("select json_serialize_sql(?)", [query]).fetchone()[0])
    if parsed.get("error"):
        raise ValueError(f"Cannot read this query: {parsed.get('error_message')}")
    read, steps = set(), set()

    def walk(node) -> None:
        if isinstance(node, dict):
            if node.get("type") == "BASE_TABLE":
                read.add(
                    ".".join(p for p in (node.get("catalog_name"), node.get("schema_name"), node["table_name"]) if p)
                )
            steps.update(entry["key"] for entry in (node.get("cte_map") or {}).get("map", []))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(parsed)
    return read - steps


def made(
    con: duckdb.DuckDBPyConnection, statements: list[str]
) -> tuple[dict[str, set[str]], dict[str, list[tuple[str, str]]], set[str]]:
    """For each table these statements make or fill: the tables it reads, and the statements behind it in the order
    they ran, each with what it made. A temp table stands for what it was made from, and its statements come along.
    Also the tables made anew, as opposed to only added to. A view counts as a table here: the warehouse keeps its
    SQL too, but without the comments that hold its rules."""
    temps: dict[str, tuple[set[str], list[tuple[str, str]]]] = {}
    reads: dict[str, set[str]] = {}
    steps: dict[str, list[tuple[str, str]]] = {}
    fresh: set[str] = set()
    ran: dict[tuple[str, str], int] = {}  # each step, and when it ran
    for sql in dict.fromkeys(statements):  # each once, in the order it first ran
        found = MAKES.match(sql)
        if not found or found["kept"]:
            continue  # it makes nothing, or leaves a table that is already there as it is
        rest = found["rest"].strip()
        if re.match(r"as\b", rest, re.I):
            query = rest[2:]
        elif re.match(r"(select|with|from)\b", rest, re.I):
            query = rest
        else:
            query = ""  # a list of columns, or values
        try:
            names = sources(con, query) if query else set()
        except (ValueError, duckdb.Error):
            names = set()
        read, behind = set(), []
        for source in names:
            if "." in source:
                read.add(source)
            elif source in temps:
                read |= temps[source][0]
                behind += [s for s in temps[source][1] if s not in behind]
        behind.sort(key=ran.__getitem__)  # in the order they ran, not the order the query names them in
        name, step = found["name"], (found["name"], sql)
        # a table that reads itself to fill its own blanks, as clean.quarter_values and clean.fundamentals once the old
        # report pages fill them, is not built from itself
        read.discard(name)
        ran[step] = len(ran)
        if found["temp"] or "." not in name:
            temps[name] = (read, [*behind, step])
        elif sql.lstrip()[:6].lower() == "create":
            reads[name], steps[name] = read, [*behind, step]  # made anew: what came before no longer counts
            fresh.add(name)
        else:
            reads[name] = reads.get(name, set()) | read
            steps[name] = steps.get(name, []) + [s for s in [*behind, step] if s not in steps.get(name, [])]
    return reads, steps, fresh


def _said(values) -> str:
    """Values as a where reads in words: A, A or B, A, B or C. A long list names its first three."""
    values = [str(v) for v in values]
    if len(values) > 4:
        return f"{', '.join(values[:3])} or {len(values) - 3} more"
    return values[0] if len(values) == 1 else f"{', '.join(values[:-1])} or {values[-1]}"


def _written(values) -> str:
    """A list of values as the code writes it: ("Nasdaq", "NYSE")."""
    inside = ", ".join(f'"{v}"' if isinstance(v, str) else str(v) for v in values)
    return f"({inside}{',' if len(values) == 1 else ''})"


def _sql(values) -> str:
    return "(" + ", ".join(f"'{v}'" if isinstance(v, str) else str(v) for v in values) + ")"


def filters(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """The filters that decide which rows each table holds, in the order they apply: the table, the filter as a
    where in words, the value behind it and where it is set, when a new value takes effect, and a query that counts
    the rows breaking it. Each is one value in the code, read here, so the map says what the code would do."""
    found = []
    chosen = targets.tickers()
    if chosen == targets.POOL:
        # a member, or a co-filer: a company on a report a member filed, kept for that report (src/engine/sec.py)
        only = (
            "select cik from clean.pool where in_pool union select o.cik from raw.sec_filings o "
            "join raw.sec_filings m on m.accession_number = o.accession_number and m.cik <> o.cik "
            "where m.cik in (select cik from clean.pool where in_pool)"
        )
        load = ("where company in pool, or files a report with one", "TICKERS_FULL", "POOL")
    elif chosen is not targets.ALL:
        only = _sql(targets.resolve(con))[1:-1] or "null"
        load = (f"where ticker = {_said(chosen)}", "TICKERS_SUB", _written(chosen))
    if chosen is not targets.ALL:
        for name in LOADED:
            found.append(
                dict(
                    zip(("condition", "variable", "value"), load, strict=True),
                    name=name,
                    set_in=TARGETS,
                    applies=AT_LOAD,
                    # each company is looked up once, and all its rows are counted
                    breaks=f"select coalesce(sum(n), 0)::bigint from "
                    f"(select cik, count(*) as n from {name} group by cik) where cik not in ({only})",
                )
            )
    if chosen != targets.POOL and chosen is not targets.ALL:  # dev's seed keeps the bars of its companies' tickers
        tickers = (
            f"select ticker from raw.sec_tickers where cik in ({only}) "
            f"union select unnest(tickers) from raw.sec_companies where cik in ({only})"
        )
        for name in BY_TICKER:
            found.append(
                dict(
                    zip(("condition", "variable", "value"), load, strict=True),
                    name=name,
                    set_in=TARGETS,
                    applies=AT_SEED,
                    breaks=f"select count(*) from {name} b where not exists "
                    f"(select 1 from ({tickers}) k where k.ticker = b.ticker)",
                )
            )
        found.append(  # the old system's tickers, by their company
            dict(
                zip(("condition", "variable", "value"), load, strict=True),
                name="raw.old_tickers",
                set_in=TARGETS,
                applies=AT_SEED,
                breaks=f"select count(*) from raw.old_tickers where cik is null or cik not in ({only})",
            )
        )
    forms = [*targets.REPORT_FORMS, *(f"{form}/A" for form in targets.REPORT_FORMS)]
    transition = [*targets.TRANSITION_FORMS, *(f"{form}/A" for form in targets.TRANSITION_FORMS)]
    reports = [*targets.REPORT_FORMS, *targets.TRANSITION_FORMS]  # the reports a quarter is listed from
    duplicates = list(targets.POOL_DUPLICATES)
    taken_out = list(targets.RANKS_TAKEN_OUT)
    other_currency = list(targets.POOL_OTHER_CURRENCY)
    # the numbers as the clean build reads them, the data files' and old pages' figures too once the warehouse holds them
    outside = clean.left_out(con)  # the companies the pool leaves out: none of their figures is read
    pages = f"({clean.page_facts(clean.files_held(con))})" if clean.pages_held(con) else None
    read = clean.read_facts(
        "joint_moved", f"({clean.file_facts()})" if clean.files_held(con) else None, outside=outside, pages=pages
    )
    found += [
        {
            "name": "clean.pool",
            "condition": f"where type = {_said(targets.POOL_TYPES)}",
            "variable": "POOL_TYPES",
            "value": _written(targets.POOL_TYPES),
            "set_in": TARGETS,
            "applies": AT_LOAD,
            "breaks": f"select count(*) from clean.pool where in_pool and type not in {_sql(targets.POOL_TYPES)}",
        },
        {
            "name": "clean.pool",
            "condition": f"where exchange = {_said(targets.POOL_EXCHANGES)}, or delisted",
            "variable": "POOL_EXCHANGES",
            "value": _written(targets.POOL_EXCHANGES),
            "set_in": TARGETS,
            "applies": AT_LOAD,
            "breaks": "select count(*) from clean.pool where in_pool and reason <> 'delisted, once on an exchange' "
            f"and (exchange is null or exchange not in {_sql(targets.POOL_EXCHANGES)})",
        },
        {
            "name": "clean.pool",
            "condition": f"where company is not one of the {len(other_currency)} that report in another currency"
            if other_currency
            else "where company is not one that reports in another currency: none listed",
            "variable": "POOL_OTHER_CURRENCY",
            "value": f"{len(other_currency)} companies",
            "set_in": TARGETS,
            "applies": AT_LOAD,
            # any member the code lists: each is left out of the pool
            "breaks": f"select count(*) from clean.pool where in_pool and cik in ({_sql(other_currency)[1:-1] or 'null'})",
        },
        {
            "name": "clean.reported",
            "condition": "where number in our list",
            "variable": "CONCEPTS",
            "value": "the numbers the warehouse keeps, and the SEC's names for each",
            "set_in": "src/engine/clean.py",
            "applies": AT_BUILD,
            "breaks": "select count(*) from clean.reported where concept not in (select concept from clean.concepts)",
        },
        {
            "name": "clean.reported",
            "condition": f"where form = {_said(forms)}",
            "variable": "REPORT_FORMS",
            "value": _written(targets.REPORT_FORMS) + ", and their amendments",
            "set_in": TARGETS,
            "applies": AT_BUILD,
            "breaks": f"select count(*) from clean.reported where form not in {_sql(forms + transition)}",
        },
        {
            "name": "clean.reported",
            "condition": f"or form = {_said(transition)}",
            "variable": "TRANSITION_FORMS",
            "value": _written(targets.TRANSITION_FORMS) + ", and their amendments",
            "set_in": TARGETS,
            "applies": AT_BUILD,
            "breaks": f"select count(*) from clean.reported where form not in {_sql(forms + transition)}",
        },
        {
            "name": "clean.fundamentals",
            "condition": f"where form = {_said(targets.REPORT_FORMS)}, or between two such quarters",
            "variable": "REPORT_FORMS",
            "value": _written(targets.REPORT_FORMS),
            "set_in": TARGETS,
            "applies": AT_BUILD,
            # each report dated as the clean layer dates it: by the day its own figures end, read where the build
            # reads them, each joint report's under its owner. The joint reports are worked out once, as in the build.
            # A quarter no report is dated on has its row only between two that are (clean._later_quarters)
            "breaks": f"with joint_moved as materialized ({clean.joint_reports(outside)}), "
            f"dated as materialized (select distinct s.cik, s.report_date as day "
            f"from ({clean.report_dates('(' + read + ')', pages)}) s where s.form in {_sql(reports)}) "
            "select count(*) from (select distinct cik, quarter_end from clean.fundamentals) f "
            "left join (select cik, min(day) as first_day, max(day) as last_day from dated group by cik) d "
            "on d.cik = f.cik where not coalesce(f.quarter_end between d.first_day and d.last_day, false)",
        },
        {
            "name": "clean.fundamentals",
            "condition": f"or form = {_said(targets.TRANSITION_FORMS)}",
            "variable": "TRANSITION_FORMS",
            "value": _written(targets.TRANSITION_FORMS),
            "set_in": TARGETS,
            "applies": AT_BUILD,
            # the same quarters as the row before: a quarter's report is one of either list
            "breaks": f"with joint_moved as materialized ({clean.joint_reports(outside)}), "
            f"dated as materialized (select distinct s.cik, s.report_date as day "
            f"from ({clean.report_dates('(' + read + ')', pages)}) s where s.form in {_sql(reports)}) "
            "select count(*) from (select distinct cik, quarter_end from clean.fundamentals) f "
            "left join (select cik, min(day) as first_day, max(day) as last_day from dated group by cik) d "
            "on d.cik = f.cik where not coalesce(f.quarter_end between d.first_day and d.last_day, false)",
        },
        {
            "name": "features.ranks",
            "condition": f"where decision date is {targets.RANKS_FROM} or later",
            "variable": "RANKS_FROM",
            "value": f'"{targets.RANKS_FROM}"',
            "set_in": TARGETS,
            "applies": AT_BUILD,
            "breaks": f"select count(*) from features.ranks where decision_date < date '{targets.RANKS_FROM}'",
        },
        {
            "name": "features.ranks",
            "condition": f"where company is not yet a subsidiary filing {targets.SUBSIDIARY_SHARE:.0%} of its reports "
            "with its parent",
            "variable": "SUBSIDIARY_SHARE",
            "value": str(targets.SUBSIDIARY_SHARE),
            "set_in": TARGETS,
            "applies": AT_BUILD,
            # a subsidiary's ranks from its day in clean.subsidiaries on
            "breaks": "select count(*) from features.ranks r join clean.subsidiaries s on s.cik = r.cik "
            f"and s.since <= r.decision_date where s.reason = '{pool.SUBSIDIARY}'",
        },
        {
            "name": "features.ranks",
            "condition": f"where company is not {_said(duplicates)}, which reports another member's figures"
            if duplicates
            else "where company is not one that reports another member's figures: none listed",
            "variable": "POOL_DUPLICATES",
            "value": str(targets.POOL_DUPLICATES),
            "set_in": TARGETS,
            "applies": AT_BUILD,
            # any rank of a member the code lists: each is never ranked, from its first day in the pool
            "breaks": f"select count(*) from features.ranks where cik in ({_sql(duplicates)[1:-1] or 'null'})",
        },
        {
            "name": "features.ranks",
            "condition": f"where company is not one of the {len(taken_out)} Kevin took out, most of whose core "
            "figures are faulty"
            if taken_out
            else "where company is not one Kevin took out of the ranks: none listed",
            "variable": "RANKS_TAKEN_OUT",
            "value": f"{len(taken_out)} companies",
            "set_in": TARGETS,
            "applies": AT_BUILD,
            # any rank of a company the code lists: each is never ranked, from its first day in the pool
            "breaks": f"select count(*) from features.ranks where cik in ({_sql(taken_out)[1:-1] or 'null'})",
        },
    ]
    return found


def broken(con: duckdb.DuckDBPyConnection, name: str, query: str) -> int | None:
    """How many rows break a filter. None when the count could not run."""
    try:
        return con.execute(query).fetchone()[0]
    except duckdb.Error as e:
        print(f"map: could not check a filter of {name}: {e}", flush=True)
        return None


def repeated(con: duckdb.DuckDBPyConnection, name: str, key: list[str]) -> int | None:
    """How many rows of the table share their key with an earlier row. None when the count could not run."""
    columns = ", ".join(f'"{column}"' for column in key)
    try:
        return con.execute(
            f"select coalesce(sum(n - 1), 0)::bigint from "
            f"(select count(*) as n from {name} group by {columns} having count(*) > 1)"
        ).fetchone()[0]
    except duckdb.Error as e:
        print(f"map: could not check the key of {name}: {e}", flush=True)
        return None


def save(con: duckdb.DuckDBPyConnection, ran: list[str] | None = None) -> None:
    """Write the map of what this warehouse holds: each description as its table's or view's comment, and
    main.layers, main.lineage, main.keys, main.links and main.steps. All of it or none of it.
    A table the warehouse does not hold yet, like a pool before the first history load, is left out.
    A column the map names but its table lacks is left out too, and said. Each key is counted against the data.
    ran: the statements this job ran. The tables they made get their steps saved anew; the others keep theirs."""
    started = time.monotonic()
    extra = models_repo.entries()  # the models repo's own layers, whose entries stay in that repo
    built_from, keys_of, layers_of = BUILT_FROM | extra["BUILT_FROM"], KEYS | extra["KEYS"], LAYERS | extra["LAYERS"]
    columns: dict[str, set[str]] = {}
    for name, column in con.execute(
        "select schema_name || '.' || table_name, column_name from duckdb_columns() "
        "where database_name = current_database() and schema_name <> 'main'"
    ).fetchall():
        columns.setdefault(name, set()).add(column)
    views = dict(
        con.execute(
            "select schema_name || '.' || view_name, sql from duckdb_views() "
            "where database_name = current_database() and not internal and schema_name <> 'main' order by 1"
        ).fetchall()
    )

    def has(name: str, wanted: list[str]) -> bool:
        if name not in columns:
            return False
        missing = [c for c in wanted if c not in columns[name]]
        if missing:
            print(f"map: {name} has no {', '.join(missing)}, so it is left off the map", flush=True)
        return not missing

    read_by = {name: [s for s in read if s in columns] for name, read in built_from.items() if name in columns}
    for name, sql in views.items():
        query = VIEW_SQL.match(sql)
        read_by[name] = sorted(s for s in (sources(con, query["query"]) if query else set()) if s in columns)
    lineage = [(name, source) for name, read in read_by.items() for source in read or [None]]
    keys = [(name, key, repeated(con, name, key)) for name, key in keys_of.items() if has(name, key)]
    links = [link for link in [*LINKS, *extra["LINKS"]] if has(link[0], link[1]) and has(link[2], link[3])]
    layers = [(layer, about) for layer, about in layers_of.items() if any(n.startswith(layer + ".") for n in columns)]
    steps = _steps(con, ran or [], columns)
    try:
        chosen = [f for f in filters(con) if f["name"] in columns]
    except (RuntimeError, duckdb.Error) as e:  # the companies chosen for this environment could not be found
        print(f"map: the filters are left out: {e}", flush=True)
        chosen = []
    said = [
        (
            f["name"],
            place,
            f["condition"],
            f["variable"],
            f["value"],
            f["set_in"],
            f["applies"],
            broken(con, f["name"], f["breaks"]),
        )
        for place, f in enumerate(chosen)
    ]
    found = _checks(con, ran or [], columns)
    unknown = sorted(name for name in columns if name not in read_by)
    if unknown:
        print(
            f"map: no entry for {', '.join(unknown)}. Add each to src/engine/catalog.py, or the models repo's build.py",
            flush=True,
        )

    con.execute("begin")
    try:
        for name, about in ABOUT.items():
            if name in columns:
                kind = "view" if name in views else "table"
                con.execute(f"comment on {kind} {name} is '{about.replace(chr(39), chr(39) * 2)}'")
        for table, definition in TABLES.items():
            con.execute(f"create or replace table main.{table} ({definition})")
        for table, rows in (
            ("layers", layers),
            ("lineage", lineage),
            ("keys", keys),
            ("links", links),
            ("steps", steps),
            ("filters", said),
            ("checks", found),
        ):
            if rows:
                con.executemany(f"insert into main.{table} values ({', '.join(['?'] * len(rows[0]))})", rows)
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    off = [f"{name} ({n:,} rows repeat its key)" for name, _, n in keys if n]
    off += [f"{name} ({n:,} rows break '{condition}')" for name, _, condition, *_, n in said if n]
    detailed = len({name for name, *_ in steps})
    print(
        f"map: {sum(1 for _, source in lineage if source)} arrows, {len(keys)} keys, {len(links)} links, "
        f"{len(said)} filters, {sum(n for _, _, n, *_ in found):,} bad figures, steps for {detailed} tables and views, "
        f"{time.monotonic() - started:.0f}s" + (f". These do not hold: {', '.join(off)}" if off else ""),
        flush=True,
    )


def _checks(con: duckdb.DuckDBPyConnection, ran: list[str], columns: dict[str, set[str]]) -> list[tuple]:
    """The rows of main.checks: per kind, the bad figures clean.bad_figures holds and the companies they are in, with
    the count the build before found. A job that did not build them again keeps the count before as it was.
    Empty when the warehouse has no clean.bad_figures yet."""
    if "clean.bad_figures" not in columns:
        return []
    counts = {
        kind: (figures, companies)
        for kind, figures, companies in con.execute(
            "select kind, count(*), count(distinct cik) from clean.bad_figures group by kind"
        ).fetchall()
    }
    before: dict[str, int | None] = {}
    if con.execute(
        "select count(*) from duckdb_tables() where database_name = current_database() "
        "and schema_name = 'main' and table_name = 'checks'"
    ).fetchone()[0]:
        built = "clean.bad_figures" in made(con, ran)[2]
        for kind, figures, figures_before in con.execute(
            "select kind, figures, figures_before from main.checks"
        ).fetchall():
            before[kind] = figures if built else figures_before
    return [(kind, about, *counts.get(kind, (0, 0)), before.get(kind)) for kind, about in checks.KINDS.items()]


def _steps(con: duckdb.DuckDBPyConnection, ran: list[str], columns: dict[str, set[str]]) -> list[tuple]:
    """The rows of main.steps: the statements behind each table and view the warehouse holds. One this job made anew
    gets this job's statements, one it only added to gets them after its earlier ones, and any other keeps its old
    rows."""
    chains: dict[str, list[tuple[str, str]]] = {}
    written: dict[str, object] = {}
    if con.execute(
        "select count(*) from duckdb_tables() where schema_name = 'main' and table_name = 'steps'"
    ).fetchone()[0]:
        for name, made_, sql, at in con.execute(
            "select name, made, sql, written_at from main.steps order by name, step"
        ).fetchall():
            chains.setdefault(name, []).append((made_, sql))
            written[name] = at
    _, now, fresh = made(con, ran)
    stamp = con.execute("select now()").fetchone()[0]
    for name, chain in now.items():
        base = [] if name in fresh else chains.get(name, [])
        chains[name] = base + [step for step in chain if step not in base]
        written[name] = stamp
    return [
        (name, i, made_, sql, written[name])
        for name in sorted(chains)
        if name in columns
        for i, (made_, sql) in enumerate(chains[name])
    ]
