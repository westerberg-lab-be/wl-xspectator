"""The behavior page's mock-up (docs/mockups/behavior.html) in a real browser, over the page program itself, at the two
widths it must hold. The design: docs/superpowers/specs/2026-12-24-behavior-page-design.md.

Where there is no browser these are skipped, and with `WLXS_REQUIRE_BROWSER=1` (CI) that fails. The first one found is
used: an installed Chrome, or the one Playwright was told to fetch (`python -m playwright install chromium`).

One browser, one server and one store serve every test; each test is a new run of its own, so the store starts over.
`FAULTS` and `test_the_browser_test_can_fail` are wl-xgaze's (its tests/test_mockups.py), as `wl.yaml` says.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

import make_page_session as mock
from wl_xspectator import pagemsg as m
from wl_xspectator.page import load_settings
from wl_xspectator.page.source import FolderSource
from wl_xspectator.page.store import Picture, Store

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "docs" / "mockups"
OURS = ("behavior.html", "behavior.css", "behavior.js")
WIDTHS = ((1280, 860), (1920, 1080))
RUNS = itertools.count(1000)

CALM, DROWSY, RESTLESS, DRY, AWAY = "#133427", "#452d81", "#e6a646", "#67b2ea", "#6f809a"
PAPER, AMBER, AMBER_SOFT, TEAL, GROUND, NAVY = "#faf8f3", "#e6a646", "#382a12", "#12a5a1", "#0b111d", "#030711"
QUIET = "#55606f"

#: What overlaps, is cut, sticks out of its box or stands too close, each in words. Text is taken line by line, as drawn.
FAULTS = r"""() => {
  const faults = [], lines = [], shown = (r) => r.width > 0.5 && r.height > 0.5;
  const away = (n) => n.closest("[hidden], dialog:not([open])") || getComputedStyle(n).visibility === "hidden";
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    const text = node.textContent.trim(), box = node.parentElement;
    if (!text || box.closest("option, script, style") || away(box)) continue;
    if (box.closest("svg") && box.closest(".logo")) continue;  // the lab's mark: its parts touch by design
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = box.closest("svg") ? [box.getBoundingClientRect()] : [...range.getClientRects()].filter(shown);
    if (!rects.length) faults.push(`not shown: "${text}"`);
    for (const r of rects) lines.push({text: text.slice(0, 50), box, r});
  }
  for (const input of document.querySelectorAll("input.field, select.field")) {
    if (input.tagName === "INPUT" && input.scrollWidth > input.clientWidth) faults.push(`cut: "${input.value}" in its field`);
    lines.push({text: input.value, box: input, r: input.getBoundingClientRect()});
  }
  for (const drawn of document.querySelectorAll("svg.eye, svg.head-drawn, canvas, .cam, .lab input")) {
    lines.push({text: drawn.getAttribute("aria-label") || drawn.id || drawn.className, box: drawn, r: drawn.getBoundingClientRect()});
  }
  const inside = (r, b) => r.left >= b.left - 0.5 && r.right <= b.right + 0.5 && r.top >= b.top - 1.5 && r.bottom <= b.bottom + 1.5;
  for (const {text, box, r} of lines) {
    if (away(box)) continue;
    if (r.right > document.documentElement.clientWidth || r.left < 0) faults.push(`outside the page: "${text}"`);
    for (let up = box; up && up !== document.body; up = up.parentElement) {
      const style = getComputedStyle(up), b = up.getBoundingClientRect();
      const framed = style.borderTopWidth !== "0px" || style.overflow !== "visible" || style.backgroundColor !== "rgba(0, 0, 0, 0)" || up.tagName === "svg";
      if (framed && up !== box && !inside(r, b)) faults.push(`sticks out of its ${up.tagName.toLowerCase()}.${up.getAttribute("class")}: "${text}"`);
      if (framed && up === box && !box.matches("input, select, svg") && !inside(r, b)) faults.push(`sticks out of its box: "${text}"`);
    }
  }
  for (let a = 0; a < lines.length; ++a) {
    for (let b = a + 1; b < lines.length; ++b) {
      const p = lines[a], q = lines[b];
      if (away(p.box) || away(q.box)) continue;
      if (p.box.contains(q.box) || q.box.contains(p.box)) {
        if (p.box !== q.box && (p.box.matches("svg, input, select, .cam") || q.box.matches("svg, input, select, .cam"))) continue;  // named on purpose, inside the picture
      }
      const wide = Math.min(p.r.right, q.r.right) - Math.max(p.r.left, q.r.left), high = Math.min(p.r.bottom, q.r.bottom) - Math.max(p.r.top, q.r.top);
      if (wide > 1 && high > 3) faults.push(`over each other: "${p.text}" and "${q.text}"`);
      const flow = (n) => getComputedStyle(n).display === "inline" ? flow(n.parentElement) : n;  // one sentence with a bold word in it
      if (high > 3 && wide <= 1 && wide > -4 && flow(p.box) !== flow(q.box)) faults.push(`too close: "${p.text}" and "${q.text}"`);
    }
  }
  return faults;
}"""

MAGENTA = r"""() => [...document.querySelectorAll("body, body *")].filter((n) => {
  const style = getComputedStyle(n);
  return [style.color, style.backgroundColor, style.borderTopColor, style.fill, style.stroke].includes("rgb(201, 24, 123)");
}).length"""

#: The colors of a chart at lab times (µs), y CSS px down from its top: read as drawn.
COLORS = r"""([id, y, times]) => {
  draw();  // now, not up to a frame ago: on a slow machine the chart stands still between two frames, and the clock does not
  const canvas = document.getElementById(id), dense = canvas.width / canvas.clientWidth, c = canvas.getContext("2d");
  const now = Date.now() * 1000;
  return times.map((t) => {
    const x = canvas.clientWidth * (1 - (now - t) / 60e6);
    const [r, g, b, a] = c.getImageData(Math.round(x * dense), Math.round(y * dense), 1, 1).data;
    return a < 128 ? "#030711" : "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("");
  });
}"""


#: The colors at these shares of a chart's width, whatever any clock says.
SHARES = r"""([id, y, shares]) => {
  const canvas = document.getElementById(id), dense = canvas.width / canvas.clientWidth, c = canvas.getContext("2d");
  return shares.map((share) => {
    const [r, g, b, a] = c.getImageData(Math.min(canvas.width - 2, Math.round(share * canvas.width)), Math.round(y * dense), 1, 1).data;
    return a < 128 ? "#030711" : "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("");
  });
}"""


@pytest.fixture(scope="module")
def browser():
    try:
        from playwright import sync_api as sync
    except ImportError as no:
        if os.environ.get("WLXS_REQUIRE_BROWSER"):
            pytest.fail(f"no Playwright: {no}")
        pytest.skip("no Playwright: pip install -e '.[dev]'")
    with sync.sync_playwright() as playwright:
        tries = []
        for how in ({"channel": "chrome"}, {}):
            try:
                found = playwright.chromium.launch(**how)
                break
            except sync.Error as no:
                tries.append(str(no).splitlines()[0])
        else:
            if os.environ.get("WLXS_REQUIRE_BROWSER"):
                pytest.fail(f"no browser: {tries}")
            pytest.skip("no browser: python -m playwright install chromium")
        yield found
        found.close()


@pytest.fixture(scope="module")
def session():
    return mock.make()


def off(why=0):
    return m.PageState(2 if why else 0, why, 0, ())


def on(since_us=0, *sources):
    return m.PageState(1, 0, since_us, tuple(m.PageSource(*s) for s in sources))


#: In every step of these tests unless one says otherwise: the head is free.
HEAD = m.PageHead(0, 0, (31.5, -4.0, 2.25), (1.5, 2.0, 3.0), (0.5, 1.0, 1.5), True, None)
HEAD_LOST = m.PageHead(2, 10, None, None, None, False, None)


def head(turn=0.0, nod=0.0, tilt=0.0, error=2.0, side=None, provisional=True):
    return m.PageHead(0, 0, (turn, nod, tilt), (error,) * 3, (error / 4,) * 3, provisional, side)


def rate(value, error=1.3):
    return m.PageRate(0, 0, value, error)


def no_rate(why):
    return m.PageRate(2, why, None, None)


BODY = m.PageBody(rate(124.0), rate(31.0, 0.8))  # as the approved sketch has it


FACTORS = (("body_left", "sessions", 2.4), ("body_left", "today", 1.9))


# How long a test waits for the page before it fails. A wait ends as soon as the page is as asked, so this costs time only
# where a test fails. 8 s was too short for one run on 2026-12-26, on a shared runner that took 38 minutes for the suite.
PATIENCE_S = 20.0


class Stage:
    """The server, fed by a test: `begin` gives the page program the last minute and goes on, a step each 50 ms."""

    def __init__(self, session):
        self.session = session
        self.settings = load_settings(mock.FIXTURES / "page.toml")
        self.server = mock.MockServer(replace(self.settings, port=0), Store(self.settings))
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/"
        self.names = [s.name for s in session.table.signals]
        self.feeder = None

    def begin(self, states=None, signals=None, missing=lambda t: False, lab=True, until=None, first=-60.0, slots=(0, 1, 2, 3, 4),
              kept=None, table=None, usual=("past", "today"), out=lambda t: ((), ()), today_from=None,
              head=lambda t: HEAD, body=lambda t: m.PageBody(None, None), **console):
        """Times `t` are seconds from now, the past below 0.

        `states(t)` gives a step's three states; `signals(t)` {name: (state, why, value)}; `missing(t)` leaves a step out;
        `until` stops the steps; `slots` have live pictures; `kept` (from, to) has pictures to look back at;
        `usual` is what restless is judged against while it is; `out(t)` is what drowsy and restless, and looking away
        when it says a third, are judged without; `today_from` when its today began, the session's start if not given;
        `head(t)` is the step's head, `body(t)` its rates: neither sensor is set up if not given. The rest is wl-xcon's answer."""
        self.end()
        # Not on the second, and a step's number says nothing about lab time.
        self.zero = time.time_ns() // 1000
        run = next(RUNS)
        self.table = replace(table or self.session.table, run=run)
        number = m.table_id(self.table)
        names = {s.name for s in self.table.signals}  # a rig's settings name none that its table has not
        self.server.store.settings = replace(self.settings, signals={n: s for n, s in self.settings.signals.items() if n in names})
        calm = (off(), off(), off(5))
        store = self.server.store

        def step(k: int) -> None:
            t = k / 20
            if missing(t) or (until is not None and t >= until):
                return
            said = signals(t) if signals else {}
            rows = []
            for entry in self.table.signals:
                level = entry.line == "level"
                state, why, value = said.get(entry.name, (0, 0, -60.0 if level else 0.9))
                if entry.line == "none":
                    rows.append(m.PageSignal(state, why, None, None))
                else:
                    rows.append(m.PageSignal(state, why, value, -40.0 if level else 0.5))
            at = self.zero + k * 50_000 if lab else 0
            judged = [replace(s, out=o) for s, o in zip(states(t) if states else calm, (*out(t), ())[:3])]
            if judged[1].state != 2:
                since = self.zero - 90 * 60 * 10**6 if today_from is None else self.at(today_from)
                judged[1] = replace(judged[1], usual=usual, today_from_us=since if lab and "today" in usual else None)
            store.add_message(m.pack_step(m.PageStep(run, number, 5000 + k, at, tuple(rows), tuple(judged), head(t), body(t))))

        store.add_message(m.pack_table(self.table))
        for k in range(round(first * 20), 0):
            step(k)
        if kept:
            for k in range(round(kept[0] * 10), round(kept[1] * 10)):
                for slot in slots:
                    store.add_picture(self.picture(slot, 1000 + k, self.zero + k * 100_000))
        start, met = self.zero - 90 * 60 * 10**6, self.zero + round(first * 1e6)
        say = {"session_start_us": start, "before": [{"from_us": start, "to_us": met, "states": []}],
               "before_to_us": met,
               "not_drinking": {"judged_from_us": self.zero - 80 * 60 * 10**6, "spans": []},
               "eyes": {"judging": [], "drowsy": []}, "own_model": True,
               "recording": {"pictures_lost_percent": 0.0, "points_age_ms": 11, "cameras": 5, "hours_left": 61,
                             "files_waiting": 3, "not_measured_percent": {n: 0.0 for n in self.names},
                             "body_not_measured_percent": {"heart": 0.4, "breath": 12.5}}, **console}
        self.server.console = self.said = lambda: say
        self.server.rewards = lambda: {"rewards": [{"lab_us": self.at(t)} for t in (-50, -35, -22)]}
        stop = self.stop = threading.Event()

        def feed() -> None:
            for k in itertools.count():
                if stop.wait(max(0.0, (self.zero + (k + 1) * 50_000 - time.time_ns() / 1000) / 1e6)):
                    return
                step(k)
                if k % 4 == 0:
                    for slot in slots:
                        store.add_picture(self.picture(slot, 100_000 + k, self.zero + k * 50_000 if lab else 0))

        self.feeder = threading.Thread(target=feed, daemon=True)
        self.feeder.start()
        return self

    def at(self, t: float) -> int:
        return self.zero + round(t * 1e6)

    def picture(self, slot: int, number: int, lab_us: int) -> Picture:
        if slot not in self.pictures:
            self.pictures[slot] = self.session.picture(slot, 40, 0)
        if len(self.table.cameras[slot].keypoints) != len(self.pictures[slot].keypoints):
            raise AssertionError("another table's points")
        return replace(self.pictures[slot], set=number, lab_us=lab_us)

    pictures: dict = {}

    def end(self) -> None:
        if self.feeder:
            self.stop.set()
            self.feeder.join(5)
            self.feeder = None


@pytest.fixture(scope="module")
def shared(session):
    stage = Stage(session)
    yield stage
    stage.end()
    stage.server.stop()


@pytest.fixture
def stage(shared):
    shared.server.settings = shared.settings
    yield shared
    shared.end()


@pytest.fixture
def show(browser, stage):
    """Opens the page on what the stage plays. Anything the page complains of, or asks of elsewhere, fails the test."""
    opened, wrong, asked = [], [], []

    def open_page(size=WIDTHS[0], wait=True, script=None):
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        page.set_default_timeout(PATIENCE_S * 1000)
        page.on("pageerror", lambda e: wrong.append(str(e)))
        page.on("console", lambda line: wrong.append(line.text) if "Content Security" in line.text else None)
        page.on("request", lambda request: asked.append(request.url))
        if script:
            page.add_init_script(script)
        page.goto(stage.url)
        opened.append(page)
        if wait:
            until(page, "document.querySelectorAll('#labels .lab').length > 0")
            until(page, "document.fonts.status === 'loaded'")
            # Asked for once the stream is open and again for the table: the second answer is this table's.
            until(page, "performance.getEntriesByType('resource').filter((r) => r.name.endsWith('/steps')).length >= 2")
            # wl-xcon's part, answered or not: without it nothing is called calm.
            until(page, "performance.getEntriesByType('resource').some((r) => r.name.endsWith('console.json'))")
            page.wait_for_timeout(120)
        return page

    yield open_page
    for page in opened:
        page.close()
    assert not wrong
    assert all(url.startswith((stage.url, "blob:" + stage.url)) for url in asked), "nothing from another place"


def named(color: str) -> str:
    """The page's color this is, give or take what drawing on a graphics card rounds; a blend at an edge stays itself."""
    def parts(c):
        return [int(c[i:i + 2], 16) for i in (1, 3, 5)]

    for known in (CALM, DROWSY, RESTLESS, DRY, AWAY, PAPER, AMBER_SOFT, TEAL, GROUND, NAVY, QUIET):
        if max(abs(a - b) for a, b in zip(parts(color), parts(known))) <= 2:
            return known
    return color


