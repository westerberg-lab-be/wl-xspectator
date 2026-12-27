"""The C++ half of the signals' and the sound's tests: writes the sets a simulated run gives, runs `xspectator_replay`
(tests/cpp/replay.cpp) over them, and reads what C++ said (docs/contracts/signals.md, "The replay files"). Each test
then requires the Python judge to say the same, set by set (preflight F9).

The program is the build's: `build/` beside the repository, or `XSPECTATOR_BUILD`. The chain and CI build it first; a
missing one fails the test, never skips it.
"""

from __future__ import annotations

import math
import os
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from wl_xspectator import message, pagemsg, rig, signalsref, simrig, simsound

ROOT = Path(__file__).resolve().parent.parent
BUILD = Path(os.environ.get("XSPECTATOR_BUILD", ROOT / "build"))
REPLAY = BUILD / "xspectator_replay"
FIXTURES = ROOT / "tests" / "fixtures"
SIGNALS = FIXTURES / "signals" / "example.toml"
SMALL_RIG = rig.load_rig(FIXTURES / "rig" / "small.toml")


def rig_with(every: dict[int, int] | None = None, stereoscope: bool = False) -> rig.Rig:
    """The small rig with these slots on each `every`-th set, and the stereoscope in or out."""
    slots = tuple(replace(s, every=(every or {}).get(s.slot, 1)) for s in SMALL_RIG.slots)
    return replace(SMALL_RIG, slots=slots, stereoscope=stereoscope)


SMALL_DAQ = simsound.load_daq(FIXTURES / "daq" / "small.toml")
ANIMAL = "animal 1"  # whose usual the replay asks for
#: Every camera due in every set, no calibration and no head shape: only for the tests that are of none of them.
EACH_SET = signalsref.SignalsRig((1,) * message.SLOTS, None, None)
LIKELY, UNLIKELY = 1.0, 0.05  # TruthPose's likelihoods, visible and hidden: a simulation's numbers


def signals_rig(run: simrig.SimRun) -> signalsref.SignalsRig:
    """`EACH_SET`, but each camera due as the run's rig says."""
    return replace(EACH_SET, every=tuple(s.every for s in run.rig.slots))


class Refused(Exception):
    """C++ refused the signal file; `key` is the setting it named."""

    def __init__(self, key: str, text: str):
        super().__init__(text)
        self.key = key


@dataclass
class Inputs:
    """Per set: its number, its exposure (ns), each slot's status, every keypoint (x, y, likelihood) and the sound
    features, in table order."""

    sets: np.ndarray
    start_ns: np.ndarray
    end_ns: np.ndarray
    status: np.ndarray  # (n, slots) uint8
    keypoints: np.ndarray  # (n, K, 3) float32
    features: np.ndarray  # (n, F) float32


@dataclass
class Said:
    """What one reading said, per set: the features it used, whether placed by arrival, and per signal the state, the
    reason and the count of changes."""

    features: np.ndarray
    by_arrival: np.ndarray
    state: np.ndarray
    why: np.ndarray
    changes: np.ndarray
    errors: str = ""  # what C++ wrote on stderr


def toml_text(sound: dict, signals: dict[str, dict]) -> str:
    """A signal file's text from its settings: `[sound]`, then each `[signal.<name>]` in order."""

    def value(v) -> str:
        if isinstance(v, str):
            return f'"{v}"'
        if isinstance(v, (list, tuple)):
            return "[" + ", ".join(value(x) for x in v) + "]"
        return repr(float(v)) if not isinstance(v, bool) else str(v).lower()

    lines = ["[sound]"] + [f"{k} = {value(v)}" for k, v in sound.items()]
    for name, keys in signals.items():
        lines += ["", f"[signal.{name}]"] + [f"{k} = {value(v)}" for k, v in keys.items()]
    return "\n".join(lines) + "\n"


SOUND = {"window_ms": 10.0, "shaking_high_pass_hz": 5.0, "sentinel_tolerance_v": 0.05, "sentinel_hold_ms": 20.0,
         "band1_low_hz": 300.0, "band1_high_hz": 1500.0}


def exposures(run: simrig.SimRun) -> tuple[np.ndarray, np.ndarray]:
    """Each set's exposure, ns from the run's start: as the simulated cameras time it."""
    camera = run.rig.slots[0].camera
    triggers = run.first_trigger + np.arange(run.sets)
    start = np.array([round(t * 1e9 / run.rate_hz) for t in triggers], np.int64)
    return start, start + round(camera.exposure_ms * 1e6)


