"""The SEC's data: each download kept as received, every reported number loaded, and each filing once."""

import gzip
import json
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from unittest.mock import ANY

import duckdb
import pytest

from engine import clean, config, old_pages, sec

FETCHED = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
ACME = "0000000001-24-000001"


def _zip(path, files: dict):
    with zipfile.ZipFile(path, "w") as z:
        for name, doc in files.items():
            z.writestr(name, json.dumps(doc))
    return path


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("create schema raw")
    return con


def test_the_sec_needs_a_name_and_email(monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    with pytest.raises(RuntimeError, match="SEC_USER_AGENT"):
        sec.user_agent()


def test_a_download_is_kept_as_received_and_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "Test test@example.com")
    source = tmp_path / "source.zip"
    source.write_bytes(b"as received")
    dest = tmp_path / "pull" / "file.zip"
    sec.download(source.as_uri(), dest)
    assert dest.read_bytes() == b"as received"
    note = json.loads((tmp_path / "pull" / "file.zip.json").read_text())
    assert note["bytes"] == 11 and len(note["sha256"]) == 64 and note["fetched_at"]
    with pytest.raises(FileExistsError):
        sec.download(source.as_uri(), dest)


def test_every_reported_number_lands_and_a_restatement_keeps_both(tmp_path, con):
    revenue = [
        {
            "start": "2024-01-01",
            "end": "2024-03-31",
            "val": 100,
            "accn": ACME,
            "fy": 2024,
            "fp": "Q1",
            "form": "10-Q",
            "filed": "2024-05-01",
            "frame": "CY2024Q1",
        },
        {
            "start": "2024-01-01",
            "end": "2024-03-31",
            "val": 90,
            "accn": "0000000001-24-000009",
            "fy": 2024,
            "fp": "Q1",
            "form": "10-Q/A",
            "filed": "2024-08-01",
        },
    ]
    assets = [
        {"end": "2024-03-31", "val": 5000, "accn": ACME, "fy": 2024, "fp": "Q1", "form": "10-Q", "filed": "2024-05-01"},
        {
            "end": "2023-12-31",
            "val": 10**18,
            "accn": ACME,
            "fy": 2024,
            "fp": "Q1",
            "form": "10-Q",
            "filed": "2024-05-01",
        },
    ]
    path = _zip(
        tmp_path / "companyfacts.zip",
        {
            "CIK0000000001.json": {
                "cik": 1,
                "entityName": "Acme",
                "facts": {
                    "us-gaap": {
                        "Revenues": {"label": "Revenues", "description": "Sales.", "units": {"USD": revenue}},
                        "Assets": {"label": "Assets", "description": "Total assets.", "units": {"USD": assets}},
                    }
                },
            }
        },
    )
    sec.load_companyfacts(con, path, FETCHED)
    rows = con.execute(
        "select tag, period_start, val, form, filed from raw.sec_facts order by tag, filed, val"
    ).fetchall()
    assert [(tag, val, form) for tag, _, val, form, _ in rows] == [
        ("Assets", 5000, "10-Q"),
        ("Assets", 1e18, "10-Q"),
        ("Revenues", 100, "10-Q"),
        ("Revenues", 90, "10-Q/A"),
    ]
    assert rows[0][1] is None and rows[1][4] == date(2024, 5, 1)
    assert con.execute("select count(*) from raw.sec_tags").fetchone() == (2,)
    assert con.execute("select distinct epoch(fetched_at) from raw.sec_facts").fetchall() == [(FETCHED.timestamp(),)]


def test_filings_load_for_companies_with_numbers_and_keep_the_acceptance_time(tmp_path, con):
    recent = {
        "accessionNumber": [ACME],
        "filingDate": ["2024-05-01"],
        "reportDate": ["2024-03-31"],
        "acceptanceDateTime": ["2024-05-01T16:05:00.000Z"],
        "form": ["10-Q"],
        "size": [1234],
        "isXBRL": [1],
    }
    older = {
        "accessionNumber": ["0000000001-10-000001"],
        "filingDate": ["2010-05-01"],
        "reportDate": [""],
        "acceptanceDateTime": ["2010-05-01T09:00:00.000Z"],
        "form": ["10-Q"],
        "isXBRL": [0],
    }
    path = _zip(
        tmp_path / "submissions.zip",
        {
            "CIK0000000001.json": {
                "cik": "1",
                "name": "Acme",
                "tickers": ["ACME"],
                "exchanges": ["NYSE"],
                "filings": {"recent": recent, "files": [{"name": "CIK0000000001-submissions-001.json"}]},
            },
            "CIK0000000001-submissions-001.json": older,
            "CIK0000000002.json": {"cik": "2", "name": "No numbers", "filings": {"recent": recent, "files": []}},
        },
    )
    sec.load_submissions(con, path, FETCHED, {1})
    assert con.execute("select name, tickers from raw.sec_companies").fetchall() == [("Acme", ["ACME"])]
    assert con.execute(
        "select accession_number, report_date, acceptance_datetime, is_xbrl from raw.sec_filings order by 1"
    ).fetchall() == [
        ("0000000001-10-000001", None, "2010-05-01T09:00:00.000Z", False),
        (ACME, date(2024, 3, 31), "2024-05-01T16:05:00.000Z", True),
    ]


def test_a_filing_the_sec_lists_on_two_of_its_pages_loads_once(tmp_path, con):
    page = lambda *numbers: {  # noqa: E731
        "accessionNumber": list(numbers),
        "filingDate": ["1995-05-09"] * len(numbers),
        "acceptanceDateTime": ["1995-05-09T04:00:00.000Z"] * len(numbers),
        "form": ["10-Q"] * len(numbers),
    }
    files = [{"name": "CIK0000000001-submissions-001.json"}, {"name": "CIK0000000001-submissions-002.json"}]
    path = _zip(
        tmp_path / "submissions.zip",
        {
            "CIK0000000001.json": {"name": "Acme", "filings": {"recent": page("a"), "files": files}},
            "CIK0000000001-submissions-001.json": page("b", "c"),
            "CIK0000000001-submissions-002.json": page("c", "d"),  # c again: the pages overlap
        },
    )
    sec.load_submissions(con, path, FETCHED, {1})
    assert con.execute("select accession_number from raw.sec_filings order by 1").fetchall() == [
        ("a",),
        ("b",),
        ("c",),
        ("d",),
    ]


