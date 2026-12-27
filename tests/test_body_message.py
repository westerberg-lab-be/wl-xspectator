"""The message of beats and breaths, and the session's file (`docs/contracts/body-message.md`): the Python side, the golden
bytes, and whole simulated sessions that C++'s `Body` found, told and saved (`xspectator_replay --body`, "save").

C++ reads and writes the same golden files in `tests/cpp/body_message_test.cpp`."""

from __future__ import annotations

import hashlib
import json
import math
import re
import struct
import subprocess
import zlib
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest

import make_golden_body as golden
import signals_replay as rp
import test_body as tb
from wl_xspectator import bodymsg as b
from wl_xspectator import bodyref
from wl_xspectator.bodyref import Why
from wl_xspectator.simbody import Event, Script

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "contracts" / "body-message.md"
MESSAGES = golden.session()
BEAT = MESSAGES[8]  # everything measured and known
MISSED = next(m for m in MESSAGES if m.flags & b.ONE_MISSED)
CHANGE = MESSAGES[0]
BREATHS_CHANGE = MESSAGES[1]
NAN = math.nan


def _again(data: bytes) -> bytes:
    """With the checksum made right."""
    return data[:76] + struct.pack("<I", zlib.crc32(data[:76]))


# ---- The golden files -----------------------------------------------------------------------------------------------


def test_golden_files_are_the_codes_own():
    assert golden.check() == []


def test_python_reads_its_own_bytes_again():
    """C++'s half is `BodyMessage.PythonAndCppReadEachOthersBytes`."""
    data = (golden.FOLDER / "messages.bin").read_bytes()
    said = json.loads((golden.FOLDER / "messages.json").read_text())["messages"]
    assert len(data) == b.BYTES * len(said) and {m["why"] for m in said} == set(map(int, Why))
    assert {m["kind"] for m in said} == set(map(int, b.Kind))
    for k, one in enumerate(said):
        message = b.decode(data[80 * k : 80 * k + 80])
        assert b.encode(message) == data[80 * k : 80 * k + 80]
        for field in fields(message):
            value = getattr(message, field.name)
            assert one[field.name] == (None if value != value else value), (k, field.name)


# ---- Each field at its offset, and what is refused -------------------------------------------------------------------

_FORMATS = {"4 bytes": "4s", "u8": "B", "u16": "H", "u32": "I", "u64": "Q", "i64": "q", "f32": "f"}


def _documented(heading: str) -> dict[str, tuple[int, str]]:
    section = CONTRACT.read_text(encoding="utf-8").split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| (\d+) \| (`\w+`|zero) \| ([^|]+?) \|", section, re.M)
    return {field.strip("`"): (int(offset), "<" + _FORMATS[kind]) for offset, field, kind in rows}


def test_each_field_sits_at_its_documented_offset():
    table = _documented("The message")
    spans = sorted((at, at + struct.calcsize(form)) for at, form in table.values())
    assert spans[0][0] == 0 and spans[-1][1] == b.BYTES and all(x[1] == y[0] for x, y in zip(spans, spans[1:]))
    assert set(table) == {f.name for f in fields(b.Message)} | {"magic", "version", "zero", "crc"}
    base = b.encode(MISSED)
    changes = {"kind": b.Kind.BREATH_IN, "run": 7, "sequence": 9, "number": 2**40 + 1, "time_ns": MISSED.time_ns - 2**33,
               "found_ns": MISSED.found_ns + 5, "next_ns": MISSED.next_ns + 2**40, "lab_ns": 1, "lab_error_ns": 5, "error_ms": 0.375,
               "next_error_ms": 9.5, "period_ms": 812.5, "flags": b.RIG_CLOCK}
    for field, value in changes.items():
        other = b.encode(replace(MISSED, **{field: value}))
        at, form = table[field]
        assert struct.unpack_from(form, other, at)[0] == value, field
        size = struct.calcsize(form)
        assert base[:at] + base[at + size : 76] == other[:at] + other[at + size : 76] and base != other, field
    assert b.encode(replace(CHANGE, why=Why.FLAT))[table["why"][0]] == Why.FLAT
    assert b.encode(replace(CHANGE, sensor=b.Sensor.BREATH))[table["sensor"][0]] == b.Sensor.BREATH
    assert base[:6] == b"XSBM\x01\x00" and struct.unpack_from("<I", base, table["crc"][0])[0] == zlib.crc32(base[:76])


