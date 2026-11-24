"""The pool: ordinary companies on Nasdaq or NYSE, and dead ones that once were. Production holds only those."""

import gzip
import json
import zipfile
from datetime import date

import duckdb
import pytest

from engine import config, pool, sec, targets

# cik: (name, sic, entity type, [(form, filing date) or (form, filing date, an 8-K's items)],
#       [(ticker, exchange)] on today's list)
LISTED_2012 = [("8-A12B", "2012-01-05"), ("10-K", "2019-02-01")]
COMPANIES = {
    1: ("Listed", "7372", "operating", [("8-A12B", "2015-03-01"), ("10-K", "2026-02-01")], [("LST", "Nasdaq")]),
    2: ("Blank check", "6770", "operating", [("10-K", "2026-02-01")], [("SPAC", "NYSE"), ("SPACW", "NYSE")]),
    3: ("A fund", "", "investment", [("10-K", "2026-02-01")], [("FND", "NYSE")]),
    4: ("No reports", "7372", "operating", [("8-K", "2026-02-01")], [("NOR", "NYSE")]),
    5: ("Foreign", "3674", "operating", [("10-K", "2015-02-01"), ("20-F", "2026-04-01")], [("FGN", "NYSE")]),
    6: ("Was foreign", "3674", "operating", [("20-F", "2012-04-01"), ("10-K", "2026-02-01")], [("WAS", "NYSE")]),
    7: ("A REIT", "6798", "operating", [("10-K", "2026-02-01")], [("REIT", "NYSE")]),
    8: (
        "A bank",
        "6022",
        "operating",
        [("8-A12B", "2001-05-01"), ("10-K", "2002-03-01"), ("10-K", "2026-02-01")],
        [("BNK", "Nasdaq")],
    ),
    9: (
        "Dead",
        "7370",
        "operating",
        [("8-A12B", "2013-10-31"), ("10-Q", "2022-07-01"), ("25-NSE", "2022-10-28")],
        [],
    ),
    10: ("Over the counter", "7372", "operating", [("10-K", "2026-02-01")], [("OTCX", "OTC")]),
    11: ("Never listed", "7372", "operating", [("10-K", "2020-02-01")], []),
    12: ("Elsewhere", "7372", "operating", [("10-K", "2026-02-01")], [("CBX", "CBOE")]),
    13: (
        "Demoted",
        "7372",
        "operating",
        [("8-A12B", "2010-05-01"), ("25-NSE", "2020-06-01"), ("10-K", "2026-02-01")],
        [("DEM", "OTC")],
    ),
    14: (
        "Old giant",
        "7372",
        "operating",
        [("10-K", "1994-09-01"), ("8-A12B", "2016-07-26")],  # the registration is for bonds, decades later
        [("OLD", "Nasdaq")],
    ),
    15: (
        "Dead REIT",
        "6798",
        "operating",
        [("8-A12B", "2011-01-10"), ("10-K", "2021-02-20"), ("25-NSE", "2021-11-01")],
        [],
    ),
    16: ("Dead bank", "6022", "operating", [("10-K", "2023-02-24"), ("25-NSE", "2023-03-28")], []),
    17: ("Unlisted REIT", "6798", "operating", [("10-K", "2026-02-01")], []),
    18: ("Ares Acquisition Corp", "7372", "operating", [("10-K", "2026-02-01")], [("AAC", "NYSE")]),
    19: ("Mapleby Holdings Merger Corp", "2011", "operating", [("10-K", "2018-02-01"), ("25-NSE", "2018-01-20")], []),
    # how each of these left in 2019, by what it filed in its last year
    30: ("Bought out", "7372", "operating", [*LISTED_2012, ("DEFM14A", "2019-06-01"), ("25-NSE", "2019-09-03")], []),
    31: (
        "Went bust",
        "7372",
        "operating",
        [*LISTED_2012, ("8-K", "2019-05-01", "1.03,9.01"), ("8-K", "2019-05-20", "5.01"), ("25-NSE", "2019-06-10")],
        [],
    ),
    32: ("Dropped", "7372", "operating", [*LISTED_2012, ("8-K", "2019-04-01", "3.01"), ("25-NSE", "2019-07-01")], []),
    33: (
        "Sale closed",
        "7372",
        "operating",
        [*LISTED_2012, ("8-K", "2019-07-01", "2.01,3.01,3.03,5.02,9.01"), ("25-NSE", "2019-07-02")],
        [],
    ),
    34: ("Old papers", "7372", "operating", [*LISTED_2012, ("DEFM14A", "2015-03-01"), ("25-NSE", "2019-09-03")], []),
}
EXITS_2019 = (30, 31, 32, 33, 34)
TICKER_TABLE = "cik integer, name varchar, ticker varchar, exchange varchar, fetched_at timestamptz"


