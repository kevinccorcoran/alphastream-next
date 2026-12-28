#!/usr/bin/env bash
# Put a tried fix in production: merge its pull request, deploy main and rebuild production's numbers with it. Then
# dev is built from the same main and refilled from production's copy, so the two never drift apart.
# Before the rebuild it keeps each ticket's problem rows as they are, and after it each ticket the pull request names
# gets its before and after as a comment (src/engine/defects.py).
#   tools/merge_deploy.sh <pull request> <sha> [rows]     sha: the code its trial tried. rows: the Issues tab's rows
#   tools/merge_deploy.sh --dry-run <pull request> <sha>   checks only, changes nothing
# The Issues tab's Merge and deploy button asks for it, after Kevin confirms. It refuses unless the last trial tried
# exactly this code on the staging copy still there and changed nothing outside the tickets' columns, the pull request
# goes into main with its checks passed, the unit tests pass on main with it merged in, and production is free:
# outside the quiet hours, no run and no job going.
# About 15 minutes, and the Mac is slower meanwhile. Its steps sit in data/deploy/status.json for the Issues tab.
set -euo pipefail
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export GH_PROMPT_DISABLED=1 GH_NO_UPDATE_NOTIFIER=1  # launchd runs it: nobody to answer a question
dry=
if [ "${1:-}" = "--dry-run" ]; then dry=1; shift; fi

pr=${1:?usage: tools/merge_deploy.sh <pull request> <sha> [rows]}
sha=${2:?usage: tools/merge_deploy.sh <pull request> <sha> [rows]}
rows=${3:-}
[[ $pr =~ ^[0-9]+$ ]] || { echo "Not a pull request number: $pr" >&2; exit 2; }
[[ $sha =~ ^[0-9a-f]{40}$ ]] || { echo "Not a commit: $sha" >&2; exit 2; }
[[ -z $rows || $rows =~ ^[a-z0-9,]+$ ]] || { echo "Rows are the Issues tab's ids, like t71, split by commas" >&2; exit 2; }

