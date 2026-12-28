"""Pose on the GPU, the CPU build's side (the plan's Task 5): a GPU back end refuses by name in a build without it,
the input comes from model.json only, and `tools/measure_pose.py` writes a record that says what ran.

The programs are the build's: `build/` beside the repository, or `XSPECTATOR_BUILD`. The chain and CI build them first;
a missing one fails the test, never skips it. The GPU's own tests carry the ctest label `gpu`
(tests/cpp/pose_trt_test.cpp) and wait for the lab's NVIDIA machine.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import make_timing_net
import measure_pose

ROOT = Path(__file__).resolve().parent.parent
BUILD = Path(os.environ.get("XSPECTATOR_BUILD", ROOT / "build"))
GOLDEN = ROOT / "tests" / "golden" / "pose-v1"


def tool(name: str, *args: str) -> subprocess.CompletedProcess:
    program = BUILD / name
    assert program.exists(), f"{program} is not built: build first (cmake --build build)"
    return subprocess.run([str(program), *args], capture_output=True, text=True)


def gpu_build() -> bool:
    done = tool("xspectator-measure", "about")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["built_with_gpu"]


def measure(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "tools" / "measure_pose.py"), "--build", str(BUILD), *args],
                          capture_output=True, text=True)


def test_a_gpu_back_end_in_a_cpu_build_refuses_by_name(tmp_path):
    """Review Focus 5: a CPU build never runs, or reports, a GPU back end. Each way in says XSPECTATOR_GPU and exits 1.
    `xspectator-track --pose tensorrt:...` joins this test with the plan's Task 8 (preflight F13)."""
    if gpu_build():
        pytest.skip("a GPU build: TensorRT is here (its own tests carry the label gpu)")
    asks = [
        ("xspectator-measure", "pose", "--engine", "tensorrt", "--model", str(GOLDEN), "--precision", "fp16", "--size",
         "192x120", "--sets", "10", "--warmup", "0"),
        ("xspectator-measure", "match", "--engine", "tensorrt", "--model", str(GOLDEN), "--golden", str(GOLDEN),
         "--precision", "fp32"),
        ("xspectator-measure", "match", "--engine", "tensorrt", "--model", str(GOLDEN), "--golden", str(tmp_path),
         "--precision", "fp32"),
        ("xspectator-engine", "--model", str(GOLDEN), "--precision", "fp16"),
    ]
    for name, *args in asks:
        done = tool(name, *args)
        assert done.returncode == 1, (name, args, done.stdout, done.stderr)
        assert "XSPECTATOR_GPU" in done.stderr, (name, args, done.stderr)
        assert done.stdout == "", (name, args, done.stdout)  # nothing that reads as a result
    done = measure("--machine", "a-cpu-build", "--model", str(GOLDEN), "--size", "192x120", "--sets", "5",
                   "--warmup", "0", "--out", str(tmp_path))
    assert done.returncode == 1 and "XSPECTATOR_GPU" in done.stderr, done.stderr
    assert list(tmp_path.iterdir()) == []  # no record written


def test_the_cpu_stand_in_still_runs_beside_the_refusal():
    """The refusal is of the GPU back end only: the same program times the CPU stand-in."""
    done = tool("xspectator-measure", "pose", "--engine", "cpu", "--model", str(GOLDEN), "--size", "192x120", "--sets",
                "3", "--warmup", "0")
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert (out["engine"], out["precision"], out["failed"], out["key"]) == ("cpu", "fp32", 0, None)
    assert out["model"] == "fixture@1" and out["input"] == [96, 64] and out["frame"] == [192, 120]
    done = tool("xspectator-measure", "pose", "--engine", "cpu", "--model", str(GOLDEN), "--size", "192x120", "--sets",
                "3", "--warmup", "0", "--precision", "fp16")
    assert done.returncode == 1 and "[precision]" in done.stderr, done.stderr


def test_an_input_other_than_the_models_is_refused_by_name(tmp_path):
    """Preflight F14: the input comes from model.json only; `--input` must equal it, or the run refuses naming it,
    before anything is built. A copy of the model folder, since a GPU build would write its engine there."""
    for name in ("model.json", "model.onnx", "model_fp16.onnx"):
        (tmp_path / name).write_bytes((GOLDEN / name).read_bytes())
    for other in ("97x64", "96x65", "1920x1200"):
        done = tool("xspectator-engine", "--model", str(tmp_path), "--precision", "fp32", "--input", other)
        assert done.returncode == 1, done.stderr
        assert "[input]" in done.stderr and "model.json" in done.stderr, done.stderr
    assert not (tmp_path / "engines").exists()
    done = tool("xspectator-engine", "--model", str(tmp_path), "--precision", "fp32", "--input", "96x64")
    assert "[input]" not in done.stderr, done.stderr  # the model's own: past the check
    done = tool("xspectator-engine", "--model", str(tmp_path), "--precision", "fp8")
    assert done.returncode == 1 and "[precision]" in done.stderr, done.stderr


