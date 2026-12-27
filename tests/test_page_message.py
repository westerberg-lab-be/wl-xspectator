"""The page message (`docs/contracts/page-message.md`): the Python side, and the golden bytes.

C++ writes the same golden files from its own copy of the fixtures in `tests/cpp/page_message_test.cpp`.
"""

from __future__ import annotations

import dataclasses
import json
import math
import zlib
from pathlib import Path

import numpy as np
import pytest

import make_golden_page as golden
from wl_xspectator import bodyref, message
from wl_xspectator import pagemsg as p

FOLDER = Path(__file__).resolve().parent / "golden" / "page-v2"
TABLE = golden.example_table()
STEP = golden.example_step()

NAMES = ("table_example", "table_escapes", "table_numbers", "step_example", "step_every_why", "step_two_states",
         "step_lab_unknown", "step_nulls", "step_numbers", "step_out_and_usual", "step_head", "step_head_left",
         "step_head_turned", "step_body", "step_body_one", "step_body_alone", "step_body_reward",
         "step_body_rewards_unknown")


def _bytes(name: str) -> bytes:
    return (FOLDER / f"{name}.json").read_bytes()


def _pack(message) -> bytes:
    return p.pack_table(message) if isinstance(message, p.PageTable) else p.pack_step(message)


def _document(name: str) -> dict:
    return json.loads(_bytes(name))


def _text(document: dict) -> bytes:
    return json.dumps(document, separators=(",", ":")).encode("ascii")


def test_golden_files_are_the_codes_own():
    assert golden.check() == []


def test_the_golden_check_names_what_differs(tmp_path):
    for name in NAMES:
        (tmp_path / f"{name}.json").write_bytes(_bytes(name))
    (tmp_path / "step_nulls.json").write_bytes(_bytes("step_nulls") + b"\n")
    (tmp_path / "step_example.json").unlink()
    (tmp_path / "stray.json").write_bytes(b"{}")
    assert golden.check(tmp_path) == [
        "step_example.json is missing", "step_nulls.json is not the code's", "stray.json is not made by this tool",
    ]


def test_every_golden_file_reads_and_writes_back_the_same():
    assert sorted(path.stem for path in FOLDER.glob("*.json")) == sorted(NAMES)
    for name in NAMES:
        assert _pack(p.unpack(_bytes(name))) == _bytes(name), name


def test_the_golden_files_hold_what_their_names_say():
    every = p.unpack(_bytes("step_every_why"))
    assert sorted(row.why for row in every.signals) == list(range(12)) == sorted(p.Why)
    assert (every.head.state, every.head.why, every.head.deg, every.head.provisional) == (2, 11, None, True)
    head, left = (p.unpack(_bytes(n)).head for n in ("step_head", "step_head_left"))
    assert head == p.PageHead(0, 0, (12.3457, -4.0, 0.0), (0.8, 1.25, 2.0), (0.7, 0.25, 2.0), False, None)
    assert left == p.PageHead(0, 0, (71.5, 3.25, -8.75), (0.0001, 3.5, 4.0625), (0.0001, 0.5, 4.0625), True, "left")
    turned = p.unpack(_bytes("step_head_turned")).head
    assert turned == p.PageHead(2, 7, None, None, None, False, "right"), "a face lost after a turn says the side, no angle"
    assert p.unpack(_bytes("step_example")).head is None
    bodies = [p.unpack(_bytes(n)).body for n in ("step_example", "step_body", "step_body_one", "step_body_alone")]
    assert bodies == [
        p.PageBody(None, None), p.PageBody(p.PageRate(0, 0, 123.7113, 2.0157), p.PageRate(0, 0, 31.0, 0.0001)),
        p.PageBody(p.PageRate(0, 0, 210.0, 12.5), p.PageRate(2, 6, None, None)), p.PageBody(None, p.PageRate(2, 8, None, None)),
    ]
    two = p.unpack(_bytes("step_two_states"))
    assert [s.state for s in two.states].count(p.State.ON) == 2
    assert p.unpack(_bytes("step_lab_unknown")).lab_us == 0
    nulls = p.unpack(_bytes("step_nulls"))
    assert all(row.value is None and row.threshold is None for row in nulls.signals)
    assert any(s.against is None and s.factor is None for state in nulls.states for s in state.sources)
    assert None in p.unpack(_bytes("table_example")).cameras[0].floors
    drowsy, restless, _ = p.unpack(_bytes("step_out_and_usual")).states
    assert (drowsy.state, drowsy.out, drowsy.usual) == (0, (p.PageOut("face_r", 7),), ())
    assert restless.out == (p.PageOut("body_l", 1), p.PageOut("body_r", 9)) and restless.usual == ("today",)
    for name in NAMES:
        message = p.unpack(_bytes(name))
        if isinstance(message, p.PageStep):
            table = golden.table_numbers() if name == "step_numbers" else TABLE
            p.check_step(message, table)


