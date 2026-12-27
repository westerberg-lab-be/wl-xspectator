"""The message of one heartbeat, one start of a breath, or one change of why nothing is measured, and the session's file
`body.bin` that keeps them: the reference for every reader.

`docs/contracts/body-message.md` is the contract; this module and `include/xspectator/body_message.hpp` are its two
readings, held to the same bytes by the golden files in `tests/golden/body-v1/`. In a session the C++ writes; `write` here is
for a second finding made later, which goes into a folder of its own.
"""

from __future__ import annotations

import json
import math
import struct
import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

from wl_xspectator.bodyref import Kind as Found
from wl_xspectator.bodyref import BREATH_ONLY, Settings, Why
from wl_xspectator.message import UNKNOWN_ERROR

MAGIC, FILE_MAGIC = b"XSBM", b"XSBF"
VERSION = 1
BYTES = 80  # a message
MAX_FILE_NAME_BYTES = 255

RIG_CLOCK = 0x01  # the times are on the rig's clock, which is trusted
BY_ARRIVAL = 0x02  # the card's delay is not stated: placed by arrival
ONE_MISSED = 0x04  # the second breath in, or out, in a row

#: magic, version, kind, sensor, run, sequence, number, time, found, next, lab, lab error, error, next's error, period, why,
#: flags, zero; then the CRC-32 of these
_MESSAGE = struct.Struct("<4sHBBIIQqqqqIfffBBH")
_CRC = struct.Struct("<I")
_FILE = struct.Struct("<4sHHII")  # magic, version, zero, the JSON's bytes and their CRC-32
assert _MESSAGE.size + _CRC.size == BYTES
NAN = float("nan")


class FormatError(ValueError):
    """The bytes, or what was to be packed, break the contract."""


class CutShort(FormatError):
    """The file ends inside a message, or inside its header. `session` holds what came before: every whole message; none when
    the header itself is cut."""

    def __init__(self, text: str, session: Session | None):
        super().__init__(text)
        self.session = session


class Kind(IntEnum):
    BEAT = 1
    BREATH_IN = 2
    BREATH_OUT = 3
    CHANGE = 4


class Sensor(IntEnum):
    PULSE = 0
    BREATH = 1


#: Each sensor's channel of the acquisition card, and its number among the card's channels.
CHANNELS = {Sensor.PULSE: ("PULSE", 4), Sensor.BREATH: ("BREATH", 5)}
#: What each sensor's finder looks for.
KINDS = {Sensor.PULSE: (Found.BEAT,), Sensor.BREATH: (Found.BREATH_IN, Found.BREATH_OUT)}
#: The finder's settings in the file's header, in this order.
SETTINGS = ("slowest", "fastest", "rise_least", "jump", "quiet_ms", "barcode_quiet_ms", "wait_ms", "keep_s", "after_break")


@dataclass(frozen=True)
class Message:
    """One message's fields, as the contract's table names them."""

    kind: Kind
    sensor: Sensor
    run: int
    sequence: int
    number: int
    time_ns: int
    found_ns: int = 0  # 0 in a change
    next_ns: int = 0  # 0 exactly when `next_error_ms` is NaN: none
    lab_ns: int = 0  # of `time_ns`; 0 unknown
    lab_error_ns: int = UNKNOWN_ERROR
    error_ms: float = NAN  # these three: NaN in a change
    next_error_ms: float = NAN
    period_ms: float = NAN
    why: Why = Why.NONE
    flags: int = 0

    def lab_of(self, time_ns: int) -> int | None:
        """One of this message's times on the program's clock (`found_ns`, `next_ns`) in lab time; none when not known."""
        return self.lab_ns + (time_ns - self.time_ns) if self.lab_ns else None


def _require(ok: bool, text: str) -> None:
    if not ok:
        raise FormatError(text)


def _is_error(value: float) -> bool:
    return math.isfinite(value) and value >= 0


