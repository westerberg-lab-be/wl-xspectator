#!/usr/bin/env python3
"""Measures C++'s `Body` on simulated sessions and writes the record, or its tables: docs/measurements/simulation/.

    nice .venv/bin/python tools/measure_body.py --machine "a laptop with ..." --out <record.md>            # how long a block takes
    nice .venv/bin/python tools/measure_body.py --rates --machine "a laptop with ..." --out <record.md>    # the page's rates, and from how many intervals on
    nice .venv/bin/python tools/measure_body.py --juice --machine "a laptop with ..." --out <tables.md>    # breath with rewards, and what knowing of them is worth
    nice .venv/bin/python tools/measure_body.py --found --machine "a laptop with ..." --out <tables.md>    # what is found, and how well

**Without `--found`,** its working time. The same 60 s are given `--runs` times over, in blocks of 10 ms, through `xspectator_replay --body`, which times each call of
`block`. Of each block the shortest of all runs is kept: what the work itself takes, without what else the machine did. So this says
nothing of how late a busy machine is. The longest block is the one in which a start's watched stretch is judged all at once.

**With `--found`,** what it finds, held against the simulation's true times by the rules of `tests/test_body.py`, whose limits, sensors,
settings and simulation these are: all invented, every number ASSUMED. It takes two minutes and more: a sensor's delay is wrong by one
amount for a whole session, so only many sessions say whether the stated errors hold. The answers are C++'s; Python's reference is not asked. The kinds
of session, the seeds and the ways of arriving below were set before any result.

**With `--rates`,** what the page's rates (`Rates`, docs/contracts/page-message.md) made of C++'s events say, on the same simulation: how often they
hold, how long one is shown and how soon after a break, by how many intervals are asked for first. About a minute.

**With `--juice`,** the breath alone, with a drop of juice at every reward, told of by wl-xcon's messages (`Rewards`, C++'s) or not. About a minute.
"""

from __future__ import annotations

import argparse
import datetime
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import test_body as tb  # noqa: E402
import test_rates as tr  # noqa: E402
import test_rewards as tw  # noqa: E402
from wl_xspectator import simbody  # noqa: E402
from wl_xspectator.bodyref import Event, Kind, Why  # noqa: E402
from wl_xspectator.pagemsg import PageRate  # noqa: E402
from wl_xspectator.ratesref import ENOUGH_BEATS, ENOUGH_BREATHS  # noqa: E402
from wl_xspectator.rewardsref import RewardSettings  # noqa: E402

SECONDS, BLOCK_MS = 60.0, 10


# ---- What is found ---------------------------------------------------------------------------------------------------

KNOWN, NEW = range(20), range(40, 60)  # the seeds the settings were chosen on (the test's), and seeds that were new for the first record
BREAK_S = (30.0, 30.5)  # in the session that is timed
UNUSED = range(80, 100)  # and seeds never drawn before `after_break` was chosen, on 40 to 79
CHOSEN = range(40, 80)
JUICE_S = (40, 20, 10, 5)
# What is sent first after a short break, for both sensors, and the breath's slowest rate; the first is the finder of before both
CHOICES = (("from the eighth, breath from 10 a minute", 8, 10), ("from the eighth", 8, 15), ("from the fourth", 4, 15), ("from the third", 3, 15),
           ("from the second", 2, 15))
CARD_BLOCK = round(tb.CARD.rate_hz * BLOCK_MS / 1000)
LATE_MS = 5.0  # a block arrives late by an even chance of 0 to this. ASSUMED
HELD_MS = 50.0  # and once by this, the blocks behind it with it
APART_PPM = 100  # the most that the card's clock and the program's may differ, by the contract
HELD_EVERY_S = 20.0  # in a session of its own, so that many such moments are seen
KINDS = {"PULSE": (Kind.BEAT,), "BREATH": (Kind.BREATH_IN, Kind.BREATH_OUT)}
NAMES = {Kind.BEAT: "Beat", Kind.BREATH_IN: "Breath in", Kind.BREATH_OUT: "Breath out"}


def steady(seconds: float, seed: int) -> simbody.Script:
    """An animal at rest: one heart rate and one breath rate for the whole session, from the standard session's ranges, no large
    movement and no juice. Chance, drift and small movement stay."""
    rng = np.random.default_rng([seed, 21])
    return simbody.Script(((0.0, float(rng.uniform(110, 180))),), ((0.0, float(rng.uniform(28, 50))),))


def rising(seconds: float, seed: int) -> simbody.Script:
    """The heart goes evenly from 110 to 200 a minute and the breath from 28 to 50, over the session; the rest as `steady`."""
    return simbody.Script(((0.0, 110.0), (seconds, 200.0)), ((0.0, 28.0), (seconds, 50.0)))


def restless(seconds: float, seed: int) -> simbody.Script:
    """The standard session with large movement about every 12 s instead of every 60, as long and as strong each time."""
    script, rng = simbody.standard(seconds, seed), np.random.default_rng([seed, 22])
    events, t = [e for e in script.events if e.kind != "movement"], float(rng.exponential(12.0))
    while t < seconds - 3:
        length = float(rng.uniform(0.5, 2.5))
        events.append(simbody.Event("movement", t, t + length, float(rng.uniform(0.3, 1.5))))
        t += length + float(rng.exponential(12.0))
    return replace(script, events=tuple(events))


