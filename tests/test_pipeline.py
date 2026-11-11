from engine import pipeline


def test_the_sec_fetch_runs_daily_at_13_amsterdam_one_step_at_a_time():
    schedule = pipeline.defs.resolve_schedule_def("daily_schedule")
    assert (schedule.cron_schedule, schedule.execution_timezone) == ("0 13 * * *", "Europe/Amsterdam")
    assert pipeline.defs.resolve_job_def("daily").executor_def.name == "in_process"
