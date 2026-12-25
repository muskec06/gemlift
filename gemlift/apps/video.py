# SPDX-License-Identifier: Apache-2.0 AND MIT
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Camera settings, stages in threads and the stream to the browser: from gemscout,
# Copyright (c) 2026 gemscout, MIT License, see LICENSE.gemscout.
"""Find objects in a video file or in what a USB camera sees; optionally watch it in a browser."""

import argparse
import contextlib
import importlib
import json
import queue
import socket
import struct
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, NamedTuple, TypeVar

from gemlift.onboard.doctor import detect_board
from gemlift.onboard.run import load_runtime, placement
from gemlift.preprocess import prepare
from gemlift.tiles import WHOLE, Tiles, cut

SUFFIXES = {".mp4", ".avi", ".mkv", ".mov", ".webm", ".m4v"}
CAMERA = "/dev/video"
RESULT = "detections.jsonl"
PAGE = Path(__file__).with_name("video.html")
CAMERA_SIZE = 1280, 720
T = TypeVar("T")
_END: Any = object()


class Frame(NamedTuple):
    number: int
    seconds: float
    """Since the first frame."""
    pixels: Any
    """BGR, uint8"""


class Summary(NamedTuple):
    ran_on: str
    frames: int
    per_second: float


def is_video(source: str) -> bool:
    return source.startswith(CAMERA) or Path(source).suffix.lower() in SUFFIXES


def frames(source: str) -> "Iterator[Frame]":
    try:
        cv2: Any = importlib.import_module("cv2")
    except ImportError as exc:
        raise ValueError("videos and cameras need OpenCV: sudo apt install python3-opencv") from exc
    camera = source.startswith(CAMERA)
    if camera:
        capture = cv2.VideoCapture(source, cv2.CAP_V4L2)
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_SIZE[0])
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_SIZE[1])
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 2)  # with 1 the driver drops every second frame (gemscout)
    else:
        capture = cv2.VideoCapture(source)
    try:
        if not capture.isOpened():
            raise ValueError(f"{source}: cannot be opened as a {'camera' if camera else 'video'}")
        rate = 0.0 if camera else float(capture.get(cv2.CAP_PROP_FPS))
        number, start = 0, 0.0
        while True:
            good, pixels = capture.read()
            now = time.monotonic()
            if not good:
                if camera or number == 0:
                    raise ValueError(f"{source}: no {'more ' if number else ''}frames")
                return
            start = start or now
            yield Frame(number, number / rate if rate > 0 else now - start, pixels)
            number += 1
    finally:
        capture.release()


def ahead(items: "Iterator[T]", newest: bool = False) -> "Iterator[T]":
    """Work out the next item in a thread while the caller uses this one.

    `newest`: an item nobody took yet gives way to a newer one (cameras).
    """
    waiting: queue.Queue[Any] = queue.Queue(maxsize=1)
    stop = threading.Event()

    def put(item: Any) -> None:
        while not stop.is_set():
            try:
                return waiting.put(item, timeout=0.1)
            except queue.Full:
                if newest and item is not _END and not isinstance(item, BaseException):
                    _drop(waiting)

    def work() -> None:
        try:
            for item in items:
                if newest:
                    _drop(waiting)
                put(item)
                if stop.is_set():
                    break
            put(_END)
        except BaseException as exc:  # raised again where the items are used
            put(exc)
        finally:
            close: Any = getattr(items, "close", None)
            if close is not None:
                close()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    try:
        while True:
            item = waiting.get()
            if item is _END:
                return
            if isinstance(item, BaseException):
                raise item
            yield item
    finally:
        stop.set()
        thread.join(timeout=10)


def _drop(waiting: "queue.Queue[Any]") -> None:
    with contextlib.suppress(queue.Empty):
        waiting.get_nowait()


