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