def juice(every_s: float):
    """The standard session with a drop of juice on the probe every `every_s` seconds instead of every 150."""
    def make(seconds: float, seed: int) -> simbody.Script:
        script = simbody.standard(seconds, seed)
        first = 20.0 + float(np.random.default_rng([seed, 25]).uniform(0, every_s))
        drops = tuple(simbody.Event("juice", float(t), float(t) + 5.0) for t in np.arange(first, seconds - 1, every_s))
        return replace(script, events=tuple(e for e in script.events if e.kind != "juice") + drops)
    return make


def _late(how: str, seed: int) -> list[int]:
    """How late each block of a session arrives, ns."""
    rng, n = np.random.default_rng([seed, 23]), round(tb.SECONDS * 1000 / BLOCK_MS)
    late = np.zeros(n)
    if "uneven" in how:
        late = rng.uniform(0, LATE_MS, n)
    if "once" in how:
        late[round(rng.uniform(60, tb.SECONDS - 60) * 1000 / BLOCK_MS)] = HELD_MS
    if how == "often":
        late[_held(seed)] = HELD_MS
    return tb.arrivals(late + _ppm(how) / 1e6 * BLOCK_MS * np.arange(1, n + 1), CARD_BLOCK)


def _ppm(how: str) -> int:
    """By how much the card's clock is slow, so that its samples come later and later."""
    return {"card slow": APART_PPM, "card fast": -APART_PPM}.get(how.removesuffix(", uneven"), 0)


def _held(seed: int) -> np.ndarray:
    """The blocks held up in the session with many."""
    at = np.arange(30.0, tb.SECONDS - 10, HELD_EVERY_S)
    return np.round((at + np.random.default_rng([seed, 24]).uniform(0, 5, len(at))) * 1000 / BLOCK_MS).astype(int)


def _seconds(ns) -> float:
    return np.nan if ns is None else (ns - tb.START_NS) / 1e9


def _judge(said: dict, kind: Kind, true: np.ndarray, script: simbody.Script) -> dict:
    """What C++ said of one kind, against the truth. Times in ms unless they say otherwise."""
    events = [e for e in said["events"] if e[0] == kind]
    times, found, next_ = (np.array([_seconds(e[k]) for e in events]) for k in (2, 3, 5))
    stated, next_stated = (np.array([np.nan if e[k] is None else e[k] for e in events]) for k in (4, 6))
    pairs = np.array(tb._pairs(true, times, tb.REACH_S[kind]), int).reshape(-1, 2)
    i, j = pairs[np.argsort(pairs[:, 1])].T
    owed = tb.owed_of(true, kind, script)
    told = ~np.isnan(next_) & (next_ < tb.SECONDS - 1)
    out = {"true": len(true), "owed": int(owed.sum()), "found": int(owed[i].sum()), "found_all": len(i), "sent": len(events),
           "false": len(events) - len(i), "foretold": int((~np.isnan(next_)).sum()), "off": (times[j] - true[i]) * 1000, "stated": stated[j],
           "known": (found[j] - true[i]) * 1000 - tb.BASE_MS, "next_off": tb._off_ms(next_[told], true), "next_stated": next_stated[told],
           "half_off": np.zeros(0), "half_stated": np.zeros(0), "times": times, "all_stated": stated}
    if kind is not Kind.BREATH_OUT:  # `at` answers for beats and for breaths in
        halves = [(_seconds(h[0]), h[1]) for h in said["halves"] if h and _seconds(h[0]) < tb.SECONDS - 1]
        at, out["half_stated"] = (np.array(x) for x in zip(*halves))
        out["half_off"] = tb._off_ms(at, (true[1:] + true[:-1]) / 2)
    return out


def _why_s(said: dict) -> np.ndarray:
    """The seconds of the session each reason held, by its number."""
    at = [(Why.CARD, 0.0), *((why, _seconds(ns)) for why, ns in said["changes"]), (None, tb.SECONDS)]
    held = np.zeros(max(Why) + 1)
    for (why, start), (_, end) in zip(at, at[1:]):
        held[why] += end - start
    return held


def _commit() -> str:
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True).stdout.strip()


def _run(job) -> list[tuple[str, int, dict]]:
    """One simulated session, given to C++ once for each way of arriving, or for each of `CHOICES`."""
    name, make, seed, ways = job
    if isinstance(name, tuple):  # one of `after_a_break`'s: (its sort,)
        make = restless if name[0] == "restless" else juice(float(name[0]))
    script = make(tb.SECONDS, seed)
    body, pulse, breath = tb.drawn(script, seed)
    true = {Kind.BEAT: body.beats_s, Kind.BREATH_IN: body.breath_in_s, Kind.BREATH_OUT: body.breath_out_s}
    out = []
    for how in ways:
        judged, finders = {}, (tb.HEART, tb.BREATHS)
        if isinstance(how, tuple):
            finders = tuple(replace(s, after_break=how[1]) for s in (tb.HEART, replace(tb.BREATHS, slowest=float(how[2]))))
        for (channel, kinds), facts, settings, wrong in zip(KINDS.items(), (pulse, breath), finders, tb.wrong_ms(seed)):
            with tempfile.TemporaryDirectory() as folder:
                said = tb._cpp(Path(folder), channel, body.volts, body.gaps, facts, settings, block_frames=CARD_BLOCK,
                               late_ns=_late("even" if isinstance(how, tuple) else how, seed))
            for kind in kinds:
                judged[kind] = _judge(said, kind, true[kind], script) | {"why_s": _why_s(said), "wrong": wrong,
                                                                         "delay_error": facts.delay_error_ms}
        out.append(((name[0], how[0]) if isinstance(how, tuple) else name if how == "even" else how, seed, judged))
    return out


