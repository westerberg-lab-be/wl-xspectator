"""The rates of the page message's body (`docs/contracts/page-message.md`, "The rates"): C++'s `Rates` against the reference
(`wl_xspectator.ratesref`), and what they say of simulated sessions against the truth. The rules by hand, in C++:
`tests/cpp/rates_test.cpp`."""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pytest

import signals_replay as rp
from test_body import BREATH, BREATHS, CARD, HEART, PULSE, REACH_S, SECONDS, _body, _cpp, drawn
from wl_xspectator import bodyref, simbody
from wl_xspectator import pagemsg as p
from wl_xspectator.bodyref import Event, Kind, Why
from wl_xspectator.ratesref import Rates

LOST = p.PageRate(2, Why.STARTING, None, None)


def _event(foot_ms: float, kind: Kind = Kind.BEAT, missed: bool = False, error_ms: float = 5.0, found_ms: float | None = None) -> Event:
    """Found 150 ms after its foot if not said. The finder's own period may hold intervals of before a break: 77 is never used."""
    found = foot_ms + 150.5 if found_ms is None else found_ms
    return Event(kind, 0, foot_ms / 1000, error_ms, found / 1000, 77.0, None, None, missed)


def _after(rates: Rates, *feet_ms: float, kind: Kind = Kind.BEAT) -> Rates:
    for foot in feet_ms:
        rates.event(_event(foot, kind))
    return rates


def _measured() -> Rates:
    """From 100 ms on, a beat each 500: the last is at 1500."""
    rates = Rates()
    rates.change(Why.NONE, 0.1)
    return _after(rates, 0, 500, 1000, 1500)


# ---- The rules --------------------------------------------------------------------------------------------------------


def test_a_rate_is_the_median_of_the_last_five_intervals_with_the_newest_events_error():
    rates = Rates()
    assert rates.now() == p.PageRate(2, Why.CARD, None, None), "nothing has come"
    rates.change(Why.NONE, 0.1)
    assert rates.now() == LOST, "no event with that why yet"
    for foot in (0, 400, 1400):
        assert _after(rates, foot).now() == LOST, "of two intervals one may be a missed beat's"
    rates.event(_event(1900, error_ms=7))
    assert rates.now() == p.PageRate(0, 0, pytest.approx(120), pytest.approx(120 * math.sqrt(2) * 7 / 500)), "a missed beat is forgiven"
    assert _after(rates, 2500).now().rate == pytest.approx(60000 / 550), "four: the mean of the middle two"
    assert [_after(rates, foot).now().rate for foot in (2800, 3100, 3400)] == pytest.approx([120, 120, 200])


@pytest.mark.parametrize("why", [w for w in Why if w])
def test_every_reason_takes_the_rate_away_until_there_are_enough_new_intervals(why):
    rates = _measured()
    assert rates.now().rate == pytest.approx(120)
    rates.change(why, 1.7)
    assert _after(rates, 2000).now() == p.PageRate(2, why, None, None)
    rates.change(Why.NONE, 2.3)
    # The first was found before the break, of the same block.
    assert [_after(rates, foot).now() for foot in (1500, 2400, 2800, 3200)] == [LOST] * 4
    assert _after(rates, 3600).now().rate == pytest.approx(150)


def test_a_breath_needs_one_interval_and_a_breath_out_gives_none():
    rates = Rates()
    rates.change(Why.NONE, 0.1)
    rates.event(_event(0, Kind.BREATH_OUT))
    rates.event(_event(1000, Kind.BREATH_IN))
    rates.event(_event(1700, Kind.BREATH_OUT))
    assert rates.now() == LOST
    assert _after(rates, 3000, kind=Kind.BREATH_IN).now().rate == pytest.approx(30)
    rates.change(Why.NONE, 5.0)
    rates.change(Why.UNSTEADY, 5.0)
    assert _after(rates, 5000, 7000, kind=Kind.BREATH_IN).now() == p.PageRate(2, Why.UNSTEADY, None, None)


def test_an_interval_with_a_breath_in_missed_in_it_does_not_count():
    rates = Rates()
    rates.change(Why.NONE, 0.1)
    for one in ((0, Kind.BREATH_IN), (700, Kind.BREATH_OUT), (2700, Kind.BREATH_OUT, True), (4000, Kind.BREATH_IN)):
        rates.event(_event(*one))
    assert rates.now() == LOST, "the breath in at 2000 was missed"
    rates.event(_event(6000, Kind.BREATH_IN, True))
    assert rates.now().rate == pytest.approx(30), "what a breath in says is missing is a breath out"


def test_a_clock_set_back_makes_no_interval():
    rates = Rates()
    rates.change(Why.NONE, 5.0)
    assert _after(rates, 5000, 3000, 3000, kind=Kind.BREATH_IN).now() == LOST
    assert _after(rates, 5000, kind=Kind.BREATH_IN).now().rate == pytest.approx(30)


# ---- C++ writes the same bytes ------------------------------------------------------------------------------------------


