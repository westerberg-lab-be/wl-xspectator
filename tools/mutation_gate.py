#!/usr/bin/env python3
# wl-xeyes', at its commit 1c65773 (wl-xcon's at a5f1b819 before that), with the package's name changed, the lists of modules (RETURNS, EXEMPT), and modules in a folder of the package seen too (`declared_modules`, `test_file`). Its comments speak
# of wl-xcon: its tests, its runs and its XC- items.
"""Which modules this change needs mutated, and with what flag.

The full sweep re-runs the whole suite once per function -- twenty-nine modules and
566 functions on 2026-09-30 -- and it grows with every module and every test. This
selects the subset a change can actually have affected, so a push pays for what it
touched. **The full sweep still runs nightly** (`.github/workflows/ci.yml`), and
that is not decoration: see "What this can miss", below.

**`--shard K/N` cuts by function, not by module (PI, 2026-09-30).** The selected
modules' functions are one list -- modules by name, each module's functions in
`mutate.py --all`'s own order -- cut into `N` contiguous chunks whose sizes differ by
at most one. Shard `K` runs chunk `K` as one `mutate.py --all --only <its part>` per
module it touches, so a module can be split between two machines. Until then a
module was kept whole and the modules balanced by function count, which left
`serve` (60 functions) alone on one machine for 2h42m of a push's gate (run
36737681413, read 2026-09-30) however many machines there were. See `shard_plan`.

**The nightly cuts by time (`--by-time`, since 2026-12-02; XC-500).** Equal counts
stopped being equal work: build E's sweep 46424030115 gave shard 4 (57 `check`
functions) 10.0 map-runs of mutants and shard 18 (57 functions) 0.3, and its next,
46622835141, cancelled shard 4 at six hours twice. Each function now weighs what its
mutant took in full sweeps' logs (`SWEEP_WEIGHTS`, written by `tools/sweep_weights.py`),
and the same contiguous order is cut where the weight, not the count, reaches each
shard's share. Every by-time shard builds its map, whatever its count (`run`).

**A new module cannot silently escape the gate.** Every file in `wl_xspectator/`
must appear in `RETURNS` or in `EXEMPT` with a reason, and this script fails if one
does not. That is the actual hazard here -- `findings.py` was added earlier today and
was never added to the workflow's hand-maintained module list, so it would have gone
ungated indefinitely without anyone noticing. A list you have to remember to update is
a list that is wrong.

**A push mutates the functions it changed, since 2026-12-07** (the PI's CI savings): under
`--changed-only` each selected module is cut to the functions whose lines the push's diff
touched, read with `ast` on both sides of the diff, and, for a changed test file, those its
touched tests reached by the map and those the map does not list (`narrow`); where that cannot
be said, the whole module, as before. The branch's full
sweep before its merge, and the nightly, check the rest.

**What this can miss, stated rather than implied.** Mutation coverage is a property of
a module *and* the tests that cover it. Selecting on changed files catches the two
common cases -- the module changed, or its own test file changed -- and misses one:
deleting or weakening a test in `test_a.py` that happened to be the only thing
covering a function in `b.py`. Nothing in a diff makes that visible, so the nightly
full sweep is what catches it. Anything structural (`conftest.py` and the shared
test helpers beside it, `mutate.py` and its progress plugin, `pyproject.toml`, `tasks/`) escalates to a full
sweep here rather than being reasoned about, because those change what every test
sees.

**One map and one restored suite a job** (CI-time design §4.2 and §4.5; the PI's Q2,
"In this build", 2026-11-21). A job of at least `MAP_FROM` functions first runs
`mutate.py --build-map`: one unbroken run of the whole suite under coverage, which is the
job's baseline and also records which tests reach each function. Every module's
`mutate.py --all` then takes `--map`, so each mutant runs its likely tests first and no
module runs a baseline or a restored suite of its own, and the job ends with one
`mutate.py --restored`. That is one unbroken run a job, the map, and one restored run,
where there were two a module. What each module's baseline guarded -- that the tree it
sweeps is the green one -- the map's hash now guards: `mutate.py --map` refuses a tree
that no longer hashes as the map's run saw it, so a module left changed by the one
before it stops the next before any mutant. A failed map build fails the job and sweeps
nothing. A smaller job runs exactly as it did before the map, each module with its own
baseline and restored suite (`run`).

**A map built once, not once a job** (the PI's CI savings of 2026-12-07, "Reuse a nightly
coverage map"). The workflow builds the map in one job, `mutation-map`, on the commit and
neighbor heads a nightly or a hand dispatch sweeps, and keeps it in the Actions cache; the
job's shards and every later push read it there. So a job is given a map, and builds none:

- **`--map PATH`**: the map of this run's own commit (`mutation-map`'s). Read and, when its
  tree hashes as this one, its run is the job's baseline, as the job's own map's was: the
  modules take `--map`, then one restored suite. No map is built.
- **`--reuse-map PATH`**: a map of some other tree (a push reads `main`'s, or its branch's
  last sweep's). The job runs its own plain baseline first (`mutate.py --adopt-map`), which
  writes the map's selections under this tree's hash, then the modules with `--map`, then
  one restored suite. A `--map` whose tree is not this one is treated so too.
- **Neither, or a file that cannot be read** (no map in the cache yet, an evicted one, a
  failed restore): exactly the job before this, building its own map from `MAP_FROM`
  functions and running each module bare below it (`_way`).

A stale map changes only which tests run first: what a selection can and cannot decide is
`tools/mutate.py`'s (its docstring, "A stale selection costs time, never a verdict").
"""

from __future__ import annotations

import argparse
import ast
import bisect
import functools
import importlib.util
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "wl_xspectator"

