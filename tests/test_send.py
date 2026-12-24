# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import pytest

from gemlift.apps.send import Sender


@pytest.mark.parametrize("target", ["127.0.0.1:9000", "192.168.7.1:9000", "10.0.0.5:1"])
def test_local_addresses(target: str) -> None:
    Sender(target).close()


@pytest.mark.parametrize(
    ("target", "message"),
    [
        ("8.8.8.8:9000", "not on a local network"),
        ("0.0.0.0:9000", "not on a local network"),
        ("192.168.7.1", "not HOST:PORT"),
        ("192.168.7.1:0", "not HOST:PORT"),
        (":9000", "not HOST:PORT"),
    ],
)
def test_refused(target: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Sender(target)


def test_a_failure_is_counted() -> None:
    sender = Sender("127.0.0.1:9000")
    sender.close()
    sender.send({"event": "entered"})
    assert sender.failed == 1