def test_a_filing_held_twice_is_kept_once(con):
    con.execute(f"create table raw.sec_filings ({sec.TABLES['sec_filings']})")
    con.execute(
        """insert into raw.sec_filings (cik, accession_number, form, fetched_at) values
           (1, 'a', '10-Q', now()), (1, 'a', '10-Q', now()), (1, 'b', '10-K', now()), (2, 'a', '10-Q', now())"""
    )
    assert sec.each_filing_once(con) == 1
    assert con.execute("select cik, accession_number, form from raw.sec_filings order by 1, 2").fetchall() == [
        (1, "a", "10-Q"),
        (1, "b", "10-K"),
        (2, "a", "10-Q"),  # another company's filing under the same number is its own
    ]
    assert sec.each_filing_once(con) == 0  # nothing left to drop


def test_only_companies_that_filed_a_report_are_fetched():
    day_list = (
        "CIK|Company Name|Form Type|Date Filed|File Name\n-----\n"
        "1|A|10-Q|20261102|x\n2|B|424B2|20261102|y\n3|C|10-K/A|20261102|z\n1|A|8-K|20261102|w\n"
    )
    assert sec.reporting_companies(day_list) == [1, 3]


def test_a_day_s_co_filers_are_the_other_companies_on_a_report_one_of_ours_filed():
    # a report filed by several companies at once is listed under each of them, with one accession number
    day_list = (
        "CIK|Company Name|Form Type|Date Filed|File Name\n-----\n"
        "1|Parent|10-Q|20261102|edgar/data/1/0000000001-26-000001.txt\n"
        "2|Subsidiary|10-Q|20261102|edgar/data/2/0000000001-26-000001.txt\n"
        "3|Other|10-Q|20261102|edgar/data/3/0000000003-26-000001.txt\n"
        "4|Lender|8-K|20261102|edgar/data/4/0000000001-26-000002.txt\n"
        "1|Parent|8-K|20261102|edgar/data/1/0000000001-26-000002.txt\n"
    )
    assert sec.joint_filers(day_list, {1}) == {2: {"0000000001-26-000001"}}  # an 8-K filed together is no report
    assert sec.joint_filers(day_list, {1, 2}) == {}
    assert sec.joint_filers(day_list, {3}) == {}
    assert sec.joint_filers(day_list, None) == {}  # every company is fetched anyway
    assert sec.reporting_companies(day_list) == [1, 2, 3]


def test_a_co_filer_keeps_only_the_reports_it_files_with_a_member(tmp_path, con):
    for table in ("sec_facts", "sec_tags", "sec_companies", "sec_filings"):
        con.execute(f"create table raw.{table} ({sec.TABLES[table]})")
    joint, own = "0000000001-26-000002", "0000000002-26-000001"
    day = tmp_path / "20261102"
    files = {
        "companyfacts/CIK0000000002.json.gz": {
            "facts": {"us-gaap": {"Revenues": {"units": {"USD": [_revenue(joint, 101), _revenue(own, 7)]}}}}
        },
        "submissions/CIK0000000002.json.gz": {"name": "Subsidiary", "filings": {"recent": _filings(joint, own)}},
    }
    _write_day(day, files)
    sec.load_day(con, day, date(2026, 11, 2), {1})  # not a co-filer that day: nothing of it
    assert con.execute("select count(*) from raw.sec_companies").fetchone() == (0,)
    for _ in range(2):
        sec.load_day(con, day, date(2026, 11, 2), {1}, {2: {joint}})
        assert con.execute("select cik, accn, val from raw.sec_facts").fetchall() == [(2, joint, 101)]
        assert con.execute("select cik, accession_number from raw.sec_filings").fetchall() == [(2, joint)]
        assert con.execute("select cik, name from raw.sec_companies").fetchall() == [(2, "Subsidiary")]


def _write_day(day, files: dict) -> None:
    """A day's fetched files, each with its note."""
    for name, doc in files.items():
        (day / name).parent.mkdir(parents=True, exist_ok=True)
        (day / name).write_bytes(gzip.compress(json.dumps(doc).encode()))
    (day / "notes.jsonl").write_text(
        "".join(json.dumps({"file": name, "fetched_at": "2026-11-03T06:00:00+00:00"}) + "\n" for name in files)
    )


def test_a_daily_file_is_kept_compressed_with_its_note_on_the_day_list(tmp_path, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "Test test@example.com")
    source = tmp_path / "source.json"
    source.write_bytes(b'{"a": 1}')
    day = tmp_path / "day"
    sec.download(source.as_uri(), day / "companyfacts" / "CIK0000000001.json.gz", day / "notes.jsonl")
    assert gzip.decompress((day / "companyfacts" / "CIK0000000001.json.gz").read_bytes()) == b'{"a": 1}'
    note = json.loads((day / "notes.jsonl").read_text())
    assert note["file"] == "companyfacts/CIK0000000001.json.gz" and note["bytes"] == 8


def _revenue(accn, val):
    return {
        "start": "2026-07-01",
        "end": "2026-09-30",
        "val": val,
        "accn": accn,
        "fy": 2026,
        "fp": "Q3",
        "form": "10-Q",
        "filed": "2026-11-02",
    }


def _filings(*accns):
    return {
        "accessionNumber": list(accns),
        "form": ["10-Q"] * len(accns),
        "filingDate": ["2026-11-02"] * len(accns),
        "acceptanceDateTime": ["2026-11-02T21:00:00.000Z"] * len(accns),
    }


