# Heartbeats and breaths (contract, version 1)

How the pulse clip's and the breath probe's voltages become heartbeats and breaths (the plan:
`docs/superpowers/plans/2026-12-25-beats-and-breaths.md`; the design: `docs/superpowers/specs/2026-12-25-sensor-suite-design.md`).

- **Its readings:** C++ `include/xspectator/daq.hpp`, `sensor.hpp` and `body.hpp`, the live one; Python `wl_xspectator/bodyref.py`, the reference and the
  judge, and `wl_xspectator/simbody.py`, the simulation. `tests/test_body.py` runs the rules.
- **Simulation only.** No clip, no probe and no card has been measured, and none is ordered.

## The channels

`PULSE` and `BREATH` are two inputs of the acquisition card beside sound's (`signals.md`, "The acquisition card"): the sync
box's voltages for the pulse clip and the breath probe. A card lists either, both or neither. One that is not listed is a
sensor that is not there: never a number, and never "calm".

**Their times** are the frame's: one time for every channel of a frame, by "The card's clock" below, and not by each block's arrival as sound's
still are (`signals.md`, "Placing samples in time"). Until the card's delay is stated it is in every time, and `by_arrival` says so. The order of reading within a frame, less than one sample's time,
is in no placed time. The sensor's own `delay_ms` is then taken off.

## The card's clock

The card counts its samples evenly. A block's arrival only says where that count lies on the program's clock, and it can be late but never
early. So **the least late block is believed, and one that is held up moves nothing** (`SampleClock`, `include/xspectator/sample_clock.hpp`).
- For each block, o = its arrival, less the card's stated `delay_ms`, less its last frame's number / `rate_hz`. The offset believed is
  **the least o seen, let grow by 100 ppm** of the time counted since that least one, since two clocks may run apart by so much (ASSUMED; the
  card's sheet is to say). A frame lies at its number / `rate_hz` plus that offset.
- **An event's time is worked out when it is told,** by what is known then, so blocks that came after its foot mend it too. A moment
  predicted later (`at`) counts from the foot's time as known then. The times of the samples themselves (`found`, a change's) are those of when they came.
- **Frames that never came change nothing.** `lost()`, or a block whose first frame's number is lower than expected, starts it afresh.
- **It is not believed at once.** In the first second counted since a start the least late block may not have come yet. No event is told in
  it: it is `starting`. With the tests' settings the finder itself needs longer.
- **It can turn out wrong,** when the card loses samples that it does not count, or the program's clock is set. The rule above alone would then stay
  wrong for minutes and say nothing: 20 ms take 200 s at 100 ppm. So: when ten blocks in a row, over a second at least, all come more than 5 ms later than believed, the last of them
  is believed; and when one comes more than 5 ms earlier than believed, all before it were late. After either it is
  `starting` until a second has been counted since that block. Events told before it was noticed keep their wrong times, for a second or a little more. The
  5 ms, the ten and the second are ASSUMED.
- **Times go back only where the clock starts afresh or is believed anew,** and there by as much as it takes: when the program's clock was set back a minute, the first
  block after it is a minute earlier, and so are `found`, the changes and the events from it on. Between two such places the samples' times never go back; an offset up to
  5 ms smaller than believed holds them still for that long. Until the first block after the clock was set, nothing can show that it was.
- **What the stated error holds of it: nothing.** With blocks 0 to 5 ms late what is left is some tenths of a ms
  (`docs/measurements/simulation/2026-12-26-beats-and-breaths.md`), small beside `delay_error_ms`. Not seen here: lateness that every block shares, which belongs in `delay_ms`; up to 5 ms of it that comes later;
  and a card whose blocks are longer than a tenth of a second, so that few of them come in the first second.

## The sensor's file

`sensors/<name>.toml`, one for the pulse's sensor and one for the breath's, read by `load_sensor`. **Every number of a sensor
comes from here**; none is in the code. Every key is required but `pole_pairs_hz`, `delay_out_ms` and
`delay_out_error_ms`, and no other is allowed. **A key that is
missing, unknown, negative or otherwise wrong is refused by name.** Every number is 0 or more, the voltages too, but for the
pairs' real parts.

