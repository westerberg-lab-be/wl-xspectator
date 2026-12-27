"""Whether juice may be on the breath probe, by wl-xcon's messages of rewards: the reference for `include/xspectator/rewards.hpp`
(`docs/contracts/beats-and-breaths.md`, "Juice on the breath probe").

`Rewards.message` takes each message with the program's time of its arrival, `Rewards.at` says at any later moment what holds and since
when, which is what `BodyRef`'s `rewards` and C++'s `Body::reward` take. All times are whole ns of the program's clock.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from wl_xspectator.bodyref import Probe
from wl_xspectator.rewardmsg import Message, State

OPEN_MOST = 8  # rewards begun and not ended that are kept apart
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
        self._again = EVER  # since when the link is heard without a silence
        self._newest: tuple[int, int] | None = None  # run and sequence
        self._open: list[_Open] = []
        self._dry_at = EVER  # the juice of the rewards that have ended is dry
        self._wet_since = EVER

    def message(self, m: Message, arrived_ns: int, lab: LabTime) -> None:
        """The next message, one that `rewardmsg.decode` took, in the order of arrival."""
        before = self.at(arrived_ns)[0]
        if self._heard is None or arrived_ns - self._heard >= self._silent:
            self._again = arrived_ns
        self._heard = arrived_ns
        self._take(m, arrived_ns, lab)
        if before is not Probe.WET and self.at(arrived_ns)[0] is Probe.WET:
            self._wet_since = arrived_ns

    def _take(self, m: Message, arrived_ns: int, lab: LabTime) -> None:
        ends = [o for o in self._open if m.state is State.ENDED and (o.run, o.reward) == (m.run, m.reward)]
        if self._newest is None or self._newest[0] != m.run or m.sequence > self._newest[1]:
            self._newest = (m.run, m.sequence)
            for o in self._open:
                o.newest = False
        elif not ends:  # a copy, or an older one that says nothing new
            return
        if m.state is State.BEGINS:
            if len(self._open) == OPEN_MOST:  # the oldest is no longer kept apart: wet for as long as it could be
                self._dry_at = max(self._dry_at, self._open.pop(0).begun_ns + self._most + self._dry)
            self._open.append(_Open(m.run, m.reward, arrived_ns))
        elif m.state is State.ENDED:
            self._open = [o for o in self._open if o not in ends]
            last_ns = arrived_ns - self._dry  # no juice: dry now
            if m.given or m.unsure:
                last_ns = arrived_ns
                if not m.unsure and m.last_dose_lab_ns and lab.lab_ns:
                    last_ns = min(last_ns, lab.program_ns + (m.last_dose_lab_ns - lab.lab_ns))
            self._dry_at = max(self._dry_at, arrived_ns, last_ns + self._dry)

    def at(self, now_ns: int) -> tuple[Probe, int]:
        """What holds at `now_ns`, no earlier than the last message's arrival, and since when: never later than `now_ns`."""
        if self._heard is None:
            return Probe.UNKNOWN, EVER
        if now_ns - self._heard >= self._silent:
            return Probe.UNKNOWN, self._heard + self._silent
        # What was begun and never ended: once something newer came, its juice is dry when that of the longest reward would be
        open_ = [o for o in self._open if o.newest or now_ns - o.begun_ns < self._most + self._dry]
        if now_ns < self._dry_at or any(now_ns - o.begun_ns < self._most for o in open_):
            state, since = Probe.WET, self._wet_since
        elif open_:
            state, since = Probe.UNKNOWN, max(self._dry_at, *(o.begun_ns + self._most for o in open_))
        else:
            state, since = Probe.DRY, max([self._dry_at, *(o.begun_ns + self._most + self._dry for o in self._open)])
        return state, min(max(since, self._again), now_ns)
