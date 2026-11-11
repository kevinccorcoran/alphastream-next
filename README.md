# alphastream-next

![System architecture](tools/system_architecture.png)

A model built on company fundamentals and trading volume. It runs in Docker on this Mac, with DuckDB.
The rules for building it are in `CLAUDE.md`.

## Start
Install uv (https://docs.astral.sh/uv/) and Docker. Then:

    uv sync                                     # .venv with the locked Python and packages
    cp .env.example .env
    uv run pytest -q
    docker compose build

uv.lock holds every package's exact version, for this Mac, CI and the image alike.
Change packages only with `uv add` or `uv lock`, and commit the lock.

## Run
    docker compose up -d                        # Dagster: runs the pipeline daily, shows runs at http://localhost:3000
                                                # and the dashboard at http://localhost:8060
    docker compose run --rm engine status       # one job by hand

The SEC history loads once with `sec-fetch-history`. After that `sec-fetch-daily` adds each day's new filings.
Every job runs this way. Each one that writes ends by refreshing the copy at `data/warehouse.duckdb`.
DBeaver opens that copy. Reconnect it to see the latest run.
After changing the code, run `docker compose up -d --build`. Jobs run whatever was built last.

## Dashboard
http://localhost:8060 shows what the warehouse holds and how fresh it is: every layer and table, the newest
arrival in each, the raw pulls and the free disk. It reads only the copy, so it never holds up a job.
Reload the page after a run. Without Docker: `uv run python -m app`.
