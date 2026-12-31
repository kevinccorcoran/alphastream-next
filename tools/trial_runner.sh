#!/usr/bin/env bash
# Starts each trial and each deploy the Issues tab asks for, one at a time. launchd runs this whenever .trials/requests
# changes (tools/launchd/com.alphastream-next.trial.plist). A trial's request is a file named <pull request>.trial
# whose first line names the columns of the fix's tickets: the tab's Try fix button writes it. A deploy's request is
# <pull request>.deploy: the code its trial tried on the first line, the tab's rows of its tickets on the second. The
# tab's Merge and deploy button writes it, after Kevin confirms (tools/merge_deploy.sh).
#
# A fix the night made goes live the same night. Its .trial request has a second line, "live <commit> <rows>": when its
# trial ends well, the runner asks for its deploy itself, and tools/merge_deploy.sh judges it as it judges every other:
# nothing changed outside the tickets' columns, that exact code, every check passed. One it refuses waits for Kevin.
# A pull request that changes the trial, the deploy or the checks that judge a fix is only tried, never put live here.
# A deploy that stops after its checks may leave production half done: .trials/live-stopped then holds every later
# live request until Kevin removes that file.
#
# A deploy starts as soon as it is asked for, by day too: a fix that is ready does not wait for the night. A trial is
# heavy, so it runs only at night, outside the quiet hours (QUIET_HOURS in .env: 9-2 on the Mac, from 09:00 to 02:00,
# while Kevin uses it). One asked for in them waits: launchd also starts this every ten minutes, and the first start
# after they end takes it. So does a request made while a production run or job goes, which a deploy would refuse.
# Deploys go first, then the live requests, oldest first. A trial Kevin asked for comes last, from 07:00, and ends the
# night: another trial would replace staging's copy, and his fix could then not be deployed ("staging has changed
# since the try").
#
# A request also waits while the Mac runs on its battery, since it would sleep mid-way, and while the old system's
# Sunday run goes. At night it looks twice, two minutes apart, before the first start: this may be the moment the Mac
# woke, and the scheduler starts a missed daily run a little later. A deploy would then be refused, and its request
# lost. No daily run starts in the quiet hours, so a deploy asked for by day goes at once. While a trial or deploy
# runs, the Mac is kept awake.
set -uo pipefail
export PATH="${RUNNER_BIN:+$RUNNER_BIN:}/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
main=$(cd "$(dirname "$0")/.." && pwd)
requests=$main/.trials/requests
tried=$main/.trials/tried-on   # the day of the last trial Kevin asked for, Amsterdam time
stopped=$main/.trials/live-stopped   # a deploy stopped half way: no fix goes live by itself while this file is here
OWN_FROM=7   # the hour from which a trial Kevin asked for runs, so it does not hold the night's fixes
mkdir -p "$requests"

