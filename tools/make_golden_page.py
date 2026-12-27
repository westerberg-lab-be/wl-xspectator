#!/usr/bin/env python3
"""Writes the page message's golden files, `tests/golden/page-v2/`, from `wl_xspectator.pagemsg`.

    python3 tools/make_golden_page.py            # write them
    python3 tools/make_golden_page.py --check    # say what differs from what the code makes now; exit 1 if anything

Every name and number below is a **fixture**. `tests/cpp/page_message_test.cpp` builds the same messages from its own
copy of them, so a change here is made there too.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from wl_xspectator import pagemsg as p  # noqa: E402

FOLDER = ROOT / "tests" / "golden" / "page-v2"
RUN = 0x5EED0001
LAB_US = 1_766_102_400_000_000  # a lab-clock-like number; nothing is measured here
STEP = LAB_US // (p.STEP_MS * 1000)

SIGNALS = (
    ("hand_up_l", "confidence"), ("hand_up_r", "confidence"), ("hand_at_lever", "confidence"),
    ("mouth_open", "confidence"), ("licking", "confidence"), ("face_to_screen", "confidence"),
    ("present", "confidence"), ("moving", "confidence"), ("voice", "level"), ("either", "none"),
    ("facing", "confidence"), ("head_still", "confidence"),
)


def example_table() -> p.PageTable:
    cameras = (
        p.PageCamera("face_l", ("eye_l", "eye_r", "nose"), (0.6, 0.6, None)),
        p.PageCamera("face_r", ("eye_l", "mouth_top"), (0.9, 0.123456789)),
        p.PageCamera("body_l", ("hand_l",), (None,)),
        p.PageCamera("body_r", (), ()),
        p.PageCamera("face_f", (), ()),
    )
    return p.PageTable(RUN, tuple(p.SignalEntry(*s) for s in SIGNALS), cameras, "head_still")


def escapes_table() -> p.PageTable:
    """Names that JSON must escape: a quote, a backslash, a slash (which it must not), two- three- and four-byte
    UTF-8."""
    cameras = (
        p.PageCamera('face "l"', ("back\\slash", "a/b", "café", "→ arrow", "smile \U0001F600"), (None,) * 5),
        p.PageCamera("côté", ("手",), (0.5,)),
        p.PageCamera("body_l", (), ()),
        p.PageCamera("body_r", (), ()),
        p.PageCamera("face_f", (), ()),
    )
    return p.PageTable(2**32 - 1, (p.SignalEntry("signäl", "level"),), cameras, "signäl")


def table_numbers() -> p.PageTable:
    """As many signals as a table holds, for `step_numbers`."""
    cameras = tuple(p.PageCamera(role, (), ()) for role in ("face_l", "face_r", "body_l", "body_r", "face_f"))
    return p.PageTable(RUN, tuple(p.SignalEntry(f"signal_{i:02d}", "none") for i in range(p.MAX_SIGNALS)), cameras)


def _off() -> p.PageState:
    return p.PageState(p.State.OFF, p.Why.NONE, 0, ())


def _looking_away() -> p.PageState:
    return p.PageState(p.State.NOT_MEASURED, p.Why.NOT_CALIBRATED, 0, ())


def _step(table: p.PageTable, signals, states, lab_us: int = LAB_US, head: p.PageHead | None = None,
          body: p.PageBody = p.PageBody()) -> p.PageStep:
    return p.PageStep(table.run, p.table_id(table), STEP, lab_us, tuple(signals), tuple(states), head, body)


def _rows() -> list[p.PageSignal]:
    rows = []
    for i in range(len(SIGNALS)):
        state = p.State.ON if i % 3 == 0 else p.State.OFF
        rows.append(p.PageSignal(state, p.Why.NONE, (i + 1) / 11, 0.6))
    rows[8] = p.PageSignal(p.State.ON, p.Why.NONE, -23.456789, -30)
    return rows


def example_step() -> p.PageStep:
    rows = _rows()
    rows[0] = p.PageSignal(p.State.ON, p.Why.NONE, 0.9, 0.6)
    return _step(example_table(), rows, (_off(), _off(), _looking_away()))


def _every_why() -> p.PageStep:
    rows = [p.PageSignal(p.State.ON if why == p.Why.NONE else p.State.NOT_MEASURED, why, None, 0.6) for why in p.Why]
    states = (
        p.PageState(p.State.NOT_MEASURED, p.Why.NO_DATA, LAB_US - 3_000_000, ()),
        p.PageState(p.State.NOT_MEASURED, p.Why.LEARNING, 0, (),
                    (p.PageOut("body_l", p.Why.LEARNING), p.PageOut("shaking", p.Why.SOUND_INPUT))),
        _looking_away(),
    )
    head = p.PageHead(p.State.NOT_MEASURED, p.Why.TOO_ROUGH, None, None, None, True, None)
    return _step(example_table(), rows, states, head=head)


def _two_states() -> p.PageStep:
    drowsy = p.PageState(p.State.ON, p.Why.NONE, LAB_US - 61_000_000,
                         (p.PageSource("face_l", None, None), p.PageSource("face_r", None, None)))
    restless = p.PageState(p.State.ON, p.Why.NONE, LAB_US - 2_000_000, (
        p.PageSource("body_l", "sessions", 2.4), p.PageSource("shaking", "today", 10 / 3),
    ), (), ("past", "today"), LAB_US - 3_600_000_000)
    return _step(example_table(), _rows(), (drowsy, restless, _looking_away()))


def _lab_unknown() -> p.PageStep:
    restless = p.PageState(p.State.ON, p.Why.NONE, 0, (p.PageSource("body_l", "today", 5),))
    return _step(example_table(), _rows(), (_off(), restless, _looking_away()), lab_us=0)


def _out_and_usual() -> p.PageStep:
    """Judged without some of its sources: a face camera whose points are unsure; a body camera lost and one whose
    usual is not known yet, the shaking judged by today alone."""
    drowsy = p.PageState(p.State.OFF, p.Why.NONE, 0, (), (p.PageOut("face_r", p.Why.LIKELIHOOD),))
    restless = p.PageState(p.State.ON, p.Why.NONE, LAB_US - 2_000_000, (p.PageSource("shaking", "today", 1.9),),
                           (p.PageOut("body_l", p.Why.CAMERA), p.PageOut("body_r", p.Why.LEARNING)), ("today",))
    return _step(example_table(), _rows(), (drowsy, restless, _looking_away()))


def _head() -> p.PageStep:
    """A head measured, its shape not provisional, a whole number and a negative among its angles."""
    head = p.PageHead(p.State.OFF, p.Why.NONE, (12.345678, -4, 0.00004), (0.8, 1.25, 2), (0.7, 0.25, 1.99999), False, None)
    return _step(example_table(), _rows(), (_off(), _off(), _looking_away()), head=head)


def _head_left() -> p.PageStep:
    """A provisional shape, a head turned to its left, and an error too small for four decimals: never written 0.0."""
    head = p.PageHead(p.State.OFF, p.Why.NONE, (71.5, 3.25, -8.75), (0.00002, 3.5, 4.0625), (0.00001, 0.5, 4.0625), True, "left")
    return _step(example_table(), _rows(), (_off(), _off(), _looking_away()), head=head)


def _head_turned() -> p.PageStep:
    """A head whose face was lost after it turned to its right: no angle, but the side."""
    head = p.PageHead(p.State.NOT_MEASURED, p.Why.LIKELIHOOD, None, None, None, False, "right")
    return _step(example_table(), _rows(), (_off(), _off(), _looking_away()), head=head)


def _with_body(heart: p.PageRate | None, breath: p.PageRate | None) -> p.PageStep:
    return _step(example_table(), _rows(), (_off(), _off(), _looking_away()), body=p.PageBody(heart, breath))


def _body() -> p.PageStep:
    """Both measured, the breath's error too small for four decimals: never written 0.0."""
    return _with_body(p.PageRate(p.State.OFF, p.BodyWhy.NONE, 123.711340206, 2.01571),
                      p.PageRate(p.State.OFF, p.BodyWhy.NONE, 31, 0.00002))


