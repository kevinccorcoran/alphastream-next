"""The off-site backup: the raw files and the map's versions go to restic, and a failed backup fails the run."""

import subprocess

import pytest

from engine import backup, config, jobs


@pytest.fixture
def calls(tmp_path, monkeypatch):
    """Every restic call, recorded instead of run."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    made = []
    monkeypatch.setattr(subprocess, "run", lambda args, env, check: made.append((args, env)))
    return made


def test_without_a_repository_there_is_no_backup(calls, monkeypatch, capsys):
    monkeypatch.delenv("RESTIC_REPOSITORY", raising=False)
    jobs.backup_raw()
    assert calls == []
    assert "No backup set up" in capsys.readouterr().out


def test_the_backup_sends_the_raw_folder_as_one_host_then_checks_it(calls, tmp_path, monkeypatch):
    monkeypatch.setenv("RESTIC_REPOSITORY", "b2:bucket:alphastream-next")
    monkeypatch.setenv("RESTIC_PASSWORD", "secret")
    assert backup.backup()
    (sent, env), (checked, _) = calls
    assert sent == ["restic", "backup", str(tmp_path / "raw"), "--host", "engine", "--tag", "raw"]
    assert checked == ["restic", "check"]
    assert env["RESTIC_REPOSITORY"] == "b2:bucket:alphastream-next" and env["RESTIC_PASSWORD"] == "secret"


def test_the_maps_versions_go_off_site_as_their_own_snapshot(calls, tmp_path, monkeypatch):
    monkeypatch.setenv("RESTIC_REPOSITORY", "b2:bucket:alphastream-next")
    (tmp_path / "map").mkdir()
    assert backup.backup()
    assert [args for args, _ in calls] == [
        ["restic", "backup", str(tmp_path / "raw"), "--host", "engine", "--tag", "raw"],
        ["restic", "backup", str(tmp_path / "map"), "--host", "engine", "--tag", "map"],
        ["restic", "check"],
    ]


def test_settings_in_the_env_file_reach_restic(calls, monkeypatch):
    monkeypatch.delenv("RESTIC_REPOSITORY", raising=False)
    monkeypatch.delenv("B2_ACCOUNT_KEY", raising=False)
    monkeypatch.setattr(config, "_env_file", lambda: {"RESTIC_REPOSITORY": "b2:bucket:x", "B2_ACCOUNT_KEY": "k"})
    backup.backup()
    assert calls[0][1]["B2_ACCOUNT_KEY"] == "k"


def test_a_failed_backup_fails_the_run_and_says_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RESTIC_REPOSITORY", "b2:bucket:x")

    def fail(args, env, check):
        raise subprocess.CalledProcessError(10, args)

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(RuntimeError, match="backup-init"):
        backup.backup()
