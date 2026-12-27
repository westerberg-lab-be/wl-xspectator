"""The page message: the reference for its readers. `docs/contracts/page-message.md` is the contract.

The camera program writes it with `include/xspectator/page_message.hpp`; the page program and wl-xcon read it. Both
languages are held to the golden files in `tests/golden/page-v2/`. Packing and reading keep the same rules.
"""

from __future__ import annotations

import json
import math
import numbers
import zlib
from dataclasses import dataclass
from enum import IntEnum

from wl_xspectator.message import MAX_KEYPOINTS, MAX_NAME_BYTES, MAX_SIGNALS, SLOTS, State

VERSION = 2
STEP_MS = 50
STATES = ("drowsy", "restless", "looking_away")  # the order of a step's states
LINES = ("confidence", "level", "none")
AGAINST = ("sessions", "today")
SIDES = ("left", "right")  # the animal's own, of a head turned away
USUALS = ("past", "today")  # a state's `usual`, in this order: the last sessions' and today's start
MAX_SOURCES = 16  # a state's `from`, and its `out`
MAX_INTEGER = 2**53 - 1  # the largest a browser's number holds with no digit lost
NUMBER_LIMIT = 1e11  # a number whose rounded size reaches this is refused
LEAST_ERROR = 1e-4  # an angle's or a rate's error that rounds to 0 is written as this: 0 would say "exact"
_U32 = 2**32 - 1

__all__ = ["State", "Why", "BodyWhy", "SignalEntry", "PageCamera", "PageTable", "PageSignal", "PageSource", "PageOut",
           "PageState", "PageHead", "PageRate", "PageBody", "PageStep", "PageFormatError", "table_id", "pack_table", "pack_step", "unpack",
           "check_step"]


class Why(IntEnum):
    """The signals contract's, and two of the page's own: 8 and 9."""

    NONE = 0
    CAMERA = 1
    LAMP = 2
    MODEL = 3
    SOUND_INPUT = 4
    NOT_CALIBRATED = 5
    NOT_SET = 6
    LIKELIHOOD = 7
    NO_DATA = 8
    LEARNING = 9  # learning its usual
    BLOCKED = 10  # something of the rig, the stereoscope, stands in the camera's view
    TOO_ROUGH = 11  # measured, with too large an error to say


class BodyWhy(IntEnum):
    """Why a rate of the body is not measured: the body message's list (`bodyref.Why`), and the page's own 8. **Not `Why`'s
    numbers:** 6 is unsteady here and "not set" there."""

    NONE = 0
    CARD = 1
    SENTINEL = 2
    NO_BARCODE = 3
    FLAT = 4
    CLIPPED = 5
    UNSTEADY = 6
    STARTING = 7
    NO_DATA = 8
    REWARD = 9  # these two: the breath's alone
    REWARDS_UNKNOWN = 10


class PageFormatError(ValueError):
    """The bytes, or what was to be packed, break the contract."""


@dataclass(frozen=True)
class SignalEntry:
    name: str
    line: str  # "confidence", "level" or "none"


@dataclass(frozen=True)
class PageCamera:
    role: str
    keypoints: tuple[str, ...]
    floors: tuple[float | None, ...]  # one a keypoint


@dataclass(frozen=True)
class PageTable:
    run: int
    signals: tuple[SignalEntry, ...]
    cameras: tuple[PageCamera, ...]  # one a slot
    head_still: str | None = None  # the first signal of kind `head_still`, in the signal file's order; None: there is none


@dataclass(frozen=True)
class PageSignal:
    state: int  # State
    why: int  # Why
    value: float | None
    threshold: float | None


@dataclass(frozen=True)
class PageSource:
    source: str
    against: str | None  # "sessions", "today" or None
    factor: float | None


@dataclass(frozen=True)
class PageOut:
    source: str
    why: int  # Why, never NONE


@dataclass(frozen=True)
class PageState:
    state: int  # State
    why: int  # Why
    since_lab_us: int
    sources: tuple[PageSource, ...]  # the key "from"
    out: tuple[PageOut, ...] = ()  # the sources that are not measured
    usual: tuple[str, ...] = ()  # which of USUALS it is judged against
    today_from_us: int | None = None  # lab time from which its "today" counts; None: not in use, or unknown