def _body_one() -> p.PageStep:
    """The heart measured, the breath not: unsteady."""
    return _with_body(p.PageRate(p.State.OFF, p.BodyWhy.NONE, 210, 12.5),
                      p.PageRate(p.State.NOT_MEASURED, p.BodyWhy.UNSTEADY, None, None))


def _body_alone() -> p.PageStep:
    """No pulse clip on this rig; of the breath no data."""
    return _with_body(None, p.PageRate(p.State.NOT_MEASURED, p.BodyWhy.NO_DATA, None, None))


def _body_reward() -> p.PageStep:
    """The heart measured, the breath not: juice was given."""
    return _with_body(p.PageRate(p.State.OFF, p.BodyWhy.NONE, 124, 2.5),
                      p.PageRate(p.State.NOT_MEASURED, p.BodyWhy.REWARD, None, None))


def _body_rewards_unknown() -> p.PageStep:
    """No pulse clip on this rig; of the breath, the times of rewards are not heard."""
    return _with_body(None, p.PageRate(p.State.NOT_MEASURED, p.BodyWhy.REWARDS_UNKNOWN, None, None))


def _nulls() -> p.PageStep:
    rows = [p.PageSignal(p.State.OFF, p.Why.NONE, None, None) for _ in SIGNALS]
    drowsy = p.PageState(p.State.ON, p.Why.NONE, 0, (p.PageSource('the "left" é', None, None),))
    return _step(example_table(), rows, (drowsy, _off(), _looking_away()))


