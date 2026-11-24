import re

import duckdb
import pytest

from engine import catalog, clean, config, features, jobs, pool, report, sec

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


def _held(con) -> tuple[set[str], set[str]]:
    """The tables and the views the warehouse holds, outside the map's own schema."""
    tables = con.execute(
        "select schema_name || '.' || table_name from duckdb_tables() where schema_name <> 'main'"
    ).fetchall()
    views = con.execute(
        "select schema_name || '.' || view_name from duckdb_views() where not internal and schema_name <> 'main'"
    ).fetchall()
    return {n for (n,) in tables}, {n for (n,) in views}


def test_each_table_is_built_from_what_the_map_says(con):
    made = _read_by(con, lambda: (clean.build(con), features.build(con)))
    _, views = _held(con)
    tables = {name: read for name, read in made.items() if name not in views}
    assert tables == {name: set(catalog.BUILT_FROM[name]) for name in tables}
    # every table the builds make, and no other: the raw tables and the pool are made elsewhere
    assert set(tables) == {n for n in catalog.BUILT_FROM if not n.startswith("raw.")} - {"clean.pool"}


def test_the_pool_is_decided_from_what_the_map_says(con):
    made = _read_by(
        con, lambda: pool.save(con, pool.decide(con, "raw.sec_companies", "raw.sec_filings", "raw.sec_tickers"))
    )
    assert made["clean.pool"] == set(catalog.BUILT_FROM["clean.pool"])


def test_every_table_and_view_has_its_entries_and_none_is_left_over(con):
    clean.build(con)
    features.build(con)
    report.build(con)
    tables, views = _held(con)
    assert set(catalog.BUILT_FROM) == tables  # a new table needs its sources written down, an empty list if none
    assert set(catalog.ABOUT) == tables | views  # and everything says what it holds
    assert set(catalog.LAYERS) == {name.split(".")[0] for name in tables | views}
    assert set(catalog.KEYS) <= tables and {link[0] for link in catalog.LINKS} <= tables


def test_the_map_is_saved_into_the_warehouse(con):
    clean.build(con)
    features.build(con)
    report.build(con)
    catalog.save(con)
    keys = {name: (key, n) for name, key, n in con.execute("select * from main.keys").fetchall()}
    assert keys == {name: (key, 0) for name, key in catalog.KEYS.items()}  # every key is there, and holds
    links = con.execute("select name, columns, refers_to, refers_columns from main.links").fetchall()
    assert links == [tuple(link) for link in catalog.LINKS]
    assert dict(con.execute("select * from main.layers").fetchall()) == catalog.LAYERS
    lineage = dict(con.execute("select name, list(source order by source) from main.lineage group by name").fetchall())
    assert lineage["features.ratios"] == ["clean.fundamentals"]
    assert lineage["raw.sec_facts"] == [None]  # on the map, and nothing in the warehouse feeds it
    # a view's sources come from its own SQL
    assert lineage["report.income_statement_trailing_years"] == ["report.fundamentals_trailing_years"]
    assert lineage["report.fundamentals_trailing_years"] == ["report.fundamentals_latest"]
    assert lineage["report.ratios_latest"] == ["features.ratios"]
    tables, views = _held(con)
    assert set(lineage) == tables | views
    # each description is the table's or view's own comment, so every tool that opens the copy shows it
    said = dict(con.execute("select schema_name || '.' || table_name, comment from duckdb_tables()").fetchall())
    said |= dict(con.execute("select schema_name || '.' || view_name, comment from duckdb_views()").fetchall())
    assert {name: said[name] for name in catalog.ABOUT} == catalog.ABOUT


def test_every_save_counts_the_rows_that_repeat_each_key(con):
    con.execute("insert into raw.sec_daily values ('2026-11-02', 5, now()), ('2026-11-03', 7, now())")
    catalog.save(con)
    assert con.execute("select repeated from main.keys where name = 'raw.sec_daily'").fetchone() == (0,)
    con.execute("insert into raw.sec_daily values ('2026-11-03', 7, now()), ('2026-11-03', 7, now())")
    catalog.save(con)
    assert con.execute("select repeated from main.keys where name = 'raw.sec_daily'").fetchone() == (2,)


def test_a_table_not_built_yet_is_left_off_the_map(con):
    con.execute("drop table clean.pool")
    clean.build(con)
    catalog.save(con)
    names = {n for (n,) in con.execute("select name from main.lineage union all select name from main.keys").fetchall()}
    assert "clean.pool" not in names and "features.ratios" not in names
    assert "clean.fundamentals" in names
    assert not con.execute("select * from main.links where 'clean.pool' in (name, refers_to)").fetchall()


def test_a_table_with_no_entry_gets_no_row_so_the_map_tab_can_flag_it(con, capsys):
    con.execute("create table clean.surprise as select 1 as cik")
    catalog.save(con)
    assert not con.execute("select * from main.lineage where name = 'clean.surprise'").fetchall()
    assert "no entry for clean.surprise" in capsys.readouterr().out


def test_a_job_still_ends_with_its_copy_when_the_map_cannot_be_saved(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))

    def broken(con):
        raise ValueError("a view the parser cannot read")

    monkeypatch.setattr(catalog, "save", broken)
    jobs.run(lambda con: con.execute("create table t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select x from t").fetchone() == (42,)
    assert "map: not saved" in capsys.readouterr().out


def test_a_save_that_fails_halfway_leaves_the_old_map(con, monkeypatch):
    catalog.save(con)
    before = con.execute("select count(*) from main.keys").fetchone()
    monkeypatch.setitem(catalog.TABLES, "links", "not a column list (")
    with pytest.raises(duckdb.Error):
        catalog.save(con)
    assert con.execute("select count(*) from main.keys").fetchone() == before


def test_a_query_s_own_steps_are_not_sources():
    con = duckdb.connect()
    query = "with a as (select * from raw.x) select * from a join clean.y using (cik) where cik in (select cik from t)"
    assert catalog.sources(con, query) == {"raw.x", "clean.y", "t"}
