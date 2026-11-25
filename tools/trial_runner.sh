#!/usr/bin/env bash
# Starts each trial the Issues tab asks for, one at a time. launchd runs this whenever .trials/requests changes
# (tools/launchd/com.alphastream-next.trial.plist). A request is a file named <pull request>.trial whose first line
# names the columns of the fix's tickets. The tab's Try fix button writes it.
set -uo pipefail
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
main=$(cd "$(dirname "$0")/.." && pwd)
requests=$main/.trials/requests
mkdir -p "$requests"
while :; do
  set -- "$requests"/*.trial
  [ -e "$1" ] || break
  pr=$(basename "$1" .trial)
  columns=$(head -n 1 "$1" | tr -d '[:space:]')
  rm -f "$1"
  echo "$(date '+%F %T') trial of #$pr asked for, columns $columns"
  "$main/tools/try_fix.sh" "$pr" "$columns" || echo "$(date '+%F %T') trial of #$pr stopped"
done