def tables(con, companies=COMPANIES) -> None:
    con.execute("create table c (cik integer, name varchar, tickers varchar[], sic varchar, entity_type varchar)")
    con.execute("create table f (cik integer, form varchar, filing_date date, items varchar)")
    con.execute("create table t (cik integer, name varchar, ticker varchar, exchange varchar)")
    for cik, (name, sic, kind, filings, tickers) in companies.items():
        con.execute("insert into c values (?, ?, ?, ?, ?)", [cik, name, [t for t, _ in tickers], sic, kind])
        for form, day, *items in filings:
            con.execute("insert into f values (?, ?, ?, ?)", [cik, form, day, items[0] if items else None])
        for ticker, exchange in tickers:
            con.execute("insert into t values (?, ?, ?, ?)", [cik, name, ticker, exchange])


@pytest.fixture
def decided():
    con = duckdb.connect()
    tables(con)
    pool.save(con, pool.decide(con, "c", "f", "t"), replace=True)
    return con


def test_each_company_gets_one_type(decided):
    assert dict(decided.execute("select cik, type from clean.pool").fetchall()) == {
        1: "ordinary",
        2: "spac",
        3: "fund",
        4: "no_reports",
        5: "foreign",
        6: "ordinary",  # its latest annual report is a 10-K
        7: "reit",
        8: "bank",
        9: "ordinary",
        10: "ordinary",
        11: "ordinary",
        12: "ordinary",
        13: "ordinary",
        14: "ordinary",
        15: "reit",
        16: "bank",
        17: "reit",
        18: "spac",  # by its name: it lists a software industry code
        19: "ordinary",  # a real company, though its name says merger
        **dict.fromkeys(EXITS_2019, "ordinary"),
    }


def test_only_ordinary_companies_that_trade_or_traded_on_nasdaq_or_nyse_are_in(decided):
    rows = decided.execute(
        "select cik, in_pool, reason, listed_from, listed_until from clean.pool order by cik"
    ).fetchall()
    assert {cik: (in_pool, reason) for cik, in_pool, reason, _, _ in rows} == {
        1: (True, "trades on Nasdaq or NYSE"),
        2: (False, "a SPAC"),
        3: (False, "a fund or trust"),
        4: (False, "no financial reports"),
        5: (False, "a foreign filer"),
        6: (True, "trades on Nasdaq or NYSE"),
        7: (False, "a REIT"),
        8: (False, "a bank, insurer or broker"),
        9: (True, "delisted, once on an exchange"),
        10: (False, "over the counter, never on an exchange"),
        11: (False, "never on an exchange"),
        12: (False, "trades on another exchange"),
        13: (True, "delisted, once on an exchange"),
        14: (True, "trades on Nasdaq or NYSE"),
        15: (False, "a REIT"),  # once listed, but a REIT is never in
        16: (False, "a bank, insurer or broker"),
        17: (False, "a REIT"),
        18: (False, "a SPAC"),
        19: (True, "delisted, once on an exchange"),
        **dict.fromkeys(EXITS_2019, (True, "delisted, once on an exchange")),
    }
    dates = {cik: (start, end) for cik, _, _, start, end in rows}
    assert dates[1] == (date(2015, 3, 1), None)
    assert dates[9] == (date(2013, 10, 31), date(2022, 10, 28))  # in only for the years it traded
    assert dates[13] == (date(2010, 5, 1), date(2020, 6, 1))
    assert dates[14] == (date(1994, 9, 1), None)  # from its first report, not its bonds' registration