def test_a_daily_load_adds_only_what_is_new_and_twice_adds_nothing_twice(tmp_path, con):
    old = "0000000001-26-000001"
    sec.load_companyfacts(
        con,
        _zip(
            tmp_path / "companyfacts.zip",
            {"CIK0000000001.json": {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [_revenue(old, 100)]}}}}}},
        ),
        FETCHED,
    )
    sec.load_submissions(
        con,
        _zip(
            tmp_path / "submissions.zip",
            {"CIK0000000001.json": {"name": "Acme", "filings": {"recent": _filings(old), "files": []}}},
        ),
        FETCHED,
        {1},
    )

    day = tmp_path / "20261102"
    files = {
        "companyfacts/CIK0000000001.json.gz": {
            "facts": {
                "us-gaap": {"Revenues": {"units": {"USD": [_revenue(old, 100), _revenue("0000000001-26-000002", 101)]}}}
            }
        },
        "submissions/CIK0000000001.json.gz": {
            "name": "Acme Corp",
            "filings": {"recent": _filings(old, "0000000001-26-000002")},
        },
        "companyfacts/CIK0000000002.json.gz": {
            "facts": {
                "dei": {
                    "EntityCommonStockSharesOutstanding": {
                        "units": {
                            "shares": [{"end": "2026-10-31", "val": 7, "accn": "0000000002-26-000001", "form": "10-Q"}]
                        }
                    }
                }
            }
        },
        "submissions/CIK0000000002.json.gz": {"name": "Newco", "filings": {"recent": _filings("0000000002-26-000001")}},
    }
    for name, doc in files.items():
        (day / name).parent.mkdir(parents=True, exist_ok=True)
        (day / name).write_bytes(gzip.compress(json.dumps(doc).encode()))
    (day / "notes.jsonl").write_text(
        "".join(json.dumps({"file": name, "fetched_at": "2026-11-03T06:00:00+00:00"}) + "\n" for name in files)
    )
    for _ in range(2):
        sec.load_day(con, day, date(2026, 11, 2))
        assert con.execute("select cik, accn, val from raw.sec_facts order by 1, 2").fetchall() == [
            (1, old, 100),
            (1, "0000000001-26-000002", 101),
            (2, "0000000002-26-000001", 7),
        ]
        assert con.execute("select count(*) from raw.sec_filings").fetchone() == (3,)
        assert con.execute("select cik, name from raw.sec_companies order by 1").fetchall() == [
            (1, "Acme Corp"),
            (2, "Newco"),
        ]
        assert con.execute("select count(*) from raw.sec_tags").fetchone() == (2,)
    assert con.execute("select count(*) from raw.sec_daily").fetchone() == (2,)


def _net_income(tmp_path, con, *copies):
    """Load one company's net income for the first quarter of 2024, one copy per (accession number, form, value)."""
    entries = [
        {"start": "2024-01-01", "end": "2024-03-31", "val": val, "accn": accn, "fy": 2024, "fp": "Q1", "form": form,
         "filed": "2024-05-01"}
        for accn, form, val in copies
    ]  # fmt: skip
    facts = {"cik": 1, "facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": entries}}}}}
    sec.load_companyfacts(con, _zip(tmp_path / "companyfacts.zip", {"CIK0000000001.json": facts}), FETCHED)
    recent = {
        "accessionNumber": [accn for accn, _, _ in copies],
        "filingDate": ["2024-05-01"] * len(copies),
        "acceptanceDateTime": ["2024-05-01T16:05:00.000Z"] * len(copies),
        "form": [form for _, form, _ in copies],
        "primaryDocument": [f"{accn}.htm" for accn, _, _ in copies],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})


def test_the_pages_read_are_those_of_reports_that_gave_net_income_with_both_signs(tmp_path, con):
    # Durata's annual report gave its first quarter of 2012 as 8,257,510 above zero, its next quarterly report below
    _net_income(tmp_path, con, ("A", "10-K", 8_257_510), ("B", "10-Q", -8_257_510), ("C", "10-Q", 8_257_510))
    assert sec.pages_to_read(con) == [(1, "A", "A.htm"), (1, "B", "B.htm"), (1, "C", "C.htm")]


def test_no_page_is_read_for_a_real_change_of_size_or_a_figure_given_one_way(tmp_path, con):
    _net_income(tmp_path, con, ("A", "10-K", 8_257_510), ("B", "10-Q", -5_000_000), ("C", "8-K", -8_257_510))
    assert sec.pages_to_read(con) == []


def test_each_page_is_fetched_once_kept_as_received_and_its_lines_kept_word_for_word(tmp_path, con, monkeypatch):
    _net_income(tmp_path, con, ("A", "10-K", 8_257_510), ("B", "10-Q", -8_257_510))
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    page = "<table><tr><td>Net loss</td><td>$</td><td>(8,257,510</td><td>)</td></tr></table>"
    asked = []

    def fake(url, dest, notes=None, opener=None):
        asked.append(url)
        if url.endswith("B.htm"):
            raise sec.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        dest.parent.mkdir(parents=True)
        dest.write_bytes(gzip.compress(page.encode()))
        dest.with_name(dest.name + ".json").write_text(json.dumps({"fetched_at": "2026-12-01T12:00:00+00:00"}))

    monkeypatch.setattr(sec, "download", fake)
    assert sec.pull_pages(con) == 1
    assert asked == [
        "https://www.sec.gov/Archives/edgar/data/1/A/A.htm",
        "https://www.sec.gov/Archives/edgar/data/1/B/B.htm",
    ]
    assert con.execute(
        "select accession_number, line, kind, text from raw.sec_page_lines order by 1, 2"
    ).fetchall() == [
        ("A", 0, "page", None),
        ("A", 1, "row", "Net loss | $ | (8,257,510 | )"),
        ("B", 0, "missing", None),
    ]
    assert sec.pages_to_read(con) == []  # read, or noted as not at the SEC: never asked for again
    assert (tmp_path / "data" / "raw" / "sec" / "pages" / "A" / "A.htm.gz").exists()


DATA_FILE = b"""<?xml version="1.0" encoding="utf-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
  xmlns:us-gaap="http://fasb.org/us-gaap/2024" xmlns:dei="http://xbrl.sec.gov/dei/2024">
  <xbrli:context id="h1"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-06-30</xbrli:endDate>
    </xbrli:period></xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <dei:DocumentFiscalYearFocus contextRef="h1">2024</dei:DocumentFiscalYearFocus>
  <dei:DocumentFiscalPeriodFocus contextRef="h1">Q2</dei:DocumentFiscalPeriodFocus>
  <us-gaap:Revenues contextRef="h1" unitRef="usd" decimals="-3">210000</us-gaap:Revenues>
</xbrli:xbrl>"""


