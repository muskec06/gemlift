# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Ubuntu 22.04 for arm64 with the Edge AI packages the O1 gets from T3's repository.
# Stays on this PC: the packages have their own licenses (D-003). Built by scripts/board-image-test.sh.
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
ADD --checksum=sha256:afa8c24ef25b85a10204ed1351329381d70c1f3f6f9eab8408c27f9270d52afd https://packages.t3gemstone.org/apt/gemstone-packages-keyring.gpg /etc/apt/keyrings/gemstone.gpg
RUN apt-get update -q && apt-get install -y -q ca-certificates git sudo python3-pil
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then cat /run/secrets/ca >> /etc/ssl/certs/ca-certificates.crt; fi; \
    chmod 644 /etc/apt/keyrings/gemstone.gpg && \
    echo "deb [signed-by=/etc/apt/keyrings/gemstone.gpg] https://packages.t3gemstone.org/apt/gemstone jammy main" \
      > /etc/apt/sources.list.d/gemstone.list && \
    apt-get update -q && PIP_CERT=/etc/ssl/certs/ca-certificates.crt apt-get install -y -q t3-gem-o1-edgeai && \
    apt-get clean
RUN useradd -m -s /bin/bash -G sudo gemstone && echo "gemstone:t3" | chpasswd