def _all(of: list[dict], key: str) -> np.ndarray:
    return np.concatenate([s[key] for s in of])


def _within(off, reach) -> float:
    return float((np.abs(off) <= reach).mean())


def _pct(x: float, digits: int = 1) -> str:
    return f"{100 * x:.{digits}f}"


def _p95(off) -> float:
    return float(np.percentile(np.abs(off), 95))


LIMITS = (("found, of those owed, %", "at least 95", lambda x: x >= tb.FOUND, min, lambda s, k: s["found"] / s["owed"]),
          ("false, of those sent, %", "at most 2", lambda x: x <= tb.FALSE, max, lambda s, k: s["false"] / s["sent"]),
          ("within 25 ms (beat), 100 ms (breath), %", "at least 95", lambda x: x >= tb.NEAR, min,
           lambda s, k: _within(s["off"], tb.WITHIN_MS[k])),
          ("within twice the stated error, %", "90 to 99", lambda x: tb.COVERED[0] <= x <= tb.COVERED[1], min,
           lambda s, k: _within(s["off"], 2 * s["stated"])))


def _together(of: list[dict]) -> dict:
    return {k: sum(s[k] for s in of) for k in ("true", "owed", "found", "found_all", "sent", "false")} | {
        k: _all(of, k) for k in ("off", "stated")}


def _limits(name: str, of: dict[Kind, list[dict]], missed: list[str]) -> list[str]:
    """All sessions of one sort together against the limits; in brackets the worst single one, and how many would miss by themselves."""
    lines = []
    for what, limit, holds, worst, value in LIMITS:
        cells = []
        for kind, sessions in of.items():
            x = value(_together(sessions), kind)
            if not holds(x):
                missed.append(f"{name}, {NAMES[kind].lower()}: {what.replace(', %', '')} {_pct(x, 2)} % (limit {limit} %)")
            alone = [value(s, kind) for s in sessions]
            cells.append(f"{'' if holds(x) else '**MISSED** '}{_pct(x, 2)} ({_pct(worst(alone))}; {sum(not holds(a) for a in alone)})")
        lines.append(f"| {name} | {what} | {limit} | " + " | ".join(cells) + " |")
    return lines


HEAD = ["| Sessions | | Limit | Beat | Breath in | Breath out |", "|---|---|---|---:|---:|---:|"]


def _rows(sorts, rows) -> list[str]:
    """A table with a line for each sort of session and each row's text."""
    return ["| Sessions | | Beat | Breath in | Breath out |", "|---|---|---:|---:|---:|"] + [
        f"| {name} | {what} | " + " | ".join(text(of[k], k) for k in Kind) + " |" for name, of in sorts for what, text in rows]


def _moved(even: list[dict], other: list[dict], how: str) -> str:
    """What the arrival alone does to the same events: a line of the table, for one kind. A clock that runs apart is taken off."""
    away = []
    for a, b in zip(even, other):
        assert len(a["times"]) == len(b["times"]) and np.array_equal(a["all_stated"], b["all_stated"])
        away.append((b["times"] - a["times"] * (1 + _ppm(how) / 1e6)) * 1000)
    away = np.concatenate(away)
    return f"{len(away)} | {away.mean():.2f} | {away.std():.2f} | {np.abs(away).max():.2f} | {int((np.abs(away) > 1).sum())}"