def _reports(tmp_path, con):
    """Acme's reports: A's figures are in the SEC's tables. B and C came with a data file and the tables hold none of
    their figures. D came with none, E is dated the day A is, F is no report, and G was filed before 2012."""
    entries = [{"start": "2024-01-01", "end": "2024-03-31", "val": 100, "accn": "A", "fy": 2024, "fp": "Q1",
                "form": "10-Q", "filed": "2024-05-01"}]  # fmt: skip
    facts = {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": {"USD": entries}}}}}
    sec.load_companyfacts(con, _zip(tmp_path / "companyfacts.zip", {"CIK0000000001.json": facts}), FETCHED)
    reports = [  # accession number, form, report date, filed, a data file, one made from an inline page
        ("A", "10-Q", "2024-03-31", "2024-05-01", 1, 0),
        ("B", "10-Q", "2024-06-30", "2024-08-01", 1, 1),
        ("C", "10-K", "2024-12-31", "2025-02-15", 1, 0),
        ("D", "10-Q", "2024-09-30", "2024-11-01", 0, 0),
        ("E", "10-Q/A", "2024-03-31", "2024-06-01", 1, 0),
        ("F", "8-K", "2024-07-15", "2024-07-15", 1, 1),
        ("G", "10-Q", "2011-06-30", "2011-08-18", 1, 0),
    ]
    recent = {
        "accessionNumber": [r[0] for r in reports],
        "form": [r[1] for r in reports],
        "reportDate": [r[2] for r in reports],
        "filingDate": [r[3] for r in reports],
        "acceptanceDateTime": [f"{r[3]}T20:00:00.000Z" for r in reports],
        "isXBRL": [r[4] for r in reports],
        "isInlineXBRL": [r[5] for r in reports],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})


def test_a_data_file_is_read_for_a_report_the_sec_s_tables_hold_none_of_and_no_other_report_dates(tmp_path, con):
    _reports(tmp_path, con)
    assert sec.files_to_read(con) == [(1, "B", "10-Q", date(2024, 8, 1)), (1, "C", "10-K", date(2025, 2, 15))]


def test_each_data_file_is_fetched_once_kept_as_received_and_its_figures_kept(tmp_path, con, monkeypatch):
    _reports(tmp_path, con)
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    listing = {"directory": {"item": [{"name": n} for n in ("b.htm", "b_htm.xml", "b.xsd", "b_cal.xml")]}}
    asked = []

    def fake(url, dest, notes=None, opener=None):
        asked.append(url)
        if "/C/" in url:
            raise sec.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(gzip.compress(json.dumps(listing).encode() if url.endswith("index.json") else DATA_FILE))
        dest.with_name(dest.name + ".json").write_text(json.dumps({"fetched_at": "2026-12-22T12:00:00+00:00"}))

    monkeypatch.setattr(sec, "download", fake)
    assert sec.pull_files(con) == 1
    assert sorted(asked) == [  # fetched at once, in any order
        "https://www.sec.gov/Archives/edgar/data/1/B/b_htm.xml",
        "https://www.sec.gov/Archives/edgar/data/1/B/index.json",
        "https://www.sec.gov/Archives/edgar/data/1/C/index.json",
    ]
    assert con.execute(
        "select accession_number, document, tag, period_start::varchar, period_end::varchar, val, fy, fp, form, "
        "filed::varchar from raw.sec_file_facts order by 1, tag nulls first"
    ).fetchall() == [
        ("B", "b_htm.xml", None, None, None, None, 2024, "Q2", "10-Q", "2024-08-01"),  # it was read
        ("B", "b_htm.xml", "Revenues", "2024-01-01", "2024-06-30", 210_000.0, 2024, "Q2", "10-Q", "2024-08-01"),
        ("C", None, None, None, None, None, None, None, "10-K", "2025-02-15"),  # none at the SEC
    ]
    assert sec.files_to_read(con) == []  # read, or noted as not at the SEC: never asked for again
    assert (tmp_path / "data" / "raw" / "sec" / "files" / "B" / "b_htm.xml.gz").exists()


def test_a_data_file_the_sec_is_too_busy_to_send_waits_for_the_next_run(tmp_path, con, monkeypatch):
    _reports(tmp_path, con)
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")

    def busy(url, dest, notes=None, opener=None):
        raise sec.urllib.error.HTTPError(url, 504, "Gateway Time-out", {}, None)

    monkeypatch.setattr(sec, "download", busy)
    assert sec.pull_files(con) == 0
    assert con.execute("select count(*) from raw.sec_file_facts").fetchone() == (0,)  # nothing noted as read
    assert [accn for _, accn, _, _ in sec.files_to_read(con)] == ["B", "C"]  # so both are asked for again


RETAINED_FILE = b"""<?xml version="1.0" encoding="utf-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
  xmlns:us-gaap="http://fasb.org/us-gaap/2024" xmlns:dei="http://xbrl.sec.gov/dei/2024"
  xmlns:acme="http://acme.example/20240630">
  <xbrli:context id="now"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:instant>2024-06-30</xbrli:instant></xbrli:period></xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <dei:DocumentFiscalYearFocus contextRef="now">2024</dei:DocumentFiscalYearFocus>
  <dei:DocumentFiscalPeriodFocus contextRef="now">Q2</dei:DocumentFiscalPeriodFocus>
  <us-gaap:StockholdersEquity contextRef="now" unitRef="usd" decimals="-3">900000</us-gaap:StockholdersEquity>
  <acme:RetainedEarningsAccumulatedDeficitIncludingOtherIncome contextRef="now" unitRef="usd" decimals="-3">-41000
  </acme:RetainedEarningsAccumulatedDeficitIncludingOtherIncome>
</xbrli:xbrl>"""