def _bytes_of_both(folder: Path, told: list, breath: bool = False) -> list[tuple[bytes, bytes]]:
    """After each change [why, time_ns] and each event [kind, found_ns, time_ns, error_ms, one_missed]: the step C++ writes, and
    Python's, with the rate as the heart's or the breath's."""
    (folder / "told.json").write_text(json.dumps(told))
    done = subprocess.run([rp.REPLAY, "--rates", folder / "told.json", "--out", folder / "steps", *(["--breath", "1"] if breath else [])], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    rates, steps = Rates(), []
    off = (p.PageState(0, 0, 0, ()),) * 3
    for one in told:
        if len(one) == 2:
            rates.change(Why(one[0]), one[1] / 1e9)
        else:
            kind, found_ns, time_ns, error_ms, missed = one
            rates.event(_event(time_ns / 1e6, Kind(kind), missed, error_ms, found_ns / 1e6))
        steps.append(p.pack_step(p.PageStep(0, 1, 0, 0, (), off, None, p.PageBody(None, rates.now()) if breath else p.PageBody(rates.now(), None))))
    lines = (folder / "steps").read_bytes().split(b"\n")[:-1]
    assert len(lines) == len(steps)
    return list(zip(lines, steps))


def test_both_languages_write_2000_random_rates_the_same(tmp_path):
    rng = np.random.default_rng(27)
    periods = np.exp(rng.uniform(math.log(60), math.log(60_000), 2000))
    errors = np.exp(rng.uniform(math.log(1e-6), math.log(1e3), 2000)).astype(np.float32)
    told = []
    for period, error in zip(periods, errors):  # two breaths in after a break: one interval
        told += [[0, 0], [2, 1, 0, 5.0, False], [2, 2, round(period * 1e6), float(error), False]]
    both = _bytes_of_both(tmp_path, told)
    assert all(cpp == python for cpp, python in both)
    seen = {cpp for cpp, _ in both[2::3]}
    assert len(seen) > 1900 and any(b'"rate_error":0.0001}' in one for one in seen) and not any(b'"rate":null' in one for one in seen)


@pytest.mark.parametrize("kinds", [(1,), (2, 3)])
def test_both_languages_say_the_same_of_any_order(tmp_path, kinds):
    """A sensor's events and changes as they fall, breaths missed, and a clock that is set back now and then."""
    rng = np.random.default_rng(28)
    whys = [w for w in Why if w and (2 in kinds or w not in bodyref.BREATH_ONLY)]
    told, now = [], 0
    for _ in range(6000):
        now += int(rng.integers(-2, 9)) * 100_000_000
        if rng.random() < 0.1:
            told.append([int(rng.choice([0, 0, 0, *whys])), now])
        else:
            told.append([int(rng.choice(kinds)), now, now - int(rng.integers(100, 300)) * 1_000_000, 5.0, 2 in kinds and bool(rng.random() < 0.3)])
    both = _bytes_of_both(tmp_path, told, breath=2 in kinds)
    assert all(cpp == python for cpp, python in both)
    assert 600 < sum(b'"rate":null' not in one for one, _ in both) < 5000


# ---- The standard session ------------------------------------------------------------------------------------------------

SEEDS = 6
HELD = 0.90  # the plan's


def by_ms(changes, events) -> list[tuple[int, list, list]]:
    """What each millisecond told: (which, its changes [(why, from s)], its events), as a block of that length gives them."""
    by: dict[int, tuple[list, list]] = {}
    for why, at_s in changes:
        by.setdefault(math.floor(at_s * 1000 + 1e-3), ([], []))[0].append((why, at_s))
    for e in events:
        by.setdefault(math.floor(e.found_s * 1000 + 1e-3), ([], []))[1].append(e)
    return [(at, *by[at]) for at in sorted(by)]


def followed(told, **enough):
    """The rate after each millisecond that told something, [(which, rate)]; and each rate an event gave, [(which, rate, the feet
    of the intervals it stands for)]. The intervals are counted here again, by the contract, not asked of `Rates`."""
    rates, after, given = Rates(**enough), [], []
    before, missed, pairs = None, False, []
    for at, changes, events in told:
        for change in changes:
            rates.change(*change)
            before, missed, pairs = None, False, []
        for e in events:
            rates.event(e)
            if rates.why is not Why.NONE:
                continue
            if e.kind is Kind.BREATH_OUT:
                missed |= e.one_missed
                continue
            if before is not None and not missed:
                pairs = [*pairs, (before, e.time_s)][-5:]
            before, missed = e.time_s, False
            if rates.now().rate is not None:
                given.append((at, rates.now(), pairs))
        after.append((at, rates.now()))
    return after, given


def _of_reference(run: bodyref.BodyRef) -> list:
    return by_ms([(why, at / bodyref.STEP_HZ) for at, why in run.changes], run.events)


def true_rates(pairs, true: np.ndarray, reach_s: float) -> tuple[float, float] | None:
    """The mean and the median rate, a minute, of the true intervals between the same feet; none when a foot is no true event's."""
    lengths = []
    for pair in pairs:
        first, last = (int(np.abs(true - foot).argmin()) for foot in pair)
        if any(abs(true[i] - foot) > reach_s for i, foot in zip((first, last), pair)) or last <= first:
            return None
        lengths += np.diff(true[first : last + 1]).tolist()
    return 60 / float(np.mean(lengths)), 60 / float(np.median(lengths))


def _assert_cpp_rates(after, channel, body, facts, settings, frames: int, group: int, least: int) -> None:
    """At each block's end C++'s rate is the one Python held then."""
    with tempfile.TemporaryDirectory() as folder:
        rated = _cpp(Path(folder), channel, body.volts, body.gaps, facts, settings, block_frames=frames)["rates"]
    assert len(rated) == len(after) if frames == group else len(rated) >= least
    at = np.array([a for a, _ in after])
    for frame, *got in rated:
        want = after[int(np.searchsorted(at, (frame + 1) // group - 1, "right")) - 1][1]
        assert got[:2] == [want.state, want.why], (channel, frames, frame, got, want)
        assert got[2:] == ([None, None] if want.rate is None else pytest.approx([want.rate, want.rate_error], rel=1e-4))


BREAK_S = (60.0, 75.0)


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("channel", ["PULSE", "BREATH"])
def test_after_a_break_the_rate_is_that_of_after_it(channel, seed):
    """The review's case: the rate changes while the box says "not measured". Held against the true events of after the break alone."""
    script = simbody.Script(heart=((0, 120), (60, 120), (61, 180)), breath=((0, 30), (60, 30), (61, 50)),
                            events=(simbody.Event("sentinel", *BREAK_S),))
    body = _body(script, 100.0, seed)
    facts, settings, kind, true = ((PULSE, HEART, Kind.BEAT, body.beats_s) if channel == "PULSE" else
                                   (BREATH, BREATHS, Kind.BREATH_IN, body.breath_in_s))
    run = bodyref.BodyRef(body.volts[channel], CARD.rate_hz, facts, settings, body.volts["BARCODE_RAW"], body.gaps)
    after, given = followed(_of_reference(run))
    _assert_cpp_rates(after, channel, body, facts, settings, 100, run.group, 20)
    true = true[true > BREAK_S[1]]
    new = [(now, pairs) for at, now, pairs in given if at / 1000 > BREAK_S[1]]
    assert len(new) > 10
    for now, pairs in new[:6]:
        assert pairs, "a rate that rests on nothing since the break"
        truly = true_rates(pairs, true, REACH_S[kind])
        assert truly is not None and abs(now.rate - truly[1]) <= 2 * now.rate_error, (now, truly)


def _session(seed: int) -> dict[str, list[bool]]:
    """One seed's standard session: for each sensor, whether each rate given holds the true one within twice its error."""
    body, pulse, breath = drawn(simbody.standard(SECONDS, seed), seed)
    out = {}
    for channel, facts, settings, kind, true in (("PULSE", pulse, HEART, Kind.BEAT, body.beats_s),
                                                 ("BREATH", breath, BREATHS, Kind.BREATH_IN, body.breath_in_s)):
        run = bodyref.BodyRef(body.volts[channel], CARD.rate_hz, facts, settings, body.volts["BARCODE_RAW"], body.gaps)
        after, given = followed(_of_reference(run))
        # Never a rate where nothing is measured
        for span in run.spans:
            a, b = (round(s * bodyref.STEP_HZ) for s in (span.start_s, span.end_s))
            if span.why is not Why.NONE and b > a:
                said = [r for m, r in after if a <= m < b]
                assert said and all(r == p.PageRate(2, span.why, None, None) for r in said), (channel, span)
        # C++, its blocks a millisecond, a page's step, and seven seconds long
        for frames in (run.group, 100, 14_000):
            _assert_cpp_rates(after, channel, body, facts, settings, frames, run.group, 21)
        # Against the truth
        holds = []
        for _, now, pairs in given:
            true_ones = true_rates(pairs, true, REACH_S[kind])
            holds.append(true_ones is not None and abs(now.rate - true_ones[0]) <= 2 * now.rate_error)
        out[channel] = holds
    return out


def standard_session(seeds=range(SEEDS)) -> dict[str, tuple[int, float]]:
    """For each sensor how many rates were given, and the share that held."""
    with ProcessPoolExecutor(3) as pool:
        of = list(pool.map(_session, seeds))
    return {channel: (sum(len(s[channel]) for s in of), float(np.mean([h for s in of for h in s[channel]]))) for channel in of[0]}


def test_the_true_rate_lies_within_twice_the_stated_error():
    """The mean rate over the same intervals, up to five. The plan's limit is for beats. For breaths, whose lengths vary more from one to
    the next, a median of five lies further from their mean, which the stated error does not hold: their share is printed."""
    said = standard_session()
    print(said)
    assert said["PULSE"][0] > 5000 and said["BREATH"][0] > 1000
    assert said["PULSE"][1] >= HELD, said
