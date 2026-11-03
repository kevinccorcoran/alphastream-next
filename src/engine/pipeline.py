"""The pipeline Dagster runs. Each asset is one layer of the warehouse, built by one engine job.
Dagster starts them on schedule and runs one step at a time in one process, because DuckDB allows one writer.
In Docker: the dagster-daemon service keeps the schedule, and the dagster-ui service shows runs at localhost:3000."""
import dagster as dg

from engine import jobs


@dg.asset(key=["raw", "sec"], group_name="raw", retry_policy=dg.RetryPolicy(max_retries=2, delay=600),
          description="The SEC's numbers and filings for every company that filed a report since the last run, "
                      "plus a dated copy of its ticker list.")
def raw_sec() -> None:
    jobs.sec_fetch_daily()


daily = dg.define_asset_job("daily", selection=dg.AssetSelection.all())

defs = dg.Definitions(
    assets=[raw_sec],
    jobs=[daily],
    # 13:00 Amsterdam: the SEC has posted the day before, and the old system's 04:00 to 12:00 window is over
    schedules=[dg.ScheduleDefinition(job=daily, cron_schedule="0 13 * * *", execution_timezone="Europe/Amsterdam",
                                     default_status=dg.DefaultScheduleStatus.RUNNING)],
    executor=dg.in_process_executor,
)
