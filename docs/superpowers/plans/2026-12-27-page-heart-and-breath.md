# Heart rate and breathing on the behavior page: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Each task has a fresh builder; one review of the whole comes at the end.

**Goal:** the behavior page shows heart rate and breathing, live at the top and as two rows, as approved on 2026-12-26 (`docs/mockups/sketches/2026-12-26-page-body-and-head.png`;
`docs/decisions.md`). Closes XA-039.

**Architecture:** the camera program's two `Body` finders already tell each event with its period and error. A small class, `Rates`, keeps the newest rate of each; each step of the page
message carries it. The page draws it with the parts the head's rows already have.

**Global constraints:** `CLAUDE.md`. Not measured is never a number, a zero or the last value. Exact lab colors. No text overlaps or is cut. No medical claim: a rate is what the
sensor's found events say. No sensor exists yet: every number shown is made up, and the made-up session says so.

**Review focus:** a sensor that is not set up against one that is not measured; the first rate after a break; a step in which nothing was found; a rate outside the usual range; both
rows hidden or zoomed while their gaps go on.

## Task 1: the rate in the page message

**Files:** `docs/contracts/page-message.md`, `wl_xspectator/pagemsg.py`, `include/xspectator/page_message.hpp`, `src/page_message.cpp`; new `include/xspectator/rates.hpp`, `src/rates.cpp`,
`wl_xspectator/ratesref.py`; `tools/make_golden_page.py`, `tests/golden/page-v2/`, `tests/test_page_message.py`, new `tests/test_rates.py`, `tests/cpp/`; `docs/asks/wl-xcon.md`.

- [x] **The step gains one key after `head`: `"body":{"heart":X,"breath":Y}`,** always there. X and Y are `null` when that sensor is not set up on this rig, else
  `{"state":0,"why":0,"rate":124.0,"rate_error":2.6}`: state 0 measured or 2 not measured, never 1; not measured, `rate` and `rate_error` are `null` and `why` is not 0. `rate` is a minute, above 0;
  `rate_error` above 0, one standard deviation, and one that rounds to 0 is written `0.0001`, as the head's.
- [x] **`why` here is the body message's own list** (1 card, 2 sentinel, 3 no barcode, 4 flat, 5 clipped, 6 unsteady, 7 starting; check it against `body-message.md`), plus the page's 8 "no data". The contract says
  plainly that these numbers mean something else than a signal's `why`.
- [x] **The version stays 2:** no program outside this repository reads it yet; the contract says so beside the sentence for `head_still`, with the date. A step without `body` is refused.
- [x] **`Rates`** (C++; `ratesref.py` is the reference and the judge): `event(const BodyEvent&)`, `change(const BodyChange&)`, `now() -> page::PageRate`, one object a sensor.
  - `rate` = 60000 / `period_ms` of the newest event; the breath's from its breaths in only, since each kind has its own period.
    **Changed by the review:** the median of the last up to five intervals that `Rates` itself was given since measuring last began, from 3 (beats) or 1 (breaths) on; `period_ms` holds
    intervals of before a short break. The contract, "The rates", has the rules.
  - `rate_error` = `rate` × √2 × `error_ms` / `period_ms`: what one interval between two found events is off by when their errors are independent. The period is a median of five such intervals, so this is on
    the safe side for a steady rate. The contract says so, and that it does not hold how the rate itself moved within those five.
  - Any change to another `why` than none takes the rate away at once. After a change to none there is no rate until an event with that `why` came: until then not measured, `starting`. Events and changes come as
    `Body` gives them: `changes()` of a block, then its events; where a `none` of no length stands before what ends it, the end holds and that event gives no rate. Write the calling order into the header and test it.
  - It starts as `card`. No allocation, no lock. The rate of a step is the one held when the step is closed; whoever closes it fills `body`, as it fills `states`.
- [x] A golden step with both measured, one with heart measured and breath not, one with a sensor not set up. C++ and Python give the same bytes for these and for 2000 random rates.
- [x] A test runs `simbody`'s standard session through `Body` and `Rates`: with every rate given, the true mean rate over the same intervals lies within twice `rate_error` in at least 90 % of beats, and no rate is
  given inside a stretch said to be not measured. Missed: report the number, do not loosen it.
- [x] `docs/asks/wl-xcon.md`: the new key, in two lines. Commit: `Give the page message heart rate and breathing`.

## Task 2: the page draws them

**Files:** `docs/mockups/behavior.{html,css,js}`, `wl_xspectator/page/`, `tools/make_page_session.py`, `tests/test_mockups.py`, `tests/test_page_server.py`, `docs/contracts/page-server.md`.

- [x] **At the top,** beside the state's badge: "Heart **124** a minute, ± 3" and "Breath **31** a minute, ± 2", ± being twice the error, rounded up to whole numbers, never "± 0". Not measured: the name, "not measured"
  and the reason in words, dashed amber as everywhere. A sensor that is not set up is not shown at all, here and below.
- [x] **Two rows,** "Heart rate" and "Breathing", between the sound rows and the head's, with everything those rows have: value line, gray band of twice the error, dashed amber gap for more than 2 s not measured, zoom by click and key,
  the hide box, a hidden row's gap still named.
- [x] **The range under the name** starts at 90 to 150 and 10 to 50 a minute, as in the sketch. When the last minute's band leaves it, it grows in whole steps of 30 and 10 so that nothing is cut, and goes back only after the band has fitted the
  smaller range for a whole minute. The words under the name always say the range that is drawn.
- [x] **The reasons in words:** card "sensor box not heard", sentinel "input not in use", no barcode "sync signal missing", flat "nothing found: is it on the animal?", clipped "signal too large", unsteady "unsteady", starting "starting".
- [x] The share of the session not measured, in the page's "Recording" part, has both.
- [x] The made-up session has both as in the sketch: a heart rate that drifts, with a wide band for a while, and breath gaps after each reward; one made-up session without either sensor.
- [x] Browser tests at both sizes: overlap, clipping and colors as before; measured, each reason, not set up, one of two; a rate of 210 widens the range and is drawn whole, and the range goes back; zoom and hide on both rows; the history after a reload; a step missing.
- [x] Send the pictures of both sizes with the report. Commit: `Show heart rate and breathing on the behavior page`.

## Then

One review of the whole branch, fixes, GitHub's full check, merge. wl-xcon is told of the new key.
