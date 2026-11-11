# The engine's container. It runs the same on this Mac and on a server:
#   docker compose run --rm engine <job>
# Python and every package come from .python-version and uv.lock, the same as in .venv and in CI.
FROM python:3.11.15-slim-trixie@sha256:90744cff8f32887f075c47d747a173ff333e9e98801667af93c357fa9f5e28ff

# uv installs the locked packages. Python downloads are off, so the build fails
# when this image's Python is not the one .python-version names
COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PYTHON_PREFERENCE=only-system \
    UV_PROJECT_ENVIRONMENT=/app/.venv

# restic for the nightly off-site backup of the raw pulls, from its official image, pinned by digest
COPY --from=restic/restic:0.19.1@sha256:136600b6ff6843d61d355f7f71f460a166429f35de6fd11b568fece3c9a4d510 /usr/bin/restic /usr/local/bin/restic

WORKDIR /app

# Packages first, from the lock, so a code change does not reinstall them
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

COPY dagster_home ./dagster_home
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 DAGSTER_HOME=/app/dagster_home

# A plain user runs everything and owns only what the engine writes: the data folder, the live warehouse
# and Dagster's run log. Its uid 1000 matches the first user on most Linux servers, so a data folder fits there.
RUN useradd --uid 1000 --user-group --create-home app \
 && mkdir -p /data /warehouse /dagster-data \
 && chown app:app /data /warehouse /dagster-data /app/dagster_home
USER app

ENTRYPOINT ["python", "-m", "engine"]
