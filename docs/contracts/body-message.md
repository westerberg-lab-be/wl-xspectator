# The message of heartbeats and breaths, and the session's file (version 1)

One message for each heartbeat, each start of a breath in or out, and each change of why nothing is measured, as
[the finder](beats-and-breaths.md) tells them; and `body.bin`, the session's file, which holds the same messages in order.

- **Its readings:** Python `wl_xspectator/bodymsg.py` (the reference) and C++ `include/xspectator/body_message.hpp`. Both are held to
  the golden files in `tests/golden/body-v1/`, which `tools/make_golden_body.py` writes and `--check` compares.
- **The tables below are read by `tests/test_body_message.py`**, which checks that each field sits at its offset.
- It follows [the signals message](signals-message.md) for byte order, version, checksum (zlib's CRC-32), clocks, zero bytes and
  refusals, and is a format of its own: its version moves by itself.

## Transport

Agreed with wl-xcon on 2026-12-27. **Nothing sends these messages yet:** the sockets are the camera program's, which is not built.

- **One message is one UDP datagram** on the direct link to wl-xcon, to a port of its own. **The port is a setting of the rig's
  configuration, without a default:** the program refuses to start without it.
- **Each is sent twice,** the second a few ms after the first (a setting), the same bytes. A reader drops the second by `run`, `sensor` and `sequence`.
- **Once a second each sensor's last change is sent again,** the same bytes, with the `sequence` it had. It means "this holds now", and is no
  new message. So a reader that starts late, or lost both copies of a change, knows the state again; it does not learn what happened between.
- **What holds is the change with the highest `sequence` heard in the newest run.** A second copy that comes after a newer change changes nothing.

## The message

**80 bytes, little-endian, no padding.** The plan said 64. Four times in whole ns, a number, three errors and periods as floats and
lab time's error are 56 bytes, and what tells one message from another (magic, version, kind, sensor, run, sequence, reason, flags,
checksum) another 24. Only times kept as differences would fit in 64, and a difference may be a minute at the slowest rate
allowed, more than 32 bits of ns hold.

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | `magic` | 4 bytes | `XSBM` |
| 4 | `version` | u16 | format version, 1 |
| 6 | `kind` | u8 | 1 beat, 2 breath in, 3 breath out, 4 change |
| 7 | `sensor` | u8 | 0 the pulse clip, 1 the breath probe |
| 8 | `run` | u32 | drawn at random for each finder made; a new one starts every count below again |
| 12 | `sequence` | u32 | the message's number, of this sensor in this run, from 0: a number left out is a message lost |
| 16 | `number` | u64 | an event's number among those of its kind, a change's among the changes, from 0 |
| 24 | `time_ns` | i64 | when it was, ns, on the program's clock: an event's foot; from when on a change holds |
| 32 | `found_ns` | i64 | the time of the last sample it took to find the event, the same clock; 0 in a change |
| 40 | `next_ns` | i64 | when the next of its kind is expected, the same clock; 0 none |
| 48 | `lab_ns` | i64 | `time_ns` in lab time (ns since 1970 UTC); 0 unknown |
| 56 | `lab_error_ns` | u32 | lab time's error, ± ns; 4294967295 unknown |
| 60 | `error_ms` | f32 | the event's error, ms, one standard deviation; NaN in a change |
| 64 | `next_error_ms` | f32 | the next one's error, the same; NaN exactly when `next_ns` is 0 |
| 68 | `period_ms` | f32 | the median of the last five intervals, ms; NaN in a change |
| 72 | `why` | u8 | what holds from a change on: 0 measured, 1 card, 2 sentinel, 3 no barcode, 4 flat, 5 clipped, 6 unsteady, 7 starting; of the breath probe alone 9 reward, 10 rewards unknown. 8 is not used. 0 in an event |
| 73 | `flags` | u8 | bit 0: the times are on the rig's clock, which is trusted; bit 1: the card's delay is not stated, and so is still in them; bit 2: a breath before this one was missed. Other bits 0 |
| 74 | zero | u16 | 0 |
| 76 | `crc` | u32 | CRC-32 (zlib's) of the 76 bytes before it |

**The clocks** are the signals message's. The program's clock is the rig's with flag bit 0, else this PC's monotonic clock. Lab time
is made from one moment known on both clocks: `mid_rig_ns`, `mid_lab_ns` and `lab_error_ns` of the newest signals record, which whoever sends
gives with each block (`LabTime`). The two clocks are taken to run alike from that moment to the event's, and `lab_error_ns` is that
moment's, so it is to be a recent one. **Until lab time is known `lab_ns` is 0 and its error unknown**, never a guess; the program's
times are there all the same. `found_ns` and `next_ns` in lab time are `lab_ns` plus their distance from `time_ns` (`Message.lab_of`).

`error_ms` does not hold lab time's error. What it holds, and what it does not: `beats-and-breaths.md`.

**The reasons 9 and 10 came on 2026-12-27, and the version is still 1:** no program outside this repository reads the message yet, and no
file of it has been kept. **9, `reward`:** juice was given, and the probe is not dry. **10, `rewards_unknown`:** the link that tells of
rewards ([the message of a reward](reward-message.md)) is set up, and is not heard. Both are the breath probe's alone, and **no finder says either yet**.
8 stays free, since 8 is the page message's own "no data".

**A message is refused** when it is not 80 bytes; the magic, the version or the checksum is not these; the zero bytes are not 0; the
kind, the sensor, the reason or a flag is not one named above; a beat is not the pulse's or a breath not the breath probe's; a change of the pulse's says 9 or 10; lab
time is below 0, or is 0 while its error is not 4294967295. **An event,** when its `why` is not 0; it was found before it was; its
error is not a finite number from 0 up, or its period not one above 0; `next_ns` is not after `found_ns` with such an error, nor 0
with NaN; or a beat has flag bit 2. **A change,** when it has flag bit 2, or a number where the table says 0 or NaN. A packer refuses
what a reader would.

## The order

`Teller` numbers and gives the messages of one finder in the order a reader is to have them:
- **The first is the finder's state** (`Teller::state`), a change that says what holds when it starts: `card`, since nothing has come. So no
  stretch is without its reason. A file begun while the finder runs starts with the state at that moment.
- **An event stands only where the last change said 0, measured.** The change to measured goes before the event that made it so; a
  change that ends the measuring in the millisecond of an event goes after it.
- A change's time is its millisecond's first sample, an event's `found_ns` its last, and an event's `time_ns` lies earlier than both. So the
  times do not rise from message to message: **go by `sequence`.**
- What a reader knows ends with a lost message. After a hole in `sequence` the state is not known until the next change, or until the last one
  is sent again at its second ("Transport"). A second copy that comes a few ms after its first is not that.

## The session's file

`body.bin`: a header, then the messages of both sensors, or of the one there is, each sensor's in its order.

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | `magic` | 4 bytes | `XSBF` |
| 4 | `version` | u16 | format version, 1; a new version of the message is one of the file too |
| 6 | zero | u16 | 0 |
| 8 | `bytes` | u32 | the length of the JSON that follows |
| 12 | `crc` | u32 | CRC-32 (zlib's) of the JSON |

    {"sensors":[{"sensor":"pulse","channel":"PULSE","number":4,"file":"example-pulse.toml","sha256":"<64 hex digits>",
                 "settings":{"slowest":90,"fastest":300,"rise_least":0.2,"jump":1,"quiet_ms":60,"barcode_quiet_ms":950,"wait_ms":100,"keep_s":30,"after_break":4}},
                {"sensor":"breath","channel":"BREATH","number":5,"file":"example-breath.toml","sha256":"...","settings":{...}}]}

- **The canonical form** is the signals message's table's: ASCII, no whitespace, these keys in this order. The pulse comes before the
  breath; a sensor that is not there is not listed.
- `channel` and `number` are the acquisition card's channel and its number among the channels (`daq::Channel`), not its place in a frame.
- `file` is the name of the sensor's file without its folder: 1 to 255 bytes of UTF-8, no `/`, `\` or control character. `sha256` is of
  its bytes. C++ reads the file again for it (`sensor_entry`) and refuses one that no longer says what the finder was made with.
- **`settings` is every number the finder was made with** ([the finder's settings](beats-and-breaths.md), "Finding beats and breaths"), so with
  the sensor's file and the card's samples the finding can be made again. Settings that a finder would refuse are refused here too, written
  or read. Each number has the fewest digits, from 6 on, that read back as the same double, in the form of C's `%g`: `90`, `0.2`, `1e-07`.
- **Each message stands in it once,** not as often as it is sent.
- **Each sensor's first message is a change,** all its messages are of one `run`, and its `sequence` only rises; whatever breaks this is
  refused, written or read. A finder made anew in a session needs a file, and so a folder, of its own.
- **Never over a finding that is there.** A second finding made later goes into a folder of its own; both writers refuse a path
  that exists.

**Who writes it.** `Teller` and `encode` allocate nothing and wait for nothing: they run on the finder's thread. `File` writes to the disk,
so it belongs to a thread of its own, or to the one that writes the session's other files, **never to the finder's or the one that sends**;
one thread at a time. The messages go there through a queue of the program's; one lost on the way shows as a hole in `sequence`.

**A write that fails is told.** `File::write` hands each message to the operating system before it returns, so a program that is killed
loses none it was given; `close` puts them on the disk. When either fails it returns false, `error()` says why, and the file stops there:
nothing more is written, even if there is room again. The program must say so to the operator.

**A reader** (`bodymsg.read`):
- **A cut file** gives every whole message and says so: it raises `CutShort`, which holds them. One that ends between two messages cannot be
  told from a whole one.
- **A damaged file** is refused, by the first message that is wrong (`FormatError`).
- `missing` counts the messages that the `sequence` numbers say were made between those in the file and are not there.

## The golden files (`tests/golden/body-v1/`)

Every name and number in them is a fixture.

| File | What |
|---|---|
| `messages.bin` | twenty messages of both sensors, one after another: each kind, each reason, lab time known and not, a next and none, a breath missed, an event whose millisecond also ended the measuring |
| `messages.json` | their fields by name, NaN as null |
| `body.bin` | the same as a session's file |
| `body_cut.bin` | the same, cut in the middle of the last message |

## Changing it

Any change takes a new format version and new golden files in a new directory. The one exception, the reasons 9 and 10 of 2026-12-27, is
told above: nobody read the message yet.
