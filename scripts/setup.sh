#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Idempotent session setup. Short output; full log in /tmp/setup.log.
set -uo pipefail
cd "$(dirname "$0")/.."
if [ -n "${UV_NATIVE_TLS:-}" ]; then export UV_SYSTEM_CERTS="$UV_NATIVE_TLS"; unset UV_NATIVE_TLS; fi
LOG=/tmp/setup.log
: > "$LOG"
if ! command -v uv >/dev/null 2>&1; then
  echo "setup: uv missing (install: https://docs.astral.sh/uv/)"; echo "setup: FAIL"; exit 1
fi
if uv sync >>"$LOG" 2>&1; then echo "setup: uv sync ok ($(uv run python --version 2>&1))"
else echo "setup: uv sync failed, see $LOG"; tail -5 "$LOG"; echo "setup: FAIL"; exit 1; fi
if command -v docker >/dev/null 2>&1; then echo "setup: docker found"
else echo "setup: docker not found (tests marked 'slow' will skip)"; fi
echo "setup: OK"
