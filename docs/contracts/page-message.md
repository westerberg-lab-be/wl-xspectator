# The page message (version 2)

What the behavior page is drawn from (the page's design, `docs/superpowers/specs/2026-12-24-behavior-page-design.md`,
§4): for each 50 ms step, each named signal's state with its confidence or level and its threshold, and the three
states judged here, where the head points, and the heart's and the breath's rate. The camera program writes it; the page program and wl-xcon read it. The signals message
(`signals-message.md`) is unchanged by it.

**Version 2 replaces version 1, which is withdrawn:** no reader of it was built outside this repository, and a version 1
message is refused. No other program reads version 2 yet, so `head_still` came into its table (2026-12-26)
and `body` into its step (2026-12-27), then two reasons of the breath's (9 and 10, the same day), with no new number; a step without `body` is refused. New: a fifth camera, the reasons 10 (blocked) and 11 (too rough), and
`head` and `body` in each step.

- **Who owns it:** this repository, until wl-xcon adopts it; a change is then made there first.
- **Its readings:** Python `wl_xspectator/pagemsg.py` (the reference: `pack_table`, `pack_step`, `unpack`,
  `check_step`) and C++ `include/xspectator/page_message.hpp` (writes only). Both are held to the golden files in
  `tests/golden/page-v2/`, which `tools/make_golden_page.py` writes and `--check` compares.
- **Every name and number in the golden files is a fixture.**

## One form

A message is one JSON object. Its transport is not fixed here; one message is one unit of it.

