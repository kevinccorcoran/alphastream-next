"""Filling dev or staging from production's copy: production is never seeded, staging gets all of it and dev
only its listed companies."""

import duckdb
import pytest

from engine import seed, targets


def prod_copy(tmp_path, ciks: list[int]) -> None:
    (tmp_path / "prod" / "raw" / "sec").mkdir(parents=True)
    (tmp_path / "prod" / "raw" / "sec" / "pull.json.gz").write_bytes(b"as received")
    with duckdb.connect(str(tmp_path / "prod" / "warehouse.duckdb")) as con:
        con.execute("create schema raw")
        con.execute("create table raw.sec_facts as select unnest($1::integer[]) as cik, 1.0 as val", [ciks])
        con.execute(
            "create table raw.sec_companies as select unnest($1::integer[]) as cik, 'x' as name, "
            "[]::varchar[] as tickers",
            [ciks],
        )
        con.execute(
            "create table raw.sec_tickers as select * from (values (789019, 'MSFT'), (320193, 'AAPL')) t(cik, ticker)"
        )
        con.execute("create table raw.sec_tags as select 'us-gaap' as taxonomy, 'Revenues' as tag")
        con.execute("create schema clean")
        con.execute("create table clean.pool as select unnest($1::integer[]) as cik, true as in_pool", [ciks])


def test_production_is_never_seeded(env, tmp_path):
    env("prod")
    with pytest.raises(RuntimeError, match="never seeded"):
        seed.seed()


def test_staging_is_a_full_copy_of_production(env, tmp_path):
    env("staging")
    prod_copy(tmp_path, [1, 2, 3])
    seed.seed()
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        assert con.execute("select count(*) from raw.sec_facts").fetchone() == (3,)
    assert (tmp_path / "data" / "raw" / "sec" / "pull.json.gz").read_bytes() == b"as received"
    assert (tmp_path / "data" / "warehouse.duckdb").exists()  # its own copy, for its own status page


def test_a_spill_folder_left_beside_a_warehouse_never_stops_a_seed_or_a_copy(env, tmp_path):
    """A build that spills to disk leaves DuckDB's spill folder, warehouse.duckdb.tmp, beside its database. On
    2026-11-25 one in staging's volume stopped the next seed, which named its own file that way."""
    env("staging")
    prod_copy(tmp_path, [1, 2, 3])
    for folder in ("warehouse", "data"):
        (tmp_path / folder / "warehouse.duckdb.tmp").mkdir(parents=True)
    seed.seed()  # it swaps in the warehouse, then publishes the copy beside the data folder's own spill folder
    with duckdb.connect(str(tmp_path / "data" / "warehouse.duckdb"), read_only=True) as con:
        assert con.execute("select count(*) from raw.sec_facts").fetchone() == (3,)


def dev_list(tmp_path, monkeypatch, *entries) -> None:
    monkeypatch.setattr(targets, "TICKERS_SUB", list(entries))


def test_dev_holds_exactly_its_listed_companies_and_production_is_untouched(env, tmp_path, monkeypatch):
    env("dev")
    prod_copy(tmp_path, [789019, 320193, 1418091, *range(1, 21)])
    dev_list(tmp_path, monkeypatch, "msft", "AAPL", 1418091)  # a CIK for a delisted company
    built = []
    monkeypatch.setattr(seed.clean, "build", lambda con: built.append("clean"))
    monkeypatch.setattr(seed.features, "build", lambda con: built.append("features"))
    with duckdb.connect(str(tmp_path / "prod" / "warehouse.duckdb")) as con:  # bars keyed by ticker alone
        con.execute("create table raw.massive_daily as select * from (values ('MSFT'), ('AAPL'), ('XYZ')) t(ticker)")
    before = (tmp_path / "prod" / "warehouse.duckdb").read_bytes()
    seed.seed()
    with duckdb.connect(str(tmp_path / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
        bars = {t for (t,) in con.execute("select ticker from raw.massive_daily").fetchall()}
        facts = {cik for (cik,) in con.execute("select cik from raw.sec_facts").fetchall()}
        companies = {cik for (cik,) in con.execute("select cik from raw.sec_companies").fetchall()}
        tags = con.execute("select count(*) from raw.sec_tags").fetchone()
        in_pool = {cik for (cik,) in con.execute("select cik from clean.pool").fetchall()}
    assert facts == companies == in_pool == {789019, 320193, 1418091}
    assert tags == (1,)  # tables without companies come whole
    assert bars == {"MSFT", "AAPL"}  # a table keyed by ticker keeps the listed companies' tickers
    assert built == ["clean", "features"]
    assert (tmp_path / "prod" / "warehouse.duckdb").read_bytes() == before


def test_a_ticker_that_matches_no_company_stops_the_seed_and_is_named(env, tmp_path, monkeypatch):
    env("dev")
    prod_copy(tmp_path, [789019])
    dev_list(tmp_path, monkeypatch, "MSFT", "NOPE", 999)
    with pytest.raises(RuntimeError, match="NOPE, 999"):
        seed.seed()
    assert not (tmp_path / "warehouse" / "warehouse.duckdb").exists()
