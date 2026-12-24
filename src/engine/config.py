"""Where the data lives. Every path comes from here, so nothing else needs to know the repo's name.

The live warehouse sits inside Docker and only the engine opens it. DuckDB's file lock does not reach
from the Mac into Docker, so programs on the Mac open the copy instead, which every job refreshes."""

import os
import shutil
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]


def _env_file() -> dict:
    path = ROOT / ".env"
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def setting(name: str, default: str = "") -> str:
    return os.environ.get(name) or _env_file().get(name) or default


ENVIRONMENTS = ("dev", "staging", "prod")


def environment() -> str:
    """Which environment this is: dev, staging or prod, and prod when unset. Each has its own warehouse,
    data folder and run log. Only prod runs the schedule, pulls from the SEC on its own and backs up."""
    env = setting("ENGINE_ENV", "prod")
    if env not in ENVIRONMENTS:
        raise ValueError(f"ENGINE_ENV must be one of {', '.join(ENVIRONMENTS)}, not {env!r}")
    return env


def is_prod() -> bool:
    return environment() == "prod"


def models_dir() -> Path | None:
    """Where the models repo (alphastream-next-models, private) is: mounted at /models in Docker. None when unset."""
    folder = setting("MODELS_DIR")
    return Path(folder).expanduser() if folder else None


def data_dir() -> Path:
    return Path(setting("DATA_DIR") or ROOT / "data").expanduser()


def raw_dir(source: str) -> Path:
    return data_dir() / "raw" / source


def old_pages_dir() -> Path:
    """The old report pages, each in a folder of its own: old_pages/<cik>/<accession number>/. A folder holds the
    report's main document and any EX-13, each gzipped as it came inside the filing, and note.json, written last: the
    filing's URL, when it arrived and its checksum. A folder without note.json is a fetch cut short."""
    return data_dir() / "old_pages"


def live_warehouse() -> Path:
    """Set only inside the engine's container, so nothing on the Mac can open it by mistake."""
    live_dir = setting("LIVE_DIR")
    if not live_dir:
        raise RuntimeError(
            "The live warehouse is inside Docker. Run jobs with: docker compose run --rm engine <job>. "
            f"To look at the data, open the copy: {warehouse_copy()}"
        )
    return Path(live_dir) / "warehouse.duckdb"


def warehouse_copy() -> Path:
    return data_dir() / "warehouse.duckdb"


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """The live warehouse. Only the engine opens it, one job at a time.
    It takes a share of this Mac, not all of it: on 2026-11-03 a build on every core starved the old
    system's Postgres, which reset. Past its memory, DuckDB spills to disk instead of failing."""
    path = live_warehouse()
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only, config=duckdb_settings())


def duckdb_settings() -> dict:
    return {"threads": int(setting("ENGINE_THREADS", "4")), "memory_limit": setting("ENGINE_MEMORY") or memory()}


CAP = Path("/sys/fs/cgroup/memory.max")  # the container's memory cap: a number of bytes, or "max" for none


def memory(cap: Path = CAP) -> str:
    """DuckDB's memory when ENGINE_MEMORY is unset: 3GB, or half the container's cap when that is less.
    Inside the daemon's container a job shares the cap with the daemon and its code server, and DuckDB needs
    some room past its own limit: on 2026-11-25 a clean build with DuckDB at 3GB took the daemon past 4g and
    was killed."""
    try:
        half = int(cap.read_text()) // 2 // 10**6
    except (OSError, ValueError):
        return "3GB"
    return "3GB" if half >= 3000 else f"{half}MB"


def connect_copy() -> duckdb.DuckDBPyConnection:
    """The copy, read only. Any number of readers can hold it while the engine runs."""
    return duckdb.connect(str(warehouse_copy()), read_only=True)


def compact() -> None:
    """Rewrite the closed live warehouse into a fresh file, so the space a reload freed goes back to the disk.
    DuckDB reuses freed space but never returns it, so without this a smaller reload leaves a bigger file."""
    live = live_warehouse()
    fresh = live.with_name(live.name + ".compact")
    fresh.unlink(missing_ok=True)
    with duckdb.connect(config=duckdb_settings()) as con:
        con.execute(f"attach '{live}' as old (read_only)")
        con.execute(f"attach '{fresh}' as new")
        con.execute("copy from database old to new")
    os.replace(fresh, live)


def publish_copy() -> Path:
    """Swap a fresh copy of the closed live warehouse in beside the raw files.
    Readers holding the old copy keep it until they reconnect, and none ever sees half a file."""
    live, copy = live_warehouse(), warehouse_copy()
    if live.with_name(live.name + ".wal").exists():
        raise RuntimeError(f"{live} is still open or was not closed cleanly")
    copy.parent.mkdir(parents=True, exist_ok=True)
    tmp = copy.with_name(copy.name + ".new")  # never .tmp: DuckDB names its spill folder for a database that way
    shutil.copyfile(live, tmp)
    copy.with_name(copy.name + ".wal").unlink(
        missing_ok=True
    )  # a reader's leftover log must not replay onto the new copy
    os.replace(tmp, copy)
    return copy
