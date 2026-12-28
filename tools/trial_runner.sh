#!/usr/bin/env bash
# Starts each trial and each deploy the Issues tab asks for, one at a time. launchd runs this whenever .trials/requests
# changes (tools/launchd/com.alphastream-next.trial.plist). A trial's request is a file named <pull request>.trial
# whose first line names the columns of the fix's tickets: the tab's Try fix button writes it. A deploy's request is
# <pull request>.deploy: the code its trial tried on the first line, the tab's rows of its tickets on the second. The
# tab's Merge and deploy button writes it, after Kevin confirms (tools/merge_deploy.sh).
#
# Both run only at night, outside the quiet hours (QUIET_HOURS in .env: 9-2 on the Mac, from 09:00 to 02:00, while
# Kevin uses it). A request made in them waits: launchd also starts this every ten minutes, and the first start after
# they end takes it. So does a request made while a production run or job goes, which a deploy would refuse. Deploys
# go first, then at most one trial a night, the oldest asked: a second trial would replace staging's copy, and the
# first fix could then not be deployed ("staging has changed since the try").
#
# A request also waits while the Mac runs on its battery, since it would sleep mid-way, and while the old system's
# Sunday run goes. With quiet hours set it looks twice, two minutes apart, before the first start: this may be the
# moment the Mac woke, and the scheduler starts a missed daily run a little later. A deploy would then be refused,
# and its request lost. While a trial or deploy runs, the Mac is kept awake.
set -uo pipefail
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
main=$(cd "$(dirname "$0")/.." && pwd)
requests=$main/.trials/requests
tried=$main/.trials/tried-on   # the day of the night's trial, Amsterdam time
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
steady=
settle() {  # before this start of the runner takes its first request: look again two minutes on, and keep the Mac awake
  [ -n "$steady" ] && return 0
  if [ -n "$hours" ]; then
    sleep 120
    quiet && return 1
    on_battery && return 1
    busy && return 1
  fi
  command -v caffeinate >/dev/null 2>&1 && caffeinate -s -w $$ &
  steady=1
}

while :; do
  quiet && break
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
    "$main/tools/merge_deploy.sh" "$pr" "$sha" "$rows" || echo "$(date '+%F %T') merge and deploy of #$pr stopped"
    continue
  fi
  set -- "$requests"/*.trial
  [ -e "$1" ] || break
  today=$(TZ=Europe/Amsterdam date +%F)
  [ -n "$hours" ] && [ "$(cat "$tried" 2>/dev/null)" = "$today" ] && break   # tonight's trial is done
  settle || break
  oldest=$(ls -tr "$requests"/*.trial | head -n 1)
  pr=$(basename "$oldest" .trial)
  columns=$(head -n 1 "$oldest" | tr -d '[:space:]')
  rm -f "$oldest"
  echo "$today" >"$tried"
  echo "$(date '+%F %T') trial of #$pr asked for, columns $columns"
  "$main/tools/try_fix.sh" "$pr" "$columns" || echo "$(date '+%F %T') trial of #$pr stopped"
done
