# What wl-xspectator asks of wl-xcon

Nothing here is done in wl-xcon by us. Each part names the contract it rests on. Later tasks of the plan add their
parts to this file; what wl-xcon answers comes back here.

## 1. The signals message (the design's §5)

**Adopt the format, then own it:** [the contract](../contracts/signals-message.md), **version 2**, with the golden files
in `tests/golden/message-v2/`. **Version 1 is withdrawn** (2026-12-24): do not build a reader for it; a version 2 reader
refuses it. Until then this repository governs it, and a change wanted there is a change made here
first.

**What version 2 adds or changes:**
- **Five cameras,** slots 0 to 4, in the table's `cameras`, in `present` and in `status`; slot 4 is the front face camera.
  At most 36 keypoints a camera.
- **Two statuses:** 5 *not due* (this camera takes no picture in this set, and nothing is wrong) and 6 *blocked*
  (something of the rig stands in its view). **Two reasons:** 10 *blocked* and 11 *too rough*.
- **The head,** in every record: `head_state` and `head_why` (its reason when not measured), `head_flags` (bit 0: its
  shape is provisional), `head_cameras`, `head_used` and `head_left_out` (what it was judged from), `head_mm` and
  `head_deg` (place, and turn, nod and tilt), each with its **total** error in `head_mm_error` and `head_deg_error`, in it the
  fit's error in `head_mm_fit` and `head_deg_fit`, and in that the part that is new in each set in `head_mm_noise` and `head_deg_noise`. Judge where the head is or points by the total, and whether it moved by the
  noise when both heads rest on the same points, else by the fit's error. Which points those are is told by the keypoints' likelihoods, not by `head_used`: the contract
  says how. It also
  gives the frame, the units and the signs. It is where the head points, never where the eyes look. Without a calibration
  or a head shape it always says not measured, reason 5 or 6.
- **`head` in the table:** the head shape (`shape`) and the calibration (`calibration`) it was judged by, each "" when
  there is none.
- **A record starts with 148 fixed bytes,** and the offsets after `status` have moved.

**A reader of its own, in the Rust trial engine, where eye windows live** (the design's §5: the reader, the
signals-as-windows and the "not measured" rule live wherever wl-xcon's eye windows live, and after the trial-engine
brainstorm that is the Rust engine). It is judged by the golden files and against `wl_xspectator.message.Reader`, which
is the reference for which records are given and what is counted:
- **It empties the queue once each refresh without allocating.** The reference does allocate: it fixes the answers,
  not the method.
- **It takes tables outside that loop.** A table message is up to 8160 bytes of JSON and is parsed when it comes, not
  in the refresh; the loop only looks a layout up by the table id each pulses message carries.
- **It never reads pulses by a table it does not hold.** Those records are counted (`unknown_table`) and never given,
  even after their table comes. A model changed mid-session sends its new table before any record laid out by it,
  and the table is sent again once a second.
- **It takes the table id as the CRC-32 of the bytes it received**, and refuses a table whose bytes are not the
  canonical form the contract states. It needs to write no JSON.
