"""Juice on the breath probe (`docs/contracts/beats-and-breaths.md`): what `wl_xspectator.rewardsref` says by wl-xcon's messages,
C++'s `Rewards` against it, and the breath finder told by it, in both languages."""

from __future__ import annotations

import json
import subprocess
from dataclasses import astuple, replace

import numpy as np
import pytest

import signals_replay as rp
from test_body import (BREATH, BREATHS, CARD, HEART, NEAR_NS, PULSE, REACH_S, START_NS, Foretold, _body, _cpp, _pairs, _whys,
                       assert_foretells_the_same, assert_same)
from wl_xspectator import bodyref, rewardmsg, simbody
from wl_xspectator.bodyref import Probe, Why
from wl_xspectator.rewardmsg import Message, Source, State
from wl_xspectator.rewardsref import EVER, OPEN_MOST, RUNS_MOST, LabTime, Rewards, RewardSettings

MS = 1_000_000
T0 = START_NS  # the program's clock at the tests' 0 ms
LAB0 = 1_798_300_800_000_000_000  # and lab time then
LAB = LabTime(T0 + 77 * MS, LAB0 + 77 * MS, 0)
NO_LAB = LabTime()
SET = RewardSettings(dry_ms=5000, silent_ms=3000, reward_most_ms=50_000)
DRY, WET, UNKNOWN = Probe


def begins(sequence, reward=1, run=1) -> Message:
    return Message(State.BEGINS, run, sequence, reward=reward, asked=1)


def ended(sequence, reward=1, run=1, last_ms=None, given=1, not_given=0, unsure=0, error_ns=0) -> Message:
    last_ns = 0 if last_ms is None else LAB0 + round(last_ms * MS)
    return Message(State.ENDED, run, sequence, reward=reward, lab_ns=last_ns, lab_error_ns=error_ns if last_ns else rewardmsg.UNKNOWN_ERROR,
                   asked=given + not_given + unsure, given=given, not_given=not_given, unsure=unsure, last_dose_lab_ns=last_ns)


def none_yet(run=1) -> Message:
    return Message(State.NONE_YET, run, 0)


def sent(*messages, until_ms: float) -> list[tuple[float, Message]]:
    """Each (ms, message) with its second copy 4 ms later, and the last again each second, as wl-xcon sends them."""
    out = []
    for (at, m), (end, _) in zip(messages, [*messages[1:], (until_ms, None)]):
        out += [(at, m), (at + 4, m), *((t, m) for t in np.arange(at + 1000, end, 1000).tolist())]
    return sorted(out, key=lambda one: one[0])


def answers(folder, steps, lab=LAB, settings=SET) -> list[tuple[int, Probe, int]]:
    """All that both languages say, (when, probe, since), over the steps [(ns, a message that arrived then, or None: a question)], in order."""
    link, said, times = Rewards(settings), [], []
    for now, m in steps:
        if m is None:
            said.append(link.at(now))
        else:
            link.message(m, now, lab, said.append)
        times += [now] * (len(said) - len(times))
    (folder / "link.json").write_text(json.dumps({"settings": astuple(settings), "lab": astuple(lab), "steps": [
        (at, m and list(rewardmsg.encode(m))) for at, m in steps]}))
    subprocess.run([rp.REPLAY, "--rewards", folder / "link.json", "--out", folder / "link.out"], check=True)
    theirs = [(Probe(probe), since) for probe, since in json.loads((folder / "link.out").read_text())]
    # The first difference only: pytest's own account of two lists this long takes hours
    unlike = next(((k, a, b) for k, (a, b) in enumerate(zip(theirs, said)) if a != b), None)
    assert unlike is None, unlike
    assert len(theirs) == len(said)
    assert all(since <= now for now, (_, since) in zip(times, said))
    return [(now, *one) for now, one in zip(times, said)]


def in_order(messages, times) -> list[tuple[int, Message | None]]:
    """The messages and a question at each of the times, a message first when both are at one."""
    return sorted([*messages, *((at, None) for at in times)], key=lambda step: (step[0], step[1] is None))


def as_link(messages, lab=LAB, settings=SET) -> dict:
    return {"settings": astuple(settings), "messages": [(at, list(rewardmsg.encode(m))) for at, m in messages], "lab": astuple(lab)}


def changes(said) -> list[tuple[Probe, float]]:
    """Each change of what is said, and since when it is said to hold, ms; the start's `unknown` left out."""
    out = []
    for _, probe, since in said:
        if since != EVER and (not out or out[-1][0] is not probe):
            out.append((probe, (since - T0) / MS))
    return out