def colors(page, chart: str, y: float, *times: int) -> list[str]:
    return [named(c) for c in page.evaluate(COLORS, [chart, y, list(times)])]


def shares(page, chart: str, y: float, *of: float) -> list[str]:
    return [named(c) for c in page.evaluate(SHARES, [chart, y, list(of)])]


def comes(page, get, want, seconds: float = PATIENCE_S) -> None:
    """`get()` is `want` before long: what the page shows follows what it is told by up to a second."""
    deadline = time.monotonic() + seconds
    while (got := get()) != want and time.monotonic() < deadline:
        page.wait_for_timeout(50)
    assert got == want


def bar(page, stage, name: str) -> float:
    """How far down the rows' chart the bar of signal `name` is, px."""
    return page.evaluate("""(i) => { const top = document.getElementById("rows").getBoundingClientRect().top;
        const row = document.querySelectorAll("#labels .lab")[i].getBoundingClientRect(); return row.top - top + 15.5; }""",
                         stage.names.index(name))


def point_at(page, stage, chart: str, t: float, y: float) -> None:
    """Puts the mouse where time `t` of the stage is drawn now. The chart moves on under it, however long the test took to get
    here: a place worked out from when the stage began would by then show another time."""
    box = page.locator("#" + chart).bounding_box()
    page.mouse.move(box["x"] + box["width"] * (1 - (time.time_ns() / 1000 - stage.at(t)) / 60e6), box["y"] + y)


def until(page, what: str, arg=None, seconds: float = PATIENCE_S):
    """Waits for a condition in the page, and returns what it was. Playwright's own wait evaluates a string there, which
    the page's policy (rightly) refuses."""
    deadline = time.monotonic() + seconds
    while not (got := page.evaluate(what, arg)):
        assert time.monotonic() < deadline, f"not within {seconds} s: {what}; the page says {text(page, '#words')!r}"
        page.wait_for_timeout(30)
    return got


def chips(page) -> list[str]:
    return page.locator("#chips .chip").all_inner_texts()


def wait_chips(page, *names: str) -> None:
    until(page, "(want) => [...document.querySelectorAll('#chips .chip')].map((c) => c.textContent).join() === want",
          ",".join(names))
    assert page.locator("#side-chips .chip").all_text_contents() == list(names)


def text(page, selector: str) -> str:
    return page.locator(selector).text_content()


# ---- The look ---------------------------------------------------------------------------------------------------------


def two_states(stage):
    return stage.begin(states=lambda t: (off(), on(stage_since(stage, -20), *FACTORS) if t >= -20 else off(),
                                         on(stage_since(stage, -8)) if t >= -8 else off()), kept=(-20, 0))


def stage_since(stage, t):
    return stage.at(t)


def four_states(stage):
    return stage.begin(states=lambda t: (on(stage.at(-30)), on(stage.at(-30), *FACTORS, ("shaking", "today", 3.2)),
                                         on(stage.at(-30))) if t >= -30 else (off(), off(), off()),
                       not_drinking={"judged_from_us": 1, "spans": [{"from_us": time.time_ns() // 1000 - 20 * 10**6,
                                                                     "to_us": 2**52}]})


def lost_camera(stage):
    body = ("hand_up_left", "moving", "in_chair")
    dead = {n: (2, 1, None) for n in body} | {n: (2, 4, None) for n in ("voice", "loud_noise")}
    return stage.begin(signals=lambda t: dead if t > -25 else {"hand_at_lever": (2, 7, 0.2)} if -40 < t < -35 else {},
                       states=lambda t: (off(), off(1) if t > -25 else off(), off(5)), slots=(0, 1, 3))


def three_s_gap(stage):
    return stage.begin(missing=lambda t: -30 <= t < -27 or -12 <= t < -11, kept=(-20, 0))


def silence(stage):
    return stage.begin(until=-10.0, slots=())


def lab_unknown(stage):
    return stage.begin(lab=False)


def learning(stage):
    return stage.begin(states=lambda t: (off(), off(9), off(5)), own_model=False,
                       not_drinking={"judged_from_us": 0, "spans": []})


def no_answer(stage):
    """wl-xcon says nothing: what is known without it, and what is not."""
    stage.begin(kept=(-20, 0))
    stage.server.console = silent_console


def silent_console():
    raise OSError("wl-xcon is down")


def body_out(stage):
    """A body camera stopped: restless is judged by the rest, and says so."""
    stage.begin(out=lambda t: ((), (m.PageOut("body_left", 1),)), slots=(0, 1, 3), usual=("today",))


def some_out(stage):
    """Everything calm, and judged without some of what should judge: the longest words."""
    face, body = (m.PageOut("face_right", 7),), (m.PageOut("body_left", 1), m.PageOut("body_right", 9), m.PageOut("shaking", 4))
    return stage.begin(out=lambda t: (face, body), usual=("today",), kept=(-20, 0),
                       not_drinking={"judged_from_us": 0, "spans": []}, own_model=False)


def blocked(stage):
    """The stereoscope hides the head from three cameras, and what is measured of it is too rough: the longest words."""
    dead = {n: (2, 10, None) for n in ("tongue_out", "mouth_open", "hand_up_left")} | {"moving": (2, 11, None)}
    faces, bodies = (m.PageOut("face_left", 10), m.PageOut("face_right", 10)), (m.PageOut("body_left", 10), m.PageOut("body_right", 11))
    return stage.begin(signals=lambda t: dead if t > -25 else {}, states=lambda t: (off(10), off(), off(11)),
                       out=lambda t: (faces, bodies), slots=(2, 3), head=lambda t: HEAD_LOST, kept=(-20, 0))


def late_today(stage):
    """The body cameras came late, so today's part of the usual did too: the side column's longest."""
    return stage.begin(usual=("today",), today_from=-40 * 60.0, own_model=False)


def simulated(stage):
    """The made-up session itself, at a lost camera and a dead microphone."""
    stage.end()
    stage.stop = threading.Event()
    stage.feeder = threading.Thread(target=mock.play, daemon=True,
                                    args=(stage.session, stage.server, next(RUNS), 110.0, 2, stage.stop))
    stage.feeder.start()


def eyes_stay(stage):
    return stage.begin(head=lambda t: None, kept=(-20, 0))


def turned_away(stage):
    return stage.begin(head=lambda t: head(-118, -31, -22, 3, "right"), states=lambda t: (off(), off(), on(stage.at(-30)) if t > -30 else off()))


def unsure_head(stage):
    rough = (m.PageOut("facing_screen", 11), m.PageOut("turned_left", 11), m.PageOut("turned_right", 11))
    return stage.begin(head=lambda t: head(-24, 10, 8, 9), states=lambda t: (off(), off(), off(11)), out=lambda t: ((), (), rough))


def lost_head(stage):
    """No head since 10 s ago, and the side it was last turned to: the longest words of its panel."""
    lost = m.PageHead(2, 10, None, None, None, True, "right")
    return stage.begin(head=lambda t: lost if t > -10 else head(-50, 0, 0, 3, "right"), states=lambda t: (off(), off(), off(10)))


def rates(stage):
    """As the sketch: both measured, a wide band for a while, breathing out after each reward."""
    def body(t):
        after = any(r <= t < r + 3.5 for r in (-50, -35, -22))
        return m.PageBody(rate(122 + 4 * math.sin(t / 9), 6.0 if -18 < t < -10 else 1.3), no_rate(6) if after else rate(31 + math.sin(t / 5), 0.8))

    return stage.begin(body=body, kept=(-20, 0))


def rates_and_states(stage):
    """Four states and the longest reasons at once, beside the longest words."""
    face, body = (m.PageOut("face_right", 7),), (m.PageOut("body_right", 1),)
    return stage.begin(states=lambda t: (on(stage.at(-30)), on(stage.at(-30), *FACTORS, ("shaking", "today", 3.2)), on(stage.at(-30))),
                       out=lambda t: (face, body), body=lambda t: m.PageBody(no_rate(4), no_rate(1)),
                       not_drinking={"judged_from_us": 1, "spans": [{"from_us": 1, "to_us": 2**52}]})


def rates_all_out(stage):
    """Every row of the page amber, each with another reason: the longest words over the last minute."""
    blocked(stage)
    dead = {n: (2, 10, None) for n in stage.names[:3]} | {"moving": (2, 11, None), "voice": (2, 4, None)}
    return stage.begin(signals=lambda t: dead, states=lambda t: (off(10), off(), off(11)), head=lambda t: HEAD_LOST,
                       body=lambda t: m.PageBody(no_rate(4), no_rate(3)), slots=(2, 3), kept=(-20, 0))


def breath_only(stage):
    return stage.begin(head=lambda t: None, body=lambda t: m.PageBody(None, rate(31.0)))


def zoomed_heart(page):
    page.click("[aria-label='Show Heart rate'] + button")


def zoomed_row(page):
    page.click("#labels .lab:nth-child(2) button")


def zoomed_head(page):
    page.click("#value-labels .lab:first-child button")


def three_hidden(page):
    for name in ("Mouth open", "Loud noise", "Head tilt"):
        page.click(f"[aria-label='Show {name}']")
    assert text(page, "#hidden-count") == "3 rows hidden"


def all_hidden(page):
    while page.locator(".labels input").count():
        page.locator(".labels input").first.click()


def look_back(page):
    page.locator("#rows").click(position={"x": 700, "y": 60})
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    until(page, "[...document.querySelectorAll('#pictures .under .num')].every((n) => n.textContent)")


def none_kept(page):
    page.locator("#rows").click(position={"x": 100, "y": 60})
    until(page, "[...document.querySelectorAll('#pictures .nothing:not([hidden])')].filter((n) => n.textContent === 'No pictures kept').length === 5")


SCENES = {
    "live": (lambda stage: stage.begin(kept=(-20, 0)), None), "two": (two_states, None), "four": (four_states, None),
    "camera": (lost_camera, None), "gap": (three_s_gap, None), "back": (two_states, look_back),
    "none-kept": (two_states, none_kept), "silence": (silence, None), "lab-unknown": (lab_unknown, None),
    "learning": (learning, None), "no-answer": (no_answer, None), "no-answer-back": (no_answer, look_back),
    "body-out": (body_out, None), "some-out": (some_out, None), "blocked": (blocked, None),
    "late-today": (late_today, None), "simulated": (simulated, None),
    "rates": (rates, None), "rates-states": (rates_and_states, None), "rates-out": (rates_all_out, None),
    "breath-only": (breath_only, None), "zoomed-heart": (rates, zoomed_heart), "rates-back": (rates, look_back),
    "eyes": (eyes_stay, None), "turned": (turned_away, None), "unsure": (unsure_head, None), "head-lost": (lost_head, None),
    "still": (lambda stage: stage.begin(signals=lambda t: {STILL: (1, 0, None)}), None),
    "zoomed": (three_s_gap, zoomed_row), "zoomed-head": (lost_head, zoomed_head), "zoomed-none": (lost_camera, zoomed_row),
    "hidden": (three_s_gap, three_hidden), "all-hidden": (lost_camera, all_hidden), "simulated-zoomed": (simulated, zoomed_head),
}


@pytest.mark.parametrize("scene", SCENES)
def test_nothing_overlaps_is_cut_or_crowded(stage, show, scene):
    begin, then = SCENES[scene]
    begin(stage)
    page = show()
    if scene.startswith("no-answer"):
        until(page, "document.getElementById('words').textContent.includes('not known')")
    elif scene != "silence":
        until(page, "/ h$/.test(document.getElementById('hours').textContent)")
    if not scene.startswith("no-answer") and scene not in ("silence", "blocked", "rates-out"):
        until(page, "document.querySelectorAll('#faces .cam img:not([hidden])').length === 2")
    if then:
        then(page)
        page.mouse.move(5, 5)  # what the mouse points at is explained on top of the chart
    if scene == "camera":
        assert "No picture" in text(page, "#pictures")
    for width, height in WIDTHS:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(120)  # two drawings
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert page.evaluate(FAULTS) == []
        assert page.evaluate(MAGENTA) <= 1
        if where := os.environ.get("WLXS_SCREENSHOTS"):
            page.screenshot(path=Path(where) / f"{scene}-{width}.png")
    missing = page.evaluate("[...document.fonts].filter((f) => f.status === 'error').map((f) => f.family)")
    assert not missing and page.evaluate("document.fonts.check('600 12px \"IBM Plex Sans Condensed\"')")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(3, 7, 17)"
    assert "Mock-up: simulated animal" in text(page, ".topbar")


@pytest.mark.parametrize("html, fault", [
    ('<p style="position:absolute;left:10px;top:10px">one</p><p style="position:absolute;left:20px;top:14px">two</p>', "over each other"),
    ('<div style="width:40px;overflow:hidden;white-space:nowrap">much too long for it</div>', "sticks out"),
    ('<button style="width:30px;white-space:nowrap;padding:0">too long</button>', "sticks out"),
    ('<div style="display:flex"><span>one</span><b style="display:block">two</b></div>', "too close"),
    ('<input class="field" style="width:30px" value="123456789">', "cut"),
    ('<p style="white-space:nowrap;margin-left:1250px">off the page at the right</p>', "outside the page"),
    ('<canvas style="position:absolute;left:0;top:0"></canvas><p>under a chart</p>', "over each other"),
])
def test_the_browser_test_can_fail(browser, tmp_path, html, fault):
    path = tmp_path / "bad.html"
    path.write_text(f"<!doctype html><meta charset=utf-8><body>{html}", encoding="utf-8")
    page = browser.new_page(viewport={"width": 1280, "height": 860})
    page.goto(path.as_uri())
    found = page.evaluate(FAULTS)
    page.close()
    assert any(fault in one for one in found), found


