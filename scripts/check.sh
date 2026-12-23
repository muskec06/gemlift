#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# ruff + ruff format --check + pyright + fast tests. Logs in /tmp/check-*.log.
set -uo pipefail
cd "$(dirname "$0")/.."
if [ -n "${UV_NATIVE_TLS:-}" ]; then export UV_SYSTEM_CERTS="$UV_NATIVE_TLS"; unset UV_NATIVE_TLS; fi
fail=0
step() {  # name, command...
  local name=$1; shift
  local log=/tmp/check-$name.log
  if "$@" >"$log" 2>&1; then echo "$name: ok ($(tail -1 "$log" | cut -c1-80))"
  else echo "$name: FAIL ($log)"; grep -v '^\s*$' "$log" | head -20; fail=1; fi
}
step ruff uv run ruff check --quiet .
step format uv run ruff format --check --quiet .
step pyright uv run pyright
step pytest uv run pytest -q -m "not slow and not board"
if [ $fail -eq 0 ]; then echo "check: OK"; else echo "check: FAIL"; exit 1; fi