- ASCII: every character outside ASCII, and every `"` and `\`, is escaped as in the signals message's table (hex
  digits lowercase, a character above U+FFFF as its two UTF-16 halves). A `/` is not escaped.
- No whitespace between tokens, and no newline at the end.
- The keys in the order shown below, and no others.
- **Whole numbers** (`v`, `run`, `table_id`, `step_ms`, `step`, `lab_us`, `since_lab_us`, `state`, `why`) are plain
  decimal integers. None passes 2^53 - 1, so a browser reads each without losing a digit. Times are in microseconds
  for that reason: nanoseconds since 1970 would lose some.
- **Every other number** (a floor, a value, a threshold, a factor) is `floor(v * 1e4 + 0.5) / 1e4`, computed in
  double precision with the multiply and the add rounded separately (never fused), then written in the shortest form
  that reads back the same double, **always with a decimal point and never with an exponent**: 5 is `5.0`, -30 is
  `-30.0`, 0.00005 is `0.0001`, -0.00005 is `0.0`, and zero is never `-0.0`. `v` must be finite and the result's
  size under 1e11; otherwise the message is refused. "None" is `null`, never NaN.

A writer refuses what a reader would. Python raises `PageFormatError`; C++ `pack` gives an empty string. A reader
refuses a message that is not in this form: what it read, written again, must be the bytes it received.

## The table

Sent when the program opens, at every change and once a second.

    {"v":2,"kind":"table","run":R,"table_id":T,"step_ms":50,
     "signals":[{"name":"licking","line":"confidence"}, ...],"head_still":"still",
     "states":["drowsy","restless","looking_away"],
     "cameras":[{"role":"face_l","keypoints":["eye_l", ...],"floors":[0.6, ...]}, ... ×5]}

| Key | Meaning |
|---|---|
| `run` | 0 to 2^32 - 1, drawn when the program starts; a new one is a new run |
| `table_id` | below |
| `step_ms` | 50 |
| `signals` | at most 64, in the order of a step's rows. `line`: `"confidence"`, `"level"` or `"none"` |
| `head_still` | the name of the first signal of kind `head_still` (`signals.md`), in the signal file's order, or `null` when there is none: the one a page takes "still or moving" from. A name that is none of `signals` is refused |
| `states` | exactly these three, in the order of a step's states |
| `cameras` | exactly five. At most 36 keypoints each; `floors` has one entry a keypoint: the highest floor of the signals that read it, `null` for none |

**Names** (a signal's, a keypoint's, a role, a source's) are 1 to 16 bytes of UTF-8 with no control character
(U+0000 to U+001F, U+007F). No two signals, no two roles and no two keypoints of one camera have the same name.

**`table_id`** is the CRC-32 the signals message uses (zlib's), of **this message's bytes with `"table_id":T,` taken
out**, that is `{"v":2,"kind":"table","run":R,"step_ms":50,...}`; where that CRC is 0 the id is 1, so an id is never
0. `run` is in those bytes, so the id changes with the run. A reader refuses a table whose id is not this.

## The step

    {"v":2,"kind":"step","run":R,"table_id":T,"step":N,"lab_us":U,
     "signals":[[state,why,value,threshold], ...],
     "states":[{"state":1,"why":0,"since_lab_us":U,"from":[{"source":"shaking","against":"today","factor":2.4}],
                "out":[{"source":"body_l","why":1}],"usual":["past","today"],
                "today_from_us":U}, ... ×3],
     "head":{"state":0,"why":0,"deg":[12.5,-4.0,1.0],"deg_error":[0.8,1.2,2.0],"deg_noise":[0.4,0.6,1.5],"provisional":false,"side":null},
     "body":{"heart":{"state":0,"why":0,"rate":124.0,"rate_error":2.6},"breath":{"state":2,"why":6,"rate":null,"rate_error":null}}}

| Key | Meaning |
|---|---|
| `run`, `table_id` | the table it is laid out by; `table_id` 1 to 2^32 - 1 |
| `step` | `floor(mid_rig_ns / 50 000 000)`, the rig's clock; 0 or more |
| `lab_us` | the step's start in lab time, µs since 1970 UTC; 0 unknown |
| `signals` | one row for each of the table's signals, in its order: always four entries |
| `states` | exactly three: drowsy, restless, looking_away |
| `head` | where the head points, or `null`: below |
| `body` | the heart's and the breath's rate, always there: "The rates", below |

- **`state`** is the signals contract's: 0 off, 1 on, 2 not measured.
- **`why`** is one of its reasons (0 none, 1 camera, 2 lamp, 3 model, 4 sound input, 5 not calibrated, 6 not set,
  7 likelihood, 10 blocked, 11 too rough), plus two of this message's own: **8 no data** and **9 learning its usual**.
  *Blocked*: something of the rig, the stereoscope, hides what the camera should see. *Too rough*: measured, but with too
  large an error to say.
- **State 2 if and only if `why` is not 0**, for signals, states, the head and the two rates.
- **`value`** is the confidence or the level, and **`threshold`** what it is held against; `null` for none.
- **`since_lab_us`** is 0 when the state is off, or began at an unknown lab time.
- **`from`** names what made a state hold: an empty list unless the state is on; at most 16 entries. `source` is a
  source's name, `against` is `"sessions"`, `"today"` or `null`, `factor` a number or `null`. In both languages the
  field is called `sources`.
- **`out`** names the state's sources that are **not measured** now and so take no part in it, each with its `why` (1 to
  11): at most 16, each once, and none that `from` names. A state can be off or on with some of its sources out; a
  reader says so, and never shows such an "off" as if all had judged.
- **`usual`** says which usuals the state is judged against now: `"past"` (the last sessions, `sessions` in `from`),
  `"today"`, both in that order, or none (`[]`). It is empty for a state that is not measured, or that has no usual.
  `["today"]` alone is a page's "not enough history".
- **`today_from_us`** is the lab time, in µs, from which its `"today"` counts: the start of the first minute kept of the
  source whose `today` began latest, of those judged. `null` when no `"today"` is in use, or when that lab time is
  unknown; never 0. A page says it only when it was later than the session's first minute.
- `looking_away` names the head's signals in `from` and `out` (`states.md`); its `usual` is empty and `today_from_us` is `null`.
- **`head`** is `null` only when the signals message's table names neither a head shape nor a calibration. Otherwise it is
  the object, measured or not:
  - `state` is 0 measured or 2 not measured, as that message's `head_state`, and never 1.
  - `deg` is turn, nod and tilt in degrees, in the signals message's frame and signs: turn positive to the animal's left,
    nod positive up, tilt positive toward its right shoulder. It is a head direction, never where the eyes look.
  - `deg_error` is their **total** error, one standard deviation, each above 0: how far off the truth they may be. **It is the one a page
    shows.** `deg_noise` is the part of it that is new in each set, above 0 and never more than the total
    (`signals-message.md`). **An error or a noise that rounds to 0 is written `0.0001`:** never `0.0`, which would say "exact".
  - No limit for the error is sent. A page calls a head "unsure" when `looking_away`'s `out` holds a source with why 11; on a rig where
    `looking_away` is not set up it cannot, and "measured" stays right, since the error stands beside each angle.
  - `provisional` is true when the head shape is.
  - `side` is `"left"` or `"right"` (the animal's own) for a head turned away, and `null` for no side. It may be there with
    either state: a face is often lost by the turn, and then the side is told and no angle. It is the side of
    the `turned` signal (`signals.md`) that is on in the set the head is of; `null` when none is, when both are, or when the
    signal file has no such signal. So with no head found, a side camera without a picture gives no side.
  - **Not measured, `deg`, `deg_error` and `deg_noise` are `null`** and `why` says the reason: never the last value, and never a
    zero that reads as one.
  - The head's place in mm is not sent here; the signals message has it.
- **`body`**, and its own list of `why`: "The rates", below.
- **How the states are judged,** and which set's state a step carries: `states.md`.

**A step is read only by the table whose id it carries.** A reader that does not hold that table, or finds another
number of rows than its signals, uses nothing of the step (`check_step`); `unpack` alone cannot know this.

## The rates: `body`

`"body":{"heart":X,"breath":Y}` is in every step. X, from the pulse clip, and Y, from the breath probe, are each `null` when that
sensor is not set up on this rig, else:

| Key | Meaning |
|---|---|
| `state` | 0 measured or 2 not measured, never 1 |
| `why` | why it is not measured, by the list below; 0 exactly when measured |
| `rate` | beats, or breaths, a minute, above 0; `null` when not measured. One that would be written `0.0` is refused |
| `rate_error` | its error, one standard deviation, above 0; `null` when not measured. **One that rounds to 0 is written `0.0001`,** as the head's |

**`why` here has numbers of its own. They are the [body message's](body-message.md), not a signal's:** a 6 is *unsteady* here and *not set* in a
signal, a state or the head. A reader needs two lists.

| `why` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | measured | card | sentinel | no barcode | flat | clipped | unsteady | starting | no data | reward | rewards unknown |

1 to 7 are said by the finder ([what is not measured, and why](beats-and-breaths.md)); **8 is this message's own**: nothing says anything of that time, as in a step
that never came. **9 and 10 are the breath's alone,** and the heart's with one is refused: juice was given and the probe is not dry, or the times of rewards are not
heard. The breath's finder says both, on a rig with the reward link ("Juice on the breath probe" there).

C++ `include/xspectator/rates.hpp` (`Rates`, one for each sensor's `Body`); Python `wl_xspectator/ratesref.py`, the reference and the judge.
`tests/test_rates.py` holds the two together.

- **A rate is 60000 / the median, in ms, of the last intervals since measuring last began: up to five of them,** each from one event to the next
  (for an even number the mean of the middle two). `Rates` keeps them itself, and drops them at every change. An event's own `period_ms` is not
  used: after a short break the finder's still holds intervals of before it.
- **There is no rate until enough came: 3 intervals for beats, 1 for breaths** (`kEnoughBeats`, `kEnoughBreaths`). One missed beat doubles an
  interval, and a median of three forgives one; of a missed breath the finder tells, if it saw half of it. **A whole breath that went unseen, in and
  out, is not told:** as the first interval after a break it would show half the true rate until the next breaths came. Shown by hand, and not seen in 24 simulated sessions.
- **The breath's intervals are from one breath in to the next.** One does not count when a breath in was missed in it, which `one_missed` on a
  breath *out* between the two says: two breaths out came in a row. On a breath *in* the flag says that a breath out was missed, and the
  interval is whole. A breath out itself gives no rate and no interval.
- **An interval that is not above 0 is none:** the clock may be set back.
- **`rate_error`** is `rate` × √2 × `error_ms` / that median, with the newest event's `error_ms`: what one interval between two found events is off by when
  their errors are independent. It is on the safe side for the median of several, for a steady rate, and is against the **true median** of the same intervals.
  **It does not hold how the rate itself moved within them:** the mean rate over them can lie further off, for the breath, whose lengths vary more, oftener than for
  the heart.
- **In simulation, no sensor measured** ([the record](../measurements/simulation/2026-12-27-rates.md)): in the standard session 98.2 % of the heart's rates and 97.1 % of the breath's lay
  within twice the error of the true median, 97.9 % and 85.3 % within that of the true mean. After a break half of the first rates came within 1.3 s (heart) and
  2.3 s (breath) of being measured again. With a drop of juice on the probe every 12 s the breath was measured for 35.1 % of the time, and had a rate for 25.6 %.
- **Any change to another `why` than none takes the rate away at once,** and that `why` is said. After a change to none there is no rate
  until there are enough intervals of after it: until then it is not measured, 7 starting.
- **It starts as 1, card,** since nothing has come.
- **The calling order:** the changes of a block (`Body::changes`), then its events. Where a none of no length stands before what ends it, the
  end holds, and that event gives no rate. Nor does an event of the same block that was found before the last change. So the rate at the end of a block does not
  hang on how the samples were cut into blocks.
- **A step's rate is the one held when the step is closed.** Whoever closes it fills `body`, as it fills `states`: **a step whose `body` was never given is
  refused by `pack`** in both languages, and "no sensor on this rig" is said by setting both to none. The newest rate stands until the
  next event or change; a rate that no event renews ends as *flat* when the finder says so, after its longest interval.
  **That needs samples:** when the card stops sending, whoever feeds `Body` must call `lost()` and tell `Rates` the change, or the last rate would stand.
- It is what the sensor's found events say, and no medical statement.

## Lines: the confidence or level of a set

C++ `include/xspectator/lines.hpp` (`Lines`, `page_table`); Python `wl_xspectator/linesref.py`, the reference and the
judge. `tests/test_lines.py` requires the same bytes from both.

| Kind (signals contract) | `value` | `threshold` | Table's `line` |
|---|---|---|---|
| `inside`, `seen`, `apart`, `moving` | the lowest likelihood of the keypoints read, the reference pair included | `floor` | `confidence` |
| `present` | the k-th highest likelihood, k = ceil(share × n), at least 1 | `floor` | `confidence` |
| `sound` | the feature | `above` | `level` |
| `facing`, `head_still`, `head_in`, `head_turning`, `turned` | none | none | `none` |
| `any`, `all` | of the member chosen, below | that member's | leaving out members with `none`: `level` if every other's is, else `confidence`; `none` if no other is left |

- **A camera that is not due** (status 5) keeps the line of the last set it was due in, marked as kept (`kept`), and gives
  its threshold and no value before the first. An `any` or `all` chooses among its members' lines, the kept ones too, and
  is kept when the one chosen is.
- A camera whose slot's status is any other but 0, a pair (not calibrated), inputs of the wrong size, or a value that is not
  finite give no value; the threshold stays. In `present`, a likelihood that is NaN counts as the lowest.
- A floor's threshold is the least f32 at or above it, so an f32 likelihood is under it exactly when it is under the
  floor. Rounding to four decimals for the message comes after, and can hide a difference under 0.0001.
- **`any`, `all`:** of the members whose line is a confidence and that have a value now, the one with the least
  `value - threshold`, the first in `of` on a tie. A member that is itself an `any` or `all` stands for its own chosen
  member. With confidence members and none with a value: no value, and the first such member's threshold; a sound's
  level is never drawn on a confidence line. With no confidence member: the first sound's level. A
  member with no line is never chosen.
- **The table's floors:** a keypoint's is the highest `floor` of the signals that read it (an `apart`'s or `moving`'s
  reference pair included), `null` for none. A signal on a pair reads no camera's keypoint.

## Steps: the sets of 50 ms

`Steps` gathers sets by `step = floor(mid_rig_ns / 50 000 000)` and gives a step once a set of a later one arrives, so
the last step before the sets stop is not given. Its caller fills `run`, `table_id`, `states` and `body`.

- **A step no set fell in is not sent. A step number that is missing means "no data"** (state 2, why 8,
  with `out` and `usual` empty) for every signal, every state, a head that is not `null` and each rate that is not `null`: a reader shows it so, and never carries the step before it
  across.
- **A signal's state** is on if any of its sets was on; else not measured, with the lowest `why`, if any was; else off.
- **`value`** is the step's lowest confidence or highest level, among the sets that have one, with that set's
  `threshold` (the first such set on a tie). With none, `value` is `null` and `threshold` the first set's that has one.
- **A set a signal's camera was not due in is no information:** a state or a line kept from an earlier set counts for
  nothing in a step that has a set of its own for it. A step with none, as at a rate under 20 a second, carries on with what is
  kept, so a camera not due makes neither a gap nor a flicker.
- **`lab_us`** is from the step's first set that knows lab time: `mid_lab_ns` less that set's time into the step, in
  whole µs rounded down; 0 where no set knows it.
- **`head`** is the last measured head of the step's sets: of those measured, the one of the highest set number, whenever it
  came. Only when none was measured is it not measured, with the lowest `why` of its sets; `provisional` is then that of
  the set with the highest number. Of two sets with one number, the first that came.
- A set of an earlier step than the one being gathered is left out, so a number is never sent twice.

## The golden files (`tests/golden/page-v2/`)

| File | What |
|---|---|
| `table_example.json` | 12 signals, of each kind of line, one of them `head_still`; floors with `null` among them; a camera with no keypoints |
| `table_escapes.json` | names JSON must escape, `head_still` among them; a slash, which it must not; the largest `run` |
| `table_numbers.json` | 64 signals, `head_still` `null` |
| `step_example.json` | nothing holds; looking away not calibrated |
| `step_every_why.json` | one signal for each why; a head too rough to say, its shape provisional |
| `step_two_states.json` | drowsy and restless at once, with their sources |
| `step_lab_unknown.json` | `lab_us` and `since_lab_us` 0 |
| `step_nulls.json` | no value, threshold, comparison or factor; a source's name that is escaped |
| `step_out_and_usual.json` | states judged with some sources out, one against today alone |
| `step_head.json` | a head measured |
| `step_head_left.json` | a provisional shape, a head turned to its left, an error that would round to 0 |
| `step_head_turned.json` | a head not measured, turned to its right: no angle, but its side |
| `step_body.json` | heart and breath measured, an error that would round to 0 |
| `step_body_one.json` | the heart measured, the breath not: unsteady |
| `step_body_alone.json` | no pulse clip set up; of the breath no data |
| `step_body_reward.json` | the heart measured, the breath not: juice was given |
| `step_body_rewards_unknown.json` | no pulse clip set up; of the breath, the times of rewards are not heard |
| `step_numbers.json` | numbers of many sizes and the cases of rounding, under `table_numbers.json` |