def test_only_the_labs_colors():
    """The navies that were retired, and the browser's own, are not near."""
    allowed = {"#030711", "#0b111d", "#0f1725", "#131f32", "#faf8f3", "#c9187b", "#12a5a1", "#67b2ea", "#6f809a",
               "#452d81", "#55606f",  # wl-style BRAND.md
               "#8ea0bc", "#0f3a44", "#5cba80", "#133427", "#e6a646", "#382a12", "#f07166", "#3c1b1a"}  # the console
    for name in ("console.css", *OURS):
        words = (FOLDER / name).read_text(encoding="utf-8")
        assert {color.lower() for color in re.findall(r"#[0-9a-fA-F]{6}\b", words)} <= allowed, name
        assert not re.search(r"opacity|rgba?\(|globalAlpha|: navy\b", words), name


def test_the_page_is_plain_and_takes_no_markup_from_data():
    html, script = ((FOLDER / n).read_text(encoding="utf-8") for n in ("behavior.html", "behavior.js"))
    assert html.startswith('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n')
    assert "Mock-up: simulated animal" in html
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(", script)
    assert not re.search(r"https?://", html) and re.findall(r"https?://\S+", script) == ['http://www.w3.org/2000/svg";']


def test_twelve_signals_and_the_cameras_fit_1280_by_860(stage, show, monkeypatch):
    """With the head posted. A free head's rows push the cameras' foot out of so low a window: rows can be hidden."""
    begin, posted = stage.begin, without_still(stage.session.table)
    monkeypatch.setattr(stage, "begin", lambda **how: begin(**{**how, "head": lambda t: None, "table": posted}))
    for scene in (two_states, lost_camera, no_answer, body_out, some_out, blocked):
        scene(stage)
        page = show()
        if scene is two_states:
            until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
            look_back(page)
        assert page.locator("#labels .lab").count() == 12
        until(page, "(least) => document.querySelectorAll('#pictures .cam img:not([hidden])').length >= least", 2 if scene is blocked else 3)
        assert page.evaluate("document.getElementById('cameras').getBoundingClientRect().bottom") <= 860
        rows = page.evaluate("[...document.querySelectorAll('#labels .lab')].map((n) => n.getBoundingClientRect().height)")
        assert set(rows) == {19}


def test_more_than_16_signals_scroll_in_their_box(stage, show):
    more = tuple(m.SignalEntry(f"extra_{i}", "confidence") for i in range(8))
    stage.begin(table=replace(stage.session.table, signals=stage.session.table.signals + more))
    page = show()
    box = page.evaluate("(() => { const s = document.getElementById('scroll'); return [s.clientHeight, s.scrollHeight]; })()")
    assert 16 * 19 <= box[0] <= 16 * 19 + 4 * 5 and box[1] >= 21 * 19, "16 rows, with the spaces between their groups"
    assert "extra_7" in page.locator("#labels .lab").all_text_contents(), "a signal with no label shows its own name"
    widths = page.evaluate("['rows', 'state'].map((id) => document.getElementById(id).clientWidth)")
    assert widths[0] == widths[1], "one time axis"


def test_a_zoomed_row_in_the_scrolled_box_is_seen_whole(stage, show):
    more = tuple(m.SignalEntry(f"extra_{i}", "confidence") for i in range(8))
    stage.begin(table=replace(stage.session.table, signals=stage.session.table.signals + more))
    page = show()
    page.locator("#labels .lab:last-child button").click()  # scrolls to it
    comes(page, lambda: page.locator("#labels .lab:last-child").bounding_box()["height"], 120)
    page.evaluate("document.getElementById('scroll').scrollTop = 1e4")
    page.wait_for_timeout(120)
    box, row = page.locator("#scroll").bounding_box(), page.locator("#labels .lab:last-child").bounding_box()
    assert box["y"] <= row["y"] and row["y"] + 120 <= box["y"] + box["height"] + 1
    assert page.locator("#value-labels .lab").count() == 3 and page.locator("#values").is_visible(), "the head's rows do not scroll"
    page.locator("#labels .lab:last-child input").click()
    assert text(page, "#hidden-count") == "1 row hidden" and page.locator("#labels .lab.open").count() == 0


def test_a_scroll_bar_that_takes_room_moves_no_time(stage, show):
    """On Linux and Windows a scroll bar has a width of its own. The strip, the rewards and the axis keep to the rows."""
    more = tuple(m.SignalEntry(f"extra_{i}", "confidence") for i in range(8))
    stage.begin(table=replace(stage.session.table, signals=stage.session.table.signals + more))
    page = show()
    page.evaluate("""() => {
        const wide = new CSSStyleSheet();
        wide.replaceSync('#scroll::-webkit-scrollbar { width: 21px; }');
        document.adoptedStyleSheets = [wide];
        layRows();
    }""")
    page.wait_for_timeout(200)
    bar = page.evaluate("(() => { const s = document.getElementById('scroll'); return s.offsetWidth - s.clientWidth; })()")
    assert bar == 21, "the test's own scroll bar"
    edges = page.evaluate("""['rows', 'state', 'marks', 'axis'].map((id) => {
        const r = document.getElementById(id).getBoundingClientRect(); return [r.left, r.right]; })""")
    assert all(edge == edges[0] for edge in edges), f"one time axis: {edges}"


# ---- The states -------------------------------------------------------------------------------------------------------


def test_each_state_has_its_color_and_its_name(stage, show):
    spans = {"drowsy": (-50, -45), "restless": (-40, -35), "away": (-20, -15)}

    def states(t):
        held = [a <= t < b for a, b in spans.values()]
        return tuple(on(stage.at(a)) if h else off() for h, (a, _) in zip(held, spans.values()))

    dry = {"judged_from_us": 1, "spans": []}
    stage.begin(states=states, not_drinking=dry)
    dry["spans"].append({"from_us": stage.at(-30), "to_us": stage.at(-25)})
    page = show()
    until(page, "document.getElementById('session-axis').textContent.length > 8")
    middles = [stage.at(t) for t in (-55, -47.5, -37.5, -27.5, -17.5, -5)]
    comes(page, lambda: colors(page, "state", 7, *middles), [CALM, DROWSY, RESTLESS, DRY, AWAY, CALM])
    assert colors(page, "state", 1, middles[1]) == [PAPER], "drowsy is outlined"
    assert page.locator("#key span").all_text_contents() == ["Calm", "Drowsy", "Restless", "Not drinking", "Looking away",
                                                             "Not measured"]
    point_at(page, stage, "state", -39.5, 7)  # restless goes on for 4.5 s more under the mouse
    assert text(page, "#tip").startswith("Restless, ")
    wait_chips(page, "Calm")
    for i, name in enumerate(("Drowsy", "Restless", "Looking away")):
        held = on(stage.at(-30), *(FACTORS if i == 1 else ()))
        stage.begin(states=lambda t: tuple(held if k == i else off() for k in range(3)))
        page = show()
        wait_chips(page, name)
        until(page, "document.getElementById('words').textContent.includes(', since ')")
        if i == 1:
            assert "moving 2.4 × its usual, 1.9 × the start of today, since " in text(page, "#words")


def test_two_states_are_striped(stage, show):
    two_states(stage)
    page = show()
    wait_chips(page, "Restless", "Looking away")
    row = colors(page, "state", 7, *(stage.at(-6 + k * 0.05) for k in range(100)))
    known = [c for c in row if c in (RESTLESS, AWAY)]
    turns = sum(a != b for a, b in zip(known, known[1:]))
    # 5 s are 71 px; stripes 7 px wide at 45 degrees turn every 9.9 px along the row.
    assert set(known) == {RESTLESS, AWAY} and 6 <= turns <= 8 and len(known) > 75
    four_states(stage)
    page = show()
    wait_chips(page, "Drowsy", "Restless", "Not drinking", "Looking away")
    row = colors(page, "state", 7, *(stage.at(-15 + k * 0.05) for k in range(200)))
    assert {DROWSY, RESTLESS, DRY, AWAY} <= set(row)


def test_a_short_state_does_not_vanish_from_the_whole_session(stage, show):
    zero = time.time_ns() // 1000
    a, b, far = zero - 45 * 60 * 10**6, zero - 44 * 60 * 10**6, zero - 2 * 3600 * 10**6
    stage.begin(before=[{"from_us": far, "to_us": a, "states": []}, {"from_us": a, "to_us": a + 10**6, "states": ["drowsy"]},
                        {"from_us": a + 10**6, "to_us": b, "states": []}])
    page = show()
    found = """() => { const canvas = document.getElementById("session"), c = canvas.getContext("2d");
      const row = c.getImageData(0, 7, canvas.width, 1).data; let n = 0;
      for (let i = 0; i < row.length; i += 4) n += Math.abs(row[i] - 0x45) < 3 && Math.abs(row[i + 1] - 0x2d) < 3;
      return n; }"""
    until(page, f"({found})() >= 2")


# ---- Not measured -----------------------------------------------------------------------------------------------------


def test_a_1_s_gap_is_dotted_and_a_3_s_gap_is_amber(stage, show):
    lone = {"voice": (2, 4, None)}
    stage.begin(missing=lambda t: -40 <= t < -39 or -30 <= t < -27,
                signals=lambda t: lone if -20 <= t < -19 or -15 <= t < -12 else {})
    page = show()
    for name, one, three in (("moving", -40, -30), ("voice", -40, -30), ("voice", -20, -15)):
        y = bar(page, stage, name)
        short = colors(page, "rows", y, *(stage.at(one + 0.15 + k * 0.05) for k in range(15)))
        assert set(short) == {NAVY, AWAY}, "dots on a break in the ground"
        long = colors(page, "rows", y, *(stage.at(three + 0.2 + k * 0.2) for k in range(13)))
        assert set(long) == {AMBER_SOFT}, "from its start"
        edge = set(colors(page, "rows", y - 2.5, *(stage.at(three + 0.2 + k * 0.05) for k in range(52))))
        assert AMBER in edge, "dashed amber"
    assert colors(page, "rows", bar(page, stage, "voice"), stage.at(-25)) == [GROUND]
    assert colors(page, "state", 7, stage.at(-39.5), stage.at(-29.5), stage.at(-27.5), stage.at(-19.5)) == [
        CALM, AMBER_SOFT, AMBER_SOFT, CALM]
    assert "All signals" in text(page, "#gaps") or "no data" in text(page, "#gaps")


def test_a_gap_says_the_reason_that_held_longest(stage, show):
    stage.begin(missing=lambda t: -30 <= t < -27, signals=lambda t: {"voice": (2, 4, None)} if -27 <= t < -26.8 else {})
    page = show()
    until(page, "document.getElementById('gaps').textContent.includes('All signals no data')")


def test_what_the_mouse_points_at_is_said_as_it_moves_on(stage, show):
    stage.begin(signals=lambda t: {"moving": (1, 0, 0.9)} if t < -10 else {})
    page = show()
    point_at(page, stage, "rows", -14, bar(page, stage, "moving"))
    assert text(page, "#tip").startswith("Moving: on")
    until(page, "document.getElementById('tip').textContent.startsWith('Moving: off')")


def test_a_short_lick_is_drawn(stage, show):
    stage.begin(signals=lambda t: {"tongue_out": (1, 0, 0.9)} if abs(t + 20) < 0.01 else {})
    page = show()
    row = colors(page, "rows", bar(page, stage, "tongue_out"), *(stage.at(-20.3 + k * 0.03) for k in range(20)))
    assert TEAL in row


def test_a_lost_camera_is_never_calm_or_off(stage, show):
    lost_camera(stage)
    page = show()
    wait_chips(page, "Not measured")
    assert "no picture from the camera" in text(page, "#words") and "No state holds" not in text(page, "#words")
    times = [stage.at(t) for t in (-23, -12, -2)]
    assert colors(page, "state", 7, *times) == [AMBER_SOFT] * 3
    for name in ("hand_up_left", "moving", "in_chair", "voice"):
        assert colors(page, "rows", bar(page, stage, name), *times) == [AMBER_SOFT] * 3
    assert "no picture from the camera" in text(page, "#gaps") and "no sound input" in text(page, "#gaps")
    assert "No picture" in text(page, "#pictures .view:nth-child(4)")


def test_a_camera_that_stops_does_not_leave_its_last_picture_as_live(stage, show):
    stage.begin()
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    stage.end()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 0")
    assert "since" in text(page, "#pictures")


def test_five_cameras_are_counted_and_shown(stage, show):
    assert len(stage.session.table.cameras) == 5
    stage.begin(kept=(-20, 0))
    page = show()
    until(page, "document.getElementById('recorded').textContent === 'all 5 cameras'")
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    names = ["Face left", "Face front", "Face right", "Body left", "Body right"]
    assert page.locator("#pictures .under span:first-child").all_text_contents() == names
    boxes = page.evaluate("[...document.querySelectorAll('#pictures .cam')].map((n) => [n.clientWidth, n.clientHeight])")
    assert abs(boxes[1][0] - boxes[1][1]) <= 1, "square"
    assert max(h for _, h in boxes) - min(h for _, h in boxes) <= 1, "all of one height"
    look_back(page)
    assert page.locator("#pictures .view").count() == 5 and page.locator("#faces .view").count() == 2
    page.click("#pictures .view:nth-child(2) .cam")
    assert text(page, "#big-title").startswith("Face front, ")
    # The front one stops: its place says so, and the count.
    stage.begin(slots=(0, 1, 2, 3))
    stage.said()["recording"]["cameras"] = 4
    page = show()
    until(page, "document.getElementById('recorded').textContent === '4 of 5 cameras'")
    assert "warned" in page.locator("#recorded").get_attribute("class")
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 4")
    assert "No picture yet" in text(page, "#pictures .view:nth-child(2)")


def test_a_front_picture_of_another_shape_stands_whole_in_its_square(stage, show, monkeypatch):
    """The real front camera's picture is a little wider than high: not cut, not stretched, and its points with it."""
    given = stage.picture
    monkeypatch.setattr(stage, "picture", lambda slot, number, at: replace(
        given(slot, number, at), **(dict(height=240, gray=bytes([90]) * (320 * 240)) if slot == 4 else {})))
    stage.begin()
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    got = page.evaluate("""() => { const f = document.querySelector('#pictures .view:nth-child(2) .cam'), i = f.querySelector('img');
        return [f.clientWidth - f.clientHeight, i.naturalWidth, i.naturalHeight, getComputedStyle(i).objectFit,
                f.querySelector('svg').getAttribute('viewBox')]; }""")
    assert abs(got[0]) <= 1 and got[1:] == [320, 240, "contain", "0 0 320 240"]


def test_blocked_and_too_rough_are_said_in_plain_words(stage, show):
    blocked(stage)
    page = show()
    wait_chips(page, "Not measured")
    until(page, "document.getElementById('words').textContent.includes('judged without')")
    words = text(page, "#words")
    assert "Drowsy: not measured, hidden by the stereoscope" in words and "Looking away: not measured, too rough" in words
    assert "Restless: judged without body left (hidden by the stereoscope), body right (too rough)" in words
    gaps = text(page, "#gaps")
    assert "hidden by the stereoscope" in gaps and "Moving too rough" in gaps
    assert "wl-xcon" not in words + gaps and "ab time unknown" not in words + gaps, "the page's own reasons are others"
    box = page.locator("#rows").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.9, box["y"] + bar(page, stage, "tongue_out"))
    assert "not measured, hidden by the stereoscope" in text(page, "#tip")
    assert colors(page, "rows", bar(page, stage, "tongue_out"), stage.at(-5)) == [AMBER_SOFT]


