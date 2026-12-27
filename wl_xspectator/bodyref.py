"""Heartbeats and breaths, the slow reference (`docs/contracts/beats-and-breaths.md`): a sensor's file, the test for the box's
time code, the filter that undoes a sensor's circuit, and the finder that marks each beat and each start of a breath in and
out. The C++ must give the same events and spans.

`find(volts, rate_hz, facts, settings, barcode, gaps, rewards)` gives the events, `spans(...)` what was measured and what not, and why.
Everything is judged in the order of the samples, from fixed buffers, so that it can be done live.
"""

from __future__ import annotations

import math
import tomllib
from collections import deque
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

import numpy as np

# ---- A sensor's file ------------------------------------------------------------------------------------------------

_NUMBERS = ("gain", "delay_ms", "delay_error_ms", "band_low_hz", "band_high_hz", "volts_low", "volts_high")
_LISTS = ("zeros_hz", "poles_hz")
_KEYS = ("name", *_NUMBERS, *_LISTS)
_OUT = ("delay_out_ms", "delay_out_error_ms")  # with pole_pairs_hz, what may be left out


class SensorError(ValueError):
    """A sensor's file that cannot be used. The message starts with the file; `key` names the key."""

    def __init__(self, message: str, key: str = ""):
        super().__init__(message)
        self.key = key


@dataclass(frozen=True)
class SensorFacts:
    name: str
    gain: float
    zeros_hz: tuple[float, ...]
    poles_hz: tuple[float, ...]
    delay_ms: float
    delay_error_ms: float
    band_low_hz: float
    band_high_hz: float
    volts_low: float
    volts_high: float
    pole_pairs_hz: tuple[tuple[float, float], ...] = ()  # (real, imaginary), each standing for the pair
    delay_out_ms: float | None = None  # a breath out's own; none: that of a breath in
    delay_out_error_ms: float | None = None


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def load_sensor(path: str | Path) -> SensorFacts:
    """`sensors/<name>.toml`. Raises SensorError naming the file and the key."""

    def fail(key, why):
        raise SensorError(f"{path}: {key}: {why}", key)

    try:
        values = tomllib.loads(Path(path).read_bytes().decode())
    except (OSError, UnicodeDecodeError):
        raise SensorError(f"{path}: cannot be read") from None
    except tomllib.TOMLDecodeError as e:
        raise SensorError(f"{path}: cannot be read as TOML: {e}") from None
    for key in _KEYS:
        if key not in values:
            fail(key, "is missing")
    for key in sorted(values):
        if key not in (*_KEYS, *_OUT, "pole_pairs_hz"):
            fail(key, "is unknown")
    if not isinstance(values["name"], str) or not values["name"]:
        fail("name", "is not a name")
    for key in (*_NUMBERS, *(key for key in _OUT if key in values)):
        if not _number(values[key]) or values[key] < 0:
            fail(key, "is not a number, 0 or more")
    for key in ("gain", "delay_error_ms", "delay_out_error_ms"):
        if values.get(key) == 0:
            fail(key, "is not above 0")
    for key in _LISTS:
        if not isinstance(values[key], list) or not all(_number(v) and v >= 0 for v in values[key]):
            fail(key, "is not a list of numbers, 0 or more")
    if 0 in values["poles_hz"]:
        fail("poles_hz", "has a pole at 0 Hz: its output would never settle")
    pairs = values.get("pole_pairs_hz", [])
    if not isinstance(pairs, list) or not all(isinstance(p, list) and len(p) == 2 and all(map(_number, p)) and p[0] < 0 < p[1]
                                              for p in pairs):
        fail("pole_pairs_hz", "is not a list of [real below 0, imaginary above 0]")
    if not values["band_low_hz"] < values["band_high_hz"]:
        fail("band_high_hz", "is not above band_low_hz")
    if not values["volts_low"] < values["volts_high"]:
        fail("volts_high", "is not above volts_low")
    return SensorFacts(values["name"], *(float(values[k]) for k in ("gain",)),
                       *(tuple(map(float, values[k])) for k in _LISTS),
                       *(float(values[k]) for k in _NUMBERS[1:]), tuple((float(a), float(b)) for a, b in pairs),
                       *(float(values[k]) if k in values else None for k in _OUT))