def test_every_company_gets_a_listing_whatever_its_type(decided):
    rows = decided.execute("select cik, listing, listed_from, listed_until from clean.pool order by cik").fetchall()
    assert {cik: listing for cik, listing, _, _ in rows} == {
        1: "listed",
        2: "listed",
        3: "listed",
        4: "listed",
        5: "listed",
        6: "listed",
        7: "listed",
        8: "listed",
        9: "delisted",
        10: "over the counter",
        11: "never",
        12: "another exchange",
        13: "delisted",
        14: "listed",
        15: "delisted",
        16: "delisted",
        17: "never",
        18: "listed",
        19: "delisted",
        **dict.fromkeys(EXITS_2019, "delisted"),
    }
    days = {cik: (start, end) for cik, _, start, end in rows}
    assert days[2] == (date(2026, 2, 1), None)  # a listed SPAC: out of the pool, with its listed days all the same
    assert days[8] == (date(2001, 5, 1), None)
    assert days[15] == (date(2011, 1, 10), date(2021, 11, 1))  # a REIT that left, for the years it traded
    assert days[16] == (date(2023, 2, 24), date(2023, 3, 28))  # removed, with no registration on file
    assert days[12] == days[17] == (None, None)  # never on Nasdaq or NYSE


def test_a_delisted_company_says_why_it_left(decided):
    why = dict(decided.execute("select cik, why_left from clean.pool").fetchall())
    assert {cik: why[cik] for cik in EXITS_2019} == {
        30: "bought",  # merger papers
        31: "bankrupt",  # the notice wins over the sale that followed it
        32: "dropped",  # a delisting notice, and no sale
        33: "bought",  # one notice names the sale and the delisting
        34: "unclear",  # its merger papers are four years old
    }
    assert why[9] == "unclear" and why[15] == "unclear"  # nothing filed says why. A REIT gets a reason too
    assert why[1] is None and why[11] is None  # still listed, and never listed
    decided.execute("create schema raw")
    decided.execute(f"create table raw.sec_tickers ({TICKER_TABLE})")
    decided.execute("update clean.pool set listing = 'listed', listed_until = null, why_left = null where cik = 30")
    decided.execute("create table today as select * from t")  # 30 is not on today's list: it leaves again
    pool.follow_listings(decided, "today")
    assert pool.unexplained(decided) == [30]  # it left today, so its last filings are still to fetch
    pool.explain_exits(decided, "f")
    assert pool.unexplained(decided) == []
    assert decided.execute("select why_left from clean.pool where cik = 30").fetchone() == ("unclear",)  # too old now


def test_a_company_decided_again_keeps_what_its_full_history_showed(decided):
    # The daily run decides from recent filings only. Here they hold one new report and nothing older
    decided.execute(
        "create table recent as select * from (values (8, '10-Q', date '2026-08-01', null), "
        "(13, '10-Q', date '2026-08-01', null), (30, '10-Q', date '2026-08-01', null)) r(cik, form, filing_date, items)"
    )
    decided.execute("create table again as select * from c where cik in (8, 13, 30)")
    pool.save(decided, pool.decide(decided, "again", "recent", "t", known=True))
    rows = decided.execute(
        "select cik, type, listing, in_pool, listed_from, listed_until, reported_from, reported_until "
        "from clean.pool where cik in (8, 13) order by cik"
    ).fetchall()
    # the merger papers of 30 are not among its recent filings, yet it still says it was bought
    assert decided.execute("select cik, why_left from clean.pool where cik in (8, 13, 30) order by cik").fetchall() == [
        (8, None),
        (13, "unclear"),
        (30, "bought"),
    ]
    assert rows == [
        (8, "bank", "listed", False, date(2001, 5, 1), None, date(2002, 3, 1), date(2026, 8, 1)),
        # no registration and no removal among its recent filings, yet it stays once listed, with its last day
        (13, "ordinary", "delisted", True, date(2010, 5, 1), date(2020, 6, 1), date(2026, 2, 1), date(2026, 8, 1)),
    ]
    pool.save(decided, pool.decide(decided, "again", "recent", "t"))  # decided afresh, the early years are gone
    assert decided.execute("select reported_from from clean.pool where cik = 8").fetchone() == (date(2026, 8, 1),)


