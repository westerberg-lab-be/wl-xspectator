"""What the page program remembers: the table, the last minute of steps, and the last minutes of small pictures.

All of it is bounded, in memory, and gone when the program stops. `docs/contracts/page-server.md` is the contract.
"""

from __future__ import annotations

import io
import math
import numbers
import threading
from collections import deque
from dataclasses import dataclass
from typing import Callable

from PIL import Image

from wl_xspectator.message import MAX_KEYPOINTS, SLOTS, State
from wl_xspectator.page import Settings
from wl_xspectator.pagemsg import (MAX_INTEGER, STATES, STEP_MS, BodyWhy, PageBody, PageFormatError, PageHead, PageRate, PageSignal,
                                   PageState, PageStep, PageTable, Why, check_step, table_id, unpack)

WINDOW_STEPS = 60_000 // STEP_MS  # the last minute
#: Each camera's newest pictures, kept or not, so that a notice just sent can still be fetched: about a second at the
#: design's 25 a second. An implementation bound, not a setting of the page.
LIVE_KEPT = 25
MAX_SIDE = 65535


@dataclass(frozen=True)
class Picture:
    slot: int
    set: int
    lab_us: int  # 0 unknown
    width: int
    height: int
    gray: bytes  # width * height, one byte a pixel, row after row
    scale: float  # picture px per sensor px
    keypoints: tuple[tuple[float | None, float | None, float | None], ...]  # x, y (full-sensor px), likelihood


@dataclass(eq=False)
class Kept:
    """A picture as held: compressed."""

    slot: int
    set: int
    lab_us: int
    scale: float
    keypoints: tuple[tuple[float | None, float | None, float | None], ...]
    jpeg: bytes
    holders: int = 0  # how many of the camera's two queues hold it

    def notice(self) -> dict:
        return {"slot": self.slot, "set": self.set, "lab_us": self.lab_us, "scale": self.scale,
                "keypoints": [list(point) for point in self.keypoints]}


class _Camera:
    def __init__(self) -> None:
        self.live: deque[Kept] = deque()  # the newest, for fetching what was just announced
        self.past: deque[Kept] = deque()  # keep_per_s a second, for keep_s
        self.by_set: dict[int, Kept] = {}
        self.bucket: int | None = None  # the keep_per_s interval the newest of `past` fell in

    def hold(self, queue: deque, kept: Kept) -> None:
        queue.append(kept)
        kept.holders += 1
        self.by_set[kept.set] = kept

    def drop_oldest(self, queue: deque) -> None:
        old = queue.popleft()
        old.holders -= 1
        if not old.holders and self.by_set.get(old.set) is old:
            del self.by_set[old.set]


def _whole(value: object, high: int = MAX_INTEGER) -> bool:
    return type(value) is int and 0 <= value <= high


def _finite_or_none(value: object) -> float | None:
    if value is None:
        return None
    if not isinstance(value, numbers.Real):
        raise TypeError("not a number")
    return float(value) if math.isfinite(value) else None


def _above_zero(value: object) -> bool:
    try:
        return isinstance(value, numbers.Real) and math.isfinite(value) and value > 0
    except OverflowError:  # a whole number too large for a float
        return False


def _filled(table: PageTable, number: int, near: PageStep) -> PageStep:
    """A step no set fell in: no data for every signal and state, and for the head and each sensor of the body where there is
    one. Its lab time is placed from a step that was held."""
    lab_us = max(0, near.lab_us + (number - near.step) * STEP_MS * 1000) if near.lab_us else 0
    signal = PageSignal(State.NOT_MEASURED, Why.NO_DATA, None, None)
    state = PageState(State.NOT_MEASURED, Why.NO_DATA, 0, ())
    head = near.head and PageHead(State.NOT_MEASURED, Why.NO_DATA, None, None, None, near.head.provisional, None)
    rate = PageRate(State.NOT_MEASURED, BodyWhy.NO_DATA, None, None)
    body = PageBody(near.body.heart and rate, near.body.breath and rate)
    return PageStep(near.run, near.table_id, number, lab_us, (signal,) * len(table.signals), (state,) * len(STATES),
                    head, body)