def numbers() -> list[float]:
    """128 doubles over many magnitudes (splitmix64, so that C++ makes the same ones), and after them the cases of
    rounding: halves, a signed zero and a float's own value. -0.00005 is 0.0 by the rule, and -0.0001 where a
    compiler fuses the multiply and the add."""
    scales = (0.001, 1.0, 100.0, 100000.0, 10000000000.0)
    out, seed = [], 0
    for i in range(128):
        seed = (seed + 0x9E3779B97F4A7C15) % 2**64
        z = seed
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) % 2**64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) % 2**64
        z ^= z >> 31
        value = (z >> 11) / 2**53 * scales[i % 5]
        out.append(-value if i % 2 else value)
    special = [0.00005, -0.00005, -0.00006, -0.00001, -0.0, 0.0001, 5.0, 99999.99995,
               10000000000.5, -99999999999.0, 0.10000000149011612]
    out[: len(special)] = special
    return out


def _numbers_step() -> p.PageStep:
    values = numbers()
    rows = [p.PageSignal(p.State.OFF, p.Why.NONE, values[2 * i], values[2 * i + 1]) for i in range(p.MAX_SIGNALS)]
    return _step(table_numbers(), rows, (_off(), _off(), _looking_away()))


def goldens() -> dict[str, bytes]:
    """Every golden file's name and bytes, as the code makes them now."""
    tables = {"table_example": example_table(), "table_escapes": escapes_table(), "table_numbers": table_numbers()}
    steps = {
        "step_example": example_step(), "step_every_why": _every_why(), "step_two_states": _two_states(),
        "step_lab_unknown": _lab_unknown(), "step_nulls": _nulls(), "step_numbers": _numbers_step(),
        "step_out_and_usual": _out_and_usual(), "step_head": _head(), "step_head_left": _head_left(),
        "step_head_turned": _head_turned(), "step_body": _body(), "step_body_one": _body_one(),
        "step_body_alone": _body_alone(), "step_body_reward": _body_reward(),
        "step_body_rewards_unknown": _body_rewards_unknown(),
    }
    return {**{k: p.pack_table(v) for k, v in tables.items()}, **{k: p.pack_step(v) for k, v in steps.items()}}


def check(folder: Path = FOLDER) -> list[str]:
    """What differs between `folder` and what the code makes now: an empty list if nothing."""
    made = goldens()
    found = {path.stem: path.read_bytes() for path in folder.glob("*.json")}
    problems = [f"{name}.json is missing" for name in made if name not in found]
    problems += [f"{name}.json is not the code's" for name in made if name in found and found[name] != made[name]]
    problems += [f"{name}.json is not made by this tool" for name in found if name not in made]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    args = parser.parse_args(argv)
    if args.check:
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, data in goldens().items():
        (FOLDER / f"{name}.json").write_bytes(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
