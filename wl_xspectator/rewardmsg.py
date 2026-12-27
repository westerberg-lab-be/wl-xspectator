"""The message by which wl-xcon says that a reward begins or has ended: the reference for every reader.

`docs/contracts/reward-message.md` is the contract; this module and `include/xspectator/reward_message.hpp` are its two
readings, held to the same bytes by the golden files in `tests/golden/reward-v1/`. wl-xcon sends it, this program reads it.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from enum import IntEnum

from wl_xspectator.message import UNKNOWN_ERROR

MAGIC = b"XSRW"
VERSION = 1
BYTES = 64

#: magic, version, state, source, run, sequence, reward, lab, lab error, asked, given, not given, unsure, zeros, last dose,
#: zeros; then the CRC-32 of these
_MESSAGE = struct.Struct("<4sHBBIIQqIHHHH4sq4s")
_CRC = struct.Struct("<I")
assert _MESSAGE.size + _CRC.size == BYTES


class FormatError(ValueError):
    """The bytes, or what was to be packed, break the contract."""


class State(IntEnum):
    NONE_YET = 0  # no reward since the sender's start
    BEGINS = 1
    ENDED = 2


class Source(IntEnum):
    REQUEST = 0  # a task's or an operator's
    BUTTON = 1  # the one on the pump


@dataclass(frozen=True)
class Message:
    """One message's fields, as the contract's table names them."""

    state: State
    run: int
    sequence: int
    source: Source = Source.REQUEST
    reward: int = 0  # wl-xcon's number of it
    lab_ns: int = 0  # of the request, or of when the result was known; 0 unknown
    lab_error_ns: int = UNKNOWN_ERROR
    asked: int = 0  # doses, as the next three
    given: int = 0
    not_given: int = 0
    unsure: int = 0
    last_dose_lab_ns: int = 0  # lab time of the last dose known to be given; 0 none was, or not known


def _require(ok: bool, text: str) -> None:
    if not ok:
        raise FormatError(text)


def _check(m: Message) -> None:
    """The rules on what a message says."""
    _require(m.lab_ns >= 0, f"lab time {m.lab_ns}: before 1970")
    _require(m.lab_ns != 0 or m.lab_error_ns == UNKNOWN_ERROR, "lab time is unknown, but its error is not")
    _require(m.last_dose_lab_ns >= 0, f"the last dose's lab time {m.last_dose_lab_ns}: before 1970")
    _require(m.last_dose_lab_ns == 0 or (m.state is State.ENDED and m.given > 0), "a last dose's time, but no dose known to be given")
    _require(m.lab_ns == 0 or m.last_dose_lab_ns <= m.lab_ns, "the last dose is later than the end")
    if m.state is State.NONE_YET:
        _require(m == Message(State.NONE_YET, m.run, 0), "no reward yet, but something is said of one")
    elif m.state is State.BEGINS:
        _require(m.given == m.not_given == m.unsure == 0, "a reward that begins, but doses that were given, not given or unsure")
    elif m.source is Source.REQUEST:
        _require(m.given + m.not_given + m.unsure == m.asked,
                 f"{m.given} doses given, {m.not_given} not and {m.unsure} unsure are not the {m.asked} asked for")


def decode(data: bytes) -> Message:
    """The message in `data`. Raises FormatError, and nothing else, if it is not exactly one."""
    _require(len(data) == BYTES, f"{len(data)} bytes, not {BYTES}")
    magic, version, state, source, run, sequence, reward, lab_ns, lab_error_ns, *doses, zero, last_dose_lab_ns, zero_too = _MESSAGE.unpack_from(data)
    _require(magic == MAGIC, f"starts with {magic!r}, not XSRW")
    _require(version == VERSION, f"format version {version}, not {VERSION}")
    _require(_CRC.unpack_from(data, _MESSAGE.size)[0] == zlib.crc32(data[: _MESSAGE.size]), "the checksum is not the message's")
    _require(state in iter(State), f"state {state}")
    _require(source in iter(Source), f"source {source}")
    _require(not any(zero + zero_too), "a zero byte is not 0")
    message = Message(State(state), run, sequence, Source(source), reward, lab_ns, lab_error_ns, *doses, last_dose_lab_ns)
    _check(message)
    return message


def encode(m: Message) -> bytes:
    """The message's bytes. Raises FormatError if a reader would refuse them."""
    try:
        data = _MESSAGE.pack(MAGIC, VERSION, m.state, m.source, m.run, m.sequence, m.reward, m.lab_ns, m.lab_error_ns, m.asked,
                             m.given, m.not_given, m.unsure, b"", m.last_dose_lab_ns, b"")
    except struct.error as e:
        raise FormatError(f"a value does not fit its field: {e}") from e
    data += _CRC.pack(zlib.crc32(data))
    decode(data)  # one set of rules, applied to what is really written
    return data