def test_the_files_header_is_as_documented():
    table = _documented("The session's file")
    data = (golden.FOLDER / "body.bin").read_bytes()
    said = {field: struct.unpack_from(form, data, at)[0] for field, (at, form) in table.items()}
    size = said["bytes"]
    assert said == {"magic": b"XSBF", "version": 1, "zero": 0, "bytes": size, "crc": zlib.crc32(data[16 : 16 + size])}
    assert json.loads(data[16 : 16 + size]) == {"sensors": [
        {"sensor": "pulse", "channel": "PULSE", "number": 4, "file": "pulse é.toml", "sha256": hashlib.sha256(b"a pulse clip").hexdigest(),
         "settings": {"slowest": 90, "fastest": 300, "rise_least": 0.2, "jump": 1, "quiet_ms": 60, "barcode_quiet_ms": 950, "wait_ms": 100,
                      "keep_s": 30, "after_break": 4}},
        {"sensor": "breath", "channel": "BREATH", "number": 5, "file": "breath.toml",
         "sha256": hashlib.sha256(b"a breath probe").hexdigest(),
         "settings": {"slowest": 10.123456789, "fastest": 90, "rise_least": 0.1 + 0.2, "jump": 1e-7, "quiet_ms": 200,
                      "barcode_quiet_ms": 1234567 / 1024, "wait_ms": 200, "keep_s": 12.5, "after_break": 2}}]}
    assert b'"settings":{"slowest":90,"fastest":300,"rise_least":0.2,"jump":1,' in data
    assert b'"slowest":10.123456789,"fastest":90,"rise_least":0.30000000000000004,"jump":1e-07,' in data
    assert (len(data) - 16 - size) == 80 * len(MESSAGES)


#: (a good message, the field, what it may not be). Each is written over the good message's bytes, its checksum made right.
WRONG = [
    (BEAT, "magic", b"XSSG"), (BEAT, "version", 0), (BEAT, "version", 2), (BEAT, "zero", 1), (BEAT, "zero", 0x100),
    (BEAT, "kind", 0), (BEAT, "kind", 5), (BEAT, "kind", 2), (MISSED, "kind", 1), (BEAT, "sensor", 1), (BEAT, "sensor", 2),
    (MISSED, "sensor", 0), (CHANGE, "sensor", 2), (CHANGE, "why", 8), (BREATHS_CHANGE, "why", 8), (CHANGE, "why", 9), (CHANGE, "why", 10),
    (BREATHS_CHANGE, "why", 11), (MISSED, "why", 9), (BEAT, "why", 1), (BEAT, "kind", 4),
    (BEAT, "flags", 0x08), (BEAT, "flags", 0x80), (BEAT, "flags", b.ONE_MISSED), (CHANGE, "flags", b.ONE_MISSED), (CHANGE, "kind", 1),
    (BEAT, "found_ns", BEAT.time_ns - 1), (CHANGE, "found_ns", 1),
    (BEAT, "next_ns", 0), (BEAT, "next_ns", BEAT.found_ns), (BEAT, "next_ns", -1), (CHANGE, "next_ns", 1),
    (BEAT, "next_error_ms", NAN), (BEAT, "next_error_ms", -0.5), (BEAT, "next_error_ms", math.inf), (CHANGE, "next_error_ms", 1.0),
    (BEAT, "error_ms", NAN), (BEAT, "error_ms", -0.5), (BEAT, "error_ms", math.inf), (CHANGE, "error_ms", 0.0),
    (BEAT, "period_ms", NAN), (BEAT, "period_ms", 0.0), (BEAT, "period_ms", -1.0), (BEAT, "period_ms", math.inf), (CHANGE, "period_ms", 0.0),
    (BEAT, "lab_ns", 0), (BEAT, "lab_ns", -1), (CHANGE, "lab_error_ns", 5),
]