def test_the_bytes_are_these():
    """Written out by hand, so that the code cannot move the format without this file saying so."""
    cameras = tuple(p.PageCamera(role, (), ()) for role in ("a", "b", "c", "d", "e"))
    cameras = (p.PageCamera("a", ("é",), (None,)),) + cameras[1:]
    table = p.PageTable(7, (p.SignalEntry("s", "level"),), cameras, "s")
    without = (
        b'{"v":2,"kind":"table","run":7,"step_ms":50,"signals":[{"name":"s","line":"level"}],"head_still":"s",'
        b'"states":["drowsy","restless","looking_away"],"cameras":[{"role":"a","keypoints":["\\u00e9"],'
        b'"floors":[null]},{"role":"b","keypoints":[],"floors":[]},{"role":"c","keypoints":[],"floors":[]},'
        b'{"role":"d","keypoints":[],"floors":[]},{"role":"e","keypoints":[],"floors":[]}]}'
    )
    ident = zlib.crc32(without)
    assert p.table_id(table) == ident
    assert p.pack_table(table) == without.replace(b'"run":7,', b'"run":7,"table_id":%d,' % ident)
    step = p.PageStep(
        7, ident, 3, 150_000, (p.PageSignal(1, 0, 5, -0.00006),),
        (p.PageState(1, 0, 100_000, (p.PageSource("left", "today", 2.4),), (p.PageOut("right", 1),), ("past", "today"),
                     90_000),
         p.PageState(2, 9, 0, (), (p.PageOut("left", 9),)), p.PageState(0, 0, 0, ())),
        body=p.PageBody(None, None),
    )
    assert p.pack_step(step) == (
        b'{"v":2,"kind":"step","run":7,"table_id":%d,"step":3,"lab_us":150000,"signals":[[1,0,5.0,-0.0001]],'
        b'"states":[{"state":1,"why":0,"since_lab_us":100000,"from":[{"source":"left","against":"today",'
        b'"factor":2.4}],"out":[{"source":"right","why":1}],"usual":["past","today"],"today_from_us":90000},'
        b'{"state":2,"why":9,"since_lab_us":0,"from":[],"out":[{"source":"left","why":9}],"usual":[],"today_from_us":null},'
        b'{"state":0,"why":0,"since_lab_us":0,"from":[],"out":[],"usual":[],"today_from_us":null}],"head":null,'
        b'"body":{"heart":null,"breath":null}}' % ident
    )
    whole = p.pack_step(step)
    turned = dataclasses.replace(step, head=p.PageHead(0, 0, (30, -2.5, 0), (1.5, 0.00002, 2), (1.25, 0.00001, 0.5), True, "right"))
    assert p.pack_step(turned) == whole.replace(b'"head":null', b'"head":{"state":0,"why":0,"deg":[30.0,-2.5,0.0],'
                                                b'"deg_error":[1.5,0.0001,2.0],"deg_noise":[1.25,0.0001,0.5],"provisional":true,"side":"right"}')
    lost = dataclasses.replace(step, head=p.PageHead(2, 10, None, None, None, False, None))
    assert p.pack_step(lost) == whole.replace(b'"head":null', b'"head":{"state":2,"why":10,"deg":null,"deg_error":null,"deg_noise":null,'
                                              b'"provisional":false,"side":null}')
    rates = dataclasses.replace(step, body=p.PageBody(p.PageRate(0, 0, 124, 2.6), p.PageRate(2, 7, None, None)))
    assert p.pack_step(rates) == whole.replace(b'"body":{"heart":null,"breath":null}', b'"body":{"heart":{"state":0,"why":0,"rate":124.0,'
                                               b'"rate_error":2.6},"breath":{"state":2,"why":7,"rate":null,"rate_error":null}}')


