"""The mutation tools see every module of the package, those in a folder of it too. Only their lists: no mutation runs."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ON_DISK = {p.relative_to(ROOT / "wl_xspectator").with_suffix("").as_posix() for p in (ROOT / "wl_xspectator").rglob("*.py")}


@pytest.fixture(scope="module", params=["mutation_gate", "mutate"])
def tool(request):
    name = f"{request.param}_under_test"
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{request.param}.py")
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        spec.loader.exec_module(module)
        yield request.param, module
    finally:
        sys.path.remove(str(ROOT / "tools"))
        del sys.modules[name]


def test_every_module_is_seen(tool):
    name, module = tool
    assert "page/store" in ON_DISK
    if name == "mutate":
        assert {p.relative_to(ROOT / "wl_xspectator").with_suffix("").as_posix() for p in module.modules_of(ROOT)} == ON_DISK
        return
    assert module.declared_modules() == ON_DISK
    assert module.undeclared() == set(), "each is to be named in RETURNS, or in EXEMPT with a reason"
    assert not (set(module.RETURNS) | set(module.EXEMPT)) - ON_DISK
    for each in module.RETURNS:
        module.module_functions(each)  # it finds the file


def test_a_change_selects_its_module(tool):
    name, module = tool
    if name == "mutate":
        return
    for path, want in (("wl_xspectator/page/store.py", ["page/store"]), ("tests/test_page_store.py", ["page/store"]),
                       ("wl_xspectator/page/__init__.py", ["page/__init__"]), ("wl_xspectator/__init__.py", []),
                       ("wl_xspectator/rig.py", ["rig"]), ("tests/test_message.py", ["message"]),
                       ("tests/test_mockups.py", [])):
        assert module.select([path], changed_only=True)[0] == want, path
    assert module.test_file("page/store") == "tests/test_page_store.py" and module.test_file("rig") == "tests/test_rig.py"


def test_the_full_check_is_cut_by_time_into_equal_parts(tool):
    """Cut by count, one part of ten took 154 minutes and another 11 (2026-12-26), and the first met its limit."""
    name, gate = tool
    if name == "mutate":
        return
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "--by-time --shard ${{ matrix.part }}/10 " in ci and "part: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]" in ci
    modules = sorted(gate.RETURNS)
    functions = {m: gate.module_functions(m) for m in modules}
    weights = gate.load_weights()
    parts = [gate.shard_plan(modules, k, 10, functions, weights) for k in range(1, 11)]
    cut = [(m, f) for part in parts for m, names in part for f in names]
    assert sorted(cut) == sorted((m, f) for m in modules for f in set(functions[m])), "each function in one part"
    targets = gate.shard_targets(modules, functions)
    weight = dict(zip(targets, gate.target_weights(targets, weights)))
    heavy = [sum(weight[m, f] for m, names in part for f in names) for part in parts]
    assert max(heavy) < 1.5 * sum(heavy) / 10, f"make the weights anew: {heavy}"
    known = sum(f"{m}.{f}" in weights for m, f in targets)
    assert known > 0.7 * len(targets), "most functions have no time of their own: make the weights anew"