def _written_over(message: b.Message, field: str, value) -> bytes:
    at, form = _documented("The message")[field]
    data = bytearray(b.encode(message))
    struct.pack_into(form, data, at, value)
    return _again(bytes(data))


def _cpp_decodes(tmp_path, messages: list[bytes]) -> list[bytes | None]:
    """What C++ makes of each: the bytes it writes again, or none where it refuses."""
    (tmp_path / "in").write_bytes(b"".join(messages))
    subprocess.run([rp.REPLAY, "--body-messages", tmp_path / "in", "--out", tmp_path / "out"], check=True)
    out = (tmp_path / "out").read_bytes()
    assert len(out) == 81 * len(messages)
    return [out[k + 1 : k + 81] if out[k] else None for k in range(0, len(out), 81)]


def test_every_field_out_of_range_is_refused_in_both_languages(tmp_path):
    bad = [_written_over(*one) for one in WRONG]
    for one, data in zip(WRONG, bad):
        with pytest.raises(b.FormatError):
            b.decode(data)
            pytest.fail(f"taken: {one[1:]}")
    said = _cpp_decodes(tmp_path, bad)
    assert [one[1:] for one, got in zip(WRONG, said) if got is not None] == []


def test_both_languages_take_and_refuse_the_same(tmp_path):
    """Good messages with one or two fields written over by edge values and by chance."""
    rng = np.random.default_rng(5)
    table = {k: v for k, v in _documented("The message").items() if k != "crc"}
    edges = {"B": [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 255], "H": [0, 1, 2], "I": [0, 1, 2**32 - 1], "Q": [0, 2**64 - 1],
             "q": [0, 1, -1, 2**63 - 1, -(2**63), BEAT.time_ns, BEAT.found_ns, BEAT.next_ns],
             "f": [0.0, -0.0, 1e-45, 3e38, -1.0, NAN, math.inf, -math.inf, 5.0], "4s": [b"XSBM", b"XSBF"]}
    made = []
    for _ in range(4000):
        data = bytearray(b.encode(MESSAGES[rng.integers(len(MESSAGES))]))
        for field in rng.choice(list(table), rng.integers(1, 3)):
            at, form = table[field]
            struct.pack_into(form, data, at, edges[form[1:]][rng.integers(len(edges[form[1:]]))])
        made.append(_again(bytes(data)))
    ours = []
    for data in made:
        try:
            ours.append(b.encode(b.decode(data)))
        except b.FormatError:
            ours.append(None)
    assert 500 < sum(o is None for o in ours) < 3500
    assert _cpp_decodes(tmp_path, made) == ours


@pytest.mark.parametrize("change", [{"run": 2**32}, {"sequence": -1}, {"number": -1}, {"time_ns": 2**63}, {"lab_error_ns": 2**32},
                                    {"error_ms": 1e300}, {"flags": 256}])
def test_a_number_too_large_for_its_field_is_refused(change):
    with pytest.raises(b.FormatError):
        b.encode(replace(BEAT, **change))


def test_a_message_of_another_length_or_with_a_changed_byte_is_refused():
    good = b.encode(BEAT)
    for bad in (b"", good[:-1], good + b"\0", *(good[:i] + bytes([good[i] ^ 1]) + good[i + 1 :] for i in range(80))):
        with pytest.raises(b.FormatError):
            b.decode(bad)