@pytest.fixture
def held(tmp_path):
    """The stretches that both languages say, asked every ms: [(probe, from ms)]."""

    def ask(messages, until_ms: int, lab=LAB, settings=SET) -> list[tuple[Probe, float]]:
        messages = [(T0 + round(at * MS), m) for at, m in messages]
        return changes(answers(tmp_path, in_order(messages, [T0 + ms * MS for ms in range(until_ms)]), lab, settings))

    return ask


# ---- Dry, wet or unknown ------------------------------------------------------------------------------------------------


def test_a_reward_is_wet_from_its_begin_until_the_juice_is_dry(held):
    link = sent((100, none_yet()), (2000, begins(1)), (2500, ended(2)), until_ms=9000)
    assert Rewards(SET).at(T0) == (UNKNOWN, EVER), "nothing was heard"
    assert held(link, 9000) == [(DRY, 100), (WET, 2000), (DRY, 7500)]


@pytest.mark.parametrize("ended_ms, dry_ms", [(2500, 7300), (6000, 7300), (12_000, 12_000), (44_000, 44_000)])
def test_an_end_that_comes_late_counts_from_the_last_dose_and_is_waited_for(held, ended_ms, dry_ms):
    link = sent((100, none_yet()), (2000, begins(1)), (ended_ms, ended(2, last_ms=2300)), until_ms=50_000)
    assert held(link, 50_000) == [(DRY, 100), (WET, 2000), (DRY, dry_ms)]
    assert held(link, 50_000, lab=NO_LAB) == [(DRY, 100), (WET, 2000), (DRY, ended_ms + 5000)], "this program does not know lab time"


@pytest.mark.parametrize("end, dry_ms", [
    (ended(2, given=1, unsure=1, last_ms=2300), 8000 + 5000),  # the unsure one may have come after the last sure one
    (ended(2, given=2, unsure=0, last_ms=2300), 8000),
    (ended(2, given=0, unsure=1), 8000 + 5000),
    (ended(2, given=0, not_given=1), 8000),
    (ended(2, given=1), 8000 + 5000),  # when is not known
    (ended(2, given=1, last_ms=9000), 8000 + 5000),  # no dose comes after its end was told: the clocks differ
])
def test_what_an_end_says_of_its_doses_says_when_it_is_dry(held, end, dry_ms):
    assert held(sent((100, none_yet()), (2000, begins(1)), (8000, end), until_ms=20_000), 20_000) == [(DRY, 100), (WET, 2000), (DRY, dry_ms)]


@pytest.mark.parametrize("error_ns, lab_error_ns, last_ms, dry_ms", [
    (0, 0, 2300, 7300),
    (400 * MS, 0, 2300, 7700),
    (400 * MS, 300 * MS, 2300, 8000),  # both are added
    (4000 * MS, 4000 * MS, 2300, 8000 + 5000),  # but no dose comes after its end was told
    (rewardmsg.UNKNOWN_ERROR, 0, 2300, 8000 + 5000), (0, rewardmsg.UNKNOWN_ERROR, 2300, 8000 + 5000),
    (0, 0, -8000, 2000 + 5000),  # nor any before its begin: lab time was set
    (400 * MS, 0, 1900, 2300 + 5000),
])
def test_the_last_doses_time_is_believed_as_far_as_its_error_and_its_begin_allow(held, error_ns, lab_error_ns, last_ms, dry_ms):
    link = sent((100, none_yet()), (2000, begins(1)), (8000, ended(2, last_ms=last_ms, error_ns=error_ns)), until_ms=20_000)
    stretch = [(DRY, 100), (WET, 2000), (DRY, max(dry_ms, 8000))]
    assert held(link, 20_000, lab=replace(LAB, error_ns=lab_error_ns)) == stretch
    soon = sent((100, none_yet()), (2000, begins(1)), (2310, ended(2, last_ms=last_ms, error_ns=error_ns)), until_ms=20_000)
    assert held(soon, 20_000, lab=replace(LAB, error_ns=lab_error_ns)) == [(DRY, 100), (WET, 2000), (DRY, min(dry_ms, 2310 + 5000))]


def test_an_end_without_juice_leaves_the_juice_of_before_to_dry(held):
    link = sent((100, none_yet()), (2000, begins(1)), (2500, ended(2)), (3000, begins(3, 2)), (3500, ended(4, 2, given=0, not_given=1)),
                until_ms=9000)
    assert held(link, 9000) == [(DRY, 100), (WET, 2000), (DRY, 7500)]


