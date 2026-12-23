# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""TIDL backend: Texas Instruments edgeai-tidl-tools."""

from gemlift.backends.tidl.support import support_report

__all__ = ["TidlBackend"]


class TidlBackend:
    support_report = staticmethod(support_report)