def test_silence_becomes_not_measured(stage, show):
    stage.begin()
    page = show()
    wait_chips(page, "Calm")
    stage.end()  # the camera program stops, and nothing says so
    stopped = time.time_ns() // 1000
    until(page, "document.querySelector('#chips .chip').textContent === 'Not measured'")
    assert 1.4e6 < time.time_ns() // 1000 - stopped < 7e6, "at gap_s, not before and not much after"
    page.wait_for_timeout(300)
    assert colors(page, "state", 7, stopped + 900_000) == [AMBER_SOFT]
    assert colors(page, "rows", bar(page, stage, "moving"), stopped + 900_000) == [AMBER_SOFT]
    assert "Nothing received from the camera computer since" in text(page, "#words")
    assert "All signals no data" in text(page, "#gaps") and "old" in text(page, "#age")
    assert text(page, "#recorded") == text(page, "#lost") == text(page, "#hours") == "not known"

    # A page opened after a stall: /steps holds an old, calm minute, and it is not now.
    stage.begin(until=-20.0, slots=())
    late = show()
    wait_chips(late, "Not measured")
    assert shares(late, "state", 7, 0.5, 0.995) == [CALM, AMBER_SOFT]
    assert shares(late, "rows", bar(late, stage, "moving"), 0.5, 0.995) == [GROUND, AMBER_SOFT]
    # The same with lab time unknown: nothing says how old the steps are, so none of them is shown as now.
    stage.begin(until=-1.0, lab=False, slots=())
    lost = show()
    wait_chips(lost, "Not measured")
    now = time.time_ns() // 1000
    assert colors(lost, "state", 7, now - 50 * 10**6, now - 2 * 10**6) == [AMBER_SOFT] * 2


@pytest.mark.parametrize("hours", [-1, 1])
def test_a_page_opened_after_a_stop_finds_the_silence_whatever_its_clock(stage, show, hours):
    """The steps stopped before the page was opened, and the browser's clock is an hour behind or ahead of the lab's."""
    stage.begin(until=-20.0, slots=())
    page = show(script=f"const real = Date.now.bind(Date); Date.now = () => real() + {hours * 3600_000};")
    wait_chips(page, "Not measured")
    # The minute it was given is drawn, up to the silence.
    assert shares(page, "state", 7, 0.5, 0.995) == [CALM, AMBER_SOFT]
    stopped = time.strftime("%H:%M:%S", time.localtime(stage.at(-20) / 1e6))
    assert f"Nothing received from the camera computer since {stopped}" in text(page, "#words")
    # Reading the same old minute again does not make it new.
    page.evaluate("() => { forget(false); return fetchSteps(); }")
    for _ in range(4):
        page.wait_for_timeout(100)
        assert chips(page) == ["NOT MEASURED"]


def test_a_page_opened_after_a_stop_never_says_calm(stage, show):
    """An old minute was all calm. Until a live step comes, nothing says that it is now, not even for a moment."""
    stage.begin(until=-20.0, slots=())
    page = show(wait=False, script="""window.seenChips = new Set();
        new MutationObserver(() => { for (const c of document.querySelectorAll('.chip')) seenChips.add(c.textContent); })
            .observe(document, {childList: true, subtree: true, characterData: true});""")
    wait_chips(page, "Not measured")
    until(page, "steps.size > 0")
    page.wait_for_timeout(1500)
    assert "Calm" not in page.evaluate("[...seenChips]")


def test_when_wl_xcons_answer_stops_nothing_is_called_calm(stage, show):
    """The faces cannot judge drowsy and the eye tracker does; then nothing says any more that it does."""
    stage.begin(states=lambda t: (off(1), off(), off(5)), own_model=False,
                eyes={"judging": [{"from_us": 0, "to_us": None}], "drowsy": []})
    page = show()
    wait_chips(page, "Calm")
    assert "judged by the eye tracker alone" in text(page, "#words")
    assert text(page, "#model") == "Not this animal’s own model"
    stage.server.console = silent_console
    stopped = time.time_ns() // 1000
    wait_chips(page, "Not measured")
    words = text(page, "#words")
    assert "Not drinking: not known, no answer from wl-xcon" in words and "No state holds" not in words
    assert "Drowsy: not measured, no picture from the camera" in words and "Not restless" in words
    assert "eye tracker" not in words
    assert text(page, "#model") == "This animal’s own model: not known"
    assert text(page, "#usual") == "past days and today", "our own to say"
    page.wait_for_timeout(1500)
    # What it had said stays said; since then it is not known.
    assert colors(page, "state", 7, stopped - 2_000_000, stopped + 1_500_000) == [CALM, AMBER_SOFT]
    stage.server.console = stage.said
    wait_chips(page, "Calm")


def test_with_no_answer_ever_what_is_known_is_said(stage, show):
    no_answer(stage)
    page = show()
    until(page, "document.getElementById('words').textContent.includes('Not drowsy, not restless')")
    assert chips(page) == ["NOT MEASURED"] and "Calm" not in text(page, "#side-chips")
    assert "Not drinking: not known, no answer from wl-xcon" in text(page, "#words")
    assert "Looking away: not set up yet" in text(page, "#words")
    assert page.locator("#model").is_visible() and text(page, "#model") == "This animal’s own model: not known"
    assert set(shares(page, "state", 7, 0.1, 0.5, 0.9)) == {AMBER_SOFT}
    box = page.locator("#state").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 7)
    assert text(page, "#tip").startswith("Not measured: no answer from wl-xcon")
    # A state that holds is still named.
    stage.begin(states=lambda t: (off(), on(stage.at(-30), *FACTORS) if t > -30 else off(), off(5)))
    stage.server.console = silent_console
    page = show()
    wait_chips(page, "Restless")


def test_looking_away_that_is_set_up_and_not_measured_is_not_calm(stage, show):
    stage.begin(states=lambda t: (off(), off(), off(1)))
    page = show()
    wait_chips(page, "Not measured")
    assert "Looking away: not measured, no picture from the camera" in text(page, "#words")


def test_the_eye_tracker_judges_only_the_time_it_did(stage, show):
    lost = lambda t: (off(1) if -50 <= t < -20 else off(), off(), off(5))  # noqa: E731
    eyes = {"judging": [], "drowsy": []}
    stage.begin(states=lost, eyes=eyes)
    eyes["judging"] += [{"from_us": stage.at(-50), "to_us": stage.at(-40)}, {"from_us": stage.at(-15), "to_us": None}]
    page = show()
    times = [stage.at(t) for t in (-55, -45, -30, -5)]
    comes(page, lambda: colors(page, "state", 7, *times), [CALM, CALM, AMBER_SOFT, CALM])


def test_what_the_sessions_record_leaves_out_is_not_measured(stage, show):
    zero = time.time_ns() // 1000
    start, half = zero - 90 * 60 * 10**6, zero - 45 * 60 * 10**6
    stage.begin(before=[{"from_us": start - 10**6, "to_us": half, "states": []}])
    page = show()
    comes(page, lambda: shares(page, "session", 7, 0.25, 0.75), [CALM, AMBER_SOFT])


def test_it_says_what_a_state_is_judged_without(stage, show):
    lost = (m.PageOut("body_left", 1), m.PageOut("body_right", 1), m.PageOut("shaking", 4))
    stage.begin(out=lambda t: ((), lost[:2]))
    page = show()
    wait_chips(page, "Calm")
    want = "Restless: judged without body left and body right (no picture from the camera)"
    assert want in text(page, "#words")
    # On, the same; and drowsy without a face camera, once it has been so for the setting and not for a step.
    unsure = (m.PageOut("face_right", 7),)
    stage.begin(states=lambda t: (off(), on(stage.at(-30), *FACTORS), off(5)), out=lambda t: (unsure if t > -8 else (), lost[2:]))
    page = show()
    wait_chips(page, "Restless")
    assert re.search(r"Restless moving 2\.4 .*, judged without shaking \(no sound input\)", text(page, "#words"))
    assert "Drowsy: judged without face right (points unsure)" in text(page, "#words")
    stage.begin(out=lambda t: (unsure if round(t * 20) % 10 == 0 else (), ()))
    page = show()
    wait_chips(page, "Calm")
    for _ in range(10):
        page.wait_for_timeout(60)
        assert "judged without" not in text(page, "#words")


def test_a_head_turned_away_says_that_facing_is_not_known(stage, show):
    turned = m.PageState(1, 0, 0, (m.PageSource("turned_left", None, None),))
    stage.begin(states=lambda t: (off(), off(), replace(turned, since_lab_us=stage.at(-30)) if t > -30 else off()),
                out=lambda t: ((), (), (m.PageOut("facing_screen", 7),) if t > -30 else ()))
    page = show()
    wait_chips(page, "Looking away")
    assert re.search(r"Looking away head turned from the screen.*, judged without facing screen \(points unsure\)",
                     text(page, "#words"))


@pytest.mark.parametrize("usual, why, words", [
    (("past", "today"), 0, "past days and today"), (("today",), 0, "not enough history"), (("past",), 0, "past days"),
    ((), 9, "learning"), ((), 1, "not in use")])
def test_it_says_which_usual_judges(stage, show, usual, why, words):
    stage.begin(states=lambda t: (off(), off(why), off(5)), usual=usual)
    page = show()
    until(page, "(want) => document.getElementById('usual').textContent === want", words)


def test_it_says_from_when_today_counts_when_that_was_late(stage, show):
    late_today(stage)
    page = show()
    want = time.strftime("today counted from %H:%M", time.localtime(stage.at(-40 * 60) / 1e6))
    until(page, "(want) => document.getElementById('today-from').textContent === want", want)
    assert page.locator("#today-from").is_visible() and text(page, "#usual") == "not enough history"
    # On time, within the session's first minute, or not in use, or of an unknown lab time: nothing is said.
    for how in (dict(), dict(today_from=-90 * 60 + 59.0), dict(usual=("past",)), dict(lab=False)):
        stage.begin(**how)
        page = show()
        until(page, "document.getElementById('usual').textContent.startsWith('past days')")
        assert page.locator("#today-from").is_hidden(), how
    stage.begin(today_from=-89 * 60.0)
    page = show()
    until(page, "!document.getElementById('today-from').hidden")
    # The camera computer falls silent: its usual is not known, and nothing is said of today.
    stage.end()
    until(page, "document.getElementById('usual').textContent === 'not known'")
    assert page.locator("#today-from").is_hidden()


def test_with_no_server_or_no_table_nothing_is_calm(browser, stage):
    page = browser.new_page()
    page.route("**/live", lambda route: route.abort())
    page.goto(stage.url)
    page.wait_for_timeout(200)
    assert chips(page) == ["NOT MEASURED"]
    page.close()


def test_looking_away_not_set_up_does_not_turn_the_strip_amber(stage, show):
    stage.begin(states=lambda t: (off(), off(), off(5)), not_drinking={"judged_from_us": 0, "spans": []})
    page = show()
    wait_chips(page, "Calm")
    assert colors(page, "state", 7, stage.at(-50), stage.at(-5)) == [CALM, CALM]
    until(page, "document.getElementById('words').textContent.includes('no reward yet')")
    assert "Looking away: not set up yet" in text(page, "#words")
    stage.begin(states=lambda t: (off(), off(9), off(5)))
    page = show()
    until(page, "document.getElementById('words').textContent.includes('learning its usual')")
    wait_chips(page, "Not measured")
    assert colors(page, "state", 7, stage.at(-50), stage.at(-5)) == [AMBER_SOFT] * 2


# ---- The free head ----------------------------------------------------------------------------------------------------


def panel(page) -> list[str]:
    return [text(page, f"#head-{n}") for n in ("pill", "turn", "nod", "tilt", "note")]


def test_the_head_stands_in_the_eyes_place_only_when_it_is_free(stage, show):
    stage.begin(head=lambda t: None)
    page = show()
    wait_chips(page, "Calm")
    assert page.locator("#eyes").is_visible() and page.locator("#head").is_hidden()
    assert page.locator("#value-labels .lab").count() == 0 and page.locator("#value-key").is_hidden()
    stage.begin()
    until(page, "!document.getElementById('head').hidden")
    assert page.locator("#eyes").is_hidden() and page.locator("#value-key").is_visible()
    assert page.locator("#value-labels .lab").all_text_contents() == [
        "Head turn45° left to right", "Head nod45° up to down", "Head tilt45° left to right"]
    heights = page.evaluate("[...document.querySelectorAll('#value-labels .lab')].map((n) => n.getBoundingClientRect().height)")
    assert heights == [30, 30, 30]