@pytest.mark.parametrize(("value", "text"), [
    (5, "5.0"), (0.123456789, "0.1235"), (-0.00001, "0.0"), (-0.0, "0.0"), (-0.00006, "-0.0001"),
    (0.00005, "0.0001"), (-0.00005, "0.0"), (0.0001, "0.0001"), (np.float32(0.1), "0.1"), (1234567.25, "1234567.25"),
    (-30.0, "-30.0"), (99999.99995, "100000.0"), (10_000_000_000.5, "10000000000.5"),
])
def test_numbers_are_rounded_to_four_places_and_have_a_point(value, text):
    step = _with_row(p.PageSignal(1, 0, value, None))
    assert f'"signals":[[1,0,{text},null]]'.encode() in p.pack_step(step)


def _with_row(row: p.PageSignal) -> p.PageStep:
    return dataclasses.replace(STEP, signals=(row,))


def test_lab_time_survives_a_browser():
    for lab_us in (1_798_070_400_000_000, 4_102_444_800_000_000, 2**53 - 1):  # 2026, 2100, the limit
        step = dataclasses.replace(STEP, lab_us=lab_us)
        read = json.loads(p.pack_step(step), parse_int=float)  # as JavaScript reads a number
        assert int(read["lab_us"]) == lab_us
        assert int(float(p.unpack(p.pack_step(step)).lab_us)) == lab_us
    for change in (dict(lab_us=2**53 + 1), dict(lab_us=-1), dict(step=2**53),
                   dict(lab_us=1.5),
                   dict(lab_us=1_798_070_400_000_000_000)):  # nanoseconds would lose digits
        with pytest.raises(p.PageFormatError, match=next(iter(change))):
            p.pack_step(dataclasses.replace(STEP, **change))


@pytest.mark.parametrize(("state", "why"), [(0, 1), (1, 8), (2, 0)])
def test_state_2_if_and_only_if_a_why(state, why):
    with pytest.raises(p.PageFormatError, match="signal 0: state"):
        p.pack_step(_with_row(p.PageSignal(state, why, None, None)))
    wrong = p.PageState(state, why, 0, ())
    with pytest.raises(p.PageFormatError, match="drowsy: state"):
        p.pack_step(dataclasses.replace(STEP, states=(wrong,) + STEP.states[1:]))
    # and as read
    document = _document("step_example")
    document["signals"][0][:2] = [state, why]
    with pytest.raises(p.PageFormatError, match="signal 0: state"):
        p.unpack(_text(document))
    document = _document("step_example")
    document["states"][1].update(state=state, why=why, since_lab_us=0, **{"from": []})
    with pytest.raises(p.PageFormatError, match="restless: state"):
        p.unpack(_text(document))


@pytest.mark.parametrize("row", [p.PageSignal(3, 0, None, None), p.PageSignal(2, 12, None, None),
                                 p.PageSignal(2, -1, None, None), p.PageSignal(True, 0, None, None)])
def test_a_state_or_a_why_out_of_range_is_refused(row):
    with pytest.raises(p.PageFormatError, match="signal 0"):
        p.pack_step(_with_row(row))


