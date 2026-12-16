"""The price index: each month is kept as received, and added again only when its value changes."""

import io
import json
from datetime import date
from pathlib import Path

import duckdb
import pytest

from engine import price_index

# FRED's file as it comes: a month the government never published has no value (October 2025)
CSV = "observation_date,CPIAUCNS\n2025-08-01,323.976\n2025-09-01,324.800\n2025-10-01,\n2025-11-01,324.122\n"


def _pull(folder: Path, name: str, text: str, at: str) -> Path:
    """A pull on disk as the fetch leaves it: the file as received, and its note."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text)
    with open(folder / "notes.jsonl", "a") as f:
        f.write(json.dumps({"file": name, "url": price_index.URL, "fetched_at": at}) + "\n")
    return path


def test_a_month_never_published_is_left_out(tmp_path):
    path = _pull(tmp_path, "a.csv", CSV, "2026-11-30T16:00:00+00:00")
    assert price_index.months(path) == [
        (date(2025, 8, 1), 323.976),
        (date(2025, 9, 1), 324.8),
        (date(2025, 11, 1), 324.122),
    ]


def test_a_month_is_added_again_only_when_its_value_changes(tmp_path):
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    assert price_index.load(con, _pull(tmp_path, "a.csv", CSV, "2026-11-30T16:00:00+00:00")) == 3
    assert price_index.load(con, _pull(tmp_path, "b.csv", CSV, "2026-12-01T16:00:00+00:00")) == 0  # nothing new
    corrected = CSV.replace("324.800", "324.900") + "2025-12-01,325.000\n"
    # the corrected month and the new one. The first value of the corrected month stays
    assert price_index.load(con, _pull(tmp_path, "c.csv", corrected, "2026-12-02T16:00:00+00:00")) == 2
    rows = con.execute(
        "select value, fetched_at::date from raw.price_index where month = '2025-09-01' order by fetched_at"
    ).fetchall()
    assert rows == [(324.8, date(2026, 11, 30)), (324.9, date(2026, 12, 2))]


def test_a_file_with_no_months_stops_the_load(tmp_path):
    path = _pull(tmp_path, "a.csv", "observation_date,OTHER\n2025-08-01,1\n", "2026-11-30T16:00:00+00:00")
    with pytest.raises(RuntimeError, match="no months"):
        price_index.load(duckdb.connect(), path)


def test_the_fetch_keeps_the_file_as_received_and_names_nothing_about_its_owner(tmp_path, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "Owner owner@example.com")  # the SEC's name and email must not go to FRED
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    sent = []

    class Response(io.BytesIO):
        headers: dict = {}

    def urlopen(request, timeout):
        sent.append(request)
        return Response(CSV.encode())

    monkeypatch.setattr(price_index.urllib.request, "urlopen", urlopen)
    path = price_index.pull()
    assert path.read_text() == CSV and path.parent == tmp_path / "raw" / "price_index"
    assert sent[0].full_url == price_index.URL
    assert "owner" not in json.dumps(sent[0].header_items()).lower()
    assert "mozilla" not in json.dumps(sent[0].header_items()).lower()  # FRED drops a request that poses as a browser
    note = json.loads((path.parent / "notes.jsonl").read_text().splitlines()[-1])
    assert note["file"] == path.name and note["url"] == price_index.URL and len(note["sha256"]) == 64
    assert price_index.latest() == path