@pytest.mark.parametrize("begin, says, kind", [
    (lambda s: s.begin(head=lambda t: head(14, -12, -3)), ["Measured", "14° left ± 2°", "12° down ± 2°", "3° left ± 2°", ""], "ok"),
    (lambda s: s.begin(head=lambda t: head(0.3, 0.2, -0.4, 0.2)), ["Measured", "0° ± 1°", "0° ± 1°", "0° ± 1°", ""], "ok"),
    (lambda s: s.begin(head=lambda t: head(58, 4, 2, 3, "left"), states=lambda t: (off(), off(), on(1))),
     ["Turned left", "58° left ± 3°", "4° up ± 3°", "2° right ± 3°", "Looking away from the screen"], "neutral"),
    (turned_away, ["Turned right", "118° right ± 3°", "31° down ± 3°", "22° left ± 3°", "Looking away from the screen"], "neutral"),
    (unsure_head, ["Unsure", "24° right ± 9°", "10° up ± 9°", "8° right ± 9°", "Large error: more than the signals allow"], "warn"),
    (lost_head, ["Not measured", "–", "–", "–", "Not measured: hidden by the stereoscope. Last seen turned right"], "warn"),
    (lambda s: s.begin(head=lambda t: HEAD_LOST), ["Not measured", "–", "–", "–", "Not measured: hidden by the stereoscope"], "warn"),
])
def test_the_heads_situations_are_said(stage, show, begin, says, kind):
    begin(stage)
    page = show()
    comes(page, lambda: panel(page), says)
    assert page.locator("#head-pill").get_attribute("class") == f"pill {kind}"
    assert page.locator("#head-drawn .nohead").count() == (says[0] == "Not measured")
    assert page.locator("#head-drawn .skull").count() == (0 if says[0] == "Not measured" else 3)


STILL = "head_still"


def without_still(table):
    return replace(table, signals=tuple(s for s in table.signals if s.name != STILL), head_still=None)


def still(page) -> tuple[str, str]:
    """What the panel says of it, and what pointing at it does."""
    return text(page, "#head-still"), page.locator("#head-still").get_attribute("title") or ""


@pytest.mark.parametrize("begin, says, why", [
    (dict(signals=lambda t: {STILL: (1, 0, None)} if t > -4 else {}), "yes, for [4-7] s", ""),
    (dict(signals=lambda t: {STILL: (1, 0, None)} if t > -4 else {STILL: (2, 7, None)}), "yes, for [4-7] s", ""),
    (dict(signals=lambda t: {STILL: (1, 0, None)}), "yes, for over 1 min", ""),
    (dict(signals=lambda t: {STILL: (1, 0, None)}, first=-20.0), "yes, for over 2[0-3] s", ""),  # as far as this page sees
    (dict(signals=lambda t: {STILL: (1, 0, None)}, missing=lambda t: -9 <= t < -8), "yes, for ([89]|1[01]) s", ""),
    (dict(), "no, moving", ""),
    (dict(signals=lambda t: {STILL: (2, 10, None)}), "not measured", "hidden by the stereoscope"),
])
def test_the_panel_says_whether_the_head_is_still_and_for_how_long(stage, show, begin, says, why):
    stage.begin(**begin)
    page = show()
    comes(page, lambda: bool(re.fullmatch(says, still(page)[0])) and still(page)[1] == why, True)
    page.click("[aria-label='Show Head still']")  # its row is one like any other, and hiding it changes the row alone
    page.wait_for_timeout(200)
    assert re.fullmatch(says, still(page)[0]), still(page)


def test_a_silence_is_not_a_still_head(stage, show):
    stage.begin(signals=lambda t: {STILL: (1, 0, None)})
    page = show()
    comes(page, lambda: still(page)[0], "yes, for over 1 min")
    stage.end()
    comes(page, lambda: still(page), ("not measured", "no data"), 2.0)


def test_with_no_signal_for_it_nothing_is_said_of_still(stage, show):
    stage.begin(table=without_still(stage.session.table))
    page = show()
    comes(page, lambda: panel(page)[0], "Measured")
    assert page.locator("#head-still-line").is_hidden() and "Still" not in page.locator("#head").inner_text()


def test_a_state_with_a_rough_source_out_makes_the_head_unsure(stage, show):
    """`facing` too rough while `turned` is known: the state is judged, and the limit is passed all the same."""
    stage.begin(states=lambda t: (off(), off(), off()), out=lambda t: ((), (), (m.PageOut("facing_screen", 11),)))
    page = show()
    comes(page, lambda: panel(page)[0], "Unsure")
    stage.begin(states=lambda t: (off(), off(), off()), out=lambda t: ((), (), (m.PageOut("facing_screen", 7),)))
    page = show()
    comes(page, lambda: panel(page)[0], "Measured")


def test_provisional_is_said_for_a_shape_from_video_alone(stage, show):
    for provisional in (True, False):
        stage.begin(head=lambda t: head(provisional=provisional))
        page = show()
        comes(page, lambda: panel(page)[0], "Measured")
        assert page.locator("#head-shape").is_visible() == provisional


def test_silence_leaves_no_head_standing(stage, show):
    stage.begin(head=lambda t: head(20, 0, 0))
    page = show()
    comes(page, lambda: panel(page)[1], "20° left ± 2°")
    stage.end()
    comes(page, lambda: panel(page), ["Not measured", "–", "–", "–", "Not measured: no data"], 2.0)


def test_the_drawn_head_turns_as_the_front_camera_sees_it(stage, show):
    """The animal's left is right in the picture. The dark dots are its eyes and nostrils."""
    # Waited for and looked at in one step: between two, a pause in the data may rightly take the head away.
    middle = """(want) => { if (document.getElementById('head-drawn').dataset.key !== want) return null;
        const c = [...document.querySelectorAll('#head-drawn .hole')], s = document.querySelector('#head-drawn .skull');
        const mean = (k) => c.reduce((a, n) => a + Number(n.getAttribute(k)), 0) / c.length;
        const eyes = c.filter((n) => Number(n.getAttribute('r')) > 3).sort((a, b) => a.getAttribute('cx') - b.getAttribute('cx'));
        return [mean('cx') - 110, mean('cy') - 98, eyes.length > 1 ? eyes[1].getAttribute('cy') - eyes[0].getAttribute('cy') : 0]; }"""
    seen = {}
    for name, deg in {"ahead": (0, 0, 0), "left": (40, 0, 0), "right": (-40, 0, 0), "up": (0, 30, 0), "down": (0, -30, 0),
                      "tilt": (0, 0, 20)}.items():
        stage.begin(head=lambda t, deg=deg: head(*deg))
        page = show()
        seen[name] = until(page, middle, ",".join(map(str, deg)))
    assert abs(seen["ahead"][0]) < 1 and seen["left"][0] > 20 and seen["right"][0] < -20
    assert seen["up"][1] < seen["ahead"][1] - 10 and seen["down"][1] > seen["ahead"][1] + 10
    # Tilted toward its right shoulder, which is left in the picture: the crown goes left, so the eye at the right goes up.
    assert abs(seen["ahead"][2]) < 1 and seen["tilt"][2] < -5


def dashed(seen: list[str], ground: str) -> bool:
    """Gray dashes on `ground`: both are there, and any other color is a blend of the two, where a dash begins or ends within
    a pixel (it moves with the chart, so that is a matter of the moment)."""
    def blend(c):
        return all(min(a, b) - 2 <= v <= max(a, b) + 2 for v, a, b in
                   zip(*(bytes.fromhex(x[1:]) for x in (c, ground, AWAY))))

    return {ground, AWAY} <= set(seen) and all(map(blend, seen))


def line_or(color: str) -> str:
    """PAPER for a thin line's color, which shares its pixels with what is beside it; any other color itself."""
    return PAPER if int(color[1:3], 16) > 100 and color not in (AWAY, QUIET, AMBER) else color


def value_y(page, name: str, value: float, low=-45.0, high=45.0) -> float:
    """How far down the values' chart `value` of the row is drawn, px."""
    top, height = page.evaluate("""(name) => { const r = document.querySelector(`[aria-label='Show ${name}']`).parentElement.getBoundingClientRect();
        return [r.top - document.getElementById('values').getBoundingClientRect().top, r.height]; }""", name)
    return top + height - 2 - (value - low) / (high - low) * (height - 4)


def test_a_value_is_a_line_in_a_band_of_twice_its_error(stage, show):
    stage.begin(head=lambda t: head(20, 0, 20, 5) if not -30 <= t < -26 and not -15 <= t < -14 else HEAD_LOST)
    page = show()
    comes(page, lambda: panel(page)[1], "20° left ± 5°")
    at = stage.at(-40)
    said = {v: line_or(colors(page, "values", value_y(page, "Head turn", v), at)[0]) for v in (20, 27, 13, 35, 5)}
    assert said == {20: PAPER, 27: QUIET, 13: QUIET, 35: GROUND, 5: GROUND}, "10 degrees to each side of 20"
    # The tilt is positive toward its right shoulder, and left is up in both rows.
    assert line_or(colors(page, "values", value_y(page, "Head tilt", -20), at)[0]) == PAPER
    zero = colors(page, "values", value_y(page, "Head turn", 0), *(at + k * 20_000 for k in range(20)))
    assert dashed(zero, GROUND), zero
    middle = value_y(page, "Head turn", 0)
    assert set(colors(page, "values", middle, *(stage.at(-29.7 + k * 0.2) for k in range(17)))) == {AMBER_SOFT}
    assert AMBER in colors(page, "values", middle - 4, *(stage.at(-29.7 + k * 0.05) for k in range(60)))
    short = colors(page, "values", value_y(page, "Head turn", 20), *(stage.at(-14.8 + k * 0.05) for k in range(12)))
    assert set(short) == {NAVY}, "a short gap is a break, and no line crosses it"
    assert "Head hidden by the stereoscope" in text(page, "#gaps")
    point_at(page, stage, "values", -40, middle)
    assert text(page, "#tip").startswith("Head turn: 20° left ± 5°, ")
    point_at(page, stage, "values", -28, middle)
    assert text(page, "#tip").startswith("Head turn: not measured, hidden by the stereoscope")


# ---- The body's rates -------------------------------------------------------------------------------------------------


def said_rates(page) -> list[str]:
    """What stands beside the state's badge, one text a sensor."""
    return page.evaluate("[...document.querySelectorAll('#rates .rate')].map((r) => r.children.length ? [...r.children].map((n) => n.textContent).join(' ') : r.textContent)")


def notes(page) -> list[str]:
    return page.locator("#value-labels .lab small").all_text_contents()


def value_names(page) -> list[str]:
    return page.locator("#value-labels .lab button").evaluate_all("(all) => all.map((b) => b.firstChild.textContent)")


HEADS = ["Head turn", "Head nod", "Head tilt"]


@pytest.mark.parametrize("body, says, rows", [
    (BODY, ["Heart 124 a minute, ± 3", "Breath 31 a minute, ± 2"], ["Heart rate", "Breathing"]),
    # Twice the error, rounded up, and never "± 0".
    (m.PageBody(rate(99.6, 0.0001), rate(9.4, 2.0)), ["Heart 100 a minute, ± 1", "Breath 9 a minute, ± 4"], ["Heart rate", "Breathing"]),
    (m.PageBody(rate(124.0), None), ["Heart 124 a minute, ± 3"], ["Heart rate"]),
    (m.PageBody(None, no_rate(6)), ["Breath not measured, unsteady"], ["Breathing"]),
    (m.PageBody(), [], []),
])
def test_the_rates_stand_at_the_top_and_as_rows_for_the_sensors_there_are(stage, show, body, says, rows):
    stage.begin(body=lambda t: body)
    page = show()
    comes(page, lambda: said_rates(page), says)
    comes(page, lambda: value_names(page), rows + HEADS)
    names = page.locator("#shares .kv span:first-child").all_text_contents()
    assert len(names) == 13 + len(rows) and names[13:] == rows
    share = {"Heart rate": "0.4 %", "Breathing": "12.5 %"}
    comes(page, lambda: page.locator("#shares .num").all_text_contents()[13:], [share[r] for r in rows])
    if not rows:
        assert page.locator("#rates").is_hidden() and not re.search("Heart|Breath", page.locator("body").inner_text())


@pytest.mark.parametrize("why, words", [
    (1, "sensor box not heard"), (2, "input not in use"), (3, "sync signal missing"), (4, "nothing found: is it on the animal?"),
    (5, "signal too large"), (6, "unsteady"), (7, "starting"), (8, "no data")])
def test_each_reason_of_the_body_is_said_in_its_own_words(stage, show, why, words):
    """The numbers are the body message's: a signal's 1 beside them is still a camera."""
    stage.begin(body=lambda t: m.PageBody(no_rate(why), rate(31.0)), signals=lambda t: {"moving": (2, 1, None)})
    page = show()
    comes(page, lambda: said_rates(page)[:1], [f"Heart not measured, {words}"])
    look = page.locator("#rates .rate.out").evaluate("(n) => { const s = getComputedStyle(n); return [s.color, s.borderTopStyle, s.borderTopColor]; }")
    assert look == ["rgb(230, 166, 70)", "dashed", "rgb(230, 166, 70)"]
    gaps = text(page, "#gaps")
    assert f"Heart rate {words}" in gaps and "Moving no picture from the camera" in gaps and "Breathing" not in gaps
    point_at(page, stage, "values", -20, value_y(page, "Heart rate", 120, 90, 150))
    comes(page, lambda: text(page, "#tip").startswith(f"Heart rate: not measured, {words}"), True)
    assert PAPER not in map(line_or, colors(page, "values", value_y(page, "Heart rate", 124, 90, 150), *(stage.at(-40 + k) for k in range(30))))


@pytest.mark.parametrize("why, words", [(9, "juice was given"), (10, "reward times not heard")])
def test_the_reasons_of_a_reward_are_said_of_the_breath(stage, show, why, words):
    """A signal's 9 and 10 are other things, "learning its usual" and "hidden by the stereoscope"."""
    stage.begin(body=lambda t: m.PageBody(rate(124.0), no_rate(why)))
    page = show()
    comes(page, lambda: said_rates(page)[1:], [f"Breath not measured, {words}"])
    assert f"Breathing {words}" in text(page, "#gaps")


def test_a_rate_is_a_line_in_a_band_of_twice_its_error_and_a_gap_is_amber(stage, show):
    body = lambda t: m.PageBody(rate(120.0, 5.0), no_rate(6) if -30 <= t < -26 or -15 <= t < -14 else rate(30.0, 5.0))  # noqa: E731
    stage.begin(body=body)
    page = show()
    comes(page, lambda: value_names(page), ["Heart rate", "Breathing"] + HEADS)
    page.wait_for_timeout(120)
    at = stage.at(-40)
    seen = {v: line_or(colors(page, "values", value_y(page, "Heart rate", v, 90, 150), at)[0]) for v in (120, 127, 113, 134, 106)}
    assert seen == {120: PAPER, 127: QUIET, 113: QUIET, 134: GROUND, 106: GROUND}
    middle = value_y(page, "Breathing", 30, 10, 50)
    assert set(colors(page, "values", middle, *(stage.at(-29.7 + k * 0.2) for k in range(17)))) == {AMBER_SOFT}
    assert AMBER in colors(page, "values", middle - 4, *(stage.at(-29.7 + k * 0.05) for k in range(60)))
    assert set(colors(page, "values", value_y(page, "Breathing", 38, 10, 50), *(stage.at(-29.7 + k * 0.2) for k in range(17)))) == {GROUND}
    short = colors(page, "values", value_y(page, "Breathing", 36, 10, 50), *(stage.at(-14.8 + k * 0.05) for k in range(12)))
    assert set(short) == {NAVY}, "a short gap is a break"
    point_at(page, stage, "values", -40, middle)
    assert text(page, "#tip").startswith("Breathing: 30 a minute, ± 10, ")