def test_any_time_of_a_message_has_its_lab_time_or_none():
    assert BEAT.lab_of(BEAT.found_ns) == BEAT.lab_ns + 152_000_000
    assert replace(BEAT, lab_ns=0, lab_error_ns=b.UNKNOWN_ERROR).lab_of(BEAT.found_ns) is None


@pytest.mark.parametrize("why, name", [(9, "REWARD"), (10, "REWARDS_UNKNOWN")])
def test_the_reasons_of_a_reward_are_the_breath_probes_alone(why, name):
    """8 is the page's own "no data", and stays free here."""
    assert Why[name] == why and 8 not in set(Why)
    data = b.encode(replace(BREATHS_CHANGE, why=Why(why)))
    assert data[72] == why and b.decode(data).why is Why(why)
    with pytest.raises(b.FormatError, match="PULSE"):
        b.encode(replace(CHANGE, why=Why(why)))


# ---- The session's file ----------------------------------------------------------------------------------------------


def _same(a, c) -> bool:
    return [*map(b.encode, a)] == [*map(b.encode, c)]  # NaN is not equal to itself


def test_a_file_is_read_as_it_was_written():
    session = b.read(golden.FOLDER / "body.bin")
    assert session.sensors == golden.SENSORS and _same(session.messages, MESSAGES) and session.missing == 0


def test_a_cut_file_is_read_up_to_its_last_whole_message_and_says_so(tmp_path):
    with pytest.raises(b.CutShort, match="40 bytes into message 19") as cut:
        b.read(golden.FOLDER / "body_cut.bin")
    assert cut.value.session.sensors == golden.SENSORS and _same(cut.value.session.messages, MESSAGES[:-1])
    whole, path = (golden.FOLDER / "body.bin").read_bytes(), tmp_path / "body.bin"
    start = len(whole) - 80 * len(MESSAGES)
    for end in range(len(whole)):
        path.write_bytes(whole[:end])
        if end >= start and (end - start) % 80 == 0:  # nothing is cut: a program that was stopped between two messages
            assert len(b.read(path).messages) == (end - start) // 80
            continue
        with pytest.raises(b.CutShort) as cut:
            b.read(path)
        if end < start:
            assert cut.value.session is None
        else:
            assert len(cut.value.session.messages) == (end - start) // 80


def test_a_damaged_file_is_refused(tmp_path):
    whole, path = (golden.FOLDER / "body.bin").read_bytes(), tmp_path / "body.bin"
    start = len(whole) - 80 * len(MESSAGES)
    for at in (0, 4, 6, 12, 20, start - 5, start + 1, start + 5 * 80 + 30):
        path.write_bytes(whole[:at] + bytes([whole[at] ^ 1]) + whole[at + 1 :])
        with pytest.raises(b.FormatError) as refused:
            b.read(path)
        assert not isinstance(refused.value, b.CutShort), at
    path.write_bytes(b"not one")
    with pytest.raises(b.FormatError, match="does not start"):
        b.read(path)
    body = whole[16:start]
    for other in (body.replace(b":", b": ", 1), body.replace(b'"number":4', b'"number":5'), b"[]", b"{", b'{"sensors":' + b"[" * 100_000, b'{"sensors":[1]}',
                  body.replace(b'"file":"breath.toml"', b'"file":7'), body.replace(b"breath.toml", b"a/breath.toml"),
                  body.replace(b'"wait_ms":100', b'"wait_ms":100.0'), body.replace(b'"wait_ms":100', b'"wait_ms":2001'),
                  body.replace(b'"wait_ms":100', b'"wait_ms":"100"'), body.replace(b'"wait_ms":100', b'"wait_ms":true'),
                  body.replace(b'"wait_ms":100', b'"wait_ms":NaN'), body.replace(b',"wait_ms":100', b""),
                  body.replace(b'"wait_ms":100', b'"wait_ms":100,"more":1'), body.replace(b'"after_break":4', b'"after_break":4.5'),
                  body.replace(b'"after_break":4', b'"after_break":9'), body.replace(b'"after_break":4', b'"after_break":true'), body.replace(b'"slowest":90', b'"slowest":301')):
        assert other != body
        path.write_bytes(struct.pack("<4sHHII", b"XSBF", 1, 0, len(other), zlib.crc32(other)) + other)
        with pytest.raises(b.FormatError, match="JSON|file"):
            b.read(path)