def found_tables(machine: str) -> list[str]:
    commit = _commit()
    ways = ("even", "uneven", "once", "uneven and once", "often", "card slow, uneven", "card fast, uneven")
    sorts = [("standard, the tests' seeds", simbody.standard, KNOWN, ("even",)), ("standard, new seeds", simbody.standard, NEW, ways),
             ("standard, unused seeds", simbody.standard, UNUSED, ("even",)),
             ("steady", steady, NEW, ("even",)), ("rising", rising, NEW, ("even",)), ("restless", restless, NEW, ("even",))]
    jobs = [(name, make, seed, how) for name, make, seeds, how in sorts for seed in seeds]
    jobs += [((sort,), None, seed, CHOICES) for sort in ("restless", *JUICE_S) for seed in (CHOSEN if sort == "restless" else NEW)]
    with ProcessPoolExecutor(3) as pool:
        done = [one for some in pool.map(_run, jobs) for one in some]
    by = {}
    for name, _, judged in done:
        for kind, said in judged.items():
            by.setdefault(name, {}).setdefault(kind, []).append(said)
    new = "standard, new seeds"
    even = [(name, by[name]) for name, *_ in sorts]
    missed: list[str] = []
    lines = [f"# Simulation: how well heartbeats and breaths are found, the tables ({datetime.date.today()})", "",
             f"Written by `tools/measure_body.py --found` at commit `{commit}` on {machine}. **Simulated signals: no sensor, no card and no "
             "animal.** What the numbers mean and what they cannot show: [the record](2026-12-26-beats-and-breaths.md).", "",
             f"C++'s `Body` on {len(KNOWN)} sessions of {tb.SECONDS / 60:g} minutes of each sort, a card of {tb.CARD.rate_hz:g} samples a "
             f"second, blocks of {BLOCK_MS} ms. Seeds {KNOWN[0]} to {KNOWN[-1]} are the tests', on which the settings were chosen; the new ones, "
             f"{NEW[0]} to {NEW[-1]}, were drawn for the first record and for all other sorts; the unused ones, {UNUSED[0]} to {UNUSED[-1]}, after every "
             "setting was fixed.", "",
             "## 1. Against the limits", "", "All sessions of a sort together; in brackets the worst single session, and how many of the "
             f"{len(NEW)} would miss the limit by themselves. For the stated error the worst is the lowest; a session with more than 99 % misses "
             "too. **The limits are set for the "
             "standard session**; the other sorts are held against the same ones to compare.", "", *HEAD]
    for name, of in even:
        lines += _limits(name, of, missed)
    at = len(lines)
    lines += ["", "## 2. How many there were, and what is not owed", "", *_rows(even, [
        ("true events", lambda of, k: f"{_together(of)['true']}"),
        ("of them owed", lambda of, k: f"{_together(of)['owed']}"),
        ("found, of ALL true ones, %; worst session", lambda of, k: f"{_pct(_together(of)['found_all'] / _together(of)['true'])}; "
         f"{_pct(min(s['found_all'] / s['true'] for s in of))}"),
        ("sent; of them false", lambda of, k: f"{_together(of)['sent']}; {_together(of)['false']}")])]
    lines += ["", "## 3. How far off, and what is said of it", "", "Told less true, ms. The sensors' own error, which is most of it, is in it.", "",
              *_rows(even, [
                  ("the middle one", lambda of, k: f"{np.median(_all(of, 'off')):+.1f}"),
                  ("95 % lie within", lambda of, k: f"{_p95(_all(of, 'off')):.1f}"),
                  ("the furthest", lambda of, k: f"{np.abs(_all(of, 'off')).max():.0f}"),
                  ("stated error, the middle one", lambda of, k: f"{np.median(_all(of, 'stated')):.1f}")])]
    lines += ["", "## 4. When it is known", "", "From the true foot to the arrival of the last sample that was needed, ms, the simulated sensor's own "
              f"delay included. Not in it: up to a block's length ({BLOCK_MS} ms here), the card's own delay, and the work.", "",
              *_rows(even, [("half are known within; 95 % within",
                             lambda of, k: f"{np.median(_all(of, 'known')):.0f}; {np.percentile(_all(of, 'known'), 95):.0f}")])]
    lines += ["", "## 5. Not measured", "", "Of the whole session, %, all sessions of a sort together, by the reason said. The breath's is one for both "
              "starts.", "", "| Sessions | Sensor | Not measured (worst session) | " + " | ".join(
                  w.name.lower() for w in Why if w is not Why.NONE) + " |", "|---|---|---:|" + "---:|" * (len(Why) - 1)]
    for name, of in even:
        for sensor, kind in (("pulse", Kind.BEAT), ("breath", Kind.BREATH_IN)):
            why = np.array([s["why_s"] for s in of[kind]]) / tb.SECONDS
            lines.append(f"| {name} | {sensor} | {_pct(1 - why[:, 0].mean())} ({_pct(1 - why[:, 0].min())}) | " + " | ".join(
                _pct(why[:, w].mean()) for w in Why if w is not Why.NONE) + " |")
    lines += ["", "## 6. The next one, foretold", "", "`next`: the first foot still to come when an event is found, against the nearest true one. `at(0.5)`: the "
              "moment half way between two feet, asked for when an event is found; it is not given for breaths out.", "", *_rows(even, [
                  ("`next`: 95 % lie within, ms", lambda of, k: f"{_p95(_all(of, 'next_off')):.0f}"),
                  ("its stated error, the middle one, ms", lambda of, k: f"{np.median(_all(of, 'next_stated')):.0f}"),
                  ("within twice the stated error, %; worst session", lambda of, k: f"{_pct(_within(_all(of, 'next_off'), 2 * _all(of, 'next_stated')))}; "
                   f"{_pct(min(_within(s['next_off'], 2 * s['next_stated']) for s in of))}"),
                  ("`at(0.5)`: 95 % lie within, ms; within twice the stated, %", lambda of, k: "–" if k is Kind.BREATH_OUT else
                   f"{_p95(_all(of, 'half_off')):.0f}; {_pct(_within(_all(of, 'half_off'), 2 * _all(of, 'half_stated')))}")])]

    def rests(times: float):
        """Coverage were the sensors' true delays wrong by `times` what they are in the simulation; ARITHMETIC on the same events."""
        def text(of, k):
            return _pct(float(np.concatenate([np.abs(s["off"] + (times - 1) * s["wrong"]) <= 2 * s["stated"] for s in of]).mean()))
        return text

    def noise_alone(of, k):
        return _pct(float(np.concatenate([np.abs(s["off"] - s["wrong"]) <= 2 * np.sqrt(np.maximum(s["stated"] ** 2 - s["delay_error"] ** 2, 0))
                                          for s in of]).mean()))
    lines += ["", "## 7. What the stated error stands on", "", "Within twice the stated error, %, worked out from the same events (ARITHMETIC): the simulated "
              "sensors' delays are wrong by as much as their files say (5 ms and 25 ms, one standard deviation, both ASSUMED).", "", *_rows([(new, by[new])], [
                  ("as simulated", rests(1)), ("were the delays exact, with the same stated error", rests(0)),
                  ("were they exact, and only the noise's part stated", noise_alone),
                  ("were they wrong by 1.5 times what the files say", rests(1.5)),
                  ("by twice what the files say", rests(2))])]
    lines += ["", "## 8. Blocks that arrive unevenly", "", f"The new standard sessions again. *Uneven*: each block late by an even chance of 0 to {LATE_MS:g} ms (ASSUMED). "
              f"*Once*: one block of the session late by {HELD_MS:g} ms, and those behind it at the same moment. The samples are "
              "placed by the card's own count, which the least late blocks tie to the program's clock.", "", *HEAD]
    for name, how in (("even", new), *((h, h) for h in ways[1:4])):
        lines += _limits(name, by[how], missed)
    arriving = [("even", by[new]), *((h, by[h]) for h in ways[1:4])]
    lines += ["", *_rows(arriving, [
        ("told less true: the middle one; 95 % within, ms", lambda of, k: f"{np.median(_all(of, 'off')):+.1f}; {_p95(_all(of, 'off')):.1f}"),
        ("stated error, the middle one, ms", lambda of, k: f"{np.median(_all(of, 'stated')):.2f}"),
        ("half are known within; 95 % within, ms", lambda of, k: f"{np.median(_all(of, 'known')):.0f}; {np.percentile(_all(of, 'known'), 95):.0f}"),
        ("`next`: 95 % within, ms; within twice the stated, %", lambda of, k: f"{_p95(_all(of, 'next_off')):.0f}; "
         f"{_pct(_within(_all(of, 'next_off'), 2 * _all(of, 'next_stated')))}")])]
    lines += ["", f"What the arrival alone moves, the same events told evenly and not. *Often*: one block about every {HELD_EVERY_S:g} s late by {HELD_MS:g} ms, "
              f"{sum(len(_held(seed)) for seed in NEW)} in all. *Card slow* and *fast*: its clock runs {APART_PPM} ppm behind or ahead of the program's, and the blocks are uneven; "
              "off is then from where the event truly was on the program's clock. No event was lost or added, and no stated error changed.", "",
              "| Sessions | | Events | Mean, ms | One standard deviation, ms | The most, ms | By over 1 ms |", "|---|---|---:|---:|---:|---:|---:|",
              *(f"| {how} | {NAMES[k]} | {_moved(by[new][k], by[how][k], how)} |" for how in ways[1:] for k in Kind)]
    lines += after_a_break(by)
    lines[at:at] = ["", "**Missed, in this section or section 8:**" + ("" if missed else " none."), *([""] if missed else []), *(f"- {m}" for m in missed)]
    return lines