def test_the_pose_record_says_what_ran(tmp_path):
    """The record of `--stand-in cpu` on the fixture, 200 sets of the example camera's 1920 x 1200 (preflight F10:
    literal here): every field the plan lists, `GPU: none`, and the stand-in's line."""
    done = measure("--machine", "test-stand-in", "--stand-in", "cpu", "--model", str(GOLDEN), "--size", "1920x1200",
                   "--sets", "200", "--warmup", "5", "--out", str(tmp_path))
    assert done.returncode == 0, done.stderr
    [md] = list((tmp_path / "test-stand-in").glob("*-pose.md"))
    [js] = list((tmp_path / "test-stand-in").glob("*-pose.json"))
    assert md.stem == js.stem and re.fullmatch(r"\d{4}-\d\d-\d\d-pose", md.stem)
    text = md.read_text()
    record = json.loads(js.read_text())

    assert measure_pose.STAND_IN_LINE == "CPU stand-in: not a GPU number"
    assert measure_pose.STAND_IN_LINE in text and record["stand_in"] == measure_pose.STAND_IN_LINE
    for line in ("- Machine: test-stand-in", "- GPU: none", "- Driver: none", "- CUDA: none", "- TensorRT: none",
                 "- Clocks (nvidia-smi, MHz) before: none"):
        assert line in text, line
    assert (record["machine"], record["gpu"], record["driver"], record["cuda"], record["tensorrt"],
            record["clocks_mhz"]) == ("test-stand-in", "none", "none", "none", "none", "none")
    for which in ("before", "after"):
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", record[which]["at"])
        assert len(record[which]["load"]) == 3 and f"- {which.capitalize()}: {record[which]['at']}, load" in text
    [row] = record["rows"]
    assert (row["model"], row["backbone"], row["input"], row["precision"], row["sets"], row["batch"]) == (
        "fixture@1", "fixture", [96, 64], "fp32", 200, 5)
    assert record["frame"] == [1920, 1200]
    times = [row[k] for k in ("median_ms", "p99_ms", "p999_ms", "max_ms")]
    assert all(t > 0 for t in times) and times == sorted(times)
    assert isinstance(row["allocations_after_start"], int) and row["failed"] == 0
    assert row["keypoints_not_measured"] == 0 and "| Not measured |" in text
    table = [line for line in text.splitlines() if line.startswith("| fixture@1 |")]
    assert len(table) == 1
    cells = [c.strip() for c in table[0].strip("|").split("|")]
    assert cells[:4] == ["fixture@1", "fixture", "96 x 64", "fp32"]
    assert cells[4:8] == [f"{t:.3f}" for t in times]  # as printed: half a unit in the last place is a median's due
    assert int(cells[8]) == row["allocations_after_start"]
    for heading in ("Median ms", "99% ms", "99.9% ms", "Max ms", "Allocations after start"):
        assert heading in text, heading
    assert "TARGET" in text and "indicative only" in text


def test_a_record_names_its_machine_by_a_label_only(tmp_path):
    for bad in ("Lab PC", "../up", "a/b", "", "x" * 41):
        done = measure("--machine", bad, "--stand-in", "cpu", "--model", str(GOLDEN), "--size", "192x120",
                       "--sets", "1", "--warmup", "0", "--out", str(tmp_path))
        assert done.returncode == 1 and "label" in done.stderr, (bad, done.stderr)
    assert list(tmp_path.iterdir()) == []


def test_the_grid_is_each_backbone_at_three_sizes_and_both_precisions():
    """The plan's Call 17: the camera's size, half and a third; FP16 and FP32 on the GPU, FP32 on the stand-in."""
    backbones = list(make_timing_net.BACKBONES)
    rows = measure_pose.grid((1920, 1200), False, backbones)
    assert len(rows) == len(backbones) * 3 * 2
    assert {tuple(r["input"]) for r in rows} == {(1920, 1200), (960, 600), (640, 400)}
    assert {r["precision"] for r in rows} == {"fp16", "fp32"}
    assert {r["backbone"] for r in rows} == set(backbones)
    stand_in = measure_pose.grid((1920, 1200), True, backbones)
    assert len(stand_in) == len(backbones) * 3 and {r["precision"] for r in stand_in} == {"fp32"}
    assert (measure_pose.GRID_SETS, measure_pose.GRID_WARMUP) == (10_000, 500)


