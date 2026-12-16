"""The system picture (tools/system_architecture.d2) stays true to what runs.

The front end's Map tab draws it as the System view, and the README shows a copy of it. It is drawn by hand, so
nothing else would notice when the system changes and the picture does not. Each real part of the system is named
here with the box that draws it. A new container, step, source, layer, backed up folder or launchd job with no box,
a box that is gone, a line whose ends are not boxes, a changed run time or time zone, or a README copy older than
the picture fails the build."""

import hashlib
import re
import subprocess
from pathlib import Path

import yaml

from engine import backup, catalog, pipeline

ROOT = Path(__file__).resolve().parents[1]
PICTURE = ROOT / "tools" / "system_architecture.d2"
CHECKSUM = ROOT / "docs" / "pictures" / "system_architecture.sha256"

# rule: Each container compose starts, and its box. None means it is left out of the picture, and why
SERVICES = {
    "engine": "mac.docker.engine",
    "daemon": "mac.docker.dagster",
    "webserver": "mac.see.page",
    "status-page": "mac.see.status",  # Next's own small page. The front end Kevin uses is the dash app, in ELSEWHERE
    "seed": None,  # fills dev and staging only. The picture shows production
}

# rule: Each step the daily run builds, and its box
STEPS = {
    "raw/sec": "mac.docker.live.raw",
    "raw/price_index": "mac.docker.live.raw",
    "clean/fundamentals": "mac.docker.live.clean",
    "features/ratios": "mac.docker.live.features",
    "backup/raw": "backup",
}

# rule: Where each step that brings data in fetches it from, and its box under Data sources
SOURCES = {
    "raw/sec": "apis.sec",
    "raw/price_index": "apis.fred",
}

# rule: Each layer of the warehouse, and its box inside the live warehouse
LAYERS = {
    "raw": "mac.docker.live.raw",
    "clean": "mac.docker.live.clean",
    "features": "mac.docker.live.features",
    "report": "mac.docker.live.report",  # views on clean, for looking only. No step builds it
    "defects": "mac.docker.live.defects",  # each fix's problem rows, kept by its merge and deploy
}

# rule: Each folder the backup sends, by its name in the data folder, and its box under Data folder
BACKED_UP = {
    "raw": "mac.data.files",
    "map": "mac.data.map",  # the map's dated versions, which nothing could make again
}

# rule: Each launchd job in tools/launchd, and its box
LAUNCHD = {
    "com.alphastream-next.trial.plist": "mac.fix",  # runs the trials and the merge and deploys the front end asks for
}

# rule: What the front end reads from outside this repo, and its box: Kevin asked for both on 2026-12-02
READS = {
    "the test suite (alphastream-allure), which runs the checks": "mac.allure",
    "the tickets on GitHub": "github",
}

# rule: What runs on this Mac from another repo, and its box
ELSEWHERE = {
    "the dashboard Kevin uses (the dash repo, its own container)": "mac.see.dashboard",
}

# words that set how a box is drawn, not boxes of their own
SKIP = {"vars", "classes", "style", "label", "d2-config", "icon", "shape", "near", "width", "height", "class"}
SKIP |= {"grid-columns", "grid-rows", "grid-gap"}  # the live warehouse stands its layers in a grid
SKIP |= {"direction"}
KEY = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
BOX = re.compile(rf"^({KEY})\s*:\s*(.*)$")  # a box: its key, then its label
LINE = re.compile(rf"^({KEY})\s*(<->|->|<-|--)\s*({KEY})\s*(?::\s*(.*))?$")  # a line: its two ends, then its label
HELPER = '""'  # a box with no name is a joint or a spacer: it shapes the layout and is not a part of the system


def code(line: str) -> str:
    """The line without its comment. A # inside quotes, as in a color, is no comment."""
    quoted = False
    for i, char in enumerate(line):
        if char == '"' and (i == 0 or line[i - 1] != "\\"):
            quoted = not quoted
        elif char == "#" and not quoted:
            return line[:i].strip()
    return line.strip()


def declared(text: str) -> dict[str, str]:
    """Every box the picture declares, by its full key such as mac.docker.engine, with its label as written."""
    found, path = {}, []
    for line in map(code, text.splitlines()):
        if not line:
            continue
        if line == "}":
            path.pop()
            continue
        match = BOX.match(line)
        if LINE.match(line) or not match:
            continue
        key, label = match.groups()
        opens = line.endswith("{") and line.count("{") > line.count("}")
        if key.split(".")[0] in SKIP or (path and path[0] in SKIP):
            if opens:
                path.append(key)
            continue
        found[".".join([*path, key])] = label.split("{")[0].strip()
        if opens:
            path.append(key)
    return found


