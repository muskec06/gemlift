# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What every backend offers to the rest of gemlift."""

from collections import Counter
from enum import Enum
from pathlib import Path
from typing import Any, Literal, Protocol

from gemlift.backends.vendor import VendorSet
from gemlift.model.graph import Graph
from gemlift.model.manifest import BoxLimits, ModelInput, Preprocessing
from gemlift.schema import Strict


class Status(str, Enum):
    ACCELERATOR = "accelerator"
    DOUBTFUL = "doubtful"
    """The operator is supported, but this use is outside a documented limit or depends on its neighbours."""
    CPU = "cpu"


class NodeSupport(Strict):
    name: str
    op: str
    status: Status
    reason: str = ""


class SupportReport(Strict):
    """Expected placement from vendor documentation. Only a compile and a board run prove it."""

    backend: str
    release: str
    source: str
    nodes: tuple[NodeSupport, ...]

    def count(self, status: Status) -> int:
        return sum(node.status == status for node in self.nodes)

    def groups(self) -> list[tuple[Status, str, str, list[str]]]:
        """(status, operator, reason, node names) for nodes not simply on the accelerator, CPU first."""
        found: dict[tuple[Status, str, str], list[str]] = {}
        for node in self.nodes:
            if node.status is not Status.ACCELERATOR:
                found.setdefault((node.status, node.op, node.reason), []).append(node.name)
        order = [Status.CPU, Status.DOUBTFUL]
        return [(*key, found[key]) for key in sorted(found, key=lambda k: (order.index(k[0]), k[1], k[2]))]

    def operators(self) -> list[tuple[str, int]]:
        return sorted(Counter(node.op for node in self.nodes).items())


class CompileRequest(Strict):
    model: Path
    input: ModelInput
    preprocessing: Preprocessing
    random_calibration: int
    """Number of random calibration inputs; 0 when `images` are used."""
    images: tuple[Path, ...] = ()
    """Calibration images, all in one folder."""
    options: dict[str, str | int | float]
    files: dict[str, Path]
    """From the manifest's compile section; option name -> value or local file."""
    box_limits: BoxLimits | None = None
    cpu_from: tuple[str, ...] = ()
    """Nodes to leave on the CPU, with all that follow them."""
    outputs: tuple[str, ...] = ()
    """Tensors to give out in place of the model's own outputs."""
    output: Literal["boxes_points", "class_map"] | None = None
    """Says how to compare the answers, for outputs that cannot be recognised by their shape."""


class CpuNode(Strict):
    op: str
    name: str
    reason: str


class OutputCheck(Strict):
    """One model output: accelerator emulation on the PC against the plain CPU."""

    name: str
    same_shape: bool
    correlation: float | None


class DetectionCheck(Strict):
    """Confident boxes of each side and how many of them the other side has too."""

    cpu: int
    cpu_found: int
    emulated: int
    emulated_found: int


class CompileResult(Strict):
    nodes: int
    offloaded: int
    subgraphs: int
    cpu_nodes: tuple[CpuNode, ...]
    """As reported by the compiler; may be shorter than nodes - offloaded."""
    emulated_inputs: int
    emulation: tuple[OutputCheck, ...]
    """Per output, the worst of the emulated inputs."""
    detections: DetectionCheck | None
    same_pixels: float | None = None
    """For class maps: share of the pixels with the CPU's class, in the worst of the emulated inputs."""


class ToolchainError(Exception):
    """The vendor tools could not be started or a command in them failed."""


class Backend(Protocol):
    @property
    def newest_opset(self) -> int:
        """Newest version of the ONNX operators the vendor tools read."""
        ...

    @property
    def settings_to_try(self) -> dict[str, dict[str, str | int | float]]:
        """Name -> compile options that trade speed for accuracy, the fastest first."""
        ...

    def support_report(self, graph: Graph) -> SupportReport: ...

    def vendor(self) -> VendorSet: ...

    def check_tools(self, vendor_dir: Path) -> str:
        """Start the vendor tools once; a one-line description, or ToolchainError."""
        ...

    def board_runtime(self) -> Path:
        """The one file of this backend that runs on the board; interface in gemlift/onboard/run.py."""
        ...

    def predict(
        self,
        folder: Path,
        input_name: str,
        place: Literal["cpu", "emulation"],
        inputs: Path,
        out: Path,
        vendor_dir: Path,
    ) -> str:
        """Run a compiled model on this PC for each .npy in `inputs`; writes <input>.<n>.npy. Returns the runtime."""
        ...

    def compile_key(self, request: CompileRequest) -> dict[str, Any]:
        """Everything on the backend's side that changes the output; goes into the artifact's key."""
        ...

    def compile(self, request: CompileRequest, out: Path, vendor_dir: Path, log: Path) -> CompileResult:
        """Write the compiled model into the empty folder `out`."""
        ...
