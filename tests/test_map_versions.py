"""A new map version is kept only when what the Map tab draws has changed."""

import json
from datetime import UTC, datetime, timedelta

import duckdb
import pytest

from engine import catalog, config, jobs, map_versions

AT = datetime(2026, 11, 30, 14, 15, tzinfo=UTC)


@pytest.fixture
def con(empty_warehouse, tmp_path, monkeypatch):
    """The empty warehouse with its map saved, its data folder a fresh one."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    catalog.save(empty_warehouse)
    return empty_warehouse


def versions() -> list[str]:
    return sorted(p.name for p in map_versions.folder().glob("*.json"))


def test_the_first_version_holds_what_the_front_end_draws_from(con):
    path = map_versions.keep(con, AT)
    assert path.name == "20261130T141500Z.json"
    kept = json.loads(path.read_text())
    assert kept["kept_at"] == "2026-11-30T14:15:00+00:00"
    assert {o["name"] for o in kept["objects"]} >= {"raw.sec_facts", "clean.pool"}
    assert {"objects", "columns", "enforced", "lineage", "keys", "links", "layers", "filters"} <= kept.keys()
    assert {"name": "clean.pool", "column": "cik"} in [{k: c[k] for k in ("name", "column")} for c in kept["columns"]]


def test_nothing_changed_keeps_nothing(con):
    map_versions.keep(con, AT)
    assert map_versions.keep(con, AT + timedelta(days=1)) is None
    assert versions() == ["20261130T141500Z.json"]


def test_counts_alone_keep_nothing(con):
    map_versions.keep(con, AT)
    con.execute("insert into raw.sec_daily by name select date '2026-11-30' as day")
    catalog.save(con)
    assert map_versions.keep(con, AT + timedelta(days=1)) is None


def test_a_new_column_keeps_a_new_version_and_leaves_the_old_one(con):
    first = map_versions.keep(con, AT)
    before = first.read_text()
    con.execute("alter table clean.pool add column note varchar")
    second = map_versions.keep(con, AT + timedelta(days=1))
    assert versions() == ["20261130T141500Z.json", "20261201T141500Z.json"]
    assert first.read_text() == before
    assert "note" in {c["column"] for c in json.loads(second.read_text())["columns"]}


def test_a_new_description_keeps_a_new_version(con):
    map_versions.keep(con, AT)
    con.execute("comment on table clean.pool is 'Said another way.'")
    assert map_versions.keep(con, AT + timedelta(hours=1)) is not None


@pytest.mark.parametrize(
    "code",
    [
        "select cik, name, * exclude (cik, name) from report.t",
        "select * replace (round(x)::bigint as x, round(y)::bigint as y, upper(name) as name) from report.t",
    ],
    ids=["exclude", "replace"],
)
def test_a_view_duckdb_writes_back_in_another_order_keeps_nothing(code, tmp_path, monkeypatch):
    """DuckDB writes the lists after a view's star back in another order whenever it writes the view again, as the
    comment each job saves on it does. The report views that show today's dollars have one."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    path = str(tmp_path / "w.duckdb")
    with duckdb.connect(path) as con:
        con.execute("create schema report; create table report.t (cik int, name varchar, x double, y double)")
        con.execute(f"create view report.v as {code}")
    kept = []
    for day in range(3):
        with duckdb.connect(path) as con:
            con.execute("comment on view report.v is 'Each row.'")
            kept.append(map_versions.keep(con, AT + timedelta(days=day)))
    assert kept[0] is not None and kept[1:] == [None, None]


@pytest.mark.parametrize(
    "before, after",
    [
        ("select cik from clean.pool", "select cik from clean.pool where cik > 0"),
        # the function replace() is no list after a star: its order is the code's own
        (
            "select replace(cik::varchar, '1', '2') as c from clean.pool",
            "select replace(cik::varchar, '2', '1') as c from clean.pool",
        ),
    ],
    ids=["where", "replace function"],
)
def test_a_view_with_new_code_keeps_a_new_version(con, before, after):
    con.execute(f"create schema report; create view report.v as {before}")
    map_versions.keep(con, AT)
    con.execute(f"create or replace view report.v as {after}")
    assert map_versions.keep(con, AT + timedelta(hours=1)) is not None


def test_the_last_version_is_compared_by_todays_rules(con):
    """A version kept before a rule learned to ignore something makes no version of its own."""
    first = map_versions.keep(con, AT)
    first.write_text(json.dumps({**json.loads(first.read_text()), "fingerprints": {}}))  # as an older rule wrote it
    assert map_versions.keep(con, AT + timedelta(days=1)) is None


def test_an_empty_warehouse_keeps_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert map_versions.keep(duckdb.connect(), AT) is None
    assert not map_versions.folder().exists()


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

    monkeypatch.setattr(map_versions, "keep", broken)
    jobs.run(lambda con: con.execute("create table t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select x from t").fetchone() == (42,)
    assert "map: no version kept" in capsys.readouterr().out
