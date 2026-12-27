#!/usr/bin/env python3
"""Weigh each function's mutant from full sweeps' logs, for `mutation_gate.py --by-time`.

    python3 tools/sweep_weights.py OUT_DIR LOG [LOG ...] [--jobs JOBS_TSV]

Each `LOG` is one `mutation-full` job's log as GitHub serves it (`gh api
repos/OWNER/REPO/actions/jobs/ID/logs`, named `s<K>.log` for shard `K`): every line starts
with its ISO timestamp. A mutant's seconds are the time from the line before it -- its
module's `baseline:` line, or the mutant line before it -- to its own verdict line, so they
hold its selected run, its confirmation and any full run, which is what a shard spends on it.

**The unit is the restored-suite run** (XC-629, its first option; CI time revision 2, §9).
A mutant's seconds are divided by the seconds that job's own restored suite took -- the gate's
`=== restored (--restored) ===` banner to the `restored:` line after it, the whole suite run
once more on the same runner -- so a weight does not depend on which of GitHub's runners,
some half again as fast as others, measured it. Until 2026-12-07 the divisor was the job's
own map (`map: ... built in Ns`); since then a shard is given its run's map and builds none,
so no shard prints that line, and every shard that closes prints its restored suite. A
module's own `restored: left to the caller (--map)` line, printed before the banner, is
not the suite and is not read. The span is never taken under the seconds pytest prints on
the `restored:` line: GitHub stamps a line when it reaches the log, and once stamped the
banner with the summary, 22 minutes late (sweep 47513514864's shard 18), which would have
weighed that shard's mutants millions of times too heavy.

A job cancelled before its restored suite (at GitHub's six hours) still timed the mutants it
judged, and for some functions they are the only times there are: its mutants are divided by
the median restored suite of the logs that printed one, and its rows say `median`, not
`own`. With no log that printed one there is nothing to divide by, and nothing is written.

`OUT_DIR/observations.tsv` keeps every observation; `OUT_DIR/weights.json` holds each
function's mean over the logs that timed it, which `tools/mutation_gate.py`'s
`SWEEP_WEIGHTS` names. A function in no log is weighed by the gate at its module's median.

With `--jobs` (the run's jobs: `name`, `conclusion`, `started_at`, `completed_at`,
`seconds`, tab-separated, a header first), `OUT_DIR/fixed.tsv` gives each closed job's time
outside its restored suite and its mutants: job - restored x (1 + its mutants' weights). That
is the four-hour bound's fixed part (`tests/test_mutation_gate.py`). A job is matched to its
log by shard (`mutation-full (K)` to `s<K>.log`); only a job whose log timed its own
restored suite is read.
"""

from __future__ import annotations

import datetime
import json
import re
import statistics
import sys
from pathlib import Path

#: A GitHub log line: its timestamp (to the microsecond; GitHub writes seven digits),
#: then the text. The first line of a downloaded log may carry a byte-order mark.
LINE = re.compile(r"^\ufeff?(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.(\d{6})\d*Z (.*)$")
#: `tools/mutation_gate.py`'s restored suite (its `run`): the banner, then `mutate.py
#: --restored`'s summary line.
RESTORED_START = re.compile(r"^=== restored \(--restored\) ===")
RESTORED_END = re.compile(r"^restored: ")
#: pytest's own clock on that line (`... in 1352.55s (0:22:32)`).
RESTORED_SECONDS = re.compile(r" in (\d+(?:\.\d+)?)s\b")
#: Here a module may lie in a folder of the package, and is named by its path: `page/store`.
MODULE = re.compile(r"^=== ([a-z_][a-z0-9_/]*) \(--all ")
BASELINE = re.compile(r"^baseline: ")
#: `tools/mutate.py`'s verdict lines, as its `main` prints them.
VERDICT = re.compile(r"^  (?:caught|SURVIVED|SKIPPED|inert|TIMED OUT)\s+(\S+)")
#: A `--jobs` row's name, and a log's: shard `K`.
JOB = re.compile(r"^mutation-full \((\d+)\)$")
LOG = re.compile(r"^s(\d+)\.log$")

OWN, MEDIAN = "own", "median"


def observations(text: str) -> tuple[float | None, list[tuple[str, float]]]:
    """One log's restored suite in seconds (`None` without its `restored:` line) and
    `[("module.function", seconds), ...]` in log order."""
    restored: float | None = None
    restoring: datetime.datetime | None = None
    module: str | None = None
    since: datetime.datetime | None = None
    seen: list[tuple[str, float]] = []
    for raw in text.splitlines():
        line = LINE.match(raw)
        if line is None:
            continue
        at = datetime.datetime.fromisoformat(f"{line[1]}.{line[2]}")
        said = line[3]
        if RESTORED_START.match(said):
            restoring = at
        elif RESTORED_END.match(said) and restoring is not None and restored is None:
            # Never under pytest's own clock: GitHub can stamp the banner when the summary
            # arrives (sweep 47513514864's shard 18: both at 03:29:30, its suite 1349.78 s).
            clock = RESTORED_SECONDS.search(said)
            restored = max((at - restoring).total_seconds(), float(clock[1]) if clock else 0.0)
        elif found := MODULE.match(said):
            module = found[1]
        elif BASELINE.match(said):
            since = at
        elif (found := VERDICT.match(said)) and module is not None and since is not None:
            seen.append((f"{module}.{found[1]}", (at - since).total_seconds()))
            since = at
    return restored, seen


