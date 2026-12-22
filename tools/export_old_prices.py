"""Export the old system's prices from its Postgres, once, as received: run on the Mac, beside its container.

    uv run python tools/export_old_prices.py

Each table goes to $DATA_DIR/raw/old_system/history/<stamp>/<table>.csv.gz, exactly as Postgres writes it, with one
line in that folder's notes.jsonl: where it came from (no password), the query, when, its bytes, sha256 and rows, the
bytes and sha256 counted before the compression, as for every other raw file. Then `make job JOB=old-prices-load`.

Never the old system's cdm tables: they fill each weekend with the next session's values."""

import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime

from engine import config

CONTAINER = os.environ.get("OLD_POSTGRES", "staging-postgres")
DATABASE = "staging"
MIN_FREE_GB = 5  # about 1 GB is written
TABLES = {  # each table, and the order its rows are written in
    "api_data_ingestion_massive": "ticker, date",
    "api_data_ingestion_massive_delisted": "ticker, date",
    "massive_splits": "ticker, execution_date, id",
    "massive_dividends": "ticker, ex_dividend_date, id",
    "ticker_metadata": "ticker",
}


class _Kept(io.RawIOBase):
    """The export's bytes, read once: each is written to the file, counted and hashed on its way to the reader."""

    def __init__(self, source, out):
        self.source, self.out, self.digest, self.received = source, out, hashlib.sha256(), 0

    def readable(self):
        return True

    def readinto(self, buffer):
        chunk = self.source.read(len(buffer))
        self.digest.update(chunk)
        self.received += len(chunk)
        self.out.write(chunk)
        buffer[: len(chunk)] = chunk
        return len(chunk)


def export(table: str, order: str, folder) -> dict:
    query = f"select * from raw.{table} order by {order}"
    dest = folder / f"{table}.csv.gz"
    part = dest.with_name(dest.name + ".part")
    command = ["docker", "exec", CONTAINER, "psql", "-U", "postgres", "-d", DATABASE, "-v", "ON_ERROR_STOP=1", "-c"]
    command.append(f"copy ({query}) to stdout with (format csv, header)")
    with subprocess.Popen(command, stdout=subprocess.PIPE) as psql, gzip.open(part, "wb") as out:
        kept = _Kept(psql.stdout, out)
        rows = sum(1 for _ in csv.reader(io.TextIOWrapper(io.BufferedReader(kept), encoding="utf-8", newline=""))) - 1
    if psql.returncode:
        part.unlink()
        raise RuntimeError(f"raw.{table} was not exported: psql ended with {psql.returncode}")
    part.rename(dest)
    note = {
        "file": dest.name,
        "source": f"docker container {CONTAINER}, database {DATABASE}",
        "query": query,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bytes": kept.received,
        "sha256": kept.digest.hexdigest(),
        "rows": rows,
    }
    with open(folder / "notes.jsonl", "a") as f:
        f.write(json.dumps(note) + "\n")
    return note


def main() -> None:
    history = config.raw_dir("old_system") / "history"
    history.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(history).free / 1e9
    if free < MIN_FREE_GB:
        sys.exit(f"{history} has {free:.1f} GB free: the export needs {MIN_FREE_GB}")
    folder = history / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir()  # a new folder each time: an export is never written over
    for table, order in TABLES.items():
        note = export(table, order, folder)
        print(f"old system: raw.{table}: {note['rows']:,} rows, {note['bytes'] / 1e6:,.0f} MB", flush=True)
    print(f"old system: exported to {folder}. Next: make job JOB=old-prices-load", flush=True)


if __name__ == "__main__":
    main()