def test_messages_that_are_missing_are_counted(tmp_path):
    b.write(tmp_path / "body.bin", golden.SENSORS, MESSAGES[:4] + MESSAGES[7:])
    assert b.read(tmp_path / "body.bin").missing == 3
    b.write(tmp_path / "late.bin", golden.SENSORS[:1], [replace(CHANGE, sequence=40)])  # the file was begun late: none is missing
    assert b.read(tmp_path / "late.bin").missing == 0


@pytest.mark.parametrize("messages, why", [
    ([BEAT], "first message"), ([MESSAGES[1]], "does not name"), ([CHANGE, replace(BEAT, run=1)], "another run"),
    ([CHANGE, CHANGE], "order"), ([CHANGE, replace(BEAT, period_ms=0.0)], "period")])
def test_what_is_out_of_place_is_not_written(tmp_path, messages, why):
    with pytest.raises(b.FormatError, match=why):
        b.write(tmp_path / "body.bin", golden.SENSORS[:1], messages)
    assert not (tmp_path / "body.bin").exists()


def test_a_message_out_of_place_is_refused_when_read(tmp_path):
    (tmp_path / "body.bin").write_bytes(b.file_header(golden.SENSORS[:1]) + b.encode(CHANGE) + b.encode(CHANGE))
    with pytest.raises(b.FormatError, match="message 1: .*order"):
        b.read(tmp_path / "body.bin")


@pytest.mark.parametrize("sensors", [
    (), golden.SENSORS[::-1], golden.SENSORS[:1] * 2, *((replace(golden.SENSORS[0], **{k: v}),) for k, v in (
        ("file", ""), ("file", "a/b"), ("file", "a\\b"), ("file", "a\n"), ("file", "é" * 128), ("file", "\ud800"), ("sha256", "A" * 64),
        ("sha256", "a" * 63), ("settings", tb.BREATHS)))])
def test_a_header_that_breaks_a_rule_is_not_written(sensors):
    with pytest.raises(b.FormatError):
        b.file_header(sensors)


def test_a_finding_never_goes_over_another(tmp_path):
    b.write(tmp_path / "body.bin", golden.SENSORS, MESSAGES)
    with pytest.raises(FileExistsError):
        b.write(tmp_path / "body.bin", golden.SENSORS, MESSAGES[:2])
    assert len(b.read(tmp_path / "body.bin").messages) == len(MESSAGES)


# ---- Whole sessions, found, told and saved by C++ ---------------------------------------------------------------------

LAB = (tb.START_NS - 5, 1_798_300_800_000_000_000, 250_000, True)
OPENED_NS = tb.START_NS - 1_000_000


def _saved(tmp_path, channel, volts, gaps, facts, settings, sensor_file, lab=LAB, **more) -> tuple[dict, b.Session]:
    path = tmp_path / f"{channel}.bin"
    said = tb._cpp(tmp_path, channel, volts, gaps, facts, settings, save={
        "path": str(path), "sensor_file": str(sensor_file), "run": 77, "opened_ns": OPENED_NS, "lab": lab}, **more)
    return said, b.read(path)


def _assert_a_reader_finds_every_event_measured(session: b.Session) -> None:
    now = None
    for m in session.messages:
        if m.kind is b.Kind.CHANGE:
            assert now is None or m.why is not now
            now = m.why
        else:
            assert now is Why.NONE, m


