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
from wl_xspectator.rewardsref import EVER, OPEN_MOST, LabTime, Rewards, RewardSettings

MS = 1_000_000
T0 = START_NS  # the program's clock at the tests' 0 ms
LAB0 = 1_798_300_800_000_000_000  # and lab time then
LAB = LabTime(T0 + 77 * MS, LAB0 + 77 * MS)
NO_LAB = LabTime()
SET = RewardSettings(dry_ms=5000, silent_ms=3000, reward_most_ms=50_000)
DRY, WET, UNKNOWN = Probe


def begins(sequence, reward=1, run=1) -> Message:
    return Message(State.BEGINS, run, sequence, reward=reward, asked=1)


def ended(sequence, reward=1, run=1, last_ms=None, given=1, not_given=0, unsure=0) -> Message:
    return Message(State.ENDED, run, sequence, reward=reward, asked=given + not_given + unsure, given=given, not_given=not_given, unsure=unsure,
                   last_dose_lab_ns=0 if last_ms is None else LAB0 + round(last_ms * MS))


def none_yet(run=1) -> Message:
    return Message(State.NONE_YET, run, 0)


def sent(*messages, until_ms: float) -> list[tuple[float, Message]]:
    """Each (ms, message) with its second copy 4 ms later, and the last again each second, as wl-xcon sends them."""
    out = []
    for (at, m), (end, _) in zip(messages, [*messages[1:], (until_ms, None)]):
        out += [(at, m), (at + 4, m), *((t, m) for t in np.arange(at + 1000, end, 1000).tolist())]
    return sorted(out, key=lambda one: one[0])


def asked(messages, at_ns, lab=LAB, settings=SET) -> list[tuple[Probe, int]]:
    """What Python says at each of the times, in order, after the messages [(arrived_ns, message)] that arrived by then."""
    link, out, left = Rewards(settings), [], list(messages)
    for now in at_ns:
        while left and left[0][0] <= now:
            arrived, m = left.pop(0)
            link.message(m, arrived, lab)
        out.append(link.at(now))
    return out


def as_link(messages, lab=LAB, settings=SET) -> dict:
    return {"settings": astuple(settings), "messages": [(at, list(rewardmsg.encode(m))) for at, m in messages], "lab": [lab.program_ns, lab.lab_ns]}


def cpp_asked(folder, messages, at_ns, lab=LAB, settings=SET) -> list[tuple[Probe, int]]:
    (folder / "link.json").write_text(json.dumps(as_link(messages, lab, settings) | {"at": at_ns}))
    subprocess.run([rp.REPLAY, "--rewards", folder / "link.json", "--out", folder / "link.out"], check=True)
    return [(Probe(probe), since) for probe, since in json.loads((folder / "link.out").read_text())]


@pytest.fixture
def held(tmp_path):
    """The stretches that both languages say, asked every ms: [(probe, from ms)], the start's `unknown` left out."""

    def ask(messages, until_ms: int, lab=LAB, settings=SET) -> list[tuple[Probe, float]]:
        messages = [(T0 + round(at * MS), m) for at, m in messages]
        times = [T0 + ms * MS for ms in range(until_ms)]
        said = asked(messages, times, lab, settings)
        assert cpp_asked(tmp_path, messages, times, lab, settings) == said
        assert all(since <= now for (_, since), now in zip(said, times))
        out = []
        for one in said:
            if one[1] != EVER and (not out or out[-1][0] is not one[0]):
                out.append((one[0], (one[1] - T0) / MS))
        return out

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
        told.append((t, Message(State.BEGINS, 0, 0, source, number, asked=sum(doses))))
        told.append((over, Message(State.ENDED, 0, 0, source, number, 0, rewardmsg.UNKNOWN_ERROR, sum(doses), *doses, last)))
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
        times = sorted({*(at for at, _ in link), *(T0 + int(x) for x in rng.integers(0, 200 * 10**9, 4000))})
        lab = LAB if k % 3 else NO_LAB
        said = asked(link, times, lab, settings)
        assert cpp_asked(tmp_path, link, times, lab, settings) == said, k
        seen += [probe for probe, _ in said]
        # What is said to have held since then was: no answer before spoke of a later moment otherwise
        for (a, _), (b, since), then in zip(said, said[1:], times):
            assert a is b or since > then, (k, since)
    assert all(seen.count(probe) > len(seen) / 20 for probe in Probe)


# ---- The finder told by it -----------------------------------------------------------------------------------------------


def told_by(messages, frames: int, block_frames: int, settings=SET, lab=LAB) -> list[tuple[Probe, float]]:
    """What a session's program tells the finder, asking before each block, with blocks that arrive with their last sample; each from
    the first sample that was not taken yet at the earliest: `BodyRef`'s `rewards`."""
    ends = np.minimum(np.arange(block_frames, frames + block_frames, block_frames), frames)
    step = round(1e9 / CARD.rate_hz)
    out, before, taken = [], None, 0
    for end, said in zip(ends.tolist(), asked(messages, [T0 + (end - 1) * step for end in ends.tolist()], lab, settings)):
        if said != before:
            out.append((said[0], (max(said[1], T0 + taken * step) - T0) / 1e9))
        before, taken = said, end
    return out


@pytest.mark.parametrize("seed", range(4))
def test_both_languages_find_the_same_breaths_with_rewards_losses_and_silences(tmp_path, seed):
    """The whole way: the messages' bytes, `Rewards`, `Body`. Beside it holes in the samples and the box's own "not measured"."""
    rng = np.random.default_rng([seed, 32])
    seconds = 150.0
    link = random_link(rng, seconds, 15.0)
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