class Store:
    """Safe to use from several threads. `listen` is told of what changed, in order, and must not block."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.lock = threading.RLock()
        self.bad_messages = 0
        self.bad_pictures = 0
        self.steps_without_table = 0
        self.pictures_without_table = 0
        self._capacity = math.ceil(settings.keep_s * settings.keep_per_s)
        self._listeners: list[Callable[[str, object], None]] = []
        self._table: PageTable | None = None
        self._clear_steps()
        self._clear_pictures()

    def _clear_steps(self) -> None:
        self._steps: dict[int, PageStep] = {}
        self._first: int | None = None  # the first step held of this table: nothing before it is filled
        self._newest: int | None = None

    def _clear_pictures(self) -> None:
        self._cameras = tuple(_Camera() for _ in range(SLOTS))

    def listen(self, listener: Callable[[str, object], None]) -> None:
        """`listener(kind, what)`: ("table", PageTable), ("step", bytes as received) or ("picture", Kept)."""
        self._listeners.append(listener)

    def _tell(self, kind: str, what: object) -> None:
        for listener in self._listeners:
            listener(kind, what)

    # ---- Messages ---------------------------------------------------------------------------------------------------

    def add_message(self, data: bytes) -> None:
        """One page message. A bad one is counted and dropped; a table the config's labels do not fit raises."""
        try:
            message = unpack(data)
        except PageFormatError:
            with self.lock:
                self.bad_messages += 1
            return
        with self.lock:
            if isinstance(message, PageTable):
                self._add_table(message)
            else:
                self._add_step(message, bytes(data))

    def _add_table(self, table: PageTable) -> None:
        self.settings.check_labels(table)
        old = self._table
        if old is not None and table_id(table) == table_id(old):
            return  # sent once a second
        if old is not None:
            # A new run starts over; within a run, what was laid out by the old table goes.
            self._clear_steps()
            if table.run != old.run or table.cameras != old.cameras:
                self._clear_pictures()
        self._table = table
        self._tell("table", table)

    def _add_step(self, step: PageStep, data: bytes) -> None:
        try:
            if self._table is None:
                raise PageFormatError("no table yet")
            check_step(step, self._table)
        except PageFormatError:
            self.steps_without_table += 1
            return
        newest = step.step if self._newest is None else max(self._newest, step.step)
        oldest = newest - WINDOW_STEPS + 1
        if step.step < oldest:
            return
        if newest != self._newest:
            for number in [n for n in self._steps if n < oldest]:
                del self._steps[number]
        self._newest = newest
        self._first = step.step if self._first is None else min(self._first, step.step)
        self._steps[step.step] = step
        self._tell("step", data)

    def table(self) -> PageTable | None:
        with self.lock:
            return self._table

    def newest(self) -> int | None:
        """The newest step's number, or None."""
        with self.lock:
            return self._newest

    def steps(self, since: int) -> list[PageStep]:
        """The steps from number `since` on, at most the last minute, oldest first, with no number left out."""
        with self.lock:
            if self._newest is None:
                return []
            start = max(self._first, self._newest - WINDOW_STEPS + 1)
            held, table = dict(self._steps), self._table
            newest = self._newest
        near = held[min(n for n in held if n >= start)]
        rows = []
        for number in range(start, newest + 1):
            step = held.get(number)
            if step is not None:
                near = step
            if number >= since:
                rows.append(step or _filled(table, number, near))
        return rows

    # ---- Pictures ---------------------------------------------------------------------------------------------------

    def _checked(self, picture: Picture) -> tuple | None:
        """The picture's keypoints made safe to send, or None for a picture that cannot be used."""
        if not (_whole(picture.slot, SLOTS - 1) and _whole(picture.set) and _whole(picture.lab_us)
                and _whole(picture.width, MAX_SIDE) and _whole(picture.height, MAX_SIDE)
                and picture.width and picture.height and len(picture.gray) == picture.width * picture.height
                and _above_zero(picture.scale)
                and len(picture.keypoints) <= MAX_KEYPOINTS):
            return None
        try:
            points = tuple(tuple(_finite_or_none(v) for v in point) for point in picture.keypoints)
        except (TypeError, OverflowError):
            return None
        if any(len(point) != 3 for point in points):
            return None
        return points

    def add_picture(self, picture: Picture) -> None:
        """One small picture. It is compressed here, outside the lock."""
        points = self._checked(picture)
        if points is None:
            with self.lock:
                self.bad_pictures += 1
            return
        if self.table() is None:  # nothing says which points it should have
            with self.lock:
                self.pictures_without_table += 1
            return
        out = io.BytesIO()
        Image.frombytes("L", (picture.width, picture.height), bytes(picture.gray)).save(
            out, "JPEG", quality=self.settings.jpeg_quality)
        kept = Kept(picture.slot, picture.set, picture.lab_us, float(picture.scale), points, out.getvalue())
        with self.lock:
            table = self._table
            if len(points) != len(table.cameras[picture.slot].keypoints):
                self.bad_pictures += 1  # the points would be read under other names
                return
            self._keep(self._cameras[picture.slot], kept)
            self._tell("picture", kept)

    def _keep(self, camera: _Camera, kept: Kept) -> None:
        camera.hold(camera.live, kept)
        if len(camera.live) > LIVE_KEPT:
            camera.drop_oldest(camera.live)
        if not kept.lab_us:
            return  # no lab time: it can never be asked for by one
        bucket = math.floor(kept.lab_us * self.settings.keep_per_s / 1e6)
        if bucket == camera.bucket:
            return
        camera.bucket = bucket
        camera.hold(camera.past, kept)
        oldest = kept.lab_us - self.settings.keep_s * 1e6
        while len(camera.past) > self._capacity or camera.past[0].lab_us < oldest:
            camera.drop_oldest(camera.past)

    def picture(self, slot: int, number: int) -> bytes | None:
        """The JPEG of camera `slot`'s set `number`, or None when it is not held."""
        with self.lock:
            kept = self._cameras[slot].by_set.get(number)
            return kept.jpeg if kept else None

    def pictures_held(self) -> int:
        with self.lock:
            return sum(len(camera.by_set) for camera in self._cameras)

    def past(self, lab_us: int) -> list[Kept | None]:
        """For each slot the kept picture nearest `lab_us`, or None when none lies within `past_within_ms`."""
        within = self.settings.past_within_ms * 1000
        with self.lock:
            nearest = [min(camera.past, key=lambda k: abs(k.lab_us - lab_us), default=None)
                       for camera in self._cameras]
        return [k if k is not None and abs(k.lab_us - lab_us) <= within else None for k in nearest]
