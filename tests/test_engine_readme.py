"""The engine folder's README says what each file does, so a new or renamed file comes with its line."""

import re
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "src" / "engine"
README = (ENGINE / "README.md").read_text(encoding="utf-8")


def test_the_engine_readme_has_a_line_for_every_file():
    files = sorted(p.relative_to(ENGINE).as_posix() for p in ENGINE.rglob("*.py") if p.name != "__init__.py")
    folders = sorted(f"{p.name}/" for p in ENGINE.iterdir() if (p / "__init__.py").exists())
    missing = [name for name in [*folders, *files] if f"`{name}`:" not in README]
    assert not missing, f"src/engine/README.md has no line for {', '.join(missing)}"


def test_the_engine_readme_names_only_files_that_exist():
    named = set(re.findall(r"`([a-z_/]+\.py)`", README))
    gone = sorted(name for name in named if not (ENGINE / name).exists())
    assert not gone, f"src/engine/README.md names files that are gone: {', '.join(gone)}"
