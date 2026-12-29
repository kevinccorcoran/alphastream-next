"""The SEC's free data: every company's reported numbers and its filing record.

The history comes once from the SEC's nightly bulk files (sec-fetch-history). After that each daily run
(sec-fetch-daily) reads the SEC's list of each day's filings, fetches every company in the pool that filed a
report from its API, and adds what is new. Every pull stays on disk whole, exactly as received (a name ending in
.gz is only compressed). The raw schema holds the same data as tables, for this environment's companies only:
the pool in production and staging (src/engine/pool.py), dev's own list in dev. The SEC asks every program to
name itself with a contact email (SEC_USER_AGENT in .env) and to stay under 10 requests a second.

With a pool, raw also holds each co-filer: a company outside the pool on a report a member filed, such as Florida
Power & Light on NextEra's. Since July 2026 the SEC often puts such a report's figures under a co-filer alone. So raw
keeps the co-filer's record and those reports' filings and figures, and nothing else of it. The clean layer reads them
under the member (src/engine/clean.py).

A net income figure one report gives with the other sign of another's, at about the same size, has both reports'
pages fetched too (sec-fetch-pages the first time, then each daily run), since only the printed page shows which sign
is right (src/engine/pages.py). Each page stays whole on disk, and its lines about net income go to
raw.sec_page_lines.

A report whose figures the SEC's tables hold none of, though it came with a data file of its own, has that file fetched
(sec-fetch-files the first time, then each daily run), and its figures go to raw.sec_file_facts (src/engine/data_files.py).
Only for a report filed since 2012, and when no other report the tables hold figures of gives its date. Each file stays
whole on disk. A report the tables hold whose balance sheet there gives equity and no retained earnings, at a company
that gives it by the standard name before and after, has its file fetched too, whatever its year. Only its retained
earnings under a name of the company's own are kept, as Microsoft's from December 2010 to June 2012. So does a report
whose statements there give an EPS and no weighted average share count on the same basis, for its longest period
ending on its date: only its average share counts under names of the company's own are kept, as Hudson Pacific's in
2013. Several files are fetched at once (FETCHERS), and every request still waits its turn (SPACING).

Before each company's first report with figures in the SEC's tables, its 10-Ks and 10-Qs print their figures only on
the page people read. Those pages, fetched once, sit in their own folder (config.old_pages_dir), and sec-load-old-pages
reads each one once: the figures it prints go to raw.sec_old_page_figures (src/engine/old_pages.py). Once the reader
learns more lines, sec-load-old-page-lines reads each page again for those alone. Once it reads units in more ways,
sec-load-old-page-units reads each page again, and replaces the pages it now reads in another unit. And
sec-load-old-page-text reads the pages that gave no figure again, for statements set as plain text."""

import gzip
import hashlib
import json
import multiprocessing
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path

import duckdb
import pyarrow as pa

from engine import config, data_files, old_pages, pages, pool, targets

BULK = {
    "companyfacts": "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip",
    "submissions": "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip",
}
DAILY_INDEX = "https://www.sec.gov/Archives/edgar/daily-index/{year}/QTR{quarter}/"
COMPANY_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
TICKERS = "https://www.sec.gov/files/company_tickers_exchange.json"
PAGE = "https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{document}"  # a report's page, as people read it
FOLDER = "https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/"  # a filing's folder: index.json lists its files
TURNED = (
    pages.TURNED
)  # a period given with both signs this close in size: the page of every report that gave it is read
# Filings that carry financial statements. A company that files one has new numbers to fetch
REPORTS = {
    "10-K",
    "10-Q",
    "10-K/A",
    "10-Q/A",
    "10-KT",
    "10-QT",
    "10-KT/A",
    "10-QT/A",
    "20-F",
    "20-F/A",
    "40-F",
    "40-F/A",
}
MIN_FREE_GB = 20
MIN_FREE_GB_DAILY = 5
BATCH = 500_000
SPACING = 0.12  # seconds between requests, to stay under the SEC's 10 a second
BUSY = (429, 500, 502, 503, 504)  # a server too busy or failing for now: asked again after a wait
_last_request = 0.0
_turn = threading.Lock()  # requests from several threads take their turns, so the spacing holds across them

FACTS = pa.schema(
    [
        ("cik", pa.int32()),
        ("taxonomy", pa.string()),
        ("tag", pa.string()),
        ("unit", pa.string()),
        ("period_start", pa.string()),
        ("period_end", pa.string()),
        ("val", pa.float64()),
        ("accn", pa.string()),
        ("fy", pa.int32()),
        ("fp", pa.string()),
        ("form", pa.string()),
        ("filed", pa.string()),
        ("frame", pa.string()),
    ]
)
TAGS = pa.schema(
    [("taxonomy", pa.string()), ("tag", pa.string()), ("label", pa.string()), ("description", pa.string())]
)
COMPANIES = pa.schema(
    [
        ("cik", pa.int32()),
        ("name", pa.string()),
        ("tickers", pa.list_(pa.string())),
        ("exchanges", pa.list_(pa.string())),
        ("sic", pa.string()),
        ("sic_description", pa.string()),
        ("category", pa.string()),
        ("fiscal_year_end", pa.string()),
        ("state_of_incorporation", pa.string()),
        ("entity_type", pa.string()),
        ("header", pa.string()),
    ]
)
# Field in the SEC's filing lists, and its column in raw.sec_filings
FILING_FIELDS = {
    "accessionNumber": ("accession_number", pa.string()),
    "filingDate": ("filing_date", pa.string()),
    "reportDate": ("report_date", pa.string()),
    "acceptanceDateTime": ("acceptance_datetime", pa.string()),
    "act": ("act", pa.string()),
    "form": ("form", pa.string()),
    "fileNumber": ("file_number", pa.string()),
    "filmNumber": ("film_number", pa.string()),
    "items": ("items", pa.string()),
    "size": ("size", pa.int64()),
    "isXBRL": ("is_xbrl", pa.int8()),
    "isInlineXBRL": ("is_inline_xbrl", pa.int8()),
    "primaryDocument": ("primary_document", pa.string()),
    "primaryDocDescription": ("primary_doc_description", pa.string()),
}
FILINGS = pa.schema([("cik", pa.int32())] + list(FILING_FIELDS.values()))
PAGE_ROWS = pa.schema(
    [
        ("cik", pa.int32()),
        ("accession_number", pa.string()),
        ("document", pa.string()),
        ("line", pa.int32()),
        ("kind", pa.string()),
        ("text", pa.string()),
        ("tag", pa.string()),
        ("period_start", pa.string()),
        ("period_end", pa.string()),
        ("segment", pa.bool_()),
        ("sign", pa.string()),
        ("scale", pa.int32()),
        ("before", pa.string()),
        ("after", pa.string()),
        ("row", pa.string()),
    ]
)
TICKER_ROWS = pa.schema(
    [("cik", pa.int32()), ("name", pa.string()), ("ticker", pa.string()), ("exchange", pa.string())]
)
FILE_ROWS = pa.schema(
    [
        ("cik", pa.int32()),
        ("accession_number", pa.string()),
        ("document", pa.string()),
        ("taxonomy", pa.string()),
        ("tag", pa.string()),
        ("unit", pa.string()),
        ("period_start", pa.string()),
        ("period_end", pa.string()),
        ("val", pa.float64()),
        ("decimals", pa.string()),
        ("fy", pa.int32()),
        ("fp", pa.string()),
        ("form", pa.string()),
        ("filed", pa.string()),
    ]
)
OLD_PAGE_ROWS = pa.schema(
    [
        ("cik", pa.int32()),
        ("accession_number", pa.string()),
        ("document", pa.string()),
        ("figure", pa.string()),
        ("val", pa.float64()),
        ("period_end", pa.date32()),
        ("days", pa.int32()),
        ("unit", pa.float64()),
        ("decimals", pa.int32()),
        ("label", pa.string()),
        ("statement", pa.string()),
        ("how", pa.string()),
        ("fetched_at", pa.timestamp("us", tz="UTC")),
    ]
)

