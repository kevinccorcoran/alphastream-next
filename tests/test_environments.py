"""Dev and staging sit beside production and never act like it: no schedule, no backup, no SEC pull unless asked,
and they are filled from production's copy, which they never change."""

import importlib

import duckdb
import pytest

from engine import config, jobs, sec, seed, targets


@pytest.fixture
def env(monkeypatch, tmp_path):
    """An environment with its own data folder and live warehouse, and a production copy to seed from."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "warehouse"))
    monkeypatch.setenv("PROD_DATA", str(tmp_path / "prod"))

    def use(name: str):
        monkeypatch.setenv("ENGINE_ENV", name)

    return use


def prod_copy(tmp_path, ciks: list[int]) -> None:
    (tmp_path / "prod" / "raw" / "sec").mkdir(parents=True)
    (tmp_path / "prod" / "raw" / "sec" / "pull.json.gz").write_bytes(b"as received")
    with duckdb.connect(str(tmp_path / "prod" / "warehouse.duckdb")) as con:
        con.execute("create schema raw")
        con.execute("create table raw.sec_facts as select unnest($1::integer[]) as cik, 1.0 as val", [ciks])
        con.execute(
            "create table raw.sec_companies as select unnest($1::integer[]) as cik, 'x' as name, "
            "[]::varchar[] as tickers",
            [ciks],
        )
        con.execute(
            "create table raw.sec_tickers as select * from (values (789019, 'MSFT'), (320193, 'AAPL')) t(cik, ticker)"
        )
        con.execute("create table raw.sec_tags as select 'us-gaap' as taxonomy, 'Revenues' as tag")
        con.execute("create schema clean")
        con.execute("create table clean.pool as select unnest($1::integer[]) as cik, true as in_pool", [ciks])


def test_production_is_the_default_and_a_wrong_name_fails_loudly(monkeypatch):
    monkeypatch.delenv("ENGINE_ENV", raising=False)
    assert config.environment() == "prod" and config.is_prod()
    monkeypatch.setenv("ENGINE_ENV", "test")
    with pytest.raises(ValueError, match="dev, staging, prod"):
        config.environment()


def test_only_production_backs_up(env, monkeypatch, capsys):
    env("staging")
    monkeypatch.setenv("RESTIC_REPOSITORY", "b2:bucket:x")
    jobs.backup_raw()
    assert "only production backs up" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="Only production"):
        jobs.backup_init()


def test_dev_pulls_from_the_sec_only_when_asked(env, monkeypatch):
    env("dev")
    with pytest.raises(RuntimeError, match="ALLOW_SEC=1"):
        jobs.sec_fetch_daily()
    monkeypatch.setenv("ALLOW_SEC", "1")
    jobs.sec_allowed()  # asked, so no refusal


def test_production_is_never_seeded(env, tmp_path):
    env("prod")
    with pytest.raises(RuntimeError, match="never seeded"):
        seed.seed()


def test_staging_is_a_full_copy_of_production(env, tmp_path):
    env("staging")
    prod_copy(tmp_path, [1, 2, 3])
    seed.seed()
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        assert con.execute("select count(*) from raw.sec_facts").fetchone() == (3,)
    assert (tmp_path / "data" / "raw" / "sec" / "pull.json.gz").read_bytes() == b"as received"
    assert (tmp_path / "data" / "warehouse.duckdb").exists()  # its own copy, for its own dashboard


def test_a_spill_folder_left_beside_a_warehouse_never_stops_a_seed_or_a_copy(env, tmp_path):
    """A build that spills to disk leaves DuckDB's spill folder, warehouse.duckdb.tmp, beside its database. On
    2026-11-25 one in staging's volume stopped the next seed, which named its own file that way."""
    env("staging")
    prod_copy(tmp_path, [1, 2, 3])
    for folder in ("warehouse", "data"):
        (tmp_path / folder / "warehouse.duckdb.tmp").mkdir(parents=True)
    seed.seed()  # it swaps in the warehouse, then publishes the copy beside the data folder's own spill folder
    with duckdb.connect(str(tmp_path / "data" / "warehouse.duckdb"), read_only=True) as con:
        assert con.execute("select count(*) from raw.sec_facts").fetchone() == (3,)


def dev_list(tmp_path, monkeypatch, *entries) -> None:
    monkeypatch.setattr(targets, "TICKERS_SUB", list(entries))


