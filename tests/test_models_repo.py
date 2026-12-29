"""The models repo's build: found where MODELS_DIR points, run on the live warehouse after each daily run, and put on
the map with the entries it gives. Each test makes a stand-in repo: its names here are made up."""

import os
import shutil
import subprocess
from pathlib import Path

import dagster as dg
import pytest

from engine import catalog, config, jobs, models_repo, pipeline

MAKEFILE = Path(__file__).resolve().parents[1] / "Makefile"

BUILD = """
def build(con):
    con.execute("create schema if not exists made")
    con.execute("create or replace table made.things as select cik from clean.fundamentals")

LAYERS = {"made": "what the stand-in repo makes"}
BUILT_FROM = {"made.things": ["clean.fundamentals"]}
KEYS = {"made.things": ["cik"]}
LINKS = [("made.things", ["cik"], "clean.fundamentals", ["cik"])]
"""
NONE = {"LAYERS": {}, "BUILT_FROM": {}, "KEYS": {}, "LINKS": []}  # what the map gets when the repo gives nothing


@pytest.fixture
def repo(tmp_path, monkeypatch, env):
    """A stand-in models repo on main, and a live warehouse holding clean.fundamentals."""
    env("prod")
    folder = tmp_path / "models"
    (folder / ".git").mkdir(parents=True)
    (folder / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (folder / "build.py").write_text(BUILD)
    monkeypatch.setenv("MODELS_DIR", str(folder))
    jobs.run(lambda con: con.execute("create schema clean; create table clean.fundamentals as select 7 as cik"))
    return folder


def test_after_the_build_the_copy_holds_its_table_on_the_map_with_its_arrow(repo, capsys):
    jobs.models_build()
    with config.connect_copy() as con:
        assert con.execute("select cik from made.things").fetchall() == [(7,)]
        assert con.execute("select source from main.lineage where name = 'made.things'").fetchall() == [
            ("clean.fundamentals",)
        ]
        assert con.execute("select columns from main.keys where name = 'made.things'").fetchall() == [(["cik"],)]
        assert con.execute("select * from main.links where name = 'made.things'").fetchall() == [
            ("made.things", ["cik"], "clean.fundamentals", ["cik"])
        ]
        assert con.execute("select about from main.layers where name = 'made'").fetchall() == [
            ("what the stand-in repo makes",)
        ]
    assert "no entry" not in capsys.readouterr().out


def test_every_job_s_map_keeps_the_repo_s_tables_on_it(repo, capsys):
    jobs.models_build()
    jobs.refresh_copy()  # a job that builds nothing of the repo's
    with config.connect_copy() as con:
        assert con.execute("select count(*) from main.lineage where name = 'made.things'").fetchone() == (1,)
    assert "no entry" not in capsys.readouterr().out


def test_without_the_repo_there_is_nothing_to_build_and_the_job_says_why(repo, monkeypatch, capsys):
    monkeypatch.delenv("MODELS_DIR")
    jobs.models_build()
    assert "no models repo: MODELS_DIR is not set. Nothing to build" in capsys.readouterr().out
    (repo / "build.py").unlink()
    monkeypatch.setenv("MODELS_DIR", str(repo))
    jobs.models_build()
    assert "it has no build.py. Nothing to build" in capsys.readouterr().out
    with config.connect_copy() as con:
        assert not con.execute("select * from duckdb_tables() where schema_name = 'made'").fetchall()


def test_production_builds_only_the_repo_s_main_branch(repo, env, capsys):
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/trying-a-change\n")
    jobs.models_build()
    assert "is on trying-a-change: production builds only main" in capsys.readouterr().out
    env("dev")  # where a change is tried first
    jobs.models_build()
    with config.connect_copy() as con:
        assert con.execute("select count(*) from made.things").fetchone() == (1,)


def test_a_build_that_fails_leaves_the_warehouse_and_its_copy_as_they_were(repo):
    (repo / "build.py").write_text(BUILD.replace("from clean.fundamentals", "from clean.missing"))
    with pytest.raises(Exception, match="missing"):
        jobs.models_build()
    with config.connect_copy() as con:
        assert not con.execute("select * from duckdb_tables() where schema_name = 'made'").fetchall()
        assert con.execute("select cik from clean.fundamentals").fetchall() == [(7,)]


def test_a_build_py_that_cannot_be_read_gives_the_map_no_entries_and_says_so(repo, capsys):
    (repo / "build.py").write_text("this is not python")
    assert models_repo.entries() == NONE
    assert "the models repo's entries are left out" in capsys.readouterr().out


def test_a_build_py_without_joins_still_gives_its_other_entries(repo):
    (repo / "build.py").write_text(BUILD[: BUILD.index("LINKS")])
    given = models_repo.entries()
    assert given["LINKS"] == [] and given["KEYS"] == {"made.things": ["cik"]}


def test_the_daily_run_leaves_the_build_to_its_own_job_which_starts_once_it_succeeds():
    daily = pipeline.defs.resolve_job_def("daily").asset_layer.selected_asset_keys
    assert dg.AssetKey(["models", "build"]) not in daily
    assert pipeline.defs.resolve_job_def("models").asset_layer.selected_asset_keys == {dg.AssetKey(["models", "build"])}
    sensor = pipeline.defs.resolve_sensor_def("after_daily")
    assert sensor.job_name == "models"
    assert sensor.default_status == dg.DefaultSensorStatus.RUNNING  # in production
    assert [s.name for s in pipeline.defs.sensors] == ["catch_up", "after_daily"]


def test_the_map_s_own_entries_are_unchanged_without_the_repo():
    assert models_repo.entries() == NONE
    assert "made.things" not in catalog.BUILT_FROM


def test_a_folder_with_no_build_gives_the_map_no_entries_and_says_why(repo, capsys):
    (repo / "build.py").unlink()  # as the empty folder the deploy's jobs once mounted
    assert models_repo.entries() == {"LAYERS": {}, "BUILT_FROM": {}, "KEYS": {}, "LINKS": []}
    assert "the models repo's entries are left out: no models repo at" in capsys.readouterr().out


def _models_dir_of_make(folder: Path) -> str:
    """MODELS_DIR as make sets it for compose when it runs in this folder, read from make's own list of variables."""
    env = {k: v for k, v in os.environ.items() if k != "MODELS_DIR"}
    listed = subprocess.run(
        ["make", "-pn", "-C", str(folder), "help"], env=env, capture_output=True, text=True, check=True
    ).stdout
    return next(line.split(":=", 1)[1].strip() for line in listed.splitlines() if line.startswith("MODELS_DIR :="))


def test_make_mounts_the_models_repo_beside_the_main_checkout_also_from_a_worktree(tmp_path):
    main = tmp_path / "alphastream-next"
    main.mkdir()
    shutil.copy(MAKEFILE, main / "Makefile")
    git = ["git", "-C", str(main), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(main)], check=True)
    subprocess.run([*git, "add", "Makefile"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "make"], check=True)
    deploy = main / ".trials" / "deploy"  # where the merge and deploy runs its jobs
    subprocess.run([*git, "worktree", "add", "-q", "--detach", str(deploy)], check=True)
    beside = os.path.realpath(tmp_path / "alphastream-next-models")
    assert os.path.realpath(_models_dir_of_make(deploy)) == beside
    assert os.path.realpath(_models_dir_of_make(main)) == beside
    (main / ".env").write_text("MODELS_DIR=/srv/models\n")
    (deploy / ".env").symlink_to(main / ".env")  # as the deploy links it
    assert _models_dir_of_make(deploy) == "/srv/models"
