# Contributing

The repo is public. The models Kevin builds live in a private repo of their own, `alphastream-next-models`: ask Kevin for an invite to it on GitHub.

The words used here, one for each thing, are in [docs/words.md](docs/words.md).

## What's where
- `src/engine`: the pipeline, one file per source, layer or job. [Its README](src/engine/README.md) says what each file does.
- `src/status_page`: the status page, at http://localhost:8060.
- `tests`: the unit tests, named after the files they test.
- `tools`: the trial and deploy scripts, the diagrams and their icons.
- `docs`: how to run it, the words used here, and the README's pictures.
- `envs`: the settings that differ for staging and dev.
- `dagster_home`: Dagster's own settings.

## Set up
Install git, Docker (OrbStack or Docker Desktop on a Mac) and uv (https://docs.astral.sh/uv/). Then:

    git clone git@github.com:kevinccorcoran/alphastream-next.git
    cd alphastream-next
    make setup     # packages from the lock, .env from the example, git hooks
    make check     # what CI checks: lint, format, tests and Dagster's definitions

The tests need no data and no network. To run the pipeline yourself, put your own name and email in
`SEC_USER_AGENT` in `.env` (the SEC requires one on every request), put a key from massive.com in `MASSIVE_API_KEY`
(its free plan is enough) and keep about 20 GB free. Then:

    make build
    make job JOB=sec-fetch-history    # once: the SEC's history, a few GB
    make up                           # Dagster at http://localhost:3000, the status page at http://localhost:8060

To work on the code against real data without touching production, use dev: the companies in `TICKERS_SUB` in `src/engine/targets.py`, rebuilt in seconds. Edit the list, then seed again.

    make env-init ENV=dev    # once: its own warehouse and run log
    make seed ENV=dev        # a sample of companies from production's copy
    make deploy ENV=dev      # your branch's code: Dagster at http://localhost:3002, the status page at http://localhost:8062

## Making a change
1. Branch from main. Never commit on main: the hook refuses it.
2. Before you push: `make fmt`, then `make check`.
3. Open a pull request and fill in its template. CI must pass.
4. Kevin reviews and merges it with a merge commit, so every change keeps its own commits.
5. No AI attribution lines in commits or pull requests. The shared Claude Code settings leave them out, and CI refuses them.
6. Packages change only with `uv add` or `uv lock`. Commit `uv.lock` with the change.

## The data rules
`CLAUDE.md` holds them all. In short:
- Raw pulls stay exactly as received. A new version is a new file.
- Every row says when it arrived (`fetched_at`), and every number when it became public (`public_at`).
- A restated number keeps both versions. A feature uses only what was public on its decision date, and a check fails the build otherwise.
- Trading days only. Returns include dividends and splits. Delisted companies stay in.
- Only the engine opens the live warehouse, inside Docker. Everything else reads the copy in the data folder.

## Decisions that stay Kevin's
The data sources, what the model predicts, and each test's win condition, holdout and readout date.
Ask before building on any of them.

## Never commit
`.env`, anything under `data/`, keys or passwords. The hooks refuse `.env` and `data/`.

## Diagrams
The pictures in `tools/` come from their `.d2` files. `make diagrams` redraws them with Docker alone.
The system picture has no picture file in `tools/`: the front end draws `tools/system_architecture.d2` on its Map tab
(System) as main has it, so a change shows there once it is merged. `make diagrams` leaves it out. The README shows a
dated copy, `docs/pictures/system_architecture.png`. `make system-picture` draws it again as the Map tab does and
saves the picture's checksum beside it. The tests fail when the picture changed and the copy did not.
