# Tools

The scripts that try and deploy fixes, and the diagrams with their icons.

## Scripts
- `try_fix.sh <pull request> <columns>`: tries a fix. Staging becomes a copy of production, is rebuilt with the pull request's code, and the two copies are compared cell by cell. The front end's Try fix button runs it.
- `merge_deploy.sh <pull request> <sha>`: puts a tried fix in production. It runs the unit tests on main with the fix merged in, then merges the pull request, deploys main and rebuilds production's numbers. Then it builds dev from the same main and refills it from production's copy. The front end's Merge and deploy button runs it, after Kevin confirms. With `--dry-run` it only checks.
- `export_old_prices.py`: exports the old system's prices from its Postgres, once, as received, for `make job JOB=old-prices-load`. Run it on the Mac, beside the old system's container.
- `trial_runner.sh`: runs the trials and deploys the front end asks for, one at a time, from the requests in `.trials/requests`.
  A deploy starts as soon as it is asked for, by day too. With `QUIET_HOURS` set, trials run only at night: first each finished night fix, tried and put live when clean, then one trial you asked for. It waits while the Mac runs on its battery,
  a production run or job goes, or the old system's Sunday run goes.
- `launchd/com.alphastream-next.trial.plist`: the launchd job on the Mac that starts `trial_runner.sh`. Its first lines say how to install it.
- `rename.sh <new-name>`: renames the GitHub repo and the files that carry its name.

launchd and `trial_runner.sh` call the scripts by their paths, so a move means installing the launchd file again.

## Diagrams
Each picture is drawn from the `.d2` file beside it. `make diagrams` draws them again with Docker alone.
- `system_architecture.d2`: what runs where. It has no picture file here: the front end draws it on its Map tab (System) each time, from this folder and from its versions in git, with the icons of the same date. The README shows a dated copy in `docs/pictures`: `make system-picture` draws it again, and the tests fail until it does.
- `environments.d2` and `environments.png`: production, staging and dev side by side, shown in `docs/running.md`.
- `icons/`: the icons the diagrams use. A name that ends in `-docker` is a tool's icon with Docker's whale in its corner: the system picture draws each container with one.
- `container_icon.py <icon> ...`: makes those. `uv run --with pillow python tools/container_icon.py dagster` writes `icons/dagster-docker.png`.

The front end reads `system_architecture.d2` and `icons/` by their paths, so keep both where they are.