def inputs_of(run: simrig.SimRun, noise_px: float = 0.2, seed: int = 0, status=None, features=None) -> Inputs:
    """The run's truth as pose would give it (TruthPose's rule: noise on x and y, likelihood 1 seen and 0.05 hidden),
    each slot's status (the run's, unless given), and its keypoints NaN, NaN, 0 where not measured."""
    rng = np.random.default_rng([seed, 11])
    n, k = run.x.shape
    keypoints = np.empty((n, k, 3), np.float32)
    keypoints[:, :, 0] = run.x + rng.normal(0, noise_px, (n, k))
    keypoints[:, :, 1] = run.y + rng.normal(0, noise_px, (n, k))
    keypoints[:, :, 2] = np.where(run.visible, LIKELY, UNLIKELY)
    if status is None:
        status = run.status
    status = np.asarray(status, np.uint8)
    offsets = np.cumsum([0] + [len(names) for names in run.names])
    for s in range(message.SLOTS):
        cut = slice(offsets[s], offsets[s + 1])
        keypoints[status[:, s] != 0, cut] = (math.nan, math.nan, 0.0)
    if features is None:
        features = np.full((n, len(signalsref.FEATURES)), math.nan, np.float32)
    start, end = exposures(run)
    return Inputs(np.arange(n, dtype=np.uint64), start, end, status, keypoints, np.asarray(features, np.float32))


def _set_dtype(keypoints: int, features: int) -> np.dtype:
    return np.dtype([("set", "<u8"), ("start", "<i8"), ("end", "<i8"), ("status", "u1", (message.SLOTS,)),
                     ("keypoints", "<f4", (keypoints, 3)), ("features", "<f4", (features,))])


def _out_dtype(features: int, signals: int) -> np.dtype:
    return np.dtype([("features", "<f4", (features,)), ("by_arrival", "u1"),
                     ("signals", [("state", "u1"), ("why", "u1"), ("changes", "<u2")], (signals,))])


_HEAD = np.dtype([("bytes", "u1", (6,)), ("zero", "<u2"), ("numbers", "<f4", (24,))])  # as a pulse record's 104 bytes


def head_bytes(heads: list[message.Head]) -> bytes:
    out = np.zeros(len(heads), _HEAD)
    for i, h in enumerate(heads):
        out["bytes"][i] = (h.state, h.why, h.flags, h.cameras, h.used, h.left_out)
        out["numbers"][i] = (*h.mm, *h.mm_error, *h.mm_fit, *h.mm_noise, *h.deg, *h.deg_error, *h.deg_fit, *h.deg_noise)
    return out.tobytes()


STEPS_RUN = 1  # the run the replay's page messages carry


def filled(step: pagemsg.PageStep, table: pagemsg.PageTable, states=None) -> pagemsg.PageStep:
    """`Steps`' step as `xspectator_replay` sends it: the table's run and id, and `states`, or without `--states` three
    not measured, no data. No sensor of the body is set up in the replay."""
    unknown = pagemsg.PageState(pagemsg.State.NOT_MEASURED, pagemsg.Why.NO_DATA, 0, ())
    states = (unknown,) * len(pagemsg.STATES) if states is None else tuple(states)
    return replace(step, run=table.run, table_id=pagemsg.table_id(table), states=states, body=pagemsg.PageBody(None, None))


def table_message(table: message.Table) -> bytes:
    return message.pack_table(message.Header(message.Kind.TABLE, 1, message.table_id(table), 0), table)