#: Module -> what a neutered body returns, which decides how sharp the answer is.
#: `[]` for modules whose functions return lists that callers concatenate: it fails
#: exactly the tests covering that function, so "1 failed" localises the coverage.
#: `None` breaks the concatenation and fails everything at once -- still proof the
#: function is load-bearing, but no longer proof any single test isolates it.
#: See `mutate.mutate`'s docstring; these values are the ones the workflow used
#: when the list lived in YAML.
RETURNS: dict[str, str] = {
    "bodymsg": "None",
    "bodyref": "None",
    "calibrate": "None",
    "calibration": "None",
    "frames": "None",
    "headref": "None",
    "headshape": "None",
    "linesref": "None",
    "message": "None",
    "page/__init__": "None",
    "page/__main__": "None",
    "page/server": "None",
    "page/source": "None",
    "page/store": "None",
    "pagemsg": "None",
    "poseref": "None",
    "ratesref": "None",
    "rewardmsg": "None",
    "rewardsref": "None",
    "rig": "None",
    "signalsref": "None",
    "simbody": "None",
    "simhead": "None",
    "simrig": "None",
    "simsound": "None",
    "statesref": "None",
    "truth": "None",
}

#: Modules with nothing to neuter, and why. An entry here is a claim someone made,
#: which is the point: the alternative is a module quietly absent from both lists.
EXEMPT: dict[str, str] = {
    "__init__": "package marker",
}

#: Changes that alter what every test sees, so reasoning about a subset is not
#: sound. Escalate rather than be clever.
GLOBAL = (
    "tests/conftest.py",
    # An autouse fixture: it changes object lifetimes in test_serve.py and test_cli.py.
    "tests/_zmq_release.py",
    # The one frame test_health.py, test_web.py and test_serve.py build their cases on.
    "tests/_frames.py",
    # What test_gaze.py and test_saccade.py read a frame's builds with (XC-413, XC-414): the hot-path
    # tests see only what it counts.
    "tests/_builds.py",
    "tools/mutate.py",
    # Loaded into every suite `mutate.py` runs; it decides what a stopped suite read.
    "tools/suite_progress/wlx_suite_progress.py",
    # The map's coverage configuration (`mutate.py --build-map`): it decides which tests a
    # mutant runs first, so a change to it changes every module's selected runs.
    "tools/suite_progress/coverage.ini",
    "tools/mutation_gate.py",
    "pyproject.toml",
    ".github/workflows/ci.yml",
)

#: A job of at least this many functions builds a map (`run`); a smaller one runs as it
#: did before the map. **An estimate, not a measurement** (CI-time design §4.5): the
#: map is one suite under coverage, about 25 min, against about 100 s it saves a
#: mutant, so it pays from roughly 15 functions. The first nightly under the CI-time
#: build measures both sides, and this is tuned from what it reads.
#:
#: **Only when no map was given, since 2026-12-07** (`--map`, `--reuse-map`): a job given
#: one builds none, whatever its count, since the map's cost was paid once, in
#: `mutation-map`. This is the fallback's threshold, for a job whose cache had no map.
MAP_FROM = 15

#: **What `--by-time` cuts by** (XC-500): each function's mutant measured in *map-runs*,
#: its seconds in a full sweep's log over the seconds that shard's map took, so a function
#: weighs the same whichever of GitHub's runners measured it. `tools/sweep_weights.py`
#: writes it from full sweeps' logs; refreshing it means a new dated file and this line.
#: An `estimates.json` beside it weighs what no log timed (`load_weights`). Here: this
#: repository's own, from two full checks of 2026-12-26 (the README beside it).
SWEEP_WEIGHTS = (
    ROOT / "docs" / "measurements" / "github-actions" / "2026-12-27-mutation-weights" / "weights.json"
)


def declared_modules() -> set[str]:
    """Each by its path in the package without `.py`: `rig`, `page/store`."""
    return {p.relative_to(ROOT / PACKAGE).with_suffix("").as_posix() for p in (ROOT / PACKAGE).rglob("*.py")}


def test_file(module: str) -> str:
    """The test file that is a module's own: `page/store`'s is `tests/test_page_store.py`."""
    return f"tests/test_{module.replace('/', '_')}.py"


def undeclared() -> set[str]:
    """Modules on disk that neither list mentions. Always an error."""
    return declared_modules() - set(RETURNS) - set(EXEMPT)


def select(changed: list[str], *, changed_only: bool = False) -> tuple[list[str], str]:
    """(modules to mutate, why). Pure, so the reasoning is testable.

    `changed_only=True` is what `--changed-only` passes -- a push or pull request.
    A full sweep is now roughly six hours (2026-09-27; see docs/CHECKPOINT.md's CI
    row), so a push runs only what its own diff can have affected and **never
    escalates at all** (the controller's ruling, 2026-09-27, on the PI's intent:
    "the full check nightly only"); the sharded nightly `--all` sweep covers every
    escalation case instead.

    There are exactly two ways below that this function would otherwise escalate
    to every module -- a GLOBAL path, and a `tasks/` path, since reference tasks
    are inputs to many tests just as a GLOBAL file changes what every test sees --
    and `changed_only` is checked in both, not in one and forgotten in the other.
    Each says, when it would have escalated, that it did not and that the nightly
    sweep covers it, so the log does not read like a full check that happened to
    select nothing. **Not escalating adds nothing; it never removes anything**: the
    modules the change touched directly, and their own test files, are still swept
    beside a shared path (2026-09-28 -- until then a shared path returned an empty
    selection early, so a push touching `conftest.py` and `serve.py` swept neither).
    **If a third escalation path is ever added here, it must get
    the same `if changed_only` treatment**, or `--changed-only` silently stops
    meaning "never escalates" for that one path -- `tests/test_mutation_gate.py`'s
    `test_every_escalation_path_in_select_is_covered_by_changed_only` is what would
    need a new case added alongside the new path.
    """
    # Under --changed-only a shared path adds nothing -- but it never *removes*
    # anything either: the modules the change touched directly are still swept below
    # (fix of 2026-09-28; until then a shared path returned an empty selection early,
    # so a push touching `conftest.py` and `serve.py` swept neither).
    not_escalated = ""
    if any(path in GLOBAL for path in changed):
        hit = next(path for path in changed if path in GLOBAL)
        if not changed_only:
            return sorted(RETURNS), f"{hit} changed; it alters what every test sees"
        not_escalated = (
            f"{hit} changed; --changed-only does not escalate on it -- "
            f"the nightly full sweep covers it"
        )
    elif any(path.startswith("tasks/") for path in changed):
        if not changed_only:
            return sorted(RETURNS), "tasks/ changed; reference tasks are inputs to many tests"
        not_escalated = (
            "tasks/ changed; --changed-only does not escalate on it -- "
            "the nightly full sweep covers it"
        )

    chosen: set[str] = set()
    for path in changed:
        if path.startswith(f"{PACKAGE}/") and path.endswith(".py"):
            module = path[len(PACKAGE) + 1 : -len(".py")]
            if module in RETURNS:
                chosen.add(module)
        elif path.startswith("tests/test_") and path.endswith(".py"):
            # `tests/test_gaze.py` covers `wl_xspectator/gaze.py`. A test file with
            # no module of that name -- `test_reference_tasks.py` -- selects nothing,
            # and the nightly is what covers the gap that leaves.
            chosen |= {module for module in RETURNS if test_file(module) == path}
    if not_escalated:
        return sorted(chosen), f"{not_escalated}; swept: changed modules and their own test files"
    return sorted(chosen), "changed modules and their own test files"