def _balance_sheets(tmp_path, con, more=None):
    """Acme's reports for each quarter end from March 2024 to March 2025, A to E, each with its balance sheet in the
    SEC's tables: equity and retained earnings in A and D, equity alone in B and E, total assets alone in C. more: other
    lines, by name."""
    reports = [  # accession number, form, report date, filed, its lines
        ("A", "10-Q", "2024-03-31", "2024-05-01", ("StockholdersEquity", "RetainedEarningsAccumulatedDeficit")),
        ("B", "10-Q", "2024-06-30", "2024-08-01", ("StockholdersEquity",)),
        ("C", "10-Q", "2024-09-30", "2024-11-01", ("Assets",)),
        ("D", "10-K", "2024-12-31", "2025-02-15", ("StockholdersEquity", "RetainedEarningsAccumulatedDeficit")),
        ("E", "10-Q", "2025-03-31", "2025-05-01", ("StockholdersEquity",)),
    ]
    lines = {}
    for accn, form, day, filed, tags in reports:
        for tag in tags:
            lines.setdefault(tag, []).append({"end": day, "val": 100, "accn": accn, "form": form, "filed": filed})
    sheets = {tag: {"units": {"USD": rows}} for tag, rows in lines.items()}
    facts = {"cik": 1, "facts": {"us-gaap": sheets | (more or {})}}
    sec.load_companyfacts(con, _zip(tmp_path / "companyfacts.zip", {"CIK0000000001.json": facts}), FETCHED)
    recent = {
        "accessionNumber": [r[0] for r in reports],
        "form": [r[1] for r in reports],
        "reportDate": [r[2] for r in reports],
        "filingDate": [r[3] for r in reports],
        "acceptanceDateTime": [f"{r[3]}T20:00:00.000Z" for r in reports],
        "isXBRL": [1] * len(reports),
        "isInlineXBRL": [1] * len(reports),
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})


def test_a_report_whose_balance_sheet_gives_equity_and_no_retained_earnings_between_two_that_give_it_is_read(
    tmp_path, con
):
    _balance_sheets(tmp_path, con)
    # not C, whose balance sheet gives no equity, nor E, after the last that gives retained earnings
    assert sec.retained_files_to_read(con) == [(1, "B", "10-Q", date(2024, 8, 1))]


def test_its_data_file_is_fetched_once_and_only_its_retained_earnings_under_the_company_s_own_name_kept(
    tmp_path, con, monkeypatch
):
    _balance_sheets(tmp_path, con)
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    listing = {"directory": {"item": [{"name": n} for n in ("b.htm", "b_htm.xml", "b.xsd", "b_cal.xml")]}}
    asked = []

    def fake(url, dest, notes=None, opener=None):
        asked.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(gzip.compress(json.dumps(listing).encode() if url.endswith("index.json") else RETAINED_FILE))
        dest.with_name(dest.name + ".json").write_text(json.dumps({"fetched_at": "2026-12-26T12:00:00+00:00"}))

    monkeypatch.setattr(sec, "download", fake)
    assert sec.pull_files(con) == 1
    assert asked == [
        "https://www.sec.gov/Archives/edgar/data/1/B/index.json",
        "https://www.sec.gov/Archives/edgar/data/1/B/b_htm.xml",
    ]
    assert con.execute(
        "select accession_number, document, taxonomy, tag, period_start, period_end::varchar, val, fy, fp, form "
        "from raw.sec_file_facts order by tag nulls first"
    ).fetchall() == [
        ("B", "b_htm.xml", None, None, None, None, None, 2024, "Q2", "10-Q"),  # it was read
        ("B", "b_htm.xml", "acme", "RetainedEarningsAccumulatedDeficitIncludingOtherIncome", None, "2024-06-30",
         -41_000.0, 2024, "Q2", "10-Q"),
    ]  # fmt: skip
    assert sec.retained_files_to_read(con) == [] and sec.files_to_read(con) == []  # never asked for again


def test_equity_s_names_are_those_the_clean_layer_reads():
    assert [f"us-gaap:{name}" for name in sec.EQUITY] == clean.CONCEPTS["equity"][2]


def _per_share(tmp_path, con):
    """Acme's reports, A to F, each with its income statement's per share lines in the SEC's tables."""
    reports = [  # accession number, form, report date, filed, its lines: name, unit, period start, value
        ("A", "10-Q", "2024-03-31", "2024-05-01", [("EarningsPerShareBasic", "USD/shares", "2024-01-01", 0.5)]),
        ("B", "10-Q", "2024-06-30", "2024-08-01", [
            ("EarningsPerShareBasic", "USD/shares", "2024-04-01", 0.5),
            ("EarningsPerShareBasic", "USD/shares", "2024-01-01", 1.0),
            ("WeightedAverageNumberOfSharesOutstandingBasic", "shares", "2024-01-01", 1e6)]),
        ("C", "10-Q", "2024-09-30", "2024-11-01", [("EarningsPerShareBasic", "USD/shares", "2024-01-01", 0.05)]),
        ("D", "10-K", "2024-12-31", "2025-02-15", [
            ("EarningsPerShareBasicAndDiluted", "USD/shares", "2024-01-01", 2.0),
            ("WeightedAverageNumberOfShareOutstandingBasicAndDiluted", "shares", "2024-01-01", 1e6),
            ("EarningsPerShareBasicAndDiluted", "USD/shares", "2024-10-01", 0.5)]),
        ("E", "10-Q", "2025-03-31", "2025-05-01", [
            ("EarningsPerShareBasic", "USD/shares", "2025-01-01", 1.25),
            ("WeightedAverageNumberOfSharesOutstandingBasic", "shares", "2025-01-01", 1e6),
            ("EarningsPerShareDiluted", "USD/shares", "2025-01-01", 1.2)]),
        ("F", "8-K", "2025-03-31", "2025-04-20", [("EarningsPerShareBasic", "USD/shares", "2025-01-01", 1.25)]),
    ]  # fmt: skip
    lines = {}
    for accn, form, day, filed, given in reports:
        for tag, unit, start, val in given:
            row = {"start": start, "end": day, "val": val, "accn": accn, "form": form, "filed": filed}
            lines.setdefault(tag, {"units": {}})["units"].setdefault(unit, []).append(row)
    facts = {"cik": 1, "facts": {"us-gaap": lines}}
    sec.load_companyfacts(con, _zip(tmp_path / "companyfacts.zip", {"CIK0000000001.json": facts}), FETCHED)
    recent = {
        "accessionNumber": [r[0] for r in reports],
        "form": [r[1] for r in reports],
        "reportDate": [r[2] for r in reports],
        "filingDate": [r[3] for r in reports],
        "acceptanceDateTime": [f"{r[3]}T20:00:00.000Z" for r in reports],
        "isXBRL": [1] * len(reports),
        "isInlineXBRL": [1] * len(reports),
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})


def test_a_report_whose_statements_give_an_eps_and_no_average_count_for_its_longest_period_is_read(tmp_path, con):
    _per_share(tmp_path, con)
    # A gives a basic EPS and no count, and E a diluted EPS and no diluted count. Not B nor D, whose longest period
    # gives its count: its quarter's is worked out from it. Nor C, whose EPS is too coarse to check a count, nor F,
    # which is no report
    assert sec.share_files_to_read(con) == [(1, "A", "10-Q", date(2024, 5, 1)), (1, "E", "10-Q", date(2025, 5, 1))]


