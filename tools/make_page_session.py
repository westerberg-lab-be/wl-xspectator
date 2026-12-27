#!/usr/bin/env python3
"""The behavior page's mock-up session: three made-up minutes, and the page over them (docs/mockups/behavior.html).

    python tools/make_page_session.py --serve           # the page and its data on 127.0.0.1; Ctrl-C stops it
    python tools/make_page_session.py --serve --no-sensors   # the same on a rig with no pulse clip and no breath probe
    python tools/make_page_session.py OUT                # the session as a folder for `python -m wl_xspectator.page`

**A simulated animal, not a recording.** The puppet of `simrig` and the sound of `simsound` do what `EVENTS` says; the
signals, lines and states are what the references (`signalsref`, `linesref`, `statesref`) make of them, under the test
settings of `tests/fixtures/page/`. The pictures are a simple drawn animal under the same keypoints.

**Made up here, because they are not this repository's to work out:** what wl-xcon will give the page (its rewards, "not
drinking", the eye tracker's share of drowsy, the session before these minutes, the numbers of the recording),
heart rate and breathing (`_bodies`; no beat and no breath is found here), and
the free head: its angles, their errors (from which "head still" is judged as any signal is), and with them "looking away" (`HEAD`; no head is fitted here). The front picture
turns by the same angles, the side ones do not. `console_at` gives them; the page asks for them at
`/mock/console.json` and `/mock/rewards.json`, which are the mock-up's own and no contract.

OUT gets `write_folder`'s files, `rewards.json` and `console.json` (as they are at the session's end). Play it with
`python -m wl_xspectator.page --config tests/fixtures/page/page.toml --folder OUT`. It takes about 280 MB.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, replace
from http import HTTPStatus
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from wl_xspectator import linesref, message, pagemsg, signalsref, simrig, simsound, statesref
from wl_xspectator.calibration import _parsed
from wl_xspectator.headshape import Shape, rotation
from wl_xspectator.page import Settings, load_settings
from wl_xspectator.page import server as page_server
from wl_xspectator.page.source import write_folder
from wl_xspectator.page.store import Picture, Store
from wl_xspectator.simrig import Event
from wl_xspectator.simsound import Tone

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "page"
DAQ = ROOT / "tests" / "fixtures" / "daq" / "small.toml"
HEAD_FILES = ROOT / "tests" / "fixtures" / "calibration" / "example.json", ROOT / "tests" / "fixtures" / "head" / "shape.json"
PAGE = ROOT / "docs" / "mockups"

SECONDS = 180.0
SEED = 24
STEP_US = pagemsg.STEP_MS * 1000
FOLDER_LAB_US = 1_798_106_400_000_000  # the written folder's start in lab time: 2026-12-24, 10:00 UTC
BEFORE_S = 87 * 60  # the made-up session began this long before these minutes
DOWN_S = 70  # and the camera program was down this long just before them: they start with empty rows, so nothing was judged

REWARDS = (8, 19, 31, 42, 53, 65, 76, 87, 98, 109, 119, 129, 139, 152, 163, 174)
DRY = (109.0, 139.5)  # no licks at the rewards in between; the first lick after them ends it
LICKED = [r for r in REWARDS if not DRY[0] <= r < DRY[1] - 1]
AWAY = ((76.0, 101.0),)
STEPS_LOST = ((143.0, 144.0), (147.0, 150.0))  # the camera program sent nothing: 1 s and 3 s
#: The free head, made up: from each time on it goes to (turn, nod, tilt), degrees, in the page message's signs.
HEAD = ((0, (-4, -3, 2)), (14, (25, -2, 4)), (19, (-5, -3, -1)), (46, (-18, 6, -3)), (58, (12, -8, 2)), (76, (58, -4, -2)),
        (101, (6, -3, 1)), (124, (-24, 10, 8)), (132, (3, -12, 0)), (152, (14, -12, -3)), (166, (-9, 2, 2)))
HEAD_ERROR = 2.0
NOISE_SHARE = 0.2  # of its error, new in each set
HEAD_ROUGH = (124.0, 132.0)  # its error is far larger: more than the made-up signals allow
HEAD_LOST = ((28.0, 31.5), (62.0, 63.0), (86.0, 94.0))  # no head could be told from the points; the last while turned left
HAND_HIDDEN = (120.0, 124.0)  # the left hand, in the left body camera
LID_LOW = (15.0, 35.0)
HEART_WIDE = ((26.0, 34.0), (104.0, 113.0))  # the beats are found less exactly: a wide band
BREATH_OUT = (0.2, 3.3, 3.9)  # after each reward: unsteady from, starting from, a rate again from, s
SWAY = (0.055, 0.31)  # the body at rest: this share of the width, this many times a second

EVENTS = (
    *(Event("tongue", r + 0.5 + 0.7 * k, r + 0.85 + 0.7 * k) for r in LICKED for k in range(5)),
    *(Event("mouth_open", r + 0.3, r + 4.0) for r in LICKED),
    *(Event("blink", t, t + 0.15) for t in (3, 9, 12, 41, 47, 55, 60, 68, 73, 81, 90, 97, 105, 114, 126, 133, 156, 168)),
    Event("blink", *LID_LOW),
    Event("raise_hand", 36, 39, side="right"),
    Event("raise_hand", 56, 59, side="left"),
    Event("raise_hand", 93, 97, side="right"),
    Event("raise_hand", 135, 138, side="left"),
    Event("move", 47, 49),
    Event("move", 62, 91),  # restless
    Event("camera_off", 104, 112, slot=2),
    Event("mic_off", 95, 170, channel="MIC2"),
    Event("shake", 155, 163),  # restless again
)
SOUNDS = (
    *(Tone("MIC", r + 0.5 + 0.7 * k, r + 0.85 + 0.7 * k, 800.0, 0.03) for r in LICKED for k in range(5)),
    *(Tone("MIC", t, t + 0.25, 150.0, 0.02) for r in (31, 65, 98, 152) for t in np.arange(r + 5, r + 9, 0.5)),
    *(Tone(c, t, t + d, 1600.0, 0.12) for c in ("MIC", "MIC2") for t, d in ((26, 1.5), (72, 1), (83, 2.2), (173, 2))),
    *(Tone(c, 89, 89.6, 1600.0, 1.0) for c in ("MIC", "MIC2")),
    Tone("ACC", 0, SECONDS, simsound.SHAKE_HZ, 0.08),  # the chair is never quite still: its usual, to shake more than
)

#: What wl-xcon will have written down of the session before these minutes: (from, to) as shares of it, made up.
BEFORE = ((0.24, 0.27, "looking_away"), (0.54, 0.61, "drowsy"), (0.7, 0.7005, "restless"), (0.86, 0.9, "not_drinking"))


# ---- The animal, as keypoints ---------------------------------------------------------------------------------------

#: The front camera's head: balls (x to the animal's left, y up, z to the screen; in head radii), how big, how gray.
_BALLS = (((0, 0.12, -0.12), 1.0, 74), ((1.02, 0.1, -0.2), 0.27, 112), ((-1.02, 0.1, -0.2), 0.27, 112),
          ((1.08, 0.1, -0.1), 0.15, 84), ((-1.08, 0.1, -0.1), 0.15, 84), ((0.36, 0.2, 0.5), 0.42, 138), ((-0.36, 0.2, 0.5), 0.42, 138),
          ((0, -0.12, 0.55), 0.46, 138), *(((0, -0.4, z), 0.42 - 0.06 * (z - 0.6), 152) for z in (0.6, 0.72, 0.84, 0.96)))
#: And where its keypoints are on it.
_ON_HEAD = {"eye_l": (0.33, 0.24, 0.92), "eye_r": (-0.33, 0.24, 0.92), "lid_l": (0.33, 0.34, 0.92), "lid_r": (-0.33, 0.34, 0.92),
            "nose": (0, -0.2, 1.36), "mouth_top": (0, -0.52, 1.34), "mouth_low": (0, -0.58, 1.33), "mouth_l": (0.3, -0.55, 1.19),
            "mouth_r": (-0.3, -0.55, 1.19), "tongue": (0, -0.68, 1.32), "chin": (0, -0.78, 1.1), "ear_l": (1.08, 0.1, -0.1),
            "ear_r": (-1.08, 0.1, -0.1), "head_top": (0, 1.12, -0.12)}
_FRONT = 0.27  # a head radius, as a share of the front picture

_DEPTH = {"eye_l": 0.22, "eye_r": 0.22, "lid_l": 0.22, "lid_r": 0.22, "nose": 0.34, "mouth_top": 0.32, "mouth_low": 0.3,
          "mouth_l": 0.27, "mouth_r": 0.27, "tongue": 0.33, "chin": 0.24, "ear_l": -0.08, "ear_r": -0.08, "head_top": 0.0}
_TURN = math.radians(26)


def _turned(run: simrig.SimRun) -> None:
    """The face seen from its left or right: each point turned about the head's middle, by a depth made up for it."""
    at = 0
    for slot, names in enumerate(run.names):
        if run.roles[slot] in ("face_left", "face_right"):
            camera, side = run.rig.slots[slot].camera, 1 if run.roles[slot].endswith("left") else -1
            for i, name in enumerate(names):
                x = (run.x[:, at + i] + 0.5 - camera.width_px * 0.5) / camera.height_px
                x = x * math.cos(_TURN) + side * _DEPTH[name] * math.sin(_TURN)
                run.x[:, at + i] = (x - side * 0.05) * camera.height_px + camera.width_px * 0.5
        at += len(names)


