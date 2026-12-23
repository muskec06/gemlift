# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Accelerator backends. Only this package knows a vendor toolchain."""

from gemlift.backends.base import Backend, NodeSupport, Status, SupportReport
from gemlift.backends.tidl import TidlBackend
from gemlift.backends.vendor import VendorSet

__all__ = ["Backend", "NodeSupport", "Status", "SupportReport", "get_backend", "vendor_sets"]

_BACKENDS: dict[str, Backend] = {"tidl": TidlBackend()}


def get_backend(name: str) -> Backend:
    """Backend for a board profile's accelerator.backend (the profile schema allows known names only)."""
    return _BACKENDS[name]


def vendor_sets() -> list[VendorSet]:
    """Pinned vendor files of every backend."""
    return [_BACKENDS[name].vendor() for name in sorted(_BACKENDS)]
