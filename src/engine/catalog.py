"""The warehouse's map of itself: what each table and view holds, what it is built from, the columns that name
each table's rows, and the columns that point at another table. The dashboard's Map tab draws it.

What the warehouse can say for itself, it does: its tables, views and columns are read from it, and a view's
sources come from its own SQL. The rest is written down here, because DuckDB keeps no SQL for a table and the
warehouse declares no keys. Every job ends by saving the map into the warehouse, so each copy carries the map of
what it holds: each description as the table's or view's own comment, the rest in the main schema.

Three things keep it true. The tests check each table's sources against the statements that built it, and that
every table and view has its entries here. Every job checks each key against the data again and saves how many
rows repeat it. And a table with no entry here gets no row in the saved map, so the Map tab flags it."""

import json
import re
import time

import duckdb

LAYERS = {  # what each layer holds, said on the map
    "raw": "the SEC's data, exactly as received",
    "clean": "each company's quarters, every version as it went public",
    "features": "ratios, as they could be known at each moment",
    "report": "views for looking only, with each quarter's newest numbers. The model never reads them",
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
    "clean.concepts": "The numbers the warehouse keeps, such as revenue, and the SEC names each one is read from, "
    "in priority order.",
    "clean.pool": "Every company's type and listing, whether it is in the pool the model picks from and why, "
    "and why a delisted one left.",
    "clean.reported": "Every reported number the warehouse uses, under the number it stands for, "
    "with the time it became public.",
    "clean.quarter_values": "Each number for one single quarter, every version: "
    "year to date figures turned into quarters.",
    "clean.fundamentals": "One row per company, quarter and version, with every number as known "
    "when that version became public.",
    "features.ratios": "Margins, returns and growth per company, quarter and version, "
    "as they could be known at that moment.",
    "report.fundamentals_latest": "Each quarter's newest version, with how many years back it is. "
    "For looking only: the model uses the version public on its decision date.",
    "report.income_statement_latest": "The income statement's numbers from each quarter's newest version.",
    "report.balance_sheet_latest": "The balance sheet's numbers from each quarter's newest version.",
    "report.cash_flow_latest": "The cash flow statement's numbers from each quarter's newest version.",
    "report.ratios_latest": "Each quarter's newest ratios, with how many years back it is. "
    "For looking only: the model uses the ratios as known on its decision date.",
    "report.fundamentals_trailing_years": "One row per company and year counted back from its newest quarter: "
    "four quarters added up, and the balance at the year's end. Not the fiscal year.",
    "report.income_statement_trailing_years": "The income statement's numbers per year counted back.",
    "report.balance_sheet_trailing_years": "The balance sheet's numbers per year counted back.",
    "report.cash_flow_trailing_years": "The cash flow statement's numbers per year counted back.",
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
    "clean.concepts": [],
    # decided from the SEC's company records, their filings and the day's ticker list, also saved in raw.sec_tickers
    "clean.pool": ["raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"],
    "clean.reported": ["raw.sec_facts", "raw.sec_filings", "clean.concepts"],
    "clean.quarter_values": ["clean.reported"],
    "clean.fundamentals": [
        "clean.quarter_values",
        "clean.pool",
        "raw.sec_companies",
        "raw.sec_filings",
        "raw.sec_facts",
    ],
    "features.ratios": ["clean.fundamentals"],
}

# The columns that name one row of each table. Only clean.fundamentals and features.ratios enforce theirs, with an
# index. Every job counts the rows that repeat each of the others, and the map says so. raw.sec_facts has no key.
KEYS = {
    "raw.sec_companies": ["cik"],
    "raw.sec_filings": ["cik", "accession_number"],  # the SEC lists a few filings twice, row for row
    "raw.sec_tags": ["taxonomy", "tag"],
    "raw.sec_tickers": ["fetched_at", "ticker"],  # one copy of the ticker list a day
    "raw.sec_daily": ["day"],
    "clean.pool": ["cik"],
    "clean.concepts": ["concept", "priority"],
    "clean.reported": ["cik", "concept", "accn", "period_start", "period_end"],
    "clean.quarter_values": ["cik", "concept", "q_end", "public_at"],
    "clean.fundamentals": ["cik", "quarter_end", "version"],
    "features.ratios": ["cik", "quarter_end", "version"],
}