@pytest.mark.parametrize("channel, facts, settings, sensor_file", [("PULSE", tb.PULSE, tb.HEART, tb.PULSE_FILE),
                                                                   ("BREATH", tb.BREATH, tb.BREATHS, tb.BREATH_FILE)])
@pytest.mark.parametrize("frames", [7, 5000])
def test_the_file_holds_what_was_found(tmp_path, channel, facts, settings, sensor_file, frames):
    body = tb._body(tb.HARD, 110.0)
    said, session = _saved(tmp_path, channel, body.volts, body.gaps, facts, settings, sensor_file, block_frames=frames)
    run = bodyref.BodyRef(body.volts[channel], 2000.0, facts, settings, body.volts["BARCODE_RAW"], body.gaps)
    assert session.sensors == (b.SensorFile(b.Sensor[channel], sensor_file.name, hashlib.sha256(sensor_file.read_bytes()).hexdigest(),
                                            settings),)
    first, *rest = session.messages
    assert (first.kind, first.why, first.time_ns, first.number) == (b.Kind.CHANGE, Why.CARD, OPENED_NS, 0)
    _assert_a_reader_finds_every_event_measured(session)
    assert [m.sequence for m in session.messages] == list(range(len(session.messages))) and session.missing == 0
    changes = [m for m in session.messages if m.kind is b.Kind.CHANGE]
    assert [m.number for m in changes] == list(range(len(changes)))
    assert [(int(m.why), m.time_ns) for m in changes[1:]] == [tuple(c) for c in said["changes"]]
    events = [m for m in rest if m.kind is not b.Kind.CHANGE]
    assert len(events) == len(run.events) > 20
    for m, e in zip(events, run.events):
        assert (int(m.kind), m.number, bool(m.flags & b.ONE_MISSED)) == (e.kind, e.number, e.one_missed)
        assert abs(tb._off_ns(m.time_ns, e.time_s)) < tb.NEAR_NS and abs(tb._off_ns(m.found_ns, e.found_s)) < 1000
        assert (m.next_ns == 0) == (e.next_s is None) and (m.next_ns == 0 or abs(tb._off_ns(m.next_ns, e.next_s)) < tb.NEAR_NS)
        assert (m.error_ms, m.period_ms) == pytest.approx((e.error_ms, e.period_ms), rel=1e-4)
    assert any(m.next_ns for m in events) and not all(m.next_ns for m in events)
    for m in session.messages:
        assert m.run == 77 and m.flags & ~b.ONE_MISSED == b.RIG_CLOCK | b.BY_ARRIVAL  # the card's file states no delay
        assert (m.lab_ns, m.lab_error_ns) == (LAB[1] + m.time_ns - LAB[0], LAB[2])


def test_a_lab_time_that_is_not_known_is_said_so(tmp_path):
    body, card = tb._body(), replace(tb.CARD, delay_ms=0.0)
    _, session = _saved(tmp_path, "PULSE", body.volts, body.gaps, tb.PULSE, tb.HEART, tb.PULSE_FILE, card=card,
                        lab=(0, 0, b.UNKNOWN_ERROR, False))
    assert len(session.messages) > 20
    assert {(m.lab_ns, m.lab_error_ns, m.flags) for m in session.messages} == {(0, b.UNKNOWN_ERROR, 0)}


