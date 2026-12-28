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
  [ -n "$(docker ps -q --filter label=com.docker.compose.project=engine --filter label=com.docker.compose.oneoff=True)" ]
}

while :; do
  quiet && break
  busy && break
  set -- "$requests"/*.deploy
  if [ -e "$1" ]; then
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
  oldest=$(ls -tr "$requests"/*.trial | head -n 1)
  pr=$(basename "$oldest" .trial)
  columns=$(head -n 1 "$oldest" | tr -d '[:space:]')
  rm -f "$oldest"
  echo "$today" >"$tried"
  echo "$(date '+%F %T') trial of #$pr asked for, columns $columns"
  "$main/tools/try_fix.sh" "$pr" "$columns" || echo "$(date '+%F %T') trial of #$pr stopped"
done