@pytest.mark.parametrize(("state", "match"), [
    (p.PageState(0, 0, 5, ()), "since_lab_us"),
    (p.PageState(0, 0, 0, (p.PageSource("x", None, None),)), "from"),
    (p.PageState(2, 1, 0, (p.PageSource("x", None, None),)), "from"),
    (p.PageState(1, 0, 0, (p.PageSource("x", "yesterday", None),)), "against"),
    (p.PageState(1, 0, 0, (p.PageSource("", None, None),)), "source"),
    (p.PageState(1, 0, 0, (p.PageSource("x" * 17, None, None),)), "source"),
    (p.PageState(1, 0, 0, (p.PageSource("x", None, None),) * 17), "from"),
    (p.PageState(0, 0, 0, (), tuple(p.PageOut(f"x{i}", 1) for i in range(17))), "out"),
    (p.PageState(0, 0, 0, (), (p.PageOut("", 1),)), "a source"),
    (p.PageState(0, 0, 0, (), (p.PageOut("x", 0),)), "why"),
    (p.PageState(0, 0, 0, (), (p.PageOut("x", 12),)), "why"),
    (p.PageState(0, 0, 0, (), (p.PageOut("x", 1), p.PageOut("x", 2))), "twice"),
    (p.PageState(1, 0, 0, (p.PageSource("x", "today", 2),), (p.PageOut("x", 1),)), "twice"),
    (p.PageState(0, 0, 0, (), (), ("today", "past")), "usual"),
    (p.PageState(0, 0, 0, (), (), ("past", "past")), "usual"),
    (p.PageState(0, 0, 0, (), (), ("sessions",)), "usual"),
    (p.PageState(2, 9, 0, (), (), ("past",)), "usual"),
    (p.PageState(0, 0, 0, (), (), ("past",), 5), "today_from_us"),
    (p.PageState(0, 0, 0, (), (), (), 5), "today_from_us"),
    (p.PageState(0, 0, 0, (), (), ("today",), 0), "today_from_us"),
    (p.PageState(0, 0, 0, (), (), ("today",), 2**53), "today_from_us"),
    (p.PageState(0, 0, 0, (), (), ("today",), 1.5), "today_from_us"),
])
def test_a_state_that_breaks_a_rule_is_refused(state, match):
    with pytest.raises(p.PageFormatError, match=match):
        p.pack_step(dataclasses.replace(STEP, states=(state,) + STEP.states[1:]))


HEAD = p.PageHead(0, 0, (1.0, 2.0, 3.0), (0.5, 0.5, 0.5), (0.25, 0.25, 0.25), False, None)
LOST = p.PageHead(2, 5, None, None, None, False, None)


@pytest.mark.parametrize(("head", "change", "match"), [
    (HEAD, dict(state=1), "0 or 2"), (HEAD, dict(state=3), "state"), (HEAD, dict(state=2), "state 2 with why 0"),
    (HEAD, dict(why=5), "state 0 with why 5"), (LOST, dict(why=0), "state 2 with why 0"), (LOST, dict(why=12), "why"),
    (HEAD, dict(deg=None), "deg"), (HEAD, dict(deg_error=None), "deg_error"), (HEAD, dict(deg_noise=None), "deg_noise"),
    (HEAD, dict(deg_noise=(0.25, 0.51, 0.25)), "more than"), (HEAD, dict(deg_noise=(0.0, 0.25, 0.25)), "above 0"),
    (HEAD, dict(deg=(1.0, 2.0)), "deg"), (HEAD, dict(deg=(1.0, None, 2.0)), "deg"),
    (HEAD, dict(deg=(1.0, math.nan, 2.0)), "deg"), (HEAD, dict(deg_error=(1.0, math.nan, 2.0)), "deg_error"),
    (HEAD, dict(deg_error=(1.0, 0.0, 2.0)), "above 0"), (HEAD, dict(deg_error=(1.0, 1.0, -2.0)), "above 0"),
    (HEAD, dict(side="up"), "side"), (HEAD, dict(side=True), "side"), (HEAD, dict(provisional=1), "provisional"),
    (LOST, dict(deg=(0.0, 0.0, 0.0)), "deg"), (LOST, dict(deg_error=(1.0, 1.0, 1.0)), "deg_error"),
    (LOST, dict(deg_noise=(1.0, 1.0, 1.0)), "deg_noise"),
    (LOST, dict(side="up"), "side"),
])
def test_a_head_that_breaks_a_rule_is_refused(head, change, match):
    p.pack_step(dataclasses.replace(STEP, head=head))
    with pytest.raises(p.PageFormatError, match=match):
        p.pack_step(dataclasses.replace(STEP, head=dataclasses.replace(head, **change)))


RATE, NO_RATE = p.PageRate(0, 0, 124.0, 2.6), p.PageRate(2, 6, None, None)