def response(facts: SensorFacts, hz) -> np.ndarray:
    """The circuit's response at each of `hz`, volts for one unit of what the sensor feels."""
    f = np.asarray(hz, float)
    h = np.full(f.shape, facts.gain, complex)
    for z in facts.zeros_hz:
        h = h * (1j * f if z == 0 else 1 + 1j * f / z)
    for p in facts.poles_hz:
        h = h / (1 + 1j * f / p)
    for a, b in facts.pole_pairs_hz:
        size = a * a + b * b
        h = h / (1 - f * f / size - 2j * a * f / size)
    return h


# ---- The time code --------------------------------------------------------------------------------------------------

BARCODE_SWING_V = 1.0


class BarcodeAlive:
    """Whether a time code is running on a line, as C++'s `BarcodeAlive` says it."""

    def __init__(self, rate_hz: float, quiet_ms: float):
        for name, value in (("rate_hz", rate_hz), ("quiet_ms", quiet_ms)):
            if not (math.isfinite(value) and value > 0):
                raise ValueError(f"{name}: is not above 0")
        self._quiet = math.ceil(quiet_ms * rate_hz / 1000)
        self._since = 0
        self._low = self._high = self._last = 0.0
        self._started = False
        self.alive = False

    def block(self, volts) -> np.ndarray:
        """The line's next samples; whether the code was alive as of each."""
        out = np.zeros(len(volts), bool)
        quiet, since, alive, started = self._quiet, self._since, self.alive, self._started
        low, high, last = self._low, self._high, self._last
        for i, v in enumerate(np.asarray(volts, np.float32).astype(np.float64).tolist()):
            crossed = False
            if math.isfinite(v):
                if not started:
                    low = high = last = v
                    started = True
                if v < low:
                    low = v
                if v > high:
                    high = v
                middle = (low + high) / 2
                crossed = high - low >= BARCODE_SWING_V and (last > middle) != (v > middle)
                last = v
            if crossed:
                alive, since = True, 0
            else:
                since += 1
                if since >= quiet:
                    alive, since = False, 0
                    low = high = last
            out[i] = alive
        self._since, self.alive, self._started = since, alive, started
        self._low, self._high, self._last = low, high, last
        return out


# ---- Undoing the circuit --------------------------------------------------------------------------------------------

STEP_HZ = 1000  # the samples are averaged down to this many a second
BACK_STEP, BACK_MOST = 50, 2000  # how far back the filter looks is a multiple of the first and at most the second
UNDONE_WITHIN = 0.05
CORNER_BELOW = 0.25  # nearer the band, the early slow waves would move a slow heart's foot
CALM = 0.01  # how much the filter's own size counts beside its fit, so that it makes little of noise


def target(facts: SensorFacts, hz) -> np.ndarray:
    """What circuit and filter are to give together. Above the band it goes smoothly to 0 at twice the band's upper edge, with
    no delay. Below it, it is a plain causal high-pass whose corner is a `CORNER_BELOW` of the band's lower edge: slow
    waves come early, which lets the filter do without a long look ahead. A band from 0 Hz has nothing below it."""
    f = np.asarray(hz, float)
    low, high = CORNER_BELOW * facts.band_low_hz, facts.band_high_hz
    t = np.where(f >= 2 * high, 0.0, np.where(f > high, (1 + np.cos(np.pi * (f - high) / high)) / 2, 1.0)).astype(complex)
    return t * (1j * f / (low + 1j * f)) if low > 0 else t


