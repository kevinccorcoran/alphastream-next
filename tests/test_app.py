import os

import duckdb
import pytest

from app import main, parts, warehouse
from app.pages import pool_3d, status
from engine import config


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
    assert parts.when(filings["newest_fetched_at"]) == "2026-11-03 13:05 UTC"
    assert parts.when(filings["newest_public_at"]) == "2026-11-01 21:30 UTC"
    assert "newest_fetched_at" not in tags


def test_a_new_copy_shows_on_the_next_read(data):
    _publish(data, "create table t as select 1 as x")
    assert warehouse.tables()[0]["rows"] == 1
    _publish(data, "create table t as select * from range(5)")
    assert warehouse.tables()[0]["rows"] == 5


def test_every_layer_is_listed_and_an_empty_one_is_not_built_yet(data):
    _publish(data, "create schema raw; create table raw.t as select * from range(3)")
    page = _text(status.layout())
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
    page = _text(status.layout())
    assert "No job has run yet" in page and "No tables yet" in page and "Nothing pulled yet" in page
    assert main.server.test_client().get("/healthz").status_code == 503
    _publish(data, "create table t as select 1 as x")
    assert main.server.test_client().get("/healthz").status_code == 200


def test_the_dashboard_opens_the_copy_read_only(data):
    _publish(data, "create table t as select 1 as x")
    warehouse._tables.cache_clear()
    warehouse.tables()
    assert sorted(p.name for p in data.iterdir()) == ["warehouse.duckdb"]  # no log or lock file left beside it


def test_every_page_file_joins_the_menu_and_answers(data):
    _publish(data, "create table t as select 1 as x")
    menu = _text(main.menu())
    assert "Status" in menu and "Pool in 3D" in menu
    for page in ("/", "/pool-3d"):
        assert main.server.test_client().get(page).status_code == 200


def test_other_apps_join_the_menu_from_settings(monkeypatch):
    monkeypatch.setattr(config, "_env_file", lambda: {"APP_LINKS": "AlphaStream=http://localhost:8050, Bad"})
    assert parts.other_apps() == [("AlphaStream", "http://localhost:8050")]
    assert "AlphaStream" in _text(main.menu())


RATIOS_COPY = """create schema features; create schema clean;
    create table features.ratios_latest as select * from (values
        (1, 'Listed Co', 'LST', date '2026-06-30', 0.10, 0.20, 0.30),
        (1, 'Listed Co', 'LST', date '2026-09-30', 0.11, 0.21, 0.31),
        (2, 'Dead Co', null, date '2021-12-31', 0.05, -0.10, 0.02),
        (3, 'Missing Co', 'MIS', date '2026-09-30', 0.10, null, 0.30)
    ) t(cik, name, ticker, quarter_end, operating_margin, revenue_growth, return_on_equity);
    create table clean.pool as select * from (values
        (1, true, 'trades on Nasdaq or NYSE'), (2, true, 'delisted, once on an exchange'), (3, true, 'trades on Nasdaq or NYSE')
    ) t(cik, in_pool, reason)"""


def test_the_3d_page_draws_each_company_once_at_its_latest_quarter(data):
    _publish(data, RATIOS_COPY)
    fig, note = pool_3d.draw("operating_margin", "revenue_growth", "return_on_equity")
    points = {trace.name: list(zip(trace.x, trace.y, trace.z, strict=True)) for trace in fig.data}
    assert points == {"Delisted": [(0.05, -0.10, 0.02)], "Listed": [(0.11, 0.21, 0.31)]}  # Missing Co lacks one ratio
    assert note == "2 companies shown."


def test_with_many_companies_the_most_extreme_values_are_left_out(data):
    _publish(
        data,
        """create schema features;
        create table features.ratios_latest as
        select range as cik, 'Co ' || range as name, null as ticker, date '2026-09-30' as quarter_end,
               case when range = 0 then 1000.0 else range / 1000 end as operating_margin,
               0.1 as revenue_growth, 0.2 as return_on_equity
        from range(200)""",
    )
    found = pool_3d.companies("operating_margin", "revenue_growth", "return_on_equity")
    assert 1000.0 not in set(found["x"]) and len(found) < 200
    assert set(found["status"]) == {"Company"}  # no pool in this copy yet: one color for all


def test_the_3d_page_takes_only_its_own_ratios(data):
    _publish(data, RATIOS_COPY)
    with pytest.raises(ValueError, match="Not a ratio"):
        pool_3d.companies("name; drop table clean.pool", "revenue_growth", "return_on_equity")


def test_the_3d_page_says_when_there_is_nothing_to_draw(data):
    fig, note = pool_3d.draw("operating_margin", "revenue_growth", "return_on_equity")
    assert not fig.data and note == "No companies with all three ratios yet."
