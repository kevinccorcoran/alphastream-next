"""Massive's daily bars: each fetch is kept as received, the key never leaves its header, and a bar, a split or a
dividend is added again only when it changes."""

import gzip
import io
import json
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pytest

from engine import massive

# A session's bars as Massive sends them: a stock with no VWAP or trade count leaves them out, and volume can be
# fractional
SESSION = {
    "adjusted": False,
    "queryCount": 2,
    "resultsCount": 2,
    "status": "OK",
    "results": [
        {"T": "AAPL", "o": 270.1, "h": 272.5, "l": 268.0, "c": 271.9, "v": 38706112, "vw": 270.8, "n": 512340},
        {"T": "TANH", "o": 24.5, "h": 24.763, "l": 22.65, "c": 23.4, "v": 25933.6},
    ],
}
CLOSED = {"adjusted": False, "queryCount": 0, "resultsCount": 0, "status": "OK"}
SPLIT = {
    "id": "E90a77",
    "ticker": "NVDA",
    "execution_date": "2024-06-10",
    "split_from": 1,
    "split_to": 10,
    "adjustment_type": "forward_split",
    "historical_adjustment_factor": 0.1,
}


def _fetched(folder: Path, name: str, doc: dict, at: str) -> Path:
    """A fetch on disk as it is left: the file as received, and its note."""
    folder.mkdir(parents=True, exist_ok=True)
    with gzip.open(folder / name, "wt") as f:
        json.dump(doc, f)
    with open(folder / "notes.jsonl", "a") as f:
        f.write(json.dumps({"file": name, "url": "https://api.massive.com/x", "fetched_at": at}) + "\n")
    return folder / name


def _con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set timezone = 'UTC'")
    return con


class Response(io.BytesIO):
    headers: dict = {}


