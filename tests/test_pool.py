"""The pool: ordinary companies on Nasdaq or NYSE, and dead ones that once were. Production holds only those."""

import gzip
import json
import zipfile
from datetime import date

import duckdb
import pytest

from engine import config, pool, sec, targets

# cik: (name, sic, entity type, [(form, filing date)], [(ticker, exchange)] on today's list)
COMPANIES = {
    1: ("Listed", "7372", "operating", [("8-A12B", "2015-03-01"), ("10-K", "2026-02-01")], [("LST", "Nasdaq")]),
    2: ("Blank check", "6770", "operating", [("10-K", "2026-02-01")], [("SPAC", "NYSE"), ("SPACW", "NYSE")]),
    3: ("A fund", "", "investment", [("10-K", "2026-02-01")], [("FND", "NYSE")]),
    4: ("No reports", "7372", "operating", [("8-K", "2026-02-01")], [("NOR", "NYSE")]),
    5: ("Foreign", "3674", "operating", [("10-K", "2015-02-01"), ("20-F", "2026-04-01")], [("FGN", "NYSE")]),
    6: ("Was foreign", "3674", "operating", [("20-F", "2012-04-01"), ("10-K", "2026-02-01")], [("WAS", "NYSE")]),
    7: ("A REIT", "6798", "operating", [("10-K", "2026-02-01")], [("REIT", "NYSE")]),
    8: ("A bank", "6022", "operating", [("10-K", "2026-02-01")], [("BNK", "Nasdaq")]),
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
    15: ("Ares Acquisition Corp", "7372", "operating", [("10-K", "2026-02-01")], [("AAC", "NYSE")]),
    16: ("Mapleby Holdings Merger Corp", "2011", "operating", [("10-K", "2018-02-01"), ("25-NSE", "2018-01-20")], []),
    14: (
        "Old giant",
        "7372",
        "operating",
        [("10-K", "1994-09-01"), ("8-A12B", "2016-07-26")],  # the registration is for bonds, decades later
        [("OLD", "Nasdaq")],
    ),
}


def tables(con, companies=COMPANIES) -> None:
    con.execute("create table c (cik integer, name varchar, tickers varchar[], sic varchar, entity_type varchar)")
    con.execute("create table f (cik integer, form varchar, filing_date date)")
    con.execute("create table t (cik integer, name varchar, ticker varchar, exchange varchar)")
    for cik, (name, sic, kind, filings, tickers) in companies.items():
        con.execute("insert into c values (?, ?, ?, ?, ?)", [cik, name, [t for t, _ in tickers], sic, kind])
        for form, day in filings:
            con.execute("insert into f values (?, ?, ?)", [cik, form, day])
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
        15: "spac",  # by its name: it lists a software industry code
        16: "ordinary",  # a real company, though its name says merger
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
        15: (False, "a SPAC"),
        16: (True, "delisted, once on an exchange"),
    }
    dates = {cik: (start, end) for cik, _, _, start, end in rows}
    assert dates[1] == (date(2015, 3, 1), None)
    assert dates[9] == (date(2013, 10, 31), date(2022, 10, 28))  # in only for the years it traded
    assert dates[13] == (date(2010, 5, 1), date(2020, 6, 1))
    assert dates[14] == (date(1994, 9, 1), None)  # from its first report, not its bonds' registration
    assert dates[2] == (None, None)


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


def test_a_company_that_reports_in_another_currency_stays_out(monkeypatch):
    # the clean layer reads US dollars only, so its money figures would be blank. Kevin left out 17 on 25 December 2026
    assert len(targets.POOL_OTHER_CURRENCY) == 17 and targets.POOL_OTHER_CURRENCY[895728] == "Enbridge"
    monkeypatch.setattr(targets, "POOL_OTHER_CURRENCY", {1: "Listed Co", 9: "Dead Co", 5: "Foreign"})
    con = duckdb.connect()
    tables(con)
    pool.save(con, pool.decide(con, "c", "f", "t"), replace=True)
    rows = {
        cik: (in_pool, reason)
        for cik, in_pool, reason in con.execute("select cik, in_pool, reason from clean.pool").fetchall()
    }
    assert rows[1] == (False, "reports in another currency")  # trades on Nasdaq
    assert rows[9] == (False, "reports in another currency")  # delisted
    assert rows[5] == (False, "a foreign filer")  # not ordinary: its type says why first
    assert rows[14] == (True, "trades on Nasdaq or NYSE")  # one not named stays in
    monkeypatch.setattr(targets, "POOL_OTHER_CURRENCY", {})  # none named: the rule matches no one
    pool.save(con, pool.decide(con, "c", "f", "t"), replace=True)
    assert con.execute("select in_pool from clean.pool where cik = 1").fetchone() == (True,)


