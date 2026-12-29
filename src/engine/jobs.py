"""The engine's jobs. Each one is a single command: docker compose run --rm job <job>"""

import shutil
from datetime import UTC, datetime

import duckdb

from engine import (
    backup,
    catalog,
    clean,
    config,
    defects,
    features,
    map_versions,
    massive,
    models_repo,
    old_prices,
    pool,
    price_index,
    report,
    sec,
    seed,
)


def run(job, compact: bool = False) -> None:
    """Open the live warehouse, run the job, save the warehouse's map, close it cleanly, then refresh the copy.
    After a reload, compact first, so the space it freed goes back to the disk."""
    with config.connect() as con:
        try:  # each statement the job runs, so the map can show how each table was made
            con.execute("call enable_logging('QueryLog')")
        except duckdb.Error as e:
            print(f"map: the job's statements are not logged. {e}", flush=True)
        job(con)
        try:
            ran = [
                m
                for (m,) in con.execute(
                    "select message from duckdb_logs() where type = 'QueryLog' order by timestamp, context_id"
                ).fetchall()
            ]
            catalog.save(con, ran)
        except Exception as e:  # the map is for looking: the job's own work is done and must reach the copy
            print(f"map: not saved. {type(e).__name__}: {e}", flush=True)
        try:  # a dated version of the map when the pictures it draws changed, so the front end can show it as it was
            map_versions.keep(con)
        except Exception as e:  # for looking too, so it never fails the job
            print(f"map: no version kept. {type(e).__name__}: {e}", flush=True)
        con.execute("checkpoint")
    if compact:
        config.compact()
    config.publish_copy()


def refresh_copy() -> None:
    """Refresh the copy without changing anything. The first run creates the warehouse."""
    run(lambda con: None)


def status() -> None:
    """Where everything lives and what the warehouse holds."""
    live, copy_, raw = config.live_warehouse(), config.warehouse_copy(), config.data_dir() / "raw"
    print(f"environment     {config.environment()}")
    print(f"live warehouse  {live}")
    if live.exists():
        with config.connect(read_only=True) as con:
            tables = con.execute(
                "select schema_name || '.' || table_name, estimated_size from duckdb_tables() order by 1"
            ).fetchall()
            by_type = pool.counts(con) if any(name == "clean.pool" for name, _ in tables) else []
        for name, rows in tables:
            print(f"  {name}  about {rows:,} rows")
        if not tables:
            print("  no tables yet")
        if by_type:
            print(
                f"pool            {sum(i for _, i, _ in by_type):,} companies in, {sum(o for _, _, o in by_type):,} out"
            )
            for kind, in_, out in by_type:
                print(f"  {kind:<12}{in_:>7,} in {out:>7,} out")
    else:
        print("  not created yet. The first job creates it.")
    if copy_.exists():
        refreshed = datetime.fromtimestamp(copy_.stat().st_mtime, UTC)
        print(f"copy            {copy_}  refreshed {refreshed:%Y-%m-%d %H:%M} UTC")
    else:
        print(f"copy            {copy_}  not made yet")
    files = [p for p in raw.rglob("*") if p.is_file()] if raw.exists() else []
    print(f"raw files       {len(files)} files, {sum(p.stat().st_size for p in files) / 1e9:.1f} GB")
    print(f"free disk       {shutil.disk_usage(config.data_dir()).free / 1e9:.0f} GB")


def sec_allowed() -> None:
    """Only one environment talks to the SEC at a time, so together they stay under its limit of 10 requests a
    second. Production pulls on its schedule. Dev and staging pull only when asked, while production is not pulling."""
    if not config.is_prod() and config.setting("ALLOW_SEC") != "1":
        env = config.environment()
        raise RuntimeError(
            f"{env} does not pull from the SEC unless asked: production does. To pull here once, "
            f"while production is not pulling: make job ENV={env} JOB=<job> ALLOW_SEC=1"
        )


def sec_fetch_history() -> None:
    """Fetch the SEC's full history once and load it into the raw schema."""
    sec_allowed()
    folder = sec.pull_bulk()
    run(lambda con: sec.load_bulk(con, folder), compact=True)