def _fit(facts: SensorFacts, ahead: int, back: int) -> tuple[np.ndarray, float]:
    """The filter that looks `ahead` samples ahead and `back` back, and the most it misses the target by within the band."""
    m = np.arange(-ahead, back + 1)
    window = np.cos(np.pi * m / (2 * (np.where(m < 0, ahead, back) + 1))) ** 2
    step = STEP_HZ / (ahead + back + 2)  # Hz between the waves the filter is made of
    k = np.arange(math.ceil(2 * facts.band_high_hz / step) + 1)
    angle = 2 * np.pi * np.outer(m, k) * step / STEP_HZ
    made = window[:, None] * np.hstack([np.cos(angle), np.sin(angle[:, 1:])])
    grid = np.arange(math.ceil(8 * facts.band_high_hz / step) + 1) * step / 2
    h = response(facts, grid)
    each = np.exp(-2j * np.pi * np.outer(grid, m) / STEP_HZ) @ made
    weight = np.abs(h) ** 2
    weight = weight + CALM**2 * weight.max()
    square = (each.conj().T @ (weight[:, None] * each)).real
    square[np.diag_indices(len(square))] += 1e-12 * np.trace(square)
    filter_ = made @ np.linalg.solve(square, (each.conj().T @ (h.conj() * target(facts, grid))).real)
    f = facts.band_low_hz + (facts.band_high_hz - facts.band_low_hz) * np.arange(401) / 400
    got = np.exp(-2j * np.pi * np.outer(f, m) / STEP_HZ) @ filter_ * response(facts, f)
    return filter_, float(np.abs(got - target(facts, f)).max())


def undo(facts: SensorFacts, wait_ms: float) -> tuple[np.ndarray, int]:
    """The filter that undoes the sensor's circuit and how many samples it looks ahead: the one that looks back the least of those
    that do it within `UNDONE_WITHIN` over the band. Raises SensorError when none does."""
    if facts.zeros_hz.count(0) > (facts.band_low_hz > 0):
        raise SensorError(f"{facts.name}: band_low_hz: the circuit passes nothing at 0 Hz, which cannot be undone in this band",
                          "band_low_hz")
    if 2 * facts.band_high_hz > STEP_HZ / 2:
        raise SensorError(f"{facts.name}: band_high_hz: is above {STEP_HZ / 4:g} Hz, too high for {STEP_HZ} samples a second",
                          "band_high_hz")
    ahead = math.ceil(wait_ms * STEP_HZ / 1000)
    for back in range(BACK_STEP, BACK_MOST + 1, BACK_STEP):
        filter_, missed = _fit(facts, ahead, back)
        if missed <= UNDONE_WITHIN:
            return filter_, ahead
    raise SensorError(f"{facts.name}: band_high_hz: the circuit cannot be undone within {UNDONE_WITHIN:.0%} over its band, "
                      f"looking {ahead} ms ahead", "band_high_hz")


# ---- Finding beats and breaths --------------------------------------------------------------------------------------

NOT_MEASURED_V = -4.90
AFTER_BREAK_LEAST = 2  # one alone has no interval to be judged by
SETTLE = 1000  # samples from the start before the card's clock is believed; only blocks can say that it no longer is
LAST = 8  # rises, intervals and quiet stretches that count; events before the first is sent
OUTSIDE = 3  # this many of the last eight intervals outside the allowed rates are `unsteady`
PERIODS = 5  # the prediction's step is the median of this many intervals
MISSES = 10  # the prediction's error is over this many
AHEAD = 24  # the most beats ahead that a moment is predicted
SLOWEST_LEAST, FASTEST_MOST, MS_MOST = 1, 1000, 2000  # what bounds every buffer: rates a minute, and the settings in ms
CORNER = 0.25  # a breath in sets in where the slope was last at most this share of its steepest


class Kind(IntEnum):
    BEAT = 1
    BREATH_IN = 2
    BREATH_OUT = 3


class Why(IntEnum):
    NONE = 0
    CARD = 1
    SENTINEL = 2
    NO_BARCODE = 3
    FLAT = 4
    CLIPPED = 5
    UNSTEADY = 6
    STARTING = 7
    # 8 is the page message's own "no data". The next two are the breath probe's alone.
    REWARD = 9  # juice was given, and the probe is not dry
    REWARDS_UNKNOWN = 10  # the reward link is set up, and not heard


