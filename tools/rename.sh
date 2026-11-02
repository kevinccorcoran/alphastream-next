#!/bin/bash
# Renames this project everywhere the name appears: the GitHub repo, the remote, CLAUDE.md, README.md and
# pyproject.toml. The code never carries the name. Move the folder by hand afterwards.
#   tools/rename.sh <new-name>
set -euo pipefail
cd "$(dirname "$0")/.."
new=${1:?usage: tools/rename.sh <new-name>}
old=$(sed -n 's/^name = "\(.*\)"$/\1/p' pyproject.toml)
[ "$new" != "$old" ] || { echo "already named $new"; exit 0; }
if git remote get-url origin >/dev/null 2>&1; then
  gh repo rename "$new" --yes
  git remote set-url origin "$(git remote get-url origin | sed "s#/$old\(\.git\)\{0,1\}\$#/$new\1#")"
fi
for f in CLAUDE.md README.md pyproject.toml; do
  sed -i '' "s#$old#$new#g" "$f"
done
echo "renamed $old to $new; now move the folder: mv \"$(pwd)\" \"$(dirname "$(pwd)")/$new\""