def watch(
    source: str,
    record: "dict[str, Any]",
    options: argparse.Namespace,
    read: "Callable[[list[Any], Any], dict[str, Any]]",
    say: "Callable[[str], object]",
    shown: "Callable[[], dict[str, Any]]",
    tiles: Tiles = WHOLE,
    result: str = RESULT,
    about: "Callable[[Any], tuple[dict[str, Any], str]]" = lambda image: ({}, ""),
) -> Summary:
    """One line of JSON per frame into options.out / result.

    `read`: (outputs per tile, the frame as Pillow image) -> what to write about it.
    `shown`: what else the page draws.
    `about`: the first frame -> what else to write into the first line, and to say.
    """
    spec = record["input"]
    image: Any = importlib.import_module("PIL.Image")

    def prepared(taken: "Iterator[Frame]") -> "Iterator[tuple[Frame, Any, list[Any]]]":
        for frame in taken:
            picture = image.fromarray(frame.pixels[:, :, ::-1])
            yield frame, picture, [prepare(part, spec, record["preprocessing"]) for part in cut(picture, tiles)]

    ready = ahead(prepared(ahead(frames(source), newest=source.startswith(CAMERA))))
    page: Page | None = None
    count, start, ran_on = 0, 0.0, ""
    try:
        first = next(ready)
        folder = options.package / "model"
        runtime = load_runtime(record["board"])
        ran_on, parts = check_place(runtime, folder, {spec["name"]: first[2][0]}, record)
        more, text = about(first[1])
        say(f"ran on: {ran_on}\n{text}")
        session = runtime.Session(folder, None)
        if options.web is not None:
            page = Page(options.web)
            say(f"watch: http://<address of this computer>:{page.port}/ (Ctrl+C to stop)\n")
        start = time.monotonic()
        header = {"model": record["name"], "ran_on": ran_on, **more}
        with contextlib.closing(Lines(options.out / result, header, options.keep)) as file:
            try:
                for frame, picture, tensors in _chain(first, ready):
                    outputs: list[Any] = []
                    for tensor in tensors:
                        output, milliseconds = session.run({spec["name"]: tensor})
                        if (ran := parts_of(milliseconds)) != parts:
                            raise RuntimeError(f"frame {frame.number}: {ran} accelerated parts, before it {parts}")
                        outputs.append(output)
                    fields = read(outputs, picture)
                    entry = {"frame": frame.number, "seconds": round(frame.seconds, 3), **fields}
                    file.write(entry)
                    count += 1
                    passed = time.monotonic() - start
                    if page is not None:
                        speed = {"ran_on": ran_on, "per_second": round(count / passed, 1)}
                        page.show(frame.pixels, {**entry, **shown(), **speed})
                    if options.seconds is not None and passed >= options.seconds:
                        break
            except KeyboardInterrupt:
                pass  # the usual way to end a camera
        passed = time.monotonic() - start
    finally:
        ready.close()  # type: ignore[attr-defined]
        if page is not None:
            page.close()
    return Summary(ran_on, count, count / passed)


def add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--web", type=int, metavar="PORT", help="show a video or camera in the browser, for everyone")
    parser.add_argument("--seconds", type=float, help="stop a video or camera after this time")
    help_keep = "begin the file of a camera anew after this many MB and keep one older file, for long runs"
    parser.add_argument("--keep", type=float, metavar="MB", help=help_keep)


def watch_text(
    record: "dict[str, Any]",
    options: argparse.Namespace,
    say: "Callable[[str], object]",
    read: "Callable[[list[Any], Any], tuple[dict[str, Any], str]]",
    result: str,
) -> str:
    """For answers about the whole picture. `read`: (outputs, frame) -> its fields, and the text on the page."""
    latest = ""

    def fields(outputs: "list[Any]", image: Any) -> "dict[str, Any]":
        nonlocal latest
        answer, latest = read(outputs, image)
        return answer

    done = watch(str(options.images), record, options, fields, say, lambda: {"text": latest}, result=result)
    return f"{done.frames} frames, {done.per_second:.1f} per second\nwritten: {options.out / result}\n"