#: What only the breath probe can say.
BREATH_ONLY = frozenset({Why.REWARD, Why.REWARDS_UNKNOWN})


class Probe(IntEnum):
    """Whether juice may be on the breath probe. A rig without the reward link never says anything: DRY."""

    DRY = 0
    WET = 1
    UNKNOWN = 2


@dataclass(frozen=True)
class Settings:
    """What the console sets for one sensor; no number here has a default."""

    kinds: tuple[Kind, ...]  # (BEAT,) or (BREATH_IN, BREATH_OUT)
    slowest: float  # a minute
    fastest: float  # a minute
    rise_least: float  # a smaller rise is none, in the sensor's units
    jump: float  # further outside the usual lows and highs than this many usual rises is no pulse and no breath
    quiet_ms: float  # the stretch before a foot whose noise is measured
    barcode_quiet_ms: float
    wait_ms: float  # how far ahead the filter looks: everything is told this much later
    keep_s: float  # what was usual is kept over a break this long; 0: over none
    after_break: int  # after such a break, which event in line with what was usual is the first sent; 8: nothing is kept

    def __post_init__(self):
        if self.kinds not in ((Kind.BEAT,), (Kind.BREATH_IN, Kind.BREATH_OUT)):
            raise ValueError("kinds: are not a beat alone, or a breath in and out")
        for name in ("slowest", "fastest", "rise_least", "jump", "quiet_ms", "barcode_quiet_ms", "wait_ms"):
            if not (math.isfinite(getattr(self, name)) and getattr(self, name) > 0):
                raise ValueError(f"{name}: is not above 0")
        if not (math.isfinite(self.keep_s) and self.keep_s >= 0):
            raise ValueError("keep_s: is not 0 or more")
        if type(self.after_break) is not int or not AFTER_BREAK_LEAST <= self.after_break <= LAST:
            raise ValueError(f"after_break: is not a whole number from {AFTER_BREAK_LEAST} to {LAST}")
        if not self.slowest < self.fastest:
            raise ValueError("fastest: is not above slowest")
        if self.slowest < SLOWEST_LEAST:
            raise ValueError(f"slowest: is below {SLOWEST_LEAST} a minute")
        if self.fastest > FASTEST_MOST:
            raise ValueError(f"fastest: is above {FASTEST_MOST} a minute")
        for name in ("barcode_quiet_ms", "wait_ms"):
            if getattr(self, name) > MS_MOST:
                raise ValueError(f"{name}: is above {MS_MOST}")
        if self.quiet_ms > self.shortest:  # or eight events could have no noise to state an error from
            raise ValueError("quiet_ms: is longer than the shortest interval")

    @property
    def longest(self) -> int:
        """Samples between two at the slowest rate."""
        return math.ceil(60 * STEP_HZ / self.slowest)

    @property
    def shortest(self) -> int:
        return math.floor(60 * STEP_HZ / self.fastest)


@dataclass(frozen=True)
class Predicted:
    time_s: float
    error_ms: float


@dataclass(frozen=True)
class Event:
    kind: Kind
    number: int  # of its kind, from 0
    time_s: float
    error_ms: float
    found_s: float  # the time of the last sample it took to find it
    period_ms: float  # the median of the last five intervals
    next_s: float | None  # none until ten predictions were judged
    next_error_ms: float | None
    one_missed: bool


@dataclass(frozen=True)
class Span:
    """What was said while the samples from `start_s` to before `end_s` came in (NONE: measured; of no length when the
    millisecond of an event also ended the measuring)."""

    start_s: float
    end_s: float
    why: Why


