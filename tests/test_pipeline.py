"""The daily run at 06:30, its catch up after a missed day, and the quiet hours."""

from datetime import datetime, timedelta
from uuid import uuid4

import dagster as dg
import pytest

from engine import pipeline
from engine.pipeline import AMSTERDAM, catch_up_skip, last_run_time


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=AMSTERDAM)


def test_the_sec_fetch_runs_daily_at_06_30_amsterdam_one_step_at_a_time():
    schedule = pipeline.defs.resolve_schedule_def("daily_schedule")
    assert (schedule.cron_schedule, schedule.execution_timezone) == ("30 6 * * *", "Europe/Amsterdam")
    assert pipeline.defs.resolve_job_def("daily").executor_def.name == "in_process"
    assert pipeline.defs.resolve_sensor_def("catch_up").minimum_interval_seconds == 600


def test_the_last_run_time_is_the_latest_06_30_amsterdam():
    assert last_run_time(at(5, 7)) == at(5, 6, 30)
    assert last_run_time(at(5, 6, 29)) == at(4, 6, 30)
    # Across the clock change the run time stays 06:30 on the wall
    assert last_run_time(datetime(2026, 3, 29, 10, tzinfo=AMSTERDAM)) == datetime(2026, 3, 29, 6, 30, tzinfo=AMSTERDAM)


def test_after_three_days_off_the_catch_up_waits_for_the_quiet_hours_then_starts(monkeypatch):
    monkeypatch.setenv("QUIET_HOURS", "9-2")
    # Off from the 2nd to the 5th, back at 10:00: 06:30 on the 5th has no run. It waits for the night
    assert catch_up_skip(at(5, 10), ran_since=False) == "Waiting for the quiet hours to end at 02:00."
    assert catch_up_skip(at(5, 23, 30), ran_since=False) == "Waiting for the quiet hours to end at 02:00."
    assert catch_up_skip(at(6, 2, 10), ran_since=False) is None
    # Back at 08:00 instead, still at night: it starts at once
    assert catch_up_skip(at(5, 8), ran_since=False) is None


def test_quiet_hours_may_pass_midnight_or_not(monkeypatch):
    monkeypatch.setenv("QUIET_HOURS", "9-2")
    assert [pipeline.in_quiet_hours(at(5, h)) for h in (1, 2, 8, 9, 23)] == [True, False, False, True, True]
    monkeypatch.setenv("QUIET_HOURS", "4-12")
    assert [pipeline.in_quiet_hours(at(5, h)) for h in (3, 4, 11, 12)] == [False, True, True, False]


def test_the_catch_up_leaves_a_day_alone_once_its_run_is_under_way():
    assert catch_up_skip(at(5, 6, 35), ran_since=False) == "The schedule is starting its own run."
    assert catch_up_skip(at(5, 8), ran_since=True).startswith("The daily run has run since 2026-11-05 06:30")


def test_the_catch_up_sees_the_run_that_started_since_the_last_06_30_amsterdam():
    # Dagster drops the zone of created_after and compares it with UTC times. Given Amsterdam time, it missed
    # the 13:00 run, so every day the catch-up started a second one (seen 6, 8 and 10 November 2026)
    instance = dg.DagsterInstance.ephemeral()
    since = datetime.now(AMSTERDAM) - timedelta(minutes=1)
    assert not pipeline.ran_since(instance, since)
    instance.add_run(dg.DagsterRun(job_name="daily", run_id=str(uuid4()), status=dg.DagsterRunStatus.STARTED))
    assert pipeline.ran_since(instance, since)


def test_the_raw_pulls_are_backed_up_right_after_each_fetch():
    steps = [n.name for n in pipeline.defs.resolve_job_def("daily").nodes_in_topological_order]
    assert steps.index("backup__raw") == steps.index("raw__sec") + 1
    assert pipeline.backup_raw.dependency_keys == {dg.AssetKey(["raw", "sec"])}
    # the bars have no tie to the backup, so a failed fetch never holds up the SEC's. Their name puts them first, so
    # their files go off site the same day, unless the fetch is retried
    assert steps.index("raw__massive") < steps.index("backup__raw")


def test_without_quiet_hours_the_catch_up_starts_at_once(monkeypatch):
    monkeypatch.delenv("QUIET_HOURS", raising=False)
    assert pipeline.quiet_hours() is None
    assert catch_up_skip(at(5, 8), ran_since=False) is None


def test_quiet_hours_that_do_not_parse_fail_loudly(monkeypatch):
    monkeypatch.setenv("QUIET_HOURS", "mornings")
    with pytest.raises(ValueError, match="4-12"):
        pipeline.quiet_hours()
