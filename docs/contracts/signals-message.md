# The signals message (version 2)

What wl-xspectator sends wl-xcon for every set of the behavior cameras: each camera's keypoints, each pair's 3D points,
each named signal's state with its reason when it is not measured, the sound features, and the head's place and
direction with their errors, with the time of the exposure on the rig's clock and on lab time (the design's §5, and §7
of the head tracking design).

**Version 2 replaces version 1, which is withdrawn:** no reader of it was built, and a version 1 message is refused.
New: a fifth camera (so at most 36 keypoints each), the statuses "not due" and "blocked", the reasons "blocked" and
"too rough", the head in each record, and the head's shape and calibration at the end of the table.

- **Who owns it:** this repository, until wl-xcon adopts it (`docs/asks/wl-xcon.md`); wl-xcon then owns it and a
  change is made there first.
- **Its readings:** Python `wl_xspectator/message.py` (the reference, with `Reader`, which decides which records a
  reader gives and what it counts) and C++ `include/xspectator/message.hpp`. Both are held to the golden files in
  `tests/golden/message-v2/`, which `tools/make_golden.py` writes and `--check` compares.
- **The tables below are read by `tests/test_message.py`**, which checks that each field sits at its offset and
  that changing it changes only its own bytes. The `Field` column names the field in both languages.