def test_the_pool_takes_the_types_named_in_targets(monkeypatch):
    monkeypatch.setattr(targets, "POOL_TYPES", ("ordinary", "reit"))
    con = duckdb.connect()
    tables(con)
    pool.save(con, pool.decide(con, "c", "f", "t"), replace=True)
    members = {
        cik: reason for cik, reason in con.execute("select cik, reason from clean.pool where in_pool").fetchall()
    }
    assert members[7] == "trades on Nasdaq or NYSE"  # the REIT is in now
    assert 1 in members and 8 not in members  # ordinary ones as before, and a bank stays out


def test_every_company_keeps_its_first_and_last_report_in_the_pool_or_not(decided):
    reported = dict(
        (
            (cik, (start, end))
            for cik, start, end in decided.execute(
                "select cik, reported_from, reported_until from clean.pool"
            ).fetchall()
        )
    )
    assert reported[2] == (date(2026, 2, 1), date(2026, 2, 1))  # a SPAC, out of the pool, still counted
    assert reported[5] == (date(2015, 2, 1), date(2026, 4, 1))  # a 10-K, then a 20-F
    assert reported[9] == (date(2022, 7, 1), date(2022, 7, 1))
    assert reported[4] == (None, None)  # no financial reports


def test_a_pool_saved_before_the_report_years_takes_new_decisions(decided):
    decided.execute("alter table clean.pool drop column reported_from")
    decided.execute("alter table clean.pool drop column reported_until")
    pool.save(decided, pool.decide(decided, "c", "f", "t"))
    assert decided.execute("select reported_from from clean.pool where cik = 2").fetchone() == (date(2026, 2, 1),)


def test_a_pool_saved_before_listings_still_follows_its_members(decided):
    decided.execute("alter table clean.pool drop column listing")
    decided.execute("create schema raw")
    decided.execute(f"create table raw.sec_tickers ({TICKER_TABLE})")
    decided.execute("create table today as select * from t where cik <> 1")  # 1 left the list today
    pool.follow_listings(decided, "today")
    assert decided.execute("select cik, listing from clean.pool where listing is not null order by cik").fetchall() == [
        (1, "delisted"),
        (6, "listed"),
        (9, "delisted"),
        (13, "delisted"),
        (14, "listed"),
        (19, "delisted"),
        *[(cik, "delisted") for cik in EXITS_2019],
    ]


def test_no_pool_yet_says_how_to_build_one():
    with pytest.raises(RuntimeError, match="sec-fetch-history"):
        pool.members(duckdb.connect())


def _zip(path, files: dict):
    with zipfile.ZipFile(path, "w") as z:
        for name, doc in files.items():
            z.writestr(name, json.dumps(doc))
    path.with_name(path.name + ".json").write_text(json.dumps({"fetched_at": "2026-11-11T20:00:00+00:00"}))


def _recent(cik, filings):
    return {
        "accessionNumber": [f"{cik:010d}-{n:02d}-000001" for n in range(len(filings))],
        "form": [form for form, _ in filings],
        "filingDate": [day for _, day in filings],
        "acceptanceDateTime": [f"{day}T21:00:00.000Z" for _, day in filings],
    }


def _facts(cik):
    entry = {"end": "2026-09-30", "val": cik, "accn": f"{cik:010d}-00-000001", "form": "10-Q", "filed": "2026-11-02"}
    return {"facts": {"us-gaap": {"Assets": {"units": {"USD": [entry]}}}}}


def _submission(cik):
    name, sic, kind, filings, tickers = COMPANIES[cik]
    return {
        "name": name,
        "tickers": [t for t, _ in tickers],
        "sic": sic,
        "entityType": kind,
        "filings": {"recent": _recent(cik, filings), "files": []},
    }


def _ticker_list(folder, name="20261111T120000Z.json.gz", companies=COMPANIES):
    folder.mkdir(parents=True, exist_ok=True)
    rows = [[cik, c[0], t, x] for cik, c in companies.items() for t, x in c[4]]
    (folder / name).write_bytes(
        gzip.compress(json.dumps({"fields": ["cik", "name", "ticker", "exchange"], "data": rows}).encode())
    )
    with open(folder / "notes.jsonl", "a") as notes:
        notes.write(json.dumps({"file": name, "fetched_at": "2026-11-11T12:00:00+00:00"}) + "\n")
    return folder / name


