"""The models repo's build. alphastream-next-models, Kevin's private repo, makes its own layers from this warehouse's.
Its tables, their names and their formulas stay there. This holds only how to find it and run it, as the old system's
pipeline ran its private dbt project after its own.

The models-build job runs it on the live warehouse like any build, and the daily run starts that job once it
succeeds. The repo is mounted where MODELS_DIR points. Its build.py has build(con), and the map's entries for what it
makes, in the shape of catalog.py's: LAYERS, BUILT_FROM, KEYS and LINKS. Every job's map takes them in, so its tables
sit on the map like any other. Without the setting or the file there is nothing to build, and the job says so.

Production takes it only from the repo's main branch, so a change still being worked on never reaches its numbers."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from engine import config

ENTRY = "build.py"
# the map's entries it may give, each a dict or a list like catalog.py's
ENTRIES = {"LAYERS": dict, "BUILT_FROM": dict, "KEYS": dict, "LINKS": list}


def branch(folder: Path) -> str | None:
    """The branch the repo's folder has checked out, read from git's HEAD. None when it is on none."""
    try:
        head = (folder / ".git" / "HEAD").read_text().strip()
    except OSError:
        return None
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: refs/heads/") else None


def why_not(folder: Path | None) -> str | None:
    """Why there is no build to run, or None when there is one."""
    if folder is None:
        return "no models repo: MODELS_DIR is not set"
    if not (folder / ENTRY).exists():
        return f"no models repo at {folder}: it has no {ENTRY}"
    if config.is_prod() and branch(folder) != "main":
        return f"the models repo at {folder} is on {branch(folder) or 'no branch'}: production builds only main"
    return None


def find() -> ModuleType | None:
    """The models repo's build.py, loaded, or None when there is none to run."""
    folder = config.models_dir()
    if folder is None or why_not(folder):
        return None
    sys.path.insert(0, str(folder))  # its build.py imports the repo's own packages
    try:
        spec = importlib.util.spec_from_file_location("models_repo_build", folder / ENTRY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(folder))
    return module


def entries() -> dict[str, dict | list]:
    """The map's entries the models repo gives for its tables, each empty without one. A build.py that cannot be
    read gives none, and says so: the map is for looking, so it never fails a job. A MODELS_DIR that holds no build to
    run says so too, as the empty folder the deploy's jobs once mounted: without it the map loses the repo's arrows."""
    folder = config.models_dir()
    reason = why_not(folder) if folder is not None else None
    if reason:
        print(f"map: the models repo's entries are left out: {reason}", flush=True)
    try:
        build = find()
    except Exception as e:
        print(f"map: the models repo's entries are left out. {type(e).__name__}: {e}", flush=True)
        build = None
    return {name: shape(getattr(build, name, ())) for name, shape in ENTRIES.items()}