def test_part_of_the_grid_is_asked_by_backbone(tmp_path, monkeypatch):
    """`--backbone` times that backbone's rows only and names the record after it, so one part never overwrites
    another; one the grid does not have, or one beside `--model`, is refused and writes nothing."""
    args = ["--machine", "test-part", "--stand-in", "cpu", "--size", "192x120", "--sets", "1", "--out", str(tmp_path)]
    for more, said in ((["--backbone", "resnet_5"], "resnet_5"),
                       (["--backbone", "resnet_50", "--model", str(GOLDEN)], "--model")):
        done = measure(*args, *more)
        assert done.returncode == 1 and said in done.stderr, done.stderr
    assert list(tmp_path.iterdir()) == []

    def folder(backbone, width, height, to):
        to.mkdir()
        for name in ("model.json", "model.onnx"):
            (to / name).write_bytes((GOLDEN / name).read_bytes())
        (to / "timing_net.json").write_text(json.dumps({"built_by": backbone}))

    monkeypatch.setattr(make_timing_net, "build", folder)
    assert measure_pose.main([*args, "--build", str(BUILD), "--backbone", "resnet_101"]) == 0
    [js] = tmp_path.glob("test-part/*.json")
    assert js.stem.endswith("-pose-resnet-101")
    assert [r["built_by"] for r in json.loads(js.read_text())["rows"]] == ["resnet_101"] * 3


def test_nvidia_smis_cuda_version_is_read_in_both_of_its_forms(monkeypatch):
    """Driver 615's header says "CUDA UMD Version" where earlier ones said "CUDA Version" (seen 2026-12-23)."""
    for head in ("| CUDA Version: 13.4     |", "| CUDA UMD Version: 13.4     |"):
        monkeypatch.setattr(measure_pose.subprocess, "run", lambda cmd, head=head, **_: subprocess.CompletedProcess(
            cmd, 0, "G, 1.0, 1, 2, 3, 4, P8, 4, 4, 16\n" if len(cmd) > 1 else head))
        found = measure_pose.nvidia_smi(0)
        assert found["driver_cuda"] == "13.4" and found["pstate"] == "P8"
        assert found["pcie"]["pcie.link.width.current"] == "4" and found["pcie"]["pcie.link.width.max"] == "16"


def test_each_backbone_is_listed_with_where_it_is_named():
    """`--list` needs nothing installed, and every backbone says which starting model's card or files name it."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "make_timing_net.py"), "--list"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    for name, backbone in make_timing_net.BACKBONES.items():
        assert re.search(rf"^{name}$", done.stdout, re.M), name
        assert backbone["named_by"] and all("read 2026-12-19" in s for s in backbone["named_by"]), name
    assert set(make_timing_net.BACKBONES) == {"resnet_50", "resnet_101", "hrnet_w32", "hrnet_w48"}
    assert make_timing_net.network_input("hrnet_w32", 1920, 1200) == (1920, 1216)  # padded to 32, as DeepLabCut
    assert make_timing_net.network_input("resnet_50", 1920, 1200) == (1920, 1200)


def test_a_settled_timing_net_stays_inside_float16():
    """An untrained batch normalization passes its input's size on; settled, every layer's output is near 1."""
    torch = pytest.importorskip("torch")
    layers = [m for _ in range(12) for m in (torch.nn.Conv2d(3, 3, 1), torch.nn.BatchNorm2d(3))]
    for m in layers[::2]:
        torch.nn.init.constant_(m.weight, 2.0)  # each multiplies by about 6
    net = torch.nn.Sequential(*layers).eval()
    x = torch.randn(1, 3, 8, 8)
    with torch.no_grad():
        assert net(x).abs().max() > 65504
        assert make_timing_net.settled(net)(x).abs().max() < 100
    assert not any(m.training for m in net.modules())


def test_a_timing_net_without_pytorch_says_so(tmp_path):
    try:
        import torch  # noqa: F401
        pytest.skip("PyTorch is here: the network is built, not refused")
    except ImportError:
        pass
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "make_timing_net.py"), "--backbone", "resnet_50",
                           "--input", "96x64", "--to", str(tmp_path / "net")], capture_output=True, text=True)
    assert done.returncode == 2 and "PyTorch" in done.stderr, done.stderr
    assert not (tmp_path / "net").exists()
