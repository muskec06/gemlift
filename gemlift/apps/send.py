# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Tell another program on the local network what happened: one UDP packet with JSON per event.

Nobody answers, so a missing or slow receiver never holds up the video, and a packet can get lost.
"""

import ipaddress
import json
import socket
from typing import Any


class Sender:
    def __init__(self, target: str) -> None:
        """`target`: HOST:PORT, or [IPv6]:PORT. Only addresses of this computer or a local network."""
        host, _, port = target.rpartition(":")
        if not host or not port.isdecimal() or not 0 < int(port) < 65536:
            raise ValueError(f"'{target}' is not HOST:PORT")
        try:
            found = socket.getaddrinfo(host.strip("[]"), int(port), type=socket.SOCK_DGRAM)
        except OSError as exc:
            raise ValueError(f"{host}: {exc}") from exc
        family, _, _, _, self._address = found[0]
        address = ipaddress.ip_address(str(self._address[0]).partition("%")[0])
        if not (address.is_private or address.is_link_local) or address.is_unspecified:
            raise ValueError(f"{host} ({address}) is not on a local network; events stay there")
        self._socket = socket.socket(family, socket.SOCK_DGRAM)
        self._socket.setblocking(False)
        self.failed = 0

    def send(self, event: "dict[str, Any]") -> None:
        try:
            self._socket.sendto(json.dumps(event, ensure_ascii=False).encode(), self._address)
        except OSError:  # no cable, nobody listening: the video goes on
            self.failed += 1

    def close(self) -> None:
        self._socket.close()
