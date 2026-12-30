"""Each version of the warehouse's map, kept with its date and time, so the front end's Map tab can draw it as it was.

catalog.save writes the map anew at the end of every job, over the one before. So each job also compares what the
Lineage, Details and ERD pictures are drawn from with the last version kept, and keeps a new one when it changed:
a table, view or column added or gone, a description, a view's code, a key, a join, a filter or a layer.
Counts never make a version on their own, since rows grow every day. Each version keeps its counts all the same.
Nor does a view's code that DuckDB only wrote back in another order.

A version is one JSON file in $DATA_DIR/map/, named by the UTC moment it was kept, for example 20261130T141500Z.json.
It is never changed after. It holds exactly what the front end reads from a copy to draw those pictures.
Production's versions go off site with the raw files in the daily run: nothing else could make them again."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from engine import config

# what the front end reads from a copy to draw the Map tab, the same queries it runs
OBJECTS = """
    select schema_name || '.' || table_name as name, schema_name as layer, 'table' as kind,
           estimated_size as rows, null as sql, comment as about
    from duckdb_tables() where database_name = current_database() and schema_name <> 'main'
    union all
    select schema_name || '.' || view_name, schema_name, 'view', null, sql, comment
    from duckdb_views() where database_name = current_database() and not internal and schema_name <> 'main'
    order by name"""
COLUMNS = """
    select schema_name || '.' || table_name as name, column_name as "column", data_type as type
    from duckdb_columns() where database_name = current_database() and schema_name <> 'main'
    order by name, column_index"""
ENFORCED = """
    select distinct schema_name || '.' || table_name as name from duckdb_indexes() where is_unique order by name"""
MAP = ("lineage", "keys", "links", "layers", "filters", "checks")  # the map's own tables the pictures read
PARTS = ("objects", "columns", "enforced", *MAP)

# what only counts, left out when deciding whether the pictures changed
COUNTS = {"objects": {"rows"}, "keys": {"repeated"}, "filters": {"broken"}, "checks": None}  # None: all of it


def folder() -> Path:
    return config.data_dir() / "map"


def _records(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def snapshot(con: duckdb.DuckDBPyConnection) -> dict[str, list[dict]]:
    """What the pictures are drawn from, as the warehouse holds it now. A map table it lacks is left out."""
    found = {
        "objects": _records(con, OBJECTS),
        "columns": _records(con, COLUMNS),
        "enforced": _records(con, ENFORCED),
    }
    have = {
        name
        for (name,) in con.execute(
            "select table_name from duckdb_tables() where database_name = current_database() and schema_name = 'main'"
        ).fetchall()
    }
    for table in MAP:
        if table in have:
            found[table] = _records(con, f"select * from main.{table}")
    return found


# the lists after a view's star: * exclude (...), * replace (...) and * rename (...). DuckDB writes their items back
# in another order whenever it writes the view again, as the comment each job saves on it does
STAR_LIST = re.compile(r"(?<=[*)])\s*(?:EXCLUDE|REPLACE|RENAME)\s*\(", re.I)


def _same_code(sql: str | None) -> str | None:
    """A view's stored code with the items of each list after a star in one order, so a reordered list is not a
    change. The function replace() is left as it is: no star comes before it."""
    if not sql:
        return sql
    out, at = [], 0
    for m in STAR_LIST.finditer(sql):
        if m.start() < at:
            continue  # inside a list already put in order
        items, end = _items(sql, m.end())
        if end is None:
            break  # a list that never closes is left as it is
        out.append(sql[at : m.end()] + ", ".join(sorted(items)) + ")")
        at = end + 1
    return "".join(out) + sql[at:]


def _items(sql: str, start: int) -> tuple[list[str], int | None]:
    """The items of the list that starts at start, split at its own commas, and where it closes, or None if it never
    does. A comma inside brackets or quotes stays in its item."""
    items, depth, quote, begin = [], 1, None, start
    for i in range(start, len(sql)):
        c = sql[i]
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return [*items, sql[begin:i].strip()], i
        elif c == "," and depth == 1:
            items.append(sql[begin:i].strip())
            begin = i + 1
    return items, None


def _drawn(found: dict[str, list[dict]]) -> dict[str, dict[str, str]]:
    """Each part of the map as the pictures draw it, its counts left out: each row as text, by the row's text."""
    drawn = {}
    for table, rows in found.items():
        left_out = COUNTS.get(table, set())
        if left_out is None or table not in PARTS:  # a version also holds when it was kept and what changed
            continue
        drawn[table] = {
            json.dumps(
                {k: _same_code(v) if k == "sql" else v for k, v in row.items() if k not in left_out},
                sort_keys=True,
                default=str,
            ): str(row.get("name", ""))
            for row in rows
        }
    return drawn


def fingerprints(found: dict[str, list[dict]]) -> dict[str, str]:
    """One value per part of the map for what the pictures draw from it. Parts that differ only in counts get the
    same value."""
    return {
        table: hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest() for table, rows in _drawn(found).items()
    }


def changes(before: dict, found: dict[str, list[dict]]) -> dict[str, list[str]]:
    """What changed since the version before, part by part: the names of the tables and views whose rows differ."""
    old, new = _drawn(before), _drawn(found)
    out = {}
    for part in sorted(old.keys() | new.keys()):
        a, b = old.get(part, {}), new.get(part, {})
        if a.keys() != b.keys():
            out[part] = sorted({a[row] for row in a.keys() - b.keys()} | {b[row] for row in b.keys() - a.keys()})
    return out


def latest() -> dict | None:
    """The last version kept, or None before the first."""
    kept = sorted(folder().glob("*.json"))
    return json.loads(kept[-1].read_text()) if kept else None


def keep(con: duckdb.DuckDBPyConnection, now: datetime | None = None) -> Path | None:
    """Keep the map as a new version when what the pictures draw changed since the last one. Returns its file,
    or None when nothing changed."""
    found = snapshot(con)
    if not found["objects"]:
        return None  # an empty warehouse has nothing to draw yet
    parts = fingerprints(found)
    last = latest()
    # the last version as today's rules see it, not by the fingerprints it was kept with: a rule that learned to
    # ignore something, such as a reordered list, then makes no version of its own
    if last and fingerprints({part: last[part] for part in PARTS if part in last}) == parts:
        return None
    changed = changes(last, found) if last else {}
    now = now or datetime.now(UTC)
    path = folder() / f"{now:%Y%m%dT%H%M%SZ}.json"
    if path.exists():
        return None  # a version is never changed after it is kept
    version = {
        "kept_at": now.isoformat(timespec="seconds"),
        "environment": config.environment(),
        "changed": changed,  # by part, the tables and views that differ from the version before. Empty for the first
        "fingerprints": parts,
        **found,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(version, indent=1, default=str))
    part.rename(path)  # whole or not at all, so a reader never finds half a version
    said = "; ".join(
        f"{part}: {', '.join(names[:5])}" + (" and more" if len(names) > 5 else "") for part, names in changed.items()
    )
    print(f"map: a new version kept, {path.name}" + (f". Changed: {said}" if said else ""), flush=True)
    return path
