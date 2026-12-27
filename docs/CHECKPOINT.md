# CHECKPOINT — wl-xspectator

Rewritten in place at the end of every session; what moved is in `git log`.

**Named wl-xcamacq until 2026-12-23.** A virtual environment or build folder made before that holds the old name: make
both again (below).

## Where the build is (2026-12-25)
**The build plan is approved and building; each piece reaches `main` when it is reviewed** (the plan:
`docs/superpowers/plans/2026-12-19-wl-xcamacq-no-hardware.md`). Nothing is ordered. The PI's **tentative** camera
(2026-12-23) is the Basler a2A2464-115g5mBAS, four a rig, on the network; what it changes in the design is a draft, `docs/superpowers/specs/2026-12-24-basler-changes.md` (XA-006).

- **Done on `build-1`: the behavior page plan's Task 1, the page message** (`docs/contracts/page-message.md`,
  `wl_xspectator/pagemsg.py`, `include/xspectator/page_message.hpp`, golden files in `tests/golden/page-v2/`).
- **Done on `build-1`: the behavior page plan's Task 2, lines and steps** (`include/xspectator/lines.hpp`,
  `wl_xspectator/linesref.py`, `tests/test_lines.py`; `xspectator_replay --steps` writes the page's messages).
- **Done on `build-1`: the behavior page plan's Task 3, drowsy, restless and the animal's usual**
  (`docs/contracts/states.md`, `include/xspectator/states.hpp`, `wl_xspectator/statesref.py`, `tests/test_states.py`).
- **Done on `build-1`: the behavior page plan's Task 4, the page program** (`wl_xspectator/page/`,
  `page/example.toml`, `docs/contracts/page-server.md`): serves rows and pictures, live and past, fed from a folder.
- **Done on `build-1`: the behavior page plan's Task 5, the page to click through** (`docs/mockups/behavior.html`): run
  `.venv/bin/python tools/make_page_session.py --serve` and open the address it prints. A simulated animal.
- **Done on `build-1`: the whole-build review's fixes to the behavior page.** Each state says what it is judged without
  and against which usual; the page calls nothing calm while a state is not known. "Today" is the first
  minutes really measured. What stays open is XA-015 to XA-017.
- **Done on `build-1`: Task 2**, the skeleton (CMake, the Python package, CI, the skeleton test, the mutation tools
  copied from wl-xgaze) and **the signals message, byte by byte**: `docs/contracts/signals-message.md`, its Python
  reference with `Reader` (`wl_xspectator/message.py`), its C++ (`include/xspectator/message.hpp`), the golden files
  (`tests/golden/message-v2/`, `tools/make_golden.py`), the CRC-32 (`include/xspectator/crc32.hpp`) and the counting
  `operator new` every test program links (`tests/cpp/allocations.*`). The asks to wl-xcon, wl-xsavefile and wl-xgaze
  are in `docs/asks/`; XA-002 is closed by them.