| Key | Holds |
|---|---|
| `name` | the sensor's name |
| `gain` | volts for one unit of what it feels, as the response below states it; above 0 |
| `zeros_hz` | the circuit's zeros, real, Hz; may be empty |
| `poles_hz` | its poles, real, Hz, each above 0; may be empty |
| `pole_pairs_hz` | its complex poles, a list of `[real, imaginary]` in Hz, real below 0 and imaginary above 0, each for the pair real ± j imaginary; none if left out |
| `delay_ms` | the constant delay from the sensor to the card's input, the box and its filter included |
| `delay_error_ms` | above 0: the whole scatter of the found times against a trusted sensor's, on the animal: one standard deviation. Not how well the delay alone is known |
| `delay_out_ms`, `delay_out_error_ms` | the same two for a breath out; each, if left out, is that of a breath in. A pulse's are used by nothing |
| `band_low_hz`, `band_high_hz` | the band in which the circuit is to be undone; low below high, and 0 only for a circuit that passes a steady level |
| `volts_low`, `volts_high` | where the sensor's output stops, as the card reads it; low below high |

**The circuit's response** at f Hz, with j the imaginary unit:

    H(f) = gain x product over zeros z of (1 + jf / z) / product over poles p of (1 + jf / p)
                / product over pairs [a, b] of (1 - jf / (a + jb)) (1 - jf / (a - jb))

and for a zero at 0 Hz the factor is jf, f in Hz. So `gain` is the response at 0 Hz when no zero is there. `delay_ms` is not
in H. The output's resting voltage is not in the file.

**The two examples,** `sensors/example-pulse.toml` and `sensors/example-breath.toml`, are for simulation and tests. **Nothing
in them was measured**; each number says where it is from. The pulse's circuit is the PulseSensor's, COMPUTED from its maker's
schematic of 2012 (read 2026-12-26): it moves the basic wave from 15 ms early at 120 beats a minute to 35 ms late at 180.

## Not measured

The sync box sends -5.0 V for "not measured". **`PULSE` or `BREATH` at or below -4.90 V is not measured**; it is never a
pulse or a breath. **A card's file that lists either, with a range that does not reach below -5.0 V, is refused** (`volts`), and so is one with
`GROUND` anywhere but right before `PULSE` (`channels`).

## Whether the time code is running

With the box off or its cable out the card reads about 0 V, which looks like a real value. `BARCODE_RAW` tells them apart:
the box's time code always runs. `BarcodeAlive(rate_hz, quiet_ms)` takes that channel's samples in order, and nothing else
of a frame. It reads no code.

- **The line's range** is the lowest and highest volts seen. It counts only once it spans 1.0 V (`kBarcodeSwingV`, ASSUMED: the
  box's line is 5 V logic, and an input with no code on it is to stay well below 1 V).
- **A crossing** is a sample on the other side of the range's middle from the sample before it, the range taken with that
  sample in it.
- **Alive** from a crossing until `Q = ceil(quiet_ms * rate_hz / 1000)` samples have come after it without another.
- At each Q samples without a crossing the range starts afresh from the last sample, so one spike does not hide the code for good.
- Before the first crossing it is not alive. A sample that is no number counts as one without a crossing.
- Samples that never came are not seen here: whoever feeds it says when the card is lost.

**`quiet_ms` is a setting.** The box sends one code of 200 ms each second (wl-sync, `wl_sync/barcode.py` at 2024364, read
2026-12-26), so its line rests for 800 ms at a time: a shorter `quiet_ms` would call a running code dead. To be not measured
within 1 s of the box going off, it is at most 1000.

**What it does not tell:** that the pulse's or the breath's own cable is in, or an open input whose hum swings more than 1 V.

## Undoing the sensor

1. **Averaging.** The card's samples are averaged in whole groups of G = `rate_hz` / 1000, which must be a whole number. Group g
   holds the samples gG to gG + G - 1, numbered since the card was started, so lost blocks do not shift the groups. Its time is
   the middle of its samples' times. From here on one step is 1 ms.