@pytest.fixture
def prod(monkeypatch, tmp_path):
    monkeypatch.setenv("ENGINE_ENV", "prod")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    con = duckdb.connect()
    con.execute("create schema raw")
    for table in ("sec_facts", "sec_tags", "sec_companies", "sec_filings"):
        con.execute(f"create table raw.{table} ({sec.TABLES[table]})")
    return con


def test_a_history_load_keeps_only_the_pool_and_records_every_decision(prod, tmp_path):
    bulk = tmp_path / "bulk"
    bulk.mkdir()
    ciks = [1, 2, 9, 11]
    _zip(bulk / "companyfacts.zip", {f"CIK{cik:010d}.json": _facts(cik) for cik in ciks})
    _zip(bulk / "submissions.zip", {f"CIK{cik:010d}.json": _submission(cik) for cik in ciks})
    _ticker_list(config.raw_dir("sec") / "tickers")
    prod.execute("create table raw.sec_tickers as select * from (values (1, 'LST'), (2, 'SPAC')) t(cik, ticker)")
    sec.load_bulk(prod, bulk)
    for table in ("sec_facts", "sec_companies", "sec_filings", "sec_tickers"):
        assert {cik for (cik,) in prod.execute(f"select distinct cik from raw.{table}").fetchall()} <= {1, 9}, table
    assert {cik for (cik,) in prod.execute("select cik from raw.sec_facts").fetchall()} == {1, 9}
    assert prod.execute("select cik, in_pool from clean.pool order by cik").fetchall() == [
        (1, True),
        (2, False),
        (9, True),
        (11, False),
    ]


def test_a_new_listing_joins_with_its_history_and_others_stay_out(prod, tmp_path):
    listed = {cik: COMPANIES[cik] for cik in (1, 8)}
    listed[20] = (
        "Newly listed",
        "7372",
        "operating",
        [("8-A12B", "2026-06-01"), ("10-Q", "2026-11-02")],
        [("NEW", "NYSE")],
    )
    COMPANIES[20] = listed[20]
    try:
        tables(prod, {1: COMPANIES[1]})
        pool.save(prod, pool.decide(prod, "c", "f", "t"), replace=True)
        day = tmp_path / "20261102"
        notes = []
        for cik in (1, 8, 20):
            for kind, doc in (("companyfacts", _facts(cik)), ("submissions", _submission(cik))):
                (day / kind).mkdir(parents=True, exist_ok=True)
                (day / kind / f"CIK{cik:010d}.json.gz").write_bytes(gzip.compress(json.dumps(doc).encode()))
                notes.append({"file": f"{kind}/CIK{cik:010d}.json.gz", "fetched_at": "2026-11-03T06:00:00+00:00"})
        listed[21] = COMPANIES[21] = (
            "No numbers yet",
            "7372",
            "operating",
            [("8-A12B", "2026-06-01")],
            [("NNY", "NYSE")],
        )
        (day / "submissions" / f"CIK{21:010d}.json.gz").write_bytes(gzip.compress(json.dumps(_submission(21)).encode()))
        notes.append({"file": f"submissions/CIK{21:010d}.json.gz", "fetched_at": "2026-11-03T06:00:00+00:00"})
        (day / "notes.jsonl").write_text("".join(json.dumps(n) + "\n" for n in notes))
        sec._today_tickers(prod, _ticker_list(tmp_path / "tickers", companies=listed))
        joined = sec._admit(prod, day, {1})
        assert joined == {20}  # 21 reports no numbers, so like the history load it is not decided
        sec.load_day(prod, day, date(2026, 11, 2), {1} | joined)
        assert {cik for (cik,) in prod.execute("select distinct cik from raw.sec_facts").fetchall()} == {1, 20}
        assert prod.execute("select cik, in_pool, reason from clean.pool order by cik").fetchall() == [
            (1, True, "trades on Nasdaq or NYSE"),
            (8, False, "a bank, insurer or broker"),
            (20, True, "trades on Nasdaq or NYSE"),
        ]
    finally:
        COMPANIES.pop(20)
        COMPANIES.pop(21, None)


