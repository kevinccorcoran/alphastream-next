"""The status page: what it shows from the copy, and that it opens the copy read only."""

import os

import duckdb
import pytest

from status_page import main, warehouse


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LIVE_DIR", raising=False)  # as on the Mac: the live warehouse is out of reach
    return tmp_path


def _publish(data, sql):
    """Make a copy the way the engine does: build it beside, then swap it in."""
    tmp = data / "warehouse.duckdb.tmp"
    with duckdb.connect(str(tmp)) as con:
        con.execute(sql)
    os.replace(tmp, data / "warehouse.duckdb")


def _text(component) -> str:
    children = getattr(component, "children", component)
    if isinstance(children, (list, tuple)):
        return " ".join(_text(c) for c in children)
    return _text(children) if hasattr(children, "children") else "" if children is None else str(children)


def test_each_table_shows_its_rows_and_newest_times(data):
    _publish(
        data,
        """create schema raw;
        create table raw.filings as select * from (values
            (1, timestamptz '2026-11-02 13:05:00+00', timestamptz '2026-10-30 20:01:00+00'),
            (2, timestamptz '2026-11-03 13:05:00+00', timestamptz '2026-11-01 21:30:00+00')) t(x, fetched_at, public_at);
        create table raw.tags as select 1 as x""",
    )
    filings, tags = warehouse.tables()
    assert (filings["table"], filings["rows"], filings["columns"]) == ("raw.filings", 2, 3)
    assert main._when(filings["newest_fetched_at"]) == "2026-11-03 13:05 UTC"
    assert main._when(filings["newest_public_at"]) == "2026-11-01 21:30 UTC"
    assert "newest_fetched_at" not in tags


def test_a_new_copy_shows_on_the_next_read(data):
    _publish(data, "create table t as select 1 as x")
    assert warehouse.tables()[0]["rows"] == 1
    _publish(data, "create table t as select * from range(5)")
    assert warehouse.tables()[0]["rows"] == 5


def test_every_layer_is_listed_and_an_empty_one_is_not_built_yet(data):
    _publish(data, "create schema raw; create table raw.t as select * from range(3)")
    page = _text(main.layout())
    assert [layer["layer"] for layer in warehouse.layers(warehouse.tables())] == list(warehouse.LAYERS)
    assert page.count("not built yet") == len(warehouse.LAYERS) - 1


def test_raw_pulls_count_pulls_and_not_their_notes(data):
    bulk = data / "raw" / "sec" / "bulk" / "20261103T140509Z"
    bulk.mkdir(parents=True)
    (bulk / "companyfacts.zip").write_bytes(b"x" * 10)
    (bulk / "companyfacts.zip.json").write_text("{}")
    tickers = data / "raw" / "sec" / "tickers"
    tickers.mkdir()
    (tickers / "20261103T150636Z.json.gz").write_bytes(b"x")
    (tickers / "notes.jsonl").write_text("{}\n")
    (tickers / "20261103T152814Z.json.gz.part").write_bytes(b"x")
    pulls = {p["kind"]: p for p in warehouse.raw_pulls()}
    assert (pulls["bulk"]["pulls"], pulls["bulk"]["newest"]) == (1, "20261103T140509Z")
    assert (pulls["tickers"]["pulls"], pulls["tickers"]["newest"]) == (1, "20261103T150636Z.json.gz")


def test_before_the_first_job_the_page_says_so_and_health_fails(data):
    page = _text(main.layout())
    assert "No job has run yet" in page and "No tables yet" in page and "Nothing pulled yet" in page
    assert main.server.test_client().get("/healthz").status_code == 503
    _publish(data, "create table t as select 1 as x")
    assert main.server.test_client().get("/healthz").status_code == 200


def test_the_status_page_opens_the_copy_read_only(data):
    _publish(data, "create table t as select 1 as x")
    warehouse._tables.cache_clear()
    warehouse.tables()
    assert sorted(p.name for p in data.iterdir()) == ["warehouse.duckdb"]  # no log or lock file left beside it
