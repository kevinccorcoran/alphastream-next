"""The daily backup of the raw pulls, the one part of the data that cannot be fetched again, and of the map's
versions, which cannot be made again (engine.map_versions).

restic keeps each day's as a snapshot: encrypted, versioned, and only new files travel. Nothing is ever pruned,
so a raw file deleted by mistake stays in older snapshots. The warehouse is left out: it can be rebuilt from raw.

Settings, in .env:
  RESTIC_REPOSITORY   where the backup lives, for example b2:<bucket>:alphastream-next or s3:<endpoint>/<bucket>
  RESTIC_PASSWORD     the key to the backup. Keep it in a password manager: without it nothing can be restored
  and the storage service's keys: B2_ACCOUNT_ID and B2_ACCOUNT_KEY, or AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY
Unset RESTIC_REPOSITORY means no backup, so tests and contributors need none.
Only production backs up. Dev and staging hold copies of it, and would mix their files into its snapshots."""

import os
import subprocess

from engine import config, map_versions

KEYS = (
    "RESTIC_REPOSITORY",
    "RESTIC_PASSWORD",
    "B2_ACCOUNT_ID",
    "B2_ACCOUNT_KEY",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_DEFAULT_REGION",
)
HOST = "engine"  # fixed, so each run finds the last snapshot whatever the container is called


def configured() -> bool:
    return config.is_prod() and bool(config.setting("RESTIC_REPOSITORY"))


def _env() -> dict:
    env = dict(os.environ)
    env.update({key: value for key in KEYS if (value := config.setting(key))})
    return env


def _restic(*args: str) -> None:
    try:
        subprocess.run(["restic", *args], env=_env(), check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(
            f"restic {args[0]} failed (exit {e.returncode}). A new backup needs one run of: "
            "docker compose run --rm engine backup-init"
        ) from e


def init() -> None:
    """Create the backup's repository, once. Only production has one."""
    if not config.is_prod():
        raise RuntimeError(f"Only production backs up. This is {config.environment()}.")
    _restic("init")


def backup() -> bool:
    """Send the raw folder as today's snapshot, then the map's versions as their own, then check the repository.
    False when no backup is set up."""
    if not configured():
        return False
    raw = config.data_dir() / "raw"
    _restic("backup", str(raw), "--host", HOST, "--tag", "raw")
    if map_versions.folder().exists():  # each version of the map the jobs kept. Nothing could make them again
        _restic("backup", str(map_versions.folder()), "--host", HOST, "--tag", "map")
    _restic("check")
    return True
