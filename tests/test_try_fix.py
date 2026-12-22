"""tools/try_fix.sh --compare-only: a rerun names only the code the full trial built staging with (#119).
Each test makes a checkout with a pull request on its own origin, so the script runs as it does on the Mac. Only the
refusals run whole: they stop before the compare, which needs the engine and a real staging copy."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "try_fix.sh"


def _git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def checkout(tmp_path):
    """A checkout whose origin holds pull request 7 at one commit, and a staging copy beside it."""
    origin, main = tmp_path / "origin.git", tmp_path / "main"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", str(main)], check=True)
    _git(main, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "fix")
    _git(main, "remote", "add", "origin", str(origin))
    _git(main, "push", "-q", "origin", "HEAD:refs/pull/7/head")
    (main / "tools").mkdir()
    shutil.copy(SCRIPT, main / "tools" / "try_fix.sh")
    (main / "data-staging" / "trial").mkdir(parents=True)
    (main / "data-staging" / "warehouse.duckdb").write_bytes(b"built")
    return main


def _copy(main) -> str:
    s = os.stat(main / "data-staging" / "warehouse.duckdb")
    return f"{s.st_ino}:{int(s.st_mtime)}"


def _rerun(main, pr="7"):
    return subprocess.run(
        ["bash", str(main / "tools" / "try_fix.sh"), "--compare-only", pr, "net_income"], capture_output=True, text=True
    )


def _built(main, pr, sha, copy=None):
    (main / "data-staging" / "trial" / "built").write_text(f"{pr} {sha} {copy or _copy(main)}\n")


def test_a_rerun_with_no_full_trial_behind_it_refuses(checkout):
    ran = _rerun(checkout)
    assert ran.returncode == 5 and "No full trial built staging" in ran.stderr


def test_a_rerun_for_another_pull_request_than_staging_was_built_for_refuses(checkout):
    _built(checkout, "6", _git(checkout, "rev-parse", "HEAD"))
    ran = _rerun(checkout)
    assert ran.returncode == 5 and "built for #6, not #7" in ran.stderr


def test_a_rerun_after_new_code_was_pushed_refuses(checkout):
    _built(checkout, "7", _git(checkout, "rev-parse", "HEAD"))
    _git(checkout, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "more")
    _git(checkout, "push", "-q", "-f", "origin", "HEAD:refs/pull/7/head")
    ran = _rerun(checkout)
    assert ran.returncode == 5 and "#7 has new code since staging was built" in ran.stderr


def test_a_rerun_after_staging_changed_refuses(checkout):
    _built(checkout, "7", _git(checkout, "rev-parse", "HEAD"), copy="1:1")
    ran = _rerun(checkout)
    assert ran.returncode == 5 and "Staging changed since" in ran.stderr


def test_a_rerun_of_the_code_staging_was_built_with_goes_on_to_compare(checkout):
    _built(checkout, "7", _git(checkout, "rev-parse", "HEAD"))
    ran = _rerun(checkout)
    assert ran.returncode != 5, ran.stderr
    assert (
        '"step": "comparing before and after"' in (checkout / "data-staging" / "trial" / "status.json").read_text()
        or "comparing before and after" in ran.stdout
    )
