# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Python environment for the vendor tools. Contains no vendor file: they are
# mounted read-only at run time (D-003).
FROM python:3.10-slim-bookworm@sha256:5be5aaecb962a41567bc8041f1e9e3432cb085b037fe057f9a562630b2e4b370
COPY requirements.txt /tmp/requirements.txt
# The optional secret "ca" is the PC's own CA file, for networks with a TLS proxy. It stays out of the image.
RUN --mount=type=secret,id=ca \
    if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requirements.txt
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