def test_the_names_stand_beside_their_own_rows(stage, show):
    """The names and the chart are laid out apart: the spaces between the groups must be the same in both."""
    stage.begin(body=lambda t: BODY)
    page = show()
    comes(page, lambda: value_names(page), ["Heart rate", "Breathing"] + HEADS)
    for zoomed in (False, True):
        if zoomed:
            zoomed_heart(page)
        page.wait_for_timeout(120)
        tops = page.evaluate("""["rows", "values"].flatMap((id) => { const top = document.getElementById(id).getBoundingClientRect().top;
            return drawn(id).map((r) => [r.name, r.label.getBoundingClientRect().top - top - r.top, r.label.getBoundingClientRect().height - r.high]); })""")
        assert len(tops) == 18 and all(abs(a) < 0.6 and abs(b) < 0.6 for _, a, b in tops), tops


@pytest.mark.parametrize("body, range_, name, value, low, high", [
    (m.PageBody(rate(210.0, 1.0)), "90 to 240 a minute", "Heart rate", 210, 90, 240),
    (m.PageBody(rate(148.0, 1.5)), "90 to 180 a minute", "Heart rate", 148, 90, 180),  # the band alone leaves it
    (m.PageBody(rate(147.0, 1.5)), "90 to 150 a minute", "Heart rate", 147, 90, 150),
    (m.PageBody(rate(85.0, 1.0)), "60 to 150 a minute", "Heart rate", 85, 60, 150),
    (m.PageBody(None, rate(62.0, 0.5)), "10 to 70 a minute", "Breathing", 62, 10, 70),
    (m.PageBody(None, rate(8.0, 6.0)), "0 to 50 a minute", "Breathing", 8, 0, 50),  # no rate is below 0
])
def test_a_rate_outside_the_range_widens_it_and_is_drawn_whole(stage, show, body, range_, name, value, low, high):
    stage.begin(body=lambda t: body)
    page = show()
    comes(page, lambda: notes(page)[:1], [range_])
    page.wait_for_timeout(120)
    times = [stage.at(-40 + k * 0.5) for k in range(20)]
    assert set(map(line_or, colors(page, "values", value_y(page, name, value, low, high), *times))) == {PAPER}
    top, foot = value_y(page, name, high, low, high), value_y(page, name, low, low, high)
    assert set(colors(page, "values", top - 1, *times)) == {GROUND}, "nothing is cut at the top"
    assert set(colors(page, "values", foot + 1, *times)) == {GROUND}


def test_the_range_goes_back_after_a_minute_that_fits(stage, show):
    """Wide as long as one high value is in the minute drawn, and no longer."""
    stage.begin(body=lambda t: m.PageBody(rate(210.0 if t < -30 else 120.0)))
    page = show()
    comes(page, lambda: notes(page)[:1], ["90 to 240 a minute"])
    # Asked for the minutes that begin with the last high step, 4399, and with the one after it: no clock has a say.
    ranges = page.evaluate("[4399, 4400].map((first) => ownRange(rows.find((r) => r.key === 'body:heart'), first * STEP))")
    assert ranges == [{"low": 90, "high": 240}, {"low": 90, "high": 150}]
    # And as time goes on by itself: the high value leaves the minute 10 s from the start.
    stage.begin(body=lambda t: m.PageBody(rate(210.0 if t < -50 else 120.0)))
    page = show()
    comes(page, lambda: notes(page)[:1], ["90 to 150 a minute"], seconds=10 + PATIENCE_S)
    page.wait_for_timeout(120)
    assert line_or(colors(page, "values", value_y(page, "Heart rate", 120, 90, 150), stage.at(-20))[0]) == PAPER


def test_both_rates_rows_zoom_and_hide_while_their_gaps_go_on(stage, show):
    body = lambda t: BODY if t < -20 else m.PageBody(no_rate(4), no_rate(6))  # noqa: E731
    stage.begin(body=body)
    page = show()
    comes(page, lambda: value_names(page), ["Heart rate", "Breathing"] + HEADS)
    zoomed_heart(page)
    comes(page, lambda: ends(page), ["129 a minute", "119 a minute"])
    assert row_height(page, "Heart rate") == 120 and len(notes(page)) == 4, "open, the range stands at its ends alone"
    page.focus("[aria-label='Show Breathing']")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    comes(page, lambda: ends(page), ["34 a minute", "28 a minute"])
    assert row_height(page, "Heart rate") == 30 and row_height(page, "Breathing") == 120
    page.keyboard.press("Escape")
    assert row_height(page, "Breathing") == 30 and notes(page)[:2] == ["90 to 150 a minute", "10 to 50 a minute"]
    zoomed_heart(page)
    for name in ("Heart rate", "Breathing"):
        page.click(f"[aria-label='Show {name}']")
    assert value_names(page) == HEADS and text(page, "#hidden-count") == "2 rows hidden"
    page.wait_for_timeout(120)
    gaps = text(page, "#gaps")
    assert "Heart rate nothing found: is it on the animal?" in gaps and "Breathing unsteady" in gaps
    assert said_rates(page) == ["Heart not measured, nothing found: is it on the animal?", "Breath not measured, unsteady"]
    # Kept for the next visit, by the sensors' names; and the minute before is there again. Played anew without a step after it, and with
    # the page's clock held, so that the minute does not run out while the page is waited for.
    stage.begin(body=body, until=0.0)
    page.add_init_script("const held = performance.now(); performance.now = () => held;")
    page.reload()
    comes(page, lambda: text(page, "#hidden-count"), "2 rows hidden")
    page.click("#show-all")
    comes(page, lambda: value_names(page), ["Heart rate", "Breathing"] + HEADS)
    until(page, "newest !== null && newest.step === 4999 && steps.size >= 1200")
    page.evaluate("draw()")
    places = page.evaluate("(steps) => steps.map((n) => (n * STEP - shownFrom) / MINUTE)", [5000 - 30 * 20, 5000 - 10 * 20])
    assert line_or(shares(page, "values", value_y(page, "Heart rate", 124, 90, 150), places[0])[0]) == PAPER
    assert shares(page, "values", value_y(page, "Heart rate", 120, 90, 150), places[1]) == [AMBER_SOFT]


def test_a_zoomed_rate_does_not_go_below_0(stage, show):
    stage.begin(body=lambda t: m.PageBody(None, rate(8.0, 6.0)))
    page = show()
    comes(page, lambda: value_names(page), ["Breathing"] + HEADS)
    page.click("[aria-label='Show Breathing'] + button")
    comes(page, lambda: ends(page), ["20 a minute", "0 a minute"])


def test_a_missing_step_is_a_gap_in_the_rates_and_silence_leaves_none_standing(stage, show):
    stage.begin(body=lambda t: BODY, missing=lambda t: -30 <= t < -27)
    page = show()
    comes(page, lambda: said_rates(page), ["Heart 124 a minute, ± 3", "Breath 31 a minute, ± 2"])
    for name, middle, low, high in (("Heart rate", 120, 90, 150), ("Breathing", 30, 10, 50)):
        y = value_y(page, name, middle, low, high)
        assert set(colors(page, "values", y, *(stage.at(-29.7 + k * 0.2) for k in range(13)))) == {AMBER_SOFT}
    assert re.search("Heart rate, Breathing, Head no data", text(page, "#gaps"))
    stage.end()
    comes(page, lambda: said_rates(page), ["Heart not measured, no data", "Breath not measured, no data"])


def test_a_sensor_set_up_later_gets_its_place_and_one_taken_away_loses_it(stage, show):
    stage.begin(body=lambda t: m.PageBody(None, rate(31.0)))
    page = show()
    comes(page, lambda: value_names(page), ["Breathing"] + HEADS)
    stage.begin(body=lambda t: BODY, first=-1.0)
    comes(page, lambda: value_names(page), ["Heart rate", "Breathing"] + HEADS)
    assert page.locator("#shares .kv").count() == 15
    stage.begin(first=-1.0)
    comes(page, lambda: value_names(page), HEADS)
    assert page.locator("#shares .kv").count() == 13 and page.locator("#rates").is_hidden()


def test_a_sensor_that_comes_while_a_row_is_zoomed_gets_its_share(stage, show):
    """The rows are laid out by the click, before the next drawing: that must not pass for the shares too."""
    stage.begin(body=lambda t: m.PageBody(None, rate(31.0)))
    page = show()
    comes(page, lambda: value_names(page), ["Breathing"] + HEADS)
    names = page.evaluate("""() => {
        keep({...newest, step: newest.step + 1, body: {heart: newest.body.breath, breath: newest.body.breath}});
        zoom("body:breath");
        draw();
        return [...document.querySelectorAll("#shares .kv span:first-child")].map((n) => n.textContent).slice(13);
    }""")
    assert names == ["Heart rate", "Breathing"]


# ---- Zooming a row, and hiding one ------------------------------------------------------------------------------------


def ends(page) -> list[str]:
    return page.locator(".lab .top-end, .lab .low-end").all_text_contents()


def row_height(page, name: str) -> float:
    return page.locator(f"[aria-label='Show {name}']").locator("..").bounding_box()["height"]


def test_a_click_on_a_name_zooms_its_axis_and_a_second_puts_it_back(stage, show):
    wave = lambda t: 0.7 + 0.1 * (round(t) % 2)  # noqa: E731
    stage.begin(signals=lambda t: {"moving": (0, 0, wave(t)), "voice": (0, 0, -42.0 if t < -30 else -52.0)},
                head=lambda t: head(10 if t < -30 else 14, 0, 0, 1))
    page = show()
    moving, voice, turn = (page.get_by_role("button", name=n) for n in ("Moving", "Voice", "Head turn"))
    before = page.locator("#rows").bounding_box()["height"]
    assert moving.get_attribute("aria-expanded") == "false" and ends(page) == []
    moving.click()
    comes(page, lambda: ends(page), ["0.80", "0.70"])
    assert row_height(page, "Moving") == 120 and moving.get_attribute("aria-expanded") == "true"
    comes(page, lambda: page.locator("#rows").bounding_box()["height"], before + 101)
    # The line fills the row: at its top and at its foot in turn. The threshold, 0.5, is not in the range and not drawn.
    top = page.evaluate("rows.find((r) => r.name === 'Moving').top")
    times = [stage.at(-40 + k * 0.05) for k in range(60)]
    for y in (top + 2, top + 114):
        assert PAPER in map(line_or, colors(page, "rows", y, *times))
    # One at a time; a level in dB.
    voice.click()
    comes(page, lambda: ends(page), ["−42 dB", "−52 dB"])
    assert row_height(page, "Moving") == 19 and row_height(page, "Voice") == 120
    # A head row, its band included: 10 - 2 and 14 + 2.
    turn.click()
    comes(page, lambda: ends(page), ["16° left", "8° left"])
    assert row_height(page, "Head turn") == 120 and row_height(page, "Voice") == 19
    comes(page, lambda: page.locator("#rows").bounding_box()["height"], before)
    y = value_y(page, "Head turn", 10, 8, 16)
    comes(page, lambda: line_or(colors(page, "values", y, stage.at(-40))[0]), PAPER)
    turn.click()
    assert ends(page) == [] and row_height(page, "Head turn") == 30


def test_the_name_is_reached_and_pressed_by_key(stage, show):
    stage.begin()
    page = show()
    comes(page, lambda: page.locator("#value-labels .lab").count(), 3)
    page.focus("[aria-label='Show Head nod']")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    assert row_height(page, "Head nod") == 120
    focused = "document.activeElement.textContent"
    assert page.evaluate(focused).startswith("Head nod"), "the keyboard keeps its place"
    page.keyboard.press("Escape")
    assert row_height(page, "Head nod") == 30 and page.evaluate(focused).startswith("Head nod")
    page.keyboard.press("Space")
    assert row_height(page, "Head nod") == 120
    # Escape closes an enlarged picture first, and only that.
    page.locator("#pictures .cam").first.click()
    page.keyboard.press("Escape")
    assert not page.evaluate("document.getElementById('big').open") and row_height(page, "Head nod") == 120
    page.focus("[aria-label='Show Voice']")
    page.keyboard.press("Space")
    assert text(page, "#hidden-count") == "1 row hidden"
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Show Loud noise"


def test_the_last_row_hidden_by_key_hands_the_focus_to_show_all(stage, show):
    """Not to the name of the row before it, where Space would zoom."""
    stage.begin()
    page = show()
    comes(page, lambda: page.locator("#value-labels .lab").count(), 3)
    page.focus("[aria-label='Show Head tilt']")
    page.keyboard.press("Space")
    assert page.evaluate("document.activeElement.id") == "show-all" and text(page, "#hidden-count") == "1 row hidden"
    page.keyboard.press("Enter")
    assert page.locator(".labels .lab").count() == 16


def test_the_focus_stays_with_its_row_when_the_table_changes(stage, show):
    """Space must not hide or zoom another row than the one that was reached."""
    stage.begin()
    page = show()
    page.focus("[aria-label='Show Voice']")
    stage.server.store.add_message(m.pack_table(replace(stage.table, signals=stage.table.signals[::-1])))
    until(page, "page.table.signals[0].name !== 'tongue_out'")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Show Voice"


def test_a_signal_named_like_a_part_of_every_object(stage, show):
    """No share is known of it: not one that JavaScript has for every object."""
    table = stage.session.table
    odd = (m.SignalEntry("__proto__", "none"), m.SignalEntry("constructor", "none"))
    stage.begin(table=replace(table, signals=(*odd, *table.signals)))
    page = show()
    comes(page, lambda: text(page, "#head-pill"), "Measured")
    assert page.locator("#shares .num").all_text_contents()[:3] == ["not known", "not known", "0.0 %"]