SHARES_FILE = b"""<?xml version="1.0" encoding="utf-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
  xmlns:us-gaap="http://fasb.org/us-gaap/2024" xmlns:dei="http://xbrl.sec.gov/dei/2024"
  xmlns:acme="http://acme.example/20240630">
  <xbrli:context id="now"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:instant>2024-06-30</xbrli:instant></xbrli:period></xbrli:context>
  <xbrli:context id="h1"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-06-30</xbrli:endDate>
    </xbrli:period></xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <xbrli:unit id="shares"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>
  <dei:DocumentFiscalYearFocus contextRef="now">2024</dei:DocumentFiscalYearFocus>
  <dei:DocumentFiscalPeriodFocus contextRef="now">Q2</dei:DocumentFiscalPeriodFocus>
  <us-gaap:StockholdersEquity contextRef="now" unitRef="usd" decimals="-3">900000</us-gaap:StockholdersEquity>
  <acme:RetainedEarningsAccumulatedDeficitIncludingOtherIncome contextRef="now" unitRef="usd" decimals="-3">-41000
  </acme:RetainedEarningsAccumulatedDeficitIncludingOtherIncome>
  <acme:WeightedAverageNumberSharesOutstandingBasicAndDiluted contextRef="h1" unitRef="shares" decimals="0">1000000
  </acme:WeightedAverageNumberSharesOutstandingBasicAndDiluted>
  <acme:SharesUsedInComputingEarningsPerShare contextRef="h1" unitRef="shares" decimals="0">1000000
  </acme:SharesUsedInComputingEarningsPerShare>
</xbrli:xbrl>"""


def test_a_report_listed_for_retained_earnings_and_for_average_counts_is_fetched_once_and_read_for_each(
    tmp_path, con, monkeypatch
):
    eps = [{"start": "2024-01-01", "end": "2024-06-30", "val": 0.5, "accn": "B", "form": "10-Q", "filed": "2024-08-01"}]
    _balance_sheets(tmp_path, con, {"EarningsPerShareBasic": {"units": {"USD/shares": eps}}})
    assert sec.retained_files_to_read(con) == sec.share_files_to_read(con) == [(1, "B", "10-Q", date(2024, 8, 1))]
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    listing = {"directory": {"item": [{"name": n} for n in ("b.htm", "b_htm.xml", "b.xsd", "b_cal.xml")]}}
    asked = []

    def fake(url, dest, notes=None, opener=None):
        asked.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(gzip.compress(json.dumps(listing).encode() if url.endswith("index.json") else SHARES_FILE))
        dest.with_name(dest.name + ".json").write_text(json.dumps({"fetched_at": "2026-12-27T12:00:00+00:00"}))

    monkeypatch.setattr(sec, "download", fake)
    assert sec.pull_files(con) == 2
    assert asked == [
        "https://www.sec.gov/Archives/edgar/data/1/B/index.json",
        "https://www.sec.gov/Archives/edgar/data/1/B/b_htm.xml",
    ]
    assert con.execute(
        "select taxonomy, tag, period_start::varchar, period_end::varchar, val from raw.sec_file_facts "
        "order by tag nulls first, taxonomy nulls first"
    ).fetchall() == [
        (None, None, None, None, None),  # it was read for its retained earnings
        ("WeightedAv", None, None, None, None),  # and for its average counts
        ("acme", "RetainedEarningsAccumulatedDeficitIncludingOtherIncome", None, "2024-06-30", -41_000.0),
        ("acme", "WeightedAverageNumberSharesOutstandingBasicAndDiluted", "2024-01-01", "2024-06-30", 1_000_000.0),
    ]
    assert sec.retained_files_to_read(con) == sec.share_files_to_read(con) == sec.files_to_read(con) == []


def test_the_average_counts_and_eps_names_are_those_the_clean_layer_reads():
    for basis in ("basic", "diluted"):
        counts, eps = f"shares_{basis}_average", f"eps_{basis}"
        assert {f"us-gaap:{n}" for n in sec.AVERAGE_COUNTS[basis]} == {
            *clean.CONCEPTS[counts][2],
            *clean.STAND_INS[counts],
        }
        # less #323's, read only where their filing's own net income over its own count agrees: no data file is
        # fetched for them
        checked = {f"us-gaap:{n}" for n in (*clean.CONTINUING[eps], *clean.PER_UNIT_OTHER[eps])}
        assert {f"us-gaap:{n}" for n in sec.PER_SHARE[basis]} == {
            *clean.CONCEPTS[eps][2],
            *clean.STAND_INS[eps],
        } - checked


def test_requests_from_several_threads_take_turns_and_stay_spaced(monkeypatch):
    monkeypatch.setattr(sec, "SPACING", 0.02)
    monkeypatch.setenv("SEC_USER_AGENT", "Test test@example.com")
    opened = []
    monkeypatch.setattr(sec.urllib.request, "urlopen", lambda request, timeout: opened.append(request.full_url))
    begun = time.monotonic()
    with ThreadPoolExecutor(8) as threads:
        list(threads.map(sec._open, [f"https://www.sec.gov/{i}" for i in range(20)]))
    assert len(opened) == 20
    assert time.monotonic() - begun >= 19 * 0.02 - 0.005  # a request starts every SPACING at most, however many ask


OLD_PAGE = (
    "<p>ACME CORP</p><p>CONSOLIDATED STATEMENTS OF OPERATIONS</p><p>(In thousands)</p><table>"
    "<tr><td></td><td>Three Months Ended</td><td></td></tr><tr><td></td><td>September 30,</td><td></td></tr>"
    "<tr><td></td><td>2008</td><td>2007</td></tr><tr><td>Total revenue</td><td>$ 15,061</td><td>$ 13,762</td></tr>"
    "<tr><td>Net income</td><td>$ 4,373</td><td>$ 4,289</td></tr></table>"
)