2. **The target** T(f), what circuit and filter give together. Above: 1 up to `band_high_hz`, (1 + cos(pi (f - high) / high)) / 2 from
   there to twice as much, 0 beyond, with no delay. Below: times jf / (c + jf), a plain causal high-pass with its corner c at a
   quarter of `band_low_hz`; with `band_low_hz` 0, none. The high-pass lets slow waves come early, so the filter need not look far
   ahead. The foot is made by the fast waves and stays: by its middle within 2 ms from 90 to 300 beats a minute, with c at a
   quarter; 4 with c at half, 9 with c at the edge itself (COMPUTED on simulated waves without noise).
3. **The filter**, made once, at load. It looks A = ceil(`wait_ms`) samples ahead and B back: L = A + B + 1 numbers h(m), m from -A
   to B, made of waves under a window:
   - w(m) = cos(pi m / (2 (A + 1)))^2 for m below 0 and cos(pi m / (2 (B + 1)))^2 from 0 on; s = 1000 / (A + B + 2) Hz;
   - h(m) = w(m) x (sum over k = 0..K of a_k cos(2 pi k s m / 1000) + sum over k = 1..K of b_k sin(2 pi k s m / 1000)), with
     K = ceil(2 high / s);
   - least squares on the grid f_i = i s / 2, i = 0..ceil(8 high / s). E_iq is the q-th windowed wave's own response, the sum over m
     of exp(-2 pi j f_i m / 1000) times it (first the K + 1 cosines, then the K sines), and P_i = |H_i|^2 + 10^-4 x the largest
     |H|^2 on the grid. Solve (Re(E* P E) + r I) c = Re(E* conj(H) T), where E* is the conjugate transpose and r = 10^-12 x the
     trace of Re(E* P E). The 10^-4 keeps the filter from raising noise where the circuit passes little;
   - it is good when |h(f) H(f) - T(f)| is at most 0.05 at the 401 even places from low to high, both ends in.
   B is the first good one of 50, 100, ..., 2000. **None good: the sensor is refused at load**, by `band_high_hz`: a longer
   `wait_ms` is what helps most. A circuit with a zero at 0 Hz and a band from 0, or with more than one zero at 0 Hz, is refused by
   `band_low_hz`, and a band above 250 Hz by `band_high_hz`: the target would reach beyond half of 1000 a second.
4. **The undone signal** y(n) = sum over m of h(m) x(n - m), known once group n + A has come; none unless all L groups are good.

**`wait_ms` sets how late everything is told.** The example clip cannot be undone with 60 ms and can with 70; at 100, which the
tests use, the filter also passes next to nothing of 50 Hz hum. It then looks 1300 ms back. The breath probe needs 140 ms;
at 200 it looks 150 back.

## Finding beats and breaths

