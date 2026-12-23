# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""TIDL backend: Texas Instruments edgeai-tidl-tools."""

from pathlib import Path

from gemlift.backends.base import ToolchainError
from gemlift.backends.tidl.compiler import compile_key, compile_model
from gemlift.backends.tidl.support import support_report
from gemlift.backends.tidl.toolchain import run_worker, vendor_set
from gemlift.backends.vendor import VendorSet

__all__ = ["TidlBackend"]

COMPILER = "TIDLCompilationProvider"


class TidlBackend:
    support_report = staticmethod(support_report)
    compile_key = staticmethod(compile_key)
    compile = staticmethod(compile_model)

    def board_runtime(self) -> Path:
        return Path(__file__).with_name("board_runtime.py")

    def vendor(self) -> VendorSet:
        return vendor_set()

    def check_tools(self, vendor_dir: Path) -> str:
        answer = run_worker(vendor_dir, ["check"])
        if COMPILER not in answer["providers"]:
            raise ToolchainError(f"{COMPILER} not offered by ONNX Runtime (found: {', '.join(answer['providers'])})")
        return f"ONNX Runtime {answer['onnxruntime']} with {COMPILER}"