code=$(cd "$(dirname "$0")/.." && pwd)  # this script's checkout: the check's code
main=$(cd "$(git -C "$code" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)  # the real data folders
out=$main/data/deploy
work=$main/.trials
tree=$work/deploy
err=$(mktemp)  # what gh says when it fails
cd "$main"  # gh finds the repository from the folder it runs in, and launchd starts this in /

say() {  # the one line the dashboard reads: which pull request and rows, the step, when, and whether it is over
  echo "$(date +%H:%M:%S) $1"
  [ -z "$dry" ] || return 0
  mkdir -p "$out"
  printf '{"pr": %s, "rows": "%s", "step": "%s", "at": "%s", "over": %s}\n' "$pr" "$rows" "$1" \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${2:-false}" >"$out/status.json.tmp"
  mv "$out/status.json.tmp" "$out/status.json"
}
step="starting"
why=""
owned=
trap 'ended=$?; rm -f "$err"; [ -z "$owned" ] || rm -rf "$work/lock"; [ $ended -eq 0 ] || say "${why:-stopped while $step}" true' EXIT
refuse() { why="refused: $1"; echo "$why" >&2; exit 5; }

if [ -z "$dry" ]; then  # one trial or deploy at a time: they share the lock
  mkdir -p "$work"
  find "$work" -maxdepth 1 -name lock -mmin +120 -exec rm -rf {} +  # left by one the Mac stopped: none runs this long
  mkdir "$work/lock" 2>/dev/null || refuse "a trial or another deploy is running"
  owned=1
fi

step="checking #$pr"; say "$step"
# The trial: exactly this code, on the staging copy still there, nothing outside the tickets' columns; and not inside
# the quiet hours, when the old system's heavy jobs run on this Mac
reason=$(env -u VIRTUAL_ENV uv run -q --project "$code" --locked python -m engine.trial ready \
  "$main/data-staging/trial/pr-$pr.json" "$sha" "$main/data-staging/warehouse.duckdb") \
  || refuse "${reason:-its trial could not be read}"

# The pull request: open, into main, at the code tried, no conflict, every check passed. GitHub may need a moment to
# work out whether it merges
for _ in 1 2 3 4 5 6; do
  info=$(gh pr view "$pr" --json state,baseRefName,headRefOid,mergeable,statusCheckRollup --jq '[.state,
    .baseRefName, .headRefOid, .mergeable, ([.statusCheckRollup[]? | (.conclusion // .state // "")]
      | map(select(. != "SUCCESS" and . != "SKIPPED" and . != "NEUTRAL")) | length)] | map(tostring) | join(" ")' \
    2>"$err") || refuse "GitHub did not answer about #$pr: $(head -n 1 "$err")"
  read -r state base head mergeable unsettled <<<"$info"
  [ "$mergeable" = UNKNOWN ] || break
  sleep 5
done
[ "$state" = OPEN ] || refuse "#$pr is not open"
[ "$base" = main ] || refuse "#$pr goes into $base, not main"
[ "$head" = "$sha" ] || refuse "#$pr has new code since its try"
[ "$mergeable" = MERGEABLE ] || refuse "#$pr cannot be merged as it stands"
[ "$unsettled" = 0 ] || refuse "#$pr's checks have not all passed"

# Each data problem it fixes names its rows in the code that will be deployed, so the deploy keeps them as they were
# before the fix (src/engine/defects.py). That code is main with the fix merged in, and an entry is never removed, so
# one on main or in the fix counts. Both are read here: GitHub's own merge of the two can lag behind main for a long
# while (#136's still held the main before #137 until the pull request was closed and opened again). A data problem
# is a ticket marked area: data and type: bug that its description says it fixes or is part of
git -C "$main" fetch -q origin main "pull/$pr/head" 2>"$err" || refuse "GitHub did not send main and #$pr: $(head -n 1 "$err")"
named=$({ git -C "$main" show origin/main:src/engine/defects.py; git -C "$main" show "$sha:src/engine/defects.py"; } 2>/dev/null || true)
for t in $(gh pr view "$pr" --json body --jq .body 2>/dev/null | grep -oiE '(fixes|part of) +#[0-9]+' \
  | grep -oE '[0-9]+' | sort -u || true); do
  labels=$(gh issue view "$t" --json labels --jq '[.labels[].name] | join(",")' 2>/dev/null || true)
  [[ ",$labels," == *",area: data,"* && ",$labels," == *",type: bug,"* ]] || continue
  grep -qE "^    $t: Problem\(" <<<"$named" \
    || refuse "#$pr fixes the data problem #$t but does not name its rows in src/engine/defects.py"
done

# The code that goes live is main with the fix merged in, but the trial tried the fix alone. Main may have moved since,
# for example by renaming a file the fix still uses, so the unit tests run on the two merged together, in a folder
# of their own that is removed after. About two minutes. The Issues tab counts it in its merge step
step="checking the unit tests on main with #$pr merged in"; say "$step"
merged=$work/merged
failed=
git -C "$main" worktree remove --force "$merged" 2>/dev/null || rm -rf "$merged"
git -C "$main" worktree add -q --detach "$merged" origin/main
if ! git -C "$merged" -c user.name=merge-deploy -c user.email=merge-deploy@localhost merge -q --no-ff --no-edit "$sha" \
  >"$err" 2>&1; then
  failed="#$pr does not merge into main: $(grep -m 1 '^CONFLICT' "$err" || head -n 1 "$err")"
elif ! (cd "$merged" && env -u VIRTUAL_ENV uv run -q --locked pytest -q -p no:cacheprovider) >"$err" 2>&1; then
  failed="the unit tests fail on main with #$pr merged in: $(tail -n 1 "$err")"
fi
git -C "$main" worktree remove --force "$merged"
[ -z "$failed" ] || refuse "$failed"

# Production: no Dagster run going or waiting, and no job by hand
query='{"query": "{ runsOrError(filter: {statuses: [QUEUED, NOT_STARTED, STARTING, STARTED, CANCELING]}) { ... on Runs { results { runId } } } }"}'
runs=$(curl -s -m 10 -H 'Content-Type: application/json' -d "$query" http://localhost:3000/graphql) \
  || refuse "production's Dagster did not answer"
[[ $runs == *'"results":[]'* ]] || refuse "a production run is going"
[ -z "$(docker ps -q --filter label=com.docker.compose.project=alphastream-data-job --filter label=com.docker.compose.oneoff=True)" ] \
  || refuse "a production job is running"

if [ -n "$dry" ]; then echo "Ready: #$pr can be merged and deployed."; exit 0; fi

step="merging #$pr"; say "$step"
gh pr merge "$pr" --merge --match-head-commit "$sha" 2>"$err" \
  || { why="stopped: GitHub did not merge #$pr: $(head -n 1 "$err")"; exit 6; }
git -C "$main" fetch -q origin main
git -C "$main" merge-base --is-ancestor "$sha" origin/main || { why="stopped: main does not hold #$pr"; exit 6; }

step="deploying main to production"; say "$step"
git -C "$main" worktree remove --force "$tree" 2>/dev/null || rm -rf "$tree"
git -C "$main" worktree add -q --detach "$tree" origin/main
ln -sf "$main/.env" "$tree/.env"
prod() { make -s -C "$tree" ENV=prod DATA_DIR="$main/data" PROD_DATA_DIR="$main/data" "$@"; }
prod deploy
# Each ticket's problem rows, kept as they are before the rebuild changes them. The Issues tab's bar counts it in the
# deploy, so the step is not said, but a stop here names it
step="keeping each ticket's problem rows as they are before the fix"
prod job JOB=defects-save
step="rebuilding production's clean numbers"; say "$step"
prod job JOB=clean-build
step="rebuilding production's ratios"; say "$step"
prod job JOB=features-build
# Each ticket the pull request names gets its before and after as a comment. Production is rebuilt by now, so a
# comment that cannot be posted only says so
step="writing each ticket's before and after"
tickets=$(gh pr view "$pr" --json body --jq .body 2>/dev/null | grep -oiE '(fixes|part of) +#[0-9]+' \
  | grep -oE '[0-9]+' | sort -u || true)
if [ -n "$tickets" ]; then
  said=$(prod job JOB=defects-report 2>/dev/null | tr -d '\r' || true)
  for t in $tickets; do
    text=$(printf '%s\n' "$said" | sed -n "/^<<<defect $t>>>\$/,/^<<<end>>>\$/p" | sed '1d;$d')
    [ -n "$text" ] || continue
    gh issue comment "$t" --body "$text" >/dev/null 2>"$err" \
      || echo "#$t: its before and after were not posted: $(head -n 1 "$err")" >&2
  done
fi
# Dev: built from the same main and refilled from production's copy, its numbers rebuilt with the new code
# (src/engine/seed.py). Production is done by now, so a dev that cannot be updated only says so in the last line. Its
# containers restart on the new code only if they were running
step="updating dev"; say "$step"
dev() { make -s -C "$tree" ENV=dev DATA_DIR="$main/data-dev" PROD_DATA_DIR="$main/data" "$@"; }
last="done"
if ! dev seed >"$err" 2>&1; then
  last="done, but dev was not updated: $(grep -v '^make' "$err" | tail -n 1)"
elif [ -n "$(docker ps -q --filter label=com.docker.compose.project=alphastream-data-job-dev)" ] && ! dev up >"$err" 2>&1; then
  last="done, but dev's containers did not restart on it: $(grep -v '^make' "$err" | tail -n 1)"
fi
git -C "$main" worktree remove --force "$tree"
say "$last" true