def test_an_end_whose_begin_was_lost_is_wet_from_its_arrival_until_dry(held):
    for end, stretch in ((ended(2), [(WET, 2500), (DRY, 7500)]), (ended(2, last_ms=1000), [(WET, 2500), (DRY, 6000)]),
                         (ended(2, given=0, not_given=1), []), (ended(2, last_ms=-9000), [])):
        assert held(sent((100, none_yet()), (2500, end), until_ms=9000), 9000) == [(DRY, 100), *stretch]


def test_a_link_that_is_silent_is_unknown_until_it_is_heard_again(held):
    """Also in the middle of a reward: it is wet again when the link is back, for its end has not come."""
    begin = begins(1)
    assert held([(100, none_yet()), (1000, none_yet()), (6000, none_yet())], 8000) == [(DRY, 100), (UNKNOWN, 4000), (DRY, 6000)]
    assert held([(100, none_yet()), (1000, begin), (6000, begin), (6500, ended(2))], 9000) == [
        (DRY, 100), (WET, 1000), (UNKNOWN, 4000), (WET, 6000)]
    # juice that dries while nothing is heard: dry only once something is
    assert held([(100, none_yet()), (1000, ended(2)), (7000, ended(2))], 9000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 4000), (DRY, 7000)]


def test_an_end_that_never_comes_is_unknown_after_the_longest_reward(held):
    """While the sender still says that it goes on, for ever. Once something newer came, until its juice would be dry too."""
    goes_on = sent((100, none_yet()), (1000, begins(1)), until_ms=70_000)
    assert held(goes_on, 70_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000)]
    lost = sent((100, none_yet()), (1000, begins(1)), (3000, begins(3, 2)), (3500, ended(4, 2)), until_ms=70_000)
    assert held(lost, 70_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000), (DRY, 56_000)]
    much_later = sent((100, none_yet()), (1000, begins(1)), (60_000, ended(2)), until_ms=70_000)
    assert held(much_later, 70_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000), (WET, 60_000), (DRY, 65_000)]


def test_a_sender_started_anew_keeps_what_was_wet(held):
    """In the middle of a reward, whose end no one will tell; and while the juice dries. The new run's reward 1 is another one."""
    middle = sent((100, none_yet()), (1000, begins(1)), (3000, none_yet(2)), (5000, begins(1, run=2)), (5500, ended(2, run=2)), until_ms=70_000)
    assert held(middle, 70_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000), (DRY, 56_000)]
    drying = sent((100, none_yet()), (1000, begins(1)), (1500, ended(2)), (3000, none_yet(2)), until_ms=9000)
    assert held(drying, 9000) == [(DRY, 100), (WET, 1000), (DRY, 6500)]


def test_rewards_that_overlap_each_need_their_own_end(held):
    """The first one's end comes after the second one's, or even after it as an older message."""
    link = sent((100, none_yet()), (1000, begins(1)), (4000, begins(2, 2)), (4500, ended(3, 2, last_ms=4100)), (20_000, ended(4, 1, last_ms=1100)),
                until_ms=30_000)
    assert held(link, 30_000) == [(DRY, 100), (WET, 1000), (DRY, 20_000)]
    swapped = [(100, none_yet()), (1000, begins(1)), (1500, begins(3, 2)), (1501, ended(2)), (2000, ended(4, 2)), (4500, ended(4, 2)), (7000, ended(4, 2))]
    assert held(swapped, 9000) == [(DRY, 100), (WET, 1000), (DRY, 7000)]


def test_a_begin_that_comes_again_opens_nothing_again(held):
    """Neither by a newer message, nor by a copy of the run before."""
    twice = sent((100, none_yet()), (1000, begins(1)), (1500, begins(2)), (2000, ended(3)), until_ms=60_000)
    assert held(twice, 60_000) == [(DRY, 100), (WET, 1000), (DRY, 7000)]
    late_copy = [(100, none_yet()), (1000, begins(1)), (1500, ended(2)), (1503, none_yet(2)), (1504, begins(1)), (1505, ended(2)),
                 *((1503 + 1000 * k, none_yet(2)) for k in range(1, 70))]
    assert held(late_copy, 70_000) == [(DRY, 100), (WET, 1000), (DRY, 6500)]
    lost_end = [(100, none_yet()), (1000, begins(1)), (1003, none_yet(2)), (1004, begins(1)), *((1003 + 1000 * k, none_yet(2)) for k in range(1, 70))]
    assert held(lost_end, 70_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000), (DRY, 56_000)]