@pytest.mark.parametrize("sensor", ["heart", "breath"])
@pytest.mark.parametrize(("rate", "change", "match"), [
    (RATE, dict(state=1), "0 or 2"), (RATE, dict(state=3), "state"), (RATE, dict(state=2), "state 2 with why 0"),
    (RATE, dict(why=6), "state 0 with why 6"), (NO_RATE, dict(why=0), "state 2 with why 0"), (NO_RATE, dict(why=11), "why"),
    (RATE, dict(rate=None), "rate"), (RATE, dict(rate_error=None), "rate_error"), (RATE, dict(rate=0.0), "above 0"),
    (RATE, dict(rate=0.00004), "above 0"), (RATE, dict(rate=-1.0), "above 0"), (RATE, dict(rate=math.nan), "rate"),
    (RATE, dict(rate=1e11), "rate"), (RATE, dict(rate="124"), "rate"), (RATE, dict(rate_error=0.0), "above 0"),
    (RATE, dict(rate_error=-1.0), "above 0"), (RATE, dict(rate_error=math.nan), "rate_error"),
    (RATE, dict(rate_error=math.inf), "rate_error"), (NO_RATE, dict(rate=0.0), "none when not measured"),
    (NO_RATE, dict(rate_error=1.0), "none when not measured"),
])
def test_a_rate_that_breaks_a_rule_is_refused_by_its_sensor(sensor, rate, change, match):
    def packed(one):
        return p.pack_step(dataclasses.replace(STEP, body=p.PageBody(**{sensor: one})))

    packed(rate)
    with pytest.raises(p.PageFormatError, match=f"{sensor}: .*{match}"):
        packed(dataclasses.replace(rate, **change))


def test_a_step_whose_body_was_forgotten_is_refused():
    """As one without its states: "no sensor on this rig" is said by both being null, never by nobody having asked."""
    forgotten = p.PageStep(STEP.run, STEP.table_id, STEP.step, STEP.lab_us, STEP.signals, STEP.states, STEP.head)
    with pytest.raises(p.PageFormatError, match="body: not given"):
        p.pack_step(forgotten)
    said = dataclasses.replace(forgotten, body=p.PageBody(None, None))
    assert json.loads(p.pack_step(said))["body"] == {"heart": None, "breath": None}


def test_the_bodys_whys_are_the_body_messages_and_no_data():
    assert {w.name: int(w) for w in p.BodyWhy} == {**{w.name: int(w) for w in bodyref.Why}, "NO_DATA": 8}
    for why in range(1, 11):
        step = dataclasses.replace(STEP, body=p.PageBody(None, p.PageRate(2, why, None, None)))
        assert p.unpack(p.pack_step(step)).body == step.body


@pytest.mark.parametrize("why", [9, 10])
def test_the_reasons_of_a_reward_are_the_breaths_alone(why):
    lost = p.PageRate(2, why, None, None)
    with pytest.raises(p.PageFormatError, match=f"heart: why {why}"):
        p.pack_step(dataclasses.replace(STEP, body=p.PageBody(lost, None)))
    with pytest.raises(p.PageFormatError, match=f"heart: why {why}"):
        p.unpack(_changed("step_body_one", lambda d: d["body"].update(heart=d["body"]["breath"] | {"why": why})))


@pytest.mark.parametrize(("why", "name"), [(10, "BLOCKED"), (11, "TOO_ROUGH")])
def test_blocked_and_too_rough_are_whys_everywhere(why, name):
    assert p.Why[name] == why == message.Why[name]
    state = p.PageState(2, why, 0, (), (p.PageOut("face_l", why),))
    step = dataclasses.replace(STEP, signals=(p.PageSignal(2, why, None, 0.6),), states=(state,) * 3,
                               head=dataclasses.replace(LOST, why=why))
    assert p.unpack(p.pack_step(step)) == step


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, 1e11, -1e300])
def test_nan_is_refused_never_written(bad):
    for row in (p.PageSignal(1, 0, bad, 0.5), p.PageSignal(1, 0, 0.5, bad)):
        with pytest.raises(p.PageFormatError, match="signal 0"):
            p.pack_step(_with_row(row))
    source = p.PageState(1, 0, 0, (p.PageSource("x", "today", bad),))
    with pytest.raises(p.PageFormatError, match="factor"):
        p.pack_step(dataclasses.replace(STEP, states=(source,) + STEP.states[1:]))
    camera = p.PageCamera("face_l", ("eye",), (bad,))
    with pytest.raises(p.PageFormatError, match="floor"):
        p.pack_table(dataclasses.replace(TABLE, cameras=(camera,) + TABLE.cameras[1:]))
    text = _bytes("step_example").replace(b"0.9", json.dumps(bad).encode(), 1)
    assert text != _bytes("step_example")
    with pytest.raises(p.PageFormatError):
        p.unpack(text)