def _name(log: Path) -> str:
    return f"{log.parent.name}/{log.name}"


def weigh(
    logs: list[Path],
) -> tuple[list[tuple[str, float, str, str, float]], dict[str, float]]:
    """Every observation `(log, restored seconds, calibration, function, seconds)`, and
    each function's mean weight in restored-suite runs over the logs that timed it.

    `calibration` is `"own"`, or `"median"` for a log with no restored suite, divided by
    the median of the logs' that have one."""
    read = [(log, *observations(log.read_text(encoding="utf-8", errors="replace"))) for log in logs]
    timed = [restored for _, restored, _ in read if restored]
    if not timed:
        raise SystemExit("no log printed its restored suite; nothing to weigh by, nothing written")
    median = statistics.median(timed)
    rows: list[tuple[str, float, str, str, float]] = []
    runs: dict[str, list[float]] = {}
    for log, restored, seen in read:
        divisor, calibration = (restored, OWN) if restored else (median, MEDIAN)
        for name, seconds in seen:
            rows.append((_name(log), divisor, calibration, name, seconds))
            runs.setdefault(name, []).append(seconds / divisor)
    return rows, {name: round(statistics.mean(each), 4) for name, each in sorted(runs.items())}


def fixed(
    jobs: list[tuple[str, float]], rows: list[tuple[str, float, str, str, float]]
) -> list[tuple[str, float, float, float, float]]:
    """Per job `(log, job seconds, restored seconds, its weights' sum, job - restored x
    (1 + sum))`, for the jobs whose log timed its own restored suite."""
    out = []
    for log, seconds in jobs:
        own = [row for row in rows if row[0] == log and row[2] == OWN]
        if not own:
            continue
        restored = own[0][1]
        total = sum(each / restored for *_, each in own)
        out.append((log, seconds, restored, total, seconds - restored * (1 + total)))
    return out


def read_jobs(path: Path, logs: list[Path]) -> list[tuple[str, float]]:
    """`(log, seconds)` for each `mutation-full (K)` job of `path` whose log, `s<K>.log`, is
    in `logs`. A job cancelled before its restored suite is left out later, by `fixed`."""
    by_shard = {int(found[1]): _name(log) for log in logs if (found := LOG.match(log.name))}
    jobs = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines[1:]:
        name, _, _, _, seconds = line.split("\t")
        found = JOB.match(name)
        if found and int(found[1]) in by_shard:
            jobs.append((by_shard[int(found[1])], float(seconds)))
    return jobs


def main(argv: list[str]) -> int:
    jobs_tsv: Path | None = None
    if "--jobs" in argv:
        at = argv.index("--jobs")
        if at + 1 >= len(argv):
            raise SystemExit("--jobs takes the run's jobs TSV")
        jobs_tsv = Path(argv[at + 1])
        argv = argv[:at] + argv[at + 2 :]
    if len(argv) < 2:
        raise SystemExit("usage: sweep_weights.py OUT_DIR LOG [LOG ...] [--jobs JOBS_TSV]")
    out, logs = Path(argv[0]), sorted(Path(arg) for arg in argv[1:])
    rows, weights = weigh(logs)
    if not weights:
        raise SystemExit("no log gave a timed mutant; nothing written")
    out.mkdir(parents=True, exist_ok=True)
    (out / "observations.tsv").write_text(
        "log\trestored_seconds\tcalibration\tfunction\tseconds\n"
        + "".join(
            f"{log}\t{restored:.1f}\t{calibration}\t{name}\t{seconds:.1f}\n"
            for log, restored, calibration, name, seconds in rows
        ),
        encoding="utf-8",
    )
    (out / "weights.json").write_text(
        json.dumps(
            {
                "script": "tools/sweep_weights.py",
                "unit": "restored-suite runs: a mutant's seconds over its job's restored suite seconds",
                "logs": sorted({log for log, *_ in rows}),
                "median_calibrated": sorted({log for log, _, how, *_ in rows if how == MEDIAN}),
                "weights": weights,
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    if jobs_tsv is not None:
        (out / "fixed.tsv").write_text(
            "log\tjob_seconds\trestored_seconds\tweights\tfixed_seconds\n"
            + "".join(
                f"{log}\t{job:.1f}\t{restored:.1f}\t{total:.4f}\t{rest:.1f}\n"
                for log, job, restored, total, rest in fixed(read_jobs(jobs_tsv, logs), rows)
            ),
            encoding="utf-8",
        )
    print(f"{len(weights)} function(s) weighed from {len(rows)} observation(s) in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
