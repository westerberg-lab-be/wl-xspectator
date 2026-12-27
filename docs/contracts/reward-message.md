# The message of a reward (version 1)

How wl-xcon tells this program that a reward begins, and that it has ended, so that [the breath finder](beats-and-breaths.md) never takes a
drop of juice on the probe for a breath. **wl-xcon sends it, this program reads it.** Agreed with wl-xcon on 2026-12-27. **Nothing sends it
yet:** here are the format and its two readings, which open no socket. What is made of it: [the finder's contract](beats-and-breaths.md), "Juice on the breath probe".

- **Its readings:** Python `wl_xspectator/rewardmsg.py` (the reference) and C++ `include/xspectator/reward_message.hpp`. Both are held to
  the golden files in `tests/golden/reward-v1/`, which `tools/make_golden_reward.py` writes and `--check` compares.
- **The table below is read by `tests/test_reward_message.py`**, which checks that each field sits at its offset.
- It follows [the signals message](signals-message.md) for byte order, checksum (zlib's CRC-32), lab time, zero bytes and refusals, and is a
  format of its own: its version moves by itself.

## Transport

One message is one UDP datagram on the direct link from wl-xcon to this program.
- **The port** is a setting of the rig's configuration, a port of its own, without a default: a program that has this link and no port for
  it refuses to start. A rig without the link says so in its configuration; silence on a link that is set up never means that no juice was given.
- **Each message is sent twice,** the second a few ms after the first (a setting of the sender's), the same bytes.
- **The last one is sent again once a second,** the same bytes, from the sender's start on: state 0 until there is a reward. So silence is
  noticed, and a reader that starts late, or lost both copies, knows the newest state again. It does not learn of a reward that began and ended between.
- **A reader drops what it has by `run` and `sequence`.** A message that comes again is no new reward and no new end, but shows that the link is alive.
- **A new `run`** is a sender started anew, perhaps in the middle of a reward: it starts with state 0, and what it says tells nothing of a reward of the run before. From then on this program drops messages of the runs
  before it, such as late copies; it remembers the last eight.
- **Only one sender may be alive.** With two at once the one first heard of last counts. The other's messages are dropped and do not keep the link alive, so **its rewards are not seen, and breath is told as measured in them.**
  When the one that counts then ends, the link counts as silent, also while the other goes on.
- **A begin goes out before the pump is told to move, every begin gets its end, and the sender runs as long as wl-xcon's session program does,** in a task or not (wl-xcon's word,
  2026-12-27). A begin can rarely be missing: a send that fails does not hold the reward up.

## The message

**64 bytes, little-endian, every field at a multiple of its size, no padding.**

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | `magic` | 4 bytes | `XSRW` |
| 4 | `version` | u16 | format version, 1 |
| 6 | `state` | u8 | 0 no reward yet since the sender's start, 1 begins, 2 ended |
| 7 | `source` | u8 | 0 a task's or an operator's request, 1 the button on the pump |
| 8 | `run` | u32 | drawn at random for each start of the sender, **from the operating system's random source**: a generator with a fixed seed draws the same number again, and the first reward after a restart would then be missed |
| 12 | `sequence` | u32 | the message's number in this run, from 0; a message sent again keeps its own |
| 16 | `reward` | u64 | wl-xcon's number of the reward, the same in its begin and its end; 0 in state 0 |
| 24 | `lab_ns` | i64 | lab time (ns since 1970 UTC): in a begin, of the request; in an end, of when the **result** was known; for the button the best wl-xcon knows; 0 unknown |
| 32 | `lab_error_ns` | u32 | lab time's error, ± ns; 4294967295 unknown |
| 36 | `asked` | u16 | doses asked for |
| 38 | `given` | u16 | doses known to be given |
| 40 | `not_given` | u16 | doses known not to be given |
| 42 | `unsure` | u16 | doses of which neither is known |
| 44 | zero | 4 bytes | 0 |
| 48 | `last_dose_lab_ns` | i64 | in an end: lab time of the last dose known to be given; 0 when none is (`given` 0), or its time is not known |
| 56 | zero | 4 bytes | 0 |
| 60 | `crc` | u32 | CRC-32 (zlib's) of the 60 bytes before it |

- **`lab_ns` in a begin is the time of the request, not of the juice,** which comes later, by how much is not measured.
- **An end comes when the result is known, not when the juice has stopped:** up to about 42 s after the first pulse (wl-xcon's word, 2026-12-27). How late it comes in an
  ordinary reward is not measured. So its arrival, and its `lab_ns`, may lie long after the last dose; when that was, `last_dose_lab_ns` says.
- **`last_dose_lab_ns` is of the last *confirmed* dose, also when others are unsure.** One of those may have come after it, so a reader who needs the last juice goes by this
  time only when `unsure` is 0. `lab_error_ns` is `lab_ns`'s error; this one's has no field of its own, and this program takes it for the same. When it is unknown the time is not used.
- **The sender gives 0 for the last dose when its time would lie after `lab_ns`:** when lab time stepped back between dose and result, or `lab_ns` is only the best it knows. Otherwise the whole end is refused, each copy
  of it too, and the link counts as silent.
- **`unsure` is never counted as not given:** juice may be on the probe.
- **State 0 is a run's first message and no other,** so its `sequence` is 0, and nothing in it speaks of a reward.

**A message is refused** when it is not 64 bytes; the magic, the version or the checksum is not these; a zero byte is not 0; the state or
the source is not one named above; lab time is below 0, or is 0 while its error is not 4294967295; `last_dose_lab_ns` is below 0, is not 0 while `given` is 0, or is later than a known `lab_ns`. **In state 0,** when `sequence`, `source`, `reward`, `lab_ns` or a
dose is not 0. **In a begin,** when `given`, `not_given` or `unsure` is not 0. **In an end,** when these three do not sum to `asked`; not so for the button's, whose doses nobody
asked for by number. A packer refuses what a reader would. A refused message says nothing: a reader goes on as if it had not come.

## The golden files (`tests/golden/reward-v1/`)

Every number in them is a fixture.

| File | What |
|---|---|
| `messages.bin` | nine messages, one after another: each state, a task's rewards and the button's, doses given, not given and unsure, lab time known and not, the largest numbers, a sender started anew |
| `messages.json` | their fields by name |

## Changing it

Any change takes a new format version and new golden files in a new directory. The one exception: `last_dose_lab_ns` came on 2026-12-27, within version 1, in what were zero bytes; nobody
sent or read the message yet.