def test_an_event_goes_before_the_change_that_ends_its_millisecond(tmp_path):
    """A slow least rate makes the watched stretch long enough for eight beats; a wave that is too high in it ends the
    measuring in the millisecond that told them all. It happens twice, the second time with `unsteady` said before it too."""
    n = 60_000
    t = np.arange(n) / 2000
    wave = np.exp(-((t % 0.4 - 0.15) ** 2) / (2 * 0.04**2))
    for at in (15, 30):  # beats
        wave[(t >= 0.4 * at) & (t < 0.4 * (at + 1))] *= 1.6
    volts = {"PULSE": (2 + wave).astype(np.float32), "BARCODE_RAW": tb._body(seconds=30.0).volts["BARCODE_RAW"]}
    (tmp_path / "bare.toml").write_text(re.sub(r"(?m)^(zeros_hz|poles_hz|pole_pairs_hz) =.*$", r"\1 = []",
                                               tb.PULSE_FILE.read_text()).replace("gain = 0.5", "gain = 1.0"))
    facts = bodyref.load_sensor(tmp_path / "bare.toml")
    settings = replace(tb.HEART, slowest=10.0, jump=0.3, keep_s=0)  # eight are waited for each time
    run = tb._judged("PULSE", volts, (), facts, settings)  # both languages say the same
    _, session = _saved(tmp_path, "PULSE", volts, (), facts, settings, tmp_path / "bare.toml")
    _assert_a_reader_finds_every_event_measured(session)
    whys = [m.why.name if m.kind is b.Kind.CHANGE else "event" for m in session.messages]
    order = [w for w, before in zip(whys, [None, *whys]) if w != before]  # several events in a row as one
    assert order == ["CARD", "NO_BARCODE", "STARTING", *["NONE", "event", "UNSTEADY"] * 2, "NONE", "event"]
    brief = [s for s in run.spans if s.why is Why.NONE and s.start_s == s.end_s]
    assert len(brief) == 2  # Python's judge says the same: measured for no time at all


def test_the_file_alone_says_how_its_beats_were_found(tmp_path):
    """Settings that no default holds: a second finding with what the header says gives the same beats, one with the tests' does not."""
    body, settings = tb._body(tb.HARD, 60.0), replace(tb.HEART, slowest=71.3, rise_least=0.1 + 0.2, jump=0.7, wait_ms=123.0, after_break=3)
    _, session = _saved(tmp_path, "PULSE", body.volts, body.gaps, tb.PULSE, settings, tb.PULSE_FILE)
    assert session.sensors[0].settings == settings

    def again(with_these):
        events = bodyref.find(body.volts["PULSE"], 2000.0, tb.PULSE, with_these, body.volts["BARCODE_RAW"], body.gaps)
        return [(tb.START_NS + round(e.found_s * 1e9)) // 1_000_000 for e in events]

    kept = [m.found_ns // 1_000_000 for m in session.messages if m.kind is not b.Kind.CHANGE]
    assert again(session.sensors[0].settings) == kept != again(tb.HEART)


def test_every_setting_is_written_the_same_by_both_languages(tmp_path):
    """A number of any size keeps every digit: its shortest form of 6 digits or more. C++ writes, Python reads and writes again."""
    rng = np.random.default_rng(8)
    volts = tb._body(seconds=0.05).volts
    odd = [5e-324, 1e-5, 0.00012345678, 1 / 3, 999999.5, 1e6, 123456789.0, 1e15, 1e16, 2.0**70, 1.7976931348623157e308]
    odd += (10 ** rng.uniform(-9, 9, 19)).tolist()
    for k, value in enumerate(odd):
        settings = replace(tb.HEART, rise_least=value, jump=odd[-1 - k], slowest=float(rng.uniform(1, 299)))
        path = tmp_path / f"{k}.bin"
        tb._cpp(tmp_path, "PULSE", volts, (), tb.PULSE, settings, save={
            "path": str(path), "sensor_file": str(tb.PULSE_FILE), "run": 1, "opened_ns": OPENED_NS, "lab": LAB})
        assert b.read(path).sensors[0].settings == settings, value  # and read refuses a header that is not as Python writes it


def test_a_sensors_file_that_changed_since_is_refused(tmp_path):
    body = tb._body(seconds=1.0)
    with pytest.raises(AssertionError, match="not what the finder was made with"):
        _saved(tmp_path, "PULSE", body.volts, (), replace(tb.PULSE, delay_ms=2.0), tb.HEART, tb.PULSE_FILE)
    assert not (tmp_path / "PULSE.bin").exists()