def test_dev_holds_exactly_its_listed_companies_and_production_is_untouched(env, tmp_path, monkeypatch):
    env("dev")
    prod_copy(tmp_path, [789019, 320193, 1418091, *range(1, 21)])
    dev_list(tmp_path, monkeypatch, "msft", "AAPL", 1418091)  # a CIK for a delisted company
    built = []
    monkeypatch.setattr(seed.clean, "build", lambda con: built.append("clean"))
    monkeypatch.setattr(seed.features, "build", lambda con: built.append("features"))
    before = (tmp_path / "prod" / "warehouse.duckdb").read_bytes()
    seed.seed()
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        facts = {cik for (cik,) in con.execute("select cik from raw.sec_facts").fetchall()}
        companies = {cik for (cik,) in con.execute("select cik from raw.sec_companies").fetchall()}
        tags = con.execute("select count(*) from raw.sec_tags").fetchone()
        in_pool = {cik for (cik,) in con.execute("select cik from clean.pool").fetchall()}
    assert facts == companies == in_pool == {789019, 320193, 1418091}
    assert tags == (1,)  # tables without companies come whole
    assert built == ["clean", "features"]
    assert (tmp_path / "prod" / "warehouse.duckdb").read_bytes() == before


def test_a_ticker_that_matches_no_company_stops_the_seed_and_is_named(env, tmp_path, monkeypatch):
    env("dev")
    prod_copy(tmp_path, [789019])
    dev_list(tmp_path, monkeypatch, "MSFT", "NOPE", 999)
    with pytest.raises(RuntimeError, match="NOPE, 999"):
        seed.seed()
    assert not (tmp_path / "warehouse" / "warehouse.duckdb").exists()


def test_a_dev_pull_asks_the_sec_only_about_the_listed_companies(env, tmp_path, monkeypatch):
    env("dev")
    day = sec.date(2026, 11, 10)
    folder = tmp_path / "data" / "raw" / "sec" / "daily" / "20261110"
    folder.mkdir(parents=True)
    (folder / "master.idx").write_text("789019|MICROSOFT|10-Q|2026-11-10|x\n1|OTHER|10-Q|2026-11-10|y\n")
    asked = []
    monkeypatch.setattr(sec, "download", lambda url, dest, notes=None: asked.append(url))
    sec.pull_day(day, {789019})
    assert asked and all("0000789019" in url for url in asked)


def test_outside_production_nothing_runs_on_its_own_and_the_daily_job_only_rebuilds(monkeypatch):
    from engine import pipeline

    try:
        monkeypatch.setenv("ENGINE_ENV", "dev")
        dev = importlib.reload(pipeline)
        assert dev.daily_schedule.default_status.value == "STOPPED"
        assert dev.catch_up.default_status.value == "STOPPED"
        keys = dev.daily.selection.resolve(dev.defs.resolve_asset_graph())
        assert {k.to_user_string() for k in keys} == {"clean/fundamentals", "features/ratios", "features/ranks"}
    finally:
        monkeypatch.delenv("ENGINE_ENV")
        prod = importlib.reload(pipeline)
    assert prod.daily_schedule.default_status.value == "RUNNING"
    keys = prod.daily.selection.resolve(prod.defs.resolve_asset_graph())
    assert {k.to_user_string() for k in keys} == {
        "raw/sec",
        "clean/fundamentals",
        "features/ratios",
        "features/ranks",
        "backup/raw",
    }


def test_staging_and_production_hold_the_pool_and_dev_its_own_list(monkeypatch):
    for env, want in (("prod", targets.POOL), ("staging", targets.POOL), ("dev", targets.TICKERS_SUB)):
        monkeypatch.setenv("ENGINE_ENV", env)
        assert targets.tickers() == want


def test_a_dev_pull_saves_only_its_own_companies_tickers_and_keeps_the_file_whole(env, tmp_path):
    env("dev")
    folder = tmp_path / "tickers"
    folder.mkdir()
    doc = {
        "fields": ["cik", "name", "ticker", "exchange"],
        "data": [[789019, "MICROSOFT", "MSFT", "Nasdaq"], [1, "X", "X", "OTC"]],
    }
    (folder / "list.json.gz").write_bytes(sec.gzip.compress(sec.json.dumps(doc).encode()))
    (folder / "notes.jsonl").write_text(
        sec.json.dumps({"file": "list.json.gz", "fetched_at": "2026-11-11T12:00:00+00:00"}) + "\n"
    )
    with duckdb.connect() as con:
        con.execute("create schema raw")
        sec.load_tickers(con, folder / "list.json.gz", {789019})
        assert con.execute("select ticker from raw.sec_tickers").fetchall() == [("MSFT",)]
    assert sec.json.loads(sec.gzip.decompress((folder / "list.json.gz").read_bytes())) == doc