- **Done on `build-1`: Task 4, pose.** One interface, `Pose` (`include/xspectator/pose.hpp`), turns five frames into
  keypoints in full-sensor pixels. `CpuPose` runs the model on ONNX Runtime 1.32.0 (the stand-in; the GPU's is Task
  5); `TruthPose` reads a simulation's truth file (`docs/contracts/truth.md`) and adds the asked noise. A model is a
  folder, `model.json` and `model.onnx` (`docs/contracts/model-folder.md`, read against DeepLabCut 3.0.3's source);
  `tools/export_onnx.py` makes one from a DeepLabCut 3 snapshot (offline; DeepLabCut is LGPL, the PI's yes). The
  judge is numpy (`wl_xspectator/poseref.py`); the golden network is PyTorch's (`tools/make_fixture_net.py`,
  `tests/golden/pose-v1/`). wl-xgameover's ask for model folders: `docs/asks/wl-xgameover.md`.
- **Done on `build-1`: Task 3a, the simulated rig in Python** (preflight F15 split Task 3). The camera and rig files
  (`cameras/example.toml`, `rig/example.toml`, both examples, not choices; `tests/fixtures/cameras/small.toml` at
  192 x 120) read by `wl_xspectator/rig.py`; one frame's record, `XSFR` (`docs/contracts/frame-record.md`,
  `wl_xspectator/frames.py`, golden files in `tests/golden/frame-v1/` by `tools/make_golden_frames.py`);
  `wl_xspectator/simrig.py` (`draw`, `Script`, `Event`, `SimRun`: a puppet's five views, its truth file, its frames, the
  barcode; `SimRun.channels` is left for Task 7's `simsound.draw`); `tools/make_footage.py` (PGMs to `XSFR`).
- **Done on `build-1`: Task 7, signals and sound features, in simulation** (`docs/contracts/signals.md`). A signal
  file (`[sound]` and `[signal.<name>]`, every number a setting, none defaulted; `tests/fixtures/signals/example.toml`
  is a fixture, not the lab's list) read by `load_signals` (C++, toml++) and `signalsref.load`; eight rule kinds with
  holds, change counts and "not measured" with the lowest reason (`include/xspectator/signals.hpp`). The acquisition
  card: `Daq`, `SimDaq`, `FileDaq` (`include/xspectator/daq.hpp`, `daq/example.toml` an example, its data file `XSDQ`);
  `Sound` (`include/xspectator/sound.hpp`) gives the nine features per set, the -5.0 V sentinel not measured. The judge is
  `wl_xspectator/signalsref.py`; `wl_xspectator/simsound.py` draws a run's channels. C++ and Python agree set by set through
  `xspectator_replay` (`tests/cpp/replay.cpp`, `tests/signals_replay.py`). Asks: wl-xtasks' event codes
  (`docs/asks/wl-xtasks.md`, XA-001) and wl-xcon's "not drinking" warning (`docs/asks/wl-xcon.md` §2).
- **Done on `build-1`: Task 5, pose on the GPU and the tool that times it.** `TensorRtPose`
  (`include/xspectator/pose_trt.hpp`, built only with `-DXSPECTATOR_GPU=ON`): the frames go to the GPU and are preprocessed
  there (`src/preprocess.cu`, `preprocess` line by line), and it loads only the engine whose key is this machine's now.
  `xspectator-engine` builds an engine beforehand, never in a session; its file name and record carry the model, GPU,
  TensorRT, driver, CUDA, precision and input (`include/xspectator/engine.hpp`; the model folder contract's "Engines").
  TensorRT 11 has no FP16 flag, so FP16 builds from `model_fp16.onnx`, which the tools now write beside `model.onnx`.
  `make_pose` (`include/xspectator/pose_make.hpp`) turns `truth:`/`cpu:`/`tensorrt:` into a back end; in a CPU build
  `tensorrt:` refuses naming XSPECTATOR_GPU. `xspectator-measure pose|match|about` times and matches the back ends;
  `tools/measure_pose.py` runs the grid (backbones from `tools/make_timing_net.py --list`, each cited to its model
  card) and writes the record. CI's full check gains `gpu-build` (CUDA 13.5.1 and TensorRT 11.5.0.63, pinned).
  **Run on a lab RTX 4080 SUPER, 2026-12-24** (`docs/measurements/linux-nvidia/2026-12-24-pose-summary.md`): all five
  GPU tests pass, and four cameras at 100/s fit only at 640 x 400 with a ResNet-50 in FP16. An HRNet needs its peaks
  found on the GPU (XA-005).
- **Done on `head-tracking-1`: the head tracking plan's Task 1.** The signals message is version 2: five cameras (slot 4 the
  front face camera), "not due" and "blocked", and the head's place and angles.
- **Done on `head-tracking-1`: the head tracking plan's Task 3.** The page message is version 2: five cameras, "blocked"
  and "too rough", and the head's angles. Its pictures and head: Task 10, below.
- **Done on `head-tracking-1`: the head tracking plan's Task 2.** The rig file says how often each camera is due (`every`) and
  whether the stereoscope is in; "not due" keeps signals, lines and states as they were, "blocked" is said as itself.
- **Done on `head-tracking-4`: its Task 4.** One calibration file puts all cameras in one frame (`docs/contracts/calibration.md`,
  `wl_xspectator/calibration.py`, `include/xspectator/calibration.hpp`); `PairPoints` gives the pairs' 3D points from it.
- **Done on `head-tracking-4`: its Task 5.** An animal's head shape, from a scan's marks or from video,
  its zero from four marked places either way (`docs/contracts/head-shape.md`,
  `wl_xspectator/headshape.py`, `include/xspectator/head_shape.hpp`), and a simulated head that moves (`wl_xspectator/simhead.py`).
- **Done on `head-tracking-4`: its Task 6.** The head's place and angles with their errors from one set's points
  (`docs/contracts/head-fit.md`, `include/xspectator/head_fit.hpp`, `wl_xspectator/headref.py`), in simulation.
- **Done on `head-tracking-1`: its Task 7.** Five kinds of signal read the head (facing, still, in place, turning, turned away), and
  "looking away" is judged from them (`docs/contracts/signals.md`, "The head"; `docs/contracts/states.md`), in simulation.
- **Done on `head-tracking-1`: its Task 8.** `tools/calibrate.py` makes and checks the calibration file from pictures of a printed
  board (`docs/calibrating.md`, `board/example.toml`), tried on drawn pictures only. It needs the extra `calibrate` (OpenCV).
- **Done on `head-tracking-1`: its Task 9.** A whole simulated session, boards to heads, against the truth (`tools/measure_head.py`,
  `tests/test_head_session.py`; the record: `docs/measurements/simulation/2026-12-25-head.md`). The stated errors hold there.
- **Built on `page-head`: its Task 10, the head on the behavior page**, as the PI approved the sketch, with rows that zoom and rows that hide.
  The page message's table names the signal that says whether the head is still.
- **Done on `head-tracking-1`: the whole-build review's fixes to head tracking.** The head is sent with its total error and, beside it, the noise
  in it, which leaves the shape's own errors out (the PI, 2026-12-25). A third, the fit's error, is for comparing heads on other points; the calibration and the shape state their fixed errors. "Still" needs the head in every set. A side camera without a picture says nothing of a
  turned head. A print of the wrong size is refused as far as the marks can tell it (`docs/calibrating.md`).
- **Done on `beats-and-breaths`: the beats and breaths plan's Task 1.** The card's PULSE and BREATH, a sensor's file (`sensors/`,
  `include/xspectator/sensor.hpp`) and the test for the time code (`docs/contracts/beats-and-breaths.md`). Card data files are version 2.
- **Done on `beats-and-breaths`: its Task 2.** A simulated clip and probe (`wl_xspectator/simbody.py`) and the Python reference that finds beats
  and breaths (`wl_xspectator/bodyref.py`), judged over twenty simulated sessions (`tests/test_body.py`). A beat is told about 150 ms after its foot (Task 2b).
- **Done on `beats-and-breaths`: its Task 3.** The same live in C++ (`Body`, `include/xspectator/body.hpp`), held to the reference on every
  simulated session of `tests/test_body.py`.
- **Done on `beats-and-breaths`: its Task 4.** The message of each event and each "not measured", and the session's file `body.bin`
  (`docs/contracts/body-message.md`, `include/xspectator/body_message.hpp`, `wl_xspectator/bodymsg.py`).
- **Done on `beats-and-breaths`: its Task 5.** How well they are found in simulation, held against the limits (`tools/measure_body.py --found`;
  the record: `docs/measurements/simulation/2026-12-26-beats-and-breaths.md`). `body.bin` keeps the finder's settings.
- **Done on `beats-and-breaths`: its Task 6.** A block of the card that comes late moves no beat or breath: they are placed by the card's own
  count (`include/xspectator/sample_clock.hpp`; the contract's "The card's clock"). Sound is still placed by arrival (XA-040).
- **Done on `beats-and-breaths`: its Task 7.** After a short break what was usual is kept: beats are told again from the fourth in line, breaths from
  the second, each with its next one foretold (`keep_s`, `after_break`). Drops of juice at an even pace can still pass for breaths where nobody tells of them (the next entry but one).
- **Built on `page-body`: Tasks 1 and 2 of heart rate and breathing on the behavior page** (`docs/superpowers/plans/2026-12-27-page-heart-and-breath.md`): each step of the
  page message carries both rates (`body`; `include/xspectator/rates.hpp`, `wl_xspectator/ratesref.py`). The page shows them
  at the top and as two rows, made up (`make_page_session.py --serve`; `--no-sensors` for a rig without).
  Reviewed, and its findings fixed: a rate rests only on what came since the last break (`docs/measurements/simulation/2026-12-27-rates.md`). Next: merge.
- **Built on `body-link`: Task 1 of the way to wl-xcon and back** (`docs/superpowers/plans/2026-12-27-body-link.md`): how beats and breaths travel, two new reasons, and
  wl-xcon's message of a reward (`docs/contracts/reward-message.md`). Nothing sends them yet.
- **Built on `body-link`: its Task 2.** No breath is told while juice may be on the probe (`include/xspectator/rewards.hpp`, `Body::reward`; what it is worth in simulation:
  `docs/measurements/simulation/2026-12-27-juice.md`). The review's findings are fixed (`Rewards::message` hands on every change). Next: merge; then wl-xcon builds the sender.
- **Approved as a design: the sensor suite** (heartbeat, breath, force, heat camera, radar trial, day notes; `docs/superpowers/specs/2026-12-25-sensor-suite-design.md`), with its bench
  tests (`2026-12-25-sensor-bench-tests.md` beside it). The parts are on the lab's order list, for the PI to order. Nothing goes on an animal before the PI approves its §5 as built.
- The design: `docs/superpowers/specs/2026-12-16-wl-xcamacq-design.md`. The PI's decisions: `docs/decisions.md`.

**To build and test** (a development Mac has no NVIDIA GPU; the GPU option stays OFF):

    python3 -m venv .venv && .venv/bin/pip install -e ".[dev,calibrate]"
    PATH="$PWD/.venv/bin:$PATH" cmake -S . -B build -G Ninja && cmake --build build
    ctest --test-dir build -LE gpu --output-on-failure --no-tests=error && .venv/bin/pytest -q

On an NVIDIA machine, `-DXSPECTATOR_GPU=ON` (CUDA's toolkit and TensorRT's development packages; `TensorRT_ROOT` when
TensorRT is not where its Ubuntu packages put it), then `ctest --test-dir build -L gpu`.

## What is next
- **The behavior page:** Tasks 1 to 5 of its plan are built, reviewed and approved by the PI as clicked through (XA-011). Task 6
  waits for the camera program and for the pictures' sign-in at wl.works (the plan's Task 6 says how it is to work).
- **Head tracking** (XA-013) is approved, its design and its plan, `docs/superpowers/plans/2026-12-24-head-tracking.md`: Tasks 1
  to 10 are built, reviewed and on `main` (2026-12-26), in simulation. Calibration and shape files, engines and batch-4 exports made before 2026-12-25 must be made again.
- **Heartbeats and breaths:** `docs/superpowers/plans/2026-12-25-beats-and-breaths.md`, Tasks 1 to 7 built, in simulation. Next: the whole-build review; then XA-036 to XA-042.
- **The steel juice spout with the breath probe** (XA-029, WELFARE): a drawing for wl-xreward's check, then the PI.
0. **The camera back end is approved (2026-12-24)** and lives in the private repository `wl-xpylon`. The order: wl-xgaze's
   XY-095, then Task 1 (`xcore`), then the way in, then the pylon part (XA-007).
1. Task 1 (`xcore`) is built and reviewed; wl-xgaze's session merges it there. **Task 3b** waits for Task 1: the C++ half of Task 3
   (`load_rig`, `pack_frame`/`unpack_frame` on `xcore::pack`, `FootageCamera`, `LinedCamera`, `Gather`, their tests,
   the `FetchContent` and Python pins of wl-xgaze, `requires: wl-xgaze`). It reads the same camera and rig files, golden
   frames and barcode rule (`docs/contracts/frame-record.md`) that 3a fixed.
2. The full check (`ci.yml`, started by hand) can only be started once the workflow is on `main`: start it right after the merge.
3. Pose time again on rig 1's RTX 5070 Ti, before the cameras are ordered (XA-004).
4. `sentinel_tolerance_v` (0.05 V) and `sentinel_hold_ms` (20 ms) in the signal fixture are ASSUMED; the sync box's
   numbers set them when it is built (the design's §3.4).

## Open with the PI
- XA-006, the design's changes for the Basler cameras: the lamps' two modes (WELFARE, as a design) and the body
  cameras' two settings were decided on 2026-12-24; the rest is unreviewed.
- The asks in `docs/asks/` wait on their repositories' owners.