# Columns that point at another table: the table, its columns, the table they point at and the columns there
LINKS = [
    ("raw.sec_filings", ["cik"], "raw.sec_companies", ["cik"]),
    ("raw.sec_facts", ["cik", "accn"], "raw.sec_filings", ["cik", "accession_number"]),
    ("raw.sec_facts", ["taxonomy", "tag"], "raw.sec_tags", ["taxonomy", "tag"]),
    ("raw.sec_tickers", ["cik"], "raw.sec_companies", ["cik"]),
    ("clean.pool", ["cik"], "raw.sec_companies", ["cik"]),
    ("clean.concepts", ["taxonomy", "tag"], "raw.sec_tags", ["taxonomy", "tag"]),
    ("clean.reported", ["cik", "accn"], "raw.sec_filings", ["cik", "accession_number"]),
    ("clean.reported", ["concept"], "clean.concepts", ["concept"]),
    ("clean.quarter_values", ["concept"], "clean.concepts", ["concept"]),
    ("clean.fundamentals", ["cik"], "clean.pool", ["cik"]),
    ("features.ratios", ["cik", "quarter_end", "version"], "clean.fundamentals", ["cik", "quarter_end", "version"]),
]

TABLES = {  # the map's own tables, in the main schema
    "layers": "name varchar, about varchar",
    # one row per source. A table or view that nothing in the warehouse feeds has one row, with no source.
    # One with no row at all is not on the map yet
    "lineage": "name varchar, source varchar",
    # repeated: the rows that share their key with an earlier row, counted by this job. Empty when it could not count
    "keys": "name varchar, columns varchar[], repeated bigint",
    "links": "name varchar, columns varchar[], refers_to varchar, refers_columns varchar[]",
}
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


def save(con: duckdb.DuckDBPyConnection) -> None:
    """Write the map of what this warehouse holds: each description as its table's or view's comment, and
    main.layers, main.lineage, main.keys and main.links. All of it or none of it.
    A table the warehouse does not hold yet, like a pool before the first history load, is left out.
    A column the map names but its table lacks is left out too, and said. Each key is counted against the data."""
    started = time.monotonic()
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

    read_by = {name: [s for s in read if s in columns] for name, read in BUILT_FROM.items() if name in columns}
    for name, sql in views.items():
        query = VIEW_SQL.match(sql)
        read_by[name] = sorted(s for s in (sources(con, query["query"]) if query else set()) if s in columns)
    lineage = [(name, source) for name, read in read_by.items() for source in read or [None]]
    keys = [(name, key, repeated(con, name, key)) for name, key in KEYS.items() if has(name, key)]
    links = [link for link in LINKS if has(link[0], link[1]) and has(link[2], link[3])]
    layers = [(layer, about) for layer, about in LAYERS.items() if any(n.startswith(layer + ".") for n in columns)]
    unknown = sorted(name for name in columns if name not in read_by)
    if unknown:
        print(f"map: no entry for {', '.join(unknown)}. Add each to src/engine/catalog.py", flush=True)

    con.execute("begin")
    try:
        for name, about in ABOUT.items():
            if name in columns:
                kind = "view" if name in views else "table"
                con.execute(f"comment on {kind} {name} is '{about.replace(chr(39), chr(39) * 2)}'")
        for table, definition in TABLES.items():
            con.execute(f"create or replace table main.{table} ({definition})")
        for table, rows in (("layers", layers), ("lineage", lineage), ("keys", keys), ("links", links)):
            if rows:
                con.executemany(f"insert into main.{table} values ({', '.join(['?'] * len(rows[0]))})", rows)
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    broken = [f"{name} ({n:,} rows repeat its key)" for name, _, n in keys if n]
    print(
        f"map: {sum(1 for _, source in lineage if source)} arrows, {len(keys)} keys, {len(links)} links, "
        f"{time.monotonic() - started:.0f}s" + (f". Keys that do not hold: {', '.join(broken)}" if broken else ""),
        flush=True,
    )
