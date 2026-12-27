"""The rates of the page message's body (`docs/contracts/page-message.md`, "The rates"): C++'s `Rates` against the reference
(`wl_xspectator.ratesref`), and what they say of simulated sessions against the truth. The rules by hand, in C++:
`tests/cpp/rates_test.cpp`."""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

import signals_replay as rp
from test_body import BREATHS, CARD, HEART, REACH_S, SECONDS, _cpp, drawn
from wl_xspectator import bodyref, simbody
from wl_xspectator import pagemsg as p
from wl_xspectator.bodyref import Event, Kind, Why
from wl_xspectator.ratesref import Rates

LOST = p.PageRate(2, Why.STARTING, None, None)


def _event(found_ms: float, period_ms: float, error_ms: float = 5.0, kind: Kind = Kind.BEAT) -> Event:
    return Event(kind, 0, found_ms / 1000 - 0.15, error_ms, found_ms / 1000, period_ms, None, None, False)


def _measured() -> Rates:
    rates = Rates()
    rates.change(Why.NONE, 0.1)
    rates.event(_event(100.5, 500))
    return rates


# ---- The rules --------------------------------------------------------------------------------------------------------


def test_a_rate_is_the_newest_events_with_its_error():
    rates = Rates()
    assert rates.now() == p.PageRate(2, Why.CARD, None, None), "nothing has come"
    rates.change(Why.NONE, 0.1)
    assert rates.now() == LOST, "no event with that why yet"
    rates.event(_event(100.5, 500, 5))
    assert rates.now() == p.PageRate(0, 0, 120.0, pytest.approx(120 * math.sqrt(2) * 5 / 500))
    rates.event(_event(600, 400))
    assert rates.now().rate == 150


@pytest.mark.parametrize("why", [w for w in Why if w])
def test_every_reason_takes_the_rate_away_until_a_new_event(why):
    rates = _measured()
    rates.change(why, 0.7)
    rates.event(_event(800, 500))
    assert rates.now() == p.PageRate(2, why, None, None)
    rates.change(Why.NONE, 0.9)
    rates.event(_event(600, 500))  # of the same block, found before the break
    assert rates.now() == LOST
    rates.event(_event(900.5, 400))
    assert rates.now().rate == 150


def test_a_breath_out_gives_none_and_an_event_that_also_ended_it_neither():
    rates = Rates()
    rates.change(Why.NONE, 0.1)
    rates.event(_event(100.5, 1000, kind=Kind.BREATH_OUT))
    assert rates.now() == LOST
    rates.event(_event(50, 2000, kind=Kind.BREATH_IN))  # found later, by a clock set back
    assert rates.now().rate == 30
    rates.change(Why.NONE, 3.0)
    rates.change(Why.UNSTEADY, 3.0)
    rates.event(_event(3000.5, 2000, kind=Kind.BREATH_IN))
    assert rates.now() == p.PageRate(2, Why.UNSTEADY, None, None)


# ---- C++ writes the same bytes ------------------------------------------------------------------------------------------