def cpp(folder: Path, signal_file: Path, table: message.Table, rate_hz: float, inputs: Inputs,
        daq_file: Path | None = None, lag_ms: float = 0.0, steps_file: Path | None = None, lab_ns=None,
        states_file: Path | None = None, usual_file: Path | None = None, day: str | None = None,
        heads: list[message.Head] | None = None, every=EACH_SET.every, more=()) -> Said:
    """What C++ says of `inputs`, by `xspectator_replay`. Raises `Refused` when it refuses the signal or states file.
    `steps_file` takes the page messages; `lab_ns` is each set's middle in lab time (0 unknown, and all 0 if left
    out). `states_file` has the states judged against `usual_file`, which takes this session as `day`'s when given.
    `heads` has each set's head; not measured, not calibrated, if left out. `every` is how often each slot is due, and
    `more` has further options, as `head_replay.HEAD_FILES`."""
    assert REPLAY.exists(), f"{REPLAY} is not built: build the C++ first (CHECKPOINT.md)"
    folder.mkdir(parents=True, exist_ok=True)
    k, f = inputs.keypoints.shape[1], inputs.features.shape[1]
    records = np.zeros(len(inputs.sets), _set_dtype(k, f))
    records["set"], records["start"], records["end"] = inputs.sets, inputs.start_ns, inputs.end_ns
    records["status"], records["keypoints"], records["features"] = inputs.status, inputs.keypoints, inputs.features
    (folder / "sets.bin").write_bytes(records.tobytes())
    (folder / "table.bin").write_bytes(table_message(table))
    command = [str(REPLAY), "--signals", str(signal_file), "--table", str(folder / "table.bin"), "--rate",
               repr(float(rate_hz)), "--sets", str(folder / "sets.bin"), "--out", str(folder / "out.bin"),
               "--every", ",".join(map(str, every)), *map(str, more)]
    if daq_file is not None:
        command += ["--daq", str(daq_file), "--lag-ms", repr(float(lag_ms))]
    if steps_file is not None:
        command += ["--steps", str(steps_file)]
    if lab_ns is not None:
        (folder / "lab.bin").write_bytes(np.asarray(lab_ns, "<i8").tobytes())
        command += ["--lab", str(folder / "lab.bin")]
    if heads is not None:
        assert len(heads) == len(inputs.sets)
        (folder / "heads.bin").write_bytes(head_bytes(heads))
        command += ["--heads", str(folder / "heads.bin")]
    animal = ANIMAL if usual_file is not None else None
    for option, value in (("--states", states_file), ("--usual", usual_file), ("--animal", animal), ("--day", day)):
        if value is not None:
            command += [option, str(value)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode == 2:
        raise Refused(done.stderr.splitlines()[0] if done.stderr else "", done.stderr)
    assert done.returncode == 0, done.stderr
    out = np.frombuffer((folder / "out.bin").read_bytes(), _out_dtype(f, len(table.signals)))
    assert len(out) == len(inputs.sets)
    return Said(out["features"].copy(), out["by_arrival"].astype(bool), out["signals"]["state"].copy(),
                out["signals"]["why"].copy(), out["signals"]["changes"].copy(), done.stderr)


def python(signal_set: signalsref.SignalSet, rate_hz: float, inputs: Inputs, features=None,
           by_arrival=None, heads=None, rig: signalsref.SignalsRig = EACH_SET) -> Said:
    """What the Python judge says of `inputs`, step by step. `features` replaces the inputs' own (C++'s, to judge the
    signals on the same numbers)."""
    features = inputs.features if features is None else np.asarray(features, np.float32)
    judge = signalsref.Signals(signal_set, rate_hz, rig)
    heads = heads or [message.Head()] * len(inputs.sets)
    n, s = len(inputs.sets), len(signal_set.rules)
    state, why, changes = (np.zeros((n, s), t) for t in (np.uint8, np.uint8, np.uint16))
    for i in range(n):
        for j, st in enumerate(judge.step(int(inputs.sets[i]), inputs.keypoints[i], inputs.status[i], heads[i],
                                             features[i])):
            state[i, j], why[i, j], changes[i, j] = st.state, st.why, st.changes
    arrival = np.zeros(n, bool) if by_arrival is None else np.asarray(by_arrival, bool)
    return Said(features, arrival, state, why, changes)


def sound_ref(data: simsound.DaqData, settings: signalsref.SoundSettings, inputs: Inputs) -> tuple[np.ndarray, np.ndarray]:
    """The Python judge's features of every set, from the card's data file as `FileDaq` plays it."""
    ref = signalsref.SoundRef(data.facts, settings, data.samples, data.placed())
    got = [ref.features(int(a), int(b)) for a, b in zip(inputs.start_ns, inputs.end_ns)]
    return np.array([g[0] for g in got], np.float32), np.array([g[1] for g in got], bool)


def write_card(folder: Path, run: simrig.SimRun, sounds=(), seed: int = 3, facts: simsound.DaqFacts = SMALL_DAQ,
               block_frames: int = 40, lag_ns: int = 0) -> simsound.DaqData:
    """Draws the run's channels (`simsound.fill`) and writes them as the card's data file, `card.xsdq`."""
    folder.mkdir(parents=True, exist_ok=True)
    channels = simsound.fill(run, facts, seed, sounds)
    data = simsound.DaqData(facts, block_frames, 0, lag_ns, simsound.interleave(facts, channels))
    simsound.write(folder / "card.xsdq", data)
    return data


def both(folder: Path, signal_file: Path, run: simrig.SimRun, inputs: Inputs, data: simsound.DaqData | None = None,
         lag_ms: float = 40.0) -> tuple[Said, Said, signalsref.SignalSet, message.Table]:
    """C++ and Python on the same run, with the card's data file when given; asserts they say the same of every set and
    every signal, and returns both."""
    table = signalsref.table_of(run, signalsref.signal_names(signal_file))
    signal_set = signalsref.load(signal_file, table)
    said = cpp(folder, signal_file, table, run.rate_hz, inputs, folder / "card.xsdq" if data is not None else None,
               lag_ms, every=signals_rig(run).every)
    judged = python(signal_set, run.rate_hz, inputs, said.features if data is not None else None, said.by_arrival,
                    rig=signals_rig(run))
    assert_same(said, judged)
    return said, judged, signal_set, table


def assert_same(a: Said, b: Said) -> None:
    for name in ("state", "why", "changes"):
        x, y = getattr(a, name), getattr(b, name)
        if not np.array_equal(x, y):
            where = np.argwhere(x != y)[0]
            raise AssertionError(f"C++ and Python differ in {name} first at set {where[0]}, signal {where[1]}: "
                                 f"{x[tuple(where)]} against {y[tuple(where)]}")