- **Every name and number in the golden files is a fixture.** No list of signals ships (the plan's Call 14).

## Transport

One message is one UDP datagram on the direct link to wl-xcon, **little-endian**, **at most 8192 bytes**. There are
two kinds: a **table**, which names what the rows hold, and **pulses**, which carry one or two records laid out by a
table.

- **The port** is a setting of the rig's configuration, without a default: the program refuses to start without it.
- A table is sent when the program opens, at every change (a new model, a changed list of signals), and once a
  second. The program sends a new table **before** any record laid out by it.
- Each pulses message carries the newest record and the one before it, **newest first**, so one lost message costs
  nothing.
- **Pulses are read only by the table whose id they carry.** A reader that does not hold that table counts their
  records and gives none of them; it never reads them by another table.

## The header

Every message starts with these 32 bytes.

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | `magic` | 4 bytes | `XSSG` |
| 4 | `version` | u16 | format version, 2 |
| 6 | `kind` | u8 | 1 table, 2 pulses |
| 7 | `records` | u8 | 0 in a table; 1 or 2 in pulses, newest first |
| 8 | `run` | u32 | drawn at random when the program starts; a new one is a new run |
| 12 | `table_id` | u32 | CRC-32 (zlib's) of the table's JSON bytes, 1 where that CRC is 0; never 0 |
| 16 | `sent_ns` | i64 | time sent, ns, on the rig's clock (with flag bit 0 off: this PC's monotonic clock) |
| 24 | `rate_hz` | u16 | sets per second, as set; 0 not stated |
| 26 | `flags` | u16 | bit 0: the times are on the rig's clock, which is trusted. Other bits 0 |
| 28 | `bytes` | u32 | bytes after the header |

A message is refused when it is shorter than 32 bytes or longer than 8192; the magic or the version is not these;
the kind is not 1 or 2; `records` is not 0 in a table, or not 1 or 2 in pulses; the table id is 0; a flag other than
bit 0 is set; or `bytes` is not the message's length less 32.

## The table

A table message is the header and the table's JSON, **at most 8160 bytes**. In the header, `table_id` is the id of
exactly these bytes, and `records` is 0.

    {"cameras":[{"slot":0,"role":"face_l","model":"fixture@1","keypoints":["eye_l","eye_r",...]}, ... ×5],
     "pairs":[{"name":"face","slots":[0,1],"points":[...]}, ...],
     "signals":["hand_up_l",...],
     "sound":["mic_l_level",...],
     "head":{"shape":"scan-a@3","calibration":"9f3c0a11d2e47b58"}}

**The canonical form, which the id is taken of and which a reader requires:**
- UTF-8, and in fact ASCII: every character outside ASCII, and every `"` and `\`, is escaped as JSON escapes it; a
  character above U+FFFF as its two UTF-16 halves. Hex digits are lowercase (`é`).
- No whitespace between tokens.
- The keys in the order shown, and no others: `cameras`, `pairs`, `signals`, `sound`, `head` at the top; `slot`,
  `role`, `model`, `keypoints` in a camera; `name`, `slots`, `points` in a pair; `shape`, `calibration` in the head.
- Numbers (only `slot` and `slots`) as plain decimal integers.

This is what Python's `json.dumps(..., ensure_ascii=True, separators=(",", ":"))` writes for keys in that order, and
what nlohmann/json's `dump()` with `ensure_ascii` writes. **A reader takes the CRC of the bytes it received** and
needs to write nothing; it refuses a table whose bytes are not in this form, so that one table has one id.

**What a table may hold:**
- **Five cameras**, slot k at index k. `role` names the camera (`face_l`, ...). `model` is `"<name>@<version>"` from
  the model's folder (`model.json`), or `""` with no model loaded, and then no keypoints. At most **36 keypoints** a
  camera, in the order the model gives them.
- **At most 2 pairs**, each of two different slots, with at most **48 points**. With no calibration its points
  are NaN in every record. With one, each point is a keypoint of both cameras, and its place comes from the calibration
  that the table's head names (`calibration.md`).
- **At most 64 signals** and **32 sound features**.
- **The head:** `shape` is `"<name>@<version>"` of the animal's head shape, `calibration` the id of the cameras'
  calibration that it is worked out with, each `""` when there is none. **With either `""`, the head is not measured in
  every record,** for "not calibrated" or "not set" (no shape).
- **Every name** (a keypoint's, a point's, a signal's, a feature's, a pair's, a role) is **1 to 16 bytes of UTF-8**
  with no control character (U+0000 to U+001F, U+007F), and names nothing twice in its list; roles are five
  different ones. A model and a head shape are at most 64 bytes, a calibration's id at most 16, with the same
  characters.
- **The JSON is at most 8160 bytes.** Names in printable ASCII without `"` or `\` always fit: every limit at once,
  with every name 16 bytes and every model 64, is 7966 bytes (ARITHMETIC, `largest_table.bin`). Escaped names take
  more room, and a table that then passes 8160 bytes is refused by the packer.

## A pulse record

Given the table, a record is 148 bytes, then its parts in table order. Its length is
**`148 + 12ΣK + 12ΣP + 4S + 4F`** (K keypoints a camera, P points a pair, S signals, F sound features), and the
header's `bytes` is `records ×` that. Offsets below are from the record's start; the first record starts at 32.

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | `set` | u64 | the behavior cameras' trigger, counted from the first aligned one (the plan's Call 8) |
| 8 | `mid_rig_ns` | i64 | middle of the exposure, rig's clock, ns |
| 16 | `rig_error_ns` | u32 | its error, ± ns; 4294967295 unknown |
| 20 | `lab_error_ns` | u32 | lab time's error, ± ns; 4294967295 unknown |
| 24 | `mid_lab_ns` | i64 | middle of the exposure, lab time (ns since 1970 UTC); 0 unknown |
| 32 | `skipped` | u16 | sets with no record since the record before (skipped by pose, or lost); stops at 65535. A set some cameras are not due in has a record |
| 34 | `flags` | u8 | bit 0: the time is the arrival time; bit 1: sound placed by arrival. Other bits 0 |
| 35 | `present` | u8 | cameras whose frame is in the set: bit k for slot k. Bits 5 to 7 are 0 |
| 36 | `status` | 5 × u8 | each slot's status: 0 measured, 1 no frame, 2 camera lost, 3 lamp wrong, 4 no model, 5 not due, 6 blocked |
| 41 | zero | 3 × u8 | 0 |
| 44 | `head_state` | u8 | 0 measured, 2 not measured |
| 45 | `head_why` | u8 | a reason, numbered as a signal's `why`; 0 exactly when measured |
| 46 | `head_flags` | u8 | bit 0: the head shape is provisional. Other bits 0 |
| 47 | `head_cameras` | u8 | the cameras whose points were used: bit k for slot k |
| 48 | `head_used` | u8 | points used, all cameras together |
| 49 | `head_left_out` | u8 | points left out as far off the fit |
| 50 | zero | u16 | 0 |
| 52 | `head_mm` | 3 × f32 | the head's place: x, y, z, mm; NaN when not measured |
| 64 | `head_mm_error` | 3 × f32 | its **total** error, mm, one standard deviation; NaN when not measured |
| 76 | `head_mm_fit` | 3 × f32 | the **fit's** error: the part of the total that need not be the same in heads that rest on other points, mm, one standard deviation; NaN when not measured |
| 88 | `head_mm_noise` | 3 × f32 | **the part of the fit's error that is new in each set,** mm, one standard deviation; NaN when not measured |
| 100 | `head_deg` | 3 × f32 | the head's direction: turn, nod, tilt, degrees; NaN when not measured |
| 112 | `head_deg_error` | 3 × f32 | its **total** error, degrees, one standard deviation; NaN when not measured |
| 124 | `head_deg_fit` | 3 × f32 | the **fit's** error, degrees, one standard deviation; NaN when not measured |
| 136 | `head_deg_noise` | 3 × f32 | **the part of the fit's error that is new in each set,** degrees, one standard deviation; NaN when not measured |

