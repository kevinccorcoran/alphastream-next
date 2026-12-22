"""Makes a container's icon for the system picture: a tool's icon with Docker's whale in its corner.

    uv run --with pillow python tools/container_icon.py dagster dashboard allure

Each name is an icon in tools/icons, and <name>-docker.png is written beside it. The system picture draws a
container with it (class container in tools/system_architecture.d2), so the containers can be counted at a glance.
Pillow is asked for here alone: nothing that runs needs it, so it is not one of the repo's packages."""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ICONS = Path(__file__).resolve().parent / "icons"
CANVAS = 320  # the tool's icon keeps its 256 pixels at the top left, so the whale adds to it and covers one corner
TOOL = 256
DISC = 164  # a disc in the Docker frames' fill, so the whale stands clear of the tool's icon
WHALE = 144
FILL = (17, 26, 46, 255)  # the fill of the picture's Docker frames, #111a2e


def container_icon(tool: str) -> Path:
    whale = Image.open(ICONS / "docker.png").convert("RGBA")
    whale = whale.crop(whale.getbbox())
    whale = whale.resize((WHALE, round(WHALE * whale.height / whale.width)), Image.LANCZOS)
    art = Image.open(ICONS / f"{tool}.png").convert("RGBA").resize((TOOL, TOOL), Image.LANCZOS)
    icon = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    icon.paste(art, (0, 0), art)
    middle = CANVAS - DISC // 2
    half = DISC // 2
    ImageDraw.Draw(icon).ellipse((middle - half, middle - half, middle + half, middle + half), fill=FILL)
    icon.paste(whale, (middle - whale.width // 2, middle - whale.height // 2), whale)
    made = ICONS / f"{tool}-docker.png"
    icon.save(made, optimize=True)
    return made


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(container_icon(name))
