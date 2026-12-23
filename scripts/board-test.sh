#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Runs ON THE BOARD: tests it and writes results/<board>/<date>-<commit>/.
# Needs only bash, git and Python 3.10. Run as your normal user, not with sudo.
# --sudo also runs the deployed models as root; it asks for your password.
# Usage: bash scripts/board-test.sh [--push] [--sudo] [--board <id>]
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

push=0
args=()
while [ $# -gt 0 ]; do
  case $1 in
    --push) push=1 ;;
    --sudo) args+=(--sudo) ;;
    --board) [ $# -ge 2 ] || { echo "--board needs an id"; exit 2; }; args+=(--board "$2"); shift ;;
    *) echo "usage: bash scripts/board-test.sh [--push] [--sudo] [--board <id>]"; exit 2 ;;
  esac
  shift
done

# The last commit that changed code: result commits must not change the id.
code=(-- . ':(exclude)results')
commit=$(git log -1 --format=%h "${code[@]}") && [ -n "$commit" ] || { echo "cannot read the git commit"; echo "board-test: FAIL"; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no "${code[@]}")" ] || args+=(--modified)

folder_file=$(mktemp)
trap 'rm -f "$folder_file"' EXIT
python3 -m gemlift.onboard.board_test --results results --commit "$commit" --folder-file "$folder_file" ${args[@]+"${args[@]}"}
status=$?
folder=$(cat "$folder_file")
if [ -z "$folder" ]; then exit 1; fi
echo "written: $folder"
[ $push -eq 1 ] || exit $status

push_failed() {
  echo "push: FAIL ($1). The result is saved; when fixed, run:"
  echo "  git add $folder && git commit -m 'results: board run' -- $folder; git pull --rebase && git push origin HEAD"
  tail -1 "$folder/summary.txt"
  exit 1
}
git add -- "$folder" && git commit -q -m "results: $(basename "$(dirname "$folder")") $(basename "$folder")" -- "$folder" \
  || push_failed "commit failed; is git user.name / user.email set?"
# main may have moved since the clone was updated: take it in once and retry.
git push -q origin HEAD || { git pull -q --rebase --autostash && git push -q origin HEAD; } || push_failed "see the git message above"
echo "push: OK"
tail -1 "$folder/summary.txt"
exit $status