def test_a_zoomed_row_with_a_gap_and_one_with_no_value(stage, show):
    dead = {"voice": (2, 4, None)}
    stage.begin(signals=lambda t: {"moving": (2, 1, None)} | dead if -30 <= t < -26 else dead, head=lambda t: HEAD_LOST)
    page = show()
    page.get_by_role("button", name="Moving").click()
    comes(page, lambda: ends(page), ["0.95", "0.85"])
    foot = page.evaluate("rows.find((r) => r.name === 'Moving').top") + 116.5
    assert set(colors(page, "rows", foot, *(stage.at(-29.7 + k * 0.2) for k in range(17)))) == {AMBER_SOFT}
    assert PAPER not in colors(page, "rows", foot - 57, stage.at(-28)), "no line across it"
    page.get_by_role("button", name="Voice").click()
    comes(page, lambda: ends(page), ["no value", ""])
    assert row_height(page, "Voice") == 120
    page.get_by_role("button", name="Head turn").click()
    comes(page, lambda: ends(page), ["no value", ""])
    page.wait_for_timeout(100)
    assert colors(page, "values", 60, stage.at(-30)) == [AMBER_SOFT]


def test_a_zoomed_range_changes_in_steps(stage, show):
    """A noisy angle under the same few round numbers, not a range that follows each of its values."""
    stage.begin(head=lambda t: head(10 + 0.9 * ((round(t * 20) * 7919) % 100) / 100, 0, 0, 1))
    page = show()
    page.get_by_role("button", name="Head turn").click()
    comes(page, lambda: len(ends(page)) == 2 and all(ends(page)), True)
    seen = set()
    for _ in range(25):
        seen.add(tuple(ends(page)))
        page.wait_for_timeout(50)
    assert seen == {("13° left", "8° left")}


def test_a_zoomed_range_narrows_once_the_minute_no_longer_needs_it(stage, show):
    """Not at the moment a high value leaves at the left, but within a few seconds: `SETTLE_MS`."""
    stage.begin(head=lambda t: head(40 if t < -55 else 10, 0, 0, 1))
    page = show()
    page.get_by_role("button", name="Head turn").click()
    comes(page, lambda: ends(page), ["45° left", "5° left"])
    comes(page, lambda: ends(page), ["12° left", "8° left"], seconds=14)


def test_a_threshold_outside_a_zoomed_range_is_not_drawn_at_its_edge(stage, show):
    stage.begin(signals=lambda t: {"moving": (0, 0, 0.75)})
    page = show()
    page.get_by_role("button", name="Moving").click()
    comes(page, lambda: ends(page), ["0.80", "0.70"])
    page.wait_for_timeout(100)
    top, times = page.evaluate("rows.find((r) => r.name === 'Moving').top"), [stage.at(-40 + k * 0.05) for k in range(60)]
    for foot in (113, 114):  # the threshold, 0.5, is under the range's foot
        assert set(colors(page, "rows", top + foot, *times)) == {GROUND}


@pytest.mark.parametrize("zoomed", [False, True])
def test_no_line_crosses_the_row_where_a_turn_goes_past_180_degrees(stage, show, zoomed):
    """From 179 degrees left to 179 right is a turn of 2 degrees, not one through 0."""
    stage.begin(head=lambda t: head(179 if round(t) % 2 else -179, 0, 0, 0.1))
    page = show()
    comes(page, lambda: page.locator("#value-labels .lab").count(), 3)
    if zoomed:
        zoomed_head(page)
        comes(page, lambda: ends(page), ["200° left", "200° right"])
    page.wait_for_timeout(100)
    quarter = page.evaluate("rows.find((r) => r.name === 'Head turn').high") / 4
    times = [stage.at(-40 + k * 0.01) for k in range(400)]  # four times past 180 degrees
    assert set(colors(page, "values", quarter, *times)) == {GROUND}


def test_hidden_rows_leave_the_chart_and_come_back(stage, show):
    stage.begin()
    page = show()
    comes(page, lambda: page.locator("#value-labels .lab").count(), 3)
    assert page.locator("#show-all").is_hidden() and text(page, "#hidden-count") == ""
    three_hidden(page)
    assert page.locator("#labels .lab").count() == 11 and page.locator("#value-labels .lab").count() == 2
    comes(page, lambda: page.locator("#rows").bounding_box()["height"], 11 * 19 + 3 * 5)
    # A choice is kept for the next visit, by the row's name.
    page.reload()
    comes(page, lambda: text(page, "#hidden-count"), "3 rows hidden")
    names = page.locator(".labels .lab").all_text_contents()
    assert len(names) == 13 and not any(n.startswith(("Mouth open", "Loud noise", "Head tilt")) for n in names)
    page.click("#show-all")
    assert page.locator(".labels .lab").count() == 16 and page.locator("#show-all").is_hidden()
    page.reload()
    comes(page, lambda: page.locator(".labels .lab").count(), 16)
    assert page.locator("[aria-label*='State']").count() == 1 and page.locator("[aria-label='Show State']").count() == 0


@pytest.mark.parametrize("script", [
    "Object.defineProperty(window, 'localStorage', {get() { throw new Error('none'); }});",
    "localStorage.setItem('behavior.hidden', '{\"not\": \"a list\"}');", "localStorage.setItem('behavior.hidden', '[[');",
    "localStorage.setItem('behavior.hidden', '[\"signal:of another rig\", 3]');"])
def test_a_browser_that_keeps_nothing_shows_every_row(stage, show, script):
    stage.begin()
    page = show(script=script)
    comes(page, lambda: page.locator(".labels .lab").count(), 16)
    assert text(page, "#hidden-count") == ""
    page.click("[aria-label='Show Voice']")
    assert page.locator(".labels .lab").count() == 15 and text(page, "#hidden-count") == "1 row hidden"


def test_every_row_hidden(stage, show):
    lost_camera(stage)
    page = show()
    comes(page, lambda: page.locator("#value-labels .lab").count(), 3)
    all_hidden(page)
    assert text(page, "#hidden-count") == "16 rows hidden" and page.locator("#show-all").is_visible()
    assert page.evaluate("document.activeElement.id") == "show-all"
    page.wait_for_timeout(150)
    # Its drawing alone: the state, the strip, the words and the shares go on.
    assert chips(page) == ["NOT MEASURED"] and colors(page, "state", 7, stage.at(-12)) == [AMBER_SOFT]
    assert page.locator("#shares .kv").count() == 13
    gaps = text(page, "#gaps")
    for name in ("Left hand raised", "Moving", "In the chair", "Voice", "Loud noise"):
        assert name in gaps
    page.click("#show-all")
    assert page.locator(".labels .lab").count() == 16


def test_a_hidden_rows_gap_is_still_named(stage, show):
    """Four signals out are said as two and "2 more"; a hidden one is never among the "more"."""
    names = ("tongue_out", "mouth_open", "moving", "in_chair")
    stage.begin(signals=lambda t: {n: (2, 1, None) for n in names} if t > -20 else {},
                head=lambda t: HEAD_LOST if t > -20 else HEAD)
    page = show()
    comes(page, lambda: "Tongue out, Mouth open and 2 more no picture from the camera" in text(page, "#gaps"), True)
    for name in ("In the chair", "Head turn", "Head nod", "Head tilt"):
        page.click(f"[aria-label='Show {name}']")
    comes(page, lambda: "In the chair, Tongue out and 2 more no picture from the camera" in text(page, "#gaps"), True)
    assert "Head hidden by the stereoscope" in text(page, "#gaps")
    assert page.evaluate("getComputedStyle(document.getElementById('gaps')).color") == "rgb(230, 166, 70)"


@pytest.mark.parametrize("chart", ["rows", "values"])
def test_a_click_in_the_chart_after_hiding_and_zooming_names_the_right_moment(stage, show, chart):
    stage.begin(kept=(-59, 0), signals=lambda t: {"moving": (1, 0, 0.9)} if t < -10 else {})
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    for name in ("Tongue out", "Mouth open", "Head turn"):
        page.click(f"[aria-label='Show {name}']")
    page.get_by_role("button", name="Moving").click()
    page.wait_for_timeout(120)
    # What the mouse points at is the row that stands there now.
    top = page.evaluate("document.querySelector(\"[aria-label='Show Moving']\").parentElement.getBoundingClientRect().top - document.getElementById('rows').getBoundingClientRect().top")
    point_at(page, stage, "rows", -30, top + 60)
    assert text(page, "#tip").startswith("Moving: on")
    point_at(page, stage, chart, -30, 40)
    clicked = time.time_ns() // 1000
    page.mouse.down()
    page.mouse.up()
    said = int(re.fullmatch(r"Cameras, (\d+) s ago", text(page, "#cameras-title"))[1])
    assert abs(said - (clicked - stage.at(-30)) / 1e6) <= 1.5
    assert row_height(page, "Moving") == 120, "a click in the chart zooms nothing"
    until(page, "[...document.querySelectorAll('#pictures .under .num')].every((n) => n.textContent)")
    shown = text(page, "#pictures .under .num >> nth=0")
    near = {time.strftime("%H:%M:%S", time.localtime(stage.at(-30 + d / 10) / 1e6)) for d in range(-15, 16)}
    assert shown[:-2] in near
    page.click("#to-live")


# ---- A table that changes ---------------------------------------------------------------------------------------------


