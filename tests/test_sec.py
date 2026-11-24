import gzip
import json
import zipfile
from datetime import UTC, date, datetime

import duckdb
import pytest

from engine import config, sec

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
    monkeypatch.setattr(config, "_env_file", lambda: {})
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