def after_a_break(by) -> list[str]:
    def row(of: dict[Kind, list[dict]], kind: Kind) -> str:
        t = _together(of[kind])
        measured = np.mean([s["why_s"][Why.NONE] for s in of[kind]]) / tb.SECONDS
        return " | ".join([_pct(t["found_all"] / t["true"]), _pct(t["false"] / t["sent"], 2), _pct(measured),
                           _pct(sum(s["foretold"] for s in of[kind]) / t["true"])])

    lines = ["", "## 9. After a short break", "", f"What is sent first after a break of at most {tb.HEART.keep_s:g} s (`after_break`, 8 keeps nothing), the same sessions each time: the restless "
             f"ones of seeds {CHOSEN[0]} to {CHOSEN[-1]}, and the standard one of seeds {NEW[0]} to {NEW[-1]} with a drop of juice on the probe every so often. The tests' settings send "
             f"beats from the {tb.HEART.after_break}th and breaths from the {tb.BREATHS.after_break}nd, breath from {tb.BREATHS.slowest:g} a minute. Found and foretold are of ALL true ones; false is of those sent; "
             "measured is of the session.", "",
             "| Sessions | Sent | | Found, % | False, % | Measured, % | With a `next`, % |", "|---|---|---|---:|---:|---:|---:|"]
    for sort in ("restless", *JUICE_S):
        name = "restless" if sort == "restless" else f"juice every {sort} s"
        for choice, *_ in CHOICES:
            if sort != "restless" and choice not in (CHOICES[0][0], CHOICES[1][0], CHOICES[-1][0]):
                continue
            lines += [f"| {name} | {choice} | {NAMES[k]} | {row(by[sort, choice], k)} |" for k in Kind if sort == "restless" or k is not Kind.BEAT]
    return lines


# ---- The page's rates --------------------------------------------------------------------------------------------------

RATED = range(100, 120)  # seeds drawn for nothing else before
DROP_S = 12
RATE_SORTS = ("standard", f"a drop of juice every {DROP_S} s, no large movement")
ENOUGH = {"PULSE": (1, 3, 5), "BREATH": (1, 2, 3)}
CHOSEN_ENOUGH = {"PULSE": ENOUGH_BEATS, "BREATH": ENOUGH_BREATHS}


def drops_alone(seconds: float, seed: int) -> simbody.Script:
    script = juice(DROP_S)(seconds, seed)
    return replace(script, events=tuple(e for e in script.events if e.kind == "juice"))


def _event(e: list) -> Event:
    return Event(Kind(e[0]), e[1], _seconds(e[2]), e[4], _seconds(e[3]), e[7], None, None, e[9])


