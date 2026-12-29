"""The system picture (tools/system_architecture.d2) stays true to what runs.

The front end's Map tab draws it as the System view, and the README shows a copy of it. It is drawn by hand, so
nothing else would notice when the system changes and the picture does not. Each real part of the system is named
here with the box that draws it, or with why it has none. A new container, volume, step, source, backed up folder or
launchd job that is not named here, a box that is gone, a line whose ends are not boxes, a container outside a
Docker frame or without the whale on its icon, a changed run time or time zone, or a README copy older than the
picture fails the build."""

import hashlib
import re
import subprocess
from pathlib import Path

import yaml

from engine import backup, pipeline

ROOT = Path(__file__).resolve().parents[1]
PICTURE = ROOT / "tools" / "system_architecture.d2"
ICONS = ROOT / "tools" / "icons"
CHECKSUM = ROOT / "docs" / "pictures" / "system_architecture.sha256"

# rule: Each container compose starts, and its box. None means it is left out of the picture, and why
SERVICES = {
    "scheduler": "mac.docker.daemon",  # keeps the schedule and runs every job of the daily run
    "job": "mac.docker.daemon",  # a job run by hand or by a fix: the same jobs, in a container that lasts minutes
    "run-history": "mac.see.page",
    "status-page": "mac.see.status",  # Next's own small page. The front end Kevin uses is the dash app, in ELSEWHERE
    "seed": None,  # fills dev and staging only. The picture shows production
}

# rule: Each volume Docker keeps for compose, and its box. None means it is left out of the picture, and why
VOLUMES = {
    "warehouse": "mac.docker.live",
    "dagster": None,  # Dagster's own run log, a small file. The Run log line stands for it
}

# rule: Each step the daily run builds, and its box. The live warehouse is one box: its layers are the Lineage view's
STEPS = {
    "raw/sec": "mac.docker.live",
    "raw/price_index": "mac.docker.live",
    "raw/massive": "mac.docker.live",
    "clean/fundamentals": "mac.docker.live",
    "features/ratios": "mac.docker.live",
    "models/build": "mac.docker.live",
    "backup/raw": "backup",
}

# rule: Where each step that brings data in fetches it from, and its box under Data sources
SOURCES = {
    "raw/sec": "apis.sec",
    "raw/price_index": "apis.fred",
    "raw/massive": "apis.massive",
}

# rule: Each folder the backup sends, by its name in the data folder, and its box under Data folder
BACKED_UP = {
    "raw": "mac.data.files",
    "map": "mac.data.map",  # the map's dated versions, which nothing could make again
}

# rule: Each launchd job in tools/launchd, and its box. None means it is left out of the picture, and why
LAUNCHD = {
    # runs the trials and the merge and deploys the front end asks for. The picture shows what runs all day, and
    # this runs for minutes when asked: docs/running.md describes it
    "com.alphastream-next.trial.plist": None,
}

# rule: What the front end reads from outside this repo, and its box: Kevin asked for both on 2026-12-02
READS = {
    "what the test suite (alphastream-allure) found when it ran the checks": "mac.see.tests",
    "the tickets on GitHub": "github",
}

# rule: Each container that runs on this Mac from another repo, and its box
ELSEWHERE = {
    "the dashboard Kevin uses (the dash repo)": "mac.see.dashboard",
    "the test report (alphastream-allure's site)": "mac.see.tests",
}

# rule: A frame of containers says Docker in its name
DOCKER = "(Docker)"

# rule: A container's icon is its tool's icon with Docker's whale in its corner: icons/dagster-docker.png
WHALE = "-docker"

# words that set how a box is drawn, not boxes of their own
SKIP = {"vars", "classes", "style", "label", "d2-config", "icon", "shape", "near", "width", "height", "class"}
SKIP |= {"grid-columns", "grid-rows", "grid-gap"}  # a box that stands its boxes in a grid
SKIP |= {"direction"}
KEY = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
BOX = re.compile(rf"^({KEY})\s*:\s*(.*)$")  # a box: its key, then its label
LINE = re.compile(rf"^({KEY})\s*(<->|->|<-|--)\s*({KEY})\s*(?::\s*(.*))?$")  # a line: its two ends, then its label
HELPER = '""'  # a box with no name is a joint or a spacer: it shapes the layout and is not a part of the system
ICON = re.compile(r"\bicon:\s*icons/([A-Za-z0-9_-]+)\.png")  # an icon by its file's name, without the .png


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


def icons(text: str) -> dict[str, str]:
    """Each box's icon by the box's full key: dagster-docker for icons/dagster-docker.png. A box with no icon of
    its own is left out, so a frame that takes its whale from its class is too."""
    found, path = {}, []
    for line in map(code, text.splitlines()):
        if line == "}":
            path.pop()
            continue
        match = BOX.match(line)
        if not line or LINE.match(line) or not match:
            continue
        key = match.group(1)
        named = ICON.search(line)
        styling = key.split(".")[0] in SKIP or (path and path[0] in SKIP)
        if key == "icon" and named and path and path[0] not in SKIP:
            found[".".join(path)] = named.group(1)  # written on a line of its own inside its box
        elif named and not styling:
            found[".".join([*path, key])] = named.group(1)
        if line.endswith("{") and line.count("{") > line.count("}"):
            path.append(key)
    return found


