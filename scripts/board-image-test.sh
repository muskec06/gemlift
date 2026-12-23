#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# On a PC without a board: runs the committed on-board code with the board's real
# packages in an emulated arm64 container. Shows that versions, paths and scripts
# fit. Says nothing about the accelerator, and its result never goes to results/.
# Arguments: compiled models to load too, for example artifacts/yolox-nano-lite/<key>.
# The first run builds the image: about 1.8 GB to download, 10 to 20 minutes.
# Behind a proxy that replaces certificates: GEMLIFT_CA=<file> with its certificate.
set -euo pipefail
cd "$(dirname "$0")/.."

docker info >/dev/null || { echo "board-image-test: FAIL"; exit 1; }
platform=(--platform linux/arm64)
if [ "$(docker run --rm "${platform[@]}" ubuntu:22.04 uname -m 2>/dev/null)" != aarch64 ]; then
  echo "Docker cannot run arm64 programs here. On Ubuntu or Debian: sudo apt install qemu-user-static"
  echo "board-image-test: FAIL"
  exit 1
fi
image="gemlift-board:$(sha256sum scripts/board-image/Dockerfile | cut -c1-12)"
if ! docker image inspect "$image" >/dev/null 2>&1; then
  echo "building $image; log: /tmp/board-image.log"
  secret=()
  [ -z "${GEMLIFT_CA:-}" ] || secret=(--secret "id=ca,src=$GEMLIFT_CA")
  docker build "${platform[@]}" --network host --build-arg http_proxy --build-arg https_proxy \
    ${secret[@]+"${secret[@]}"} -t "$image" scripts/board-image > /tmp/board-image.log 2>&1 \
    || { tail -5 /tmp/board-image.log; echo "board-image-test: FAIL"; exit 1; }
fi
[ -z "$(git status --porcelain)" ] || echo "note: only committed changes are tested"
models=()
for folder in "$@"; do
  [ -f "$folder/artifact.json" ] || { echo "$folder: not a compiled model"; echo "board-image-test: FAIL"; exit 1; }
  folder=$(cd "$folder" && pwd)
  models+=(-v "$folder:/models/$(basename "$(dirname "$folder")")/$(basename "$folder"):ro")
done
# --privileged: the container mounts a /proc that looks like the board's.
if docker run --rm --privileged --network none "${platform[@]}" -v "$PWD:/repo:ro" ${models[@]+"${models[@]}"} "$image" \
  bash /repo/scripts/board-image/inside.sh; then
  echo "board-image-test: OK (emulated, not a board)"
else
  echo "board-image-test: FAIL"
  exit 1
fi