def _check(m: Message) -> None:
    """The rules on what a message says."""
    _require(m.lab_ns >= 0, f"lab time {m.lab_ns}: before 1970")
    _require(m.lab_ns != 0 or m.lab_error_ns == UNKNOWN_ERROR, "lab time is unknown, but its error is not")
    _require(m.sensor is Sensor.BREATH or m.why not in BREATH_ONLY, f"the reason {m.why.name} of the sensor {m.sensor.name}")
    no_next = m.next_ns == 0 and math.isnan(m.next_error_ms)
    if m.kind is Kind.CHANGE:
        _require(m.found_ns == 0 and no_next and math.isnan(m.error_ms) and math.isnan(m.period_ms), "a change with an event's numbers")
        _require(not m.flags & ONE_MISSED, "a change that says one was missed")
        return
    _require((m.kind is Kind.BEAT) == (m.sensor is Sensor.PULSE), f"a {m.kind.name} of the sensor {m.sensor.name}")
    _require(m.why is Why.NONE, "an event with a reason why nothing is measured")
    _require(m.kind is not Kind.BEAT or not m.flags & ONE_MISSED, "a beat that says one was missed")
    _require(m.found_ns >= m.time_ns, "found before it was")
    _require(_is_error(m.error_ms), f"error {m.error_ms}")
    _require(math.isfinite(m.period_ms) and m.period_ms > 0, f"period {m.period_ms}")
    _require(no_next or (m.next_ns != 0 and m.next_ns > m.found_ns and _is_error(m.next_error_ms)),
             "a next that is not after the finding, or without its error")


def decode(data: bytes) -> Message:
    """The message in `data`. Raises FormatError, and nothing else, if it is not exactly one."""
    _require(len(data) == BYTES, f"{len(data)} bytes, not {BYTES}")
    (magic, version, kind, sensor, run, sequence, number, time_ns, found_ns, next_ns, lab_ns, lab_error_ns, error_ms,
     next_error_ms, period_ms, why, flags, zero) = _MESSAGE.unpack_from(data)
    _require(magic == MAGIC, f"starts with {magic!r}, not XSBM")
    _require(version == VERSION, f"format version {version}, not {VERSION}")
    _require(_CRC.unpack_from(data, _MESSAGE.size)[0] == zlib.crc32(data[: _MESSAGE.size]), "the checksum is not the message's")
    _require(kind in iter(Kind), f"kind {kind}")
    _require(sensor in iter(Sensor), f"sensor {sensor}")
    _require(why in iter(Why), f"why {why}")
    _require(not flags & ~(RIG_CLOCK | BY_ARRIVAL | ONE_MISSED), f"flags {flags:#04x}")
    _require(zero == 0, "a zero byte is not 0")
    message = Message(Kind(kind), Sensor(sensor), run, sequence, number, time_ns, found_ns, next_ns, lab_ns, lab_error_ns,
                      error_ms, next_error_ms, period_ms, Why(why), flags)
    _check(message)
    return message


def encode(m: Message) -> bytes:
    """The message's bytes. Raises FormatError if a reader would refuse them."""
    floats = (NAN if math.isnan(v) else v for v in (m.error_ms, m.next_error_ms, m.period_ms))  # one NaN, whatever came
    try:
        data = _MESSAGE.pack(MAGIC, VERSION, m.kind, m.sensor, m.run, m.sequence, m.number, m.time_ns, m.found_ns, m.next_ns,
                             m.lab_ns, m.lab_error_ns, *floats, m.why, m.flags, 0)
    except (struct.error, OverflowError) as e:
        raise FormatError(f"a value does not fit its field: {e}") from e
    data += _CRC.pack(zlib.crc32(data))
    decode(data)  # one set of rules, applied to what is really written
    return data


# ---- The session's file ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SensorFile:
    """One sensor in the file's header."""

    sensor: Sensor
    file: str  # its file's name, without its folder
    sha256: str  # of that file's bytes
    settings: Settings  # what the finder was made with


@dataclass(frozen=True)
class Session:
    sensors: tuple[SensorFile, ...]
    messages: tuple[Message, ...]
    missing: int  # how many messages the sequence numbers say were made between these and are not here


def _number(value: float) -> str:
    """The shortest form of 6 digits or more, as C writes `%g`, that reads back as the same number."""
    return next(text for digits in range(6, 18) if float(text := f"{value:.{digits}g}") == value)


