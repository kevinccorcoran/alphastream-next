#!/usr/bin/env bash
# Try a pull request's fix on staging before it reaches production, then compare staging before and after it.
#   tools/try_fix.sh <pull request> [columns]     for example: tools/try_fix.sh 68 operating_cash_flow,net_income
#   tools/try_fix.sh --compare-only <pull request> [columns]   compares again, as after a change to the compare. It
#     stamps the code the full trial built staging with, and refuses when the pull request differs or has new code since
# The columns are the ones the fix's tickets name, or a list such as clean.subsidiaries: a change anywhere else counts
# as outside (src/engine/trial.py).
# Staging becomes a copy of production again, raw files included, and that copy is kept as the before. Staging is then
# rebuilt with the pull request's code, and the two copies are compared cell by cell. Production is only read.
# About 15 minutes, and the Mac is slower meanwhile. One trial at a time, and none while staging is in use.
# Its steps and its report sit in data-staging/trial, where the dashboard's Issues tab reads them.
set -euo pipefail
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
compare_only=
if [ "${1:-}" = "--compare-only" ]; then compare_only=1; shift; fi

pr=${1:?usage: tools/try_fix.sh <pull request> [columns]}
columns=${2:-}
[[ $pr =~ ^[0-9]+$ ]] || { echo "Not a pull request number: $pr" >&2; exit 2; }
[[ -z $columns || $columns =~ ^[a-z0-9_.,]+$ ]] || {
  echo "Columns are names like net_income, or a list such as clean.subsidiaries, split by commas" >&2; exit 2; }

code=$(cd "$(dirname "$0")/.." && pwd)  # this script's checkout: the compare's code
main=$(cd "$(git -C "$code" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)  # the real data folders
staging=$main/data-staging
out=$staging/trial
work=$main/.trials
tree=$work/pr-$pr
mkdir -p "$out" "$work"

say() {  # the one line the dashboard reads: which trial, its step, when, and whether it is over
  printf '{"pr": %s, "columns": "%s", "step": "%s", "at": "%s", "over": %s}\n' "$pr" "$columns" "$1" \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${2:-false}" >"$out/status.json.tmp"
  mv "$out/status.json.tmp" "$out/status.json"
  echo "$(date +%H:%M:%S) $1"
}
find "$work" -maxdepth 1 -name lock -mmin +120 -exec rm -rf {} +  # left by a trial the Mac stopped: none runs this long
mkdir "$work/lock" 2>/dev/null || { echo "A trial is already running." >&2; exit 3; }
step="starting"
trap 'ended=$?; rm -rf "$work/lock"; [ $ended -eq 0 ] || say "stopped while $step" true' EXIT
if [ -n "$(docker ps -q --filter label=com.docker.compose.project=alphastream-data-job-staging)" ]; then
  step="waiting for staging"; echo "Staging is in use: its containers are running." >&2; exit 4
fi

step="reading pull request #$pr"; say "$step"
git -C "$main" fetch -q origin "pull/$pr/head"
sha=$(git -C "$main" rev-parse FETCH_HEAD)
built=$out/built  # which pull request and code the last full trial built staging with, and that copy: "<pr> <sha> <copy>"
# The staging copy's inode and modified time. Linux's stat comes first: there -f reads the disk, not the file
copy() { stat -c %i:%Y "$staging/warehouse.duckdb" 2>/dev/null || stat -f %i:%m "$staging/warehouse.duckdb"; }  # Linux, Mac
if [ -n "$compare_only" ]; then
  # A rerun compares the build that is there, so its report names that build's code, never newer code
  read -r built_pr built_sha built_copy 2>/dev/null <"$built" || { echo "No full trial built staging: run one." >&2; exit 5; }
  [ "$built_pr" = "$pr" ] || { echo "Staging was built for #$built_pr, not #$pr: run the full trial." >&2; exit 5; }
  [ "$built_sha" = "$sha" ] || { echo "#$pr has new code since staging was built: run the full trial." >&2; exit 5; }
  [ "$built_copy" = "$(copy)" ] || { echo "Staging changed since the full trial built it: run it again." >&2; exit 5; }
else
  rm -f "$built"
  git -C "$main" worktree remove --force "$tree" 2>/dev/null || rm -rf "$tree"
  git -C "$main" worktree add -q --detach "$tree" "$sha"
  ln -sf "$main/.env" "$tree/.env"
  run() { make -s -C "$tree" ENV=staging DATA_DIR="$staging" PROD_DATA_DIR="$main/data" "$@"; }

  step="copying production into staging"; say "$step"
  run build >/dev/null
  image=$(. "$tree/envs/staging.env" && echo "$ENGINE_IMAGE")
  volume=$(. "$tree/envs/staging.env" && echo "$WAREHOUSE_VOLUME")
  # A build that spills to disk leaves DuckDB's spill folder, warehouse.duckdb.tmp, beside staging's warehouse, and a
  # seed from before 2026-11-25 names its own file that way. Staging is about to be replaced, so the folder can go
  docker run --rm --user 0 --entrypoint rm -v "$volume:/warehouse" "$image" -rf /warehouse/warehouse.duckdb.tmp
  run seed
  ln -f "$staging/warehouse.duckdb" "$out/before.duckdb"  # the rebuild swaps in a new copy, so this one stays as it is
  rm -f "$out/pr-$pr.json"

  step="rebuilding the clean numbers with the fix"; say "$step"
  run job JOB=clean-build
  step="rebuilding the ratios with the fix"; say "$step"
  run job JOB=features-build
  echo "$pr $sha $(copy)" >"$built"
fi

step="comparing before and after"; say "$step"
env -u VIRTUAL_ENV uv run -q --project "$code" --locked python -m engine.trial "$out/before.duckdb" \
  "$staging/warehouse.duckdb" --columns "$columns" --pr "$pr" --sha "$sha" --out "$out/pr-$pr.json"
[ -n "$compare_only" ] || git -C "$main" worktree remove --force "$tree"
say "done" true