def _old_page(accn, document: bytes, note=True):
    """Acme's report accn as fetched into its folder: its main document, then its note, unless the fetch stopped."""
    folder = config.old_pages_dir() / "1" / accn
    folder.mkdir(parents=True)
    (folder / "acme10q.htm.gz").write_bytes(document)
    kept = [{"type": "10-Q", "sequence": "1", "filename": "acme10q.htm", "file": "acme10q.htm.gz"}]
    if note:
        (folder / "note.json").write_text(json.dumps({"fetched_at": "2026-12-24T00:07:57+00:00", "kept": kept}))


def test_each_old_report_page_on_disk_is_read_once_and_its_core_figures_kept(tmp_path, con, monkeypatch):
    reports = [("P", "2008-09-30"), ("Q", "2008-06-30"), ("S", "2008-03-31")]
    recent = {
        "accessionNumber": [accn for accn, _ in reports],
        "form": ["10-Q"] * 3,
        "reportDate": [day for _, day in reports],
        "filingDate": ["2008-11-05"] * 3,
        "acceptanceDateTime": ["2008-11-05T20:00:00.000Z"] * 3,
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    _old_page("P", gzip.compress(OLD_PAGE.encode()))
    _old_page("Q", gzip.compress(OLD_PAGE.encode()), note=False)  # its fetch stopped before the note
    _old_page("R", gzip.compress(OLD_PAGE.encode()))  # a filing the SEC's list does not hold
    _old_page("S", b"not a page")
    assert sec.load_old_pages(con, workers=2) == 2
    assert con.execute(
        "select accession_number, document, figure, val, period_end::varchar, days, unit, how, fetched_at "
        "from raw.sec_old_page_figures order by 1, figure nulls first"
    ).fetchall() == [
        ("P", "acme10q.htm", None, None, None, None, None, None, datetime(2026, 12, 24, 0, 7, 57, tzinfo=UTC)),
        ("P", "acme10q.htm", "net_income", 4_373_000.0, "2008-09-30", 91, 1000.0, "net", ANY),
        ("P", "acme10q.htm", "revenue", 15_061_000.0, "2008-09-30", 91, 1000.0, "total", ANY),
        ("S", "acme10q.htm", None, None, None, None, None, None, ANY),  # it could not be read: noted, with no figures
    ]
    assert sec.load_old_pages(con, workers=1) == 0  # a report never changes: each page is read once
    assert sec.old_pages_to_load(con) == []


def test_each_loaded_old_report_page_is_read_again_for_the_later_lines_alone(tmp_path, con, monkeypatch):
    recent = {
        "accessionNumber": ["P"],
        "form": ["10-Q"],
        "reportDate": ["2008-09-30"],
        "filingDate": ["2008-11-05"],
        "acceptanceDateTime": ["2008-11-05T20:00:00.000Z"],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    page = OLD_PAGE.replace(
        "<tr><td>Net income</td>",
        "<tr><td>Cost of revenue</td><td>2,848</td><td>2,675</td></tr>"
        "<tr><td>Gross profit</td><td>12,213</td><td>11,087</td></tr><tr><td>Net income</td>",
    )
    _old_page("P", gzip.compress(page.encode()))
    assert sec.load_old_pages(con, workers=1) == 1
    rows = "select figure, val, fetched_at from raw.sec_old_page_figures order by figure nulls first"
    every = con.execute(rows).fetchall()
    assert [figure for figure, _, _ in every] == [None, "cost_of_revenue", "gross_profit", "net_income", "revenue"]
    # as loaded before the reader learned the income statement's other lines
    con.execute("delete from raw.sec_old_page_figures where figure in ('cost_of_revenue', 'gross_profit')")
    core = con.execute(rows).fetchall()
    assert sec.load_old_page_lines(con, workers=1) == 1
    assert con.execute(rows).fetchall() == every  # the lines added, each core row as it was
    assert sec.load_old_page_lines(con, workers=1) == 1  # it can run again, as when more lines join the list
    assert con.execute(rows).fetchall() == every
    assert con.execute("select count(*) from raw.sec_old_page_figures where figure is null").fetchone() == (1,)
    assert all(row in every for row in core)


OLD_BALANCE = (
    "<p>ACME CORP</p><p>CONSOLIDATED BALANCE SHEETS</p><p>(In millions)</p><table>"
    "<tr><td></td><td>September 30, 2008</td><td>June 30, 2008</td></tr>"
    "<tr><td>Total assets</td><td>$ 66,224</td><td>$ 72,793</td></tr>"
    "<tr><td>Total current liabilities</td><td>$ 21,370</td><td>$ 29,886</td></tr>"
    "<tr><td>Long-term liabilities</td><td>10,153</td><td>6,621</td></tr>"
    "<tr><td>Stockholders' equity:</td><td></td><td></td></tr>"
    "<tr><td>Common stock and paid-in capital</td><td>62,591</td><td>62,849</td></tr>"
    "<tr><td>Retained deficit, including accumulated other comprehensive income of $1,364 and $1,229</td>"
    "<td>(27,890</td><td>)</td><td>(26,563</td><td>)</td></tr>"
    "<tr><td>Total stockholders' equity</td><td>34,701</td><td>36,286</td></tr>"
    "<tr><td>Total liabilities and stockholders' equity</td><td>$ 66,224</td><td>$ 72,793</td></tr></table>"
)


def test_a_page_that_gave_no_retained_earnings_is_read_again_for_the_names_learned_later(tmp_path, con, monkeypatch):
    reports = [("P", "2008-09-30"), ("Q", "2008-06-30")]
    recent = {
        "accessionNumber": [accn for accn, _ in reports],
        "form": ["10-Q"] * 2,
        "reportDate": [day for _, day in reports],
        "filingDate": ["2008-11-05", "2008-08-05"],
        "acceptanceDateTime": ["2008-11-05T20:00:00.000Z", "2008-08-05T20:00:00.000Z"],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    _old_page("P", gzip.compress(OLD_BALANCE.encode()))
    known = OLD_BALANCE.replace("September 30, 2008</td><td>June 30, 2008", "June 30, 2008</td><td>March 31, 2008")
    _old_page(
        "Q",
        gzip.compress(
            known.replace(", including accumulated other comprehensive income of $1,364 and $1,229", "").encode()
        ),
    )
    assert sec.load_old_pages(con, workers=1) == 2
    rows = "select accession_number, figure, val, how from raw.sec_old_page_figures order by all"
    every = con.execute(rows).fetchall()
    assert ("P", "retained_earnings", -27_890_000_000.0, old_pages.LATER_NAME) in every
    assert ("Q", "retained_earnings", -27_890_000_000.0, "retained_earnings") in every  # a name known first
    # as loaded before the reader learned the name: P gave none
    con.execute("delete from raw.sec_old_page_figures where accession_number = 'P' and figure = 'retained_earnings'")
    before = con.execute(rows).fetchall()
    assert sec.load_old_page_names(con, workers=1) == 1  # P alone
    after = con.execute(rows).fetchall()
    assert after == every  # P's retained earnings added, each other row as it was
    assert set(before) <= set(after)
    assert sec.load_old_page_names(con, workers=1) == 1  # it can run again, as when the reader learns more names
    assert con.execute(rows).fetchall() == after


OLD_UNITS = (  # Martin Marietta's "(add 000)": a unit the reader learned to read later
    "<p>ACME CORP</p><p>CONSOLIDATED BALANCE SHEETS</p><table>"
    "<tr><td>Assets (add 000)</td><td>September 30, 2008</td><td>June 30, 2008</td></tr>"
    "<tr><td>Cash and cash equivalents</td><td>$ 263,591</td><td>$ 37,794</td></tr>"
    "<tr><td>Total Assets</td><td>$ 3,239,283</td><td>$ 3,032,502</td></tr>"
    "<tr><td>Total Liabilities</td><td>1,832,872</td><td>1,965,242</td></tr>"
    "<tr><td>Retained earnings</td><td>1,058,698</td><td>1,044,417</td></tr>"
    "<tr><td>Total Equity</td><td>1,406,411</td><td>1,067,260</td></tr>"
    "<tr><td>Total Liabilities and Equity</td><td>$ 3,239,283</td><td>$ 3,032,502</td></tr></table>"
)


def test_a_page_the_reader_now_reads_in_another_unit_is_replaced_and_its_rows_kept_as_they_were(
    tmp_path, con, monkeypatch
):
    reports = [("P", "2008-09-30"), ("Q", "2008-06-30")]
    recent = {
        "accessionNumber": [accn for accn, _ in reports],
        "form": ["10-Q"] * 2,
        "reportDate": [day for _, day in reports],
        "filingDate": ["2008-11-05", "2008-08-05"],
        "acceptanceDateTime": ["2008-11-05T20:00:00.000Z", "2008-08-05T20:00:00.000Z"],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    _old_page("P", gzip.compress(OLD_UNITS.encode()))
    _old_page(
        "Q",
        gzip.compress(
            OLD_BALANCE.replace("September 30, 2008</td><td>June 30", "June 30, 2008</td><td>March 31").encode()
        ),
    )
    assert sec.load_old_pages(con, workers=1) == 2
    rows = "select * from raw.sec_old_page_figures order by all"
    now = con.execute(rows).fetchall()
    assert ("total_assets", 3_239_283_000.0, 1000.0) in [(r[3], r[4], r[7]) for r in now]
    # P as loaded before the reader read "(add 000)": in whole dollars
    con.execute(
        "update raw.sec_old_page_figures set val = val / 1000, unit = 1 where accession_number = 'P' and unit = 1000"
    )
    first = con.execute(rows).fetchall()
    assert sec.load_old_page_units(con, workers=1) == 1  # P alone
    assert con.execute(rows).fetchall() == now  # P as read now, Q row for row as it was
    kept = "select * exclude (replaced_at) from raw.sec_old_page_replaced order by all"
    assert con.execute(kept).fetchall() == [r for r in first if r[1] == "P"]  # every row of P, as it was
    assert sec.load_old_page_units(con, workers=1) == 0  # it can run again: a page read as it is kept changes nothing
    assert con.execute(rows).fetchall() == now
    assert con.execute(kept).fetchall() == [r for r in first if r[1] == "P"]
    # P in yet another unit, as if the reader had changed again: replaced again, and its first rows stay kept
    con.execute("update raw.sec_old_page_figures set val = val / 1e6, unit = 0.001 where accession_number = 'P'")
    assert sec.load_old_page_units(con, workers=1) == 1
    assert con.execute(rows).fetchall() == now
    assert con.execute(kept).fetchall() == [r for r in first if r[1] == "P"]


OLD_TEXT = """<html><p>ACME CORP</p><pre>
                          CONSOLIDATED BALANCE SHEETS
                                (In thousands)
                                              September 30,     June 30,
                                                  2008            2008
                                              -------------   ------------
Cash and cash equivalents                     $     263,591   $     37,794
Total assets                                  $   3,239,283   $  3,032,502
Total liabilities                                 1,832,872      1,965,242
Retained earnings                                 1,058,698      1,044,417
Total equity                                      1,406,411      1,067,260
Total liabilities and equity                  $   3,239,283   $  3,032,502
</pre></html>"""


def test_a_page_that_gave_no_figure_is_read_again_for_statements_set_as_text(tmp_path, con, monkeypatch):
    recent = {
        "accessionNumber": ["P", "Q"],
        "form": ["10-Q"] * 2,
        "reportDate": ["2008-09-30", "2008-09-30"],
        "filingDate": ["2008-11-05", "2008-11-06"],
        "acceptanceDateTime": ["2008-11-05T20:00:00.000Z", "2008-11-06T20:00:00.000Z"],
    }
    company = {"cik": "1", "name": "Acme", "filings": {"recent": recent, "files": []}}
    sec.load_submissions(con, _zip(tmp_path / "submissions.zip", {"CIK0000000001.json": company}), FETCHED, {1})
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data")
    _old_page("P", gzip.compress(OLD_TEXT.encode()))
    _old_page("Q", gzip.compress(OLD_BALANCE.encode()))
    assert sec.load_old_pages(con, workers=1) == 2
    rows = "select * from raw.sec_old_page_figures order by all"
    every = con.execute(rows).fetchall()
    assert ("P", "total_assets", 3_239_283_000.0) in [(r[1], r[3], r[4]) for r in every]
    # P as loaded before the reader read text: only the row that says it was read
    con.execute("delete from raw.sec_old_page_figures where accession_number = 'P' and figure is not null")
    assert sec.load_old_page_text(con, workers=1) == 1  # P alone
    assert con.execute(rows).fetchall() == every  # its figures added once, and Q row for row as it was
    assert sec.load_old_page_text(con, workers=1) == 0  # it can run again: no page gives none