def _head(times: np.ndarray, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(sets, 3) turn, nod and tilt; (sets, 3) their errors; (sets,) whether a head was found. All of it made up."""
    rate = 1 / (times[1] - times[0])
    starts = np.searchsorted([t for t, _ in HEAD], times, side="right") - 1
    deg = np.array([a for _, a in HEAD], float)[starts]
    sway = [1.5 * np.sin(2 * np.pi * (f * times + k / 3)) for k, f in enumerate((0.13, 0.09, 0.07))]
    noise = np.random.default_rng([seed, 6]).normal(0, 0.25, deg.shape)
    deg = _smooth(deg, 2 * round(0.3 * rate) + 1) + np.stack(sway, axis=1) + noise
    rough = ((times >= HEAD_ROUGH[0]) & (times < HEAD_ROUGH[1])).astype(float)
    wide = _smooth(rough[:, None], 2 * round(0.2 * rate) + 1)
    error = HEAD_ERROR * (1 + 0.5 * np.abs(deg[:, :1]) / 60 + wide * np.array([3.4, 3.0, 2.6]))
    found = ~np.any([(times >= a) & (times < b) for a, b in HEAD_LOST], axis=0)
    return deg, error, found


def _bodies(times: np.ndarray, seed: int) -> list[pagemsg.PageBody]:
    """The heart's and the breath's rate at each set, all of it made up. Each keeps its value from one event to the next."""
    rng = np.random.default_rng([seed, 7])

    def held(middle: float, waves: tuple[tuple[float, float], ...], noise: float) -> np.ndarray:
        at, value, out = -1.0, middle, np.empty(len(times))
        for s, t in enumerate(times):
            if t - at >= 60 / value:
                at = t
                value = middle + sum(a * math.sin(2 * math.pi * (f * t + 0.3 * k)) for k, (a, f) in enumerate(waves)) + rng.normal(0, noise)
            out[s] = value
        return out

    heart, breath = held(122, ((5, 0.011), (2, 0.045)), 0.5), held(31, ((2.5, 0.017), (1, 0.06)), 0.4)
    wide = np.any([(times >= a) & (times < b) for a, b in HEART_WIDE], axis=0).astype(float)
    error = 1.3 + 6 * _smooth(wide[:, None], 2 * round(1.5 / (times[1] - times[0])) + 1)[:, 0]
    out = []
    for t, beats, off, breaths in zip(times, heart, error, breath):
        since = min((t - r for r in REWARDS if t >= r), default=math.inf)
        why = pagemsg.BodyWhy.UNSTEADY if BREATH_OUT[0] <= since < BREATH_OUT[1] else pagemsg.BodyWhy.STARTING
        lost = BREATH_OUT[0] <= since < BREATH_OUT[2]
        out.append(pagemsg.PageBody(pagemsg.PageRate(0, 0, float(beats), float(off)),
                                    pagemsg.PageRate(2, why, None, None) if lost else pagemsg.PageRate(0, 0, float(breaths), 0.8)))
    return out


def _front_points(run: simrig.SimRun, slot: int, deg: np.ndarray) -> None:
    """The front camera's keypoints, on the head turned by `deg`; the lids and the mouth move as the puppet's do."""
    names, camera = run.names[slot], run.rig.slots[slot].camera
    at = dict(zip(names, _columns(run, slot, *names)))
    size = _FRONT * camera.height_px
    shut = np.stack([(run.y[:, at[f"eye_{s}"]] - run.y[:, at[f"lid_{s}"]]) / (0.07 * camera.height_px) for s in "lr"], axis=1)
    drop = np.maximum(0, (run.y[:, at["mouth_low"]] - run.y[:, at["mouth_top"]]) / camera.height_px - 0.06)
    for s in range(run.sets):
        places = np.array([_ON_HEAD[n] for n in names], float)
        for k, lid in enumerate(("lid_l", "lid_r")):
            places[names.index(lid), 1] = 0.24 + 0.1 * np.clip(shut[s, k], 0, 1)
        for low in ("mouth_low", "tongue", "chin"):
            places[names.index(low), 1] -= 2 * drop[s]
        spun = places @ rotation(*deg[s]).T
        run.x[s, list(at.values())] = camera.width_px / 2 + size * spun[:, 0]
        run.y[s, list(at.values())] = camera.height_px / 2 - size * (spun[:, 1] - 0.05)


def _smooth(values: np.ndarray, sets: int) -> np.ndarray:
    """The mean of `sets` neighbors in time, so that nothing jumps."""
    padded = np.pad(values, ((sets // 2, sets // 2), (0, 0)), mode="edge")
    total = np.cumsum(np.vstack([np.zeros((1, values.shape[1])), padded]), axis=0)
    return (total[sets:] - total[:-sets]) / sets


def _columns(run: simrig.SimRun, slot: int, *names: str) -> list[int]:
    start = sum(len(n) for n in run.names[:slot])
    return [start + run.names[slot].index(n) for n in names]


def _keypoints(run: simrig.SimRun, times: np.ndarray, seed: int, deg: np.ndarray, found: np.ndarray) -> np.ndarray:
    """(sets, keypoints, 3): where pose would put each keypoint, and how likely. The noise is made up. `deg` and `found`
    are the free head's."""
    _turned(run)
    _front_points(run, 4, deg)
    lever = np.zeros(len(times))
    for r in REWARDS:
        lever[(times >= r - 1.6) & (times < r - 0.2)] = 1
    for slot in (2, 3):
        # An animal is never quite still: a slow sway, so that "its usual" is something to move more than.
        at = _columns(run, slot, *run.names[slot])
        width = run.rig.slots[slot].camera.width_px
        run.x[:, at] += (SWAY[0] * width * np.sin(2 * np.pi * SWAY[1] * times))[:, None]
        run.y[:, _columns(run, slot, "hand_r")] += (0.085 * run.rig.slots[slot].camera.height_px * lever)[:, None]
        run.y[:, _columns(run, slot, "wrist_r")] += (0.06 * run.rig.slots[slot].camera.height_px * lever)[:, None]
    x, y = _smooth(run.x, 3), _smooth(run.y, 3)
    rng = np.random.default_rng([seed, 5])
    n, k = x.shape
    likely = 0.9 + 1.2 * _smooth(rng.normal(0, 0.05, (n, k)), 15) + rng.normal(0, 0.008, (n, k))
    seen = run.visible.copy()
    low_lids = (times >= LID_LOW[0]) & (times < LID_LOW[1])
    for slot in (0, 1, 4):
        for eye in _columns(run, slot, "eye_l", "eye_r"):  # heavy lids, not shut ones: the eyes are still found
            seen[low_lids, eye] = True
    likely[~seen] -= 0.78
    for slot, ear in ((0, "ear_r"), (1, "ear_l")):  # the far ear, behind the head
        likely[:, _columns(run, slot, ear)] -= 0.55
    likely[np.ix_(~found, _columns(run, 4, *run.names[4]))] -= 0.5  # why no head was found
    for s, sign in (("l", 1), ("r", -1)):  # what the turn takes out of the front camera's sight
        far = sign * deg[:, 0] > 35
        likely[np.ix_(far, _columns(run, 4, f"ear_{s}", f"eye_{s}", f"lid_{s}"))] -= 0.55
    hidden = (times >= HAND_HIDDEN[0]) & (times < HAND_HIDDEN[1])
    likely[hidden, _columns(run, 2, "hand_l")[0]] -= 0.65
    points = np.stack([x + rng.normal(0, 1, (n, k)), y + rng.normal(0, 1, (n, k)), np.clip(likely, 0.02, 0.99)], axis=2)
    at = 0
    for slot, names in enumerate(run.names):
        off = (run.present >> slot & 1) == 0
        points[off, at:at + len(names)] = (math.nan, math.nan, 0.0)
        at += len(names)
    return points.astype(np.float32)


# ---- The animal, as pictures ----------------------------------------------------------------------------------------


def _face(draw: ImageDraw.ImageDraw, p: dict, w: int, h: int, side: int) -> None:
    """A face seen from its left (`side` 1) or its right (-1)."""

    def oval(x, y, rx, ry, gray):
        draw.ellipse([x - rx * h, y - ry * h, x + rx * h, y + ry * h], fill=gray)

    eye_l, eye_r, nose, top, low, chin = (p[n] for n in ("eye_l", "eye_r", "nose", "mouth_top", "mouth_low", "chin"))
    middle = (eye_l[0] + eye_r[0]) / 2
    back = middle - side * 0.13 * h
    draw.polygon([(back - 0.34 * h, 0.55 * h), (back + 0.3 * h, 0.6 * h), (back + 0.46 * h, 1.02 * h),
                  (back - 0.5 * h, 1.02 * h)], fill=66)
    oval(back, 0.45 * h, 0.4, 0.37, 74)
    ear = p["ear_l" if side == 1 else "ear_r"]  # the near one
    oval(ear[0], ear[1], 0.075, 0.095, 112)
    oval(ear[0], ear[1], 0.045, 0.06, 84)
    oval(middle, 0.4 * h, 0.27, 0.18, 138)
    jaw = (chin[1] + 0.035 * h + nose[1] - 0.06 * h) / 2
    oval((nose[0] + chin[0]) / 2, jaw, 0.185, (chin[1] + 0.035 * h - jaw) / h, 138)
    oval(nose[0], nose[1] + 0.06 * h, 0.15, 0.12, 152)
    for eye, lid in ((eye_l, p["lid_l"]), (eye_r, p["lid_r"])):
        opening = max(0.0, min(1.0, (eye[1] - lid[1]) / (0.07 * h)))
        oval(eye[0], eye[1], 0.05, 0.036, 116)
        oval(eye[0], eye[1], 0.042, max(0.004, 0.028 * opening), 26)
    for k in (-1, 1):
        oval(nose[0] + k * 0.02 * h, nose[1] + 0.012 * h, 0.009, 0.013, 60)
    drop = max(0.006, (low[1] - top[1]) / h - 0.055)
    middle_y = top[1] + 0.03 * h + drop / 2 * h
    oval((p["mouth_l"][0] + p["mouth_r"][0]) / 2, middle_y, 0.1, drop / 2 + 0.004, 34)
    if p["tongue"][2] > 0.5:
        oval(p["tongue"][0], p["tongue"][1], 0.04, 0.055, 186)


def _front(draw: ImageDraw.ImageDraw, p: dict, w: int, h: int, deg: np.ndarray) -> None:
    """The head from the front, as the page draws it: balls, turned by `deg`, the farthest first."""
    size, turn = _FRONT * h, rotation(*deg)

    def oval(x, y, rx, ry, gray):
        draw.ellipse([x - rx * size, y - ry * size, x + rx * size, y + ry * size], fill=gray)

    centers = np.array([c for c, _, _ in _BALLS], float) @ turn.T
    parts = []
    for (x, y, z), (_, radius, gray) in zip(centers, _BALLS):
        parts.append((z + max(0.6 * radius, 0.2), w / 2 + size * x, h / 2 - size * (y - 0.05), radius, radius, gray))
    seen = dict(zip(_ON_HEAD, (np.array(list(_ON_HEAD.values()), float) @ turn.T)[:, 2]))
    for s in "lr":
        eye, lid = p[f"eye_{s}"], p[f"lid_{s}"]
        opening = min(1.0, math.dist(eye[:2], lid[:2]) / (0.1 * size))
        if seen[f"eye_{s}"] > 0.1:
            parts.append((seen[f"eye_{s}"] + 1.2, eye[0], eye[1], 0.085, max(0.02, 0.085 * opening), 26))
    for q in sorted(parts, key=lambda q: q[0]):
        oval(*q[1:])
    for k in (-0.09, 0.09):
        x, y, z = turn @ (k, -0.25, 1.34)
        if turn[2] @ (k, 0.15, 0.38) > 0:  # on the near side of the muzzle
            oval(w / 2 + size * x, h / 2 - size * (y - 0.05), 0.035, 0.035, 50)
    gap = max(0.02, (math.dist(p["mouth_top"][:2], p["mouth_low"][:2]) / size - 0.06) / 2)
    around = [q for q in np.linspace(-0.95, 0.95, 25) if turn[2] @ (math.sin(q), 0, math.cos(q)) > 0]
    lips = [turn @ (0.38 * math.sin(q), -0.55 + side * gap * math.cos(q / 0.95 * math.pi / 2) - (side < 0) * gap, 0.96 + 0.38 * math.cos(q))
            for side, along in ((1, around), (-1, around[::-1])) for q in along]
    if len(around) > 1:
        draw.polygon([(w / 2 + size * x, h / 2 - size * (y - 0.05)) for x, y, _ in lips], fill=34)
    if p["tongue"][2] > 0.5:
        oval(p["tongue"][0], p["tongue"][1], 0.12, 0.17, 186)


def _body(draw: ImageDraw.ImageDraw, p: dict, w: int, h: int) -> None:
    def limb(*points, width, gray):
        draw.line([q[:2] for q in points], fill=gray, width=round(width * w), joint="curve")
        r = width * w / 2
        for x, y in (q[:2] for q in points):
            draw.ellipse([x - r, y - r, x + r, y + r], fill=gray)

    draw.rectangle([0.12 * w, 0.745 * h, 0.88 * w, 0.775 * h], fill=48)
    sl, sr, hl, hr = (p[n] for n in ("shoulder_l", "shoulder_r", "hip_l", "hip_r"))
    for hip, foot, out in ((hl, p["foot_l"], -1), (hr, p["foot_r"], 1)):
        limb(hip, (hip[0] + out * 0.17 * w, (hip[1] + foot[1]) / 2), foot, width=0.105, gray=84)
    r = 0.05 * w
    draw.polygon([(sl[0] - r, sl[1]), (sl[0], sl[1] - r), (sr[0], sr[1] - r), (sr[0] + r, sr[1]), (hr[0] + r, hr[1]),
                  (hr[0], hr[1] + r), (hl[0], hl[1] + r), (hl[0] - r, hl[1])], fill=96)
    x, y = (sl[0] + sr[0]) / 2, (sl[1] + sr[1]) / 2 - 0.125 * h
    draw.ellipse([x - 0.15 * w, y - 0.09 * h, x + 0.15 * w, y + 0.09 * h], fill=90)
    draw.ellipse([x - 0.1 * w, y - 0.045 * h, x + 0.1 * w, y + 0.075 * h], fill=138)
    for k in (-1, 1):
        draw.ellipse([x + k * 0.04 * w - 3, y - 0.012 * h - 3, x + k * 0.04 * w + 3, y - 0.012 * h + 3], fill=26)
    for s in "lr":
        limb(*(p[f"{n}_{s}"] for n in ("shoulder", "elbow", "wrist", "hand")), width=0.08, gray=112)


# ---- The session ----------------------------------------------------------------------------------------------------


@dataclass
class Session:
    """The made-up minutes. Times are µs from their start; `base_us` places them in lab time when they are read."""

    table: pagemsg.PageTable
    steps: list[pagemsg.PageStep]
    points: np.ndarray  # (sets, keypoints, 3), one set a step
    present: np.ndarray
    names: tuple[tuple[str, ...], ...]
    roles: tuple[str, ...]
    sizes: tuple[tuple[int, int], ...]  # each camera's, px
    deg: np.ndarray  # (sets, 3): the made-up head's turn, nod and tilt

    def placed(self, run: int, base_us: int) -> Iterator[tuple[int, bytes]]:
        """(when it is known, message): the table each second, and each step at its end."""
        table = replace(self.table, run=run)
        packed, number = pagemsg.pack_table(table), pagemsg.table_id(table)
        yield 0, packed
        for step in self.steps:
            at = step.lab_us + STEP_US
            if step.step % 20 == 0:
                yield at, packed
            states = tuple(replace(s, since_lab_us=s.since_lab_us and s.since_lab_us + base_us,
                                   today_from_us=None if s.today_from_us is None else s.today_from_us + base_us)
                           for s in step.states)
            yield at, pagemsg.pack_step(replace(step, run=run, table_id=number, lab_us=step.lab_us + base_us,
                                                states=states))

    def picture(self, slot: int, s: int, base_us: int) -> Picture:
        width, height = self.sizes[slot]
        scale = 320 / max(width, height)
        w, h = round(width * scale), round(height * scale)
        start = sum(len(n) for n in self.names[:slot])
        points = self.points[s, start:start + len(self.names[slot])]
        big = 2 * scale  # drawn at twice the size, then halved, so that edges are smooth
        at = {n: (float(x) * big, float(y) * big, float(p)) for n, (x, y, p) in zip(self.names[slot], points)}
        image = Image.new("L", (2 * w, 2 * h), 27)
        if self.roles[slot] == "face_front":
            _front(ImageDraw.Draw(image), at, 2 * w, 2 * h, self.deg[s])
        elif self.roles[slot].startswith("face"):
            _face(ImageDraw.Draw(image), at, 2 * w, 2 * h, 1 if self.roles[slot] == "face_left" else -1)
        else:
            _body(ImageDraw.Draw(image), at, 2 * w, 2 * h)
        return Picture(slot, s, base_us + s * STEP_US, w, h, image.reduce(2).tobytes(), scale,
                       tuple(tuple(float(v) for v in q) for q in points))

    def pictures(self, base_us: int, per_s: int, from_s: float = 0.0) -> Iterator[tuple[int, Picture]]:
        """(when it is known, picture), `per_s` a second for each camera that has one."""
        every = 1_000_000 // STEP_US // per_s
        for s in range(math.ceil(from_s * 1e6 / STEP_US / every) * every, len(self.points), every):
            if any(a <= s * STEP_US / 1e6 < b for a, b in STEPS_LOST):
                continue
            for slot in range(len(self.names)):
                if self.present[s] >> slot & 1:
                    yield s * STEP_US + STEP_US, self.picture(slot, s, base_us)

    def rewards(self, base_us: int) -> dict:
        return {"rewards": [{"lab_us": base_us + round(r * 1e6)} for r in REWARDS]}

    def console_at(self, seconds: float, base_us: int) -> dict:
        """What wl-xcon would say `seconds` into these minutes. All of it is made up."""
        def at(s: float) -> int:
            return base_us + round(s * 1e6)

        # All of it that was judged, the calm too: what the record leaves out is drawn as not measured.
        before, end = [], 0.0
        for a, b, state in (*BEFORE, (1 - DOWN_S / BEFORE_S, 1.0, None)):
            before.append({"from_us": at((end - 1) * BEFORE_S), "to_us": at((a - 1) * BEFORE_S), "states": []})
            if state:
                before.append({"from_us": at((a - 1) * BEFORE_S), "to_us": at((b - 1) * BEFORE_S), "states": [state]})
            end = b
        told = {s.step for s in self.steps if s.lab_us < seconds * 1e6}
        most = max(1, math.floor(seconds * 1e6 / STEP_US))
        share = {}
        for i, signal in enumerate(self.table.signals):
            known = sum(s.signals[i].state != 2 for s in self.steps if s.step in told)
            share[signal.name] = round(100 * (1 - min(known, most) / most), 1)
        body_share = {}
        for sensor in ("heart", "breath"):
            rates = [getattr(s.body, sensor) for s in self.steps if s.step in told]
            if any(rates):
                body_share[sensor] = round(100 * (1 - min(sum(r.state == 0 for r in rates), most) / most), 1)
        off = [e for e in EVENTS if e.kind == "camera_off" and e.start_s <= seconds < e.end_s]
        lost = sum(max(0.0, min(e.end_s, seconds) - max(e.start_s, seconds - 10)) for e in EVENTS
                   if e.kind == "camera_off")
        return {
            "session_start_us": at(-BEFORE_S), "before": before, "before_to_us": at(-DOWN_S),
            "not_drinking": {"judged_from_us": at(REWARDS[0] - BEFORE_S),
                             "spans": [{"from_us": at(DRY[0] + 11), "to_us": at(DRY[1])}]},
            "eyes": {"judging": [{"from_us": at(-BEFORE_S), "to_us": None}],  # None: it still does
                     "drowsy": [{"from_us": at(LID_LOW[0] + 5), "to_us": at(LID_LOW[1] + 5)}]},
            "own_model": True,
            "recording": {"pictures_lost_percent": round(100 * lost / 40, 1), "points_age_ms": 11,
                          "cameras": message.SLOTS - len(off), "hours_left": 61, "files_waiting": 3,
                          "not_measured_percent": share, "body_not_measured_percent": body_share},
        }


def make(sensors: bool = True) -> Session:
    """The three minutes, judged by the references; without `sensors`, on a rig with neither the pulse clip nor the breath
    probe. A few seconds of work."""
    rig = simrig.load_rig(FIXTURES / "rig.toml")
    run = simrig.draw(simrig.Script(EVENTS), rig, SECONDS, SEED)
    rate = run.rate_hz
    if rate * STEP_US != 1e6:
        raise ValueError("the mock-up's cameras do not take one set a step")
    times = np.arange(run.sets) / rate
    deg, error, found = _head(times, SEED)
    bodies = _bodies(times, SEED) if sensors else [pagemsg.PageBody()] * run.sets
    points = _keypoints(run, times, SEED, deg, found)
    signal_file = FIXTURES / "signals.toml"
    # A head's signal is judged only beside a calibration and a shape. These are the test files' own, the calibration another
    # rig's (so it is not checked against this one): "head still" reads neither, and no head is found with them here.
    calibration, shape = _parsed(HEAD_FILES[0]), Shape.load(HEAD_FILES[1])
    table = replace(signalsref.table_of(run, signalsref.signal_names(signal_file)),
                    head=message.HeadEntry(shape.label, calibration.id))
    signal_set = signalsref.load(signal_file, table)
    facts = simsound.load_daq(DAQ)
    samples = simsound.interleave(facts, simsound.fill(run, facts, SEED, SOUNDS))
    placed = np.floor(np.arange(len(samples)) * 1e9 / facts.rate_hz).astype(np.int64)
    sound = signalsref.SoundRef(facts, signal_set.sound, samples, placed)
    exposure_ns = round(rig.slots[0].camera.exposure_ms * 1e6)
    cuts = np.cumsum([0] + [len(n) for n in run.names])

    on = signalsref.SignalsRig(tuple(s.every for s in rig.slots), calibration, shape)
    signals, lines = signalsref.Signals(signal_set, rate, on), linesref.Lines(signal_set)
    records, drawn = [], []
    for s in range(run.sets):
        start = s * STEP_US * 1000
        status = tuple(run.status[s].tolist())
        present = sum(1 << k for k, what in enumerate(status) if what not in message.STATUS_NO_FRAME)
        features, _ = sound.features(start, start + exposure_ns)
        # The points it rests on, as `HeadFit` takes them: the shape's, measured, at or above the floor.
        seen = [slot for slot, k in signals.head_points if status[slot] == message.Status.MEASURED
                and np.isfinite(points[s, k]).all() and points[s, k, 2] >= signal_set.head.likelihood_floor]
        said = signals.step(s, points[s], status, _head_of(deg[s], error[s], bool(found[s]), seen), features)
        middle = start + exposure_ns // 2
        records.append(message.Record(
            set=s, mid_rig_ns=middle, rig_error_ns=0, mid_lab_ns=FOLDER_LAB_US * 1000 + middle, lab_error_ns=0,
            skipped=0, flags=0, present=present, status=status,
            keypoints=tuple(tuple(map(tuple, points[s, a:b].tolist())) for a, b in zip(cuts, cuts[1:])),
            points3d=(), signals=tuple(said), sound=tuple(features.tolist())))
        drawn.append(lines.step(points[s], status, features))

    state_set = statesref.load_states(FIXTURES / "states.toml", table, signal_set)
    # The animal's usual: five sessions like this one's first, quiet minute.
    quiet = statesref.States(state_set, statesref.Usual(), rate, on)
    for record in records[:round(45 * rate)]:
        quiet.step(record)
    usual = statesref.Usual(quiet.close("2026-12-23").sessions * state_set.sessions)

    page_table = linesref.page_table(signal_set, table, 1)
    states, out = statesref.States(state_set, usual, rate, on), []
    steps = linesref.Steps(signal_set, STEP_US * 1000, table.head)
    for record, row in zip(records, drawn):
        at = record.set / rate
        if any(a <= at < b for a, b in STEPS_LOST):
            continue
        done = steps.add(record, row)
        if done is not None:
            k = done.step  # one set a step
            out.append(replace(_filled(done, states.now(), deg[k], error[k], bool(found[k])), body=bodies[k]))
        states.step(record)
    return Session(page_table, out, points, run.present, run.names, run.roles,
                   tuple((s.camera.width_px, s.camera.height_px) for s in rig.slots), deg)


def _head_of(deg: np.ndarray, error: np.ndarray, found: bool, seen: list[int]) -> message.Head:
    """The made-up head as the signals read it. Its place never moves; `seen` has the slot of each point it rests on."""
    if not found:
        return message.Head(why=message.Why.LIKELIHOOD)
    noise = tuple(map(float, NOISE_SHARE * error))
    fit = tuple(map(float, 0.5 * error))
    return message.Head(0, 0, 0, sum(1 << slot for slot in set(seen)), len(seen), 0, (0.0,) * 3, (0.5,) * 3, (0.3,) * 3, (0.1,) * 3,
                        tuple(map(float, deg)), tuple(map(float, error)), fit, noise)


def _filled(step: pagemsg.PageStep, now, deg, error, found: bool) -> pagemsg.PageStep:
    """The step with the states it carries, its times counted from the session's start, and the made-up head. What the
    head's signals would say follows from it, as `states.md` has it: `facing_screen` and the two `turned`."""
    lab_us = step.lab_us - FOLDER_LAB_US
    at = lab_us / 1e6
    drowsy, restless, _ = (replace(s, since_lab_us=s.since_lab_us and s.since_lab_us - FOLDER_LAB_US) for s in now)
    if restless.today_from_us is not None:  # judged by these minutes' start, shown as the made-up session's
        restless = replace(restless, today_from_us=round(-BEFORE_S * 1e6))
    looking, turned = next((round(a * 1e6) for a, b in AWAY if a <= at < b), None), "left" if deg[0] >= 45 else None
    rough = found and HEAD_ROUGH[0] <= at < HEAD_ROUGH[1]
    out = (pagemsg.PageOut("facing_screen", 11 if rough else 7),) if rough or not found else ()
    if looking is not None:
        says = pagemsg.PageSource("turned_left", None, None) if turned else pagemsg.PageSource("facing_screen", None, None)
        away = pagemsg.PageState(1, 0, looking, (says,), out)
    elif out:
        away = pagemsg.PageState(2, out[0].why, 0, (), out)
    else:
        away = pagemsg.PageState(0, 0, 0, ())
    if found:
        three = [tuple(map(float, v)) for v in (deg, error, NOISE_SHARE * error)]
        head = pagemsg.PageHead(0, 0, *three, True, turned)
    else:
        head = pagemsg.PageHead(2, 7, None, None, None, True, turned)
    return replace(step, lab_us=lab_us, states=(drowsy, restless, away), head=head)


# ---- Serving the page and its data together -------------------------------------------------------------------------

_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}


