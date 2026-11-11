"""The pipeline Dagster runs. Each asset is one layer of the warehouse, built by one engine job.
Dagster runs one step at a time in one process, because DuckDB allows one writer.
In Docker, one dagster container keeps the schedule and the catch-up, runs the jobs and shows them at localhost:3000.

A run fetches every day it missed since the last one, so a single run after the Mac was off fills every gap.
The catch-up makes sure that run starts once the Mac is back, outside the old system's window."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import dagster as dg

from engine import jobs

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
RUN_AT = 13                      # the SEC has posted the day before, and the old system's window is over
OLD_WINDOW = (4, 12)             # the old system's heavy hours on this Mac. Nothing starts inside them
GRACE = timedelta(minutes=15)    # time for the schedule's own run to start before the catch-up steps in
UNDER_WAY = [dg.DagsterRunStatus.QUEUED, dg.DagsterRunStatus.NOT_STARTED, dg.DagsterRunStatus.STARTING,
             dg.DagsterRunStatus.STARTED, dg.DagsterRunStatus.SUCCESS]


@dg.asset(key=["raw", "sec"], group_name="raw", retry_policy=dg.RetryPolicy(max_retries=2, delay=600),
          description="The SEC's numbers and filings for every company that filed a report since the last run, "
                      "plus a dated copy of its ticker list.")
def raw_sec() -> None:
    jobs.sec_fetch_daily()


@dg.asset(key=["clean", "fundamentals"], group_name="clean", deps=[raw_sec],
          description="One row per company, per quarter, per version: the numbers as they were public at each "
                      "filing, with single quarters worked out from full years and year to date figures.")
def clean_fundamentals() -> None:
    jobs.clean_build()


@dg.asset(key=["features", "ratios"], group_name="features", deps=[clean_fundamentals],
          description="Margins, returns, debt and growth for each company, per quarter, per version, "
                      "from only the numbers public at that moment.")
def features_ratios() -> None:
    jobs.features_build()


@dg.asset(key=["backup", "raw"], group_name="backup", deps=[raw_sec],
          description="The raw pulls, sent off site as tonight's snapshot after the fetch. "
                      "They are the one part of the data that cannot be fetched again.")
def backup_raw() -> None:
    jobs.backup_raw()


daily = dg.define_asset_job("daily", selection=dg.AssetSelection.all())


def last_run_time(now: datetime) -> datetime:
    """The latest 13:00 Amsterdam at or before now."""
    at = now.astimezone(AMSTERDAM).replace(hour=RUN_AT, minute=0, second=0, microsecond=0)
    return at if at <= now else at - timedelta(days=1)


def in_old_window(now: datetime) -> bool:
    return OLD_WINDOW[0] <= now.astimezone(AMSTERDAM).hour < OLD_WINDOW[1]


def ran_since(instance: dg.DagsterInstance, since: datetime) -> bool:
    """Whether a daily run has been queued, started or succeeded since that moment.
    Dagster drops the zone of created_after and compares it with its UTC times, so the moment goes in as UTC."""
    after = since.astimezone(timezone.utc)
    return bool(instance.get_run_records(dg.RunsFilter(job_name=daily.name, statuses=UNDER_WAY, created_after=after),
                                         limit=1))


def catch_up_skip(now: datetime, ran_since: bool) -> str | None:
    """Why the catch-up starts nothing now, or None when it should start the daily run."""
    if ran_since:
        return f"The daily run has run since {last_run_time(now):%Y-%m-%d %H:%M}."
    if now - last_run_time(now) < GRACE:
        return "The schedule is starting its own run."
    if in_old_window(now):
        return "Waiting for the old system's window to end at 12:00."
    return None


@dg.schedule(job=daily, cron_schedule=f"0 {RUN_AT} * * *", execution_timezone="Europe/Amsterdam",
             default_status=dg.DefaultScheduleStatus.RUNNING)
def daily_schedule(context: dg.ScheduleEvaluationContext):
    # After the Mac was off, Dagster plays the missed 13:00 the moment it wakes. Inside the old window it waits
    if in_old_window(datetime.now(AMSTERDAM)):
        return dg.SkipReason("Late inside the old system's window. The catch-up starts it after 12:00.")
    return dg.RunRequest()


@dg.sensor(job=daily, minimum_interval_seconds=600, default_status=dg.DefaultSensorStatus.RUNNING,
           description="Every 10 minutes: when no daily run has started or succeeded since the last 13:00, "
                       "because the Mac was off or the run failed, start one outside the old system's window.")
def catch_up(context: dg.SensorEvaluationContext):
    now = datetime.now(AMSTERDAM)
    since = last_run_time(now)
    skip = catch_up_skip(now, ran_since(context.instance, since))
    if skip:
        return dg.SkipReason(skip)
    return dg.RunRequest(run_key=f"catch-up {since:%Y-%m-%d}")   # once per missed 13:00


defs = dg.Definitions(
    assets=[raw_sec, clean_fundamentals, features_ratios, backup_raw],
    jobs=[daily],
    schedules=[daily_schedule],
    sensors=[catch_up],
    executor=dg.in_process_executor,
)