def sec_reload_history() -> None:
    """Reload the raw SEC tables from the latest bulk pull on disk, without downloading again."""
    folder = sec.latest_bulk()
    run(lambda con: sec.load_bulk(con, folder), compact=True)


def sec_fetch_daily() -> None:
    """Fetch every company in the pool that filed a report since the last run from the SEC's API, and add what is new."""
    sec_allowed()
    run(sec.daily)


def sec_fetch_pages() -> None:
    """Fetch the pages of the reports that gave a net income figure with both signs, and keep their lines about net
    income. Each daily run fetches the new ones; this fetches all of them, the first time: about 3,000 pages."""
    sec_allowed()
    run(sec.pull_pages)


def sec_fetch_files() -> None:
    """Fetch the data file of each report whose figures the SEC's tables hold none of, and keep its figures. And of each
    report whose balance sheet there gives equity and no retained earnings, at a company that gives it by the standard
    name before and after, for its retained earnings under the company's own name. And of each report whose statements
    there give an EPS and no average share count, for its average share counts under the company's own names. Each
    daily run fetches the new ones; this fetches all of them, the first time: about 300 reports filed since 2012, 3,138
    for retained earnings and 7,730 for average share counts, eight at once."""
    sec_allowed()
    run(sec.pull_files)


def sec_load_old_pages() -> None:
    """Read each old report page on disk not read yet, and keep the core figures it prints. The pages of 10-Ks and
    10-Qs filed before each company's first report with figures in the SEC's tables were fetched once into their own
    folder. Nothing is fetched: run it again once more pages are there. About a tenth of a second a page, four at once."""
    run(sec.load_old_pages)


def sec_load_old_page_lines() -> None:
    """Read each old report page loaded already again, for the lines the reader learned since the first load alone,
    and add their rows. The rows kept already stay as they are. Run it once each time the reader learns more lines.
    Nothing is fetched. About as long as the first load."""
    run(sec.load_old_page_lines)


def sec_load_old_page_names() -> None:
    """Read each old report page loaded already that gave no retained earnings again, for the names of it the reader
    learned since alone, and add their rows. The rows kept already stay as they are. Run it once each time the reader
    learns more names. Nothing is fetched. A few minutes: only those pages are read."""
    run(sec.load_old_page_names)


def sec_load_old_page_units() -> None:
    """Read each old report page loaded already again, and replace the rows of each page whose figures the reader now
    reads in another unit. A replaced page's rows stay as they were in raw.sec_old_page_replaced. The other pages stay
    as they are. Run it once each time the reader reads units in more ways. Nothing is fetched. About as long as the
    first load."""
    run(sec.load_old_page_units)


def sec_load_old_page_text() -> None:
    """Read each old report page loaded already that gave no figure again, for statements set as plain text, and add
    the figures it gives. Every other page stays as it is. Run it once: the pages loaded since are read that way the
    first time. Nothing is fetched. A minute or two."""
    run(sec.load_old_page_text)


def clean_build() -> None:
    """Rebuild the clean layer from the raw SEC tables: each company's quarters, every version as it went public.
    Then the report views that show it."""

    def job(con):
        clean.build(con)
        report.build(con)

    run(job)


def features_build() -> None:
    """Rebuild the features layer from the clean one: ratios as they could be known at each moment.
    Then the report views that show it."""

    def job(con):
        features.build(con)
        report.build(con)

    run(job)


def models_build() -> None:
    """Build the models repo's own layers (alphastream-next-models, private) from this warehouse's. The daily run
    starts it once it succeeds. Without that repo there is nothing to build, and it says why."""
    reason = models_repo.why_not(config.models_dir())
    if reason:
        print(f"models: {reason}. Nothing to build", flush=True)
        return
    run(models_repo.find().build)


def defects_save() -> None:
    """Keep the rows of each ticket's problem not kept yet, as they are now. The merge and deploy runs it once the new
    code is in and before production's numbers are rebuilt with it, so each fix's before is kept as it was."""
    run(defects.save)