class _Handler(page_server._Handler):
    """The page program's own answers, and beside them the page's files and wl-xcon's made-up part."""

    server: MockServer

    def do_GET(self) -> None:
        path = self.path.partition("?")[0]
        file = self.server.files.get(path)
        said = {"/mock/console.json": self.server.console, "/mock/rewards.json": self.server.rewards}.get(path)
        if (file is None and said is None) or not self._allowed_host():
            super().do_GET()
        elif file is not None:
            self._send(HTTPStatus.OK, file.read_bytes(), _TYPES[file.suffix])
        else:
            self._send(HTTPStatus.OK, json.dumps(said()).encode())


class MockServer(page_server.PageServer):
    def __init__(self, settings: Settings, store: Store):
        super().__init__(settings, store)
        self.RequestHandlerClass = _Handler
        files = [p for p in (*PAGE.iterdir(), *(PAGE / "fonts").iterdir()) if p.suffix in _TYPES]
        self.files = {"/" + p.relative_to(PAGE).as_posix(): p for p in files}
        self.files["/"] = PAGE / "behavior.html"
        self.console = dict
        self.rewards = dict


def play(session: Session, server: MockServer, run: int, from_s: float, per_s: int, stop: threading.Event) -> None:
    """Plays the session once, at its own pace; what came before `from_s` is given at once."""
    base_us = time.time_ns() // 1000 - round(from_s * 1e6)

    def now() -> int:
        return time.time_ns() // 1000 - base_us

    server.rewards = lambda: session.rewards(base_us)
    server.console = lambda: session.console_at(min(now() / 1e6, SECONDS), base_us)
    messages, pictures = session.placed(run, base_us), session.pictures(base_us, per_s, max(0.0, from_s - 60))
    message, picture = next(messages), next(pictures, None)
    while message is not None or picture is not None:
        first = message if picture is None or (message is not None and message[0] <= picture[0]) else picture
        if stop.wait(max(0.0, (first[0] - now()) / 1e6)):
            return
        if first is message:
            server.store.add_message(message[1])
            message = next(messages, None)
        else:
            server.store.add_picture(picture[1])
            picture = next(pictures, None)


