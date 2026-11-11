"""Dev and staging sit beside production and never act like it: no schedule, no backup, no SEC pull unless asked,
and they are filled from production's copy, which they never change."""

import importlib

import duckdb
import pytest

from engine import config, jobs, seed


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
        con.execute("create table raw.sec_companies as select unnest($1::integer[]) as cik, 'x' as name", [ciks])
        con.execute("create table raw.sec_tags as select 'us-gaap' as taxonomy, 'Revenues' as tag")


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


def test_dev_keeps_a_fixed_sample_with_microsoft_and_production_is_untouched(env, tmp_path, monkeypatch):
    env("dev")
    prod_copy(tmp_path, [789019, *range(1, 21)])
    monkeypatch.setenv("DEV_SAMPLE", "5")
    built = []
    monkeypatch.setattr(seed.clean, "build", lambda con: built.append("clean"))
    monkeypatch.setattr(seed.features, "build", lambda con: built.append("features"))
    before = (tmp_path / "prod" / "warehouse.duckdb").read_bytes()
    seed.seed()
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        facts = {cik for (cik,) in con.execute("select cik from raw.sec_facts").fetchall()}
        companies = {cik for (cik,) in con.execute("select cik from raw.sec_companies").fetchall()}
        tags = con.execute("select count(*) from raw.sec_tags").fetchone()
    assert len(facts) == 5 and 789019 in facts and companies == facts
    assert tags == (1,)  # tables without companies come whole
    assert built == ["clean", "features"]
    seed.seed()  # the same sample every time
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        assert {cik for (cik,) in con.execute("select cik from raw.sec_facts").fetchall()} == facts
    assert (tmp_path / "prod" / "warehouse.duckdb").read_bytes() == before


def test_outside_production_nothing_runs_on_its_own_and_the_daily_job_only_rebuilds(monkeypatch):
    from engine import pipeline

    try:
        monkeypatch.setenv("ENGINE_ENV", "dev")
        dev = importlib.reload(pipeline)
        assert dev.daily_schedule.default_status.value == "STOPPED"
        assert dev.catch_up.default_status.value == "STOPPED"
        keys = dev.daily.selection.resolve(dev.defs.resolve_asset_graph())
        assert {k.to_user_string() for k in keys} == {"clean/fundamentals", "features/ratios"}
    finally:
        monkeypatch.delenv("ENGINE_ENV")
        prod = importlib.reload(pipeline)
    assert prod.daily_schedule.default_status.value == "RUNNING"
    keys = prod.daily.selection.resolve(prod.defs.resolve_asset_graph())
    assert {k.to_user_string() for k in keys} == {"raw/sec", "clean/fundamentals", "features/ratios", "backup/raw"}
