# Dependencies

One line per dependency: what it is for, its license, and where and when the license was read. A new one needs a
one-line reason where it is declared, a `third_party` entry in `wl.yaml`, and a line here, in the same commit. A
license not read from the project's own files is marked UNVERIFIED. Copyleft or closed licenses also need the PI's
yes.

## In the programs themselves

- **nlohmann/json** (`3.12.0`, pinned by SHA-256) — reads and writes the signals message's table
  (`docs/contracts/signals-message.md`), in its canonical form. Declared under the name and hash wl-xeyes declares it
  with (its `CMakeLists.txt`, read 2026-12-19), so that `xcore`'s declaration, when it comes, is the same one. Headers
  only, used by `src/message.cpp`, and its own build is not run. License: MIT, the text in its `LICENSE.MIT`, read from
  the release archive 2026-12-19. Two of its headers hold others' code under the same license, by their own notices:
  `detail/conversions/to_chars.hpp` and `detail/output/serializer.hpp`. Their notices go with any copy of our programs
  we give away, as its own does.

- **toml++** (`3.5.1`, pinned by SHA-256) — reads the signal file and the acquisition card's file
  (`docs/contracts/signals.md`) in C++. Declared under the name and hash wl-xeyes declares it with (its
  `CMakeLists.txt`, read 2026-12-19; the archive's SHA-256 matched the download that day), so that `xcore`'s
  declaration, when it comes, is the same one. Headers only, used by `src/signals_file.cpp` and `src/daq_file.cpp`;
  its own build is not run. License: MIT, the text in its `LICENSE` ("Copyright (c) Mark Gillard"), read from the
  release archive 2026-12-19.

- **ONNX Runtime** (`1.32.0`, its own C and C++ release, pinned by SHA-256 for Linux x86_64, Linux aarch64 and macOS
  arm64) — runs pose on the CPU (`src/pose_cpu.cpp`), the stand-in for tests, tools and a session without a GPU; never
  the rig's live path. The archives are fetched from its GitHub release, whose stated SHA-256 for each matched the
  downloads on 2026-12-19; the library is linked as it ships, nothing of it is built here. License: MIT, the text in
  the archive's `LICENSE` ("Copyright (c) Microsoft Corporation"), read 2026-12-19. Its `ThirdPartyNotices.txt` lists
  what it bundles, all under permissive licenses except **Eigen, under MPL-2.0** (a file-level copyleft: Eigen's own
  files stay open, nothing else is touched) and Mbed TLS, taken under Apache-2.0 of its two. The notices go with any
  copy of our programs we give away, as its own do. The PI's yes: 2026-12-24.

## The GPU build only (`-DXSPECTATOR_GPU=ON`; never in the CPU build)

NVIDIA's libraries, allowed by the PI on 2026-12-19 ("Allow both", `docs/decisions.md`). Each from NVIDIA's package
repository for Ubuntu 24.04 (`developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/`), at the versions
CI's `gpu-build` job pins: the newest there on 2026-12-19, by the repository's package index read that day.

- **CUDA** (`13.5.1`: the compiler `cuda-nvcc-13-5` 13.5.79, the runtime `cuda-cudart-dev-13-5` 13.5.76) — compiles
  `src/preprocess.cu`, the frames' preprocessing on the GPU, and its runtime moves the frames and runs the kernel. The
  runtime is linked statically (`CUDA::cudart_static`); the driver's NVML library is opened at run time for the
  driver's version (`src/engine.cpp`), never linked. License: **NVIDIA's CUDA Toolkit End User License Agreement**, a
  closed license, "Last updated: January 26, 2026", read from the `copyright` file of `cuda-cudart-13-5` and
  `cuda-nvcc-13-5` in NVIDIA's `nvidia/cuda:13.5.1-devel-ubuntu24.04` image, 2026-12-19. Whether a program with the
  runtime linked in may be given away is the agreement's list of redistributable files: not read yet (UNVERIFIED);
  nothing of the GPU build is given away until it is.
- **TensorRT** (`11.5.0.63` for CUDA 13.5: `libnvinfer11`, `libnvonnxparsers11` and their `-dev` and headers
  packages) — builds an engine from the model's ONNX file (`xspectator-engine`) and runs pose on the GPU
  (`TensorRtPose`). Linked dynamically, as installed. License: the `copyright` file of each of those packages says
  `SPDX-License-Identifier: Apache-2.0` ("Copyright (c) 1993-2025 NVIDIA CORPORATION & AFFILIATES"), read from the
  installed 11.5.0.63 packages 2026-12-19. The PI's yes covers it as a closed library either way.

## Offline tools (a lab machine's; never in CI, never in a session)

- **PyTorch** (`>=2.9`; 2.16.0 here) — runs the fixture network for the golden outputs (`tools/make_fixture_net.py`),
  exports a trained model's network to ONNX (`tools/export_onnx.py`), and builds the untrained networks pose is timed
  on (`tools/make_timing_net.py`), each also in float16 for an FP16 engine. License: the wheel's `License-Expression`,
  `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND
  Zlib`, and its own `LICENSE` (BSD-style, "From PyTorch: ..."), read from the 2.16.0 wheel 2026-12-19.
- **onnx** (`>=1.17`; 1.24.0 here) — checks and writes the ONNX files of both tools. License: Apache-2.0, the
  `License-Expression` of the 1.24.0 wheel, read 2026-12-19.
- **DeepLabCut** (`==3.0.3`) — `tools/export_onnx.py` builds a trained model from its snapshot and runs DeepLabCut's own
  inference for `dlc_keypoints.json`. Pinned to the version whose source `docs/contracts/model-folder.md` was read
  against. License: **LGPL-3.0-or-later**, from the wheel's own `LICENSE` (the GNU LGPL version 3 text), its
  `NOTICE.yml` ("Licensed under GNU Lesser General Public License v3.0") and the `License` field of its `METADATA`,
  read from `deeplabcut-3.0.3-py3-none-any.whl` 2026-12-19. A copyleft license: the PI allowed DeepLabCut in the
  offline export tool on 2026-12-19 ("Allow both", `docs/decisions.md`), once its license was read and recorded, which
  this line does. Only that tool imports it; no program of ours links or ships it.
- **torchvision** (`>=0.24`; 0.29.2 here) — `tools/make_timing_net.py` builds an untrained ResNet with it when
  DeepLabCut is not installed (DeepLabCut installs it too). License: BSD 3-Clause, the wheel's `LICENSE` and the
  `License` field of its `METADATA` ("BSD"), read from the 0.29.2 wheel 2026-12-19.
- **DeepLabCut's starting models, for timing only.** `tools/make_timing_net.py --list` names the backbones the
  candidate starting models use, from each model's card or files on Hugging Face (read 2026-12-19); it downloads no
  weights, and the networks it builds are untrained. Not a dependency, but a license to settle before a starting model
  is chosen: SuperAnimal-Quadruped's model card gives "Modified MIT" for academic, non-commercial use only (read
  2026-12-19); the macaque model's card gives no license (UNVERIFIED).