def test_a_member_that_leaves_the_exchange_stays_until_the_last_day_it_was_seen(decided):
    decided.execute("create schema raw")
    decided.execute(
        "create table raw.sec_tickers as select * from (values "
        "(1, 'LST', 'Nasdaq', timestamptz '2026-11-10 12:00:00+00'), (6, 'WAS', 'NYSE', timestamptz '2026-11-10 12:00:00+00')"
        ") t(cik, ticker, exchange, fetched_at)"
    )
    decided.execute("create table today as select * from t where cik <> 1")  # 1 left the list today
    pool.follow_listings(decided, "today")
    rows = dict(decided.execute("select cik, listed_until from clean.pool where cik in (1, 6)").fetchall())
    assert rows == {1: date(2026, 11, 10), 6: None}
    assert decided.execute("select in_pool, reason, listing from clean.pool where cik = 1").fetchone() == (
        True,
        "delisted, once on an exchange",
        "delisted",
    )


def test_a_reit_that_leaves_the_exchange_is_delisted_from_the_day_it_is_missing(decided):
    decided.execute("create schema raw")
    decided.execute(f"create table raw.sec_tickers ({TICKER_TABLE})")  # raw keeps ticker rows for the pool only
    decided.execute("create table today as select * from t where cik <> 7")  # the REIT left the list today
    pool.follow_listings(decided, "today")
    today = decided.execute("select current_date").fetchone()[0]
    row = "select listing, listed_until, in_pool, reason from clean.pool where cik = ?"
    assert decided.execute(row, [7]).fetchone() == ("delisted", today, False, "a REIT")
    assert decided.execute(row, [8]).fetchone() == ("listed", None, False, "a bank, insurer or broker")
    assert decided.execute(row, [15]).fetchone() == (
        "delisted",
        date(2021, 11, 1),
        False,
        "a REIT",
    )  # its own day stays
    assert decided.execute("select cik, listing from clean.pool where cik in (10, 11, 12) order by cik").fetchall() == [
        (10, "over the counter"),
        (11, "never"),
        (12, "another exchange"),
    ]
    pool.follow_listings(decided, "t")  # back on the list
    assert decided.execute(row, [7]).fetchone() == ("listed", None, False, "a REIT")


def test_a_member_that_just_left_has_its_last_filings_fetched_once_and_says_why(prod, tmp_path, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "Test test@example.com")
    tables(prod, {1: COMPANIES[1]})
    pool.save(prod, pool.decide(prod, "c", "f", "t"), replace=True)
    prod.execute(f"create table raw.sec_tickers ({TICKER_TABLE})")
    prod.execute("create table today (cik integer, name varchar, ticker varchar, exchange varchar)")  # 1 is gone
    pool.follow_listings(prod, "today")
    today = prod.execute("select current_date").fetchone()[0]
    api = tmp_path / "api"
    api.mkdir()
    # it files no more reports, so only the SEC's own list holds the merger papers of its last weeks
    last = {"name": "Listed", "filings": {"recent": _recent(1, [("DEFM14A", f"{today}"), ("25-NSE", f"{today}")])}}
    (api / "CIK0000000001.json").write_text(json.dumps(last))
    monkeypatch.setattr(sec, "SUBMISSIONS", api.as_uri() + "/CIK{cik:010d}.json")
    sec.explain_exits(prod)
    assert prod.execute("select listing, why_left from clean.pool where cik = 1").fetchone() == ("delisted", "bought")
    assert prod.execute("select count(*) from raw.sec_filings where cik = 1 and form = 'DEFM14A'").fetchone() == (1,)
    pulls = sorted((config.raw_dir("sec") / "left").glob("*"))
    assert len(pulls) == 1 and (pulls[0] / "CIK0000000001.json.gz").exists() and (pulls[0] / "notes.jsonl").exists()
    sec.explain_exits(prod)  # it says why now, so nothing is fetched again
    assert sorted((config.raw_dir("sec") / "left").glob("*")) == pulls
