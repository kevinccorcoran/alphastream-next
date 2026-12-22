"""Where the data lives, how each job ends with a matching copy, and how much memory DuckDB takes."""

import subprocess
import sys

import pytest

from engine import config, jobs


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "live"))
    return tmp_path


def test_data_lives_where_the_settings_say(dirs):
    assert config.live_warehouse() == dirs / "live" / "warehouse.duckdb"
    assert config.warehouse_copy() == dirs / "data" / "warehouse.duckdb"
    assert config.raw_dir("sec") == dirs / "data" / "raw" / "sec"


def test_outside_docker_the_live_warehouse_is_out_of_reach(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LIVE_DIR", raising=False)
    with pytest.raises(RuntimeError, match="docker compose run"):
        config.connect()


def test_every_job_ends_with_a_matching_copy(dirs):
    jobs.run(lambda con: con.execute("create table t as select 42 as x"))
    with config.connect_copy() as con:
        assert con.execute("select x from t").fetchone() == (42,)


def test_a_reader_holding_the_copy_never_blocks_the_engine(dirs):
    jobs.run(lambda con: con.execute("create table t as select 1 as x"))
    reader = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import duckdb, sys, time; con = duckdb.connect(sys.argv[1]); print('open', flush=True); time.sleep(30)",
            str(config.warehouse_copy()),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert reader.stdout.readline().strip() == "open"
        jobs.run(lambda con: con.execute("update t set x = 2"))
        with config.connect_copy() as con:
            assert con.execute("select x from t").fetchone() == (2,)
    finally:
        reader.kill()
        reader.wait()


def test_compacting_gives_freed_space_back_and_keeps_everything(monkeypatch, tmp_path):
    import duckdb

    monkeypatch.setenv("LIVE_DIR", str(tmp_path))
    live = config.live_warehouse()
    with duckdb.connect(str(live)) as con:
        con.execute("create schema raw")
        con.execute(
            "create table raw.big as select range as cik, md5(range::varchar) || md5((range + 1)::varchar) as pad from range(500000)"
        )
        con.execute("create view raw.small as select * from raw.big where cik < 10")
        con.execute("checkpoint")
        con.execute("delete from raw.big where cik >= 10")
        con.execute("checkpoint")
    before = live.stat().st_size
    config.compact()
    assert live.stat().st_size < before / 2
    with duckdb.connect(str(live), read_only=True) as con:
        assert con.execute("select count(*) from raw.big").fetchone() == (10,)
        assert con.execute("select count(*) from raw.small").fetchone() == (10,)


def test_duckdb_takes_half_a_container_s_memory_cap_and_at_most_3gb(tmp_path):
    cap = tmp_path / "memory.max"
    cap.write_text("4294967296\n")  # this Mac's 4g
    assert config.memory(cap) == "2147MB"
    cap.write_text(f"{16 * 2**30}\n")
    assert config.memory(cap) == "3GB"
    cap.write_text("max\n")  # no cap
    assert config.memory(cap) == "3GB"
    assert config.memory(tmp_path / "none") == "3GB"  # not in a container


def test_a_memory_setting_wins_over_the_cap(monkeypatch):
    monkeypatch.setenv("ENGINE_MEMORY", "1GB")
    assert config.duckdb_settings()["memory_limit"] == "1GB"