@dataclass(frozen=True)
class PageHead:
    state: int  # State.OFF for measured, or State.NOT_MEASURED: as the signals message's head_state
    why: int  # Why; 0 exactly when measured
    deg: tuple[float, float, float] | None  # turn, nod, tilt; None when not measured
    deg_error: tuple[float, float, float] | None  # the total error, one standard deviation, each above 0; None when not measured
    deg_noise: tuple[float, float, float] | None  # the part of it that is new in each set
    provisional: bool  # the head shape is
    side: str | None  # one of SIDES for a head turned away, else None


@dataclass(frozen=True)
class PageRate:
    """The heart's or the breath's rate."""

    state: int  # State.OFF for measured, or State.NOT_MEASURED
    why: int  # BodyWhy; 0 exactly when measured
    rate: float | None  # a minute, above 0; None when not measured
    rate_error: float | None  # one standard deviation, above 0; None when not measured


@dataclass(frozen=True)
class PageBody:
    """Each None when that sensor is not set up on this rig."""

    heart: PageRate | None = None
    breath: PageRate | None = None


@dataclass(frozen=True)
class PageStep:
    run: int
    table_id: int
    step: int
    lab_us: int
    signals: tuple[PageSignal, ...]  # the table's order
    states: tuple[PageState, ...]  # STATES' order
    head: PageHead | None = None  # None only when the signals message's table names no head shape and no calibration
    body: PageBody | None = None  # to be given, or `pack_step` refuses: `PageBody(None, None)` on a rig with neither sensor


# ---- Writing --------------------------------------------------------------------------------------------------


def _integer(value: object, what: str, low: int = 0, high: int = MAX_INTEGER) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise PageFormatError(f"{what} is {value!r}; a whole number from {low} to {high}")
    return int(value)


def _number(value: object, what: str) -> float | None:
    """floor(v * 1e4 + 0.5) / 1e4, or None for none."""
    if value is None:
        return None
    if not isinstance(value, numbers.Real) or isinstance(value, bool):
        raise PageFormatError(f"{what} is not a number")
    try:
        v = float(value)
    except OverflowError:  # a whole number of hundreds of digits
        v = math.inf
    if math.isfinite(v) and abs(v) <= NUMBER_LIMIT:
        rounded = math.floor(v * 1e4 + 0.5) / 1e4
        if abs(rounded) < NUMBER_LIMIT:
            return rounded
    raise PageFormatError(f"{what} is {v}; finite and under {NUMBER_LIMIT:g}, or none")


def _name(text: object, what: str) -> str:
    if not isinstance(text, str):
        raise PageFormatError(f"{what} is not a string")
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        raise PageFormatError(f"{what} is not UTF-8") from None
    if not 1 <= size <= MAX_NAME_BYTES:
        raise PageFormatError(f"{what} is {size} bytes; 1 to {MAX_NAME_BYTES}")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in text):
        raise PageFormatError(f"{what} holds a control character")
    return text


def _names(names: list[str], what: str, most: int) -> list[str]:
    if len(names) > most:
        raise PageFormatError(f"{what}: {len(names)}, at most {most}")
    for name in names:
        _name(name, f"a name in {what}")
    if len(set(names)) != len(names):
        raise PageFormatError(f"{what} names one thing twice")
    return names