def boxes(text: str) -> set[str]:
    """Every box that draws a part of the system: the joints and the spacer are left out."""
    return {key for key, label in declared(text).items() if label != HELPER}


def helpers(text: str) -> set[str]:
    return {key for key, label in declared(text).items() if label == HELPER}


def label(written: str | None) -> str:
    """A line's label as it reads, on one line: "Daily 13:00\\nAmsterdam" {class: x} reads Daily 13:00 Amsterdam."""
    written = (written or "").strip()
    if written.startswith('"'):
        written = written[1 : written.index('"', 1)]
    else:
        written = written.split("{")[0]
    return " ".join(written.replace("\\n", " ").split())


def parts(text: str) -> list[tuple[str, str, str]]:
    """Every line as written, from where it starts to where its arrow points, with its label. A line written from its
    arrow's end (a <- b) is turned the way it points: (b, a). A joint's line (a -- joint) runs as it is written."""
    found, path = [], []
    for line in map(code, text.splitlines()):
        if line == "}":
            path.pop()
            continue
        if match := LINE.match(line):
            start, arrow, end, words = match.groups()
            start, end = (".".join([*path, key]) for key in (start, end))
            found.append((end, start, label(words)) if arrow == "<-" else (start, end, label(words)))
        elif (match := BOX.match(line)) and line.endswith("{") and line.count("{") > line.count("}"):
            path.append(match.group(1))
    return found


def lines(text: str) -> list[tuple[str, str, str]]:
    """Every line the picture draws, from box to box. A line through a joint counts once, from where it starts to
    where it ends, with the label of whichever part has one."""
    joints, written = helpers(text), parts(text)
    found = [(start, end, words) for start, end, words in written if start not in joints and end not in joints]
    for joint in joints:
        into = [(start, words) for start, end, words in written if end == joint]
        out = [(end, words) for start, end, words in written if start == joint]
        found += [(start, end, first or then) for start, first in into for end, then in out]
    return found


def drawn(text: str) -> str:
    """What the drawing is made from: the picture without its comment lines and blank lines. make system-picture
    saves its checksum beside the README's copy, with grep -v: the same lines, each with its newline."""
    return "".join(f"{line}\n" for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))


def compose_services() -> set[str]:
    return set(yaml.safe_load((ROOT / "compose.yaml").read_text())["services"])


def test_the_picture_reader_finds_nested_boxes():
    text = 'vars: {\n  d2-config: {pad: 4}\n}\nmac: Mac {\n  style: {fill: "#000"}\n  a: A {class: icon}\n}\nb: B\n'
    assert boxes(text) == {"mac", "mac.a", "b"}


def test_the_picture_reader_skips_the_words_that_lay_a_grid_out():
    text = "wh: Warehouse {\n  grid-columns: 1\n  grid-gap: 64\n  raw: Raw {class: icon}\n}\n"
    assert boxes(text) == {"wh", "wh.raw"}


def test_the_picture_reader_keeps_joints_and_spacers_apart_from_boxes():
    text = 'a: A {\n  j: "" {shape: rectangle; style: {fill: "#4ade80"}}\n}\nk: "" {width: 1}\nb: B {class: icon}\n'
    assert boxes(text) == {"a", "b"}
    assert helpers(text) == {"a.j", "k"}


def test_the_picture_reader_turns_each_line_the_way_its_arrow_points():
    text = (
        'a: A\nb: B\nc: C\nj: "" {width: 12}\n'
        'a <- b: "Daily 13:00\\nAmsterdam" {class: orchestrate}\n'
        "c -- j: Fetch {class: ingest}\n"
        "j -> a: {class: ingest}\n"
        "b -> c: Try fix, Deploy {class: x}  # a comment\n"
    )
    assert sorted(lines(text)) == [
        ("b", "a", "Daily 13:00 Amsterdam"),
        ("b", "c", "Try fix, Deploy"),
        ("c", "a", "Fetch"),
    ]


def test_every_container_is_named_here_with_its_box():
    missing = compose_services() - SERVICES.keys()
    assert not missing, f"{sorted(missing)}: draw them in {PICTURE.name}, then name their box in SERVICES"
    gone = SERVICES.keys() - compose_services()
    assert not gone, f"{sorted(gone)} no longer run: take them out of {PICTURE.name} and of SERVICES"


