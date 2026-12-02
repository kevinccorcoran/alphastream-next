"""The system picture (tools/system_architecture.d2) stays true to what runs.

The dashboard's Map tab draws it as the System view. It is drawn by hand, so nothing else would notice when the
system changes and the picture does not. Each real part of the system is named here with the box that draws it.
A new container, step or layer with no box, a box that is gone, or a changed run time fails the build."""

import re
from pathlib import Path

import yaml

from engine import catalog, pipeline

ROOT = Path(__file__).resolve().parents[1]
PICTURE = ROOT / "tools" / "system_architecture.d2"

# rule: Each container compose starts, and its box. None means it is left out of the picture, and why
SERVICES = {
    "engine": "mac.docker.engine",
    "daemon": "mac.docker.dagster",
    "webserver": "mac.see.page",
    "app": "mac.see.dashboard",
    "seed": None,  # fills dev and staging only. The picture shows production
}

# rule: Each step the daily run builds, and its box
STEPS = {
    "raw/sec": "mac.docker.live.raw",
    "raw/price_index": "mac.docker.live.raw",
    "clean/fundamentals": "mac.docker.live.clean",
    "features/ratios": "mac.docker.live.features",
    "backup/raw": "backup.b2",
}

# rule: Each layer of the warehouse, and its box inside the live warehouse
LAYERS = {
    "raw": "mac.docker.live.raw",
    "clean": "mac.docker.live.clean",
    "features": "mac.docker.live.features",
    "report": None,  # views for looking only. No step builds it
    "defects": None,  # each fix's problem rows, kept by its merge and deploy. The daily run never touches them
}

# rule: What the dashboard reads from outside this repo, and its box: Kevin asked for both on 2026-12-02
READS = {
    "the test suite (alphastream-allure), which runs the checks": "mac.allure",
    "the tickets on GitHub": "apis.github",
}

SKIP = {"vars", "classes", "style", "label", "d2-config", "icon", "shape", "near", "width", "height", "class"}
BOX = re.compile(r"^([A-Za-z0-9_-]+)\s*:")  # a box: its key, then its label


def boxes(text: str) -> set[str]:
    """Every box the picture declares, by its full key such as mac.docker.engine."""
    found, path = set(), []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip() if not line.lstrip().startswith("#") else ""
        if not line:
            continue
        if line == "}":
            path.pop()
            continue
        match = BOX.match(line)
        if "->" in line or "--" in line or not match:
            continue
        key = match.group(1)
        opens = line.endswith("{") and line.count("{") > line.count("}")
        if key in SKIP or (path and path[0] in SKIP):
            if opens:
                path.append(key)
            continue
        found.add(".".join([*path, key]))
        if opens:
            path.append(key)
    return found


def compose_services() -> set[str]:
    return set(yaml.safe_load((ROOT / "compose.yaml").read_text())["services"])


def test_the_picture_reader_finds_nested_boxes():
    text = 'vars: {\n  d2-config: {pad: 4}\n}\nmac: Mac {\n  style: {fill: "#000"}\n  a: A {class: icon}\n}\nb: B\n'
    assert boxes(text) == {"mac", "mac.a", "b"}


def test_every_container_is_named_here_with_its_box():
    missing = compose_services() - SERVICES.keys()
    assert not missing, f"{sorted(missing)}: draw them in {PICTURE.name}, then name their box in SERVICES"
    gone = SERVICES.keys() - compose_services()
    assert not gone, f"{sorted(gone)} no longer run: take them out of {PICTURE.name} and of SERVICES"


def test_every_step_of_the_daily_run_is_named_here_with_its_box():
    steps = {"/".join(key.path) for key in pipeline.defs.resolve_all_asset_keys()}
    assert steps == STEPS.keys(), f"steps that run: {sorted(steps)}. Draw each one and name its box in STEPS"


def test_every_layer_is_named_here_with_its_box():
    assert catalog.LAYERS.keys() == LAYERS.keys(), "a layer was added or removed: draw it, then update LAYERS"


def test_every_box_named_here_is_in_the_picture():
    drawn = boxes(PICTURE.read_text())
    named = {box for part in (SERVICES, STEPS, LAYERS, READS) for box in part.values() if box}
    assert not named - drawn, f"{sorted(named - drawn)} are not in {PICTURE.name}"


def test_the_live_warehouse_draws_only_layers_that_exist():
    drawn = {box for box in boxes(PICTURE.read_text()) if box.startswith("mac.docker.live.")}
    assert drawn == {box for box in LAYERS.values() if box}, "the live warehouse shows a layer that is not built"


def test_the_picture_shows_the_daily_run_time():
    assert f"Daily {pipeline.RUN_AT}:00" in PICTURE.read_text(), f"the daily run starts at {pipeline.RUN_AT}:00"