def _rate_session(job) -> dict[tuple[str, int], dict]:
    """One session: for each sensor and each number of intervals asked for, what its rates were worth."""
    sort, seed = job
    script = (simbody.standard if sort == RATE_SORTS[0] else drops_alone)(tb.SECONDS, seed)
    body, pulse, breath = tb.drawn(script, seed)
    out = {}
    for channel, facts, settings, kind, true in (("PULSE", pulse, tb.HEART, Kind.BEAT, body.beats_s),
                                                 ("BREATH", breath, tb.BREATHS, Kind.BREATH_IN, body.breath_in_s)):
        with tempfile.TemporaryDirectory() as folder:
            said = tb._cpp(Path(folder), channel, body.volts, body.gaps, facts, settings, block_frames=CARD_BLOCK)
        told = tr.by_ms([(Why(why), _seconds(ns)) for why, ns in said["changes"]], [_event(e) for e in said["events"]])
        for enough in ENOUGH[channel]:
            after, given = tr.followed(told, **{"enough_beats" if channel == "PULSE" else "enough_breaths": enough})
            if enough == CHOSEN_ENOUGH[channel]:  # these are C++'s own: at each block's end the same
                at = np.array([a for a, _ in after])
                for frame, *got in said["rates"]:
                    want = after[int(np.searchsorted(at, (frame + 1) * 1000 // round(tb.CARD.rate_hz) - 1, "right")) - 1][1]
                    assert got[:2] == [want.state, want.why] and np.allclose(got[2:] if got[2] else 0, [want.rate, want.rate_error] if want.rate else 0,
                                                                             rtol=1e-4), (channel, frame, got, want)
            truly = [(now, tr.true_rates(pairs, true, tb.REACH_S[kind])) for _, now, pairs in given]
            out[channel, enough] = {
                "median": [t is not None and abs(now.rate - t[1]) <= 2 * now.rate_error for now, t in truly],
                "mean": [t is not None and abs(now.rate - t[0]) <= 2 * now.rate_error for now, t in truly]} | _shown(told, after)
    return out


def _shown(told, after: list[tuple[int, PageRate]]) -> dict:
    """The seconds with a rate and those measured; and for each break that ended, how long until the first rate, s: none when the next
    break came before one."""
    ends = [*(a for a, _ in after[1:]), tb.SECONDS * 1000]
    shown = sum(end - at for (at, now), end in zip(after, ends) if now.rate is not None) / 1000
    waits, since, measured, was = [], None, 0.0, None
    for (at, changes, _), (_, now), end in zip(told, after, ends):
        for why, at_s in changes:
            if since is not None:
                waits.append(np.nan)  # the next break, and no rate yet
            since = at_s if why is Why.NONE else None
            was = why
        if since is not None and now.rate is not None:
            waits.append(at / 1000 - since)
            since = None
        measured += (end - at) / 1000 if was is Why.NONE else 0.0
    return {"shown_s": shown, "measured_s": measured, "waits": waits[1:]}  # the first is the session's start, no break's end


def rates_record(machine: str) -> list[str]:
    jobs = [(sort, seed) for sort in RATE_SORTS for seed in RATED]
    with ProcessPoolExecutor(3) as pool:
        done = list(pool.map(_rate_session, jobs))
    lines = [f"# Simulation: what the page's heart and breath rates are worth ({datetime.date.today()})", "",
             "**This is a simulation: invented waves, invented movement, random noise. No pulse clip, no breath probe, no acquisition card and no animal was "
             "involved.** It says how the rates of [the page message](../../contracts/page-message.md) (\"The rates\") behave if the simulation is right, "
             "and what asking for more intervals before the first rate would cost and give.", "",
             f"- **Made by** `tools/measure_body.py --rates` at commit `{_commit()}`, on {machine}.",
             f"- **What was run:** {len(RATED)} sessions of {tb.SECONDS / 60:g} minutes of each sort, seeds {RATED[0]} to {RATED[-1]}, with the sensors, the settings and the card of "
             f"`tests/test_body.py`, blocks of {BLOCK_MS} ms. The events are C++'s (`Body`); the rates are the Python reference's, and for the numbers chosen "
             "they were checked to be C++'s (`Rates`) at every block's end that told something.",
             "- **The sorts:** the standard session (large movement about once a minute, a drop of juice on the probe every 150 s); and the standard one's rates with no large movement "
             f"and a drop every {DROP_S} s, as in a task. A drop hides the breath for 5 s (ASSUMED); it does not touch the pulse.",
             "- **At least:** the intervals since measuring last began that a rate asks for. **The bold rows are what is built.**",
             "- **Within twice the error of the true median, or mean:** of the true intervals between the same found events, as a rate. An event that is no true one counts as not within.",
             "- **With a rate:** of the whole session, the start included. *Measured* is what the finder says is measured: no rate can be shown beyond it.",
             "- **After a break:** from the moment the finder says it is measured again, which it says with the first event it sends, to the first rate; the session's start is not one. "
             "*None*: the next break came first. A break after which the session ended before either is left out.", "",
             "| Sessions | Sensor | At least | Rates | Within, true median, % | Within, true mean, % | With a rate, % (measured) | Breaks | First rate: half within; 95 % within, s | None, % |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for sort in RATE_SORTS:
        of = [one for (name, _), one in zip(jobs, done) if name == sort]
        for channel, numbers in ENOUGH.items():
            for enough in numbers:
                here = [s[channel, enough] for s in of]
                median, mean, waits = (np.concatenate([np.asarray(s[k], float) for s in here]) for k in ("median", "mean", "waits"))
                came, whole = waits[~np.isnan(waits)], len(of) * tb.SECONDS
                bold = "**" if enough == CHOSEN_ENOUGH[channel] else ""
                cells = [sort, {"PULSE": "heart", "BREATH": "breath"}[channel], f"{enough}", f"{len(median)}", _pct(median.mean()), _pct(mean.mean()),
                         f"{_pct(sum(s['shown_s'] for s in here) / whole)} ({_pct(sum(s['measured_s'] for s in here) / whole)})", f"{len(waits)}",
                         f"{np.median(came):.1f}; {np.percentile(came, 95):.1f}" if len(came) else "–", _pct(np.isnan(waits).mean()) if len(waits) else "–"]
                lines.append("| " + " | ".join(f"{bold}{c}{bold}" for c in cells) + " |")
    return lines


# ---- Juice on the breath probe ------------------------------------------------------------------------------------------

WET_SEEDS, WET_S = range(120, 124), 240.0  # seeds drawn for nothing else before
QUIET_S = 60.0  # the drops begin after this, so that the finder knows the animal's breath, or at once. What is counted begins here either way
EVERY = ((3, False), (4, False), (4, True), (5, False), (8, False), (12, False), (20, False))  # seconds from drop to drop; unevenly
UNEVEN = 0.25  # each interval's own share more or less, by an even chance, where they are uneven
DRIES_S = (simbody.JUICE_DRY_S / 2, simbody.JUICE_DRY_S, 2 * simbody.JUICE_DRY_S)  # the drop's time constant
DRY = 5.0 / 1.5  # so many of them until the probe counts as dry: `simbody.standard`'s 5 s, when 4 % of a drop is left
BEGUN_MS = 50.0  # the begin arrives this long before the drop. ASSUMED
LINK = RewardSettings(1.0, silent_ms=3000, reward_most_ms=50_000)  # its `dry_ms` is each way's own
# How the finder is told: its name, `dry_ms` by what the probe takes (none: not told), how late the end comes, s, and whether lab time is known
TOLD = (("no link", None, 0, True), ("right", 1.0, 0, True), ("half", 0.5, 0, True), ("twice", 2.0, 0, True))
LATE = (("1 s late", 1.0, 1, True), ("10 s late", 1.0, 10, True), ("1 s late, no lab time", 1.0, 1, False), ("10 s late, no lab time", 1.0, 10, False))


def _wet_session(job) -> dict[str, np.ndarray]:
    """One session, by each way of telling: breaths sent, of them false, true ones, of them found, and the seconds measured."""
    dries_s, quiet, (every_s, uneven), seed = job
    simbody.JUICE_DRY_S = dries_s  # this worker's own; set anew by each job
    rng = np.random.default_rng([seed, 33])
    drops, t = [], (QUIET_S if quiet else 0.0) + float(rng.uniform(0.1, every_s))
    while t < WET_S - 1:
        drops.append(t)
        t += every_s * (float(rng.uniform(1 - UNEVEN, 1 + UNEVEN)) if uneven else 1.0)
    script = simbody.standard(WET_S, seed)
    events = [e for e in script.events if e.kind != "juice"] + [simbody.Event("juice", t, t + DRY * dries_s) for t in drops]
    body = tb._body(replace(script, events=tuple(events)), WET_S, seed)
    out = {}
    for name, dry, late_s, lab in TOLD + (LATE if quiet and dries_s == DRIES_S[1] else ()):
        more = {}
        if dry is not None:
            told = [(0.0, tw.none_yet())] + sorted(
                [(1000 * t - BEGUN_MS, tw.begins(0, i)) for i, t in enumerate(drops)]
                + [(1000 * (t + late_s), tw.ended(0, i, last_ms=1000 * t)) for i, t in enumerate(drops)], key=lambda one: one[0])
            told = tw.sent(*((at, replace(m, sequence=k)) for k, (at, m) in enumerate(told)), until_ms=1000 * WET_S)
            more["link"] = tw.as_link([(tb.START_NS + round(at * 1e6), m) for at, m in told], tw.LAB if lab else tw.NO_LAB,
                                      replace(LINK, dry_ms=1000 * dry * DRY * dries_s))
        with tempfile.TemporaryDirectory() as folder:
            said = tb._cpp(Path(folder), "BREATH", body.volts, body.gaps, tb.BREATH, tb.BREATHS, block_frames=CARD_BLOCK, **more)
        sent = found = owed = 0
        for kind, true in ((Kind.BREATH_IN, body.breath_in_s), (Kind.BREATH_OUT, body.breath_out_s)):
            times = np.array([_seconds(e[2]) for e in said["events"] if e[0] == kind])
            sent, owed = sent + int((times > QUIET_S).sum()), owed + int((true > QUIET_S).sum())
            found += sum(times[k] > QUIET_S for _, k in tb._pairs(true, times, tb.REACH_S[kind]))
        changes = [(why, max(_seconds(ns), QUIET_S)) for why, ns in said["changes"]] + [(None, WET_S)]
        measured = sum(b - a for (why, a), (_, b) in zip(changes, changes[1:]) if why == Why.NONE)
        out[name] = np.array([sent, sent - found, owed, found, measured])
    return out


def juice_tables(machine: str) -> list[str]:
    sorts = [(dries, True) for dries in DRIES_S] + [(DRIES_S[1], False)]
    jobs = [(*sort, every, seed) for sort in sorts for every in EVERY for seed in WET_SEEDS]
    with ProcessPoolExecutor(2) as pool:
        done = list(pool.map(_wet_session, jobs))
    of: dict = {}
    for (*which, _), one in zip(jobs, done):
        for name, counts in one.items():
            of[*which, name] = of.get((*which, name), 0) + counts
    whole_s = (WET_S - QUIET_S) * len(WET_SEEDS)

    def table(sort, ways) -> list[str]:
        rows = ["| A drop every | " + " | ".join(name for name, *_ in ways) + " |", "|---|" + "---:|" * len(ways)]
        for every in EVERY:
            cells = []
            for name, *_ in ways:
                sent, false, true, found, measured = of[*sort, every, name]
                cells.append(f"{false:.0f} of {sent:.0f}; {_pct(measured / whole_s)}; {_pct(found / true)}")
            rows.append(f"| {every[0]} s{', unevenly' if every[1] else ''} | " + " | ".join(cells) + " |")
        return rows

    lines = [f"# Simulation: breath with juice on the probe, the tables ({datetime.date.today()})", "",
             f"Written by `tools/measure_body.py --juice`, in the working tree of the commit that adds this file (on `{_commit()}`), on {machine}. **Simulated "
             "signals: no probe has been wetted yet.** What the numbers mean and what they cannot show: [the record](2026-12-27-juice.md).", "",
             "**Each cell: false breaths of those sent; time measured, %; breaths found, %.**", "",
             f"- **Each cell** is {len(WET_SEEDS)} sessions of {WET_S / 60:g} minutes, seeds {WET_SEEDS[0]} to {WET_SEEDS[-1]}, counted from {QUIET_S:g} s on: the standard session's breath and "
             f"movement, and a drop at every reward. *Unevenly*: each interval by up to {100 * UNEVEN:g} % more or less. C++'s `Rewards` and `Body`, blocks of {BLOCK_MS} ms, the settings of `tests/test_body.py`.",
             "- **False:** a breath in or out that was sent and has no true one of its kind within 300 ms, one for one, as in `tests/test_body.py`. **Found:** of ALL true breaths in and out.",
             f"- **The link:** no message lost; the begin arrives {BEGUN_MS:g} ms before the drop (ASSUMED), the end at the drop unless it says how late; one dose a reward; lab time exact, its errors said to be 0. "
             f"`dry_ms` *right* is what the simulated probe is given to dry, {DRY:.2f} times the drop's time constant, after which {100 * np.exp(-DRY):.0f} % of it is left.", ""]
    for k, (dries, quiet) in enumerate(sorts, 1):
        lines += [f"## {k}. A drop dries with {dries:g} s (`dry_ms` right: {1000 * DRY * dries:.0f}), the drops begin {f'after {QUIET_S:g} s of quiet' if quiet else 'at once'}", "",
                  *table((dries, quiet), TOLD), ""]
    return lines + [f"## 5. The end comes late: a drop dries with {DRIES_S[1]:g} s, `dry_ms` right, the drops begin after {QUIET_S:g} s of quiet", "",
                    "So long after the last dose, whose time it gives. *No lab time*: this program does not know lab time, and counts from the end's arrival.", "",
                    *table((DRIES_S[1], True), (TOLD[1], *LATE))]


# ---- How long it takes -----------------------------------------------------------------------------------------------


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--machine", required=True, help="the kind of machine, never its name")
    ask.add_argument("--found", action="store_true", help="what is found and how well, not how long it takes")
    ask.add_argument("--rates", action="store_true", help="what the page's rates are worth")
    ask.add_argument("--juice", action="store_true", help="breath with juice on the probe, and what knowing of it is worth")
    ask.add_argument("--runs", type=int, default=20)
    ask.add_argument("--out", type=Path, required=True)
    args = ask.parse_args()
    if args.found:
        args.out.write_text("\n".join(found_tables(args.machine)) + "\n")
        return
    if args.juice:
        args.out.write_text("\n".join(juice_tables(args.machine)) + "\n")
        return
    if args.rates:
        args.out.write_text("\n".join(rates_record(args.machine)) + "\n")
        return
    lines = [f"# Simulation: how long `Body` takes a block ({datetime.date.today()})", "",
             f"**Not the rig's: {args.machine}, in ordinary use, on simulated signals.** Written by `tools/measure_body.py --runs "
             f"{args.runs}` at commit `{_commit()}`: {SECONDS:g} s in blocks of {BLOCK_MS} ms, each block's shortest time of {args.runs} runs. It says what the "
             f"work takes, not how late a busy machine is. From {BREAK_S[0]:g} to {BREAK_S[1]:g} s the box says \"not measured\": a short break, after which the "
             "finders of before it work beside the new ones.", "",
             "| Sensor | Card, samples a second | Median block, µs | Longest block before the break, µs | It ends at, s | Longest after it, µs |",
             "|---|---:|---:|---:|---:|---:|"]
    for rate in (2000.0, 50_000.0):
        card = replace(tb.CARD, rate_hz=rate)
        body = tb._body(simbody.Script(events=(simbody.Event("sentinel", *BREAK_S),)), SECONDS, card=card)
        for channel, facts, settings in (("PULSE", tb.PULSE, tb.HEART), ("BREATH", tb.BREATH, tb.BREATHS)):
            with tempfile.TemporaryDirectory() as folder:
                took = np.min([tb._cpp(Path(folder), channel, body.volts, (), facts, settings, card,
                                       round(rate * BLOCK_MS / 1000))["block_ns"] for _ in range(args.runs)], axis=0) / 1000
            before, after = (took[: round(BREAK_S[0] * 1000 / BLOCK_MS)], took[round(BREAK_S[1] * 1000 / BLOCK_MS) :])
            lines.append(f"| {channel} | {rate:g} | {np.median(took):.1f} | {before.max():.1f} | "
                         f"{(before.argmax() + 1) * BLOCK_MS / 1000:.2f} | {after.max():.1f} |")
    lines += ["", "The longest before it is a start: the watched stretch, 667 ms of the pulse and 4000 of the breath with the tests' settings, is "
              "judged at once when it is whole, as the contract says."]
    args.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