- **OpenCV** (`opencv-python-headless`, installed with DeepLabCut as its dependency) — `tools/export_onnx.py` reads
  each frame with it to refuse a frame that is not gray. License: below.

- **ngspice** (`>=47`; 47 here) — simulates the behavior lamp's current limits (`tools/simulate_lamp.py`); `tests/test_lamp_limits.py`
  runs a few of those faults and skips them where it is missing, as in CI. A program of its own that the tool calls: nothing of it is
  linked, copied here or given away. License: Modified BSD for its own code, by its `COPYING` (Homebrew's install of 47, read 2026-12-27),
  which lists parts under others: LGPLv2 (`src/maths/KLU`, `src/frontend/numparam`, `src/tclspice.c`), MPLv2.0 (`src/osdi`), GPLv2 or newer
  (`src/xspice/icm/table`). **Copyleft parts: the PI's yes for this repository is not on record yet** (wl-xmultitap's record says the PI
  approved it there on 2026-12-19, as a tool its tests run).

- **KiCad** (`>=10`; 10.0.5 here) — opens the behavior lamp's board (`hardware/lamp-driver/`); its `kicad-cli` checks the schematic and the
  board in `tests/test_lamp_schematic.py` and `tests/test_lamp_layout.py`, which skip those tests where it is missing, as in CI. The board is
  written by `layout.py` under KiCad's own Python. A program of its own: nothing of it is linked or given away. The board's symbols are our
  own; the board file holds copies of KiCad's footprints and names its 3D models without copying them.
  License: **GPL version 3 or later** for the program (`kicad.org/about/licenses`, read 2026-12-27; the installed app carries no license file
  of its own that was found). Its libraries are CC-BY-SA 4.0 with an exception: the share-alike article is waived for designs that use them
  and for files generated from them (`kicad.org/libraries/license`, read 2026-12-28), so our board file may stay under our own license.
  **Copyleft: it needs the PI's yes for this repository, which is not on record.**