def test_the_run_before_is_not_listened_to_any_more(held):
    """Two senders alive at once: the one first heard of last counts. The other's messages do not even keep the link alive."""
    both = [(100, none_yet()), (1000, begins(1)), *((1000 * k + 300 * run, m) for k in range(2, 100) for run, m in (
        (0, begins(1)), (1, none_yet(2))) if not run or k < 80)]
    assert held(sorted(both, key=lambda one: one[0]), 100_000) == [(DRY, 100), (WET, 1000), (UNKNOWN, 51_000), (DRY, 56_000), (UNKNOWN, 82_300)]


@pytest.mark.parametrize("old_ms", [[2002], [2002, *range(2500, 20_000, 1000)]], ids=["one late message", "its program still alive"])
def test_no_run_before_the_newest_is_listened_to(held, old_ms):
    """Two starts back: neither one late message nor a program that still sends takes the place of the one that is alive."""
    link = [(100, none_yet()), (1000, none_yet(2)), *sent((2000, none_yet(3)), (5000, begins(1, run=3)), (5500, ended(2, run=3)), until_ms=20_000),
            *((at, none_yet()) for at in old_ms)]
    assert held(sorted(link, key=lambda one: one[0]), 20_000) == [(DRY, 100), (WET, 5000), (DRY, 10_500)]


def test_as_many_runs_as_are_remembered_are_not_listened_to(held):
    """Twelve starts. A message of the ninth run back counts as a new sender's, and the one that is alive is not heard any more."""
    newest = 12
    link = [(1000 * run, none_yet(run)) for run in range(1, newest)] + sent((1000 * newest, none_yet(newest)), until_ms=40_000)
    late = [(1000 * (newest + back) + 100, none_yet(newest - back)) for back in range(1, RUNS_MOST + 1)]  # the oldest last
    link = sorted([*link, *late], key=lambda one: one[0])
    assert held(link, 40_000) == [(DRY, 1000)]
    forgotten = sorted([*link, (25_002, none_yet(newest - RUNS_MOST - 1))], key=lambda one: one[0])
    assert held(forgotten, 40_000) == [(DRY, 1000), (UNKNOWN, 28_002)]


# ---- The program's clock is set -----------------------------------------------------------------------------------------


def set_back(folder, before, back_to_ms: float, m: Message | None, for_s: int, settings=SET) -> list[tuple[Probe, float]]:
    """What is said from the moment the clock goes back to `back_to_ms` on, after the messages `before`, ms from that moment: `m` comes
    each second (None: nothing does), and the finder asks every 100 ms."""
    old = in_order([(T0 + round(at * MS), one) for at, one in before], [T0 + round(before[-1][0] * MS) + 500 * MS])
    start = T0 + round(back_to_ms * MS)
    new = in_order([(start + k * 1000 * MS, m) for k in range(for_s)] if m else [], [start + k * 100 * MS for k in range(10 * for_s)])
    said = answers(folder, old + new, settings=settings)
    first = next(i for i, (now, *_) in enumerate(said) if now == start and i >= len(old))
    return [(probe, since - back_to_ms) for probe, since in changes(said[first:])]


HOUR_MS = 3_600_000


def test_a_clock_set_back_leaves_the_probe_wet_no_longer_than_a_reward_and_its_drying(tmp_path):
    first, begin, end = none_yet(), begins(1), ended(2)
    at = 2 * HOUR_MS
    dried = sent((at, first), (at + 1000, begin), (at + 1100, end), until_ms=at + 20_000)
    assert set_back(tmp_path, dried, HOUR_MS, end, 100) == [(DRY, 0)]
    drying = sent((at, first), (at + 1000, begin), (at + 1100, end), until_ms=at + 3000)  # last heard 1 s after its end, 4 s before it is dry
    assert set_back(tmp_path, drying, HOUR_MS, end, 100) == [(WET, 0), (DRY, 4000)]
    open_ = [(at, first), (at + 1000, begin)]
    assert set_back(tmp_path, open_, HOUR_MS, begin, 100) == [(WET, 0), (UNKNOWN, 50_000)]
    assert set_back(tmp_path, open_, HOUR_MS, none_yet(2), 100) == [(WET, 0), (UNKNOWN, 50_000), (DRY, 55_000)]
    assert set_back(tmp_path, open_, HOUR_MS, end, 100) == [(WET, 0), (DRY, 5000)]