TABLES = {
    "sec_facts": """cik integer, taxonomy varchar, tag varchar, unit varchar, period_start date, period_end date,
                    val double, accn varchar, fy integer, fp varchar, form varchar, filed date, frame varchar,
                    fetched_at timestamptz""",
    "sec_tags": "taxonomy varchar, tag varchar, label varchar, description varchar",
    "sec_companies": """cik integer, name varchar, tickers varchar[], exchanges varchar[], sic varchar,
                        sic_description varchar, category varchar, fiscal_year_end varchar,
                        state_of_incorporation varchar, entity_type varchar, header json, fetched_at timestamptz""",
    "sec_filings": """cik integer, accession_number varchar, filing_date date, report_date date,
                      acceptance_datetime varchar, act varchar, form varchar, file_number varchar,
                      film_number varchar, items varchar, size bigint, is_xbrl boolean, is_inline_xbrl boolean,
                      primary_document varchar, primary_doc_description varchar, fetched_at timestamptz""",
    "sec_tickers": "cik integer, name varchar, ticker varchar, exchange varchar, fetched_at timestamptz",
    "sec_daily": "day date, companies integer, fetched_at timestamptz",
    # line 0 says the page was read, and gives no words: a page with none about net income is not fetched again
    "sec_page_lines": """cik integer, accession_number varchar, document varchar, line integer, kind varchar,
                         text varchar, tag varchar, period_start date, period_end date, segment boolean,
                         sign varchar, scale integer, before varchar, after varchar, row varchar,
                         fetched_at timestamptz""",
    # a row with no tag says the report was read: document names its data file, or is empty when there was none, and
    # taxonomy is data_files.AVERAGE_SHARES for a read for the average share counts alone, else empty
    "sec_file_facts": """cik integer, accession_number varchar, document varchar, taxonomy varchar, tag varchar,
                         unit varchar, period_start date, period_end date, val double, decimals varchar, fy integer,
                         fp varchar, form varchar, filed date, fetched_at timestamptz""",
    # a row with no figure says the page was read, and names its main document. days: 0 for a balance sheet date
    "sec_old_page_figures": """cik integer, accession_number varchar, document varchar, figure varchar, val double,
                               period_end date, days integer, unit double, decimals integer, label varchar,
                               statement varchar, how varchar, fetched_at timestamptz""",
    # each page's rows of raw.sec_old_page_figures as they were before a page read again replaced them, and when
    "sec_old_page_replaced": """cik integer, accession_number varchar, document varchar, figure varchar, val double,
                                period_end date, days integer, unit double, decimals integer, label varchar,
                                statement varchar, how varchar, fetched_at timestamptz, replaced_at timestamptz""",
}
SELECT = {  # from a batch of rows to each table's columns
    "sec_facts": """select cik, taxonomy, tag, unit, period_start::date, period_end::date, val, accn, fy, fp, form,
                    filed::date, frame, $fetched_at from batch""",
    "sec_tags": "select * from batch",
    "sec_companies": """select cik, name, tickers, exchanges, sic, sic_description, category, fiscal_year_end,
                        state_of_incorporation, entity_type, header::json, $fetched_at from batch""",
    "sec_filings": """select cik, accession_number, filing_date::date, nullif(report_date, '')::date,
                      acceptance_datetime, act, form, file_number, film_number, items, size, is_xbrl::boolean,
                      is_inline_xbrl::boolean, primary_document, primary_doc_description, $fetched_at from batch""",
}


def user_agent() -> str:
    agent = config.setting("SEC_USER_AGENT")
    if not agent:
        raise RuntimeError("Set SEC_USER_AGENT in .env to a name and a contact email. The SEC requires it.")
    return agent


def download(url: str, dest: Path, notes: Path = None, opener=None) -> dict:
    """Save one file exactly as received, with a note of where and when it came from. Never overwrites.
    The note goes beside the file, or onto a day's list of notes. Busy or failing servers get three retries.
    opener: how to make the request, for a source other than the SEC. The SEC's own spaces its requests and names
    the program as the SEC asks."""
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(4):
        digest, received = hashlib.sha256(), 0
        try:
            with (
                (opener or _open)(url) as response,
                gzip.open(part, "wb") if dest.suffix == ".gz" else open(part, "wb") as out,
            ):
                while chunk := response.read(1 << 20):
                    digest.update(chunk)
                    received += len(chunk)
                    out.write(chunk)
                last_modified = response.headers.get("Last-Modified")
            break
        except urllib.error.HTTPError as e:
            if e.code not in BUSY or attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))
    part.rename(dest)
    note = {
        "url": url,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bytes": received,
        "sha256": digest.hexdigest(),
        "last_modified": last_modified,
    }
    if notes:
        with open(notes, "a") as f:
            f.write(json.dumps({"file": str(dest.relative_to(notes.parent)), **note}) + "\n")
    else:
        dest.with_name(dest.name + ".json").write_text(json.dumps(note, indent=2) + "\n")
    return note


def _open(url: str):
    """One request, spaced to stay under the SEC's limit, from any thread: each starts SPACING after the one before."""
    global _last_request
    with _turn:
        time.sleep(max(0.0, _last_request + SPACING - time.monotonic()))
        _last_request = time.monotonic()
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": user_agent()}), timeout=60)


