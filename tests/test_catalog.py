import re

import duckdb
import pytest

from engine import catalog, clean, features, pool, sec

# the statements that make or fill a table or view: its name, then what it is made from
MAKES = re.compile(
    r"^\s*(?:create\s+(?:or\s+replace\s+)?(?P<temp>temp(?:orary)?\s+)?(?:table|view)\s+(?:if\s+not\s+exists\s+)?"
    r"|insert\s+into\s+)(?P<name>[\w.]+)\s*(?:by\s+name\s+)?(?P<rest>.*)$",
    re.I | re.S,
)


@pytest.fixture
def con():
    """Every raw table and an empty pool: what the clean and features builds read."""
    con = duckdb.connect()
    con.execute("create schema raw")
    for table, columns in sec.TABLES.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    return con


def _read_by(con, build) -> dict[str, set[str]]:
    """What each table or view the build makes reads, from the statements it runs. A temp table stands for
    what it was made from."""
    con.execute("call enable_logging('QueryLog')")
    build()
    statements = [m for (m,) in con.execute("select message from duckdb_logs() where type = 'QueryLog'").fetchall()]
    con.execute("call disable_logging()")
    con.execute("call truncate_duckdb_logs()")
    temps, made = {}, {}
    for sql in dict.fromkeys(statements):  # each once, in the order they ran
        found = MAKES.match(sql)
        if not found:
            continue
        rest = found["rest"].strip()
        if re.match(r"as\b", rest, re.I):
            query = rest[2:]
        elif re.match(r"(select|with|from)\b", rest, re.I):
            query = rest
        else:
            query = ""  # a list of columns, or values
        read = set()
        for name in catalog.sources(con, query) if query else ():
            read |= {name} if "." in name else temps.get(name, set())
        name = found["name"]
        if found["temp"] or "." not in name:
            temps[name] = read
        elif sql.lstrip().lower().startswith("create"):
            made[name] = read  # made anew: what it read before no longer counts
        else:
            made[name] = made.get(name, set()) | read
    return made


def test_each_table_is_built_from_what_the_map_says(con):
    made = _read_by(con, lambda: (clean.build(con), features.build(con)))
    views = {
        f"{s}.{v}"
        for s, v in con.execute("select schema_name, view_name from duckdb_views() where not internal").fetchall()
    }
    tables = {name: read for name, read in made.items() if name not in views}
    assert tables == {name: set(catalog.BUILT_FROM.get(name, [])) for name in tables}
    assert set(tables) == set(catalog.BUILT_FROM) - {"clean.pool"} | {"clean.concepts"}  # the pool is made elsewhere


def test_the_pool_is_decided_from_what_the_map_says(con):
    made = _read_by(
        con, lambda: pool.save(con, pool.decide(con, "raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"))
    )
    assert made["clean.pool"] == set(catalog.BUILT_FROM["clean.pool"])


def test_the_map_names_only_what_the_warehouse_holds(con):
    clean.build(con)
    features.build(con)
    catalog.save(con)
    keys = dict(con.execute("select name, columns from main.keys").fetchall())
    assert keys == catalog.KEYS  # every key's columns are there
    links = con.execute("select name, columns, refers_to, refers_columns from main.links").fetchall()
    assert links == [tuple(link) for link in catalog.LINKS]
    lineage = dict(con.execute("select name, list(source order by source) from main.lineage group by name").fetchall())
    assert lineage["features.ratios"] == ["clean.fundamentals"]
    # a view's sources come from its own SQL
    assert lineage["clean.income_statement_latest"] == ["clean.fundamentals_latest"]
    assert lineage["features.fundamentals_yearly"] == ["clean.fundamentals_latest"]


def test_a_table_not_built_yet_is_left_off_the_map(con):
    con.execute("drop table clean.pool")
    clean.build(con)
    catalog.save(con)
    names = {n for (n,) in con.execute("select name from main.lineage union all select name from main.keys").fetchall()}
    assert "clean.pool" not in names and "features.ratios" not in names
    assert "clean.fundamentals" in names
    assert not con.execute("select * from main.links where 'clean.pool' in (name, refers_to)").fetchall()


def test_a_query_s_own_steps_are_not_sources():
    con = duckdb.connect()
    query = "with a as (select * from raw.x) select * from a join clean.y using (cik) where cik in (select cik from t)"
    assert catalog.sources(con, query) == {"raw.x", "clean.y", "t"}