def step_of(stage, table, seen, number=None, **said):
    """A step of `table` in the stage's run, the one just over if no number is given; `said` has the signals that are not
    merely off."""
    if number is None:
        number = 4999 + (time.time_ns() // 1000 - stage.zero) // 50_000
    plain = {"none": m.PageSignal(0, 0, None, None), "level": m.PageSignal(0, 0, -60.0, -40.0),
             "confidence": m.PageSignal(0, 0, 0.1, 0.5)}
    rows = tuple(said.get(s.name, plain[s.line]) for s in table.signals)
    at = stage.zero + (number - 5000) * 50_000
    return m.pack_step(m.PageStep(table.run, m.table_id(table), number, at, rows, (off(), off(), off(5)), seen, m.PageBody()))


def test_a_step_is_read_only_by_the_table_it_came_with(stage, show):
    """The table changes in mid-minute, the signals in another order and one more, then fewer: until a step of the new one
    comes, what the page says of signals, states and the head is that there is no data yet. Never the old step's."""
    without = lambda t: ((), (m.PageOut("body_left", 1),))  # noqa: E731
    stage.begin(signals=lambda t: {"head_still": (1, 0, None), "voice": (1, 0, -42.0)}, head=lambda t: head(12, 5, -3, 1),
                states=lambda t: (off(), on(stage.at(-30), ("moving", "sessions", 3.0)), off()), out=without, kept=(-59, 0))
    old = stage.table
    page = show()
    comes(page, lambda: still(page)[0].startswith("yes, for"), True)
    comes(page, lambda: "judged without body left" in text(page, "#words"), True)
    page.get_by_role("button", name="Voice").click()
    comes(page, lambda: ends(page), ["−41 dB", "−43 dB"])
    look_back(page)
    stage.end()  # from here only this test sends
    store = stage.server.store
    turned = replace(old, signals=(m.SignalEntry("one_more", "confidence"), *reversed(old.signals)))
    fewer = replace(old, signals=tuple(s for s in old.signals[::-1] if s.name in ("head_still", "voice")))
    for table in (turned, fewer):
        names = [s.name for s in table.signals]
        store.settings = replace(stage.settings, signals={n: s for n, s in stage.settings.signals.items() if n in names})
        store.add_message(m.pack_table(table))
        until(page, f"page.table.signals.length === {len(names)}")
        page.wait_for_timeout(150)
        # The panel, the usual, the words of the states and of the gaps.
        assert page.locator("#head").is_visible() and page.locator("#eyes").is_hidden()
        assert text(page, "#head-pill") == "Not measured" and text(page, "#head-note") == "Not measured: no data"
        assert text(page, "#head-turn") == "–" and still(page) == ("not measured", "no data")
        assert text(page, "#usual") == "not known" and "judged without" not in text(page, "#words")
        assert "3.0" not in text(page, "#words"), "how restless was the old table's"
        assert "All signals no data" in text(page, "#gaps") and "Head no data" in text(page, "#gaps")
        # The rows, the zoomed one's axis, what the mouse is told, and one share a signal.
        assert page.locator("#labels .lab").count() == len(names) and page.locator("#shares .kv").count() == len(names)
        assert ends(page) == ["no value", ""]
        for chart, labels in (("rows", "#labels .lab"), ("values", "#value-labels .lab")):
            top = page.locator(f"#{chart}").bounding_box()["y"]
            for label in page.locator(labels).all():
                box = label.bounding_box()
                point_at(page, stage, chart, -20, box["y"] + box["height"] / 2 - top)
                comes(page, lambda: ": not measured, no data" in text(page, "#tip"), True)
        # Looking back goes on, with the pictures of the new table's cameras.
        until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
        assert text(page, "#cameras-title").endswith("ago") and page.locator("#back-row").is_visible()
        # The first step of the new table is read, by the new table.
        def after_a_step() -> tuple:
            store.add_message(step_of(stage, table, head(-40, 5, -3, 1), voice=m.PageSignal(1, 0, -20.0, -40.0)))
            page.wait_for_timeout(60)
            return still(page)[0], text(page, "#head-turn"), ends(page)

        comes(page, after_a_step, ("no, moving", "40° right ± 1°", ["−19 dB", "−21 dB"]))


def test_a_first_step_of_a_new_table_counts_whatever_its_number(stage, show):
    """The step that was newest when the table changed may come once more, by the new table."""
    stage.begin(head=lambda t: head(12, 0, 0, 1))
    page = show()
    comes(page, lambda: text(page, "#head-pill"), "Measured")
    stage.end()
    number, table = stage.server.store.newest(), replace(stage.table, signals=stage.table.signals[::-1])
    stage.server.store.add_message(m.pack_table(table))
    comes(page, lambda: text(page, "#head-pill"), "Not measured")
    stage.server.store.add_message(step_of(stage, table, head(-40, 0, 0, 1), number - 2))
    until(page, "newest.head.deg[0] === -40 && newest.table_id === page.table.table_id")


def test_a_restart_keeps_the_free_heads_panel(stage, show):
    """A new run, and no step of it yet: the head is still free, and not measured. The eye tracker is off then."""
    stage.begin(head=lambda t: head(12, 0, 0, 1))
    page = show(script="""window.eyesSeen = 0; document.addEventListener('DOMContentLoaded', () => new MutationObserver(() => {
        if (!document.getElementById('eyes').hidden) ++window.eyesSeen; }).observe(document.body, {subtree: true, childList: true, attributes: true}));""")
    comes(page, lambda: text(page, "#head-pill"), "Measured")
    page.evaluate("window.eyesSeen = 0")
    stage.end()
    stage.server.store.add_message(m.pack_table(replace(stage.table, run=next(RUNS))))
    comes(page, lambda: text(page, "#head-note"), "Not measured: no data")
    assert page.locator("#head").is_visible() and page.locator("#eyes").is_hidden()
    assert page.locator("#value-labels .lab").count() == 3 and "Head no data" in text(page, "#gaps")
    stage.begin(head=lambda t: head(12, 0, 0, 1), first=-1.0)
    comes(page, lambda: text(page, "#head-pill"), "Measured")
    assert page.evaluate("window.eyesSeen") == 0
    # The next run's first step says that the head is posted: then the eyes come.
    stage.begin(head=lambda t: None, first=-1.0)
    comes(page, lambda: page.locator("#eyes").is_visible(), True)
    assert page.locator("#head").is_hidden() and page.locator("#value-labels .lab").count() == 0


def test_before_any_step_neither_the_eyes_nor_the_head_is_claimed(stage, show):
    """The table does not say whether the head is free, and a free head has no eye tracker."""
    stage.begin(until=-100.0)
    page = show()
    page.wait_for_timeout(150)
    assert page.locator("#eyes").is_hidden() and page.locator("#head").is_hidden()


# ---- Pictures, and looking back ---------------------------------------------------------------------------------------


def test_a_past_picture_says_not_live_and_its_time(stage, show):
    two_states(stage)
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    assert text(page, "#cameras-title") == "Cameras, live" and not page.locator("#back-row").is_visible()
    box = page.locator("#rows").bounding_box()
    clicked = time.monotonic()
    page.mouse.click(box["x"] + box["width"] * 0.8, box["y"] + 50)

    def seconds_ago(said: str) -> bool:
        """12 s ago when it was clicked, and as much more as has passed since: a busy computer takes its time."""
        return -1 <= int(said) - 12 <= time.monotonic() - clicked + 1

    assert page.locator("#back-row .pill").text_content() == "Not live" and page.locator("#back-row").is_visible()
    until(page, "[...document.querySelectorAll('#pictures .under .num')].every((n) => n.textContent)")
    title = text(page, "#cameras-title")
    assert seconds_ago(re.fullmatch(r"Cameras, (\d+) s ago", title)[1]), title
    times = page.locator("#pictures .under .num").all_text_contents()
    # The picture's own time, which is a kept one's: on a tenth from `zero`, within 150 ms of the moment asked for.
    asked = time.time_ns() / 1000 - (12 + time.monotonic() - clicked) * 10**6
    clocks = {time.strftime("%H:%M:%S", time.localtime((asked + d * 10**5) / 1e6)) for d in range(-25, 25)}
    assert len(set(times)) == 1 and times[0][:-2] in clocks and re.fullmatch(r"\d\d:\d\d:\d\d\.\d", times[0]), times
    assert page.evaluate("getComputedStyle(document.getElementById('cameras')).borderTopColor") == "rgb(250, 248, 243)"
    assert PAPER in colors(page, "rows", 40, *(int(asked) + d * 20_000 for d in range(-60, 60)))
    assert seconds_ago(re.fullmatch(r"(\d+) s ago", text(page, "#ago"))[1])
    before = text(page, "#pictures .under .num >> nth=0")
    page.click("#earlier")
    until(page, "(was) => { const t = document.querySelector('#pictures .under .num').textContent; return t && t !== was; }", before)
    page.click("#later")
    # Enlarged, it says so too.
    page.locator("#pictures .cam").first.click()
    assert re.fullmatch(r"Face left, \d+ s ago, not live", text(page, "#big-title"))
    until(page, "document.querySelector('#big .under .num').textContent")
    page.keyboard.press("Escape")
    assert chips(page) == ["RESTLESS", "LOOKING AWAY"], "the states stay live"
    assert page.locator("#faces .under .num").all_text_contents() == ["", ""], "and so does the side column"


def test_back_to_live_by_button_and_by_itself(stage, show):
    stage.server.settings = replace(stage.settings, live_after_s=4.0)  # long enough for a slow machine to click first
    stage.begin(kept=(-20, 0))
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    look_back(page)
    page.click("#to-live")
    assert text(page, "#cameras-title") == "Cameras, live" and not page.locator("#back-row").is_visible()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    assert page.locator("#pictures .under .num").all_text_contents() == [""] * 5
    look_back(page)
    began = time.monotonic()
    page.click("#earlier")  # a click starts the time over
    until(page, "document.getElementById('cameras-title').textContent === 'Cameras, live'")
    assert 3.7 < time.monotonic() - began < 12
    assert not page.locator("#back-row").is_visible()


def test_looking_back_never_leaves_a_live_picture_under_not_live(stage, show):
    """The camera computer does not answer: the pictures go at once, and the page does not look for ever."""
    stage.begin(kept=(-20, 0))
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    page.route("**/past*", lambda route: None)
    page.locator("#rows").click(position={"x": 700, "y": 60})
    assert page.locator("#back-row .pill").is_visible()
    assert page.locator("#pictures .cam img:not([hidden])").count() == 0
    assert page.locator("#pictures .nothing").all_text_contents() == ["Looking"] * 5
    until(page, "[...document.querySelectorAll('#pictures .nothing')].every((n) => n.textContent === 'No answer')")


def test_earlier_stops_at_what_is_kept(stage, show):
    stage.server.settings = replace(stage.settings, keep_s=45)
    stage.begin(kept=(-59, 0))
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    look_back(page)
    before = int(re.search(r"(\d+) s ago", text(page, "#cameras-title"))[1])
    clicked = time.monotonic()
    page.click("#far-earlier")
    ago = int(re.search(r"(\d+) s ago", text(page, "#cameras-title"))[1])
    passed = time.monotonic() - clicked
    assert before < 30 and min(before + 30, 45) <= ago <= min(before + 30, 45) + passed + 1
    page.click("#far-earlier") if before + 30 < 45 else None
    until(page, "document.getElementById('earlier').disabled && document.getElementById('far-earlier').disabled")
    page.click("#far-later")
    until(page, "!document.getElementById('earlier').disabled")


def test_a_moment_not_kept_says_so(stage, show):
    two_states(stage)  # pictures are kept for the last 20 s
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    none_kept(page)
    assert page.locator("#pictures .nothing").all_text_contents() == ["No pictures kept"] * 5
    assert page.locator("#back-row").is_visible()


def test_an_unsure_point_is_hollow(stage, show):
    stage.begin()
    page = show()
    until(page, "document.querySelectorAll('#pictures .cam img:not([hidden])').length === 5")
    camera = stage.session.table.cameras[0]
    picture = stage.picture(0, 0, 0)
    dots = page.locator("#pictures .view:first-child circle")
    classes = dots.evaluate_all("(all) => all.map((d) => d.getAttribute('class'))")
    floors = [stage.settings.display_floor if f is None else f for f in camera.floors]
    want = ["unsure" if likely < floor else "" for (_, _, likely), floor in zip(picture.keypoints, floors)]
    assert classes == want and "unsure" in want and "" in want
    assert None in camera.floors, "a point no signal reads uses the display's floor"
    fills = dots.evaluate_all("(all) => all.map((d) => getComputedStyle(d).fill)")
    assert {f for f, c in zip(fills, classes) if c} == {"none"} and "none" not in {f for f, c in zip(fills, classes) if not c}
    x, y = (float(dots.first.get_attribute(k)) for k in ("cx", "cy"))
    assert (x, y) == pytest.approx([v * picture.scale for v in picture.keypoints[0][:2]])


# ---- Rewards ----------------------------------------------------------------------------------------------------------


def reward_line(page, stage, t):
    """Whether a dotted line stands at `t`, in the space between two groups of rows."""
    return PAPER in colors(page, "rows", 42, *(stage.at(t) + d * 20_000 for d in range(-10, 11)))


def test_rewards_are_lines_through_the_rows(stage, show):
    stage.begin()
    page = show()
    until(page, "[...document.querySelectorAll('#marks span')].filter((n) => !n.hidden).length === 3")
    assert reward_line(page, stage, -35) and not reward_line(page, stage, -30)


def test_unknown_lab_time_draws_no_reward_lines_and_says_so(stage, show):
    lab_unknown(stage)
    page = show()
    # The steps come, so drowsy and restless are known. wl-xcon's part is in lab time, and cannot be placed.
    until(page, "document.getElementById('words').textContent.includes('Not drowsy, not restless')")
    assert "Not drinking: not known, lab time unknown" in text(page, "#words") and chips(page) == ["NOT MEASURED"]
    until(page, "document.getElementById('gaps').textContent.includes('Lab time unknown: no reward lines')")
    assert page.locator("#marks span:not([hidden])").count() == 0
    assert not any(reward_line(page, stage, t) for t in (-50, -35, -22))
    # The other side's: the rewards' lab time.
    stage.begin()
    page = show()
    stage.server.rewards = lambda: {"rewards": [{"lab_us": 0}]}
    until(page, "document.getElementById('gaps').textContent.includes('The rewards’ lab time unknown: no reward lines')")
    assert page.locator("#marks span:not([hidden])").count() == 0


# ---- The made-up session ----------------------------------------------------------------------------------------------


def test_the_session_has_what_the_page_must_show(session):
    held = [{n for n, s in zip(m.STATES, step.states) if s.state == 1} for step in session.steps]
    assert {frozenset(h) for h in held} >= {frozenset(), frozenset({"drowsy"}), frozenset({"restless"}),
                                            frozenset({"looking_away"}), frozenset({"restless", "looking_away"})}
    whys = {n: {s.signals[i].why for s in session.steps} for i, n in enumerate(e.name for e in session.table.signals)}
    assert 1 in whys["moving"] and 4 in whys["voice"] and 7 in whys["hand_up_left"]
    assert all(any(s.signals[i].state == 1 for s in session.steps) for i in range(13)), "every signal is on at some time"
    assert session.table.head_still == "head_still" and whys["head_still"] == {0, 1, 7, 11}
    heads = [s.head for s in session.steps]
    assert {(h.state, h.side) for h in heads} >= {(0, None), (0, "left"), (2, None), (2, "left")} and all(h.provisional for h in heads)
    assert {o.why for s in session.steps if s.head.state == 0 for o in s.states[2].out} == {11}, "a head too rough to say"
    hearts, breaths = ([getattr(s.body, n) for s in session.steps] for n in ("heart", "breath"))
    assert {r.why for r in hearts} == {0} and {r.why for r in breaths} == {0, 6, 7}
    assert max(r.rate for r in hearts) - min(r.rate for r in hearts) > 8, "it drifts"
    assert all(90 < r.rate - 2 * r.rate_error and r.rate + 2 * r.rate_error < 150 for r in hearts), "the sketch's range holds it"
    assert max(r.rate_error for r in hearts) > 4 * min(r.rate_error for r in hearts), "a wide band for a while"
    for reward in mock.REWARDS:
        after = [s.body.breath.why for s in session.steps if reward + 0.5 <= s.lab_us / 1e6 < reward + 3]
        assert set(after) <= {6}, "no breath is found after a reward"
    share = session.console_at(mock.SECONDS, 0)["recording"]["body_not_measured_percent"]
    assert share["heart"] < share["breath"]
    numbers = [s.step for s in session.steps]
    assert sorted(b - a - 1 for a, b in zip(numbers, numbers[1:]) if b - a > 1) == [20, 60], "gaps of 1 s and 3 s"
    dry = session.console_at(130, 0)["not_drinking"]["spans"][0]
    licks = [s.lab_us for s in session.steps if s.signals[0].state == 1]
    assert dry["from_us"] < dry["to_us"] and not any(dry["from_us"] <= at < dry["to_us"] for at in licks)


def test_the_session_without_sensors_has_neither_rate(session, monkeypatch):
    bare = mock.make(sensors=False)
    assert {s.body for s in bare.steps} == {m.PageBody()}
    assert [replace(s, body=m.PageBody()) for s in session.steps] == bare.steps, "and nothing else is changed by it"
    assert bare.console_at(100, 0)["recording"]["body_not_measured_percent"] == {}
    asked = []
    monkeypatch.setattr(mock, "serve", lambda port, from_s, sensors: asked.append(sensors) or 0)
    assert mock.main(["--serve"]) == mock.main(["--serve", "--no-sensors"]) == 0 and asked == [True, False]


def test_the_folder_plays(session, tmp_path, monkeypatch):
    few = replace(session, steps=session.steps[:40], points=session.points[:40])
    monkeypatch.setattr(mock, "make", lambda sensors: few)
    assert mock.main([str(tmp_path / "out")]) == 0
    store = Store(load_settings(mock.FIXTURES / "page.toml"))
    for item in FolderSource(tmp_path / "out", float("inf")):
        (store.add_picture if isinstance(item, Picture) else store.add_message)(item)
    assert (store.bad_messages, store.bad_pictures, store.steps_without_table) == (0, 0, 0)
    assert len(store.steps(0)) == 40 and store.pictures_held() == 50
    rewards = json.loads((tmp_path / "out" / "rewards.json").read_text())["rewards"]
    assert len(rewards) == len(mock.REWARDS) and rewards[0]["lab_us"] == mock.FOLDER_LAB_US + 8 * 10**6


def test_serve_prints_its_address_and_stops_on_ctrl_c():
    from urllib.request import urlopen

    program = subprocess.Popen([sys.executable, str(ROOT / "tools" / "make_page_session.py"), "--serve", "--from", "0"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               # A shell's background job (`pytest &`) ignores Ctrl-C, and so would its children.
                               preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    try:
        url = re.search(r"http://127\.0\.0\.1:\d+/", program.stdout.readline())[0]
        assert b"Mock-up: simulated animal" in urlopen(url, timeout=5).read()
        assert json.loads(urlopen(url + "mock/rewards.json", timeout=5).read())["rewards"]
        program.send_signal(signal.SIGINT)
        assert program.wait(10) == 0 and program.stderr.read() == ""
    finally:
        program.kill()
        program.communicate()


def test_the_minute_before_the_first_step_is_not_called_calm(session, stage, show):
    stage.begin(first=-10.0)
    say = stage.server.console()
    told = session.console_at(5, stage.at(-10))
    say.update({k: told[k] for k in ("session_start_us", "before", "before_to_us")})
    page = show()
    comes(page, lambda: colors(page, "state", 7, stage.at(-45), stage.at(-15), stage.at(-3)), [AMBER_SOFT, AMBER_SOFT, CALM])


def test_a_new_round_starts_the_store_over(session, stage):
    few = replace(session, steps=session.steps[:10], points=session.points[:4])
    stop = threading.Event()
    for run in (1, 2):
        mock.play(few, stage.server, next(RUNS), 1.0, 10, stop)
    assert len(stage.server.store.steps(0)) == 10