def serve(port: int, from_s: float, sensors: bool = True) -> int:
    settings = replace(load_settings(FIXTURES / "page.toml"), port=port)
    session = make(sensors)
    server = MockServer(settings, Store(settings))
    stop, failed = threading.Event(), []

    def loop() -> None:
        run, start = 1, from_s
        try:
            while not stop.is_set():
                play(session, server, run, start, 10, stop)
                run, start = run + 1, 0.0
        except Exception as e:  # a page no longer fed would look like a camera program that stopped
            failed.append(e)
            server.shutdown()

    print(f"serving http://{settings.bind}:{server.server_port}/ (Ctrl-C stops it)", flush=True)
    feeding = threading.Thread(target=loop, daemon=True)
    feeding.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.stop()
        feeding.join(5)
    if failed:
        print(f"make_page_session: {failed[0]}", file=sys.stderr)
        return 1
    return 0


def write(out: Path, sensors: bool = True, per_s: int = 5) -> None:
    session = make(sensors)
    write_folder(out, (m for _, m in session.placed(1, FOLDER_LAB_US)),
                 (p for _, p in session.pictures(FOLDER_LAB_US, per_s)))
    (out / "rewards.json").write_text(json.dumps(session.rewards(FOLDER_LAB_US), indent=1) + "\n")
    (out / "console.json").write_text(json.dumps(session.console_at(SECONDS, FOLDER_LAB_US), indent=1) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", nargs="?", type=Path, help="the folder to write")
    parser.add_argument("--serve", action="store_true", help="serve the page and the session on 127.0.0.1, in a loop")
    parser.add_argument("--port", type=int, default=0, help="with --serve: the port; 0, the default, picks a free one")
    parser.add_argument("--from", dest="from_s", type=float, default=60.0, metavar="S",
                        help="with --serve: begin the first round this many seconds in (default 60, a full minute)")
    parser.add_argument("--no-sensors", action="store_true", help="a rig with neither the pulse clip nor the breath probe")
    args = parser.parse_args(argv)
    if args.serve == (args.out is not None):
        parser.error("give a folder to write, or --serve")
    if not 0 <= args.from_s < SECONDS:
        parser.error(f"--from is 0 up to {SECONDS:g}")
    if args.serve:
        return serve(args.port, args.from_s, not args.no_sensors)
    write(args.out, not args.no_sensors)
    return 0


if __name__ == "__main__":
    sys.exit(main())
