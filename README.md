# alphastream-next

![System architecture](tools/system_architecture.png)

A model built on company fundamentals and trading volume. It runs on this Mac with DuckDB.
The rules for building it are in `CLAUDE.md`.

## Start
    python3.11 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    cp .env.example .env
    .venv/bin/python -m pytest -q