def _bytes_of_both(folder: Path, told: list) -> list[tuple[bytes, bytes]]:
    """After each change [why, time_ns] and each event [kind, found_ns, period_ms, error_ms]: the step C++ writes, and Python's."""
    (folder / "told.json").write_text(json.dumps(told))
    done = subprocess.run([rp.REPLAY, "--rates", folder / "told.json", "--out", folder / "steps"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    rates, steps = Rates(), []
    off = (p.PageState(0, 0, 0, ()),) * 3
    for one in told:
        if len(one) == 2:
            rates.change(Why(one[0]), one[1] / 1e9)
        else:
            rates.event(_event(one[1] / 1e6, *one[2:], Kind(one[0])))
        steps.append(p.pack_step(p.PageStep(0, 1, 0, 0, (), off, None, p.PageBody(rates.now(), None))))
    lines = (folder / "steps").read_bytes().split(b"\n")[:-1]
    assert len(lines) == len(steps)
    return list(zip(lines, steps))


def test_both_languages_write_2000_random_rates_the_same(tmp_path):
    rng = np.random.default_rng(27)
    periods = np.exp(rng.uniform(math.log(60), math.log(60_000), 2000)).astype(np.float32)
    errors = np.exp(rng.uniform(math.log(1e-6), math.log(1e3), 2000)).astype(np.float32)
    told = [[0, 0], *([1, i, float(period), float(error)] for i, (period, error) in enumerate(zip(periods, errors)))]
    both = _bytes_of_both(tmp_path, told)
    assert all(cpp == python for cpp, python in both)
    seen = {cpp for cpp, _ in both}
    assert len(seen) > 1900 and any(b'"rate_error":0.0001}' in one for one in seen)


def test_both_languages_say_the_same_of_any_order(tmp_path):
    rng = np.random.default_rng(28)
    told, now = [], 0
    for _ in range(3000):
        now += int(rng.integers(-2, 5)) * 1_000_000
        if rng.random() < 0.4:
            told.append([int(rng.choice([0, 0, 0, *range(1, 8)])), now])
        else:
            told.append([int(rng.integers(1, 4)), now, float(rng.integers(200, 3000)), 5.0])
    both = _bytes_of_both(tmp_path, told)
    assert all(cpp == python for cpp, python in both)
    assert 300 < sum(b'"rate":null' not in one for one, _ in both) < 2700


# ---- The standard session ------------------------------------------------------------------------------------------------

SEEDS = 6
HELD = 0.90  # the plan's


class _Rises(bodyref._Rises):
    """The finder, which also keeps the two feet of each of its last five intervals, in samples since the session's start."""

    start = 0

    def __init__(self, *args):
        super().__init__(*args)
        self.between = deque(maxlen=self.intervals.maxlen)

    def step(self, y, n):
        done = super().step(y, n)
        if done == "rise" and self.count > 1:
            self.between.append((_Rises.start + self.feet[-2][0], _Rises.start + self.feet[-1][0]))
        return done


class _Judge(bodyref.BodyRef):
    """The reference, which also keeps the feet between which each event's period was measured: `between`."""

    def __init__(self, *args):
        self.between: list[list[tuple[float, float]]] = []
        with mock.patch.object(bodyref, "_Rises", _Rises):
            super().__init__(*args)

    def _stretch(self, a, b):
        _Rises.start = a
        super()._stretch(a, b)

    def _counted(self, finder, now):
        before = len(self.events)
        super()._counted(finder, now)
        if len(self.events) > before:
            self.between.append([tuple(self._seconds(finder.kind, n) for n in pair) for pair in finder.between])


def _told(run: _Judge) -> list[tuple[int, p.PageRate]]:
    """The rate after each millisecond of samples that told something."""
    by: dict[int, tuple[list, list]] = {}
    for at, why in run.changes:
        by.setdefault(at, ([], []))[0].append(why)
    for e in run.events:
        by.setdefault((round(e.found_s * run.rate) + 1) // run.group - 1, ([], []))[1].append(e)
    rates, out = Rates(), []
    for at in sorted(by):
        for why in by[at][0]:
            rates.change(why, at / bodyref.STEP_HZ)
        for e in by[at][1]:
            rates.event(e)
        out.append((at, rates.now()))
    return out


def _true_rate(between, true: np.ndarray, reach_s: float) -> float | None:
    """The mean rate, a minute, of the true events between the same feet; none when a foot is no true event's."""
    count, seconds = 0, 0.0
    for pair in between:
        first, last = (int(np.abs(true - foot).argmin()) for foot in pair)
        if any(abs(true[i] - foot) > reach_s for i, foot in zip((first, last), pair)) or last <= first:
            return None
        count, seconds = count + last - first, seconds + true[last] - true[first]
    return 60 * count / seconds


def _session(seed: int) -> dict[str, list[bool]]:
    """One seed's standard session: for each sensor, whether each rate given holds the true one within twice its error."""
    body, pulse, breath = drawn(simbody.standard(SECONDS, seed), seed)
    out = {}
    for channel, facts, settings, kind, true in (("PULSE", pulse, HEART, Kind.BEAT, body.beats_s),
                                                 ("BREATH", breath, BREATHS, Kind.BREATH_IN, body.breath_in_s)):
        run = _Judge(body.volts[channel], CARD.rate_hz, facts, settings, body.volts["BARCODE_RAW"], body.gaps)
        told = _told(run)
        at = np.array([a for a, _ in told])
        # Never a rate where nothing is measured
        for span in run.spans:
            a, b = (round(s * bodyref.STEP_HZ) for s in (span.start_s, span.end_s))
            if span.why is not Why.NONE and b > a:
                said = [r for m, r in told if a <= m < b]
                assert said and all(r == p.PageRate(2, span.why, None, None) for r in said), (channel, span)
        # C++, its blocks a millisecond, a page's step, and seven seconds long: at each block's end what Python held then
        for frames in (run.group, 100, 14_000):
            with tempfile.TemporaryDirectory() as folder:
                rated = _cpp(Path(folder), channel, body.volts, body.gaps, facts, settings, block_frames=frames)["rates"]
            assert len(rated) == len(told) if frames == run.group else len(rated) > 20
            for frame, *got in rated:
                want = told[int(np.searchsorted(at, (frame + 1) // run.group - 1, "right")) - 1][1]
                assert got[:2] == [want.state, want.why], (channel, frames, frame, got, want)
                assert got[2:] == ([None, None] if want.rate is None else pytest.approx([want.rate, want.rate_error], rel=1e-4))
        # Against the truth
        holds, rates = [], Rates()
        rates.change(Why.NONE, 0.0)
        for e, between in zip(run.events, run.between):
            if e.kind is kind:
                rates.event(e)
                now, mean = rates.now(), _true_rate(between, true, REACH_S[kind])
                holds.append(mean is not None and abs(now.rate - mean) <= 2 * now.rate_error)
        out[channel] = holds
    return out


def standard_session(seeds=range(SEEDS)) -> dict[str, tuple[int, float]]:
    """For each sensor how many rates were given, and the share that held."""
    with ProcessPoolExecutor(3) as pool:
        of = list(pool.map(_session, seeds))
    return {channel: (sum(len(s[channel]) for s in of), float(np.mean([h for s in of for h in s[channel]]))) for channel in of[0]}


def test_the_true_rate_lies_within_twice_the_stated_error():
    """The mean rate over the same five intervals. The plan's limit is for beats. For breaths, whose lengths vary more from one to
    the next, a median of five lies further from their mean, which the stated error does not hold: their share is printed."""
    said = standard_session()
    print(said)
    assert said["PULSE"][0] > 5000 and said["BREATH"][0] > 1000
    assert said["PULSE"][1] >= HELD, said
