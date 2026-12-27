"""Whether juice may be on the breath probe, by wl-xcon's messages of rewards: the reference for `include/xspectator/rewards.hpp`
(`docs/contracts/beats-and-breaths.md`, "Juice on the breath probe").

`Rewards.message` takes each message with the program's time of its arrival and gives what held until it and what holds from it on;
`Rewards.at` says at any later moment what holds and since when. All of these answers, in order, are what `BodyRef`'s `rewards` and C++'s
`Body::reward` take. All times are whole ns of the program's clock.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from wl_xspectator.bodyref import Probe
from wl_xspectator.rewardmsg import UNKNOWN_ERROR, Message, State

OPEN_MOST = 8  # rewards begun and not ended that are kept apart
RUNS_MOST = 8  # runs of before the newest that are remembered, so as not to listen to them
MS_MOST = 1e9
EVER = -(2**63)  # since before anything


@dataclass(frozen=True)
class RewardSettings:
    """The rig's configuration's; no number here has a default."""

    dry_ms: float  # the probe is dry this long after the last juice
    silent_ms: float  # the link is not heard any more this long after its last message
    reward_most_ms: float  # no reward takes longer than this from its begin to its end

    def __post_init__(self):
        for name in ("dry_ms", "silent_ms", "reward_most_ms"):
            if not 0 < getattr(self, name) <= MS_MOST:  # nor NaN
                raise ValueError(f"{name}: is not above 0 and at most {MS_MOST:g}")


@dataclass(frozen=True)
class LabTime:
    """One moment on both clocks, as C++'s `bodymsg::LabTime`."""

    program_ns: int = 0
    lab_ns: int = 0  # 0 unknown
    error_ns: int = UNKNOWN_ERROR  # lab time's error, +- ns


@dataclass
class _Open:
    run: int
    reward: int
    begun_ns: int
    newest: bool = True  # no newer message has come: the sender still says that it goes on


class Rewards:
    def __init__(self, settings: RewardSettings):
        self._dry, self._silent, self._most = (math.floor(ms * 1e6 + 0.5) for ms in (
            settings.dry_ms, settings.silent_ms, settings.reward_most_ms))
        self._heard: int | None = None  # the last message's arrival, a copy's too
        self._silent_now = False  # it was found silent, and nothing came since
        self._newest: tuple[int, int] | None = None  # run and sequence
        self._runs_before: deque[int] = deque(maxlen=RUNS_MOST)  # those of the senders before this one, not listened to any more
        self._open: list[_Open] = []
        self._dry_at = EVER  # the juice of the rewards that have ended is dry
        self._changed = EVER  # when a message, a silence or the clock last changed what holds: no answer reaches back over it

    def message(self, m: Message, arrived_ns: int, lab: LabTime, give: Callable[[tuple[Probe, int]], object]) -> None:
        """The next message, one that `rewardmsg.decode` took, in the order of arrival. `give` gets what held until it, and then what
        holds from it on: both are for the finder, since a wet stretch may begin and end between two blocks."""
        before = self.at(arrived_ns)
        give(before)
        if m.run not in self._runs_before:  # else not even alive: what the newer sender does is not known by it
            self._take(m, arrived_ns, lab)
            self._heard, self._silent_now = arrived_ns, False
            if self._held(arrived_ns)[0] is not before[0]:
                self._changed = arrived_ns
        give(self.at(arrived_ns))

    def _take(self, m: Message, arrived_ns: int, lab: LabTime) -> None:
        its = next((o for o in self._open if (o.run, o.reward) == (m.run, m.reward)), None)
        if self._newest is None or self._newest[0] != m.run or m.sequence > self._newest[1]:
            if self._newest is not None and self._newest[0] != m.run:
                self._runs_before.append(self._newest[0])
            self._newest = (m.run, m.sequence)
            for o in self._open:
                o.newest = False
        elif m.state is not State.ENDED or its is None:  # a copy, or an older one that says nothing new
            return
        if m.state is State.BEGINS and its is not None:
            its.newest = True
        elif m.state is State.BEGINS:
            if len(self._open) == OPEN_MOST:  # the oldest is no longer kept apart: wet for as long as it could be
                self._dry_at = max(self._dry_at, self._open.pop(0).begun_ns + self._most + self._dry)
            self._open.append(_Open(m.run, m.reward, arrived_ns))
        elif m.state is State.ENDED:
            if its is not None:
                self._open.remove(its)
            self._dry_at = max(self._dry_at, arrived_ns)
            if m.given or m.unsure:
                self._dry_at = max(self._dry_at, self._last_juice(m, arrived_ns, lab, its) + self._dry)

    @staticmethod
    def _last_juice(m: Message, arrived_ns: int, lab: LabTime, its: _Open | None) -> int:
        """When the last juice of a reward that has ended came, at the latest."""
        if m.unsure or not m.last_dose_lab_ns or not lab.lab_ns or UNKNOWN_ERROR in (m.lab_error_ns, lab.error_ns):
            return arrived_ns
        at = lab.program_ns + (m.last_dose_lab_ns - lab.lab_ns) + m.lab_error_ns + lab.error_ns
        return min(max(at, its.begun_ns if its else EVER), arrived_ns)

    def _set_back(self, now_ns: int) -> None:
        """The times start again: as it was at the last message, so it is taken to be at `now_ns`. How long that is ago nobody knows, so
        what was wet or open then lasts from now on as long as it would have from then on, at the most."""
        for o in self._open:
            o.begun_ns += now_ns - self._heard
        self._dry_at = self._dry_at + now_ns - self._heard if self._dry_at > self._heard else EVER
        self._heard = self._changed = now_ns

    def at(self, now_ns: int) -> tuple[Probe, int]:
        """What holds at `now_ns`, and since when: never later than `now_ns`. A time before the last message's arrival says that the
        program's clock was set back: what held then is taken to hold from `now_ns` on."""
        if self._heard is None:
            return Probe.UNKNOWN, EVER
        if now_ns < self._heard:
            self._set_back(now_ns)
        if not self._silent_now and now_ns - self._heard >= self._silent:
            self._silent_now, self._changed = True, self._heard + self._silent
        return (Probe.UNKNOWN, min(self._changed, now_ns)) if self._silent_now else self._held(now_ns)

    def _held(self, now_ns: int) -> tuple[Probe, int]:
        """What holds while the link is heard."""
        # What was begun and never ended: once something newer came, its juice is dry when that of the longest reward would be
        open_ = [o for o in self._open if o.newest or now_ns - o.begun_ns < self._most + self._dry]
        if now_ns < self._dry_at or any(now_ns - o.begun_ns < self._most for o in open_):
            state, since = Probe.WET, EVER
        elif open_:
            state, since = Probe.UNKNOWN, max(self._dry_at, *(o.begun_ns + self._most for o in open_))
        else:
            state, since = Probe.DRY, max([self._dry_at, *(o.begun_ns + self._most + self._dry for o in self._open)])
        return state, min(max(since, self._changed), now_ns)
