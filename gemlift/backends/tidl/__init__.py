# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""TIDL backend: Texas Instruments edgeai-tidl-tools."""

from pathlib import Path
from typing import Literal

from gemlift.backends.base import ToolchainError
from gemlift.backends.tidl.compiler import compile_key, compile_model
from gemlift.backends.tidl.support import support_report
from gemlift.backends.tidl.toolchain import run_worker, vendor_set
from gemlift.backends.vendor import VendorSet

__all__ = ["TidlBackend"]

COMPILER = "TIDLCompilationProvider"


class TidlBackend:
    newest_opset = 19  # of ONNX Runtime 1.15, which the vendor's tools and the board use
    support_report = staticmethod(support_report)
    compile_key = staticmethod(compile_key)
    compile = staticmethod(compile_model)

    @property
    def settings_to_try(self) -> dict[str, dict[str, str | int | float]]:
        return {
            "8 bit, one scale per layer": {},
            "8 bit, one scale per channel": {"advanced_options:quantization_scale_type": 4},
            "16 bit": {"tensor_bits": 16},
        }

    def board_runtime(self) -> Path:
        return Path(__file__).with_name("board_runtime.py")

    def predict(
        self,
        folder: Path,
        input_name: str,
        place: Literal["cpu", "emulation"],
        inputs: Path,
        out: Path,
        vendor_dir: Path,
    ) -> str:
        mounts = {"/model": (folder, False), "/inputs": (inputs, False), "/outputs": (out, True)}
        script = Path(__file__).with_name("predict.py")
        answer = run_worker(vendor_dir, [place, input_name], mounts, out / "log.txt", script)
        return str(answer["runtime"])

    def vendor(self) -> VendorSet:
        return vendor_set()

    def check_tools(self, vendor_dir: Path) -> str:
        answer = run_worker(vendor_dir, ["check"])
        if COMPILER not in answer["providers"]:
            raise ToolchainError(f"{COMPILER} not offered by ONNX Runtime (found: {', '.join(answer['providers'])})")
        return f"ONNX Runtime {answer['onnxruntime']} with {COMPILER}"
