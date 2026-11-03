import json
import zipfile
from datetime import date, datetime, timezone

import duckdb
import pytest

from engine import config, sec

FETCHED = datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc)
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
    revenue = [{"start": "2024-01-01", "end": "2024-03-31", "val": 100, "accn": ACME, "fy": 2024, "fp": "Q1",
                "form": "10-Q", "filed": "2024-05-01", "frame": "CY2024Q1"},
               {"start": "2024-01-01", "end": "2024-03-31", "val": 90, "accn": "0000000001-24-000009", "fy": 2024,
                "fp": "Q1", "form": "10-Q/A", "filed": "2024-08-01"}]
    assets = [{"end": "2024-03-31", "val": 5000, "accn": ACME, "fy": 2024, "fp": "Q1", "form": "10-Q", "filed": "2024-05-01"},
              {"end": "2023-12-31", "val": 10**18, "accn": ACME, "fy": 2024, "fp": "Q1", "form": "10-Q", "filed": "2024-05-01"}]
    path = _zip(tmp_path / "companyfacts.zip", {"CIK0000000001.json": {"cik": 1, "entityName": "Acme", "facts": {"us-gaap": {
        "Revenues": {"label": "Revenues", "description": "Sales.", "units": {"USD": revenue}},
        "Assets": {"label": "Assets", "description": "Total assets.", "units": {"USD": assets}}}}}})
    sec.load_companyfacts(con, path, FETCHED)
    rows = con.execute("select tag, period_start, val, form, filed from raw.sec_facts order by tag, filed, val").fetchall()
    assert [(tag, val, form) for tag, _, val, form, _ in rows] == [
        ("Assets", 5000, "10-Q"), ("Assets", 1e18, "10-Q"), ("Revenues", 100, "10-Q"), ("Revenues", 90, "10-Q/A")]
    assert rows[0][1] is None and rows[1][4] == date(2024, 5, 1)
    assert con.execute("select count(*) from raw.sec_tags").fetchone() == (2,)
    assert con.execute("select distinct epoch(fetched_at) from raw.sec_facts").fetchall() == [(FETCHED.timestamp(),)]


def test_filings_load_for_companies_with_numbers_and_keep_the_acceptance_time(tmp_path, con):
    recent = {"accessionNumber": [ACME], "filingDate": ["2024-05-01"], "reportDate": ["2024-03-31"],
              "acceptanceDateTime": ["2024-05-01T16:05:00.000Z"], "form": ["10-Q"], "size": [1234], "isXBRL": [1]}
    older = {"accessionNumber": ["0000000001-10-000001"], "filingDate": ["2010-05-01"], "reportDate": [""],
             "acceptanceDateTime": ["2010-05-01T09:00:00.000Z"], "form": ["10-Q"], "isXBRL": [0]}
    path = _zip(tmp_path / "submissions.zip", {
        "CIK0000000001.json": {"cik": "1", "name": "Acme", "tickers": ["ACME"], "exchanges": ["NYSE"],
                               "filings": {"recent": recent, "files": [{"name": "CIK0000000001-submissions-001.json"}]}},
        "CIK0000000001-submissions-001.json": older,
        "CIK0000000002.json": {"cik": "2", "name": "No numbers", "filings": {"recent": recent, "files": []}}})
    sec.load_submissions(con, path, FETCHED, {1})
    assert con.execute("select name, tickers from raw.sec_companies").fetchall() == [("Acme", ["ACME"])]
    assert con.execute("select accession_number, report_date, acceptance_datetime, is_xbrl from raw.sec_filings order by 1").fetchall() == [
        ("0000000001-10-000001", None, "2010-05-01T09:00:00.000Z", False),
        (ACME, date(2024, 3, 31), "2024-05-01T16:05:00.000Z", True)]