def label(written: str | None) -> str:
    """A line's label as it reads, on one line: "Daily 13:00\\nAmsterdam" {class: x} reads Daily 13:00 Amsterdam."""
    written = (written or "").strip()
    if written.startswith('"'):
        written = written[1 : written.index('"', 1)]
    else:
        written = written.split("{")[0]
    return " ".join(written.replace("\\n", " ").split())


def parts(text: str) -> list[tuple[str, str, str, bool]]:
    """Every line as written, from where it starts to where its arrow points, with its label and whether it has an
    arrow. A line written from its arrow's end (a <- b) is turned the way it points: (b, a). A plain line (a -- b)
    has no arrow and stays as it is written."""
    found, path = [], []
    for line in map(code, text.splitlines()):
        if line == "}":
            path.pop()
            continue
        if match := LINE.match(line):
            start, arrow, end, words = match.groups()
            start, end = (".".join([*path, key]) for key in (start, end))
            turned = (end, start) if arrow == "<-" else (start, end)
            found.append((*turned, label(words), arrow != "--"))
        elif (match := BOX.match(line)) and line.endswith("{") and line.count("{") > line.count("}"):
            path.append(match.group(1))
    return found


def lines(text: str) -> list[tuple[str, str, str]]:
    """Every line the picture draws, from box to box. A line through joints counts once. It ends where its arrow
    points. It starts at each box its parts lead back to through the joints: a plain part (--) leads back whichever
    way it is written, because the layout reads its order, and an arrow leads back to where it starts. Its label is
    the first one met on the way back."""
    joints, written = helpers(text), parts(text)

    def back(box: str, words: str, seen: frozenset[int]) -> list[tuple[str, str]]:
        """Each box the line reaches going back from here, with its label so far."""
        if box not in joints:
            return [(box, words)]
        found = []
        for i, (start, end, said, arrow) in enumerate(written):
            if i in seen or box not in (start, end) or (arrow and end != box):
                continue
            found += back(start if end == box else end, words or said, seen | {i})
        return found

    found = []
    for i, (start, end, words, arrow) in enumerate(written):
        if end in joints or (not arrow and start in joints):
            continue  # a part that stops at a joint is counted with the arrow it leads to
        found += [(first, end, said) for first, said in back(start, words, frozenset({i}))]
    return found


def drawn(text: str) -> str:
    """What the drawing is made from: the picture without its comment lines and blank lines. make system-picture
    saves its checksum beside the README's copy, with grep -v: the same lines, each with its newline."""
    return "".join(f"{line}\n" for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))


def compose(part: str) -> set[str]:
    return set(yaml.safe_load((ROOT / "compose.yaml").read_text())[part])


def frame(box: str) -> str:
    """The frame a box stands in: mac.docker for mac.docker.daemon."""
    return box.rpartition(".")[0]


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


def test_the_picture_reader_reads_each_box_s_own_icon():
    text = (
        "classes: {\n  docker: {\n    icon: icons/docker.png\n  }\n}\n"
        "mac: Mac {\n  class: docker\n"
        "  a: A {class: container; icon: icons/a-docker.png}\n"
        "  b: B {class: icon; icon: icons/b.png; width: 124}\n"
        "  c: C {\n    icon: icons/c.png\n  }\n"
        '  j: "" {width: 12}\n}\n'
    )
    assert icons(text) == {"mac.a": "a-docker", "mac.b": "b", "mac.c": "c"}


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


def test_the_picture_reader_follows_a_line_through_every_joint_on_it():
    # two lines meet at one joint and run on through a second: each counts once, with the label met on the way
    text = (
        'a: A\nb: B\nc: C\nd: D\nj: "" {width: 12}\nk: "" {width: 12}\n'
        "a -- j: {class: ingest}\n"
        "b -- j: {class: ingest}\n"
        "j -- k: Daily {class: ingest}\n"
        "k -> c: {class: ingest}\n"
        "k -> d: {class: ingest}\n"
    )
    assert sorted(lines(text)) == [
        ("a", "c", "Daily"),
        ("a", "d", "Daily"),
        ("b", "c", "Daily"),
        ("b", "d", "Daily"),
    ]


def test_the_picture_reader_reads_a_plain_part_whichever_way_it_is_written():
    # written from the arrow's end for the layout: the joint first, then the box the line comes from
    text = 'a: A\nb: B\nj: "" {width: 12}\na <- j: {class: ingest}\nj -- b: {class: ingest}\n'
    assert lines(text) == [("b", "a", "")]


def test_every_container_is_named_here_with_its_box():
    missing = compose("services") - SERVICES.keys()
    assert not missing, f"{sorted(missing)}: draw them in {PICTURE.name}, then name their box in SERVICES"
    gone = SERVICES.keys() - compose("services")
    assert not gone, f"{sorted(gone)} no longer run: take them out of {PICTURE.name} and of SERVICES"