def test_a_clock_set_back_does_not_hide_that_the_link_is_silent(tmp_path):
    at = 2 * HOUR_MS
    assert set_back(tmp_path, [(at, none_yet())], HOUR_MS, None, 60) == [(DRY, 0), (UNKNOWN, 3000)]
    # It was silent already, and the clock goes back to before, or to just after, the last message: it still is
    for back_to in (at - HOUR_MS, at + 1000):
        steps = [(at, none_yet()), (at + 9000, None), *((back_to + 100 * k, None) for k in range(100)), (back_to + 10_000, none_yet())]
        said = answers(tmp_path, [(T0 + ms * MS, m) for ms, m in steps])
        assert [probe for _, probe, _ in said] == [UNKNOWN, DRY, *[UNKNOWN] * 102, DRY], back_to


def test_both_languages_say_the_same_when_the_clock_is_set_at_any_time(tmp_path):
    rng = np.random.default_rng(34)
    for k in range(20):
        settings = RewardSettings(float(rng.uniform(100, 8000)), float(rng.uniform(1100, 4000)), float(rng.uniform(1500, 15_000)))
        steps = in_order(random_link(rng, 200.0, 4.0), [T0 + int(x) for x in rng.integers(0, 200 * 10**9, 2000)])
        by_ns = 0
        for i, (now, m) in enumerate(steps):
            if rng.random() < 0.005:
                by_ns += int(rng.choice([-1, 1, -1000]) * rng.integers(1, 5 * 10**9))
            steps[i] = (now + by_ns, m)
        answers(tmp_path, steps, LAB, settings)


# ---- More than is kept, and settings ------------------------------------------------------------------------------------


def test_more_open_rewards_than_are_kept_stay_wet_for_as_long_as_the_first_could_be(held):
    many = [(100, none_yet()), *((1000 + 100 * i, begins(1 + i, i)) for i in range(OPEN_MOST + 1)),
            *((3000 + 100 * i, ended(20 + i, i, last_ms=1000)) for i in range(1, OPEN_MOST + 1))]
    link = sent(*many, until_ms=60_000)
    assert held(link, 60_000) == [(DRY, 100), (WET, 1000), (DRY, 56_000)]


@pytest.mark.parametrize("name", ["dry_ms", "silent_ms", "reward_most_ms"])
@pytest.mark.parametrize("wrong", [0, -1, float("nan"), float("inf"), 1.1e9])
def test_a_setting_that_cannot_be_is_refused_by_name(name, wrong):
    with pytest.raises(ValueError, match=name):
        replace(SET, **{name: wrong})


def random_link(rng, seconds: float, every_s: float) -> list[tuple[int, Message]]:
    """A sender as wl-xcon's, and a bad link: rewards that overlap, ends that come late, starts anew, copies lost and out of order,
    and silences. [(arrived_ns, message)], in the order of arrival; any time to the ns."""
    told, t, run, number, sequence = [(0.05, none_yet())], 0.0, 1, 0, 0
    while True:
        t += float(rng.exponential(every_s))
        if t > seconds:
            break
        number += 1
        source = Source(int(rng.random() < 0.2))
        doses = [int(x) for x in rng.integers(0, 3, 3) * (rng.random(3) < [0.9, 0.3, 0.3])]
        over = t + float(rng.exponential(1.0)) + (float(rng.uniform(0, 12)) if rng.random() < 0.3 else 0.0)
        last = LAB0 + round((t + 0.7 * (over - t)) * 1e9) if doses[0] and rng.random() < 0.7 else 0
        lab = (LAB0 + round(over * 1e9), int(rng.choice([0, 300_000, 900_000_000, rewardmsg.UNKNOWN_ERROR]))) if last else (0, rewardmsg.UNKNOWN_ERROR)
        told.append((t, Message(State.BEGINS, 0, 0, source, number, asked=sum(doses))))
        told.append((over, Message(State.ENDED, 0, 0, source, number, *lab, sum(doses), *doses, last)))
        if rng.random() < 0.05:
            told.append((t + float(rng.uniform(0, 2)), none_yet()))
    out, told = [], sorted(told, key=lambda one: one[0])
    for (at, m), (end, _) in zip(told, [*told[1:], (seconds, None)]):
        if m.state is State.NONE_YET:
            run, sequence = run + 1, 0
        m, sequence = replace(m, run=run, sequence=sequence), sequence + 1
        for copy in (at, at + 0.004, *np.arange(at + 1, end, 1.0)):
            if rng.random() > 0.3:
                out.append((T0 + round((copy + float(rng.exponential(0.002))) * 1e9), m))
    for start in rng.uniform(0, seconds, int(seconds / 60) + 1):
        a, b = (T0 + round(s * 1e9) for s in (start, start + float(rng.uniform(1, 9))))
        out = [one for one in out if not a <= one[0] < b]
    return sorted(out, key=lambda one: one[0])