def test_a_registration_filed_after_the_last_report_makes_no_company_once_listed():
    # GlobalTech registered for an exchange on 23 December 2026, after its last report, still over the counter
    companies = {
        1: (
            "Registered late",
            "7372",
            "operating",
            [("10-K", "2023-03-31"), ("10-Q", "2026-11-13"), ("8-A12B", "2026-12-23")],
            [("GLT", "OTC")],
        ),
        2: ("Registered late, no ticker", "7372", "operating", [("10-K", "2015-04-14"), ("8-A12B", "2017-02-07")], []),
        3: (
            "Registered late, then removed",
            "7372",
            "operating",
            [("10-K", "2015-04-14"), ("8-A12B", "2017-02-07"), ("25-NSE", "2018-03-01")],
            [],
        ),
        4: (
            "Registered before its last report",
            "7372",
            "operating",
            [("10-K", "2015-04-14"), ("8-A12B", "2017-02-07"), ("10-K", "2018-03-01")],
            [],
        ),
    }
    con = duckdb.connect()
    tables(con, companies)
    pool.save(con, pool.decide(con, "c", "f", "t"), replace=True)
    rows = {
        cik: (in_pool, reason)
        for cik, in_pool, reason in con.execute("select cik, in_pool, reason from clean.pool").fetchall()
    }
    assert rows == {
        1: (False, "over the counter, never on an exchange"),
        2: (False, "never on an exchange"),
        3: (True, "delisted, once on an exchange"),  # an exchange removed it, so it was listed
        4: (True, "delisted, once on an exchange"),
    }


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


def test_a_history_load_keeps_each_co_filer_s_reports_with_a_member_and_nothing_else_of_it(prod, tmp_path):
    # Florida Power & Light, outside the pool, files NextEra's reports with it. Since July 2026 the SEC sometimes puts
    # their figures under it alone. Its own report stays out, as does everything of a company outside the pool
    joint, own = "0000000001-26-000005", "0000000030-26-000001"
    member = _submission(1)
    for field, value in zip(
        ("accessionNumber", "form", "filingDate", "acceptanceDateTime"),
        (joint, "10-Q", "2026-11-02", "2026-11-02T21:00:00.000Z"),
        strict=True,
    ):
        member["filings"]["recent"][field].append(value)
    recent = {
        "accessionNumber": [joint, own],
        "form": ["10-Q", "10-Q"],
        "filingDate": ["2026-11-02"] * 2,
        "acceptanceDateTime": ["2026-11-02T21:00:00.000Z"] * 2,
    }
    co_filer = {
        "name": "Co-filer",
        "sic": "4911",
        "entityType": "operating",
        "filings": {"recent": recent, "files": []},
    }
    entry = {"end": "2026-09-30", "val": 5, "form": "10-Q", "filed": "2026-11-02"}
    facts = {"facts": {"us-gaap": {"Assets": {"units": {"USD": [{**entry, "accn": joint}, {**entry, "accn": own}]}}}}}
    bulk = tmp_path / "bulk"
    bulk.mkdir()
    _zip(bulk / "companyfacts.zip", {"CIK0000000001.json": _facts(1), "CIK0000000030.json": facts})
    _zip(bulk / "submissions.zip", {"CIK0000000001.json": member, "CIK0000000030.json": co_filer})
    _ticker_list(config.raw_dir("sec") / "tickers")
    sec.load_bulk(prod, bulk)
    assert prod.execute("select cik, accn from raw.sec_facts order by 1").fetchall() == [
        (1, "0000000001-00-000001"),
        (30, joint),
    ]
    assert prod.execute("select accession_number from raw.sec_filings where cik = 30").fetchall() == [(joint,)]
    assert prod.execute("select cik from raw.sec_companies order by 1").fetchall() == [(1,), (30,)]
    assert prod.execute("select cik, in_pool from clean.pool order by 1").fetchall() == [(1, True), (30, False)]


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
    assert decided.execute("select in_pool, reason from clean.pool where cik = 1").fetchone() == (
        True,
        "delisted, once on an exchange",
    )


# ---- Subsidiaries and duplicates: in the pool and fetched, never ranked ----

SUBSIDIARY = "files its reports with its parent"
DUPLICATE = "reports another member's figures"
TAKEN_OUT = "most of its core figures are faulty"


def _reports(ciks, years, months=(2, 5, 8, 11)):
    """A report each quarter of these years, filed under these companies on the 15th: the annual one in February."""
    name = "+".join(map(str, ciks))
    return [(f"{name}/{year}-{month:02d}", list(ciks), f"{year}-{month:02d}-15") for year in years for month in months]