hours=$(grep -E '^QUIET_HOURS=' "$main/.env" 2>/dev/null | tail -n 1 | cut -d= -f2- | tr -d '[:space:]"')
quiet() {  # inside the quiet hours now, which may pass midnight
  [[ $hours =~ ^([0-9]+)-([0-9]+)$ ]] || return 1
  local start=$((10#${BASH_REMATCH[1]})) end=$((10#${BASH_REMATCH[2]})) h=$((10#$(TZ=Europe/Amsterdam date +%H)))
  if [ "$start" -le "$end" ]; then [ "$h" -ge "$start" ] && [ "$h" -lt "$end" ]; else [ "$h" -ge "$start" ] || [ "$h" -lt "$end" ]; fi
}
busy() {  # a production run going or waiting, or a job by hand. No answer from Dagster counts as busy
  local query='{"query": "{ runsOrError(filter: {statuses: [QUEUED, NOT_STARTED, STARTING, STARTED, CANCELING]}) { ... on Runs { results { runId } } } }"}'
  local runs
  runs=$(curl -s -m 10 -H 'Content-Type: application/json' -d "$query" http://localhost:3000/graphql) || return 0
  [[ $runs == *'"results":[]'* ]] || return 0
  [ -n "$(docker ps -q --filter label=com.docker.compose.project=alphastream-data-job --filter label=com.docker.compose.oneoff=True)" ]
}
on_battery() {  # only a Mac says so. Anywhere else: no
  command -v pmset >/dev/null 2>&1 || return 1
  [[ $(pmset -g ps 2>/dev/null | head -n 1) == *"Battery Power"* ]]
}
sunday_run() {  # the old system's Sunday run goes (its tools/sunday_run.sh). It needs the Mac's memory to itself
  pgrep -f sunday_run.sh >/dev/null 2>&1
}
live_request() {  # the oldest request of a fix that goes live by itself, or nothing
  local file
  [ -e "$stopped" ] && return 0
  while IFS= read -r file; do
    [[ $(sed -n 2p "$file") =~ ^live\ [0-9a-f]{40}(\ [a-z0-9,]+)?$ ]] && { echo "$file"; return 0; }
  done < <(ls -tr "$requests"/*.trial 2>/dev/null)
  return 0
}
own_request() {  # the oldest trial Kevin asked for, or nothing
  local file
  while IFS= read -r file; do
    [[ $(sed -n 2p "$file") == live* ]] || { echo "$file"; return 0; }
  done < <(ls -tr "$requests"/*.trial 2>/dev/null)
  return 0
}
judges() {  # whether that pull request changes what tries, judges or deploys a fix. No answer from GitHub counts as yes
  local files
  files=$(cd "$main" && gh pr diff "$1" --name-only 2>/dev/null) && [ -n "$files" ] || return 0
  grep -qE '^(tools/|envs/|\.github/|Makefile$|Dockerfile|docker-compose|src/engine/(trial|pipeline)\.py$|tests/(test_trial|test_trial_runner)\.py$)' <<<"$files"
}
steady=
settle() {  # before this start of the runner takes its first request: at night look again two minutes on. Keep the Mac awake
  [ -n "$steady" ] && return 0
  if [ -n "$hours" ] && ! quiet; then
    sleep 120
    on_battery && return 1
    busy && return 1
  fi
  command -v caffeinate >/dev/null 2>&1 && caffeinate -s -w $$ &
  steady=1
}

while :; do
  on_battery && break
  sunday_run && break
  busy && break
  set -- "$requests"/*.deploy
  if [ -e "$1" ]; then
    settle || break
    pr=$(basename "$1" .deploy)
    sha=$(sed -n 1p "$1" | tr -d '[:space:]')
    rows=$(sed -n 2p "$1" | tr -d '[:space:]')
    rm -f "$1"
    echo "$(date '+%F %T') merge and deploy of #$pr asked for, at $sha"
    "$main/tools/merge_deploy.sh" "$pr" "$sha" "$rows"
    ended=$?
    [ "$ended" -eq 0 ] || echo "$(date '+%F %T') merge and deploy of #$pr stopped"
    if [ "$ended" -ne 0 ] && [ "$ended" -ne 5 ]; then  # 5: refused by its checks, before anything changed
      echo "$(date '+%F %T') the deploy of #$pr stopped half way" >"$stopped"
      osascript -e "display notification \"The deploy of #$pr stopped half way. No more fixes go live by themselves.\" with title \"AlphaStream deploy stopped\"" >/dev/null 2>&1
    fi
    continue
  fi
  quiet && break   # trials only at night
  today=$(TZ=Europe/Amsterdam date +%F)
  [ -n "$hours" ] && [ "$(cat "$tried" 2>/dev/null)" = "$today" ] && break   # Kevin's trial is done: its copy stays
  request=$(live_request)
  live=$request
  if [ -z "$request" ]; then
    [ -n "$hours" ] && [ "$((10#$(TZ=Europe/Amsterdam date +%H)))" -lt "$OWN_FROM" ] && break
    request=$(own_request)
  fi
  [ -n "$request" ] || break
  settle || break
  quiet && break   # the quiet hours may have begun meanwhile
  pr=$(basename "$request" .trial)
  columns=$(sed -n 1p "$request" | tr -d '[:space:]')
  read -r _ sha rows <<<"$(sed -n 2p "$request")"
  if [ -n "$live" ] && judges "$pr"; then  # it becomes a trial Kevin asked for, in its turn
    echo "$(date '+%F %T') #$pr changes what judges a fix, or GitHub did not say: its trial waits its turn, then for Kevin"
    printf '%s\n' "$columns" >"$requests/.$pr.new"
    mv "$requests/.$pr.new" "$request"
    continue
  fi
  rm -f "$request"
  [ -n "$live" ] || echo "$today" >"$tried"
  echo "$(date '+%F %T') trial of #$pr asked for, columns $columns"
  if ! "$main/tools/try_fix.sh" "$pr" "$columns"; then
    echo "$(date '+%F %T') trial of #$pr stopped"
  elif [ -n "$live" ]; then
    printf '%s\n%s\n' "$sha" "${rows:-}" >"$requests/.$pr.deploy.new"
    mv "$requests/.$pr.deploy.new" "$requests/$pr.deploy"
  fi
done
