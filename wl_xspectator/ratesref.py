"""The newest heart rate, or breathing rate, of the page message's `body` (`docs/contracts/page-message.md`, "The rates"): the
reference and the judge of `include/xspectator/rates.hpp`. One `Rates` for each sensor.

Told as `Body` gives them: the changes of a block, then its events. `bodyref` lists its own for a whole session; told
millisecond by millisecond, or any longer stretch at once, the rate at the end of a stretch is the same.
"""

from __future__ import annotations

import math
import statistics
from collections import deque

from wl_xspectator.bodyref import Event, Kind, Why
from wl_xspectator.pagemsg import PageRate, State

INTERVALS = 5  # a rate is the median of the last ones, at most this many
# None until so many came: one missed beat doubles an interval, and a median of three forgives one; a missed breath is told by the
# finder (`one_missed`). The choice, measured: docs/measurements/simulation/2026-12-27-rates.md.
ENOUGH_BEATS, ENOUGH_BREATHS = 3, 1


class Rates:
    """The intervals are its own, between the events it was given since measuring last began. An event's `period_ms` is not used:
    after a short break the finder's holds intervals of before it."""

    def __init__(self, enough_beats: int = ENOUGH_BEATS, enough_breaths: int = ENOUGH_BREATHS) -> None:
        self.enough = {Kind.BEAT: enough_beats, Kind.BREATH_IN: enough_breaths}
        self.why = Why.CARD  # nothing has come
        self.since_s = 0.0  # when `why` was said
        self.begun = False  # an event was found since then
        self.last_s: float | None = None  # the newest beat, or breath in, since then
        self.missed = False  # a breath in was missed after it
        self.intervals_ms: deque[float] = deque(maxlen=INTERVALS)
        self.rate: tuple[float, float] | None = None

    def change(self, why: Why, at_s: float) -> None:
        """From `at_s` on `why` holds: whatever it is, the rate and the intervals of before are gone."""
        self.why, self.since_s, self.begun, self.rate = why, at_s, False, None
        self.last_s, self.missed = None, False
        self.intervals_ms.clear()

    def event(self, event: Event) -> None:
        # An event of the same block as the change, found before it, is of before the break. Once one was found after it,
        # all are: their times are not asked again, since the card's clock may be set back.
        if self.why is not Why.NONE or not (self.begun or event.found_s >= self.since_s):
            return
        self.begun = True
        if event.kind is Kind.BREATH_OUT:  # it gives no interval, but knows of a breath in missed before it
            self.missed = self.missed or event.one_missed
            return
        # What a breath in says was missed is a breath out: from breath in to breath in is whole. A clock set back makes no interval.
        if self.last_s is not None and not self.missed and event.time_s > self.last_s:
            self.intervals_ms.append((event.time_s - self.last_s) * 1000)
        self.last_s, self.missed = event.time_s, False
        if len(self.intervals_ms) < self.enough[event.kind]:
            return
        period_ms = statistics.median(self.intervals_ms)
        rate = 60000.0 / period_ms
        self.rate = rate, rate * math.sqrt(2.0) * event.error_ms / period_ms

    def now(self) -> PageRate:
        if self.rate is not None:
            return PageRate(State.OFF, Why.NONE, *self.rate)
        return PageRate(State.NOT_MEASURED, self.why or Why.STARTING, None, None)
