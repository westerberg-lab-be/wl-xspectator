"""The newest heart rate, or breathing rate, of the page message's `body` (`docs/contracts/page-message.md`, "The rates"): the
reference and the judge of `include/xspectator/rates.hpp`. One `Rates` for each sensor.

Told as `Body` gives them: the changes of a block, then its events. `bodyref` lists its own for a whole session; told
millisecond by millisecond, or any longer stretch at once, the rate at the end of a stretch is the same.
"""

from __future__ import annotations

import math

from wl_xspectator.bodyref import Event, Kind, Why
from wl_xspectator.pagemsg import PageRate, State


class Rates:
    def __init__(self) -> None:
        self.why = Why.CARD  # nothing has come
        self.since_s = 0.0  # when `why` was said
        self.begun = False  # an event was found since then
        self.rate: tuple[float, float] | None = None

    def change(self, why: Why, at_s: float) -> None:
        """From `at_s` on `why` holds: whatever it is, the rate of before is gone."""
        self.why, self.since_s, self.begun, self.rate = why, at_s, False, None

    def event(self, event: Event) -> None:
        # An event of the same block as the change, found before it, is of before the break. Once one was found after it,
        # all are: their times are not asked again, since the card's clock may be set back.
        if self.why is not Why.NONE or not (self.begun or event.found_s >= self.since_s):
            return
        self.begun = True
        if event.kind is Kind.BREATH_OUT:  # each kind has its own period
            return
        rate = 60000.0 / event.period_ms
        self.rate = rate, rate * math.sqrt(2.0) * event.error_ms / event.period_ms

    def now(self) -> PageRate:
        if self.rate is not None:
            return PageRate(State.OFF, Why.NONE, *self.rate)
        return PageRate(State.NOT_MEASURED, self.why or Why.STARTING, None, None)