def _dump(document: dict) -> bytes:
    return json.dumps(document, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _table_document(table: PageTable) -> dict:
    """The table's document with `table_id` absent."""
    run = _integer(table.run, "run", high=_U32)
    _names([s.name for s in table.signals], "signals", MAX_SIGNALS)
    for signal in table.signals:
        if signal.line not in LINES:
            raise PageFormatError(f"signal {signal.name!r}: line {signal.line!r}; one of {', '.join(LINES)}")
    if table.head_still is not None and table.head_still not in [s.name for s in table.signals]:
        raise PageFormatError(f"head_still is {table.head_still!r}; the name of one of the signals, or none")
    if len(table.cameras) != SLOTS:
        raise PageFormatError(f"cameras: {len(table.cameras)}, not {SLOTS}")
    cameras = []
    for camera in table.cameras:
        _name(camera.role, "a camera's role")
        keypoints = _names(list(camera.keypoints), f"{camera.role}'s keypoints", MAX_KEYPOINTS)
        if len(camera.floors) != len(keypoints):
            raise PageFormatError(f"{camera.role}: {len(camera.floors)} floors for {len(keypoints)} keypoints")
        floors = [_number(f, f"a floor of {camera.role}") for f in camera.floors]
        cameras.append({"role": camera.role, "keypoints": keypoints, "floors": floors})
    if len({camera.role for camera in table.cameras}) != SLOTS:
        raise PageFormatError("two cameras have one role")
    return {
        "v": VERSION, "kind": "table", "run": run, "step_ms": STEP_MS,
        "signals": [{"name": s.name, "line": s.line} for s in table.signals], "head_still": table.head_still,
        "states": list(STATES), "cameras": cameras,
    }


def _id(document: dict) -> int:
    return zlib.crc32(_dump(document)) or 1


def table_id(table: PageTable) -> int:
    """CRC-32 (zlib's) of the table's JSON with `table_id` absent; 1 where that is 0."""
    return _id(_table_document(table))


def pack_table(table: PageTable) -> bytes:
    """A table message. Raises `PageFormatError`."""
    document = _table_document(table)
    head = {key: document.pop(key) for key in ("v", "kind", "run")}
    return _dump({**head, "table_id": _id({**head, **document}), **document})


def _state_and_why(state: object, why: object, what: str, whys: type[IntEnum] = Why) -> list[int]:
    state = _integer(state, f"{what}: state", high=State.NOT_MEASURED)
    why = _integer(why, f"{what}: why", high=max(whys))
    if (state == State.NOT_MEASURED) != (why != Why.NONE):
        raise PageFormatError(f"{what}: state {state} with why {why}; state 2 if and only if why is not 0")
    return [state, why]


def _state_document(entry: PageState, name: str) -> dict:
    state, why = _state_and_why(entry.state, entry.why, name)
    since = _integer(entry.since_lab_us, f"{name}: since_lab_us")
    if state == State.OFF and since != 0:
        raise PageFormatError(f"{name}: since_lab_us is {since}; 0 when off")
    if len(entry.sources) > MAX_SOURCES or (entry.sources and state != State.ON):
        raise PageFormatError(f"{name}: from has {len(entry.sources)}; none unless on, at most {MAX_SOURCES}")
    sources = []
    for source in entry.sources:
        _name(source.source, f"{name}: a source")
        if source.against is not None and source.against not in AGAINST:
            raise PageFormatError(f"{name}: against {source.against!r}; 'sessions', 'today' or none")
        sources.append({
            "source": source.source, "against": source.against,
            "factor": _number(source.factor, f"{name}: a factor"),
        })
    if len(entry.out) > MAX_SOURCES:
        raise PageFormatError(f"{name}: out has {len(entry.out)}; at most {MAX_SOURCES}")
    out = []
    for source in entry.out:
        _name(source.source, f"{name}: a source")
        out.append({"source": source.source, "why": _integer(source.why, f"{name}: a source's why", 1, max(Why))})
    named = {s.source for s in entry.sources} | {s.source for s in entry.out}
    if len(named) != len({s.source for s in entry.sources}) + len(out):
        raise PageFormatError(f"{name}: a source that is out is named twice")
    usual = [u for u in USUALS if u in entry.usual]
    if list(entry.usual) != usual or (usual and state == State.NOT_MEASURED):
        raise PageFormatError(f"{name}: usual is {entry.usual!r}; {', '.join(USUALS)}, in order, none when not measured")
    start = entry.today_from_us
    if start is not None:
        _integer(start, f"{name}: today_from_us", 1)
        if "today" not in usual:
            raise PageFormatError(f"{name}: today_from_us is {start}; none unless 'today' is in usual")
    return {"state": state, "why": why, "since_lab_us": since, "from": sources, "out": out, "usual": usual,
            "today_from_us": start}


def _three(values: object, what: str) -> list[float]:
    if not isinstance(values, (tuple, list)) or len(values) != 3 or None in values:
        raise PageFormatError(f"{what} is {values!r}; three numbers when the head is measured")
    return [_number(v, what) for v in values]


def _head_document(head: PageHead) -> dict:
    state, why = _state_and_why(head.state, head.why, "the head")
    if state == State.ON:
        raise PageFormatError("the head: state 1; 0 or 2")
    if not isinstance(head.provisional, bool):
        raise PageFormatError(f"the head: provisional is {head.provisional!r}; true or false")
    if state == State.NOT_MEASURED:
        for key in ("deg", "deg_error", "deg_noise"):
            if getattr(head, key) is not None:
                raise PageFormatError(f"the head: {key} is {getattr(head, key)!r}; none when not measured")
        deg = error = noise = None
    else:
        deg, error, noise = (_three(getattr(head, key), f"the head: {key}") for key in ("deg", "deg_error", "deg_noise"))
        for key in ("deg_error", "deg_noise"):
            if not all(e > 0 for e in getattr(head, key)):
                raise PageFormatError(f"the head: {key} is {getattr(head, key)!r}; each above 0")
        if any(n > e for n, e in zip(head.deg_noise, head.deg_error)):
            raise PageFormatError(f"the head: deg_noise is {head.deg_noise!r}, more than the total error {head.deg_error!r}")
        error, noise = ([max(e, LEAST_ERROR) for e in values] for values in (error, noise))
    if head.side is not None and head.side not in SIDES:
        raise PageFormatError(f"the head: side {head.side!r}; {', '.join(SIDES)} or none")
    return {"state": state, "why": why, "deg": deg, "deg_error": error, "deg_noise": noise,
            "provisional": head.provisional, "side": head.side}


def _rate_document(rate: PageRate | None, name: str) -> dict | None:
    if rate is None:
        return None
    state, why = _state_and_why(rate.state, rate.why, name, BodyWhy)
    if state == State.ON:
        raise PageFormatError(f"{name}: state 1; 0 or 2")
    if name == "heart" and why in (BodyWhy.REWARD, BodyWhy.REWARDS_UNKNOWN):
        raise PageFormatError(f"{name}: why {why}; the breath's alone")
    numbers_ = {}
    for key, least in (("rate", 0.0), ("rate_error", LEAST_ERROR)):
        value = getattr(rate, key)
        if state == State.NOT_MEASURED:
            if value is not None:
                raise PageFormatError(f"{name}: {key} is {value!r}; none when not measured")
        else:
            rounded = _number(value, f"{name}: {key}")
            if rounded is None or not value > 0 or not max(rounded, least) > 0:
                raise PageFormatError(f"{name}: {key} is {value!r}; above 0 when measured")
            value = max(rounded, least)
        numbers_[key] = value
    return {"state": state, "why": why, **numbers_}


def pack_step(step: PageStep) -> bytes:
    """A step message. Raises `PageFormatError`."""
    if len(step.signals) > MAX_SIGNALS:
        raise PageFormatError(f"signals: {len(step.signals)}, at most {MAX_SIGNALS}")
    if len(step.states) != len(STATES):
        raise PageFormatError(f"states: {len(step.states)}, not {len(STATES)}")
    if step.body is None:
        raise PageFormatError("body: not given; both its sensors None when neither is set up")
    return _dump({
        "v": VERSION, "kind": "step",
        "run": _integer(step.run, "run", high=_U32),
        "table_id": _integer(step.table_id, "table_id", low=1, high=_U32),
        "step": _integer(step.step, "step"),
        "lab_us": _integer(step.lab_us, "lab_us"),
        "signals": [
            [*_state_and_why(row.state, row.why, f"signal {i}"),
             _number(row.value, f"signal {i}: value"), _number(row.threshold, f"signal {i}: threshold")]
            for i, row in enumerate(step.signals)
        ],
        "states": [_state_document(entry, name) for entry, name in zip(step.states, STATES)],
        "head": None if step.head is None else _head_document(step.head),
        "body": {"heart": _rate_document(step.body.heart, "heart"), "breath": _rate_document(step.body.breath, "breath")},
    })


# ---- Reading --------------------------------------------------------------------------------------------------


def _object(value: object, keys: tuple[str, ...], what: str) -> dict:
    if not isinstance(value, dict):
        raise PageFormatError(f"{what} is not an object")
    for key in keys:
        if key not in value:
            raise PageFormatError(f"{what}: missing key {key!r}")
    for key in value:
        if key not in keys:
            raise PageFormatError(f"{what}: extra key {key!r}")
    return value


def _list(value: object, what: str, length: int | None = None) -> list:
    if not isinstance(value, list):
        raise PageFormatError(f"{what} is not a list")
    if length is not None and len(value) != length:
        raise PageFormatError(f"{what}: {len(value)}, not {length}")
    return value


def _read_table(document: dict) -> PageTable:
    _object(document, ("v", "kind", "run", "table_id", "step_ms", "signals", "head_still", "states", "cameras"), "the table")
    if document["step_ms"] != STEP_MS:
        raise PageFormatError(f"step_ms is {document['step_ms']!r}, not {STEP_MS}")
    if document["states"] != list(STATES):
        raise PageFormatError(f"states are not {', '.join(STATES)}")
    signals = tuple(
        SignalEntry(**_object(s, ("name", "line"), "a signal")) for s in _list(document["signals"], "signals")
    )
    cameras = []
    for entry in _list(document["cameras"], "cameras", SLOTS):
        camera = _object(entry, ("role", "keypoints", "floors"), "a camera")
        cameras.append(PageCamera(
            camera["role"], tuple(_list(camera["keypoints"], "keypoints")), tuple(_list(camera["floors"], "floors")),
        ))
    table = PageTable(document["run"], signals, tuple(cameras), document["head_still"])
    if document["table_id"] != table_id(table):
        raise PageFormatError("table_id is not the table's CRC")
    return table


def _read_step(document: dict) -> PageStep:
    _object(document, ("v", "kind", "run", "table_id", "step", "lab_us", "signals", "states", "head", "body"), "the step")
    signals = []
    for i, row in enumerate(_list(document["signals"], "signals")):
        if not isinstance(row, list) or len(row) != 4:
            raise PageFormatError(f"signal {i} has {len(row) if isinstance(row, list) else 'no'} entries, not 4")
        signals.append(PageSignal(*row))
    states = []
    for name, entry in zip(STATES, _list(document["states"], "states", len(STATES))):
        state = _object(entry, ("state", "why", "since_lab_us", "from", "out", "usual", "today_from_us"), name)
        sources = tuple(
            PageSource(**_object(s, ("source", "against", "factor"), f"{name}'s source"))
            for s in _list(state["from"], f"{name}: from")
        )
        out = tuple(
            PageOut(**_object(s, ("source", "why"), f"{name}: a source that is out"))
            for s in _list(state["out"], f"{name}: out")
        )
        usual = tuple(_list(state["usual"], f"{name}: usual"))
        states.append(PageState(state["state"], state["why"], state["since_lab_us"], sources, out, usual,
                                state["today_from_us"]))
    head = document["head"]
    if head is not None:
        _object(head, ("state", "why", "deg", "deg_error", "deg_noise", "provisional", "side"), "the head")
        three = [None if head[key] is None else tuple(_list(head[key], f"the head: {key}", 3))
                 for key in ("deg", "deg_error", "deg_noise")]
        head = PageHead(head["state"], head["why"], *three, head["provisional"], head["side"])
    rates = _object(document["body"], ("heart", "breath"), "the body")
    body = PageBody(**{name: None if rate is None else PageRate(**_object(rate, ("state", "why", "rate", "rate_error"), name))
                       for name, rate in rates.items()})
    return PageStep(
        document["run"], document["table_id"], document["step"], document["lab_us"], tuple(signals), tuple(states),
        head, body,
    )


def unpack(data: bytes) -> PageTable | PageStep:
    """Reads one message, its numbers as rounded. Raises `PageFormatError` for anything the contract does not allow."""
    data = bytes(data)
    try:
        document = json.loads(data.decode("ascii"))
    except (ValueError, RecursionError):
        raise PageFormatError("not JSON in ASCII") from None
    if not isinstance(document, dict):
        raise PageFormatError("the message is not an object")
    version = document.get("v")
    if type(version) is not int or version != VERSION:
        raise PageFormatError(f"version {version!r}, not {VERSION}")
    kind = document.get("kind")
    if kind == "table":
        message = _read_table(document)
        written = pack_table(message)
    elif kind == "step":
        message = _read_step(document)
        written = pack_step(message)
    else:
        raise PageFormatError(f"kind {kind!r}")
    # One message has one form: what was read, written again, is what was received.
    if written != data:
        raise PageFormatError("not in the canonical form")
    return message


def check_step(step: PageStep, table: PageTable) -> None:
    """A step is read only by the table it names: raises `PageFormatError` for any other, or with other rows."""
    if step.run != table.run or step.table_id != table_id(table):
        raise PageFormatError(f"the step is of table {step.table_id}, run {step.run}, not of this one")
    if len(step.signals) != len(table.signals):
        raise PageFormatError(f"{len(step.signals)} signal rows; the table has {len(table.signals)}")