def _without(name: str, key: str) -> bytes:
    document = _document(name)
    del document[key]
    return _text(document)


def _changed(name: str, change) -> bytes:
    document = _document(name)
    change(document)
    return _text(document)


@pytest.mark.parametrize(("data", "match"), [
    (lambda: _without("step_example", "lab_us"), "missing key 'lab_us'"),
    (lambda: _without("table_example", "cameras"), "missing key 'cameras'"),
    (lambda: _changed("step_example", lambda d: d.update(extra=1)), "extra key 'extra'"),
    (lambda: _changed("step_example", lambda d: d["states"][0].pop("from")), "missing key 'from'"),
    (lambda: _changed("step_example", lambda d: d["states"][2].pop("out")), "missing key 'out'"),
    (lambda: _changed("step_example", lambda d: d["states"][2].pop("usual")), "missing key 'usual'"),
    (lambda: _changed("step_example", lambda d: d["states"][0].update(usual=[["past"]])), "usual"),
    (lambda: _changed("step_example", lambda d: d["states"][0].update(out=[1])), "out"),
    (lambda: _changed("step_example", lambda d: d["signals"][0].__setitem__(2, 10**400)), "signal 0: value"),
    (lambda: _changed("table_example", lambda d: d["cameras"][0]["floors"].__setitem__(0, -10**400)), "a floor"),
    (lambda: _changed("table_example", lambda d: d["cameras"][0].update(model="x")), "extra key 'model'"),
    (lambda: _changed("step_example", lambda d: d.update(v=1)), "version 1, not 2"),
    (lambda: _changed("step_example", lambda d: d.update(v=True)), "version True"),
    (lambda: _changed("step_example", lambda d: d.update(kind="steps")), "kind 'steps'"),
    (lambda: _changed("step_example", lambda d: d["signals"][0].pop()), "signal 0 has 3 entries, not 4"),
    (lambda: _changed("step_example", lambda d: d["states"].pop()), "states: 2, not 3"),
    (lambda: _changed("table_example", lambda d: d["cameras"].pop()), "cameras: 4, not 5"),
    (lambda: _changed("table_example", lambda d: d["cameras"][0]["floors"].pop()), "floors"),
    (lambda: _changed("table_example", lambda d: d["states"].reverse()), "states"),
    (lambda: _changed("table_example", lambda d: d.update(step_ms=100)), "step_ms"),
    (lambda: _changed("table_example", lambda d: d.update(table_id=1)), "table_id"),
    (lambda: _changed("table_example", lambda d: d["signals"][0].update(line="dB")), "line"),
    (lambda: _without("table_example", "head_still"), "missing key 'head_still'"),
    (lambda: _changed("table_example", lambda d: d.update(head_still="still")), "head_still is 'still'"),
    (lambda: _changed("table_example", lambda d: d.update(head_still=["head_still"])), "head_still is"),
    (lambda: _changed("table_example", lambda d: d.update(head_still="")), "head_still is ''"),
    (lambda: _changed("step_example", lambda d: d.update(table_id=0)), "table_id"),
    (lambda: _bytes("step_example").replace(b",", b", ", 1), "canonical"),
    (lambda: _bytes("step_example").replace(b'"v":2,"kind":"step"', b'"kind":"step","v":2'), "canonical"),
    (lambda: _changed("step_example", lambda d: d["signals"][0].__setitem__(2, 0.12345)), "canonical"),
    (lambda: _changed("step_example", lambda d: d["signals"][0].__setitem__(2, 1)), "canonical"),
    (lambda: _without("step_example", "head"), "missing key 'head'"),
    (lambda: _changed("step_head", lambda d: d["head"].pop("side")), "the head: missing key 'side'"),
    (lambda: _changed("step_head", lambda d: d["head"].update(mm=[0, 0, 0])), "the head: extra key 'mm'"),
    (lambda: _changed("step_head", lambda d: d["head"]["deg"].pop()), "deg: 2, not 3"),
    (lambda: _changed("step_head", lambda d: d["head"].update(deg_error=1.0)), "deg_error is not a list"),
    (lambda: _changed("step_head", lambda d: d["head"].update(provisional=0)), "provisional"),
    (lambda: _changed("step_head", lambda d: d["head"]["deg_error"].__setitem__(0, 0.0)), "above 0"),
    (lambda: _changed("step_head", lambda d: d.update(head=[])), "the head is not an object"),
    (lambda: _changed("step_head", lambda d: d.update(head=False)), "the head is not an object"),
    (lambda: _without("step_example", "body"), "missing key 'body'"),
    (lambda: _changed("step_example", lambda d: d.update(body=None)), "the body is not an object"),
    (lambda: _changed("step_example", lambda d: d["body"].pop("breath")), "the body: missing key 'breath'"),
    (lambda: _changed("step_body", lambda d: d["body"].update(force=None)), "the body: extra key 'force'"),
    (lambda: _changed("step_body", lambda d: d["body"].update(heart=[])), "heart is not an object"),
    (lambda: _changed("step_body", lambda d: d["body"].update(heart=False)), "heart is not an object"),
    (lambda: _changed("step_body", lambda d: d["body"]["breath"].pop("rate_error")), "breath: missing key 'rate_error'"),
    (lambda: _changed("step_body", lambda d: d["body"]["heart"].update(beats=1)), "heart: extra key 'beats'"),
    (lambda: _changed("step_body", lambda d: d["body"]["heart"].update(rate_error=0.0)), "above 0"),
    (lambda: _changed("step_body", lambda d: d["body"]["heart"].update(rate=124)), "canonical"),
    (lambda: b"[1]", "not an object"),
    (lambda: b"{", "not JSON"),
    (lambda: b"\xff", "not JSON"),
])
def test_a_wrong_message_is_refused_by_name(data, match):
    with pytest.raises(p.PageFormatError, match=match):
        p.unpack(data())


