#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Runs as root in the container of board-image-test.sh: makes /proc look like the
# O1's, then does as user "gemstone" what the owner does on the board.
set -eu
export PYTHONDONTWRITEBYTECODE=1

mkdir /real-proc && mount --rbind /proc /real-proc && mount -t tmpfs tmpfs /proc
for path in /real-proc/*; do ln -s "$path" /proc/ 2>/dev/null || true; done
mkdir -p /proc/device-tree
printf 'T3 Gemstone O1 Obsidian\0' > /proc/device-tree/model

git config --system --add safe.directory '*'
git clone -q --bare /repo /srv/origin.git
git -C /srv/origin.git branch -f main HEAD
git -C /srv/origin.git symbolic-ref HEAD refs/heads/main
chown -R gemstone /srv/origin.git

deployed=/home/gemstone/$(PYTHONPATH=/repo python3 -c "from gemlift.onboard.board_test import DEPLOYED; print(DEPLOYED)")
if [ -d /models ]; then
  mkdir -p "$deployed" && cp -r /models/. "$deployed" && chown -R gemstone /home/gemstone
fi

cat > /tmp/steps.sh <<'STEPS'
cd ~ && git clone -q /srv/origin.git gemlift && cd gemlift
git config user.name Test && git config user.email test@example.com
bash scripts/board-test.sh --push --sudo
STEPS
echo "== board-test.sh --push --sudo"
# sudo reads the password from the terminal that `script` makes.
(sleep 10; echo t3; sleep $((45 + 25 * $(find /models -name artifact.json 2>/dev/null | wc -l)))) | su gemstone -c 'script -qec "bash /tmp/steps.sh" /dev/null' > /tmp/log.txt || true
cat /tmp/log.txt
echo "== checks"
cd /repo && PYTHONPATH=/repo python3 scripts/board-image/checks.py /tmp/log.txt /home/gemstone/gemlift/results
