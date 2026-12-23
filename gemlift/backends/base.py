# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What every backend offers to the rest of gemlift."""

from collections import Counter
from enum import Enum
from pathlib import Path
from typing import Protocol

from gemlift.backends.vendor import VendorSet
from gemlift.model.graph import Graph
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


class ToolchainError(Exception):
    """The vendor tools could not be started or a command in them failed."""


class Backend(Protocol):
    def support_report(self, graph: Graph) -> SupportReport: ...

    def vendor(self) -> VendorSet: ...

    def check_tools(self, vendor_dir: Path) -> str:
        """Start the vendor tools once; a one-line description, or ToolchainError."""
        ...
