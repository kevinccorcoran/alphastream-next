"""The SEC's free data: every company's reported numbers and its filing record.

The history comes once from the SEC's nightly bulk files. Each pull stays on disk exactly as received,
and the raw schema holds the same data as tables. The SEC asks every program to name itself with a
contact email (SEC_USER_AGENT in .env) and to stay under 10 requests a second."""
import hashlib
import json
import shutil
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa

from engine import config

BULK = {
    "companyfacts": "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip",
    "submissions": "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip",
}
MIN_FREE_GB = 20
BATCH = 500_000
_last_request = 0.0

FACTS = pa.schema([("cik", pa.int32()), ("taxonomy", pa.string()), ("tag", pa.string()), ("unit", pa.string()),
                   ("period_start", pa.string()), ("period_end", pa.string()), ("val", pa.float64()),
                   ("accn", pa.string()), ("fy", pa.int32()), ("fp", pa.string()), ("form", pa.string()),
                   ("filed", pa.string()), ("frame", pa.string())])
TAGS = pa.schema([("taxonomy", pa.string()), ("tag", pa.string()), ("label", pa.string()), ("description", pa.string())])
COMPANIES = pa.schema([("cik", pa.int32()), ("name", pa.string()), ("tickers", pa.list_(pa.string())),
                       ("exchanges", pa.list_(pa.string())), ("sic", pa.string()), ("sic_description", pa.string()),
                       ("category", pa.string()), ("fiscal_year_end", pa.string()),
                       ("state_of_incorporation", pa.string()), ("entity_type", pa.string()), ("header", pa.string())])
# Field in the SEC's filing lists, and its column in raw.sec_filings
FILING_FIELDS = {"accessionNumber": ("accession_number", pa.string()), "filingDate": ("filing_date", pa.string()),
                 "reportDate": ("report_date", pa.string()), "acceptanceDateTime": ("acceptance_datetime", pa.string()),
                 "act": ("act", pa.string()), "form": ("form", pa.string()), "fileNumber": ("file_number", pa.string()),
                 "filmNumber": ("film_number", pa.string()), "items": ("items", pa.string()), "size": ("size", pa.int64()),
                 "isXBRL": ("is_xbrl", pa.int8()), "isInlineXBRL": ("is_inline_xbrl", pa.int8()),
                 "primaryDocument": ("primary_document", pa.string()),
                 "primaryDocDescription": ("primary_doc_description", pa.string())}
FILINGS = pa.schema([("cik", pa.int32())] + list(FILING_FIELDS.values()))


def user_agent() -> str:
    agent = config.setting("SEC_USER_AGENT")
    if not agent:
        raise RuntimeError("Set SEC_USER_AGENT in .env to a name and a contact email. The SEC requires it.")
    return agent


def download(url: str, dest: Path) -> None:
    """Save one file exactly as received, beside a note of where and when it came from. Never overwrites."""
    global _last_request
    if dest.exists():
        raise FileExistsError(dest)
    time.sleep(max(0.0, _last_request + 0.1 - time.monotonic()))
    _last_request = time.monotonic()
    dest.parent.mkdir(parents=True, exist_ok=True)
    part, digest = dest.with_name(dest.name + ".part"), hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": user_agent()})
    with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
        while chunk := response.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
        last_modified = response.headers.get("Last-Modified")
    part.rename(dest)
    note = {"url": url, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "bytes": dest.stat().st_size, "sha256": digest.hexdigest(), "last_modified": last_modified}
    dest.with_name(dest.name + ".json").write_text(json.dumps(note, indent=2) + "\n")


def pull_bulk() -> Path:
    """Download both bulk files into a new folder for this pull, after checking the disk has room."""
    root = config.raw_dir("sec") / "bulk"
    root.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(root).free / 1e9
    if free_gb < MIN_FREE_GB:
        raise RuntimeError(f"Only {free_gb:.0f} GB free. The SEC history needs {MIN_FREE_GB} GB.")
    folder = root / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for name, url in BULK.items():
        print(f"downloading {url}", flush=True)
        download(url, folder / f"{name}.zip")
    return folder


def latest_bulk() -> Path:
    pulls = [p for p in sorted((config.raw_dir("sec") / "bulk").glob("*"))
             if all((p / f"{name}.zip.json").exists() for name in BULK)]
    if not pulls:
        raise RuntimeError("No complete SEC bulk pull yet. Run: docker compose run --rm engine sec-history")
    return pulls[-1]


def load_bulk(con: duckdb.DuckDBPyConnection, folder: Path) -> None:
    """Rebuild the raw SEC tables from one bulk pull."""
    con.execute("create schema if not exists raw")
    facts, submissions = folder / "companyfacts.zip", folder / "submissions.zip"
    load_companyfacts(con, facts, _fetched_at(facts))
    ciks = {cik for (cik,) in con.execute("select distinct cik from raw.sec_facts").fetchall()}
    load_submissions(con, submissions, _fetched_at(submissions), ciks)
    for table in ("sec_companies", "sec_filings", "sec_facts", "sec_tags"):
        print(f"raw.{table}  {con.execute(f'select count(*) from raw.{table}').fetchone()[0]:,} rows", flush=True)