def _subsidiaries(reports, members=(1, 2, 3, 4), listed_from="1995-01-01"):
    """clean.subsidiaries built from these reports, each (accession, the companies it was filed under, the day), with
    the SEC's tables putting each report's figures under the first company named. Each member's row, by its CIK."""
    con = duckdb.connect()
    con.execute("create schema raw")
    for table in ("sec_filings", "sec_facts"):
        con.execute(f"create table raw.{table} ({sec.TABLES[table]})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    con.executemany(
        "insert into clean.pool (cik, in_pool, listed_from) values (?, true, ?)", [(c, listed_from) for c in members]
    )
    for accn, ciks, day in reports:
        form = "10-K" if day[5:7] == "02" else "10-Q"
        con.executemany(
            "insert into raw.sec_filings (cik, accession_number, filing_date, form) values (?, ?, ?, ?)",
            [(cik, accn, day, form) for cik in ciks],
        )
        con.execute("insert into raw.sec_facts (cik, accn, tag, val) values (?, ?, 'Assets', 1)", [ciks[0], accn])
    pool.subsidiaries(con)
    return {cik: tuple(rest) for cik, *rest in con.execute("select * from clean.subsidiaries").fetchall()}


def test_a_subsidiary_that_files_its_reports_with_its_parent_is_one_from_its_first_report():
    # Alabama Power files each report together with Southern Company, which holds their figures in the SEC's tables
    assert _subsidiaries(_reports((1, 2), [2023, 2024])) == {2: (1, date(2023, 2, 15), SUBSIDIARY)}


def test_a_company_that_reported_alone_for_years_is_a_subsidiary_from_its_first_joint_report():
    # Progress Energy reported alone until Duke Energy bought it in 2012. From its report of August 2012 it filed each
    # one together with Duke, which holds their figures: half of its reports of 2012, and all of them after
    alone = _reports((3,), range(2000, 2012)) + _reports((3,), [2012], months=(2, 5))
    joint = _reports((1, 3), [2012], months=(8, 11)) + _reports((1, 3), [2013, 2014])
    assert _subsidiaries(alone + joint) == {3: (1, date(2012, 8, 15), SUBSIDIARY)}


def test_one_joint_report_among_reports_filed_alone_makes_no_subsidiary(monkeypatch):
    # each year one of company 4's four reports is filed with company 1, which holds the figures of all five
    reports = []
    for year in range(2020, 2025):
        reports += _reports((4,), [year], months=(2, 8, 11)) + _reports((1, 4), [year], months=(5,))
    assert _subsidiaries(reports) == {}  # a quarter of its reports is under the share of half
    monkeypatch.setattr(targets, "SUBSIDIARY_SHARE", 0.25)  # the share is set in targets.py
    assert _subsidiaries(reports) == {4: (1, date(2020, 5, 15), SUBSIDIARY)}


def test_a_member_that_reports_another_member_s_figures_is_listed_from_its_first_day_in_the_pool(monkeypatch):
    assert targets.POOL_DUPLICATES == {1125259: 815097}  # Carnival plc reports Carnival Corporation's figures
    carnival = _subsidiaries([], members=(815097, 1125259), listed_from="2003-04-17")
    assert carnival == {1125259: (815097, date(2003, 4, 17), DUPLICATE)}
    # one also filing its reports with its parent has one row, from the earlier day. One not in the pool has none
    monkeypatch.setattr(targets, "POOL_DUPLICATES", {2: 1, 9: 1})
    assert _subsidiaries(_reports((1, 2), [2023, 2024])) == {2: (1, date(1995, 1, 1), DUPLICATE)}


def test_a_company_kevin_took_out_of_the_ranks_is_listed_from_its_first_day_in_the_pool(monkeypatch):
    # #188: most of its core figures are faulty, so Kevin took it out of the ranks. It stays in the pool
    assert targets.RANKS_TAKEN_OUT == {}  # Kevin brought all 210 back on 25 December 2026
    monkeypatch.setattr(targets, "RANKS_TAKEN_OUT", {2: "Faulty Subsidiary", 3: "Faulty Co", 9: "Gone Co"})
    # company 2 also files its reports with company 1 from 2023: one row, from the earlier day, with its parent.
    # Company 9 is not in the pool, so it has none
    assert _subsidiaries(_reports((1, 2), [2023, 2024])) == {
        2: (1, date(1995, 1, 1), TAKEN_OUT),
        3: (None, date(1995, 1, 1), TAKEN_OUT),
    }
    # one also listed as a duplicate from the same day keeps the duplicate's reason
    monkeypatch.setattr(targets, "POOL_DUPLICATES", {3: 1})
    assert _subsidiaries([])[3] == (1, date(1995, 1, 1), DUPLICATE)