def test_every_step_of_the_daily_run_is_named_here_with_its_box():
    steps = {"/".join(key.path) for key in pipeline.defs.resolve_all_asset_keys()}
    assert steps == STEPS.keys(), f"steps that run: {sorted(steps)}. Draw each one and name its box in STEPS"


def test_every_step_that_brings_data_in_has_its_source_drawn():
    fetching = {step for step in STEPS if step.startswith("raw/")}
    assert fetching == SOURCES.keys(), (
        f"steps that bring data in: {sorted(fetching)}. Draw where each one fetches "
        "from under Data sources and name its box in SOURCES"
    )


def test_every_layer_is_named_here_with_its_box():
    assert catalog.LAYERS.keys() == LAYERS.keys(), "a layer was added or removed: draw it, then update LAYERS"


def test_every_launchd_job_is_named_here_with_its_box():
    jobs = {plist.name for plist in (ROOT / "tools" / "launchd").glob("*.plist")}
    assert jobs == LAUNCHD.keys(), f"launchd jobs: {sorted(jobs)}. Draw each one and name its box in LAUNCHD"


def test_every_box_named_here_is_in_the_picture():
    drawn_boxes = boxes(PICTURE.read_text())
    every = (SERVICES, STEPS, SOURCES, LAYERS, BACKED_UP, LAUNCHD, READS, ELSEWHERE)
    named = {box for part in every for box in part.values() if box}
    assert not named - drawn_boxes, f"{sorted(named - drawn_boxes)} are not in {PICTURE.name}"


def test_the_live_warehouse_draws_only_layers_that_exist():
    drawn_boxes = {box for box in boxes(PICTURE.read_text()) if box.startswith("mac.docker.live.")}
    assert drawn_boxes == {box for box in LAYERS.values() if box}, "the live warehouse shows a layer that is not built"


def test_every_line_runs_between_boxes_the_picture_declares():
    # rule: A line to a key that is not declared would draw a new box of its own, so a misspelt key shows as a box
    text = PICTURE.read_text()
    known = boxes(text) | helpers(text)
    loose = {end for line in parts(text) for end in line[:2]} - known
    assert not loose, f"lines in {PICTURE.name} reach {sorted(loose)}, which it does not declare"


def test_the_daily_run_line_says_its_time_and_time_zone():
    # rule: The scheduler's line says when the daily run starts, in the city of the time zone the schedule keeps
    zone = pipeline.daily_schedule.execution_timezone
    assert zone == pipeline.AMSTERDAM.key, "the schedule and the catch-up count their hours in one time zone"
    city = zone.split("/")[-1].replace("_", " ")
    said = {
        words
        for start, end, words in lines(PICTURE.read_text())
        if (start, end) == (SERVICES["daemon"], SERVICES["engine"])
    }
    assert said == {f"Daily {pipeline.RUN_AT}:00 {city}"}, (
        f"the daily run starts at {pipeline.RUN_AT}:00, {city} time: the scheduler's line to the jobs says so"
    )


def test_the_backup_line_says_it_runs_daily():
    # rule: The backup is a step of the daily run, right after the fetch. Its line said Nightly until 2026-12-03
    assert "backup/raw" in STEPS, "the backup is no longer a step of the daily run: say on its line when it runs"
    said = {words for start, end, words in lines(PICTURE.read_text()) if end == "backup"}
    assert "Daily" in said, "the backup runs in the daily run: its line from the raw files says so"


def test_the_lines_into_the_backup_come_from_exactly_the_folders_it_sends(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RESTIC_REPOSITORY", "b2:bucket:alphastream-next")
    for folder in BACKED_UP:
        (tmp_path / folder).mkdir()
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda args, env, check: calls.append(args))
    assert backup.backup()
    sent = {Path(args[2]).relative_to(tmp_path).as_posix() for args in calls if args[1] == "backup"}
    assert sent == BACKED_UP.keys(), f"the backup sends {sorted(sent)}: draw each folder and name its box in BACKED_UP"
    into = {start for start, end, _ in lines(PICTURE.read_text()) if end == "backup"}
    assert into == set(BACKED_UP.values()), f"lines into the backup come from {sorted(into)}, not from what it sends"


def test_the_readme_copy_is_drawn_from_the_picture_as_it_is():
    saved = CHECKSUM.read_text().split()[0]
    now = hashlib.sha256(drawn(PICTURE.read_text()).encode()).hexdigest()
    assert saved == now, f"{PICTURE.name} changed since the README's copy was drawn: make system-picture"
