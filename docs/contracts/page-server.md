# The page program (what a browser is served)

The behavior page's rows and pictures, live and past, from the camera computer (the page's design,
`docs/superpowers/specs/2026-12-24-behavior-page-design.md`, §2.3, §2.4 and §4). It is read-only: nothing a browser
sends changes anything. It is a program of its own, off the path from image to signal, and may be slow or die without
the camera program noticing. Until the camera program exists it is fed from a folder:

    pip install -e ".[page]"
    python -m wl_xspectator.page --config page/example.toml --folder DIR

It prints `serving http://ADDRESS:PORT`, plays the folder at the pace it happened, and goes on serving what it holds
after the folder's end. A config or folder it cannot use stops it with the reason. The folder is the program's own
(`wl_xspectator/page/source.py`, `write_folder`), not a contract.

It speaks plain HTTP and asks no one who they are. `page/example.toml` binds this computer only.

## The config

TOML. Every setting is required; a missing or unknown one is refused by name. There are no defaults.

| Setting | Meaning |
|---|---|
| `bind`, `port` | the IPv4 address and port it listens on; port 0 picks a free one |
| `host_names` | the names a request's `Host` may give, each without a port; one or more |
| `allow_origins` | the origins of other pages that may read it, `http://name:port`; may be empty; no `"*"` |
| `keep_s`, `keep_per_s` | how far back pictures are kept, and how many a second for each camera |
| `past_within_ms` | how near the asked moment a kept picture must be |
| `gap_s`, `live_after_s`, `display_floor` | the page's own settings, passed on in `/table`, as is `keep_s` |
| `jpeg_quality` | 1 to 100 |
| `most_connections` | how many connections may be open at once, 1 or more (below, "Slow browsers") |
| `[signal.<name>]` `label`, `group` | a signal's readable name and group. A signal without one shows its own name, ungrouped. A name the table does not have is refused |

## Requests

GET only. A request whose `Host` (port aside, case aside) is not one of `host_names`, or that has none or two, is
**421**. Any other method is **405**. Any other path is **404**. Every response carries `Cache-Control: no-store` and
`Vary: Origin`, and `Access-Control-Allow-Origin` only when the asking `Origin` is one of `allow_origins`, naming it. A GET that brings a body (`Content-Length` or `Transfer-Encoding`) is
answered and its connection closed.

| GET | Gives |
|---|---|
| `/table` | `{"table":T,"signals":[{"name","label","group"}],"gap_s","live_after_s","display_floor","keep_s"}`. `T` is the table message (`page-message.md`) as an object, `null` before one came; `group` is `null` when ungrouped |
| `/steps` | a list of step messages, oldest first |
| `/live` | server-sent events (below) |
| `/picture/<slot>/<set>.jpg` | that picture, 8-bit gray JPEG, or 404 when it is not held |
| `/past?lab_us=N` | a list of five, one a slot: the nearest kept picture's notice, or `null` when none lies within `past_within_ms`. `N` is a whole number; anything else is **400** |

A **picture notice** is `{"slot","set","lab_us","scale","keypoints"}`. `keypoints` has one `[x, y, likelihood]` for
each of the table's keypoints of that camera, in its order, `x` and `y` in full-sensor pixels; multiply by `scale` for
picture pixels. A value not known is `null`. `lab_us` 0 is unknown.

A page draws pictures by fetching them by script and showing them as `blob:`, so the page that holds them needs this
address only in `connect-src`.

### `/steps`

- The last minute: at most 1200 steps, ending at the newest received, of the current table only.
- **No step number is left out.** A step no set fell in is never sent by the camera program, so it is filled in here:
  state 2 with why 8 (no data) for every signal and state, no value or threshold, and the head and each rate of the body the same unless the step
  held before it has `null` there. Its `lab_us` is placed 50 ms a step from a step that was received, and is 0 where that
  one's is 0.
- Nothing before the first step received is filled.
- **Nothing after the newest step is filled.** If the steps stop arriving, the last ones stay: a page must judge silence
  by what arrives on `/live`. **Until a step has come there, it calls nothing in `/steps` the present:** the state now is
  not measured. It does not ask the browser's clock, which may be wrong.
- Whether a sensor of the body is set up is what the newest step says: a page gives one that is `null` there no place at all, and
  shows one that is there and not measured as such, with its reason (`page-message.md`, "The rates": a list of its own).

### `/live`

| `event:` | `data:` | When |
|---|---|---|
| `table` | as `/table` | on connecting, if there is a table, and when it changes |
| `step` | a step message, byte for byte as received | each step, as it came: no gap is filled |
| `picture` | a picture notice | each picture |

A line `:` alone is written when nothing else has been for 5 s. A new `run`, or a changed table, voids the steps before
it. A missing step number means no data.

A page opens `/live`, and once it is open asks for `/steps`, so that no step falls between them.

## What it keeps, all in memory

- The last minute of steps.
- For each camera, `keep_s × keep_per_s` pictures as JPEG (at most one in each `1/keep_per_s` s of lab time), none
  older than `keep_s` before that camera's newest; the oldest goes first. A picture of unknown lab time is never past.
- For each camera, its newest 25 pictures whether kept or not, so that a notice just sent can be fetched.
- A new run starts all of it over. A changed table within a run drops the steps, and the pictures too if the cameras
  changed.

A message that breaks `page-message.md` is counted and dropped, as are a step whose table is not held, a picture that
came before any table, and one that is not a picture (or whose points are not as many as the table's). The rest go on.

## Slow browsers

Each `/live` stream has its own queue of 256 events. When it is full its picture notices go first; when it is full of
rows and tables, the browser is disconnected. Reconnecting fills the rows again from `/steps`. A connection that takes
nothing for 10 s is closed.

**At most `most_connections` are open at once.** One more is answered **503**, `too many connections`, whatever it asks
and before its `Host` and `Origin` are looked at, and closed; those open are not touched. A browser takes one for
`/live` and up to five more a page.