class _Rises:
    """One kind's finder: the feet of the rises of `sign` times the signal, since the last gap."""

    def __init__(self, kind: Kind, settings: Settings, first: int, low: float, high: float):
        """The signal's range over the longest interval, which has just passed, stands in for the usual rise."""
        self.kind, self.s = kind, settings
        self.sign = -1.0 if kind is Kind.BREATH_IN else 1.0
        self.quiet = max(2, math.ceil(settings.quiet_ms * STEP_HZ / 1000))
        self.rises, self.lows, self.tops = deque(maxlen=LAST), deque(maxlen=LAST), deque(maxlen=LAST)
        self.outside, self.noises = deque(maxlen=LAST), deque(maxlen=LAST)
        self.intervals = deque(maxlen=PERIODS)
        self.feet = deque(maxlen=MISSES + AHEAD + 2)  # (foot, the median interval as of it, its run)
        self.run = 0  # feet of one run follow each other without a break
        self.count = 0
        self.counted_at = first
        self.stretch, self.first, self.usual_slope = None, first, math.inf
        self.least = max(settings.rise_least, (high - low) / 2)
        self.floor, self.ceiling = -math.inf, math.inf
        self.low, self.lowest, self.slope, self.steep, self.there = math.inf, first, 0.0, first, 0.0
        self.top = None  # the highest since a rise was found, until the signal has fallen from it; none while one is sought
        self.kept = True

    def again(self, first: int) -> None:
        """Afresh from the sample `first`, but judged by what was usual before. The feet of before stay: what was foretold from
        them, and came before the break, still says how well this one is foretold."""
        self.outside.clear()
        self.run += 1
        self.count, self.counted_at, self.stretch, self.first = 0, first, None, first
        self.low, self.lowest, self.slope, self.steep, self.there = math.inf, first, 0.0, first, 0.0
        self.top, self.kept = None, True

    def step(self, y, n: int) -> str | None:
        """The sample n of the signal. What it completed: a "rise", one too "early", a "jump", or nothing."""
        v = self.sign * y[n]
        if v < self.floor or v > self.ceiling:
            return "jump"
        if self.top is not None:
            self.top = max(self.top, v)
            if self.top - v <= self.least:
                return None
            if self.kept:
                self._usual(self.low, self.top)
            self.top, self.low, self.slope, self.lowest = None, v, 0.0, n
            return None
        if v < self.low:
            self.low, self.slope, self.lowest = v, 0.0, n
            return None
        if n - 2 < self.first:
            return None
        slope = (v - self.sign * y[n - 2]) / 2
        if slope > self.slope:
            self.slope, self.steep, self.there = slope, n - 1, self.sign * y[n - 1]
        if v - self.low <= self.least or slope >= self.slope / 2 or self.slope <= 0:
            return None
        steepest, self.top = self.slope, v
        level = self.low
        if self.kind is Kind.BREATH_IN:  # in the pause before it the air at the probe already cools a little
            corner = self.steep - 1
            while corner > self.lowest and self.sign * (y[corner + 1] - y[corner - 1]) / 2 > CORNER * steepest:
                corner -= 1
            level = self.sign * y[corner]
        foot = self.steep - (self.there - level) / steepest
        self.kept = not self.count or foot - self.feet[-1][0] >= self.s.shortest
        if not self.kept:
            self.outside.append(True)
            return "early"
        if self.count:
            interval = foot - self.feet[-1][0]
            self.outside.append(interval > self.s.longest)
            self.intervals.append(interval)
        self.count += 1
        self.counted_at = n
        self.feet.append((foot, float(np.median(self.intervals)) if self.intervals else None, self.run))
        self.usual_slope = steepest
        end = math.floor(foot) + 1
        if end - self.quiet < self.first:
            return "rise"
        stretch = np.array(y[end - self.quiet : end])
        stretch -= stretch.mean()
        if self.stretch is not None:
            self.noises.append(float(np.mean((stretch - self.stretch) ** 2)) / 2)
        self.stretch = stretch
        return "rise"

    def _usual(self, low: float, top: float) -> None:
        self.rises.append(top - low)
        self.lows.append(low)
        self.tops.append(top)
        rise = float(np.median(self.rises))
        self.least = max(self.s.rise_least, rise / 2)
        self.floor = float(np.median(self.lows)) - self.s.jump * rise
        self.ceiling = float(np.median(self.tops)) + self.s.jump * rise

    def noise_ms(self) -> float:
        """How far noise moves the foot: at the lowest value and at the steepest place alike."""
        return math.sqrt(2 * float(np.median(self.noises))) / self.usual_slope * 1000 / STEP_HZ

    def missed(self, ahead: int, phase: float) -> float | None:
        """What the last ten predictions of the moment `phase` after the foot `ahead` beats on missed, RMS, in samples."""
        feet = list(self.feet)
        total, judged = 0.0, 0
        for i in range(len(feet) - 1 - ahead - (phase > 0), -1, -1):
            foot, period, run = feet[i]
            if period is None or feet[i + ahead + (phase > 0)][2] != run:  # a break lies between
                continue
            miss = (1 - phase) * (foot + ahead * period - feet[i + ahead][0])
            if phase > 0:
                miss += phase * (foot + (ahead + 1) * period - feet[i + ahead + 1][0])
            total, judged = total + miss * miss, judged + 1
            if judged == MISSES:
                return math.sqrt(total / MISSES)
        return None

    def at(self, phase: float, after: float) -> tuple[float, float] | None:
        """The first moment `phase` of a beat after `after`, and its error, in samples."""
        foot, period, _ = self.feet[-1]
        if period is None:
            return None
        ahead = max(0, math.floor((after - foot) / period - phase) + 1)
        if ahead > AHEAD:
            return None
        missed = self.missed(ahead, phase)
        return None if missed is None else (foot + (ahead + phase) * period, missed)