def load_companyfacts(con: duckdb.DuckDBPyConnection, path: Path, fetched_at: datetime) -> None:
    """Every number each company reported, one row per number per filing it appeared in.
    A restated number appears again under the later filing, so both versions are kept."""
    con.execute("""create or replace table raw.sec_facts (
        cik integer, taxonomy varchar, tag varchar, unit varchar, period_start date, period_end date, val double,
        accn varchar, fy integer, fp varchar, form varchar, filed date, frame varchar, fetched_at timestamptz)""")
    insert = """insert into raw.sec_facts select cik, taxonomy, tag, unit, period_start::date, period_end::date, val,
                accn, fy, fp, form, filed::date, frame, $fetched_at from batch"""
    labels, rows = {}, []
    with zipfile.ZipFile(path) as z:
        for n, member in enumerate(z.namelist(), 1):
            doc = json.loads(z.read(member))
            cik = int(Path(member).stem[3:])  # the file name is reliable. Inside, some files write it as text
            for taxonomy, concepts in (doc.get("facts") or {}).items():
                for tag, concept in concepts.items():
                    labels.setdefault((taxonomy, tag), (concept.get("label"), concept.get("description")))
                    for unit, entries in concept.get("units", {}).items():
                        rows.extend((cik, taxonomy, tag, unit, e.get("start"), e.get("end"), e.get("val"), e.get("accn"),
                                     e.get("fy"), e.get("fp"), e.get("form"), e.get("filed"), e.get("frame"))
                                    for e in entries)
            if len(rows) >= BATCH:
                _insert(con, insert, FACTS, rows, fetched_at)
                rows = []
            if n % 2000 == 0:
                print(f"  numbers: {n:,} companies read", flush=True)
    _insert(con, insert, FACTS, rows, fetched_at)
    con.execute("create or replace table raw.sec_tags (taxonomy varchar, tag varchar, label varchar, description varchar)")
    _insert(con, "insert into raw.sec_tags select * from batch", TAGS, [(*k, *v) for k, v in labels.items()])


def load_submissions(con: duckdb.DuckDBPyConnection, path: Path, fetched_at: datetime, ciks: set[int]) -> None:
    """Who each company is, and every filing it made with the time the SEC accepted it.
    Only companies that reported numbers are loaded. The acceptance time stays exactly as received.
    It is true UTC: on 2026-11-03 it matched the filing headers, which give the same moment in US Eastern,
    for a winter and a summer filing."""
    con.execute("""create or replace table raw.sec_companies (
        cik integer, name varchar, tickers varchar[], exchanges varchar[], sic varchar, sic_description varchar,
        category varchar, fiscal_year_end varchar, state_of_incorporation varchar, entity_type varchar, header json,
        fetched_at timestamptz)""")
    con.execute("""create or replace table raw.sec_filings (
        cik integer, accession_number varchar, filing_date date, report_date date, acceptance_datetime varchar,
        act varchar, form varchar, file_number varchar, film_number varchar, items varchar, size bigint,
        is_xbrl boolean, is_inline_xbrl boolean, primary_document varchar, primary_doc_description varchar,
        fetched_at timestamptz)""")
    insert = """insert into raw.sec_filings select cik, accession_number, filing_date::date,
                nullif(report_date, '')::date, acceptance_datetime, act, form, file_number, film_number, items, size,
                is_xbrl::boolean, is_inline_xbrl::boolean, primary_document, primary_doc_description, $fetched_at
                from batch"""
    companies, filings = [], []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for n, cik in enumerate(sorted(ciks), 1):
            member = f"CIK{cik:010d}.json"
            if member not in names:
                continue
            doc = json.loads(z.read(member))
            header = {k: v for k, v in doc.items() if k != "filings"}
            companies.append((cik, doc.get("name"), doc.get("tickers"), doc.get("exchanges"), doc.get("sic"),
                              doc.get("sicDescription"), doc.get("category"), doc.get("fiscalYearEnd"),
                              doc.get("stateOfIncorporation"), doc.get("entityType"), json.dumps(header)))
            pages = [doc["filings"]["recent"]] + [json.loads(z.read(f["name"]))
                                                  for f in doc["filings"].get("files", []) if f["name"] in names]
            for page in pages:
                count = len(page.get("accessionNumber", []))
                filings.extend(zip([cik] * count, *(page.get(field) or [None] * count for field in FILING_FIELDS)))
            if len(filings) >= BATCH:
                _insert(con, insert, FILINGS, filings, fetched_at)
                filings = []
            if n % 2000 == 0:
                print(f"  filings: {n:,} companies read", flush=True)
    _insert(con, insert, FILINGS, filings, fetched_at)
    _insert(con, """insert into raw.sec_companies select cik, name, tickers, exchanges, sic, sic_description, category,
                    fiscal_year_end, state_of_incorporation, entity_type, header::json, $fetched_at from batch""",
            COMPANIES, companies, fetched_at)


def _fetched_at(path: Path) -> datetime:
    return datetime.fromisoformat(json.loads(path.with_name(path.name + ".json").read_text())["fetched_at"])


def _floats(values) -> list:
    """Arrow refuses whole numbers too large to store exactly, such as a reported 10**18. Round them like any other."""
    return [v if v is None or type(v) is float else float(v) for v in values]


def _ints(values) -> list:
    """Some files write whole numbers as text, such as "0000033934". Read them as numbers."""
    return [v if v is None or type(v) is int else int(v) for v in values]


def _insert(con: duckdb.DuckDBPyConnection, sql: str, schema: pa.Schema, rows: list, fetched_at: datetime = None) -> None:
    if not rows:
        return
    columns = [pa.array(_floats(values) if pa.types.is_floating(field.type) else
                        _ints(values) if pa.types.is_integer(field.type) else values, type=field.type)
               for values, field in zip(zip(*rows), schema)]
    con.register("batch", pa.Table.from_arrays(columns, schema=schema))
    con.execute(sql, {"fetched_at": fetched_at} if "$fetched_at" in sql else None)
    con.unregister("batch")