def test_both_languages_say_the_same_of_random_links(tmp_path):
    rng, seen = np.random.default_rng(31), []
    for k in range(40):
        settings = RewardSettings(float(rng.uniform(100, 8000)), float(rng.uniform(1100, 4000)), float(rng.uniform(1500, 15_000)))
        link = random_link(rng, 200.0, float(rng.choice([1.0, 4.0, 15.0])))
        times = [T0 + int(x) for x in rng.integers(0, 200 * 10**9, 4000)]
        lab = (LAB, NO_LAB, replace(LAB, error_ns=50_000_000), LabTime(LAB.program_ns, LAB.lab_ns))[k % 4]
        said = answers(tmp_path, in_order(link, times), lab, settings)
        seen += [probe for _, probe, _ in said]
        # What is said to have held since then was: no answer before spoke of a later moment otherwise
        for (then, a, _), (_, b, since) in zip(said, said[1:]):
            assert a is b or since >= then, (k, since)
    assert all(seen.count(probe) > len(seen) / 20 for probe in Probe)


# ---- The finder told by it -----------------------------------------------------------------------------------------------


def told_by(messages, frames: int, block_frames: int, settings=SET, lab=LAB) -> list[tuple[Probe, float]]:
    """What a session's program tells the finder: what each message changes, and what holds before each block, with blocks that arrive
    with their last sample; each from the first sample that was not taken yet at the earliest: `BodyRef`'s `rewards`."""
    ends = np.minimum(np.arange(block_frames, frames + block_frames, block_frames), frames)
    step = round(1e9 / CARD.rate_hz)
    link, left, out, before, taken = Rewards(settings), list(messages), [], None, 0

    def give(said) -> None:
        nonlocal before
        if said != before:
            out.append((said[0], (max(said[1], T0 + taken * step) - T0) / 1e9))
        before = said

    for end in ends.tolist():
        arrived = T0 + (end - 1) * step
        while left and left[0][0] <= arrived:
            at, m = left.pop(0)
            link.message(m, at, lab, give)
        give(link.at(arrived))
        taken = end
    return out


@pytest.mark.parametrize("seed", range(4))
def test_both_languages_find_the_same_breaths_with_rewards_losses_and_silences(tmp_path, seed):
    """The whole way: the messages' bytes, `Rewards`, `Body`. Beside it holes in the samples and the box's own "not measured"."""
    rng = np.random.default_rng([seed, 32])
    seconds = 150.0
    link = random_link(rng, seconds, 30.0)
    settings = RewardSettings(2000 + 500 * seed, 2500, 14_000)
    begun = {(m.run, m.reward): (at - T0) / 1e9 for at, m in reversed(link) if m.state is State.BEGINS}
    drops = tuple(simbody.Event("juice", at, at + 5) for at in sorted(begun.values()))
    body = _body(simbody.Script(events=(*drops, simbody.Event("lost", 50.0005, 50.3), simbody.Event("sentinel", 90.0, 91.0))), seconds, seed)
    whys, sent_ = set(), 0
    for block_frames in (1, 20, 33, 5000):
        run = Foretold(body.volts["BREATH"], CARD.rate_hz, BREATH, BREATHS, body.volts["BARCODE_RAW"], body.gaps,
                       told_by(link, len(body.volts["BREATH"]), block_frames, settings))
        said = _cpp(tmp_path, "BREATH", body.volts, body.gaps, BREATH, BREATHS, block_frames=block_frames, link=as_link(link, settings=settings))
        assert assert_same(said, run) < NEAR_NS
        if block_frames == 1:
            assert_foretells_the_same(said, run)
        whys |= {s.why for s in run.spans}
        sent_ += len(run.events)
    assert whys >= {Why.NONE, Why.STARTING, Why.REWARD, Why.REWARDS_UNKNOWN, Why.CARD} and sent_ > 40