class Lines:
    """A file with one JSON object per line. With `keep` it never gets much larger than that many MB."""

    def __init__(self, path: Path, header: "dict[str, Any]", keep: "float | None") -> None:
        self._path, self._header = path, header
        self._limit = None if keep is None else keep * 1e6
        self._start()

    def _start(self) -> None:
        self._file = self._path.open("w", encoding="utf-8", buffering=1)
        self._size = 0
        self._put(self._header)

    def _put(self, entry: "dict[str, Any]") -> None:
        self._size += self._file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def write(self, entry: "dict[str, Any]") -> None:
        if self._limit is not None and self._size > self._limit:
            self._file.close()
            self._path.replace(self._path.with_name(f"older-{self._path.name}"))
            self._start()
        self._put(entry)

    def close(self) -> None:
        self._file.close()


def _chain(first: T, rest: "Iterator[T]") -> "Iterator[T]":
    yield first
    yield from rest


def parts_of(milliseconds: "dict[str, float]") -> int:
    return sum(value > 0 for value in milliseconds.values())


def check_place(runtime: Any, folder: Path, inputs: "dict[str, Any]", record: "dict[str, Any]") -> "tuple[str, int]":
    """Where one run of the model happened, by the runtime's own profile, and in how many accelerated parts."""
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        session = runtime.Session(folder, Path(work))
        _, milliseconds = session.run(inputs)
        nodes = session.close()
    where = placement(record["result"]["subgraphs"], [milliseconds], nodes, detect_board() is not None)
    return where, parts_of(milliseconds)


class Page:
    """`/`: the page. `/frames`: for each frame two lengths (uint32, big endian), JSON, JPEG.

    A slow browser misses frames; the model does not wait for it, nor for the encoder.
    """

    def __init__(self, port: int) -> None:
        self._changed = threading.Condition()
        self._packet = b""
        self._open = True
        page = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path not in ("/", "/frames"):
                    return self.send_error(404)
                self.send_response(200)
                self.send_header("Cache-Control", "no-store")
                if self.path == "/frames":
                    self.send_header("Content-Type", "application/octet-stream")
                    self.end_headers()
                    return page.stream(self)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(PAGE.read_bytes())

        self._server = ThreadingHTTPServer(("", port), Handler)
        self._server.daemon_threads = True
        self.port: int = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self._jobs: queue.Queue[Any] = queue.Queue(maxsize=1)
        threading.Thread(target=self._encode, daemon=True).start()

    def show(self, pixels: Any, about: "dict[str, Any]") -> None:
        with contextlib.suppress(queue.Full):
            self._jobs.put_nowait((pixels, about))

    def _encode(self) -> None:
        cv2: Any = importlib.import_module("cv2")
        while (job := self._jobs.get()) is not None:
            good, jpeg = cv2.imencode(".jpg", job[0], [cv2.IMWRITE_JPEG_QUALITY, 80])
            if good:
                about, picture = json.dumps(job[1]).encode(), jpeg.tobytes()
                self._send(struct.pack(">II", len(about), len(picture)) + about + picture)

    def _send(self, packet: bytes) -> None:
        with self._changed:
            self._packet = packet
            self._changed.notify_all()

    def stream(self, client: BaseHTTPRequestHandler) -> None:
        # Small buffer: on a slow network old frames do not pile up.
        client.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 256 * 1024)
        client.connection.settimeout(10)
        sent = b""
        try:
            while self._open:
                with self._changed:
                    self._changed.wait(1.0) if self._packet is sent else None
                    packet = self._packet
                if packet is not sent:
                    client.wfile.write(packet)
                    sent = packet
        except OSError:
            pass  # the browser left

    def close(self) -> None:
        self._open = False
        self._jobs.put(None)
        self._server.shutdown()
        self._server.server_close()
