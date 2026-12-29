"""The pipeline Dagster runs. Each asset is one layer of the warehouse, built by one engine job.
Dagster runs one step at a time in one process, because DuckDB allows one writer.
In Docker, the daemon keeps the schedule and the catch-up and runs the jobs; the webserver shows them at localhost:3000.

A run fetches every day it missed since the last one, so a single run after the machine was off fills every gap.
The catch-up makes sure that run starts once the machine is back, outside its quiet hours.

Only production pulls from the SEC, backs up and runs on its own. In dev and staging the schedule and the catch-up
start switched off, and the daily job rebuilds only clean and features, from what that environment already holds."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import dagster as dg

from engine import config, jobs

PROD = config.is_prod()
AMSTERDAM = ZoneInfo("Europe/Amsterdam")
# At night, while the Mac is not in use: the day before has ended in New York, so its bars can be fetched, and the
# SEC has posted its filings. A filing or a session not there yet comes with the next night's run.
RUN_AT = time(6, 30)
GRACE = timedelta(minutes=15)  # time for the schedule's own run to start before the catch-up steps in
UNDER_WAY = [
    dg.DagsterRunStatus.QUEUED,
    dg.DagsterRunStatus.NOT_STARTED,
    dg.DagsterRunStatus.STARTING,
    dg.DagsterRunStatus.STARTED,
    dg.DagsterRunStatus.SUCCESS,
]


@dg.asset(
    key=["raw", "sec"],
    group_name="raw",
    retry_policy=dg.RetryPolicy(max_retries=2, delay=600),
    description="The SEC's numbers and filings for every company in the pool that filed a report since the last "
    "run, plus a dated copy of its ticker list. New listings join the pool when they first report.",
)
def raw_sec() -> None:
    jobs.sec_fetch_daily()


@dg.asset(
    key=["clean", "fundamentals"],
    group_name="clean",
    deps=[raw_sec],
    description="One row per company, per quarter, per version: the numbers as they were public at each "
    "filing, with single quarters worked out from full years and year to date figures, and each figure in dollars "
    "again in August 2012 dollars beside it.",
)
def clean_fundamentals() -> None:
    jobs.clean_build()


@dg.asset(
    key=["features", "ratios"],
    group_name="features",
    deps=[clean_fundamentals],
    description="Margins, returns, debt and growth for each company, per quarter, per version, "
    "from only the numbers public at that moment. Then each company's place in the pool at each month's end, "
    "for each figure, from only the numbers public by then.",
)
def features_ratios() -> None:
    jobs.features_build()


@dg.asset(
    key=["raw", "price_index"],
    group_name="raw",
    retry_policy=dg.RetryPolicy(max_retries=2, delay=600),
    description="The US consumer price index each month: what the same basket of everyday goods costs. "
    "It makes old dollars and new ones the same size, beside each figure in the clean numbers.",
)
def raw_price_index() -> None:
    jobs.price_index_fetch()


@dg.asset(
    key=["raw", "massive"],
    group_name="raw",
    retry_policy=dg.RetryPolicy(max_retries=2, delay=600),
    description="Every US stock's open, high, low, close and volume for each session since the last run, as traded, "
    "from Massive, with the splits and dividends of the last 60 days. It runs first, so its files go off site with "
    "the day's backup. A fetch that is retried goes off site with the next day's.",
)
def raw_massive() -> None:
    jobs.massive_fetch()


@dg.asset(
    key=["backup", "raw"],
    group_name="backup",
    deps=[raw_sec],
    description="The raw pulls, sent off site as today's snapshot after the fetch. "
    "They are the one part of the data that cannot be fetched again.",
)
def backup_raw() -> None:
    jobs.backup_raw()


@dg.asset(
    key=["models", "build"],
    group_name="models",
    deps=[features_ratios],
    description="The models repo's own layers (alphastream-next-models, private), such as Kevin's metrics, built "
    "from this warehouse's once a daily run succeeds. Without that repo there is nothing to build.",
)
def models_build() -> None:
    jobs.models_build()


daily = dg.define_asset_job(
    "daily",
    selection=dg.AssetSelection.all() - dg.AssetSelection.groups("models")
    if PROD
    else dg.AssetSelection.groups("clean", "features"),
)
models = dg.define_asset_job("models", selection=dg.AssetSelection.groups("models"))


def last_run_time(now: datetime) -> datetime:
    """The latest 06:30 Amsterdam at or before now."""
    at = now.astimezone(AMSTERDAM).replace(hour=RUN_AT.hour, minute=RUN_AT.minute, second=0, microsecond=0)
    return at if at <= now else at - timedelta(days=1)


def quiet_hours() -> tuple[int, int] | None:
    """Hours, Amsterdam time, in which no run or trial may start: QUIET_HOURS in .env, for example 9-2 on the Mac,
    from 09:00 to 02:00, while Kevin uses it. They may pass midnight. Unset means none. A deploy does not wait for them."""
    value = config.setting("QUIET_HOURS")
    if not value:
        return None
    try:
        start, end = (int(hour) for hour in value.split("-"))
    except ValueError:
        raise ValueError(f"QUIET_HOURS must look like 4-12, not {value!r}") from None
    return start, end


def in_quiet_hours(now: datetime) -> bool:
    hours = quiet_hours()
    if hours is None:
        return False
    start, end, hour = *hours, now.astimezone(AMSTERDAM).hour
    return start <= hour < end if start <= end else hour >= start or hour < end


def ran_since(instance: dg.DagsterInstance, since: datetime) -> bool:
    """Whether a daily run has been queued, started or succeeded since that moment.
    Dagster drops the zone of created_after and compares it with its UTC times, so the moment goes in as UTC."""
    after = since.astimezone(UTC)
    return bool(
        instance.get_run_records(dg.RunsFilter(job_name=daily.name, statuses=UNDER_WAY, created_after=after), limit=1)
    )


def catch_up_skip(now: datetime, ran_since: bool) -> str | None:
    """Why the catch-up starts nothing now, or None when it should start the daily run."""
    if ran_since:
        return f"The daily run has run since {last_run_time(now):%Y-%m-%d %H:%M}."
    if now - last_run_time(now) < GRACE:
        return "The schedule is starting its own run."
    if in_quiet_hours(now):
        return f"Waiting for the quiet hours to end at {quiet_hours()[1]:02d}:00."
    return None


@dg.schedule(
    job=daily,
    cron_schedule=f"{RUN_AT.minute} {RUN_AT.hour} * * *",
    execution_timezone="Europe/Amsterdam",
    default_status=dg.DefaultScheduleStatus.RUNNING if PROD else dg.DefaultScheduleStatus.STOPPED,
)
def daily_schedule(context: dg.ScheduleEvaluationContext):
    # After the machine was off, Dagster plays the missed 06:30 the moment it wakes. Inside the quiet hours it waits
    if in_quiet_hours(datetime.now(AMSTERDAM)):
        return dg.SkipReason("Late inside the quiet hours. The catch-up starts it once they end.")
    return dg.RunRequest()


@dg.sensor(
    job=daily,
    minimum_interval_seconds=600,
    default_status=dg.DefaultSensorStatus.RUNNING if PROD else dg.DefaultSensorStatus.STOPPED,
    description="Every 10 minutes: when no daily run has started or succeeded since the last 06:30, "
    "because the machine was off or the run failed, start one outside the quiet hours.",
)
def catch_up(context: dg.SensorEvaluationContext):
    now = datetime.now(AMSTERDAM)
    since = last_run_time(now)
    skip = catch_up_skip(now, ran_since(context.instance, since))
    if skip:
        return dg.SkipReason(skip)
    return dg.RunRequest(run_key=f"catch-up {since:%Y-%m-%d}")  # once per missed 06:30


@dg.run_status_sensor(
    run_status=dg.DagsterRunStatus.SUCCESS,
    monitored_jobs=[daily],
    request_job=models,
    default_status=dg.DefaultSensorStatus.RUNNING if PROD else dg.DefaultSensorStatus.STOPPED,
    description="Once a daily run succeeds, start the models repo's build, as the old system's pipeline started its "
    "private dbt project after its own. A build that fails leaves the daily run's work as it is.",
)
def after_daily(context: dg.RunStatusSensorContext):
    return dg.RunRequest(run_key=f"after {context.dagster_run.run_id}")


defs = dg.Definitions(
    assets=[raw_sec, raw_price_index, raw_massive, clean_fundamentals, features_ratios, backup_raw, models_build],
    jobs=[daily, models],
    schedules=[daily_schedule],
    sensors=[catch_up, after_daily],
    executor=dg.in_process_executor,
)