class BodyRef:
    """One sensor's recording, judged in order: `events`, `spans`, and `at` as it stood when the last sample had come."""

    def __init__(self, volts, rate_hz: float, facts: SensorFacts, settings: Settings, barcode, gaps, rewards=()):
        """`rewards`: (Probe, since_s) in the order told, each from its first sample at or after `since_s` on, also over what was
        told before of that time. As C++'s `Body::reward` never reaches back to a sample taken, neither may `since_s` here."""
        if rewards and settings.kinds == (Kind.BEAT,):
            raise ValueError("rewards: are the breath probe's alone")
        group = round(rate_hz / STEP_HZ)
        if group < 1 or group * STEP_HZ != rate_hz:
            raise ValueError(f"rate_hz: is not a whole multiple of {STEP_HZ}")
        self.rate, self.group, self.facts, self.s = rate_hz, group, facts, settings
        self.filter, self.ahead = undo(facts, settings.wait_ms)
        self.back = len(self.filter) - 1 - self.ahead
        self.events: list[Event] = []
        self.changes: list[tuple[int, Why]] = []
        self.finders: list[_Rises] = []
        self.usual: list[_Rises] = []  # those of before a short break, which seek the first rises after it beside the new ones
        self.measured = self.in_line = False  # an event was sent since the last break; it was by the usual ones of before
        self.ended = 0  # when measuring ended
        self.before: Kind | None = None  # the kind of the last rise counted
        self.sent = {kind: 0 for kind in settings.kinds}
        volts = np.asarray(volts, np.float32).astype(np.float64)
        self.last_s = (len(volts) - 1) / rate_hz  # the last sample's time
        n = len(volts) // group
        self.n = n
        self._averages(volts[: n * group].reshape(n, group), np.asarray(barcode)[: n * group], gaps, rewards)
        edges = [0, *(np.flatnonzero(np.diff(self.why_in)) + 1).tolist(), n]
        for a, b in zip(edges, edges[1:]):
            if self.why_in[a]:
                self._broke(a)
                self._say(a, Why(int(self.why_in[a])))
            else:
                self._say(a, Why.STARTING)
                self._stretch(a, b)
        ends = [*(at for at, _ in self.changes[1:]), n]
        self.spans = [Span(a / STEP_HZ, b / STEP_HZ, why) for (a, why), b in zip(self.changes, ends)]

    def _averages(self, volts, barcode, gaps, rewards) -> None:
        lost = np.zeros(volts.shape, bool)
        for a, b in gaps:
            lost.reshape(-1)[max(a, 0) : b] = True
        alive = np.zeros(lost.size, bool)
        code = BarcodeAlive(self.rate, self.s.barcode_quiet_ms)
        here = ~lost.reshape(-1)
        alive[here] = code.block(barcode[here])
        last = alive.reshape(volts.shape)[:, -1]
        probe = np.zeros(lost.size, np.int8)
        at_s = np.arange(lost.size) / self.rate
        for state, since_s in rewards:
            probe[np.searchsorted(at_s, since_s) :] = state
        wet, unknown = ((probe.reshape(volts.shape) == state).any(1) for state in (Probe.WET, Probe.UNKNOWN))
        with np.errstate(invalid="ignore"):
            clipped = ((volts <= self.facts.volts_low) | (volts >= self.facts.volts_high)).any(1)
            dead = (~(volts > NOT_MEASURED_V)).any(1)
        why = np.zeros(self.n, np.int8)
        for bad, reason in ((clipped, Why.CLIPPED), (~last, Why.NO_BARCODE), (dead, Why.SENTINEL),
                            (unknown, Why.REWARDS_UNKNOWN), (wet, Why.REWARD), (lost.any(1), Why.CARD)):
            why[bad] = reason
        self.why_in = why
        self.x = np.where(why == 0, volts.mean(1), 0.0)

    def _delay(self, kind: Kind) -> tuple[float, float]:
        """The sensor's delay for this kind and that delay's error, ms."""
        facts, out = self.facts, kind is Kind.BREATH_OUT
        return (facts.delay_out_ms if out and facts.delay_out_ms is not None else facts.delay_ms,
                facts.delay_out_error_ms if out and facts.delay_out_error_ms is not None else facts.delay_error_ms)

    def _seconds(self, kind: Kind, n: float) -> float:
        """The time of the averaged sample n, the sensor's delay taken off."""
        return (n * self.group + (self.group - 1) / 2) / self.rate - self._delay(kind)[0] / 1000

    def _say(self, at: int, why: Why) -> None:
        if self.changes and self.changes[-1][0] == at and self.changes[-1][1] is not Why.NONE:  # an event was sent: that stays
            self.changes.pop()
        if not self.changes or self.changes[-1][1] is not why:
            self.changes.append((at, why))

    def _stretch(self, a: int, b: int) -> None:
        """Input samples a to b, none missing."""
        self.start, ahead, back = a, self.ahead, self.back
        if b - a < len(self.filter):
            return
        y = np.zeros(b - a)  # y[i] belongs to input sample a + i; it is known once a + i + ahead has come
        y[back : b - a - ahead] = np.convolve(self.x[a:b], self.filter, "valid")
        y = y.tolist()
        first, learning = back, True
        self._again(first)
        for i in range(back, b - a - ahead):
            now, steps = a + i + ahead, (i,)
            if self.usual and self._in_line(y, i, now):
                learning = False
                continue
            if learning:
                if i - first + 1 < self.s.longest:
                    continue
                low, high = min(y[first : i + 1]), max(y[first : i + 1])
                if high - low < self.s.rise_least:
                    self._say(now, Why.FLAT)
                    first = i + 1
                    continue
                self.finders = [_Rises(kind, self.s, first, low, high) for kind in self.s.kinds]
                self.before = None
                learning, steps = False, range(first, i + 1)  # the window itself is judged first, all at once
            for j in steps:
                why = self._judge(y, j, now)
                if why is not None:
                    if self._broke(now):
                        self._again(i + 1)
                    self._say(now, why)
                    learning, first = True, i + 1
                    break

    def _broke(self, now: int) -> bool:
        """Measuring ends, if it had begun: what was usual is kept."""
        if self.measured and self.s.after_break < LAST:
            self.usual, self.finders, self.ended = self.finders, [], now
        ended, self.measured, self.in_line = self.measured, False, False
        return ended

    def _again(self, first: int) -> None:
        self.usual_before = None  # the kind of the last rise in line
        for finder in self.usual:
            finder.again(first)

    def _in_line(self, y, i: int, now: int) -> bool:
        """The sample i, judged by what was usual before the break. Whether by it enough rises are in line, so that it is measured
        again. A rise that is not in line, by its height or by the interval, ends this: then only the new finders are left."""
        begun = any(f.count for f in self.usual)
        if not begun and now - self.ended > self.s.keep_s * STEP_HZ:
            self.usual = []
            return False
        done = [finder.step(y, i) for finder in self.usual]
        if "jump" in done and not begun:  # the break is not over yet
            self._again(i + 1)
            return False
        if "jump" in done or "early" in done or any(
                any(f.outside) or (f.count and i - f.counted_at > self.s.longest) for f in self.usual):
            self.usual = []
            return False
        ready = all(f.count >= self.s.after_break - 1 for f in self.usual)
        for finder in [f for f, d in zip(self.usual, done) if d == "rise"]:
            if ready and finder.count >= self.s.after_break:
                if not self.in_line:
                    self.finders, self.in_line, self.before = self.usual, True, self.usual_before
                self._counted(finder, now)
            else:
                self._say(now, Why.STARTING)
            self.usual_before = finder.kind
        return self.in_line

    def _judge(self, y, i: int, now: int) -> Why | None:
        """The sample i of the signal. Why everything starts afresh after it, if it does."""
        for finder in self.finders:
            done = finder.step(y, i)
            if done == "jump" or (done and sum(finder.outside) >= OUTSIDE):
                return Why.UNSTEADY
            if done == "rise":
                self._counted(finder, now)
            elif i - finder.counted_at > self.s.longest:
                return Why.FLAT
        return None

    def _counted(self, finder: _Rises, now: int) -> None:
        missed, self.before = finder.kind is self.before and len(self.finders) > 1, finder.kind
        ready = (self.in_line or all(f.count >= LAST for f in self.finders)) and now >= SETTLE
        self._say(now, Why.NONE if ready else Why.STARTING)
        if not ready:
            return
        self.measured, self.usual = True, []
        foot, period, _ = finder.feet[-1]
        found = ((now + 1) * self.group - 1) / self.rate
        next_ = self._at(finder, 0.0, found)
        self.events.append(Event(
            finder.kind, self.sent[finder.kind], self._seconds(finder.kind, self.start + foot),
            math.hypot(finder.noise_ms(), self._delay(finder.kind)[1]), found, period * 1000 / STEP_HZ,
            None if next_ is None else next_.time_s, None if next_ is None else next_.error_ms,
            missed))
        self.sent[finder.kind] += 1

    def _at(self, finder: _Rises, phase: float, after_s: float) -> Predicted | None:
        delay_ms, error_ms = self._delay(finder.kind)
        after = ((after_s + delay_ms / 1000) * self.rate - (self.group - 1) / 2) / self.group - self.start
        found = finder.at(phase, after)
        if found is None:
            return None
        return Predicted(self._seconds(finder.kind, self.start + found[0]), math.hypot(found[1] * 1000 / STEP_HZ, error_ms))

    def at(self, phase: float, after_s: float) -> Predicted | None:
        """The first moment after `after_s` that is `phase` of the way from one beat to the next, or from one start of a breath
        in to the next. None while not measured, before ten predictions were judged, and more than `AHEAD` beats on; and none
        when `after_s` is later than the last sample by more than the longest interval: samples that stopped predict nothing."""
        if not 0 <= phase < 1:
            raise ValueError("phase: is not from 0 to below 1")
        if after_s - self.last_s > self.s.longest / STEP_HZ:
            return None
        return self._at(self.finders[0], phase, after_s) if self.changes[-1][1] is Why.NONE else None


def find(volts, rate_hz: float, facts: SensorFacts, settings: Settings, barcode, gaps=(), rewards=()) -> list[Event]:
    """The beats, or the starts of breaths, in the order they were found."""
    return BodyRef(volts, rate_hz, facts, settings, barcode, gaps, rewards).events


def spans(volts, rate_hz: float, facts: SensorFacts, settings: Settings, barcode, gaps=(), rewards=()) -> list[Span]:
    """What was said of the sensor from the first sample to the last: measured (`Why.NONE`), or why not."""
    return BodyRef(volts, rate_hz, facts, settings, barcode, gaps, rewards).spans