## The calibration tool (`tools/calibrate.py`; its own extra, `calibrate`; offline, its tests in CI)

- **OpenCV** (`opencv-python-headless==5.1.0.95`) — `wl_xspectator/calibrate.py` finds the printed board's corners with it,
  reads the pictures and gets its starting values. Pinned: its board functions changed between versions, by its own
  documentation. License: Apache 2.0 by the `License` field of the wheel's `METADATA` and its `LICENSE-3RD-PARTY.txt`, and MIT for
  the packaging by its `LICENSE.txt`. Read 2026-12-24 from the macOS arm64 and the Linux x86_64 wheels.
  **Its wheels bundle a copyleft library, FFmpeg, under LGPL-2.1**: `LICENSE-3RD-PARTY.txt` holds the text, and the libraries
  themselves say "LGPL version 2.1 or later"; they are not built with FFmpeg's GPL parts (their configuration has no
  `--enable-gpl`). They are separate shared libraries, loaded with OpenCV; we use none of its video functions. The Linux wheel
  also carries `libquadmath` and `libgfortran`, GCC's, which `LICENSE-3RD-PARTY.txt` does not name (their licenses: UNVERIFIED), and,
  linked in, **Intel's IPP ICV, closed**, under the Intel Simplified Software License in that file. The PI's yes to OpenCV for this
  tool: 2026-12-24 (`docs/decisions.md`). The PI's yes to what it bundles: 2026-12-25. We give no
  copy of the wheel away.

## The page program (`python -m wl_xspectator.page`; its own extra, `page`)

- **Pillow** (`>=12`; 13.0.0 here) — makes the page's small pictures JPEG (`wl_xspectator/page/store.py`), and does
  nothing else. Also in `dev`, so that the tests run. License: **MIT-CMU**, the `License-Expression` of the 13.0.0
  wheel's `METADATA` and the text in its `licenses/LICENSE`, read 2026-12-24 from the installed macOS arm64 wheel. That
  file also holds the licenses of the libraries the wheel bundles (libjpeg-turbo, zlib, libtiff, FreeType and others);
  FreeType is offered under its own license or GPLv2. The wheel's SBOM (`sboms/pillow-13.0.0.cdx.json`) also names two
  optional copyleft libraries: libimagequant (GPL-3.0-or-later), which this wheel does not have
  (`PIL.features.check("libimagequant")` is False and no `liq_` symbol is in it), and FriBiDi (LGPL-2.1-or-later),
  which it does not bundle and only loads from the system, if there, to lay out text, which we never do. The Linux
  wheel the rig would install has not been looked at (UNVERIFIED).

## To build and test (nothing here ships)