def _header_json(sensors: Sequence[SensorFile]) -> bytes:
    order = [s.sensor for s in sensors]
    _require(order in ([Sensor.PULSE], [Sensor.BREATH], [Sensor.PULSE, Sensor.BREATH]),
             "the header's sensors are not the pulse, the breath, or both in that order")
    entries = []
    for s in sensors:
        try:
            size = len(s.file.encode())
        except UnicodeEncodeError:
            size = 0
        _require(0 < size <= MAX_FILE_NAME_BYTES and not any(c < " " or c in "\x7f/\\" for c in s.file), f"file {s.file!r}")
        _require(len(s.sha256) == 64 and set(s.sha256) <= set("0123456789abcdef"), f"sha256 {s.sha256!r}")
        _require(s.settings.kinds == KINDS[s.sensor], f"the settings of the sensor {s.sensor.name} are another's")
        channel, number = CHANNELS[s.sensor]
        entry = json.dumps({"sensor": s.sensor.name.lower(), "channel": channel, "number": number, "file": s.file, "sha256": s.sha256},
                           ensure_ascii=True, separators=(",", ":"))
        settings = ",".join(f'"{name}":{_number(getattr(s.settings, name))}' for name in SETTINGS)
        entries.append(f'{entry[:-1]},"settings":{{{settings}}}}}')
    return f'{{"sensors":[{",".join(entries)}]}}'.encode()


def file_header(sensors: Sequence[SensorFile]) -> bytes:
    """The file's first bytes."""
    body = _header_json(sensors)
    return _FILE.pack(FILE_MAGIC, VERSION, 0, len(body), zlib.crc32(body)) + body


def _sensor(e: dict) -> SensorFile:
    sensor = Sensor[e["sensor"].upper()]
    return SensorFile(sensor, e["file"], e["sha256"], Settings(KINDS[sensor], **{k: v if k == "after_break" else float(v) for k, v in e["settings"].items()}))


def _read_header(data: bytes, path) -> tuple[tuple[SensorFile, ...], int]:
    """The sensors, and where the messages begin."""
    if len(data) < _FILE.size:
        _require(FILE_MAGIC.startswith(data[:4]), f"{path}: does not start with XSBF")
        raise CutShort(f"{path}: cut short, inside its header", None)
    magic, version, zero, size, crc = _FILE.unpack_from(data)
    _require(magic == FILE_MAGIC, f"{path}: starts with {magic!r}, not XSBF")
    _require(version == VERSION, f"{path}: format version {version}, not {VERSION}")
    _require(zero == 0, f"{path}: a zero byte is not 0")
    body = data[_FILE.size : _FILE.size + size]
    if len(body) < size:
        raise CutShort(f"{path}: cut short, inside its header", None)
    _require(zlib.crc32(body) == crc, f"{path}: the checksum is not the header's")
    try:
        sensors = tuple(_sensor(e) for e in json.loads(body)["sensors"])
        same = _header_json(sensors) == body
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as e:
        raise FormatError(f"{path}: the header's JSON is not the contract's: {e}") from None
    _require(same, f"{path}: the header's JSON is not in its canonical form")
    return sensors, _FILE.size + size


class _Order:
    """What each message must be after those before it, written or read."""

    def __init__(self, sensors: Sequence[SensorFile]):
        self.last: dict[Sensor, Message | None] = {s.sensor: None for s in sensors}
        self.missing = 0

    def add(self, m: Message) -> None:
        _require(m.sensor in self.last, "a message of a sensor that the header does not name")
        last = self.last[m.sensor]
        if last is None:
            _require(m.kind is Kind.CHANGE, "a sensor's first message is not its state")
        else:
            _require(m.run == last.run, "a message of another run")
            _require(m.sequence > last.sequence, "a message out of its order")
            self.missing += m.sequence - last.sequence - 1
        self.last[m.sensor] = m


def write(path: str | Path, sensors: Sequence[SensorFile], messages: Iterable[Message]) -> int:
    """Writes the file, never over one that is there (FileExistsError). Returns how many messages."""
    data, order, count = [file_header(sensors)], _Order(sensors), 0
    for m in messages:
        data.append(encode(m))
        order.add(m)
        count += 1
    with open(path, "xb") as file:
        file.write(b"".join(data))
    return count


def read(path: str | Path) -> Session:
    """The whole file. A cut one raises CutShort, which holds every whole message in `session`; a damaged one, FormatError."""
    data = Path(path).read_bytes()
    sensors, at = _read_header(data, path)
    order, messages = _Order(sensors), []
    whole = (len(data) - at) // BYTES
    for k in range(whole):
        try:
            messages.append(decode(data[at + k * BYTES : at + (k + 1) * BYTES]))
            order.add(messages[-1])
        except FormatError as e:
            raise FormatError(f"{path}: message {k}: {e}") from None
    session = Session(sensors, tuple(messages), order.missing)
    if rest := len(data) - at - whole * BYTES:
        raise CutShort(f"{path}: cut short, {rest} bytes into message {whole}", session)
    return session
