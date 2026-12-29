"""Dev and staging sit beside production and never act like it: no schedule, no backup, no SEC pull unless asked,
and they are filled from production's copy, which they never change."""

import importlib

import duckdb
import pytest

from engine import config, jobs, sec, targets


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


def test_dev_fetches_from_massive_only_when_asked(env, monkeypatch):
    env("dev")
    with pytest.raises(RuntimeError, match="ALLOW_MASSIVE=1"):
        jobs.massive_fetch()
    with pytest.raises(RuntimeError, match="ALLOW_MASSIVE=1"):
        jobs.massive_fetch_history()
    monkeypatch.setenv("ALLOW_MASSIVE", "1")
    jobs.massive_allowed()  # asked, so no refusal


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
        assert {k.to_user_string() for k in keys} == {"clean/fundamentals", "features/ratios"}
    finally:
        monkeypatch.delenv("ENGINE_ENV")
        prod = importlib.reload(pipeline)
    assert prod.daily_schedule.default_status.value == "RUNNING"
    keys = prod.daily.selection.resolve(prod.defs.resolve_asset_graph())
    assert {k.to_user_string() for k in keys} == {
        "raw/sec",
        "raw/price_index",
        "raw/massive",
        "clean/fundamentals",
        "features/ratios",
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