- **A C++20 compiler** — the language of everything that runs (the design's §11). CI uses Ubuntu 24.04's g++, and
  its clang++ as well in the full check. Built here with Apple clang 21 on a development Mac.
- **CMake** (`>=3.28`) — the C++ build, as in wl-xeyes; 3.28 is Ubuntu 24.04's. License: `Apache-2.0 AND
  BSD-3-Clause`, the `License-Expression` of the cmake 4.5.1 wheel, read 2026-12-19.
- **Ninja** — runs the build; optional, any CMake generator works. License: Apache-2.0, the `License-Expression` of
  the ninja 1.13.2 wheel, read 2026-12-19.
- **GoogleTest** (`1.18.0`, pinned by SHA-256, as in wl-xeyes) — the C++ tests. License: the three-clause BSD text in
  its `LICENSE`, read from the release archive 2026-12-19.
- **Python** (`>=3.11`) — the reference readers, tests and tools; never in a session's live path. The floor wl-xeyes
  has. License: Python Software Foundation License Version 2, as wl-xeyes' record says (UNVERIFIED here).
- **setuptools** (`>=77`) — builds the Python package; 77 for the `license` expression. License: MIT, the
  `License-Expression` of the 84.2.1 wheel, read 2026-12-19.
- **pytest** (`>=8`) — the Python tests. License: MIT, the `License-Expression` of the 9.2.0 wheel, read 2026-12-19.
- **numpy** (`>=2`) — the tests' random buffers now; the simulated rig and the reference judges from the plan's Task 3
  on. License: `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`, the `License-Expression` of the 2.5.5 wheel, read
  2026-12-19.
- **coverage** (`>=7.10`) — tells the mutation tool (`tools/mutate.py`, wl-xeyes') which tests reach each function;
  7.10 is the first whose `patch` setting measures the Python programs a test starts. License: Apache-2.0, the
  `License` field of the 7.18.0 wheel, read 2026-12-19.
- **Playwright** (`>=1.66`; 1.66.1 here) — opens the behavior page's mock-up in a browser (`tests/test_mockups.py`).
  Tests only. License: Apache-2.0, the `License-Expression` and `LICENSE` of the 1.66.1 wheel, read 2026-12-24. The
  wheel carries Node.js (MIT, its `driver/LICENSE`, which also lists what Node.js bundles) and Playwright's own
  JavaScript (Apache-2.0, with the notices of what is bundled beside each file: read for copyleft licenses that day,
  none found). It installs **greenlet** (3.5.6: `MIT AND PSF-2.0`, its wheel's `License-Expression`, read 2026-12-24).
  The browser is an installed Chrome, or else the Chromium that `python -m playwright install chromium` downloads; it
  is run, never given away with anything of ours. Its license: UNVERIFIED.
- **wl-manifest** (a pinned commit) — checks `wl.yaml` in CI. A lab package.

## Fonts of the behavior page's mock-up (`docs/mockups/fonts/`, copied from wl-xgaze)

- **IBM Plex** (Sans, Sans Condensed, Mono) and **Newsreader** — the lab console's type, as files, so that the page asks
  nothing of the internet. License: the SIL Open Font License 1.1 for both, the texts beside the files
  (`OFL-IBM-Plex.txt`, `OFL-Newsreader.txt`), read 2026-12-24. It stays with the fonts and does not reach the page. The PI's
  yes: 2026-12-24.

## Expected by the plan, not used yet

Each is added by the task that first needs it (the plan's Tech Stack): libzmq with cppzmq through `xcore`; NVENC's
headers (the recorder's task, the GPU build only; NVIDIA's closed license, the PI's yes of 2026-12-19).

## Could not be verified

- That the workflow runs on GitHub: it has not been pushed. The same steps were run by hand on a development Mac, and
  in Ubuntu 24.04 with g++ 13 in a container (the plan's Task 4).
- `tools/export_onnx.py` against a trained DeepLabCut model: none exists yet. It ran once end to end on an untrained
  ResNet-50 that DeepLabCut 3.0.3 built from its own default config (2026-12-19, three 192 x 120 frames): our
  preprocessing and keypoints on the exported file came within 0.014 px and 0.001 in likelihood of DeepLabCut's own.
  An untrained network's heatmaps are nearly flat, so this checks the plumbing, not a trained model's peaks.
- GoogleTest's and CMake's behavior on any Linux but Ubuntu 24.04.
- The GPU build on rig 1's card. It ran, tests and timing, on an RTX 4080 SUPER with Fedora 44 and g++ 16.2.1, from the
  same pinned CUDA 13.5 and TensorRT 11.5.0.63 packages (2026-12-24).
