# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Runs inside the container (Python 3.10, see container/requirements.txt); imports nothing from gemlift.

Last output line: one JSON object with the result.
"""

import argparse
import importlib
import json
from typing import Any


def check() -> "dict[str, Any]":
    runtime: Any = importlib.import_module("onnxruntime")
    return {"onnxruntime": runtime.__version__, "providers": list(runtime.get_available_providers())}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["check"])
    parser.parse_args()
    print("\n" + json.dumps(check()), flush=True)


if __name__ == "__main__":
    main()
