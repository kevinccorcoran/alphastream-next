"""Tests never touch the real data folder, the live warehouse or this machine's .env.

Importing the status page draws its page once, which reads the copy in the data folder. So before any test
module is imported, the data folder points at an empty temporary one. Tests that need data set their own."""

import os
import tempfile

import duckdb
import pytest

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="engine-tests-")
os.environ.pop("LIVE_DIR", None)

from engine import clean, config, massive, old_prices, pool, price_index, sec  # noqa: E402  (after DATA_DIR is set)


@pytest.fixture(autouse=True)
def no_env_file(monkeypatch):
    """Settings come only from what a test sets, never from this machine's .env."""
    monkeypatch.setattr(config, "_env_file", lambda: {})


@pytest.fixture
def pages_of_2024(monkeypatch):
    """Old report pages read up to 2026: the test company's reports are of 2024 and 2025 (clean.PAGES_BEFORE)."""
    monkeypatch.setattr(clean, "PAGES_BEFORE", "2026-01-01")


@pytest.fixture
def env(monkeypatch, tmp_path):
    """An environment with its own data folder and live warehouse, and a production copy to seed from.
    Call it with the environment's name: env("dev")."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LIVE_DIR", str(tmp_path / "warehouse"))
    monkeypatch.setenv("PROD_DATA", str(tmp_path / "prod"))

    def use(name: str):
        monkeypatch.setenv("ENGINE_ENV", name)

    return use


@pytest.fixture
def empty_warehouse():
    """Every raw table and an empty pool, in memory: what the clean and features builds read."""
    con = duckdb.connect()
    con.execute("create schema raw")
    for table, columns in sec.TABLES.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute(f"create table raw.price_index ({price_index.TABLE})")
    for table, columns in {**massive.TABLES, **old_prices.TABLES}.items():
        con.execute(f"create table raw.{table} ({columns})")
    con.execute("create schema clean")
    con.execute(f"create table clean.pool ({pool.TABLE})")
    return con
