# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""TIDL backend: Texas Instruments edgeai-tidl-tools."""

from pathlib import Path

from gemlift.backends.tidl.support import support_report
from gemlift.backends.vendor import VendorSet

__all__ = ["TidlBackend"]


class TidlBackend:
    support_report = staticmethod(support_report)

    def vendor(self) -> VendorSet:
        return VendorSet(Path(__file__).with_name("vendor.yaml"))
