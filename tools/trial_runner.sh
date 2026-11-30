#!/usr/bin/env bash
# Starts each trial and each deploy the Issues tab asks for, one at a time. launchd runs this whenever .trials/requests
# changes (tools/launchd/com.alphastream-next.trial.plist). A trial's request is a file named <pull request>.trial
# whose first line names the columns of the fix's tickets: the tab's Try fix button writes it. A deploy's request is
# <pull request>.deploy: the code its trial tried on the first line, the tab's rows of its tickets on the second. The
# tab's Merge and deploy button writes it, after Kevin confirms (tools/merge_deploy.sh). A ticket refresh's request is
# tickets.refresh, from the tab's Refresh tickets button: Claude brings the tickets up to date (src/engine/refresh.py).
set -uo pipefail
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
main=$(cd "$(dirname "$0")/.." && pwd)
requests=$main/.trials/requests
mkdir -p "$requests"
while :; do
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
  set -- "$requests"/*.refresh
  if [ -e "$1" ]; then
    rm -f "$requests"/*.refresh
    echo "$(date '+%F %T') ticket refresh asked for"
    env -u VIRTUAL_ENV uv run -q --project "$main" --locked python -m engine.refresh \
      || echo "$(date '+%F %T') ticket refresh stopped"
    continue
  fi
  set -- "$requests"/*.trial
  [ -e "$1" ] || break
  pr=$(basename "$1" .trial)
  columns=$(head -n 1 "$1" | tr -d '[:space:]')
  rm -f "$1"
  echo "$(date '+%F %T') trial of #$pr asked for, columns $columns"
  "$main/tools/try_fix.sh" "$pr" "$columns" || echo "$(date '+%F %T') trial of #$pr stopped"
done