@functools.cache
def _load_mutate():
    """`tools/mutate.py`, loaded by path: this directory is not a package.

    The gate reads `_function_names` from it rather than keeping a copy. The names
    a shard hands `mutate.py --only` must be names `mutate.py --all` lists, or
    `--only` refuses them; one listing cannot disagree with itself, and a copy is a
    test that can agree with itself while disagreeing with the tool.
    """
    spec = importlib.util.spec_from_file_location(
        "wlx_mutate_listing", Path(__file__).resolve().parent / "mutate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def module_functions(module: str) -> list[str]:
    """What `tools/mutate.py --all wl_xspectator/<module>.py` would mutate, in its order.

    `mutate._function_names` itself: every `def`, module-level or a method, read
    with `ast` and never a pattern (CLAUDE.md: "a tool that reasons about code asks
    the parser"), and **each name once** -- `mutate()` neuters every definition of
    a name together, so `publish` in three classes is one target. That is what
    keeps a shard boundary from splitting one name between two machines.
    """
    source = (ROOT / PACKAGE / f"{module}.py").read_text()
    return _load_mutate()._function_names(source)


def shard_targets(
    modules: list[str], functions: dict[str, list[str]] | None = None
) -> list[tuple[str, str]]:
    """Every `(module, function)` a sweep of `modules` mutates, in one fixed order:
    modules by name, and each module's functions as `module_functions` lists them.

    Sorted here rather than trusted from the caller, so the order -- and with it
    every shard -- depends only on which modules were selected. `functions`, when
    given, is used instead of reading `wl_xspectator/*.py`, which is what lets a test
    prove the chunking without depending on the package's current shape.
    """
    if functions is None:
        functions = {module: module_functions(module) for module in modules}
    return [(module, name) for module in sorted(modules) for name in functions[module]]


def _chunk(total: int, k: int, n: int) -> tuple[int, int]:
    """`[start, end)` of the `k`-th (1-based) of `n` contiguous chunks of `total`.

    Sizes differ by at most one, and the first `total % n` chunks take the extra
    one each; with `n > total` the last `n - total` chunks are empty.
    """
    size, extra = divmod(total, n)
    start = (k - 1) * size + min(k - 1, extra)
    return start, start + size + (1 if k <= extra else 0)


def shard_plan(
    modules: list[str],
    k: int,
    n: int,
    functions: dict[str, list[str]] | None = None,
    weights: dict[str, float] | None = None,
) -> list[tuple[str, list[str]]]:
    """Shard `k` of `n`: `[(module, [function, ...]), ...]`, in `shard_targets` order.

    Given `weights` (`load_weights`; `--by-time`), the chunks hold near-equal weight
    instead of near-equal counts (`_weighted_chunk`), in the same order and as contiguous.

    **Split by function, not by module (PI, 2026-09-30; the module docstring says
    why).** A module is cut wherever its chunk ends, and each machine runs
    `mutate.py --all --only` on its part of each module it touches.

    The flat target list is cut into `n` contiguous chunks whose sizes differ by at
    most one (`_chunk`). Contiguous rather than dealt round-robin so a shard spans
    few modules: each module it touches costs one `mutate.py` call, and in a job
    under `MAP_FROM` (`run`) one baseline and one restored suite too. A name is
    one target however many times it is defined (`module_functions`), so no
    boundary can fall inside it. Nothing here depends
    on the order modules were given or on anything but the inputs, so every CI job
    computes the same shards while seeing only its own `k`.
    """
    targets = shard_targets(modules, functions)
    if weights is None:
        start, end = _chunk(len(targets), k, n)
    else:
        start, end = _weighted_chunk(target_weights(targets, weights), k, n)
    plan: list[tuple[str, list[str]]] = []
    for module, name in targets[start:end]:
        if plan and plan[-1][0] == module:
            plan[-1][1].append(name)
        else:
            plan.append((module, [name]))
    return plan


def load_weights(path: Path = SWEEP_WEIGHTS) -> dict[str, float]:
    """`{"module.function": map-runs}` from `path` (`SWEEP_WEIGHTS`), refusing a weight that
    is negative or not a finite number: either would bend every boundary after it.

    With the `estimates.json` beside `path`, if there is one: the weights a person set for
    functions no log timed (a job cancelled before them), each with the rule it came from
    in that folder's README. A name both measured and estimated is refused rather than one
    silently chosen: the estimate is stale, and which one the cut used would not show."""
    weights = json.loads(path.read_text(encoding="utf-8"))["weights"]
    beside = path.with_name("estimates.json")
    if beside.exists():
        estimates = json.loads(beside.read_text(encoding="utf-8"))["estimates"]
        both = sorted(set(weights) & set(estimates))
        if both:
            raise SystemExit(
                f"{beside}: {', '.join(both)} measured in {path.name} too; drop the estimate"
            )
        weights = {**weights, **estimates}
    for name, weight in weights.items():
        if not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight < 0:
            raise SystemExit(f"{path}: {name} weighs {weight!r}, not a finite number >= 0")
    return {name: float(weight) for name, weight in weights.items()}


def target_weights(targets: list[tuple[str, str]], weights: dict[str, float]) -> list[float]:
    """Each target's weight, in order: its own; for a function no sweep has weighed yet,
    its module's median; for a module none has, the median of every weight."""
    by_module: dict[str, list[float]] = {}
    for name, weight in weights.items():
        by_module.setdefault(name.split(".", 1)[0], []).append(weight)
    medians = {module: statistics.median(each) for module, each in by_module.items()}
    overall = statistics.median(weights.values()) if weights else 1.0
    return [
        weights.get(f"{module}.{name}", medians.get(module, overall))
        for module, name in targets
    ]


def _weighted_chunk(weights: list[float], k: int, n: int) -> tuple[int, int]:
    """`[start, end)` of the `k`-th (1-based) of `n` contiguous chunks of near-equal weight.

    A target belongs to the chunk its weight's midpoint falls in, the whole weight cut at
    `n` equal marks, so no chunk is more than one target's weight off its share. Every
    target lands in exactly one chunk, in order. Weighing nothing, it is `_chunk`.
    """
    total = sum(weights)
    if total <= 0:
        return _chunk(len(weights), k, n)
    middles = []
    before = 0.0
    for weight in weights:
        middles.append(before + weight / 2)
        before += weight

    def mark(j: int) -> int:
        return len(weights) if j >= n else bisect.bisect_left(middles, j * total / n)

    return mark(k - 1), mark(k)


def parse_shard(value: str) -> tuple[int, int]:
    """Parse `"K/N"` for `--shard`, refusing with a reason rather than a guess.

    `argparse`'s default message for a bad `type=` value is "invalid parse_shard
    value", which does not say what is wrong. `"0/6"` (K below 1), `"7/6"` (K above
    N), `"a/b"` (not integers) and `"3"` (no `/` at all) each get their own
    sentence, naming the value it was given.
    """
    parts = value.split("/")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise argparse.ArgumentTypeError(
            f"--shard wants K/N as two positive integers (e.g. 1/12), got {value!r}"
        )
    k, n = int(parts[0]), int(parts[1])
    if n < 1:
        raise argparse.ArgumentTypeError(f"--shard's N must be at least 1, got {value!r}")
    if k < 1 or k > n:
        raise argparse.ArgumentTypeError(
            f"--shard's K must be between 1 and N ({n}), got {value!r}"
        )
    return k, n


def changed_files(base: str | None) -> list[str] | None:
    """Paths changed since `base`, or `None` when that cannot be determined.

    **Both paths of a moved file** (`--no-renames`, since 2026-12-07; the review's Minor 4).
    With git's default rename detection a moved file lists only its new path, so a test
    file moved from `test_a.py` to `test_b.py` left module `a` unselected. Read without it,
    a move is the old path deleted and the new one added, and each selects its module;
    `moved_files` then names both, and `narrow` sweeps each such module whole."""
    if not base or set(base) == {"0"}:
        return None
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode != 0:
        return None
    return [line for line in result.stdout.splitlines() if line]


def moved_files(base: str) -> set[str] | None:
    """Both paths of every file git's rename detection says moved between the merge-base of
    `base` and `HEAD` (`--name-status -M`, `R<score>\tOLD\tNEW`); `None` when git cannot
    say. A move hides what changed inside it from a line diff, so `narrow` never cuts a
    moved file's module to functions: it sweeps it whole."""
    result = subprocess.run(
        ["git", "diff", "--name-status", "-M", f"{base}...HEAD"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode != 0:
        return None
    moved: set[str] = set()
    for line in result.stdout.splitlines():
        status, *paths = line.split("\t")
        if status.startswith("R"):
            moved.update(paths)
    return moved


def function_count(plan: list[tuple[str, list[str] | None]]) -> int:
    """How many functions `plan` mutates: an entry's `--only` part, or the whole
    module's listing (`module_functions`) when its entry is `None`."""
    return sum(
        len(only) if only is not None else len(module_functions(module))
        for module, only in plan
    )


def _way(count: int, *, dry: bool = False, map_from: int = MAP_FROM) -> str:
    """The line saying whether a job of `count` functions builds a map: printed before
    the build, so it says `building`, and `mutate.py --build-map` then prints its own
    `map:` line with what it built and its time; a dry run says `would build`. A shard cut
    by time builds one at any count (`map_from` 1; `run` says why)."""
    if count >= map_from:
        verb = "would build" if dry else "building"
        why = f"MAP_FROM = {MAP_FROM}" if map_from == MAP_FROM else "cut by time"
        return f"map: {verb} for {count} function(s) ({why})"
    return (
        f"no map: {count} function(s), under MAP_FROM = {MAP_FROM}; "
        f"each module runs its own baseline and restored suite"
    )


#: How a job is given its map (`given_map`): its run's own (the baseline under it), another
#: tree's (borrowed, this job's own baseline first), or none (the job as before 2026-12-07).
OWN, ADOPT, NONE = "own", "adopt", "none"


def given_map(own: str | None, reuse: str | None) -> tuple[str, Path | None, str]:
    """`(OWN | ADOPT | NONE, the map's path, the line saying so)` for the `--map` or
    `--reuse-map` the job was handed. `OWN` only for `--map` of a map whose tree hashes as
    this one's (`tree_hash`). What that map's run proves is narrower than "this job's tree is
    green": it saw the same files under `wl_xspectator/` and `tests/` pass, on another runner, at
    another time, with the neighbor heads its key names and whatever pip dependencies and
    Rust toolchain that job installed, possibly days before (a kept key is reused). This
    runner, today's floating dependencies and the toolchain are checked here only by the
    job's restored suite, which voids every verdict when it is red. Any other readable
    map is `ADOPT`, and an unreadable or absent one `NONE`, which costs time, never a
    verdict (the module docstring)."""
    named = own if own is not None else reuse
    if named is None:
        return NONE, None, "no map given"
    path = Path(named)
    mutate = _load_mutate()
    try:
        found = mutate.read_map(path)
    except SystemExit as refused:
        return NONE, None, f"no map to use ({refused}); the job runs as without one"
    tree = mutate.tree_hash(ROOT)
    if own is not None and found.tree == tree:
        return OWN, path, (
            f"map: {path}, built from this tree ({tree[:12]}) by this run's map job; its run "
            f"is this job's baseline, so no map is built here"
        )
    why = "--map of another tree" if own is not None else "--reuse-map"
    return ADOPT, path, (
        f"map: {path}, built from tree {found.tree[:12]}, this tree is {tree[:12]} ({why}); "
        f"this job runs its own baseline first and borrows only its selections"
    )


def run(
    plan: list[tuple[str, list[str] | None]],
    *,
    map_from: int = MAP_FROM,
    given: tuple[str, Path | None, str] = (NONE, None, "no map given"),
) -> int:
    """One `mutate.py --all` per module, in order: the whole module when its entry
    is `None`, and `--only` its part of the module when a shard cut it.

    From `MAP_FROM` functions, the job's one map comes first (`--build-map`) and
    every module is passed it (`--map`), then one `--restored` suite closes the job
    (the module docstring says why). The map sits in a fresh temporary directory,
    outside the repository so it is no part of the tree it describes, and is removed
    however the job ends. A map that cannot be built fails the job before any
    module runs. Under `MAP_FROM` the commands are exactly those before the map.

    `map_from` is 1 for a shard cut by time (`--by-time`): such a cut can make a shard of a
    few heavy functions, each weighed running its mapped selection, and unmapped each would
    run the whole suite instead.

    `given` is `given_map`'s answer. `OWN`: no map is built, the modules take it, and one
    restored suite closes the job. `ADOPT`: `mutate.py --adopt-map` runs this tree's baseline
    and writes the borrowed map into a fresh temporary directory; a red baseline fails the
    job before any module runs. `NONE`: the job as above, by `map_from`.
    """
    mode, path, said = given
    if mode == OWN:
        print(f"\n{said}", flush=True)
        return _sweep(plan, str(path), build=False)
    if mode == ADOPT:
        print(f"\n{said}", flush=True)
        scratch = tempfile.mkdtemp(prefix="wlx-mutation-map-")
        try:
            adopted = str(Path(scratch) / "map.json")
            command = [sys.executable, "-u", "tools/mutate.py", "--adopt-map", str(path), adopted]
            print(f"\n=== baseline ({' '.join(command[3:])}) ===", flush=True)
            code = subprocess.run(command, cwd=ROOT).returncode
            if code != 0:
                print(
                    f"\nBASELINE FAILED: mutate.py --adopt-map exited {code}; this tree's "
                    f"suite is not green, so no module was swept"
                )
                print("\nMUTATION GATE FAILED: baseline")
                return 1
            return _sweep(plan, adopted, build=False)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    count = function_count(plan)
    print(f"\n{_way(count, map_from=map_from)}", flush=True)
    if count < map_from:
        return _sweep(plan, None)
    scratch = tempfile.mkdtemp(prefix="wlx-mutation-map-")
    try:
        return _sweep(plan, str(Path(scratch) / "map.json"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _sweep(
    plan: list[tuple[str, list[str] | None]], mapped: str | None, *, build: bool = True
) -> int:
    """`run`'s commands, with the map at `mapped`, or none when it is `None`; the map is
    built there first unless `build` is false (a map given, `run`)."""
    # -u: each verdict line leaves when it is reached, so CI timestamps it truthfully
    # and a cancelled job loses no verdict it already reached (XC-331).
    mutate = [sys.executable, "-u", "tools/mutate.py"]
    if mapped is not None and build:
        command = [*mutate, "--build-map", mapped]
        print(f"\n=== map ({' '.join(command[3:])}) ===", flush=True)
        code = subprocess.run(command, cwd=ROOT).returncode
        if code != 0:
            print(
                f"\nMAP BUILD FAILED: mutate.py --build-map exited {code}; the job has "
                f"no baseline, so no module was swept"
            )
            # The gate's own banner too, so a reader grepping a shard for it finds this one.
            print("\nMUTATION GATE FAILED: map build")
            return 1
    failures = []
    for module, only in plan:
        command = [*mutate, "--all"]
        if only is not None:
            command += ["--only", ",".join(only)]
        if RETURNS[module] != "[]":
            command += ["--returns", RETURNS[module]]
        if mapped is not None:
            command += ["--map", mapped]
        command.append(f"{PACKAGE}/{module}.py")
        print(f"\n=== {module} ({' '.join(command[3:])}) ===", flush=True)
        if subprocess.run(command, cwd=ROOT).returncode != 0:
            failures.append(module)
    if mapped is not None:
        # The job's one restored suite: under the map no module ran its own.
        command = [*mutate, "--restored"]
        print(f"\n=== restored ({' '.join(command[3:])}) ===", flush=True)
        if subprocess.run(command, cwd=ROOT).returncode != 0:
            failures.append("restored suite")
            # The review's M4. The map's run, under coverage, was this job's only
            # baseline, so a test red only without coverage (a race the tracer's slowdown
            # hides) went red unseen in every mutant that selected it, and read caught.
            print(
                "\nRESTORED SUITE RED: this job's verdicts are void. The suite is red "
                "unmutated after the mutants, and the only run before them was a baseline "
                "(the map's, under coverage, or this tree's own), so a catch above may be a "
                "test red without any mutant."
            )
    if failures:
        print(f"\nMUTATION GATE FAILED: {', '.join(failures)}")
        return 1
    print(f"\nmutation gate passed: {len(plan)} module(s)")
    return 0


# ---------------------------------------------------------------------------
# A push mutates the functions it changed (the PI's CI savings of 2026-12-07)
# ---------------------------------------------------------------------------

#: A unified diff's hunk header, `@@ -OLD[,COUNT] +NEW[,COUNT] @@`: git's own format, which
#: is read here, never the code it describes (that is `ast`'s, below).
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

Hunk = tuple[int, int, int, int]


def parse_hunks(diff: str) -> list[Hunk]:
    """`(old start, old count, new start, new count)` for each hunk of a `-U0` diff; a count
    git leaves out is 1. A count of 0 is a side the hunk has no lines on."""
    hunks = []
    for line in diff.splitlines():
        found = HUNK.match(line)
        if found:
            a, b, c, d = found.groups()
            hunks.append((int(a), 1 if b is None else int(b), int(c), 1 if d is None else int(d)))
    return hunks


def _lines(hunks: list[Hunk], side: str) -> set[int]:
    """The line numbers the hunks removed or changed (`side` "old") or added or changed
    ("new"), each in its own file's numbering."""
    if side == "old":
        return {n for a, b, _, _ in hunks for n in range(a, a + b)}
    return {n for _, _, c, d in hunks for n in range(c, c + d)}


def _definitions(source: str | None, kinds: tuple[type, ...], *, top: bool) -> list[tuple[str, int, int]]:
    """`(name, first line, last line)` of every definition of `kinds` in `source`, read with
    `ast`, from its first decorator (a decorator or a default changes what a call does) to its
    `end_lineno`; only the module's own statements when `top`. `[]` for no source;
    a source that does not parse raises `SyntaxError` to the caller."""
    if source is None:
        return []
    tree = ast.parse(source)
    nodes = tree.body if top else ast.walk(tree)
    return [
        (node.name, min([node.lineno, *(d.lineno for d in node.decorator_list)]), node.end_lineno)
        for node in nodes
        if isinstance(node, kinds)
    ]


_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def touched_functions(old: str | None, new: str, hunks: list[Hunk]) -> list[str]:
    """The functions of `new` a change touched, in `mutate.py --all`'s order: every name with
    a definition whose lines the change added or changed in `new`, or whose lines it removed
    or changed in `old` (the file before; `None` for a new file), that `new` still defines.

    **Read with the parser** (CLAUDE.md: "a tool that reasons about code asks the parser"):
    `ast` gives each definition's lines, a nested one and a method included, and the hunks
    only say which lines moved. Both sides, so a change that only deletes lines inside a
    function still names it, which the new file's numbering alone cannot place. A line
    outside every function -- an import, a constant, a class attribute -- names none: the
    branch's full sweep before its merge is what covers it (the PI, 2026-12-07). `new` that
    does not parse raises `SyntaxError`; `old` that does not parse adds nothing."""
    names = {
        name
        for name, first, last in _definitions(new, _FUNCTIONS, top=False)
        if _lines(hunks, "new") & set(range(first, last + 1))
    }
    try:
        before = _definitions(old, _FUNCTIONS, top=False)
    except SyntaxError:
        before = []
    names |= {
        name for name, first, last in before if _lines(hunks, "old") & set(range(first, last + 1))
    }
    return [name for name in _load_mutate()._function_names(new) if name in names]


def touched_tests(old: str | None, new: str, hunks: list[Hunk]) -> set[str] | None:
    """The tests of a test file a change touched: the names of its top-level test functions
    and classes (pytest's default `test*` and `Test*`) whose lines it added, changed or
    removed, on either side. **`None` when the change can reach tests it does not name**: a
    line inside any other top-level statement (an import, a constant, a string of test data)
    or a top-level definition that is no test (a helper, a fixture) changed; then the caller
    takes the whole module, as before 2026-12-07. **Asked of the parser**: each top-level
    statement's lines are `ast`'s, from its first decorator to its `end_lineno`, and only a
    line outside every one (a blank line or a comment between statements) is passed over, so
    the blank lines around a new test do not widen it, and a line inside a string never
    reads as blank or as a comment (the review's I2)."""
    found: set[str] = set()
    for source, side in ((new, "new"), (old, "old")):
        try:
            spans = _definitions(source, (*_FUNCTIONS, ast.ClassDef), top=True)
            statements = _statements(source)
        except SyntaxError:
            return None
        for line in _lines(hunks, side):
            inside = [name for name, first, last in spans if first <= line <= last]
            if not inside:
                if any(first <= line <= last for first, last in statements):
                    return None
                continue
            for name in inside:
                if not name.startswith(("test", "Test")):
                    return None
                found.add(name)
    return found


def _statements(source: str | None) -> list[tuple[int, int]]:
    """`(first line, last line)` of each top-level statement of `source`, a decorated one from
    its first decorator; `[]` for no source. A source that does not parse raises."""
    if source is None:
        return []
    return [
        (min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", ()))]), node.end_lineno)
        for node in ast.parse(source).body
    ]


def _named_in_map(suite_map, test_file: str) -> set[str]:
    """Every name a map's node id in `test_file` carries after its file, parameters dropped:
    the tests (and test classes) the map knows there, by the names `reached` matches."""
    return {
        part.split("[", 1)[0]
        for test_id in suite_map.tests
        if test_id.split("::", 1)[0] == test_file
        for part in test_id.split("::")[1:]
    }


def reached(suite_map, module: str, test_file: str, tests: set[str]) -> set[str]:
    """The functions of `module` that the map says one of `tests` (top-level names in
    `test_file`) reached: a node id is one of them when it is in that file and one of its
    `::` parts, parameters dropped, is a name in `tests`."""
    picked = {
        n
        for n, test_id in enumerate(suite_map.tests)
        if test_id.split("::", 1)[0] == test_file
        and {part.split("[", 1)[0] for part in test_id.split("::")[1:]} & tests
    }
    return {
        name
        for name, indices in suite_map.functions.get(f"{PACKAGE}/{module}.py", {}).items()
        if picked.intersection(indices)
    }


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def _sides(base: str, path: str) -> tuple[str | None, str, list[Hunk]] | None:
    """`(path before, path now, the hunks between)`: before at the merge-base of `base` and
    `HEAD` (what `changed_files`' `base...HEAD` diffs from; `None` when it had no such file),
    now as on disk. `None` when git cannot say, or the file is gone now."""
    fork = _git("merge-base", base, "HEAD")
    diff = _git("diff", "-U0", "--no-color", "--no-renames", f"{base}...HEAD", "--", path)
    now = ROOT / path
    if fork.returncode != 0 or diff.returncode != 0 or not now.is_file():
        return None
    shown = _git("show", f"{fork.stdout.strip()}:{path}")
    old = shown.stdout if shown.returncode == 0 else None
    return old, now.read_text(encoding="utf-8"), parse_hunks(diff.stdout)


def narrow(
    modules: list[str], changed: list[str], base: str, suite_map,
    moved: set[str] | None = frozenset(),
) -> tuple[dict[str, list[str] | None], list[str]]:
    """What a push mutates of each module `select` chose: `{module: [function, ...]}` in
    `mutate.py --all`'s order, `None` for the whole module, a module with nothing to mutate
    left out; and a line for each saying why.

    **The functions it changed** (the PI, 2026-12-07: a push mutates "only the functions it
    changed", "not whole changed modules"): of a changed `wl_xspectator/<module>.py`, those
    `touched_functions` names. **And those its changed tests reached**: of a changed
    `tests/test_<module>.py`, the functions of that module the map says the touched tests
    reached (`touched_tests`, `reached`), so a test weakened or deleted on a push still has
    the functions it guarded mutated, as the module rule did before; with them, every function
    of the module the map does not list (added since the map's tree, so a weakened test may
    have been its only cover). A test this change adds, absent from the file before it, reaches
    nothing here: a new test can only catch more. **The whole module, as before**, wherever
    this cannot say: no map; a touched test the file had before this change but the map does
    not know (added on the branch since the map's tree, by an earlier push: what it reached
    is unknown; the review's I1); a test-file change it cannot pin to named tests; a file git
    cannot diff; or source that does not parse (`mutate.py --all` then refuses it, as it
    would have); or a source or test file that moved (`moved`, `moved_files`'s, `None` when git
    could not say, which takes every module whole: the review's Minor 4)."""
    plan: dict[str, list[str] | None] = {}
    why: list[str] = []
    for module in modules:
        names: set[str] = set()
        whole = ""
        source, tests = f"{PACKAGE}/{module}.py", test_file(module)
        if moved is None:
            whole = "git cannot say which files moved"
        elif moved & {source, tests}:
            whole = f"{', '.join(sorted(moved & {source, tests}))} moved"
        if source in changed and not whole:
            sides = _sides(base, source)
            if sides is None:
                whole = f"git cannot diff {source}"
            else:
                try:
                    names |= set(touched_functions(*sides))
                except SyntaxError:
                    whole = f"{source} does not parse"
        if tests in changed and not whole:
            sides = _sides(base, tests)
            if sides is None:
                whole = f"git cannot diff {tests}, or it was deleted"
            elif suite_map is None:
                whole = f"{tests} changed and there is no map to say what its tests reach"
            else:
                touched = touched_tests(*sides)
                # A test the file had before this change that the map does not know was added
                # since the map's tree -- on this branch, by an earlier push -- so what it
                # reached is unknown, and a change to it is the whole module (review I1).
                # Only once `touched` is known: it is `None` when a side does not parse, and
                # then this parse would raise.
                before = set() if touched is None else {
                    name for name, _, _ in _definitions(sides[0], (*_FUNCTIONS, ast.ClassDef), top=True)}
                unknown = sorted((touched or set()) & before - _named_in_map(suite_map, tests))
                if touched is None:
                    whole = f"{tests} changed outside any test it could name"
                elif unknown:
                    whole = (
                        f"{tests}: {', '.join(unknown)} changed, and the map, from before it, "
                        f"cannot say what it reached"
                    )
                else:
                    names |= reached(suite_map, module, tests, touched)
                    # And every function the map does not list: added since its tree, so a
                    # weakened test may have been its only cover (review I1).
                    mapped = suite_map.functions.get(f"{PACKAGE}/{module}.py", {})
                    names |= {name for name in module_functions(module) if name not in mapped}
        listed = module_functions(module)
        if whole:
            plan[module] = None
            why.append(f"{module}: the whole module, {len(listed)} function(s) -- {whole}")
            continue
        chosen = [name for name in listed if name in names]
        if not chosen:
            why.append(f"{module}: nothing -- no function's lines changed and no changed test reached one")
            continue
        plan[module] = chosen
        why.append(f"{module}: {len(chosen)} of {len(listed)} function(s) -- {', '.join(chosen)}")
    return plan, why


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all", action="store_true", help="every module (the nightly, and workflow_dispatch)"
    )
    parser.add_argument("--base", help="git ref to diff against")
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help=(
            "only modules whose own source or test file changed, cut to the functions "
            "the change touched or its changed tests reached (narrow); never escalates on "
            "GLOBAL (pushes and pull requests -- the nightly --all sweep covers the "
            "rest)"
        ),
    )
    parser.add_argument(
        "--shard",
        type=parse_shard,
        metavar="K/N",
        help=(
            "run only the K-th of N contiguous, near-equal chunks of the selected "
            "modules' functions, a module cut wherever its chunk ends (see "
            "shard_plan)"
        ),
    )
    parser.add_argument(
        "--by-time",
        action="store_true",
        help=(
            "with --shard: chunks of near-equal measured time, not count (SWEEP_WEIGHTS; "
            "the nightly), each building its map"
        ),
    )
    maps = parser.add_mutually_exclusive_group()
    maps.add_argument(
        "--map",
        metavar="PATH",
        help=(
            "this run's own map (the workflow's mutation-map job): when its tree is this one "
            "its run is the job's baseline and no map is built; an unreadable one is ignored"
        ),
    )
    maps.add_argument(
        "--reuse-map",
        metavar="PATH",
        help=(
            "a map of any tree (main's, for a push): this job runs its own baseline and "
            "borrows the map's selections; an unreadable one is ignored"
        ),
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.by_time and not args.shard:
        parser.error("--by-time cuts --shard's chunks; give --shard K/N as well")

    missing = undeclared()
    if missing:
        # Loud and fatal on purpose. A module absent from both lists is ungated, and
        # nothing else in this repository would ever say so. This guard fires before
        # --all, --changed-only or --shard are even looked at, so no mode can skip it.
        print(
            f"UNDECLARED MODULE(S): {', '.join(sorted(missing))}\n"
            f"Add each to RETURNS in tools/mutation_gate.py, or to EXEMPT with a "
            f"reason. A module in neither list is silently ungated."
        )
        return 1

    changed: list[str] | None = None
    if args.all:
        modules, why = sorted(RETURNS), "--all"
    else:
        changed = changed_files(args.base)
        if changed is None:
            modules, why = sorted(RETURNS), f"cannot diff against {args.base!r}; not guessing"
        else:
            modules, why = select(changed, changed_only=args.changed_only)

    print(f"mutation gate: {len(modules)} module(s) -- {why}")
    print(f"  selected: {', '.join(modules) if modules else '(none)'}")

    # **A push mutates the functions it changed** (the PI, 2026-12-07): under --changed-only,
    # each selected module is cut to what `narrow` names, the map it reads being the one
    # this job was given. Only with a diff: an undiffable base still sweeps every module.
    narrowed: dict[str, list[str] | None] = {module: None for module in modules}
    if args.changed_only and changed is not None and modules:
        named = args.map if args.map is not None else args.reuse_map
        try:
            suite_map = _load_mutate().read_map(Path(named)) if named is not None else None
        except SystemExit:
            suite_map = None
        narrowed, lines = narrow(modules, changed, args.base, suite_map, moved_files(args.base))
        print("  each module's functions (only those the change touched, or its changed tests reached):")
        for line in lines:
            print(f"    {line}")
        modules = [module for module in modules if module in narrowed]

    # --shard is literal: it cuts the functions of whatever `modules` already is,
    # never re-expanding it. `ci.yml` pairs it with `--all` (the nightly) and with
    # `--changed-only` (a push); a small selection cut twelve ways is mostly empty
    # shards, and an empty shard passes at once.
    plan: list[tuple[str, list[str] | None]] = [(module, narrowed[module]) for module in modules]
    if args.shard and modules:
        k, n = args.shard
        functions = {
            module: module_functions(module) if narrowed[module] is None else narrowed[module]
            for module in modules
        }
        hollow = [module for module in modules if not functions[module]]
        if hollow:
            # Unsharded, `mutate.py --all` refuses a module it finds nothing in. A
            # module with no targets lands in no chunk, so sharded it would vanish
            # from every shard and the gate would pass having never examined it.
            # Every shard computes the whole list, so every shard refuses.
            print(
                f"NO FUNCTIONS TO MUTATE: {', '.join(hollow)}\n"
                f"`mutate.py --all` would refuse each one (no `def`, or source that "
                f"does not parse). Fix it, or move it to EXEMPT with a reason."
            )
            return 1
        targets = shard_targets(modules, functions)
        total = len(targets)
        weights = load_weights() if args.by_time else None
        chosen = shard_plan(modules, k, n, functions, weights)
        count = sum(len(names) for _, names in chosen)
        print(
            f"  shard {k}/{n}: {count} of {total} function(s), in {len(chosen)} "
            f"module(s) -- contiguous by module name, then by function"
        )
        if weights is not None:
            # What the cut expects, so a log can be held to it: each map-run is this job's
            # own map's seconds (`SWEEP_WEIGHTS`).
            each = dict(zip(targets, target_weights(targets, weights)))
            mine = sum(each[(module, name)] for module, names in chosen for name in names)
            unweighed = sum(f"{module}.{name}" not in weights for module, name in targets)
            print(
                f"  cut by time: {mine:.2f} of {sum(each.values()):.2f} map-runs of mutants "
                f"({SWEEP_WEIGHTS.relative_to(ROOT)}); {unweighed} function(s) not in it "
                f"or its estimates weighed at their module's median"
            )
        for module, names in chosen:
            print(f"    {module} ({len(names)}): {', '.join(names)}")
        if not chosen:
            print(
                f"  shard {k}/{n} is empty: {n} shard(s) requested for {total} "
                f"function(s); nothing to run"
            )
            return 0
        plan = chosen

    if not modules:
        print("  nothing this change could have affected; the nightly sweep covers the rest")
        return 0
    map_from = 1 if args.by_time else MAP_FROM
    given = given_map(args.map, args.reuse_map)
    if args.dry_run:
        # `run`'s own line, so a dry run says whether the job would build a map.
        if given[0] == NONE:
            print(f"  {_way(function_count(plan), dry=True, map_from=map_from)}")
        else:
            print(f"  {given[2]}")
        return 0
    if given[0] == NONE and (args.map is not None or args.reuse_map is not None):
        print(f"\n{given[2]}", flush=True)
    return run(plan, map_from=map_from, given=given)


if __name__ == "__main__":
    raise SystemExit(main())