**A slot's status** when its camera gave no keypoints: *not due* (5), this camera takes no picture in this set, as the
rig is set, and nothing is wrong: its signals keep their state, reason and `changes`; *blocked* (6), something of the
rig stands in its view, whatever its picture shows. With either, as with 1 and 2,
the slot's `present` bit is 0.

**The head.** One frame everywhere: origin at the usual place between the eyes, x to the animal's left, y up, z from
the animal to the screen, mm, right-handed. Angles in degrees: turn positive to its left, nod positive up, tilt
positive toward its right shoulder; `R = Ry(turn) Rx(-nod) Rz(tilt)`, a point of the shape at `R p + t`, with `t` the
place in `head_mm`. It is a head direction: where the head points, never where the eyes look. Every number carries its
total error, and beside it two parts of it: the fit's error, and in that the noise. **Noise ≤ fit ≤ total,** for each number.
- **The total error** (`head_mm_error`, `head_deg_error`) says how far the number may be from the truth. It holds the fit's error and the
  fixed offset that the calibration and the shape's zero may leave, the same in every set. Use it for where the head is or points.
- **The noise** (`head_mm_noise`, `head_deg_noise`) is only the part that differs from set to set. **Compare two heads of one session by it when they rest on
  the same points.** Everything else is then off alike in both, and cancels. **Which points a head rests on is in its record,** as long as `head_left_out` is 0: the
  keypoints that are points of the head shape, in the face cameras with status 0, whose place is a number and whose likelihood is at or above the signal file's `[head]
  likelihood_floor`. Their number is then `head_used`. Compare which they are: as many points need not be the same points. With `head_left_out` above 0, or another number than
  `head_used`, they are not known, and so not the same.
- **The fit's error** (`head_mm_fit`, `head_deg_fit`) holds the noise and what the shape's points are off by. **Compare any other two heads of one session by it:** they
  rest on other points, whose own errors do not cancel; what the calibration and the shape's zero are off by still does. Take the two errors as independent. That is on the
  safe side, since the points that both rest on are off alike and make the true difference smaller. Neither says how far off the truth is.

**A head that is not measured carries its reason and no number:** its twenty-four numbers are NaN, and its cameras
and both counts 0, never the last value and never a zero that reads as one. How it is found, what its
errors hold and when it is not measured: `head-fit.md`.

Then:
- **per camera,** K × (x, y, likelihood) as 3 × f32: full-sensor pixels of that camera, x right, y down, a pixel's
  center at an integer; likelihood 0 to 1. **A slot whose status is not 0 has NaN, NaN, 0** for every keypoint. A
  moved camera only warns (the design's §7), so it has no status of its own.
- **per pair,** P × (x, y, z) as 3 × f32, mm, in the head's frame (above); all three NaN where not calibrated, or not seen well
  enough by both cameras (`calibration.md`).
- **per signal,** u8 `state` (0 off, 1 on, 2 not measured), u8 `why` (0 none, 1 camera, 2 lamp, 3 model, 4 sound
  input, 5 not calibrated, 6 not set, 7 likelihood, 10 blocked, 11 too rough), u16 `changes` (onsets plus ends this run, running over at 65536).
  **State 2 if and only if why is not 0:** "not measured" always says why, and on or off never carries a reason.
  *Blocked*: its camera's status is 6. *Too rough*: measured, but with too large an error to say. Reasons 8 and 9 are
  the page message's own (`page-message.md`) and are refused here.
- **per sound feature,** f32; NaN not measured.

**A record is refused** when a flag or a `present` bit not named above is set; a zero byte is not 0; a status is
above 6; a slot measured (0) has no frame present, or one with no frame, lost, not due or blocked (1, 2, 5, 6) has one; lab time is 0 while its error is not
4294967295; a slot not measured carries anything but NaN, NaN, 0, or a measured one a keypoint that is not finite with
a likelihood from 0 to 1; a 3D point is neither all finite nor all NaN; a state or a reason is out of range, or they
disagree; a sound feature is infinite. **For its head** it is refused when the state is not 0 or 2; the state and the reason
disagree, or the reason is not one named above; a measured head has a number that is not finite, one of its errors not above 0, a noise above the fit's error or that above the total, no
camera or no point used, a camera named whose slot was not measured, or a table without a shape or a calibration; a head
not measured carries a number, a camera or a count, or, under a table without a shape or a calibration, a reason other
than 5 or 6. **A message is refused** when its two records are not newest first, or its
`bytes` is not `records ×` the record's length. A packer refuses what a reader would.

## What a reader does (`message.Reader`)

- It learns a table from each table message, by its id, and keeps it.
- It gives each record once, oldest first, and only goes forward: a record not newer than the last it passed, or a
  message of the run before this one, gives nothing.
- A new run number starts it over (`restarts` counts them).
- `lost` counts the sets between the records it gave that it got no record for and that the record after them does
  not count as skipped. One message dropped costs nothing, since the next repeats its record.
- `unknown_table` counts the records of pulses whose table it does not hold, once each. They are never given, even
  after their table comes.
- A refused message raises `FormatError` and changes nothing. A table id it does not hold is `UnknownTable`, a kind
  of `FormatError`, from `unpack`.

## Sizes (ARITHMETIC)

`largest.bin`, every limit at once, two records: 32 + 2 × (148 + 12 × 180 + 12 × 96 + 4 × 64 + 4 × 32) = 32 + 2 ×
3844 = **7720 bytes**. Its table message is 7998 bytes. The example table's pulses (5 × 12 keypoints, no points, 10
signals, 6 features) are 964 bytes with one record and 1896 with two.

## The golden files (`tests/golden/message-v2/`)

| File | What |
|---|---|
| `table_example.bin` | 5 cameras × 12 keypoints, 2 pairs × 0 points, 10 signals, 6 features, a head |
| `table_escapes.bin` | names JSON must escape: a quote, a backslash, two-, three- and four-byte UTF-8; a camera with no model; no head |
| `table_crc_zero.bin` | a table whose CRC-32 is 0, so its id is 1 |
| `largest_table.bin` | every limit at once |
| `one_set.bin` | one record, everything measured and known, the head too |
| `two_sets.bin` | two records |
| `camera_lost.bin` | slot 2 lost: its keypoints NaN, NaN, 0, the signals that need it not measured for the camera |
| `each_why.bin` | one signal for each reason, and, over its two records, a slot with each status but "lost"; a sound feature and the newer head not measured |
| `no_head.bin` | under `table_escapes.bin`, which has no head: the head not measured, not calibrated |
| `clock_unknown.bin` | the rig's clock not trusted, the errors and lab time unknown, times by arrival |
| `skipped_saturated.bin` | `skipped` at 65535 |
| `largest.bin` | every limit at once, under `largest_table.bin`: 7720 bytes |