@pytest.mark.parametrize(("change", "match"), [
    (dict(signals=tuple(p.SignalEntry(f"s{i}", "none") for i in range(65))), "signals: 65"),
    (dict(signals=(p.SignalEntry("s", "none"),) * 2), "twice"),
    (dict(signals=(p.SignalEntry("é" * 9, "none"),)), "18 bytes"),
    (dict(signals=(p.SignalEntry("a\tb", "none"),)), "control"),
    (dict(signals=(p.SignalEntry("\ud800", "none"),)), "UTF-8"),
    (dict(cameras=(p.PageCamera("a", (), ()),) * 5), "one role"),
    (dict(cameras=(p.PageCamera("a", tuple(f"k{i}" for i in range(37)), (None,) * 37),) + TABLE.cameras[1:]),
     "keypoints: 37"),
    (dict(run=2**32), "run"),
    (dict(head_still="another"), "head_still is 'another'"),
])
def test_a_table_past_a_limit_is_refused(change, match):
    with pytest.raises(p.PageFormatError, match=match):
        p.pack_table(dataclasses.replace(TABLE, **change))


def test_a_table_may_have_no_still_signal():
    table = dataclasses.replace(TABLE, head_still=None)
    assert b'"head_still":null,"states"' in p.pack_table(table) and p.unpack(p.pack_table(table)).head_still is None
    assert p.table_id(table) != p.table_id(TABLE) and TABLE.head_still == "head_still"


def test_a_step_is_read_only_by_its_own_table():
    p.check_step(STEP, TABLE)
    with pytest.raises(p.PageFormatError, match="table"):
        p.check_step(dataclasses.replace(STEP, table_id=STEP.table_id ^ 1), TABLE)
    with pytest.raises(p.PageFormatError, match="rows"):
        p.check_step(dataclasses.replace(STEP, signals=STEP.signals[:-1]), TABLE)
    assert issubclass(p.PageFormatError, ValueError)


def test_a_table_id_is_never_0(monkeypatch):
    monkeypatch.setattr(p.zlib, "crc32", lambda _: 0)
    assert p.table_id(TABLE) == 1
