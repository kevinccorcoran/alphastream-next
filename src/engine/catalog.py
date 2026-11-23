"""The warehouse's map of itself: what each table and view is built from, the columns that name each table's rows,
and the columns that point at another table. The dashboard's Map tab draws it.

DuckDB keeps each view's SQL but not each table's, and the warehouse declares no keys, so the map is written down
here. Every job ends by saving it into the main schema, so each copy carries the map of what it holds.
The tests check the map against the warehouse the builds make: each table's sources against the statements that
built it, and each key and link against the columns."""

import json
import re

import duckdb

# What each table is built from. A view's sources are read from its own SQL.
# Nothing in the warehouse feeds the raw tables, which hold the SEC's files, or clean.concepts, the engine's names.
BUILT_FROM = {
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

# The columns that name one row of each table, checked unique on staging's copy on 2026-11-23.
# Only clean.fundamentals and features.ratios enforce theirs, with an index. raw.sec_facts has none checked.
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
    "lineage": "name varchar, source varchar",
    "keys": "name varchar, columns varchar[]",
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


def save(con: duckdb.DuckDBPyConnection) -> None:
    """Write the map of what this warehouse holds into main.lineage, main.keys and main.links.
    A table the warehouse does not hold yet, like a pool before the first history load, is left out.
    A column the map names but its table lacks is left out too, and said."""
    columns: dict[str, set[str]] = {}
    for name, column in con.execute(
        "select schema_name || '.' || table_name, column_name from duckdb_columns() "
        "where database_name = current_database() and schema_name <> 'main'"
    ).fetchall():
        columns.setdefault(name, set()).add(column)

    def has(name: str, wanted: list[str]) -> bool:
        if name not in columns:
            return False
        missing = [c for c in wanted if c not in columns[name]]
        if missing:
            print(f"map: {name} has no {', '.join(missing)}, so it is left off the map", flush=True)
        return not missing

    lineage = [
        (name, source) for name, read in BUILT_FROM.items() if name in columns for source in read if source in columns
    ]
    for name, sql in con.execute(
        "select schema_name || '.' || view_name, sql from duckdb_views() "
        "where database_name = current_database() and not internal and schema_name <> 'main' order by 1"
    ).fetchall():
        query = VIEW_SQL.match(sql)
        read = sources(con, query["query"]) if query else set()
        lineage += [(name, source) for source in sorted(read) if source in columns]
    keys = [(name, key) for name, key in KEYS.items() if has(name, key)]
    links = [link for link in LINKS if has(link[0], link[1]) and has(link[2], link[3])]

    for table, definition in TABLES.items():
        con.execute(f"create or replace table main.{table} ({definition})")
    for table, rows in (("lineage", lineage), ("keys", keys), ("links", links)):
        if rows:
            con.executemany(f"insert into main.{table} values ({', '.join(['?'] * len(rows[0]))})", rows)
    print(f"map: {len(lineage)} arrows, {len(keys)} keys, {len(links)} links", flush=True)