**Settings,** each from the console, none with a default (`Settings`; the tests' values, ASSUMED but for the rates):

| Setting | Pulse | Breath | |
|---|---|---|---|
| `slowest`, `fastest` | 90, 300 | 15, 90 | a minute; the longest interval is ceil(60000 / slowest) ms, the shortest floor(60000 / fastest) |
| `rise_least` | 0.2 | 0.75 | a smaller rise is none: noise without a pulse. In the sensor's unit (wave heights, degrees) |
| `jump` | 1.0 | 0.5 | how far beyond the usual the signal may go, in usual rises |
| `quiet_ms` | 60 | 200 | the stretch before a foot whose noise is measured |
| `barcode_quiet_ms` | 950 | 950 | above, "Whether the time code is running" |
| `wait_ms` | 100 | 200 | above, how far ahead the filter looks |
| `keep_s` | 30 | 30 | over a break this long what was usual is kept ("After a short break"); 0: over none |
| `after_break` | 4 | 2 | which event in line with it is then the first sent, 2 to 8; 8: nothing is kept |

**What bounds the memory:** `slowest` is at least 1 a minute, `fastest` at most 1000, `wait_ms` and `barcode_quiet_ms` at most
2000. `quiet_ms` is at most the shortest interval, or eight events could have no noise to state an error from; under 2 ms it is taken as 2, since one
sample has no scatter. Others are refused by name.

A **finder** looks for the rises of a signal v: for a beat and for `breath_out` v is y, for `breath_in` it is -y. "Usual" is
the median of the last eight (of those there are, before eight).

**Starting.** After a gap y is first watched for one longest interval. If its highest less its lowest is under `rise_least` it
is `flat`, and the next interval is watched. Otherwise finders are made with half that range (at least `rise_least`) as the least
rise, and the watched stretch itself is judged first, all at once; then sample by sample.

**Each sample n**, for each finder in turn (`breath_in` first), v = v(n):
1. v under the usual low less `jump` usual rises, or over the usual top plus as much: a **jump**, no pulse and no breath. Not
   judged before a first rise is over.
2. While a rise found is not over: keep the highest v. When v has fallen from it by more than the least rise, the rise is over: its
   low, its top and their difference join the last eight (not for one too early, below), the least rise becomes half the usual one
   (at least `rise_least`), and v is the new low. Nothing else for this sample. So the second wave of a pulse is no beat.
3. v under the low: v is the new low, at n, and the steepest slope is 0. Nothing else.
4. Otherwise the slope at n - 1 is (v(n) - v(n - 2)) / 2; the steepest since the low is kept with its place and value. None
   while n - 2 lies before the stretch began.
5. **A rise is found** when v is more than the least rise over the low, and this slope is under half the steepest, which is above 0.

**Its foot** is where the tangent at the steepest place meets a level: place - (value there - level) / slope.
- **A beat's and a `breath_out`'s** level is the low.
- **A `breath_in`'s** level is that of the place where the fall sets in: going back from the steepest place, the first whose slope
  is at most a quarter of the steepest, or the low's place. The low itself will not do: in the pause before a breath in the air
  at the probe already cools a little, and the tangent met there is early (31 ms by the median in the simulation, against 1).
- **A `breath_out` is told late,** by about 13 ms in the simulation, since the probe warms slowly while little air flows yet. The
  file's `delay_out_ms` takes that off once it is measured; until then the stated error does not hold it.

**The foot against the last one of its kind:** less than the shortest interval after it, the rise is **too early**: not an event,
and an interval outside the allowed rates. Otherwise it is an event, and its interval is outside when over the longest.

**Two breaths in, or two out, in a row** mean that one was missed; the second carries `one_missed`. Beats never do.

**The error stated** is sqrt(noise^2 + `delay_error_ms`^2), for a breath out with its own. The noise is taken from the quiet stretch, the `quiet_ms` samples
that end at floor(foot): with its own mean taken off it is held against the one before, and half the mean square of
their difference is the noise's. So what is the same in every beat is not noise. With the usual one q of the last eight,
the foot moves by sqrt(2 q) / slope: at the level and at the steepest place alike. A stretch that began before the
watched one is left out. **It does not hold** what the method itself puts early or late, nor a probe that answers unlike its file.
**The noise's part alone is too small**: were the delay known exactly, twice the stated error would hold 69 % of beats, 64 % of
breaths in and 30 % of breaths out (six simulated sessions), since movement slower than the quiet stretch is not seen in it, and
a breath out is late. **The stated error stands on
`delay_error_ms`**, which carries the rest: 0 is refused, for a breath out too, and a bench test's error alone is too little.

**An event's time** is its foot's, less `delay_ms` (a breath out's, less its own). `found_s` is the time of the card's last
sample it took, `wait_ms` after the sample n at which the rise was found, the sensor's delay not taken off. A rise is told when it is
found, not when it is over. So at 120 beats a minute a beat is told about 150 ms after its foot: 24 to the steepest rise, 26 until the
slope is half of that, 100 of `wait_ms`, 1 of averaging (simulated).

## After a short break

A **break** is whatever ends the measuring: `flat`, `unsteady`, or a gap of the input. Without more, eight new events of each kind are waited
for. **After a short one what was usual is kept:** the finders of before the break, with their usual rises, lows, tops, intervals and noises, look for the
next rises from the first sample on that is there again, without watching a longest interval first. New finders start beside them as above,
as if nothing were kept.
- **Out of bounds before any rise was found,** by a jump: the break is not over. The old finders begin again at the next sample. So a drop of
  juice, or a movement, may last a while.
- **In line** is a rise more than half the usual one, within the bounds of a jump, and, from the second on, neither too early nor more than the longest
  interval after the last. **The first event sent is the `after_break`-th of its kind in line,** once each other kind has had at least one fewer.
  From then on all is as before: the new heights and intervals join the usual ones, and the new finders are dropped.
- **Not in line** after a first one was found: the old finders are dropped, and the new ones, which have lost nothing, wait for eight.
- **Short** means that the first rise in line is found within `keep_s` of the sample that ended the measuring. Later, the old ones are dropped.
- **Nothing is kept** at a start, after `lost()`, when the card counts from an earlier sample again, and while its clock is not believed.
- `starting` is said from the first new rise on, by either set of finders.

The lab chose the fourth for beats, since right after a movement more of those sent are false, and the second for breaths, where no
difference could be told from chance. What each choice costs and gains: `docs/measurements/simulation/2026-12-26-beats-and-breaths.md`.

**Drops of juice at an even pace look like breaths** to a finder that is not told of them. Each cools the probe further than a breath does and it warms again as it dries. When a finder starts among them, their size
becomes the usual one, and the breaths between are too small to count. All drops that come at a rate from `slowest` to `fastest` can be taken for breaths so, and
are then sent as breaths, **with nothing to show it.** `slowest` 15 instead of 10 a minute only narrows this: in simulation a drop every 3 s still
passes, and more than half of what is sent is then false; from every 4 s on hardly any was ([the record](../measurements/simulation/2026-12-27-juice.md)). What cures it is to know when juice was given:

## Juice on the breath probe

wl-xcon tells of each reward by [the message of a reward](reward-message.md). `Rewards` (`include/xspectator/rewards.hpp`; the reference is
`wl_xspectator/rewardsref.py`) makes of it whether the probe is **dry, wet or unknown**, and since when; `Body::reward` takes that, for the breath alone.
**A rig without the reward link** has no `Rewards`: its finder is told nothing, takes the probe for dry and works as described above.

**Three settings of the rig's configuration, none with a default;** one that is not above 0 and at most 10^9 is refused by name:

| Setting | |
|---|---|
| `dry_ms` | how long after the last juice the probe is dry. To be measured on the real probe. Lab time's errors are added to it where they are known, and are not to be in it |
| `silent_ms` | how long after its last message the link is not heard any more; well above 1000, since the last message comes again once a second |
| `reward_most_ms` | the longest that a reward can take from its begin to its end. **Longer than 42 s:** an end can come that late (wl-xcon's word, 2026-12-27) |

All times are arrivals on the program's clock, but for the last dose's.
- **Wet from the arrival of a begin** until its end has come and the juice is dry. An end whose begin was lost is wet from its own arrival, if it is not dry by then.
- **The juice is dry `dry_ms` after the last dose** when the end gives that dose's time, no dose is `unsure` and this program knows lab time (`LabTime`); a time later than the end's
  arrival counts as the arrival. **Both errors of lab time are added,** the message's (`lab_error_ns`) and this program's own (`LabTime`), and with them too it is no later
  than the end's arrival. It is never taken for earlier than the arrival of that reward's begin, when that was heard. **Else, also when either error is unknown, `dry_ms` after the end's arrival:** also with one unsure dose, which may have come after the last sure one. Never before the end has come.
- **An end with nothing given and nothing unsure** is dry on arrival. So may be one that comes late. The juice of an earlier reward still has to dry.
- **Unknown** before the first message; from `silent_ms` after the last one, until one comes, a copy too; and from `reward_most_ms` after a begin without its end, unless
  another reward keeps it wet. That lasts as long as the begin is the newest message. Once a newer one came, the end was lost, and by `reward_most_ms` the reward was over: it is forgotten after another `dry_ms`.
- **Rewards may overlap:** each begin needs its own end, by `run` and `reward`. Eight are kept apart; with a ninth the oldest counts as wet for as long as it could be.
  A begin of one that is open already opens nothing again, and it counts from its first one.
- **A new `run`** ends nothing: juice of before dries as it would have, and a reward cut off by it is one without an end. **From then on messages of every run before it are dropped,** and do not even show
  that the link is alive. The last eight runs are remembered (`Rewards::kRunsMost`). After more starts a late message of an older one counts as a new sender's, and
  the one that is alive is then dropped in its place: breath is "reward times not heard" until that one, or this program, is started anew. While the older one's program still sends, its messages count instead, and rewards of the other are
  not seen. What two senders alive at once would do: [the message's contract](reward-message.md), "Transport".
- **Copies,** and older messages of the newest run that end nothing, only show that the link is alive.
- **The program's clock set back:** a time before the last message's arrival starts the times again from it, since how long that message is ago cannot be known. What held at that message is taken to hold from
  now on: a probe that was wet stays so for as long as it would have from that message on, at most a full reward and `dry_ms`; silence counts from now, and a link that was silent already still is. A step back that ends after
  the last message's arrival is not seen, and what holds lasts longer by as much. A wet stretch that began and ended in the very block, or hold-up, in which the clock was set may be missed.
- **Set forward, it cannot be told from time that passed:** a wet stretch then ends too early by as much as the step, and the breaths told in it may be false. A step of `silent_ms` or more says "unknown" until the next message.
  A wet stretch that begins just after the step can be told about 1 s late: until the card's clock is believed anew its samples are placed at the old time ("The card's clock").
- **Not seen:** a reward of which every message was lost while the link was heard otherwise, and one whose begin was lost, until its end comes.

**The finder:** samples placed from `since_ns` on are a gap, with the reason `reward` while it is wet and `rewards_unknown` while it is unknown. A millisecond with any such sample is one, as for
every other reason of the input: so it starts with the millisecond of the first sample at or after `since_ns`, and measuring starts anew with the first millisecond that has none. After it the rules of "After a short break" hold.
- **How late it can start:** a sample already taken stays as it was. When each message is handed over before the first block that arrived after it, as `rewards.hpp` says, no sample placed after the message's arrival
  is missed; handed over later, those of the blocks between are. The juice itself comes after the request, by how much is not measured. A breath in the last
  `wait_ms` before the begin is never told, since the filter waits so long.
- **What is told later replaces** what was to hold from its `since_ns` on.
- **The calling order.** A wet stretch, or a silence, may begin and end between two blocks: a block may be 10 s long, and blocks may be held up. So `Rewards::message` gives what held until the message and what
  holds from it on, and both go to `Body::reward`, in order; then, before the block, what `Rewards::at` says of its arrival. Messages that arrived later than the block wait for the next one. What dries, or grows silent, between
  two messages is said by the next answer, with its own time.
- **Eight changes are kept** that no sample has reached yet (`Body::kToldMost`): four wet stretches in one block. With more, the first one holds from the next sample on if it is no "dry", and a "dry" is left
  out: breath is then not measured for longer than it had to be, never for shorter.

## Predicting

After each event i of a kind its period p_i is the median of the last five intervals. Told from event i, the moment `phase` (0
to below 1) after the event k on is foot_i + (k + phase) p_i.
- `at(phase, after)` gives the first such moment after `after`, told from the last event. For the breath, of `breath_in`.
- **Its error** is the root mean square of what the last ten that can be judged missed, at the same k and phase, together with
  `delay_error_ms` as above. Between two feet the true phase is by even division, so a miss is (1 - phase) x the miss at k plus
  phase x the miss at k + 1. None before ten can be judged; an event without a period predicts nothing. Those of before a
  short break count too, but none that reaches across it.
- It is never before the last event's own foot.
- None more than 24 on (`AHEAD`), and none while not measured.
- **None from an input that has stopped:** when `after` is later than the last sample taken by more than the longest interval,
  the time after which silence would be `flat`. So a card that no longer sends, and of which nobody said so, predicts nothing
  for long. `lost()` says it at once.
- **An event's `next`** is `at(0, found)` of its own kind: the first still to come when the event is found. With the waits above that is
  the very next one, rarely the one after it.
- **Phase 0 is the foot of the pulse at the ear, not the heart's contraction,** which comes earlier by a time that is not known
  for our animals.

## What is not measured, and why

One reason is said for each sample that comes in. **The input's own come first**, in this order, for a group with any such
sample: `card` (never came), `reward` (juice was given, and the probe is not dry), `rewards_unknown` (the link that tells of rewards is set up, and not
heard), `sentinel` (at or below -4.90 V, or no number), `no_barcode` (not alive as of the group's last
sample), `clipped` (at or beyond `volts_low` or `volts_high`). Each is a gap: no sample is carried over it, and the filter needs L
good groups after it.

Then, of the undone signal:

| Why | When |
|---|---|
| `flat` | no rise found for longer than the longest interval, by any one finder (one too early does not count); or too little range at a start |
| `unsteady` | three of a finder's last eight intervals outside the allowed rates; or a jump |
| `starting` | not enough events of each kind yet: fewer than eight, or after a short break fewer than `after_break` in line; or the card's clock is not believed ("The card's clock") |

`reward` (9) and `rewards_unknown` (10) are the breath probe's alone ("Juice on the breath probe"). 8 is left out, being the page message's own.

`flat` and `unsteady` are gaps too: the finders start afresh. Each is said until an event is found, then `starting` until each
kind has enough; the last of these is sent. **A drop of juice**
that nobody told of is a jump, and so `unsteady`, until breaths in line come again.

**An event is always sent while `none` is said.** The millisecond that sends one may also end the measuring, by a jump or by
another finder: then `none` and what ends it are both said, at the same time and in this order, and the `Span` of `none` has no
length.

`Span`s tell this for every sample from the first to the last, by when it came in, not by the time of what was wrong: `flat` and
`unsteady` are said `wait_ms` and more after they began.

## Live, in C++

`Body` (`include/xspectator/body.hpp`), one for each sensor, takes the card's blocks and gives the same events, reasons and
predictions as the reference, within 0.05 ms, however the samples are cut into blocks.

- **Times are on the program's clock** ("The card's clock"), where the reference has frame / rate; a foot lies between two frames. A moment predicted is the
  foot's time plus as many milliseconds as the reference has samples. `by_arrival` says that the card's delay is not stated.
- **A gap** is any block that does not start where the last one ended; one that starts earlier too, since a card that is armed
  again counts from 0. Not taken, and so a gap as well: a block that is not whole frames, or is longer than 10 s.
- **`lost()`**: the card is gone, `card` from then on. Before the first sample it is `card` too.
- **`changes()`** gives each change of the reason in the last block, also one that was over again by its end, with the time of the first
  sample of the millisecond it was said of; for a gap, of the first sample that never came. These are the `Span`s' starts.
- **How events and changes are sent and saved, in one order:** `body-message.md`.
- **At a start** the watched stretch is judged within one block. What that takes, on a laptop:
  `docs/measurements/simulation/2026-12-26-body-time.md`.

## The simulation

`wl_xspectator/simbody.py`. **No recording of a macaque's clip or probe was at hand.** No size was chosen to meet a limit.

| From the research note | ASSUMED |
|---|---|
| heart 110 to 180 a minute, one jump to 200; breath 28 to 50 | the heart ±4 % with the breath; each beat ±2 %, each breath ±10 % |
| the clip's circuit, its output's middle at 2.5 V, its end stops | a wave's shape: top 90 ms after its start, a notch, a second wave half as high |
| the probe's time constant, 0.1 s | the air at the probe: 3 degrees, cooling with 30 ms, warming with 80 |
| | heights ±20 % slowly, ±5 % each beat; drift of half a wave and half a degree over 20 s |
| | small movement of 3 % always; bursts about once a minute, 0.5 to 2.5 s, of 0.15 to 0.75 wave heights RMS |
| | noise 5 mV RMS a sample, hum 10 mV, a card of 16 bits; juice 3 degrees colder than the air, drying with 1.5 s |

**The standard session** (`simbody.standard`; ten minutes, twenty seeds) holds all of these, and a drop of juice every 150 s. An
event counts as found when one is sent within 100 ms of a beat or 300 ms of a breath, one for one; what is sent beyond that is
false. Counted are all true ones but the first nine and, for breaths, those from a drop of juice to the ninth after the probe
is dry, which were not sent when the limits were set, and mostly are now. Movement excuses nothing. The sensors' true delays differ from their files by
`delay_error_ms`, spread evenly over the seeds as a normal distribution. **How well it goes,** and with animals that rest, speed up or
are restless: `docs/measurements/simulation/2026-12-26-beats-and-breaths.md`.
