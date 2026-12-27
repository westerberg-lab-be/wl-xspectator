#!/usr/bin/env python3
"""Writes the golden files of the message of beats and breaths, `tests/golden/body-v1/`, from `wl_xspectator.bodymsg`.

    python3 tools/make_golden_body.py            # write them
    python3 tools/make_golden_body.py --check    # say what differs from what the code makes now; exit 1 if anything

Every number is a fixture (`docs/contracts/body-message.md`): no sensor's and no animal's.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from dataclasses import asdict, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from wl_xspectator import bodymsg as b  # noqa: E402
from wl_xspectator.bodyref import Kind, Settings, Why  # noqa: E402

FOLDER = ROOT / "tests" / "golden" / "body-v1"
START_NS = 987_654_321_000_123  # the program's clock
LAB_NS = 1_798_300_800_000_000_123  # the same moment in lab time
PULSE_RUN, BREATH_RUN = 0xC0FFEE01, 0x0BADF00D
SENSORS = (b.SensorFile(b.Sensor.PULSE, "pulse \u00e9.toml", hashlib.sha256(b"a pulse clip").hexdigest(),
                        Settings((Kind.BEAT,), slowest=90, fastest=300, rise_least=0.2, jump=1.0, quiet_ms=60, barcode_quiet_ms=950,
                                 wait_ms=100, keep_s=30, after_break=4)),
           b.SensorFile(b.Sensor.BREATH, "breath.toml", hashlib.sha256(b"a breath probe").hexdigest(),
                        # numbers that need many digits, or an exponent
                        Settings((Kind.BREATH_IN, Kind.BREATH_OUT), slowest=10.123456789, fastest=90, rise_least=0.1 + 0.2, jump=1e-7,
                                 quiet_ms=200, barcode_quiet_ms=1234567 / 1024, wait_ms=200, keep_s=12.5, after_break=2)))


def _known(m: b.Message) -> b.Message:
    """The same with its lab time known."""
    return replace(m, lab_ns=LAB_NS + m.time_ns - START_NS, lab_error_ns=400_000, flags=m.flags | b.RIG_CLOCK)


def _change(sensor: b.Sensor, sequence: int, number: int, after_ms: int, why: Why) -> b.Message:
    run = PULSE_RUN if sensor is b.Sensor.PULSE else BREATH_RUN
    return b.Message(b.Kind.CHANGE, sensor, run, sequence, number, START_NS + after_ms * 1_000_000, why=why, flags=b.BY_ARRIVAL)


def _event(kind: b.Kind, sequence: int, number: int, after_ms: int, late_ms: int, period_ms: float, next_: bool) -> b.Message:
    pulse = kind is b.Kind.BEAT
    at = START_NS + after_ms * 1_000_000 + 1
    return b.Message(
        kind, b.Sensor.PULSE if pulse else b.Sensor.BREATH, PULSE_RUN if pulse else BREATH_RUN, sequence, number, at,
        at + late_ms * 1_000_000, at + round(period_ms * 1e6) if next_ else 0, error_ms=5.125 if pulse else 30.5,
        next_error_ms=7.25 if next_ else math.nan, period_ms=period_ms, flags=b.BY_ARRIVAL)


def session() -> list[b.Message]:
    """Both sensors' messages, in the order they were made: each reason at least once, the lab clock known from 8 s on."""
    P, B, K = b.Sensor.PULSE, b.Sensor.BREATH, b.Kind
    made = [
        _change(P, 0, 0, 0, Why.CARD), _change(B, 0, 0, 0, Why.CARD),
        _change(P, 1, 1, 10, Why.NO_BARCODE), _change(B, 1, 1, 10, Why.NO_BARCODE),
        _change(P, 2, 2, 1000, Why.STARTING), _change(B, 2, 2, 1000, Why.STARTING),
        _change(P, 3, 3, 6000, Why.NONE), _event(K.BEAT, 4, 0, 5850, 151, 500.0, False),
        _event(K.BEAT, 5, 1, 8350, 152, 501.25, True),
        _change(B, 3, 3, 20_000, Why.NONE), _event(K.BREATH_IN, 4, 0, 19_700, 301, 1500.0, False),
        _event(K.BREATH_OUT, 5, 0, 20_400, 302, 1510.0, True),
        replace(_event(K.BREATH_OUT, 6, 1, 21_900, 303, 1505.0, True), flags=b.BY_ARRIVAL | b.ONE_MISSED),
        _change(B, 7, 4, 22_202, Why.UNSTEADY),  # the same millisecond ended it
        _change(P, 6, 4, 30_000, Why.SENTINEL), _change(P, 7, 5, 30_500, Why.CLIPPED), _change(P, 8, 6, 31_000, Why.STARTING),
        _change(P, 9, 7, 33_000, Why.FLAT),
        _change(B, 8, 5, 34_000, Why.REWARD), _change(B, 9, 6, 41_000, Why.REWARDS_UNKNOWN),
    ]
    return [_known(m) if m.time_ns >= START_NS + 8_000_000_000 else m for m in made]


def _file(messages) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "body.bin"
        b.write(path, SENSORS, messages)
        return path.read_bytes()


def goldens() -> dict[str, bytes]:
    """Each golden file's name and bytes, as the code makes them now."""
    messages = session()
    whole = _file(messages)
    fields = [{k: None if isinstance(v, float) and math.isnan(v) else v for k, v in asdict(m).items()} for m in messages]
    return {
        "messages.bin": b"".join(map(b.encode, messages)),
        "messages.json": (json.dumps({"null": "NaN", "messages": fields}, indent=1) + "\n").encode(),
        "body.bin": whole,
        "body_cut.bin": whole[:-b.BYTES // 2],
    }


def check(folder: Path = FOLDER) -> list[str]:
    """What differs between `folder` and what the code makes now: an empty list if nothing."""
    made = goldens()
    found = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    problems = [f"{name} is missing" for name in made if name not in found]
    problems += [f"{name} is not the code's" for name in made if name in found and found[name] != made[name]]
    problems += [f"{name} is not made by this tool" for name in found if name not in made]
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
        (FOLDER / name).write_bytes(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