def _check_disk(path: Path, need_gb: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(path).free / 1e9
    if free_gb < need_gb:
        raise RuntimeError(f"Only {free_gb:.0f} GB free. This pull needs {need_gb} GB.")


# ---- History, once: the nightly bulk files ----


def pull_bulk() -> Path:
    """Download both bulk files into a new folder for this pull, after checking the disk has room.
    Then today's ticker list, which the pool is decided with."""
    root = config.raw_dir("sec") / "bulk"
    _check_disk(root, MIN_FREE_GB)
    folder = root / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    for name, url in BULK.items():
        print(f"downloading {url}", flush=True)
        download(url, folder / f"{name}.zip")
    pull_tickers()
    return folder


def latest_bulk() -> Path:
    pulls = [
        p
        for p in sorted((config.raw_dir("sec") / "bulk").glob("*"))
        if all((p / f"{name}.zip.json").exists() for name in BULK)
    ]
    if not pulls:
        raise RuntimeError("No complete SEC bulk pull yet. Run: docker compose run --rm job sec-fetch-history")
    return pulls[-1]


def load_bulk(con: duckdb.DuckDBPyConnection, folder: Path) -> None:
    """Rebuild the raw SEC tables from one bulk pull, for this environment's companies only.
    In production and staging that is the pool, decided first from every company's record and today's
    ticker list, then the numbers of the companies in it and of their co-filers' reports with them.
    Dev keeps its own list."""
    con.execute("create schema if not exists raw")
    facts, submissions = folder / "companyfacts.zip", folder / "submissions.zip"
    if targets.tickers() == targets.POOL:
        with zipfile.ZipFile(facts) as z:
            with_numbers = {int(Path(member).stem[3:]) for member in z.namelist()}
        load_submissions(con, submissions, _fetched_at(submissions), with_numbers)
        only, co = _decide_pool(con, latest_tickers())
        load_companyfacts(con, facts, _fetched_at(facts), only, co)
    else:
        only = _targets(con)
        load_companyfacts(con, facts, _fetched_at(facts), only)
        ciks = {cik for (cik,) in con.execute("select distinct cik from raw.sec_facts").fetchall()}
        load_submissions(con, submissions, _fetched_at(submissions), ciks)
    for table in ("sec_companies", "sec_filings", "sec_facts", "sec_tags"):
        print(f"raw.{table}  {con.execute(f'select count(*) from raw.{table}').fetchone()[0]:,} rows", flush=True)


def _decide_pool(con: duckdb.DuckDBPyConnection, tickers: Path) -> tuple[set[int], dict[int, set[str]]]:
    """Decide every company loaded so far, keep the record of each that is in and of each co-filer, and drop the
    rest. A co-filer keeps only the reports it filed together with a member. Returns the members, and each co-filer
    with those reports' accession numbers."""
    _today_tickers(con, tickers)
    members = pool.save(con, pool.decide(con, "raw.sec_companies", "raw.sec_filings", "today_tickers"), replace=True)
    con.execute("create or replace temp table members as select unnest($1::integer[]) as cik", [sorted(members)])
    co = _co_filers(con)
    tables = {
        name for (name,) in con.execute("select table_name from duckdb_tables() where schema_name = 'raw'").fetchall()
    }
    con.execute(
        "delete from raw.sec_companies where cik not in (select cik from members) "
        "and cik not in (select cik from co_filers)"
    )
    con.execute("""
        delete from raw.sec_filings f where cik not in (select cik from members)
        and not exists (select 1 from co_filers c where c.cik = f.cik and c.accn = f.accession_number)""")
    if "sec_tickers" in tables:
        con.execute("delete from raw.sec_tickers where cik not in (select cik from members)")
    in_pool, total = con.execute("select count(*) filter (where in_pool), count(*) from clean.pool").fetchone()
    print(f"pool: {in_pool:,} of {total:,} companies in, {len(co):,} co-filers of their reports", flush=True)
    return members, co


def _co_filers(con: duckdb.DuckDBPyConnection) -> dict[int, set[str]]:
    """Each company outside the pool that filed a report together with a member, with those reports' accession
    numbers, also as the temp table co_filers. Read from raw.sec_filings while it still holds every company's
    filings, and the temp table members."""
    reports = pool._sql(tuple(sorted(REPORTS)))
    con.execute(f"""
        create or replace temp table co_filers as
        select distinct o.cik, o.accession_number as accn
        from raw.sec_filings m
        join raw.sec_filings o on o.accession_number = m.accession_number and o.cik <> m.cik
        where m.cik in (select cik from members) and o.cik not in (select cik from members)
          and m.form in {reports} and o.form in {reports}""")
    found: dict[int, set[str]] = {}
    for cik, accn in con.execute("select cik, accn from co_filers").fetchall():
        found.setdefault(cik, set()).add(accn)
    return found


def load_companyfacts(
    con: duckdb.DuckDBPyConnection,
    path: Path,
    fetched_at: datetime,
    only: set | None = None,
    co: dict[int, set[str]] | None = None,
) -> None:
    """Every number each company reported, one row per number per filing it appeared in.
    A restated number appears again under the later filing, so both versions are kept.
    co: each co-filer, with the reports whose numbers it keeps."""
    co = co or {}
    for table in ("sec_facts", "sec_tags"):
        con.execute(f"create or replace table raw.{table} ({TABLES[table]})")
    insert = f"insert into raw.sec_facts {SELECT['sec_facts']}"
    labels, rows = {}, []
    with zipfile.ZipFile(path) as z:
        for n, member in enumerate(z.namelist(), 1):
            cik = int(Path(member).stem[3:])  # the file name is reliable. Inside, some files write it as text
            if only is not None and cik not in only and cik not in co:
                continue
            found = _fact_rows(cik, json.loads(z.read(member)), labels)
            rows.extend(found if only is None or cik in only else _of_reports(found, co[cik]))
            if len(rows) >= BATCH:
                _insert(con, insert, FACTS, rows, fetched_at)
                rows = []
            if n % 2000 == 0:
                print(f"  numbers: {n:,} companies read", flush=True)
    _insert(con, insert, FACTS, rows, fetched_at)
    _insert(con, f"insert into raw.sec_tags {SELECT['sec_tags']}", TAGS, [(*k, *v) for k, v in labels.items()])


def load_submissions(con: duckdb.DuckDBPyConnection, path: Path, fetched_at: datetime, ciks: set[int]) -> None:
    """Who each company is, and every filing it made with the time the SEC accepted it.
    Only companies that reported numbers are loaded. The acceptance time stays exactly as received.
    It is true UTC: on 2026-11-03 it matched the filing headers, which give the same moment in US Eastern,
    for a winter and a summer filing."""
    for table in ("sec_companies", "sec_filings"):
        con.execute(f"create or replace table raw.{table} ({TABLES[table]})")
    insert = f"insert into raw.sec_filings {SELECT['sec_filings']}"
    companies, filings = [], []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for n, cik in enumerate(sorted(ciks), 1):
            member = f"CIK{cik:010d}.json"
            if member not in names:
                continue
            doc = json.loads(z.read(member))
            companies.append(_company_row(cik, doc))
            pages = [doc["filings"]["recent"]] + [
                json.loads(z.read(f["name"])) for f in doc["filings"].get("files", []) if f["name"] in names
            ]
            listed = set()  # the SEC's pages can overlap: a filing listed on two of them is one filing
            for page in pages:
                for row in _filing_rows(cik, page):
                    if row[1] not in listed:
                        listed.add(row[1])
                        filings.append(row)
            if len(filings) >= BATCH:
                _insert(con, insert, FILINGS, filings, fetched_at)
                filings = []
            if n % 2000 == 0:
                print(f"  filings: {n:,} companies read", flush=True)
    _insert(con, insert, FILINGS, filings, fetched_at)
    _insert(con, f"insert into raw.sec_companies {SELECT['sec_companies']}", COMPANIES, companies, fetched_at)


# ---- Every day after: the API, for each company that filed a report ----


def daily(con: duckdb.DuckDBPyConnection) -> None:
    """Save today's ticker list, then fetch every company that filed a report since the last run and add what is new.
    With a pool, a company on Nasdaq or NYSE that is not in it yet is decided when it reports: a new listing,
    or a SPAC that merged, joins with its whole history. Then each member's listing follows today's list."""
    _check_disk(config.raw_dir("sec"), MIN_FREE_GB_DAILY)
    con.execute(f"create table if not exists raw.sec_daily ({TABLES['sec_daily']})")
    tickers = pull_tickers()  # first, so today's copy is on disk even when something below stops the run
    dropped = each_filing_once(con)
    if dropped:
        print(f"{dropped:,} filings were listed twice and are kept once now", flush=True)
    in_pool = targets.tickers() == targets.POOL
    if in_pool:
        keep = pool.members(con)
        _today_tickers(con, tickers)
        listed = {
            cik
            for (cik,) in con.execute(
                f"select distinct cik from today_tickers where exchange in {pool._sql(pool.EXCHANGES)}"
            ).fetchall()
        }
        ask = keep | listed
    else:
        keep = ask = _targets(con)
    load_tickers(con, tickers, keep)
    days = days_to_pull(con)
    print(f"days to fetch: {', '.join(f'{d}' for d in days) or 'none'}", flush=True)
    for day in days:
        folder = pull_day(day, ask, with_co_filers=in_pool)
        co = {}
        if in_pool:
            index = (folder / "master.idx").read_text(errors="replace")
            # a co-filer is fetched only for a member's figures, so it is never decided here
            joined = _admit(con, folder, keep | set(joint_filers(index, ask)))
            if joined:
                print(f"{day}: {len(joined)} companies joined the pool", flush=True)
                load_tickers(con, tickers, joined)
                keep |= joined
            co = joint_filers(index, keep)
        load_day(con, folder, day, keep, co)
    if in_pool:
        pool.follow_listings(con, "today_tickers")
    try:  # the pages of reports that gave a net income figure with both signs, new ones only
        pull_pages(con)
    except Exception as e:  # tomorrow's run fetches what is missing: a page never stops the day's numbers
        print(f"report pages: stopped, the rest wait for the next run. {type(e).__name__}: {e}", flush=True)
    try:  # the data files of reports the SEC's tables hold no figures, retained earnings or average count of, new ones
        pull_files(con)
    except Exception as e:  # tomorrow's run fetches what is missing: a data file never stops the day's numbers
        print(f"data files: stopped, the rest wait for the next run. {type(e).__name__}: {e}", flush=True)


def each_filing_once(con: duckdb.DuckDBPyConnection) -> int:
    """Keep one row of each filing a company has more than once, and say how many rows went. A history loaded
    before 2026-11-24 holds a filing twice where two of the SEC's pages overlapped: Motorola's from 1995."""
    held = con.execute(
        "select count(*) from duckdb_tables() where schema_name = 'raw' and table_name = 'sec_filings'"
    ).fetchone()[0]
    doubled = "select cik, accession_number from raw.sec_filings group by all having count(*) > 1"
    if not held or not con.execute(f"select count(*) from ({doubled})").fetchone()[0]:
        return 0
    return con.execute(f"""
        delete from raw.sec_filings where rowid in (
            select rowid from (
                select rowid, row_number() over (partition by cik, accession_number order by fetched_at, rowid) as n
                from raw.sec_filings where (cik, accession_number) in ({doubled}))
            where n > 1)""").fetchone()[0]


def _admit(con: duckdb.DuckDBPyConnection, folder: Path, members: set[int]) -> set[int]:
    """Decide each company in a day's pull that is not among members: the pool, and the co-filers fetched only for a
    member's figures. Returns the ones that are in now. Like the history load, only companies that report numbers
    are decided. Their decision uses the filings the SEC's API lists as recent, which reach back a year at least."""
    companies, filings = [], []
    for path in sorted((folder / "submissions").glob("*.json.gz")):
        cik = int(path.name[3:13])
        if cik in members or not (folder / "companyfacts" / path.name).exists():
            continue
        doc = json.loads(gzip.decompress(path.read_bytes()))
        companies.append(_company_row(cik, doc))
        filings.extend(_filing_rows(cik, doc["filings"]["recent"]))
    if not companies:
        return set()
    for name, table in (("candidate_companies", "sec_companies"), ("candidate_filings", "sec_filings")):
        con.execute(f"create or replace temp table {name} ({TABLES[table]})")
    now = datetime.now(UTC)
    _insert(con, f"insert into candidate_companies {SELECT['sec_companies']}", COMPANIES, companies, now)
    _insert(con, f"insert into candidate_filings {SELECT['sec_filings']}", FILINGS, filings, now)
    return pool.save(con, pool.decide(con, "candidate_companies", "candidate_filings", "today_tickers"))


def _targets(con: duckdb.DuckDBPyConnection) -> set[int] | None:
    """This environment's companies (src/engine/targets.py), or None for every company. Dev's are matched in its
    own warehouse, so the SEC is asked only about them."""
    try:
        ciks = targets.resolve(con)
    except duckdb.CatalogException:
        raise RuntimeError("This warehouse holds no companies yet to match the list against. Seed it first.") from None
    return None if ciks is None else set(ciks)


def days_to_pull(con: duckdb.DuckDBPyConnection) -> list[date]:
    """Days the SEC has listed since the last run. The first run starts the day before the bulk pull,
    so nothing falls between them. Weekends and holidays have no list, so they never appear."""
    last = con.execute("select max(day) from raw.sec_daily").fetchone()[0]
    start = (
        last + timedelta(days=1)
        if last
        else datetime.strptime(latest_bulk().name[:8], "%Y%m%d").date() - timedelta(days=1)
    )
    listed = set()
    year, quarter = start.year, (start.month - 1) // 3 + 1
    today = datetime.now(UTC).date()
    while (year, quarter) <= (today.year, (today.month - 1) // 3 + 1):
        try:
            with _open(DAILY_INDEX.format(year=year, quarter=quarter) + "index.json") as response:
                items = json.load(response)["directory"]["item"]
            listed |= {
                datetime.strptime(i["name"][7:15], "%Y%m%d").date()
                for i in items
                if i["name"].startswith("master.") and i["name"].endswith(".idx")
            }
        except urllib.error.HTTPError as e:
            if e.code != 404:  # a new quarter's folder appears with its first list
                raise
        year, quarter = (year + 1, 1) if quarter == 4 else (year, quarter + 1)
    return sorted(d for d in listed if d >= start)


def _reports(index_text: str) -> list[tuple[int, str]]:
    """Each company on a day's list that filed a report with financial statements, with the report's accession
    number. A report filed by several companies at once is listed under each of them, with one number."""
    found = []
    for line in index_text.splitlines():
        parts = line.split("|")
        if len(parts) == 5 and parts[0].isdigit() and parts[2] in REPORTS:
            found.append((int(parts[0]), Path(parts[4]).stem))
    return found


def reporting_companies(index_text: str) -> list[int]:
    """Companies on a day's list that filed a report with financial statements."""
    return sorted({cik for cik, _ in _reports(index_text)})


def joint_filers(index_text: str, ciks: set[int] | None) -> dict[int, set[str]]:
    """Each company on a day's list that filed a report together with one of these companies and is not among them,
    with those reports' accession numbers."""
    if ciks is None:
        return {}
    on: dict[str, set[int]] = {}
    for cik, accn in _reports(index_text):
        on.setdefault(accn, set()).add(cik)
    found: dict[int, set[str]] = {}
    for accn, filers in on.items():
        if filers & ciks:
            for cik in filers - ciks:
                found.setdefault(cik, set()).add(accn)
    return found


def pull_day(day: date, only: set | None = None, with_co_filers: bool = False) -> Path:
    """Fetch one day's list of filings, then each company that filed a report, or only those listed.
    with_co_filers: also each company that filed a report together with one listed. Resumes where a run stopped."""
    folder = config.raw_dir("sec") / "daily" / f"{day:%Y%m%d}"
    notes, index = folder / "notes.jsonl", folder / "master.idx"
    if not index.exists():
        download(
            DAILY_INDEX.format(year=day.year, quarter=(day.month - 1) // 3 + 1) + f"master.{day:%Y%m%d}.idx",
            index,
            notes,
        )
    text = index.read_text(errors="replace")
    ciks = reporting_companies(text)
    if only is not None:
        ciks = [cik for cik in ciks if cik in only]
    co = sorted(joint_filers(text, set(ciks))) if with_co_filers else []
    print(f"{day}: {len(ciks)} companies filed a report, {len(co)} co-filers with them", flush=True)
    for cik in ciks + co:
        for kind, url in (("companyfacts", COMPANY_FACTS), ("submissions", SUBMISSIONS)):
            dest = folder / kind / f"CIK{cik:010d}.json.gz"
            if dest.exists():
                continue
            try:
                download(url.format(cik=cik), dest, notes)
            except urllib.error.HTTPError as e:
                if e.code != 404:  # a company with no numbers yet has no company facts
                    raise
    return folder


def load_day(
    con: duckdb.DuckDBPyConnection,
    folder: Path,
    day: date,
    only: set | None = None,
    co: dict[int, set[str]] | None = None,
) -> None:
    """Add the day's new numbers and filings, and replace the record of each company that filed, or only of
    the companies listed. co: each co-filer of theirs, with the reports whose numbers and filings it keeps.
    Running a day twice adds nothing twice."""
    co = co or {}
    con.execute(f"create table if not exists raw.sec_daily ({TABLES['sec_daily']})")
    fetched = {}
    for line in (folder / "notes.jsonl").read_text().splitlines():
        note = json.loads(line)
        fetched[note["file"]] = datetime.fromisoformat(note["fetched_at"])
    for table in ("sec_facts", "sec_tags", "sec_companies", "sec_filings"):
        con.execute(f"create or replace temp table new_{table} ({TABLES[table]})")

    def kept(cik: int, rows: list, accn: int = 7) -> list:  # all of a member's rows, a co-filer's of its reports
        return rows if only is None or cik in only else _of_reports(rows, co[cik], accn)

    labels = {}
    facts = []
    for path in sorted((folder / "companyfacts").glob("*.json.gz")):
        cik = int(path.name[3:13])
        if only is not None and cik not in only and cik not in co:
            continue
        facts.append(path)
        rows = kept(cik, _fact_rows(cik, json.loads(gzip.decompress(path.read_bytes())), labels))
        _insert(
            con, f"insert into new_sec_facts {SELECT['sec_facts']}", FACTS, rows, fetched[f"companyfacts/{path.name}"]
        )
    # Like the history, raw holds only companies that report numbers. Others, such as subsidiaries named on
    # a parent's report that have no numbers of their own, are skipped
    with_numbers = {int(p.name[3:13]) for p in facts} | {
        cik for (cik,) in con.execute("select cik from raw.sec_companies").fetchall()
    }
    for path in sorted((folder / "submissions").glob("*.json.gz")):
        cik = int(path.name[3:13])
        if cik not in with_numbers or (only is not None and cik not in only and cik not in co):
            continue
        doc, at = json.loads(gzip.decompress(path.read_bytes())), fetched[f"submissions/{path.name}"]
        _insert(
            con, f"insert into new_sec_companies {SELECT['sec_companies']}", COMPANIES, [_company_row(cik, doc)], at
        )
        _insert(
            con,
            f"insert into new_sec_filings {SELECT['sec_filings']}",
            FILINGS,
            kept(cik, _filing_rows(cik, doc["filings"]["recent"]), 1),
            at,
        )
    added_facts = con.execute("""
        insert into raw.sec_facts select n.* from new_sec_facts n
        anti join (select distinct cik, accn from raw.sec_facts where cik in (select cik from new_sec_facts)) old
               on old.cik = n.cik and old.accn = n.accn""").fetchone()[0]
    added_filings = con.execute("""
        insert into raw.sec_filings select n.* from new_sec_filings n
        anti join (select cik, accession_number from raw.sec_filings where cik in (select cik from new_sec_filings)) old
               on old.cik = n.cik and old.accession_number = n.accession_number""").fetchone()[0]
    con.execute("delete from raw.sec_companies where cik in (select cik from new_sec_companies)")
    con.execute("insert into raw.sec_companies select * from new_sec_companies")
    _insert(con, f"insert into new_sec_tags {SELECT['sec_tags']}", TAGS, [(*k, *v) for k, v in labels.items()])
    con.execute(
        "insert into raw.sec_tags select n.* from new_sec_tags n anti join raw.sec_tags t "
        "on t.taxonomy = n.taxonomy and t.tag = n.tag"
    )
    con.execute("insert into raw.sec_daily values (?, ?, ?)", [day, len(facts), datetime.now(UTC)])
    print(f"{day}: {len(facts)} companies, {added_facts:,} new numbers, {added_filings:,} new filings", flush=True)


def latest_tickers() -> Path:
    """The newest ticker list on disk."""
    found = sorted((config.raw_dir("sec") / "tickers").glob("*.json.gz"))
    if not found:
        raise RuntimeError("No ticker list on disk yet. sec-fetch-history saves one with the bulk files.")
    return found[-1]


def pull_tickers() -> Path:
    """The SEC's current ticker list keeps no history, so every run saves a dated copy."""
    dest = config.raw_dir("sec") / "tickers" / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json.gz"
    download(TICKERS, dest, dest.parent / "notes.jsonl")
    return dest


def load_tickers(con: duckdb.DuckDBPyConnection, path: Path, only: set | None = None) -> None:
    """Add one dated copy of the ticker list. Each row says which company held which ticker on that date.
    Dev keeps only its own companies' rows. The file itself stays whole, as received."""
    con.execute(f"create table if not exists raw.sec_tickers ({TABLES['sec_tickers']})")
    at = next(
        json.loads(line)["fetched_at"]
        for line in (path.parent / "notes.jsonl").read_text().splitlines()
        if json.loads(line)["file"] == path.name
    )
    rows = _ticker_rows(path)
    if only is not None:
        rows = [row for row in rows if row[0] in only]
    _insert(
        con,
        "insert into raw.sec_tickers select *, $fetched_at from batch",
        TICKER_ROWS,
        rows,
        datetime.fromisoformat(at),
    )
    print(f"tickers: {len(rows):,} saved", flush=True)


def _ticker_rows(path: Path) -> list[tuple]:
    doc = json.loads(gzip.decompress(path.read_bytes()))
    columns = [doc["fields"].index(name) for name in ("cik", "name", "ticker", "exchange")]
    return [tuple(row[i] for i in columns) for row in doc["data"]]


def _today_tickers(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """One ticker list, whole, as the temp table today_tickers."""
    con.execute(
        "create or replace temp table today_tickers (cik integer, name varchar, ticker varchar, exchange varchar)"
    )
    _insert(con, "insert into today_tickers select * from batch", TICKER_ROWS, _ticker_rows(path))


# ---- Report pages ----


def pages_to_read(con: duckdb.DuckDBPyConnection) -> list[tuple[int, str, str]]:
    """Each report whose page is to be read and has not been: one that gave net income for a period that some report
    of the company gave with the other sign, at about the same size. Its company, accession number and page."""
    con.execute(f"create table if not exists raw.sec_page_lines ({TABLES['sec_page_lines']})")
    forms = ", ".join(f"'{form}'" for form in (*targets.REPORT_FORMS, *(f"{f}/A" for f in targets.REPORT_FORMS)))
    names = ", ".join(f"'{name}'" for name in pages.NAMES)
    return con.execute(f"""
        with net as (
            select cik, accn, period_start, period_end, val from raw.sec_facts
            where taxonomy = 'us-gaap' and unit = 'USD' and tag in ({names}) and form in ({forms})
              and period_start is not null and val <> 0
        ),
        turned as (   -- a period given above zero by one report and below by another, at about the same size
            select distinct a.cik, a.period_start, a.period_end
            from net a join net b using (cik, period_start, period_end)
            where a.val > 0 and b.val < 0 and abs(a.val + b.val) <= {TURNED} * greatest(a.val, -b.val)
        )
        select distinct f.cik, f.accession_number, f.primary_document
        from net n
        join turned t using (cik, period_start, period_end)
        join raw.sec_filings f on f.cik = n.cik and f.accession_number = n.accn
        where coalesce(f.primary_document, '') <> ''
          and f.accession_number not in (select accession_number from raw.sec_page_lines)
        order by all""").fetchall()


def pull_pages(con: duckdb.DuckDBPyConnection) -> int:
    """Fetch each report page to read, exactly as received, and keep its lines about net income in raw.sec_page_lines.
    A report never changes, so each page is fetched once. One the SEC does not have is noted as read, with no lines.
    Returns how many pages were read."""
    todo = pages_to_read(con)
    if todo:
        _check_disk(config.raw_dir("sec"), MIN_FREE_GB_DAILY)
    read = missing = 0
    for cik, accn, document in todo:
        dest = config.raw_dir("sec") / "pages" / accn / f"{Path(document).name}.gz"
        if not dest.exists():
            try:
                download(PAGE.format(cik=cik, folder=accn.replace("-", ""), document=document), dest)
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                load_page(con, cik, accn, document, None)
                missing += 1
                continue
        load_page(con, cik, accn, document, dest)
        read += 1
    print(f"report pages: {read:,} read, {missing:,} not at the SEC", flush=True)
    return read


def load_page(con: duckdb.DuckDBPyConnection, cik: int, accn: str, document: str, path: Path | None) -> int:
    """Add a report page's lines about net income, word for word, after a line 0 that says it was read. With no page,
    only that line. Returns how many lines it has."""
    con.execute(f"create table if not exists raw.sec_page_lines ({TABLES['sec_page_lines']})")
    found, at = [], datetime.now(UTC)
    if path is not None:
        at = datetime.fromisoformat(json.loads(path.with_name(path.name + ".json").read_text())["fetched_at"])
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
            found = pages.lines(f.read())
    rows = [(cik, accn, document, 0, "page" if path else "missing", *([None] * 10))]
    for n, line in enumerate(found, start=1):
        rows.append(
            (
                cik,
                accn,
                document,
                n,
                line["kind"],
                line["text"],
                line.get("tag"),
                line.get("period_start"),
                line.get("period_end"),
                line.get("segment"),
                line.get("sign"),
                line.get("scale"),
                line.get("before"),
                line.get("after"),
                line.get("row"),
            )
        )
    _insert(
        con,
        """insert into raw.sec_page_lines
           -- rule: Keeps a report page's lines about net income word for word, each with when the page arrived
           select cik, accession_number, document, line, kind, text, tag, period_start::date, period_end::date,
                  segment, sign, scale, before, after, row, $fetched_at
           from batch""",
        PAGE_ROWS,
        rows,
        at,
    )
    return len(found)


# ---- Data files ----

# Data files are read only for reports filed since this day. Smaller companies filed their first ones in 2011, and
# Matches's of August 2011 gave each of its six months' cash flows a second time, as its second quarter
FILES_SINCE = date(2012, 1, 1)


def files_to_read(con: duckdb.DuckDBPyConnection) -> list[tuple[int, str, str, date]]:
    """Each report whose data file is to be read and has not been: a 10-K or 10-Q, or an amendment, filed with a data
    file since FILES_SINCE, whose figures the SEC's tables hold none of, under any company, and whose date no other
    report they hold figures of gives. Its company, accession number, form and the day it was filed."""
    con.execute(f"create table if not exists raw.sec_file_facts ({TABLES['sec_file_facts']})")
    forms = ", ".join(f"'{form}'" for form in (*targets.REPORT_FORMS, *(f"{f}/A" for f in targets.REPORT_FORMS)))
    return con.execute(f"""
        with held as (select distinct accn from raw.sec_facts),
        dated as (   -- each company's report dates that a report the SEC's tables hold figures of gives
            select distinct cik, report_date from raw.sec_filings
            where form in ({forms}) and accession_number in (select accn from held)
        )
        select s.cik, s.accession_number, s.form, s.filing_date
        from raw.sec_filings s
        where s.form in ({forms}) and (s.is_xbrl or s.is_inline_xbrl) and s.filing_date >= '{FILES_SINCE}'
          and s.accession_number not in (select accn from held)
          and not exists (select 1 from dated d where d.cik = s.cik and d.report_date = s.report_date)
          and not exists (select 1 from raw.sec_file_facts r
                          where r.cik = s.cik and r.accession_number = s.accession_number
                            and r.tag is null and r.taxonomy is null)
        order by all""").fetchall()


# Equity's names, as the clean layer reads them (clean.CONCEPTS). A report whose balance sheet in the SEC's tables gives
# equity and no retained earnings may give its retained earnings under a name of the company's own
EQUITY = ("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")


def retained_files_to_read(con: duckdb.DuckDBPyConnection) -> list[tuple[int, str, str, date]]:
    """Each report whose data file is to be read for its retained earnings under a name of the company's own
    (data_files.RETAINED), and has not been: a 10-K or 10-Q, or an amendment, whose balance sheet in the SEC's tables
    gives equity and no retained earnings on its date, at a company whose balance sheets there give retained earnings
    under the standard name on a day before it and a day after it. Microsoft's reports for its quarters from December
    2010 to June 2012 are such reports. Its company, accession number, form and the day it was filed."""
    con.execute(f"create table if not exists raw.sec_file_facts ({TABLES['sec_file_facts']})")
    forms = ", ".join(f"'{form}'" for form in (*targets.REPORT_FORMS, *(f"{f}/A" for f in targets.REPORT_FORMS)))
    equity = ", ".join(f"'{name}'" for name in EQUITY)
    return con.execute(f"""
        with given as (   -- the first and last day each company's balance sheets give retained earnings by the
                          -- standard name
            select cik, min(period_end) as first_day, max(period_end) as last_day
            from raw.sec_facts
            where taxonomy = 'us-gaap' and tag = '{data_files.RETAINED}' and unit = 'USD' and period_start is null
            group by cik
        ),
        sheets as (   -- each report between those days, and whether its balance sheet gives equity and retained
                      -- earnings on its date
            select s.cik, s.accession_number, s.form, s.filing_date,
                   bool_or(f.tag in ({equity})) as equity, bool_or(f.tag = '{data_files.RETAINED}') as retained
            from raw.sec_filings s
            join given g on g.cik = s.cik and g.first_day < s.report_date and s.report_date < g.last_day
            join raw.sec_facts f on f.cik = s.cik and f.accn = s.accession_number and f.period_end = s.report_date
            where s.form in ({forms}) and f.taxonomy = 'us-gaap' and f.unit = 'USD' and f.period_start is null
              and f.tag in ({equity}, '{data_files.RETAINED}')
            group by all
        )
        select cik, accession_number, form, filing_date
        from sheets
        where equity and not retained
          and not exists (select 1 from raw.sec_file_facts r
                          where r.cik = sheets.cik and r.accession_number = sheets.accession_number
                            and r.tag is null and r.taxonomy is null)
        order by all""").fetchall()


# The names of the average share counts and of earnings per share, basic and diluted, as the clean layer reads them
# (clean.CONCEPTS and its stand-ins). A report whose statements in the SEC's tables give an EPS and no average count
# for a period may give the count under a name of the company's own
AVERAGE_COUNTS = {
    "basic": (
        "WeightedAverageNumberOfSharesOutstandingBasic",
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
        "WeightedAverageLimitedPartnershipUnitsOutstanding",
    ),
    "diluted": (
        "WeightedAverageNumberOfDilutedSharesOutstanding",
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
    ),
}
PER_SHARE = {
    "basic": (
        "EarningsPerShareBasic",
        "EarningsPerShareBasicAndDiluted",
        "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax",
    ),
    "diluted": (
        "EarningsPerShareDiluted",
        "EarningsPerShareBasicAndDiluted",
        "NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
    ),
}
# An EPS checks a count only when half its last digit is at most this share of it: to the cent, from 0.10 on. Net
# income over a count then gives it back only for a count within about this share of the right one
PINS = 0.05
# A period a report's average counts and EPS are read over: a quarter, up to a year so far, in days
PERIOD_DAYS = (80, 380)


def half_digit(val: str) -> str:
    """Half the last digit of an EPS as filed, as SQL: 0.005 for one to the cent or rounder, 0.0005 for one to a tenth
    of a cent, and so on. val: the SQL of the EPS."""
    return f"""case when abs({val} * 100 - round({val} * 100)) < 1e-6 then 0.005
                    when abs({val} * 1000 - round({val} * 1000)) < 1e-6 then 0.0005
                    else 0.00005 end"""


def share_files_to_read(con: duckdb.DuckDBPyConnection) -> list[tuple[int, str, str, date]]:
    """Each report whose data file is to be read for its weighted average share counts under names of the company's
    own (data_files.AVERAGE_SHARES), and has not been: a 10-K or 10-Q, or an amendment, whose statements give an EPS
    fine enough to check a count (PINS), basic or diluted, and no average count on the same basis, for its longest
    period ending on its date, over a quarter or up to a year (PERIOD_DAYS): a 10-K's year, a 10-Q's year so far. A
    shorter period it gives no count for is worked out from that one by the clean layer: a 10-K's note of its quarters
    gives the fourth quarter's EPS and seldom any count. Its statements are its lines in the SEC's tables, or in its own
    data file read before (files_to_read). Hudson Pacific's 10-Q for its quarter to June 2013 is such a report. Its
    company, accession number, form and the day it was filed."""
    con.execute(f"create table if not exists raw.sec_file_facts ({TABLES['sec_file_facts']})")
    forms = ", ".join(f"'{form}'" for form in (*targets.REPORT_FORMS, *(f"{f}/A" for f in targets.REPORT_FORMS)))

    def names(*groups):
        return ", ".join(sorted({f"'{name}'" for group in groups for name in group}))

    every = names(*AVERAGE_COUNTS.values(), *PER_SHARE.values())
    lines = f"""
            select cik, accn, tag, unit, period_start, period_end, val from raw.sec_facts
            where taxonomy = 'us-gaap' and period_start is not null and tag in ({every})
            union all
            select cik, accession_number, tag, unit, period_start, period_end, val from raw.sec_file_facts
            where taxonomy = 'us-gaap' and period_start is not null and tag in ({every})"""
    return con.execute(f"""
        with periods as (   -- each period a report's statements give ending on its date: whether they give a fine
                            -- enough EPS and an average count for it, basic and diluted
            select s.cik, s.accession_number, s.form, s.filing_date, f.period_start,
                   bool_or(f.tag in ({names(PER_SHARE["basic"])}) and fine) as basic_eps,
                   bool_or(f.tag in ({names(PER_SHARE["diluted"])}) and fine) as diluted_eps,
                   bool_or(f.tag in ({names(AVERAGE_COUNTS["basic"])})) as basic_count,
                   bool_or(f.tag in ({names(AVERAGE_COUNTS["diluted"])})) as diluted_count
            from raw.sec_filings s
            join (select *, unit = 'USD/shares' and {half_digit("val")} <= {PINS} * abs(val) as fine
                  from ({lines})) f
              on f.cik = s.cik and f.accn = s.accession_number and f.period_end = s.report_date
            where s.form in ({forms})
              and date_diff('day', f.period_start, f.period_end) between {PERIOD_DAYS[0]} and {PERIOD_DAYS[1]}
            group by all
        ),
        longest as (   -- each report's longest such period
            select * from periods qualify period_start = min(period_start) over (partition by cik, accession_number)
        )
        select cik, accession_number, form, filing_date
        from longest
        where ((basic_eps and not basic_count) or (diluted_eps and not diluted_count))
          and not exists (select 1 from raw.sec_file_facts r
                          where r.cik = longest.cik and r.accession_number = longest.accession_number
                            and r.tag is null and r.taxonomy = '{data_files.AVERAGE_SHARES}')
        order by all""").fetchall()


# Data files fetched at once. Each request still waits its turn (SPACING). One at a time, a request's own time on the
# line sets the pace: 3,138 reports took 36 minutes on production. Eight at once fetched 7,717 in 45 minutes
FETCHERS = 8


def pull_files(con: duckdb.DuckDBPyConnection, fetchers: int = FETCHERS) -> int:
    """Fetch each report's data file to read, exactly as received, with its folder's list of files, and keep in
    raw.sec_file_facts every figure of a report whose figures the SEC's tables hold none of (files_to_read), only
    the retained earnings under a name of the company's own of a report whose balance sheet there gives none
    (retained_files_to_read), and only the average share counts under names of the company's own of a report whose
    statements there give an EPS and no count (share_files_to_read). A report never changes, so each is fetched once,
    and a file read before for one of these is read again from the disk. One whose folder holds no data file, or that
    the SEC does not have, is noted as read, with no figures. One the SEC is too busy to send is left for the next run.
    fetchers: how many reports are fetched at once. They are read in turn, in order. Returns how many data files were
    read."""
    todo = [(*report, None) for report in files_to_read(con)]
    todo += [(*report, data_files.RETAINED) for report in retained_files_to_read(con)]
    todo += [(*report, data_files.AVERAGE_SHARES) for report in share_files_to_read(con)]
    if todo:
        _check_disk(config.raw_dir("sec"), MIN_FREE_GB_DAILY)
    reports = {}  # each report once, with each reading it is listed for
    for cik, accn, form, filed, own in todo:
        reports.setdefault((cik, accn), []).append((form, filed, own))
    read = none = later = 0
    fetching = ThreadPoolExecutor(fetchers)
    try:
        for (cik, accn), fetched in zip(reports, fetching.map(lambda r: _fetch_file(*r), reports), strict=True):
            if fetched is None:  # still busy after the download's own retries: the next run asks again
                later += len(reports[cik, accn])
                continue
            document, path = fetched
            for form, filed, own in reports[cik, accn]:
                load_file(con, cik, accn, form, filed, document, path, own)
                read, none = read + (path is not None), none + (path is None)
    finally:  # a fetch that fails stops the rest
        fetching.shutdown(cancel_futures=True)
    print(f"data files: {read:,} read, {none:,} reports with none at the SEC, {later:,} for the next run", flush=True)
    return read


def _fetch_file(cik: int, accn: str) -> tuple[str | None, Path | None] | None:
    """A report's data file on disk, with its folder's list of files: each fetched unless there already. Its name and
    path, both None when its folder holds no data file or the SEC does not have it, or None when the SEC is too busy."""
    folder, url = config.raw_dir("sec") / "files" / accn, FOLDER.format(cik=cik, folder=accn.replace("-", ""))
    listing = folder / "index.json.gz"
    try:
        if not listing.exists():
            download(url + "index.json", listing)
        items = json.loads(gzip.decompress(listing.read_bytes()))["directory"]["item"]
        document = data_files.data_file([item["name"] for item in items])
        path = folder / f"{document}.gz" if document else None
        if path is not None and not path.exists():
            download(url + document, path)
    except urllib.error.HTTPError as e:
        if e.code in BUSY:
            return None
        if e.code != 404:
            raise
        return None, None
    return document, path


def load_file(
    con: duckdb.DuckDBPyConnection,
    cik: int,
    accn: str,
    form: str,
    filed: date,
    document: str | None,
    path: Path | None,
    own: str | None = None,
) -> int:
    """Add a data file's figures for the company, after a row that says the report was read. With no file, only that
    row. own: only the figures under a name of the company's own that begins with it (data_files.read). A report read
    for its average share counts (data_files.AVERAGE_SHARES) says so in that row's taxonomy, since the same file may be
    read for its other figures too, each once. Returns how many figures it has."""
    con.execute(f"create table if not exists raw.sec_file_facts ({TABLES['sec_file_facts']})")
    found, at = data_files.Read(), datetime.now(UTC)
    if path is not None:
        at = datetime.fromisoformat(json.loads(path.with_name(path.name + ".json").read_text())["fetched_at"])
        try:
            found = data_files.read(gzip.decompress(path.read_bytes()), cik, own)
        except ValueError as e:  # a file that cannot be read is noted as read, with no figures
            print(f"data file {accn}/{document}: not read. {e}", flush=True)
    when = f"{filed:%Y-%m-%d}" if isinstance(filed, date) else filed
    read_for = own if own == data_files.AVERAGE_SHARES else None
    rows = [(cik, accn, document, read_for, *([None] * 6), found.fy, found.fp, form, when)]
    rows += [(cik, accn, document, *figure, found.fy, found.fp, form, when) for figure in found.figures]
    _insert(
        con,
        """insert into raw.sec_file_facts
           -- rule: Keeps a data file's figures with no dimension, each with when the file arrived
           select cik, accession_number, document, taxonomy, tag, unit, period_start::date, period_end::date, val,
                  decimals, fy, fp, form, filed::date, $fetched_at
           from batch""",
        FILE_ROWS,
        rows,
        at,
    )
    return len(found.figures)


# ---- Old report pages ----

# Pages read at once, each by a process of its own: a page takes about a tenth of a second
OLD_PAGE_BATCH = 500


def old_pages_to_load(
    con: duckdb.DuckDBPyConnection, loaded: bool = False
) -> list[tuple[int, str, str, date, date, Path]]:
    """Each old report page on disk not loaded yet, whose filing the SEC's list holds with a report date: its company,
    accession number, form, report date, filing date and folder. A page is on disk once its note is written, after its
    documents. A filing listed under two companies sits in the folder of each. loaded: instead, each page loaded
    already."""
    con.execute(f"create table if not exists raw.sec_old_page_figures ({TABLES['sec_old_page_figures']})")
    root = config.old_pages_dir()
    if not root.exists():
        return []
    kept = [
        (int(company.name), folder.name, str(folder))
        for company in sorted(root.iterdir())
        if company.is_dir() and company.name.isdigit()
        for folder in sorted(company.iterdir())
        if (folder / "note.json").exists()
    ]
    if not kept:
        return []
    ciks, accns, folders = (list(column) for column in zip(*kept, strict=True))
    con.register(
        "kept_pages",
        pa.table({"cik": pa.array(ciks, pa.int32()), "accession_number": accns, "folder": folders}),
    )
    todo = con.execute(f"""
        select k.cik, k.accession_number, f.form, f.report_date, f.filing_date, k.folder
        from kept_pages k
        join (select distinct cik, accession_number, form, report_date, filing_date from raw.sec_filings) f
          on f.cik = k.cik and f.accession_number = k.accession_number
        where f.report_date is not null
          and {"" if loaded else "not "}exists (select 1 from raw.sec_old_page_figures p
                          where p.cik = k.cik and p.accession_number = k.accession_number)
        order by k.cik, k.accession_number""").fetchall()
    con.unregister("kept_pages")
    return [(cik, accn, form, day, filed, Path(folder)) for cik, accn, form, day, filed, folder in todo]


def _decoded(raw: bytes) -> str:
    """A document's text: UTF-8, else the Windows letters most old pages were written in."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def old_page_rows(
    page: tuple[int, str, str, date, date, Path], lines: tuple[str, ...] = (), how: str | None = None
) -> tuple[list[tuple], str | None]:
    """The rows one old report page gives raw.sec_old_page_figures: first a row with no figure that says it was read,
    then each figure the page prints for the period it covers. And why it could not be read, if so: then the first row
    alone. lines: instead, only these lines' rows, with no first row, for a page read again (load_old_page_lines). how:
    only the rows read that way (load_old_page_names)."""
    cik, accn, form, day, filed, folder = page
    note = json.loads((folder / "note.json").read_text())
    at = datetime.fromisoformat(note["fetched_at"])
    kept = note.get("kept") or []
    document = Path(kept[0]["filename"]).name if kept and kept[0].get("filename") else None
    rows = [] if lines else [(cik, accn, document, *([None] * 9), at)]
    try:
        documents = [_decoded(gzip.decompress((folder / doc["file"]).read_bytes())) for doc in kept]
        found = old_pages.read(documents, form, day, filed) if documents else []
    except Exception as e:  # noqa: BLE001  a page that cannot be read is noted as read, with no figures
        return rows, f"{type(e).__name__}: {e}"
    for f in found:
        if (lines and f.figure not in lines) or (how is not None and f.how != how):
            continue
        rows.append(
            (cik, accn, document, f.figure, f.val, f.end, f.days, f.unit, f.decimals, f.label, f.statement, f.how, at)
        )
    return rows, None


def load_old_pages(con: duckdb.DuckDBPyConnection, workers: int | None = None) -> int:
    """Read each old report page on disk not loaded yet, and keep the figures it prints in raw.sec_old_page_figures:
    the core figures and the later lines (old_pages.LATER_LINES). A report never changes, so each page is read once. A
    page that cannot be read is noted as read, with no figures. workers: how many pages are read at once,
    ENGINE_THREADS by default. Returns how many pages were read."""
    return _read_old_pages(con, old_pages_to_load(con), (), workers)


def load_old_page_lines(con: duckdb.DuckDBPyConnection, workers: int | None = None) -> int:
    """Read each old report page loaded already again, for the lines the reader learned since the pages were first
    loaded (old_pages.LATER_LINES), and add those lines' rows to raw.sec_old_page_figures. Every other row stays as it
    is: the core figures keep the rows they were read with. A run first takes away the rows of those lines it finds,
    so it can run again, as when a later set of lines joins the list. workers: as load_old_pages. Returns how many
    pages were read."""
    lines = old_pages.LATER_LINES
    todo = old_pages_to_load(con, loaded=True)
    con.execute(
        f"""delete from raw.sec_old_page_figures
            -- rule: Takes away the later lines' rows before they are read again
            where figure in ({", ".join(f"'{line}'" for line in lines)})"""
    )
    return _read_old_pages(con, todo, lines, workers)


def load_old_page_names(con: duckdb.DuckDBPyConnection, workers: int | None = None) -> int:
    """Read again each old report page loaded already whose balance sheet gave none of the core figures the reader
    learned more names of since (old_pages.LATER_NAMES), and add the rows it reads by those names alone. Every other
    row stays as it is. A run first takes away the rows such a run added, so it can run again, as
    when the reader learns more names. workers: as load_old_pages. Returns how many pages were read."""
    names = ", ".join(f"'{name}'" for name in old_pages.LATER_NAMES)
    con.execute(
        f"""delete from raw.sec_old_page_figures
            -- rule: Takes away the rows read by the names learned later before they are read again
            where figure in ({names}) and how = '{old_pages.LATER_NAME}'"""
    )
    read = {
        (cik, accn)
        for cik, accn in con.execute(
            f"""select cik, accession_number from raw.sec_old_page_figures
                -- rule: Reads again only a page whose balance sheet was read and gave none of those figures
                group by all having bool_or(statement = 'balance')
                   and count(distinct figure) filter (where figure in ({names})) < {len(old_pages.LATER_NAMES)}"""
        ).fetchall()
    }
    todo = [page for page in old_pages_to_load(con, loaded=True) if (page[0], page[1]) in read]
    found = _read_old_pages(con, todo, old_pages.LATER_NAMES, workers, old_pages.LATER_NAME)
    con.execute(
        f"""delete from raw.sec_old_page_figures n
            -- rule: Keeps no row read by a name learned later where the page gave that figure already
            where n.how = '{old_pages.LATER_NAME}'
              and exists (select 1 from raw.sec_old_page_figures o
                          where o.cik = n.cik and o.accession_number = n.accession_number and o.figure = n.figure
                            and o.how is distinct from '{old_pages.LATER_NAME}')"""
    )
    return found


def load_old_page_units(con: duckdb.DuckDBPyConnection, workers: int | None = None) -> int:
    """Read each old report page loaded already again, and replace the rows of each page whose figures the reader now
    reads in another unit, as it learned to read the units pages name in more ways (#283): Martin Marietta's
    statements of 2009, headed "(add 000)", were loaded in whole dollars. The page's rows move to
    raw.sec_old_page_replaced, the first time it is replaced, and its rows as read now take their place. Every other
    page stays as it is, row for row. It can run again: a page read as it is kept changes nothing. workers: as
    load_old_pages. Returns how many pages it replaced."""
    todo = old_pages_to_load(con, loaded=True)
    con.execute("create or replace temp table pages_now as select * from raw.sec_old_page_figures limit 0")
    _read_old_pages(con, todo, (), workers, into="pages_now")
    con.execute(f"create table if not exists raw.sec_old_page_replaced ({TABLES['sec_old_page_replaced']})")
    con.execute("""
        create or replace temp table replaced as
        select distinct n.cik, n.accession_number
        from pages_now n
        join raw.sec_old_page_figures o on o.cik = n.cik and o.accession_number = n.accession_number
                                       and o.figure = n.figure and o.period_end = n.period_end and o.days = n.days
        -- rule: Replaces only a page whose figures the reader now reads in another unit
        where o.unit <> n.unit""")
    con.execute("""
        insert into raw.sec_old_page_replaced
        -- rule: Keeps each page's rows as they were before it was first replaced, with when
        select o.*, now() as replaced_at
        from raw.sec_old_page_figures o
        join replaced r on r.cik = o.cik and r.accession_number = o.accession_number
        where not exists (select 1 from raw.sec_old_page_replaced k
                          where k.cik = o.cik and k.accession_number = o.accession_number)""")
    con.execute("""
        delete from raw.sec_old_page_figures o
        -- rule: Takes away the rows of each page replaced
        where exists (select 1 from replaced r where r.cik = o.cik and r.accession_number = o.accession_number)""")
    con.execute("""
        insert into raw.sec_old_page_figures
        -- rule: Keeps each page replaced as read now
        select n.* from pages_now n join replaced r on r.cik = n.cik and r.accession_number = n.accession_number""")
    replaced = con.execute("select count(*) from replaced").fetchone()[0]
    print(f"old report pages: {replaced:,} read in another unit now, replaced", flush=True)
    return replaced


def load_old_page_text(con: duckdb.DuckDBPyConnection, workers: int | None = None) -> int:
    """Read each old report page loaded already that gave no figure again, now that the reader reads statements set as
    plain text (text_pages), and add the figures it gives: Microvision set its statements so until 2010.
    A page that gave any figure stays as it is. It can run again: it reads only the pages that still give none. workers:
    as load_old_pages. Returns how many pages were read."""
    none = set(
        con.execute("""select cik, accession_number from raw.sec_old_page_figures
                       group by all having count(figure) = 0""").fetchall()
    )
    todo = [page for page in old_pages_to_load(con, loaded=True) if (page[0], page[1]) in none]
    return _read_old_pages(con, todo, old_pages.FIGURES + old_pages.LATER_LINES, workers)


def _read_old_pages(
    con: duckdb.DuckDBPyConnection,
    todo: list[tuple[int, str, str, date, date, Path]],
    lines: tuple[str, ...],
    workers: int | None,
    how: str | None = None,
    into: str = "raw.sec_old_page_figures",
) -> int:
    """Read the pages, and keep the rows each gives (old_page_rows): every figure, or only the lines named, and only
    those read that way (how). into: the table they go to, raw.sec_old_page_figures, or a temp table to set them beside
    the rows kept (load_old_page_units)."""
    workers = workers or int(config.setting("ENGINE_THREADS", "4"))
    read = figures = 0
    batch: list[tuple] = []
    rule = (
        "Keeps each figure an old report's printed page gives, with when the page arrived"
        if into.startswith("raw.")
        else "Holds each page as read now, to set beside its rows as kept"
    )

    def keep() -> None:
        _insert(
            con,
            f"""insert into {into}
               -- rule: {rule}
               select * from batch""",
            OLD_PAGE_ROWS,
            batch,
        )
        batch.clear()

    def each(found) -> None:
        nonlocal read, figures
        for (rows, why), (_, accn, *_) in zip(found, todo, strict=True):
            if why:
                print(f"old report page {accn}: not read. {why}", flush=True)
            batch.extend(rows)
            read, figures = read + 1, figures + len(rows) - (0 if lines else 1)
            if read % OLD_PAGE_BATCH == 0:
                keep()
                print(f"old report pages: {read:,} of {len(todo):,} read, {figures:,} figures", flush=True)

    rows_of = partial(old_page_rows, lines=lines, how=how)
    if workers <= 1:
        each(map(rows_of, todo))
    else:  # each page by a process of its own, started fresh: a forked copy of DuckDB's threads could hang
        with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pages_at_once:
            each(pages_at_once.map(rows_of, todo, chunksize=20))
    if batch:
        keep()
    print(f"old report pages: {read:,} read, {figures:,} figures", flush=True)
    return read


# ---- Shared ----


def _fact_rows(cik: int, doc: dict, labels: dict) -> list:
    rows = []
    for taxonomy, concepts in (doc.get("facts") or {}).items():
        for tag, concept in concepts.items():
            labels.setdefault((taxonomy, tag), (concept.get("label"), concept.get("description")))
            for unit, entries in concept.get("units", {}).items():
                rows.extend(
                    (
                        cik,
                        taxonomy,
                        tag,
                        unit,
                        e.get("start"),
                        e.get("end"),
                        e.get("val"),
                        e.get("accn"),
                        e.get("fy"),
                        e.get("fp"),
                        e.get("form"),
                        e.get("filed"),
                        e.get("frame"),
                    )
                    for e in entries
                )
    return rows


def _of_reports(rows: list, accns: set[str], accn: int = 7) -> list:
    """A co-filer's rows of the reports it keeps, those it filed together with a member: its numbers, or with
    accn=1 its filings."""
    return [row for row in rows if row[accn] in accns]


def _company_row(cik: int, doc: dict) -> tuple:
    header = {k: v for k, v in doc.items() if k != "filings"}
    return (
        cik,
        doc.get("name"),
        doc.get("tickers"),
        doc.get("exchanges"),
        doc.get("sic"),
        doc.get("sicDescription"),
        doc.get("category"),
        doc.get("fiscalYearEnd"),
        doc.get("stateOfIncorporation"),
        doc.get("entityType"),
        json.dumps(header),
    )


def _filing_rows(cik: int, page: dict) -> list:
    count = len(page.get("accessionNumber", []))
    return list(zip([cik] * count, *(page.get(field) or [None] * count for field in FILING_FIELDS), strict=True))


def _fetched_at(path: Path) -> datetime:
    return datetime.fromisoformat(json.loads(path.with_name(path.name + ".json").read_text())["fetched_at"])


def _floats(values) -> list:
    """Arrow refuses whole numbers too large to store exactly, such as a reported 10**18. Round them like any other."""
    return [v if v is None or type(v) is float else float(v) for v in values]


def _ints(values) -> list:
    """Some files write whole numbers as text, such as "0000033934". Read them as numbers."""
    return [v if v is None or type(v) is int else int(v) for v in values]


def _insert(
    con: duckdb.DuckDBPyConnection, sql: str, schema: pa.Schema, rows: list, fetched_at: datetime = None
) -> None:
    if not rows:
        return
    columns = [
        pa.array(
            _floats(values)
            if pa.types.is_floating(field.type)
            else _ints(values)
            if pa.types.is_integer(field.type)
            else values,
            type=field.type,
        )
        for values, field in zip(zip(*rows, strict=True), schema, strict=True)
    ]
    con.register("batch", pa.Table.from_arrays(columns, schema=schema))
    con.execute(sql, {"fetched_at": fetched_at} if "$fetched_at" in sql else None)
    con.unregister("batch")
