import json
from datetime import UTC, datetime, timedelta

import duckdb
import pytest

from engine import catalog, config, history, jobs, pool, sec

AT = datetime(2026, 11, 30, 14, 15, tzinfo=UTC)


@pytest.fixture
def con(tmp_path, monkeypatch):
    """A warehouse with every raw table, an empty pool and its map, its data folder a fresh one."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    con = duckdb.connect()
    con.execute("create schema raw")
    for table, columns in sec.TABLES.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    catalog.save(con)
    return con


def versions() -> list[str]:
    return sorted(p.name for p in history.folder().glob("*.json"))


def test_the_first_version_holds_what_the_dashboard_draws_from(con):
    path = history.keep(con, AT)
    assert path.name == "20261130T141500Z.json"
    kept = json.loads(path.read_text())
    assert kept["kept_at"] == "2026-11-30T14:15:00+00:00"
    assert {o["name"] for o in kept["objects"]} >= {"raw.sec_facts", "clean.pool"}
    assert {"objects", "columns", "enforced", "lineage", "keys", "links", "layers", "filters"} <= kept.keys()
    assert {"name": "clean.pool", "column": "cik"} in [{k: c[k] for k in ("name", "column")} for c in kept["columns"]]


def test_nothing_changed_keeps_nothing(con):
    history.keep(con, AT)
    assert history.keep(con, AT + timedelta(days=1)) is None
    assert versions() == ["20261130T141500Z.json"]


def test_counts_alone_keep_nothing(con):
    history.keep(con, AT)
    con.execute("insert into raw.sec_daily by name select date '2026-11-30' as day")
    catalog.save(con)
    assert history.keep(con, AT + timedelta(days=1)) is None


def test_a_new_column_keeps_a_new_version_and_leaves_the_old_one(con):
    first = history.keep(con, AT)
    before = first.read_text()
    con.execute("alter table clean.pool add column note varchar")
    second = history.keep(con, AT + timedelta(days=1))
    assert versions() == ["20261130T141500Z.json", "20261201T141500Z.json"]
    assert first.read_text() == before
    assert "note" in {c["column"] for c in json.loads(second.read_text())["columns"]}


def test_a_new_description_keeps_a_new_version(con):
    history.keep(con, AT)
    con.execute("comment on table clean.pool is 'Said another way.'")
    assert history.keep(con, AT + timedelta(hours=1)) is not None


def test_a_view_duckdb_writes_back_in_another_order_keeps_nothing(tmp_path, monkeypatch):
    """DuckDB writes a view's exclude list back in either order each time the warehouse reopens."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    path = str(tmp_path / "w.duckdb")
    with duckdb.connect(path) as con:
        con.execute("create schema report; create table report.t (cik int, name varchar, x int)")
        con.execute("create view report.v as select cik, name, * exclude (cik, name) from report.t")
    kept = []
    for day in range(3):
        with duckdb.connect(path) as con:
            con.execute("comment on view report.v is 'Each row.'")
            kept.append(history.keep(con, AT + timedelta(days=day)))
    assert kept[0] is not None and kept[1:] == [None, None]


def test_a_view_with_new_code_keeps_a_new_version(con):
    con.execute("create schema report; create view report.v as select cik from clean.pool")
    history.keep(con, AT)
    con.execute("create or replace view report.v as select cik from clean.pool where cik > 0")
    assert history.keep(con, AT + timedelta(hours=1)) is not None


def test_an_empty_warehouse_keeps_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert history.keep(duckdb.connect(), AT) is None
    assert not history.folder().exists()


def test_each_job_keeps_a_version_when_the_map_changed(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))
    jobs.run(lambda con: con.execute("create schema raw; create table raw.t as select 42 as x"))
    jobs.run(lambda con: con.execute("insert into raw.t values (43)"))
    assert len(versions()) == 1
    assert "map: a new version kept" in capsys.readouterr().out


def test_a_job_still_ends_with_its_copy_when_no_version_can_be_kept(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))

    def broken(con):
        raise OSError("disk full")

    monkeypatch.setattr(history, "keep", broken)
    jobs.run(lambda con: con.execute("create table t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select x from t").fetchone() == (42,)
    assert "map: no version kept" in capsys.readouterr().out