- **"Not measured" always carries its reason** (the record's `why`), and a task check that depends on a signal not
  measured says "not measured", never pass or fail (the design's §4.4).
- **Each message repeats the record before**, so one lost message costs nothing. `lost` counts only what the
  reference counts; `restarts` counts new run numbers.
- **The two times:** the middle of the exposure on the rig's clock (header flag bit 0 says it is trusted; otherwise
  it is this PC's own clock), and in lab time, each with its error. Record flag bit 0 says the time is only an
  arrival time.

**It answers this program's time messages as it answers wl-xeyes'.** wl-xeyes' `docs/contracts/time-messages.md`
says the rig sends each question back to where it came from, so it answers whoever asks; this program asks over the
same direct link, with the same 32-byte question, through the shared layer (`xcore`). Nothing new is asked here
beyond answering a second asker.

## 2. Not drinking: a warning wl-xcon judges (the design's §4.5; the plan's Task 7)

**What we ask:** wl-xcon warns, in the console, when a reward is followed by no "licking" within a setting.
- **Licking** is the signal the rig's signal file names `licking`: an `any` of the tongue seen and licking heard (the
  rules in [the signals contract](../contracts/signals.md); the fixture `tests/fixtures/signals/example.toml` shows
  one way to write it, not the lab's).
- **Judged in wl-xcon, not here** (the design's §4.5): wl-xcon knows when each reward was given; this program sends
  only the signal, through the signals message.
- **The setting** is a console setting of wl-xcon's (how long after a reward licking must start), with no default in
  code, as every number of a task is.
- **"Not measured" is neither:** a reward followed by "licking" not measured (a camera lost, the mic out) says so, with
  the reason, and is not counted as not drinking.
- **Ordinary code, not on the welfare list** (the PI, 2026-12-19: it only warns).

## 3. The behavior page (approved by the PI on 2026-12-24)

**The design:** [the behavior page](../superpowers/specs/2026-12-24-behavior-page-design.md). wl-xcon draws the page; this
program gives it what it shows. wl-xcon's session agreed on 2026-12-24 that it can be drawn. What we ask:
- **The page itself** (its §2), in the look of the eye tracker's approved pages, and the states in the side column of
  every tab.
- **The reward lines:** the times each reward was commanded, in lab time, as a list for the page.
- **"Not drinking"** (part 2 above) as one of the states, with "not measured" when `licking` is not.
- **Drowsy, with the eye tracker:** the lids of its live message beside our judgment. Either is enough, and the page says
  which.
- **The one combined state** and its record, kept with no page open; the whole session's strip is drawn from it.
- **What the page needs of that record:** every stretch that was judged, the calm ones too, so that one left out is drawn
  as not measured; the eye tracker's judging as stretches, not as a yes; and when each answer was made, so that an old
  one is not shown as now.
- **It never acts,** and "not measured" never looks like calm or off.

**What comes from here:** the page message, version 2 (rows, `licking` with its confidence, our three states, where the
head points, heart rate and breathing) and the pictures of five cameras, live and past, straight from the camera computer. Their
contract comes with this repository's plan. **To agree in that plan:** the network and address by which the page reaches
the camera computer, and who may open it.

## 4. Heartbeats and breaths (built in simulation, 2026-12-26)

**Adopt the format, then own it,** as with the signals message: [the message of heartbeats and breaths](../contracts/body-message.md),
version 1, 80 bytes, with the golden files in `tests/golden/body-v1/`. One message for each heartbeat, for each start of a breath in and
out, and for each change of why nothing is measured. What the numbers mean: [the finder's contract](../contracts/beats-and-breaths.md).
- **Go by `sequence`, not by the times.** After a number left out, what holds is not known until the next change, or until the last one comes again at its second.
- **"Not measured" always has its reason,** and is never shown as calm. Until the first message has come it is not measured.
- **`next_ns` is when the next one is expected, with its error;** 0 is none. A task may wait for any point between two beats: that is asked
  of the finder here (`Body::at`). There is no way in for such a request yet: the PI sees the task's words first.
- **The reasons 9 and 10, new on 2026-12-27 in version 1,** since you do not read it yet: juice was given, and reward times are not heard. The breath probe's alone. 8 is not used.
- **Lab time may be unknown** (`lab_ns` 0); it is then never guessed.
- **A new `run`** means that the finder was made anew: every count starts again.

**How they travel, agreed on 2026-12-27** ([Transport](../contracts/body-message.md)): one UDP datagram each on the direct link, to a port of its own that the rig's configuration
names; each twice, a few ms apart; and each sensor's last change again once a second, the same bytes, which says what holds now and is no new message.
**Not settled:** how a task's request for a point between two beats reaches this program (XA-042). Nothing sends the messages yet. **No sensor has been measured:** [the record](../measurements/simulation/2026-12-26-beats-and-breaths.md)
is of simulated animals.

**Two lines on the behavior page:** "heart" and "breath", as rows of their own, whose look the PI approved on 2026-12-26. Each beat and each
breath at its time, and every stretch not measured drawn as such with its reason.

**New in each step of the page message, 2026-12-27:** `body`, the heart's and the breath's rate, each with its error, or `null` for a sensor not set up ([the rates](../contracts/page-message.md)).
Its `why` has the numbers of the message of heartbeats and breaths and 8 "no data", not a signal's. The version stays 2. The breath's may be 9 or 10 as well:
"juice was given" and "reward times not heard" in the page's words.

## 5. When juice is given (agreed on 2026-12-27)

A drop of juice on the breath probe looks like a breath. So that none is taken for one, wl-xcon tells this program of each reward.

**What wl-xcon builds: the sender** of [the message of a reward](../contracts/reward-message.md), version 1, 64 bytes, held to the golden files in `tests/golden/reward-v1/`
(the reference writer and reader: `wl_xspectator.rewardmsg`).
- **One message when a reward begins and one when it has ended,** for a task's, an operator's and the button's on the pump. The begin goes out before the pump is told to move
  (you confirmed it): breath is not measured from its arrival on, so one sent late leaves the first drop seen as a breath. A failed send does not hold the reward up; its end then starts the wet stretch, late.
- **Every begin has its end** (confirmed), also when doses were not given or nobody knows (`not_given`, `unsure`). It is sent when the result is known, up to about 42 s after the first pulse,
  and breath stays not measured until then.
- **`last_dose_lab_ns`, new on 2026-12-27 in version 1** (offset 48, before zero bytes): in an end, the lab time of the last **confirmed** dose, also when others are unsure; 0 when none was confirmed or its time
  is not known. **Give 0 as well when it would lie after `lab_ns`** (lab time stepped back, or the button's `lab_ns` is only the best you know): a time later than `lab_ns`, or one with `given` 0, makes us refuse the whole end. With it a late end costs breath nothing as long as it comes before the probe is dry; with an `unsure` dose, or a `lab_error_ns` that is unknown, we count from the end's arrival. A known error is added to the drying.
- **Each twice, a few ms apart, and the last again once a second** from the sender's start on, state 0 before any reward, for as long as your session program runs, in a task or not (confirmed). Without it breath is "not measured, reward times not
  heard", since silence cannot be told from a lost link.
- **The lab time is that of the request, so the juice comes later.** By how much is not measured here. Of an end it is that of when the result was known; of the button's the best wl-xcon knows.
- **Only one sender at a time:** of two alive at once we follow the one first heard of last and drop the other's messages, so its rewards are not seen.
- **The port** is the rig's configuration's, on the direct link to the camera computer.

Nothing reads it in a session yet: here are the format, with its reader in C++ and in Python, and what the breath finder makes of it, in simulation.