def defects_report() -> None:
    """Print each kept problem's before and after, for a comment on its ticket. Reads the copy."""
    with config.connect_copy() as con:
        for ticket in defects.PROBLEMS:
            text = defects.report(con, ticket)
            if text:
                print(f"<<<defect {ticket}>>>\n{text}<<<end>>>", flush=True)


def price_index_fetch() -> None:
    """Fetch the US consumer price index and add each month that is new or changed. The clean build after it, in the
    daily run, gives the newest quarters their twins at August 2012's prices. FRED is not the SEC, so every environment
    may."""
    path = price_index.pull()

    def job(con):
        price_index.load(con, path)

    run(job)


def massive_allowed() -> None:
    """The free plan allows 5 requests a minute for the one key every environment shares. Production fetches on its
    schedule. Dev and staging fetch only when asked, while production is not fetching."""
    if not config.is_prod() and config.setting("ALLOW_MASSIVE") != "1":
        env = config.environment()
        raise RuntimeError(
            f"{env} does not fetch from Massive unless asked: production does. To fetch here once, "
            f"while production is not fetching: make job ENV={env} JOB=<job> ALLOW_MASSIVE=1"
        )


def massive_fetch() -> None:
    """Fetch every US stock's daily bars from Massive for each session since the last run, as traded, with the
    splits and dividends of the last 60 days, and add what is new. The first run reaches about 2 years back."""
    massive_allowed()
    run(massive.daily)


def massive_fetch_history() -> None:
    """Fetch every split Massive lists since 2003, once: the old system's bars are put back as traded with them."""
    massive_allowed()
    run(massive.history)


def old_prices_load() -> None:
    """Load the newest export of the old system's prices, made on the Mac by tools/export_old_prices.py, into the raw
    tables, in place of the last one. The next clean build puts its bars back as traded."""
    run(old_prices.load, compact=True)


def compact() -> None:
    """Give the space freed inside the warehouse back to the disk. The history jobs do this on their own."""
    run(lambda con: None, compact=True)


def backup_raw() -> None:
    """Send the raw pulls to the off-site backup. Without RESTIC_REPOSITORY in .env it only says so."""
    if not config.is_prod():
        print(f"No backup: only production backs up, and this is {config.environment()}")
    elif not backup.backup():
        print("No backup set up: RESTIC_REPOSITORY is empty in .env")


def seed_env() -> None:
    """Fill dev or staging from production's copy: staging gets all of it, dev a sample of companies."""
    seed.seed()


def backup_init() -> None:
    """Create the off-site backup's repository, once, before the first backup."""
    backup.init()


JOBS = {
    "status": status,
    "refresh-copy": refresh_copy,
    "sec-fetch-history": sec_fetch_history,
    "sec-reload-history": sec_reload_history,
    "sec-fetch-daily": sec_fetch_daily,
    "sec-fetch-pages": sec_fetch_pages,
    "sec-fetch-files": sec_fetch_files,
    "sec-load-old-pages": sec_load_old_pages,
    "sec-load-old-page-lines": sec_load_old_page_lines,
    "sec-load-old-page-names": sec_load_old_page_names,
    "sec-load-old-page-units": sec_load_old_page_units,
    "sec-load-old-page-text": sec_load_old_page_text,
    "clean-build": clean_build,
    "features-build": features_build,
    "models-build": models_build,
    "defects-save": defects_save,
    "defects-report": defects_report,
    "price-index-fetch": price_index_fetch,
    "massive-fetch": massive_fetch,
    "massive-fetch-history": massive_fetch_history,
    "old-prices-load": old_prices_load,
    "backup": backup_raw,
    "backup-init": backup_init,
    "seed": seed_env,
    "compact": compact,
}


def what_each_does() -> dict[str, str]:
    """What python -m engine lists: each job and the first sentence of its docstring, in the order of JOBS."""
    said = {}
    for name, job in JOBS.items():
        words = " ".join((job.__doc__ or "").split())
        said[name] = words.split(". ")[0].removesuffix(".") + "."
    return said