def test_a_millisecond_with_any_wet_sample_is_wet():
    """At each place in a group of four samples, a ns before and after it too: from the group of the first sample at or after the
    begin, to before the first group that has none."""
    card = replace(CARD, rate_hz=4000.0)
    n = 8000
    volts, code = np.full(n, 2.0, np.float32), simbody.time_code(np.arange(n) / 4000)
    for state, why in ((Probe.WET, Why.REWARD), (Probe.UNKNOWN, Why.REWARDS_UNKNOWN)):
        for place in range(4):
            for off_ns in (-1, 0, 1):
                wet_ns, dry_ns = (1_500_000_000 + 250_000 * place + off_ns, 1_700_000_000 + 250_000 * place + off_ns)
                run = bodyref.BodyRef(volts, card.rate_hz, BREATH, BREATHS, code, (), [(state, wet_ns / 1e9), (Probe.DRY, dry_ns / 1e9)])
                first, last = (-(-ns // 250_000) for ns in (wet_ns, dry_ns))
                wet = next(s for s in run.spans if s.why is why)
                assert (wet.start_s, wet.end_s) == (first // 4 / 1000, -(-last // 4) / 1000), (place, off_ns)


@pytest.mark.parametrize("told", [[(Probe.WET, 10.0), (Probe.UNKNOWN, 12.0), (Probe.WET, 13.0), (Probe.DRY, 15.0)],
                                  [(Probe.WET, 10.0005), (Probe.DRY, 14.0), (Probe.WET, 13.9995), (Probe.DRY, 14.9995)],
                                  [(Probe.UNKNOWN, -1.0), (Probe.DRY, 0.2), (Probe.WET, 20.0)]])
def test_both_languages_place_what_they_are_told_the_same_however_the_blocks_are_cut(tmp_path, told):
    """What is told later replaces what was to hold from then on. The card's own hole goes before juice, juice before the box's "not measured"."""
    body = _body(simbody.Script(events=(simbody.Event("sentinel", 14.5, 16.0), simbody.Event("lost", 11.0005, 11.2))), 40.0)
    run = Foretold(body.volts["BREATH"], CARD.rate_hz, BREATH, BREATHS, body.volts["BARCODE_RAW"], body.gaps, told)
    ns = [(int(probe), START_NS + round(since_s * 1e9), START_NS) for probe, since_s in told]
    said = [_cpp(tmp_path, "BREATH", body.volts, body.gaps, BREATH, BREATHS, block_frames=n, rewards=ns) for n in (1, 7, 40, 5000)]
    for one in said:
        assert_same(one, run)
        assert (one["events"], one["changes"]) == (said[0]["events"], said[0]["changes"])
    assert _whys(run, 11.05, 11.15) == {Why.CARD}
    if told[0][1] == 10.0:
        assert _whys(run, 10.0, 11.0) == {Why.REWARD} and _whys(run, 12.0, 13.0) == {Why.REWARDS_UNKNOWN}
        assert _whys(run, 13.0, 15.0) == {Why.REWARD} and _whys(run, 15.0, 16.0) == {Why.SENTINEL}


def test_wet_goes_before_not_heard_in_a_millisecond_that_has_both(tmp_path):
    """At 2000 samples a second the two halves of one: in either order."""
    body = _body(simbody.Script(), 20.0)
    told = [(Probe.WET, 10.0), (Probe.UNKNOWN, 10.0005), (Probe.WET, 12.0005), (Probe.DRY, 13.0)]
    run = Foretold(body.volts["BREATH"], CARD.rate_hz, BREATH, BREATHS, body.volts["BARCODE_RAW"], body.gaps, told)
    stretches = [(s.why, s.start_s, s.end_s) for s in run.spans if 10 <= s.start_s < 13]
    assert stretches == [(Why.REWARD, 10.0, 10.001), (Why.REWARDS_UNKNOWN, 10.001, 12.0), (Why.REWARD, 12.0, 13.0)]
    ns = [(int(probe), START_NS + round(since_s * 1e9), START_NS) for probe, since_s in told]
    assert_same(_cpp(tmp_path, "BREATH", body.volts, body.gaps, BREATH, BREATHS, rewards=ns), run)


@pytest.mark.parametrize("block_frames", [40, 5000, 20_000])
def test_a_wet_stretch_between_two_blocks_is_told_whole(tmp_path, block_frames):
    """Begin, end and drying all lie in one block of 2.5 or 10 s, and so does a silence: each is where it was, and no breath is told in it."""
    settings = RewardSettings(dry_ms=2000, silent_ms=1500, reward_most_ms=50_000)
    link = [*((1000 * k, none_yet()) for k in range(30)), (30_100, begins(1)), (30_250, ended(2, last_ms=30_150)),
            *((30_250 + 1000 * k, ended(2, last_ms=30_150)) for k in (*range(1, 5), *range(7, 30)))]
    link = [(T0 + round(at * MS), m) for at, m in link]
    body = _body(simbody.Script(), 50.0)
    run = Foretold(body.volts["BREATH"], CARD.rate_hz, BREATH, BREATHS, body.volts["BARCODE_RAW"], body.gaps,
                   told_by(link, len(body.volts["BREATH"]), block_frames, settings))
    stretches = [(s.why, s.start_s, s.end_s) for s in run.spans if s.why in (Why.REWARD, Why.REWARDS_UNKNOWN)]
    assert stretches == [(Why.REWARD, 30.1, 32.15), (Why.REWARDS_UNKNOWN, 35.75, 37.25)]
    assert not [e for e in run.events if 30.1 < e.found_s < 32.15 or 35.75 < e.found_s < 37.25] and len(run.events) > 20
    assert_same(_cpp(tmp_path, "BREATH", body.volts, body.gaps, BREATH, BREATHS, block_frames=block_frames, link=as_link(link, settings=settings)), run)


def test_the_pulse_has_no_rewards():
    with pytest.raises(ValueError, match="rewards"):
        bodyref.find(np.zeros(2000), 2000.0, PULSE, HEART, np.zeros(2000), (), [(Probe.WET, 0.5)])


def with_drops(tmp_path, first_s: float, every_s: float, seconds: float, seed: int, settings=BREATHS):
    """Fifteen drops, one each `every_s`: the session, what is found when nobody tells of them, and when wl-xcon does."""
    drops = first_s + every_s * np.arange(15)
    body = _body(simbody.Script(events=tuple(simbody.Event("juice", t, t + 5) for t in drops)), seconds, seed)
    link = [(100, none_yet())]
    for i, t in enumerate(drops):
        link += [(1000 * t - 50, begins(2 * i + 1, i)), (1000 * t + 100, ended(2 * i + 2, i, last_ms=1000 * t))]
    link = [(T0 + round(at * MS), m) for at, m in sent(*link, until_ms=1000 * seconds)]
    without, knowing = (bodyref.BodyRef(body.volts["BREATH"], CARD.rate_hz, BREATH, settings, body.volts["BARCODE_RAW"], (), told)
                        for told in ((), told_by(link, len(body.volts["BREATH"]), 20)))
    assert_same(_cpp(tmp_path, "BREATH", body.volts, (), BREATH, settings, block_frames=20, link=as_link(link)), knowing)
    assert _whys(knowing, first_s, drops[-1] + SET.dry_ms / 1000) == {Why.REWARD}
    return body, without, knowing, drops[-1] + SET.dry_ms / 1000


def false_of(run, body) -> int:
    pairs = [len(_pairs(true, [e.time_s for e in run.events if e.kind is kind], REACH_S[kind]))
             for kind, true in zip(BREATHS.kinds, (body.breath_in_s, body.breath_out_s))]
    return len(run.events) - sum(pairs)


def test_drops_at_the_pace_of_breaths_are_none_when_the_finder_knows_of_them(tmp_path):
    """A session that starts with one each 3 s: without the link they are told as breaths."""
    false = []
    for seed in range(3):
        body, without, knowing, dry_s = with_drops(tmp_path, 1.0, 3.0, 90.0, seed)
        false.append(false_of(without, body))
        assert false_of(knowing, body) == 0 and len(knowing.events) > 10 and knowing.events[0].time_s > dry_s
    assert sum(false) > 10, false


@pytest.mark.parametrize("keep_s, least, most", [(70, 1, 2), (30, 7, 10)])
def test_after_juice_what_was_usual_is_kept_as_after_any_short_break(tmp_path, keep_s, least, most):
    """`keep_s` counts from the last sample that was measured, through all rewards until the last of them is dry."""
    body, _, knowing, dry_s = with_drops(tmp_path, 30.0, 4.0, 130.0, 1, replace(BREATHS, keep_s=keep_s))
    first = next(e for e in knowing.events if e.time_s > 30)
    waited = (body.breath_in_s > dry_s + knowing.back / 1000) & (body.breath_in_s < first.time_s - 0.3)
    assert least <= waited.sum() <= most and false_of(knowing, body) == 0
