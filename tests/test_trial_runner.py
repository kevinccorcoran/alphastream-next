"""The runner of trials, at night, and deploys, at any hour (tools/trial_runner.sh), with stand-ins for all it starts."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

RUNNER = Path(__file__).parents[1] / "tools" / "trial_runner.sh"
SHA = "a" * 40
FAKES = {
    "curl": """echo '{"data":{"runsOrError":{"results":['"$RUNS"']}}}'""",
    "docker": "",
    "pgrep": "exit 1",
    "pmset": "echo \"Now drawing from 'AC Power'\"",
    "caffeinate": "",
    "osascript": "",
    "sleep": 'echo "wait $1" >>"$LOG.waits"',
    "date": 'case "$1" in +%H) echo "$HOUR";; +%F) echo 2026-12-30;; *) echo now;; esac',
    "gh": 'echo "${FILES-src/engine/clean.py}"',
}


@pytest.fixture
def night(tmp_path):
    def script(path, body):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)

    for name, body in FAKES.items():
        script(tmp_path / "bin" / name, body)
    script(tmp_path / "tools" / "try_fix.sh", 'echo "try $1 $2" >>"$LOG"; exit "${TRY:-0}"')
    script(tmp_path / "tools" / "merge_deploy.sh", 'echo "deploy $1 $2 $3" >>"$LOG"; exit "${DEPLOY:-0}"')
    shutil.copy(RUNNER, tmp_path / "tools" / "trial_runner.sh")
    (tmp_path / ".env").write_text("QUIET_HOURS=9-2\n")
    asked = tmp_path / ".trials" / "requests"
    asked.mkdir(parents=True)

    def run(requests, hour="03", **env):
        for age, (name, text) in enumerate(requests.items()):
            (asked / name).write_text(text)
            os.utime(asked / name, (1000 + age, 1000 + age))
        log = tmp_path / "log"
        log.write_text("")
        env = {**os.environ, "RUNNER_BIN": str(tmp_path / "bin"), "LOG": str(log), "HOUR": hour, **env}
        subprocess.run(["bash", str(tmp_path / "tools" / "trial_runner.sh")], env=env, check=True, timeout=60)
        return log.read_text().splitlines(), sorted(p.name for p in asked.iterdir())

    run.home = tmp_path
    return run


def live(rows="t1"):
    return f"capex\nlive {SHA} {rows}\n"


def test_each_live_fix_is_tried_then_deployed_before_the_next(night):
    did, left = night({"1.trial": live(), "2.trial": live("t2")})
    assert did == ["try 1 capex", f"deploy 1 {SHA} t1", "try 2 capex", f"deploy 2 {SHA} t2"] and left == []


def test_kevins_own_trial_waits_for_morning_is_never_deployed_and_keeps_its_copy(night):
    requests = {"1.trial": "capex\n", "2.trial": live()}
    assert night(requests) == (["try 2 capex", f"deploy 2 {SHA} t1"], ["1.trial"])
    assert night({}, hour="07") == (["try 1 capex"], [])
    assert night({"3.trial": live()}, hour="08") == ([], ["3.trial"])


def test_a_trial_that_stops_is_not_deployed(night):
    assert night({"1.trial": live()}, TRY="1") == (["try 1 capex"], [])


def test_a_refused_deploy_lets_the_next_fix_go(night):
    did, _ = night({"1.trial": live(), "2.trial": live()}, DEPLOY="5")
    assert [d.split()[0] for d in did] == ["try", "deploy", "try", "deploy"]


def test_a_deploy_stopped_half_way_holds_every_later_live_fix(night):
    did, left = night({"1.trial": live(), "2.trial": live()}, DEPLOY="2")
    assert did == ["try 1 capex", f"deploy 1 {SHA} t1"] and left == ["2.trial"]
    assert night({}) == ([], ["2.trial"])


@pytest.mark.parametrize("files", ["tools/merge_deploy.sh", "src/engine/clean.py\nsrc/engine/trial.py", ""])
def test_a_change_to_what_judges_a_fix_is_only_tried_and_in_its_turn(night, files):
    assert night({"1.trial": live()}, FILES=files) == ([], ["1.trial"])
    assert night({}, hour="07", FILES=files) == (["try 1 capex"], [])


def test_no_trial_runs_in_the_quiet_hours(night):
    assert night({"1.trial": live()}, hour="12") == ([], ["1.trial"])
    assert night({"2.trial": "capex\n"}, hour="12") == ([], ["1.trial", "2.trial"])


def test_a_deploy_goes_by_day_too_and_at_once(night):
    did, left = night({"1.deploy": f"{SHA}\nt1\n", "2.trial": live(), "3.deploy": f"{SHA}\nt3\n"}, hour="12")
    assert did == [f"deploy 1 {SHA} t1", f"deploy 3 {SHA} t3"] and left == ["2.trial"]
    assert not (night.home / "log.waits").exists()  # no second look: a missed daily run starts only at night
    night({"4.deploy": f"{SHA}\nt4\n"})
    assert (night.home / "log.waits").read_text().split() == ["wait", "120"]


def test_a_deploy_waits_while_production_is_busy_by_day_as_at_night(night):
    asked = {"1.deploy": f"{SHA}\nt1\n"}
    assert night(asked, hour="12", RUNS='{"runId":"x"}') == ([], ["1.deploy"])
    assert night({}, hour="03", RUNS='{"runId":"x"}') == ([], ["1.deploy"])
    assert night({}, hour="12") == ([f"deploy 1 {SHA} t1"], [])


def test_a_malformed_live_line_is_never_run(night):
    assert night({"1.trial": "capex\nlive main t1\n"}, hour="07") == ([], ["1.trial"])
