# Running it

How to start alphastream-next, run its jobs and move it to a server. It runs in Docker with DuckDB,
on Kevin's Mac today and on a Linux server later. The rules for building it are in `CLAUDE.md`,
and how to work on it is in `CONTRIBUTING.md`.

The system picture is in the front end, the dash app for both systems: its Map tab, System view, at
http://localhost:8050/next/map. The front end draws it from `tools/system_architecture.d2` each time.

## Start
Install git, Docker and uv (https://docs.astral.sh/uv/). Then:

    make setup                                  # .venv from the lock, .env from the example, git hooks
    make check                                  # lint, format, tests and Dagster's definitions, as CI does
    make build

`make` alone lists everything else. `uv.lock` holds every package's exact version, for the Mac, CI and the
image alike. Change packages only with `uv add` or `uv lock`, and commit the lock.

## Run
    docker compose up -d                        # Dagster: runs the pipeline daily, shows runs at http://localhost:3000
                                                # and the status page at http://localhost:8060
    docker compose run --rm job status       # one job by hand

The SEC history loads once with `sec-fetch-history`. After that `sec-fetch-daily` adds each day's new filings. `sec-fetch-pages` reads, once, the report pages that show the right sign of a net income figure filed with both; each daily run reads the new ones. `sec-fetch-files` reads, once, the data file of each report filed since 2012 whose figures the SEC's tables hold none of, of each report whose balance sheet there gives no retained earnings, for that line under the company's own name, and of each report whose statements there give an EPS and no average share count, for its average share counts under the company's own names; each daily run reads the new ones. `sec-load-old-pages` reads the old report pages kept in `data/old_pages`, the 10-Ks and 10-Qs filed before each company's first report with figures in the SEC's tables; run it again when more pages are there. When the reader learns more lines, `sec-load-old-page-lines` reads each page read already again for those alone. When it learns more names of a core figure, `sec-load-old-page-names` reads each page that gave none of it again for those names alone. When it reads units in more ways, `sec-load-old-page-units` reads each page again and replaces each page whose figures it now reads in another unit, keeping the page's rows as they were. They fetch nothing.
Every job runs this way. Each one that writes ends by refreshing the copy at `data/warehouse.duckdb`.
DBeaver opens that copy. Reconnect it to see the latest run.
After a change is merged, deploy it from main with `make deploy`. Jobs run whatever was built last.

## Containers
Five containers run alphastream-next. The system picture marks each with a whale.

| Container | What it is | Address | Started from |
|---|---|---|---|
| `alphastream-data-job-scheduler-1` | The scheduler and the jobs. The data keeps arriving as long as this one runs. | none | this repo |
| `alphastream-data-job-run-history-1` | The run history, Dagster's own page. | http://localhost:3000 | this repo |
| `alphastream-data-job-status-page-1` | The status page. | http://localhost:8060 | this repo |
| `alphastream-dashboard` | The front end, the dashboard for both systems. | http://localhost:8050 | the dash repo |
| `alphastream-test-report` | The test report. | http://127.0.0.1:49548 | the alphastream-allure repo |

`docker compose up -d` starts the first three. A job run by hand or by a fix starts one more for a few minutes. Its name starts with `alphastream-data-job-job-run-`.
The live warehouse and Dagster's run log are not containers. They are files Docker keeps in the volumes `engine_warehouse` and `engine_dagster`.

Two things run on the Mac itself, outside Docker, and only when a button in the front end asks. The picture leaves both out.
- A fix's trial, and its merge and deploy: launchd starts `tools/trial_runner.sh` (see `tools/README.md`).
- A run of the requirement tests: alphastream-allure's own launchd job.

## Jobs
Each job is one command: `make job JOB=<job>`, or `docker compose run --rm job <job>`. `make job` alone lists them.
The daily run, at 06:30, runs the six marked daily.

| Job | What it does |
|---|---|
| status | Says where everything lives and what the warehouse holds. |
| refresh-copy | Refreshes the copy without changing anything. The first run creates the warehouse. |
| sec-fetch-history | Fetches the SEC's full history once and loads it into the raw tables. |
| sec-reload-history | Loads the raw SEC tables again from the history on disk, without fetching. |
| sec-fetch-daily | Daily. Fetches each company in the pool that filed since the last run, with the new printed pages and data files, and adds what is new. |
| price-index-fetch | Daily. Fetches the US consumer price index and adds each month that is new or changed. |
| massive-fetch | Daily. Fetches every US stock's bars from Massive for each session since the last run, with the splits and dividends, and adds what is new. The first run reaches about 2 years back. |
| massive-fetch-history | Once. Fetches every split Massive lists since 2003: the old system's bars are put back as traded with them. |
| old-prices-load | Once. Loads the newest export of the old system's prices, made on the Mac with `uv run python tools/export_old_prices.py`. The next clean build puts its bars back as traded. |
| sec-fetch-pages | Fetches every printed page that settles a net income figure's sign, the first time. The daily fetch adds the new ones. |
| sec-fetch-files | Fetches the data file of every report filed since 2012 whose figures the SEC's tables hold none of, of every report whose balance sheet there gives equity and no retained earnings, for that line under the company's own name, and of every report whose statements there give an EPS and no average share count, for its average share counts under the company's own names, the first time. The daily fetch adds the new ones. |
| sec-load-old-pages | Reads each old report page kept on disk and not read yet, and keeps the figures it prints. Fetches nothing. |
| sec-load-old-page-lines | Reads each old report page read already again, for the lines the reader learned since, and adds their rows. Once each time the reader learns more lines. Fetches nothing. |
| sec-load-old-page-names | Reads each old report page read already that gave no retained earnings again, for the names of it the reader learned since, and adds their rows. Once each time the reader learns more names. Fetches nothing. |
| sec-load-old-page-units | Reads each old report page read already again, and replaces the rows of each page whose figures the reader now reads in another unit, keeping them as they were in raw.sec_old_page_replaced. Once each time the reader reads units in more ways. Fetches nothing. |
| sec-load-old-page-text | Reads each old report page read already that gave no figure again, for statements set as plain text, and adds the figures it gives. Once. Fetches nothing. |
| clean-build | Daily. Builds the clean layer and the report views again from the raw tables. |
| features-build | Daily. Builds the features layer again from the clean one. |
| backup | Daily, in production only. Sends the raw files and the map's versions off site. |
| backup-init | Creates the off-site backup's repository, once. |
| defects-save | Keeps the rows of each ticket's data problem not kept yet. Merge and deploy runs it. |
| defects-report | Prints each kept data problem's before and after, for a comment on its ticket. |
| seed | Fills dev or staging from production's copy. |
| compact | Gives the space freed inside the warehouse back to the disk. |

## Environments
Production is the default and the only one that pulls from the SEC and Massive on its own, runs on a schedule and
backs up.
Two more can run beside it, each with its own warehouse, data folder, run log and ports:

| | Dagster | Status page | Holds |
|---|---|---|---|
| prod | http://localhost:3000 | http://localhost:8060 | everything, filled each day |
| staging | http://localhost:3001 | http://localhost:8061 | a full copy of production, to try a risky change first |
| dev | http://localhost:3002 | http://localhost:8062 | the companies in `TICKERS_SUB` (`src/engine/targets.py`), with their full history |

    make env-init ENV=dev     # once per environment
    make seed ENV=dev         # fill it from production's copy
    make deploy ENV=dev       # build this folder's code and start it
    make job ENV=dev JOB=status
    make env-drop ENV=staging # remove it when done

Each merge and deploy updates dev too: built from the same main and refilled from production's copy.

![Environments](../tools/environments.png)

## Status page
http://localhost:8060 shows what the warehouse holds and how fresh it is: every layer and table, the newest
arrival in each, the raw pulls and the free disk. It reads only the copy, so it never holds up a job.
Reload the page after a run. Without Docker: `uv run python -m status_page`.

## Server
The same `compose.yaml` runs on any Linux machine with Docker. Neither page has a login, so reach a server's
through an SSH tunnel or Tailscale, never an open port.

1. Publish a version: raise `version` in `pyproject.toml`, merge, then `git tag v0.2.0 && git push origin v0.2.0`.
   GitHub builds the image, checks it and keeps it private at `ghcr.io/kevinccorcoran/alphastream-next`.
2. Once on the server:
   - Docker with its compose plugin, and SSH as the only way in.
   - A folder with `compose.yaml` and a `.env` made from `.env.example`, readable only by its owner (`chmod 600 .env`).
     Set `ENGINE_IMAGE` to the version, plus `DATA_DIR`, `SEC_USER_AGENT`, `MASSIVE_API_KEY` and the backup settings.
     Leave `QUIET_HOURS`, `ENGINE_CPUS` and `ENGINE_MEM_LIMIT` empty unless the machine is shared.
   - The data folder owned by uid 1000, the user inside the image: `sudo install -d -o 1000 -g 1000 <DATA_DIR>`.
   - The two volumes: `docker volume create engine_warehouse && docker volume create engine_dagster`.
   - `docker login ghcr.io` with a classic token that has only `read:packages`.
3. Move, with never two schedulers at once: stop the Mac's daemon (`docker compose stop scheduler`), copy the data
   folder over (`rsync -a data/ <server>:<DATA_DIR>/`), then on the server pull the image, seed the live warehouse
   from the copy and start:

       docker compose pull
       docker compose run --rm --entrypoint cp job /data/warehouse.duckdb /warehouse/warehouse.duckdb
       docker compose up -d

   The first run fetches every day the move missed. Only a missed day's ticker list is lost.
4. Upgrade or roll back: set `ENGINE_IMAGE` to another version, then `docker compose pull && docker compose up -d`.