def test_every_volume_is_named_here_with_its_box():
    assert compose("volumes") == VOLUMES.keys(), (
        f"volumes compose keeps: {sorted(compose('volumes'))}. Draw each one or say why not, in VOLUMES"
    )


def test_every_container_stands_in_a_docker_frame_and_only_what_docker_holds_does():
    # rule: The picture shows which containers the system needs. A box in a Docker frame is a container, or a volume
    text = PICTURE.read_text()
    frames = {key for key, name in declared(text).items() if DOCKER in label(name)}
    assert frames, f"no frame in {PICTURE.name} says {DOCKER}"
    containers = {box for box in SERVICES.values() if box} | set(ELSEWHERE.values())
    outside = {box for box in containers if frame(box) not in frames}
    assert not outside, f"{sorted(outside)} are containers: each stands in a frame whose name says {DOCKER}"
    held = containers | {box for box in VOLUMES.values() if box}
    others = {box for box in boxes(text) if frame(box) in frames} - held
    assert not others, f"{sorted(others)} stand in a Docker frame and are no container or volume named here"


def test_every_container_carries_the_whale_and_nothing_else_does():
    # rule: The containers can be counted on the picture: each one's icon has Docker's whale in its corner
    containers = {box for box in SERVICES.values() if box} | set(ELSEWHERE.values())
    marked = {box for box, icon in icons(PICTURE.read_text()).items() if icon.endswith(WHALE)}
    bare = containers - marked
    assert not bare, f"{sorted(bare)} are containers: give each its tool's icon with the whale (icons/*{WHALE}.png)"
    wrong = marked - containers
    assert not wrong, f"{sorted(wrong)} carry the whale and are no container named in SERVICES or ELSEWHERE"


def test_every_icon_the_picture_names_is_in_the_icons_folder():
    # rule: The front end draws the picture with the icons of the same commit, so a missing one shows as a gap
    named = set(ICON.findall(drawn(PICTURE.read_text())))
    missing = {name for name in named if not (ICONS / f"{name}.png").exists()}
    assert not missing, f"{sorted(missing)}: {PICTURE.name} names these icons and tools/icons does not hold them"


def test_every_step_of_the_daily_run_is_named_here_with_its_box():
    steps = {"/".join(key.path) for key in pipeline.defs.resolve_all_asset_keys()}
    assert steps == STEPS.keys(), f"steps that run: {sorted(steps)}. Draw each one and name its box in STEPS"


def test_every_step_that_brings_data_in_has_its_source_drawn():
    fetching = {step for step in STEPS if step.startswith("raw/")}
    assert fetching == SOURCES.keys(), (
        f"steps that bring data in: {sorted(fetching)}. Draw where each one fetches "
        "from under Data sources and name its box in SOURCES"
    )


def test_every_launchd_job_is_named_here_with_its_box():
    jobs = {plist.name for plist in (ROOT / "tools" / "launchd").glob("*.plist")}
    assert jobs == LAUNCHD.keys(), f"launchd jobs: {sorted(jobs)}. Draw each one and name its box in LAUNCHD"


def test_every_box_named_here_is_in_the_picture():
    drawn_boxes = boxes(PICTURE.read_text())
    every = (SERVICES, VOLUMES, STEPS, SOURCES, BACKED_UP, LAUNCHD, READS, ELSEWHERE)
    named = {box for part in every for box in part.values() if box}
    assert not named - drawn_boxes, f"{sorted(named - drawn_boxes)} are not in {PICTURE.name}"


def test_the_live_warehouse_is_one_box():
    # rule: This picture says what runs where. The Map tab's Lineage view draws the layers, table by table
    inside = {box for box in boxes(PICTURE.read_text()) if box.startswith(VOLUMES["warehouse"] + ".")}
    assert not inside, f"{sorted(inside)}: the layers are the Lineage view's, and the live warehouse is one box here"


def test_every_line_runs_between_boxes_the_picture_declares():
    # rule: A line to a key that is not declared would draw a new box of its own, so a misspelt key shows as a box
    text = PICTURE.read_text()
    known = boxes(text) | helpers(text)
    loose = {end for line in parts(text) for end in line[:2]} - known
    assert not loose, f"lines in {PICTURE.name} reach {sorted(loose)}, which it does not declare"


def test_the_daily_run_line_says_its_time_and_time_zone():
    # rule: The line into the scheduler says when the daily run starts, in the city of the time zone the schedule keeps
    zone = pipeline.daily_schedule.execution_timezone
    assert zone == pipeline.AMSTERDAM.key, "the schedule and the catch-up count their hours in one time zone"
    city = zone.split("/")[-1].replace("_", " ")
    said = {words for start, end, words in lines(PICTURE.read_text()) if end == SERVICES["scheduler"]}
    assert said == {f"Fetch daily {pipeline.RUN_AT:%H:%M} {city}"}, (
        f"the daily run starts at {pipeline.RUN_AT:%H:%M}, {city} time: the line into the scheduler says so"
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