@pytest.fixture
def massive_api(monkeypatch, tmp_path):
    """Massive answering with the given documents in turn, and every request it was sent."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MASSIVE_API_KEY", "the-secret-key")
    monkeypatch.setenv("SEC_USER_AGENT", "Owner owner@example.com")  # the SEC's name and email must not go to Massive
    monkeypatch.setattr(massive, "SPACING", 0)
    sent, answers = [], []

    def urlopen(request, timeout):
        sent.append(request)
        return Response(json.dumps(answers.pop(0)).encode())

    monkeypatch.setattr(massive.urllib.request, "urlopen", urlopen)

    def answer(*docs):
        answers.extend(docs)
        return sent

    return answer


def test_a_closed_day_gives_an_empty_file_and_no_bars(tmp_path):
    path = _fetched(tmp_path, "20261225.json.gz", CLOSED, "2026-12-26T12:00:00+00:00")
    assert massive.bars(path) == []
    assert massive.load(_con(), path) == 0


def test_a_bar_is_added_again_only_when_one_of_its_values_changes(tmp_path):
    con = _con()
    assert massive.load(con, _fetched(tmp_path, "20261218.json.gz", SESSION, "2026-12-19T12:00:00+00:00")) == 2
    # the same session again, the stock with no VWAP included: nothing new
    assert massive.load(con, _fetched(tmp_path / "b", "20261218.json.gz", SESSION, "2026-12-20T12:00:00+00:00")) == 0
    corrected = json.loads(json.dumps(SESSION))
    corrected["results"][1]["c"] = 23.45
    assert massive.load(con, _fetched(tmp_path / "c", "20261218.json.gz", corrected, "2026-12-21T12:00:00+00:00")) == 1
    rows = con.execute(
        "select day, close, volume, vwap, fetched_at::date from raw.massive_daily where ticker = 'TANH' order by 5"
    ).fetchall()
    assert rows == [
        (date(2026, 12, 18), 23.4, 25933.6, None, date(2026, 12, 19)),
        (date(2026, 12, 18), 23.45, 25933.6, None, date(2026, 12, 21)),  # the first close stays
    ]


def test_bars_adjusted_for_splits_stop_the_load(tmp_path):
    adjusted = {**SESSION, "adjusted": True}
    with pytest.raises(RuntimeError, match="as traded"):
        massive.load(_con(), _fetched(tmp_path, "20261218.json.gz", adjusted, "2026-12-19T12:00:00+00:00"))


def test_the_fetch_keeps_the_file_as_received_and_sends_the_key_only_in_a_header(tmp_path, massive_api):
    sent = massive_api(SESSION)
    path = massive.fetch_day(date(2026, 12, 18))
    assert path == tmp_path / "raw" / "massive" / "daily" / "20261218.json.gz"
    with gzip.open(path, "rt") as f:
        assert json.load(f) == SESSION
    url = "https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/2026-12-18?adjusted=false"
    assert sent[0].full_url == url
    assert sent[0].get_header("Authorization") == "Bearer the-secret-key"
    assert "owner" not in json.dumps(sent[0].header_items()).lower()
    notes = (path.parent / "notes.jsonl").read_text()
    assert "the-secret-key" not in notes  # the notes go off site
    note = json.loads(notes.splitlines()[-1])
    assert note["file"] == path.name and note["url"] == url and len(note["sha256"]) == 64


def test_a_session_already_on_disk_is_loaded_not_fetched_again(tmp_path, massive_api):
    sent = massive_api()
    folder = tmp_path / "raw" / "massive" / "daily"
    on_disk = _fetched(folder, "20261218.json.gz", SESSION, "2026-12-19T12:00:00+00:00")
    assert massive.fetch_day(date(2026, 12, 18)) == on_disk
    assert sent == []


def test_without_a_key_the_fetch_says_where_to_get_one(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("MASSIVE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="MASSIVE_API_KEY"):
        massive.fetch_day(date(2026, 12, 18))


def test_each_missed_weekday_is_fetched_up_to_yesterday_in_new_york(tmp_path):
    con = _con()
    massive.load(con, _fetched(tmp_path, "20261217.json.gz", SESSION, "2026-12-18T12:00:00+00:00"))
    # Monday 22:00 in New York is Tuesday 03:00 in UTC: Monday's session is not a day old yet
    assert massive.days_to_fetch(con, datetime(2026, 12, 22, 3, tzinfo=UTC)) == [date(2026, 12, 18)]
    # Tuesday morning in New York: Friday and Monday, never the weekend
    assert massive.days_to_fetch(con, datetime(2026, 12, 22, 12, tzinfo=UTC)) == [
        date(2026, 12, 18),
        date(2026, 12, 21),
    ]


def test_the_first_run_starts_inside_the_free_plan_s_two_years(tmp_path):
    days = massive.days_to_fetch(_con(), datetime(2026, 12, 22, 12, tzinfo=UTC))
    assert (date(2026, 12, 21) - days[0]).days <= massive.REACH < 730
    assert days[-1] == date(2026, 12, 21)
    assert all(day.weekday() < 5 for day in days)


def test_a_list_of_events_is_followed_page_by_page(tmp_path, massive_api):
    after = "https://api.massive.com/stocks/v1/splits?cursor=abc"
    sent = massive_api(
        {"status": "OK", "results": [SPLIT], "next_url": after},
        {"status": "OK", "results": [{**SPLIT, "id": "E2", "ticker": "AAPL"}]},
    )
    paths = massive.fetch_events("splits", date(2026, 10, 23))
    assert [p.name[-11:] for p in paths] == ["001.json.gz", "002.json.gz"]
    assert sent[0].full_url.startswith("https://api.massive.com/stocks/v1/splits?execution_date.gte=2026-10-23&")
    assert sent[1].full_url == after
    con = _con()
    assert sum(massive.load_events(con, "splits", p) for p in paths) == 2


def test_a_restated_factor_alone_is_not_a_new_version_of_a_split(tmp_path):
    con = _con()
    page = {"status": "OK", "results": [SPLIT]}
    assert massive.load_events(con, "splits", _fetched(tmp_path, "a-001.json.gz", page, "2026-12-19T12:00:00Z")) == 1
    restated = {"status": "OK", "results": [{**SPLIT, "historical_adjustment_factor": 0.05}]}  # after a later split
    assert (
        massive.load_events(con, "splits", _fetched(tmp_path, "b-001.json.gz", restated, "2026-12-20T12:00:00Z")) == 0
    )
    corrected = {"status": "OK", "results": [{**SPLIT, "split_to": 20}]}
    assert (
        massive.load_events(con, "splits", _fetched(tmp_path, "c-001.json.gz", corrected, "2026-12-21T12:00:00Z")) == 1
    )


def test_a_dividend_keeps_its_days_and_the_cash_as_paid(tmp_path):
    dividend = {
        "id": "Ed2c9d",
        "ticker": "AAPL",
        "ex_dividend_date": "2025-08-11",
        "declaration_date": "2025-07-31",
        "record_date": "2025-08-11",
        "pay_date": "2025-08-14",
        "cash_amount": 0.26,
        "currency": "USD",
        "frequency": 4,
        "distribution_type": "recurring",
        "historical_adjustment_factor": 0.997899,
        "split_adjusted_cash_amount": 0.26,
    }
    con = _con()
    page = _fetched(tmp_path, "a-001.json.gz", {"status": "OK", "results": [dividend]}, "2026-12-19T12:00:00Z")
    assert massive.load_events(con, "dividends", page) == 1
    row = con.execute("select ex_dividend_date, pay_date, cash_amount, frequency from raw.massive_dividends").fetchone()
    assert row == (date(2025, 8, 11), date(2025, 8, 14), 0.26, 4)
