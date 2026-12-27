# wl-xspectator's C++ program. Ubuntu 24.04 ships CMake 3.28, the floor wl-xeyes has.
cmake_minimum_required(VERSION 3.28)
project(wl_xspectator VERSION 0.0.1 LANGUAGES CXX)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "Build type" FORCE)
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)  # none here; from 3.28 on it is on, and clang then needs a tool Ubuntu has apart
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(XSPECTATOR_SANITIZE "Build with the address and undefined-behavior sanitizers" OFF)
option(XSPECTATOR_SANITIZE_THREADS "Build with the thread sanitizer" OFF)
if(XSPECTATOR_SANITIZE)
  add_compile_options(-fsanitize=address,undefined -fno-sanitize-recover=all)
  add_link_options(-fsanitize=address,undefined)
endif()
if(XSPECTATOR_SANITIZE_THREADS)
  add_compile_options(-fsanitize=thread)
  add_link_options(-fsanitize=thread)
endif()

# CUDA, TensorRT and NVENC: optional to build, never assumed, OFF in CI's push job and every CPU test. GPU tests carry
# the ctest label `gpu` and run only on a machine with an NVIDIA GPU. A GPU back end asked for in a build without it
# refuses by name (include/xspectator/engine.hpp, kNoGpu).
option(XSPECTATOR_GPU "CUDA, TensorRT and NVENC" OFF)
if(XSPECTATOR_GPU)
  # The GPUs it is built for: the lab workstation's RTX 40-series card that times pose first (sm_89; the PI,
  # 2026-12-19) and rig 1's RTX 5070 Ti (sm_120; design §3.5). Set CMAKE_CUDA_ARCHITECTURES for another.
  if(NOT DEFINED CMAKE_CUDA_ARCHITECTURES)
    set(CMAKE_CUDA_ARCHITECTURES 89 120)
  endif()
  include(CheckLanguage)
  check_language(CUDA)
  if(NOT CMAKE_CUDA_COMPILER)
    message(FATAL_ERROR "XSPECTATOR_GPU: no CUDA compiler (nvcc) found. Install NVIDIA's CUDA toolkit, or set "
                        "CMAKE_CUDA_COMPILER, or build with XSPECTATOR_GPU=OFF.")
  endif()
  enable_language(CUDA)
  set(CMAKE_CUDA_STANDARD 20)
  set(CMAKE_CUDA_STANDARD_REQUIRED ON)
  set(CMAKE_CUDA_EXTENSIONS OFF)
  # The CUDA runtime, and NVIDIA's own headers. NVML is opened when asked (src/engine.cpp), not linked.
  find_package(CUDAToolkit REQUIRED)
  # TensorRT: its headers and its two libraries, where NVIDIA's packages put them or under TensorRT_ROOT (its tar).
  set(TensorRT_ROOT "" CACHE PATH "Where TensorRT is installed, when not where its Ubuntu packages put it")
  find_path(TensorRT_INCLUDE_DIR NvInfer.h HINTS ${TensorRT_ROOT} PATH_SUFFIXES include)
  find_path(TensorRT_ONNX_INCLUDE_DIR NvOnnxParser.h HINTS ${TensorRT_ROOT} PATH_SUFFIXES include)
  find_library(TensorRT_LIBRARY nvinfer HINTS ${TensorRT_ROOT} PATH_SUFFIXES lib lib64)
  find_library(TensorRT_ONNX_LIBRARY nvonnxparser HINTS ${TensorRT_ROOT} PATH_SUFFIXES lib lib64)
  set(_trt_missing "")
  foreach(_part TensorRT_INCLUDE_DIR:NvInfer.h TensorRT_ONNX_INCLUDE_DIR:NvOnnxParser.h TensorRT_LIBRARY:libnvinfer
                TensorRT_ONNX_LIBRARY:libnvonnxparser)
    string(REPLACE ":" ";" _pair ${_part})
    list(GET _pair 0 _var)
    list(GET _pair 1 _file)
    if(NOT ${_var})
      list(APPEND _trt_missing ${_file})
    endif()
  endforeach()
  if(_trt_missing)
    list(JOIN _trt_missing ", " _trt_missing)
    message(FATAL_ERROR "XSPECTATOR_GPU: TensorRT is missing ${_trt_missing}. Install NVIDIA's libnvinfer-dev and "
                        "libnvonnxparsers-dev, or set TensorRT_ROOT to where TensorRT is (TensorRT_ROOT is "
                        "'${TensorRT_ROOT}').")
  endif()
endif()

include(FetchContent)
# Reads and writes the signals message's table (docs/contracts/signals-message.md). Pinned by hash, under the name and
# hash wl-xeyes declares it with, so that xcore's own declaration of it is the same one. Its headers are all we use,
# and its own CMake project is not entered: `include/` holds no CMakeLists.txt.
FetchContent_Declare(
  nlohmann_json
  URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
  URL_HASH SHA256=42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa
  SOURCE_SUBDIR include)
FetchContent_MakeAvailable(nlohmann_json)
# Reads the signal files and the acquisition card's file (docs/contracts/signals.md). Pinned by hash, under the name and
# hash wl-xeyes declares it with (preflight F15), so that xcore's own declaration of it is the same one. Headers only;
# its own CMake project is not entered.
FetchContent_Declare(
  tomlplusplus
  URL https://github.com/marzer/tomlplusplus/archive/refs/tags/v3.5.1.tar.gz
  URL_HASH SHA256=4821c769370a6489b6a37814f16f3769eee0f2e733a5c129d5d99e2515a95c2b
  SOURCE_SUBDIR include)
FetchContent_MakeAvailable(tomlplusplus)

# ONNX Runtime's own C and C++ release: the CPU stand-in for pose (src/pose_cpu.cpp), for tests, tools and a session
# without a GPU; never the rig's live path. Pinned by the SHA-256 its GitHub release states for each archive, checked
# against the downloads (docs/dependencies.md). Its library is linked as it ships; nothing of it is built here.
set(XSPECTATOR_ORT_VERSION 1.32.0)
if(APPLE AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
  set(_ort_archive osx-arm64)
  set(_ort_sha256 8ddca23f532b9d4fbb279ba9b08dab6c0ac94fdc9aec2eb44a1db7049216c043)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64)$")
  set(_ort_archive linux-x64)
  set(_ort_sha256 bb169b7e374731730d2ae406fb39de7be4b315f413a9132efe896261c31bb503)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
  set(_ort_archive linux-aarch64)
  set(_ort_sha256 81a46251dd90da4122f4b9ceb4433f836fbc79ee1eddffca7c09033af81a1939)
else()
  message(FATAL_ERROR "ONNX Runtime: no pinned archive for ${CMAKE_SYSTEM_NAME} ${CMAKE_SYSTEM_PROCESSOR}. "
                      "Linux x86_64 and aarch64 and macOS arm64 have one (CMakeLists.txt).")
endif()
FetchContent_Declare(
  onnxruntime
  URL https://github.com/microsoft/onnxruntime/releases/download/v${XSPECTATOR_ORT_VERSION}/onnxruntime-${_ort_archive}-${XSPECTATOR_ORT_VERSION}.tgz
  URL_HASH SHA256=${_ort_sha256}
  SOURCE_SUBDIR include)  # holds no CMakeLists.txt: the archive is unpacked, not built
FetchContent_MakeAvailable(onnxruntime)
add_library(onnxruntime SHARED IMPORTED)
set_target_properties(onnxruntime PROPERTIES
  IMPORTED_LOCATION ${onnxruntime_SOURCE_DIR}/lib/${CMAKE_SHARED_LIBRARY_PREFIX}onnxruntime${CMAKE_SHARED_LIBRARY_SUFFIX}
  INTERFACE_INCLUDE_DIRECTORIES ${onnxruntime_SOURCE_DIR}/include)

set(XSPECTATOR_WARNINGS -Wall -Wextra -Wpedantic -Werror)

add_library(xspectator src/message.cpp src/model_file.cpp src/postprocess.cpp src/pose_cpu.cpp src/pose_truth.cpp
  src/pose_make.cpp src/engine_record.cpp src/signals.cpp src/signals_file.cpp src/sound.cpp src/daq_sim.cpp
  src/daq_file.cpp src/page_message.cpp src/lines.cpp src/states.cpp src/states_file.cpp
  src/calibration.cpp src/calibration_file.cpp src/head_shape_file.cpp src/head_fit.cpp src/sensor_file.cpp src/body.cpp
  src/body_message.cpp src/reward_message.cpp src/rewards.cpp src/rates.cpp)
target_include_directories(xspectator PUBLIC include)
# nlohmann/json is public: an engine's record (include/xspectator/engine.hpp) is one.
target_include_directories(xspectator SYSTEM PUBLIC ${nlohmann_json_SOURCE_DIR}/include)
target_include_directories(xspectator SYSTEM PRIVATE ${tomlplusplus_SOURCE_DIR}/include)
target_link_libraries(xspectator PRIVATE onnxruntime)
if(XSPECTATOR_GPU)
  # Pose on the GPU (TensorRtPose), the engine builder, and preprocessing on the GPU.
  target_sources(xspectator PRIVATE src/engine.cpp src/pose_trt.cpp src/preprocess.cu)
  target_compile_definitions(xspectator PUBLIC XSPECTATOR_GPU=1)
  target_include_directories(xspectator SYSTEM PRIVATE ${TensorRT_INCLUDE_DIR} ${TensorRT_ONNX_INCLUDE_DIR})
  target_link_libraries(xspectator PRIVATE CUDA::cudart_static ${TensorRT_LIBRARY} ${TensorRT_ONNX_LIBRARY}
    ${CMAKE_DL_LIBS})
  # preprocess.cu is held to preprocess() to the bit: no multiply and add fused there that postprocess.cpp does not.
  set_source_files_properties(src/preprocess.cu PROPERTIES COMPILE_OPTIONS --fmad=false)
endif()
# preprocess and to_keypoints are held to numpy's answer to 1e-6, the signals and the sound's sample times to the
# Python judge's exactly, the beats and breaths to its events, and the page message's numbers to Python's bytes: no multiply and add fused here that Python
# does not.
set_source_files_properties(src/postprocess.cpp src/signals.cpp src/sound.cpp src/daq_sim.cpp src/daq_file.cpp
  src/page_message.cpp src/lines.cpp src/states.cpp src/body.cpp
  PROPERTIES COMPILE_OPTIONS -ffp-contract=off)
target_compile_options(xspectator PRIVATE $<$<COMPILE_LANGUAGE:CXX>:${XSPECTATOR_WARNINGS}>
  $<$<COMPILE_LANGUAGE:CUDA>:-Werror=all-warnings>)
# The one place the version is written for C++. tests/test_skeleton.py holds Python's to it.
target_compile_definitions(xspectator PRIVATE XSPECTATOR_VERSION="${PROJECT_VERSION}")

# The tools of pose (the plan's Task 5). xspectator-engine builds a model's TensorRT engine beforehand, never in a
# session; xspectator-measure times and matches the back ends. Both are in the CPU build too, where a GPU back end refuses
# by name. xspectator-measure counts the heap allocations of the thread that runs pose with the tests' counting
# `operator new` (tests/cpp/allocations.cpp), so it is linked into this tool as well.
add_executable(xspectator-engine src/xspectator_engine.cpp)
target_link_libraries(xspectator-engine PRIVATE xspectator)
target_compile_options(xspectator-engine PRIVATE ${XSPECTATOR_WARNINGS})
add_executable(xspectator-measure src/xspectator_measure.cpp src/measure.cpp tests/cpp/allocations.cpp)
target_include_directories(xspectator-measure PRIVATE tests/cpp)
target_link_libraries(xspectator-measure PRIVATE xspectator)
target_compile_options(xspectator-measure PRIVATE ${XSPECTATOR_WARNINGS})

include(CTest)
if(BUILD_TESTING)
  # Pinned by hash. An installed GoogleTest of this version or newer is used instead when there is one.
  FetchContent_Declare(
    googletest
    URL https://github.com/google/googletest/archive/refs/tags/v1.18.0.tar.gz
    URL_HASH SHA256=6e3191c1455468b3fc35a417fb565c1c5071aee1b7e7f85e30cf48a98d37d8b5
    FIND_PACKAGE_ARGS 1.18 NAMES GTest)
  set(INSTALL_GTEST OFF CACHE BOOL "" FORCE)
  set(BUILD_GMOCK OFF CACHE BOOL "" FORCE)
  FetchContent_MakeAvailable(googletest)
  include(GoogleTest)

  # tests/cpp/allocations.cpp is the counting `operator new`, linked into every test program.
  add_executable(xspectator_tests tests/cpp/allocations.cpp tests/cpp/message_test.cpp tests/cpp/pose_test.cpp
    tests/cpp/signals_test.cpp tests/cpp/daq_test.cpp tests/cpp/sensor_test.cpp tests/cpp/body_test.cpp tests/cpp/sample_clock_test.cpp
    tests/cpp/body_message_test.cpp tests/cpp/reward_message_test.cpp tests/cpp/rewards_test.cpp tests/cpp/rates_test.cpp tests/cpp/engine_record_test.cpp tests/cpp/page_message_test.cpp
    tests/cpp/lines_test.cpp tests/cpp/states_test.cpp tests/cpp/calibration_test.cpp
    tests/cpp/head_shape_test.cpp tests/cpp/head_fit_test.cpp tests/cpp/head_signals_test.cpp
    src/measure.cpp)
  target_compile_definitions(xspectator_tests PRIVATE XSPECTATOR_TESTS="${PROJECT_SOURCE_DIR}/tests")
  target_include_directories(xspectator_tests PRIVATE tests/cpp)
  target_link_libraries(xspectator_tests PRIVATE xspectator GTest::gtest_main)
  target_compile_options(xspectator_tests PRIVATE ${XSPECTATOR_WARNINGS})
  gtest_discover_tests(xspectator_tests)

  if(XSPECTATOR_GPU)
    # TensorRT on the GPU, label `gpu`: only on a machine with an NVIDIA GPU (`ctest -L gpu`). CI's GPU build compiles
    # them and runs everything else (`ctest -LE gpu`).
    add_executable(xspectator_gpu_tests tests/cpp/allocations.cpp tests/cpp/pose_trt_test.cpp src/measure.cpp)
    target_compile_definitions(xspectator_gpu_tests PRIVATE XSPECTATOR_TESTS="${PROJECT_SOURCE_DIR}/tests")
    target_include_directories(xspectator_gpu_tests PRIVATE tests/cpp)
    target_link_libraries(xspectator_gpu_tests PRIVATE xspectator GTest::gtest_main)
    target_compile_options(xspectator_gpu_tests PRIVATE ${XSPECTATOR_WARNINGS})
    gtest_discover_tests(xspectator_gpu_tests PROPERTIES LABELS gpu)
  endif()

  # The C++ half of the Python tests of signals and sound (tests/signals_replay.py runs it): replays sets and a card's
  # file through Sound and Signals and writes what they said. A test tool; never in a session.
  add_executable(xspectator_replay tests/cpp/replay.cpp)
  target_link_libraries(xspectator_replay PRIVATE xspectator)
  target_compile_options(xspectator_replay PRIVATE ${XSPECTATOR_WARNINGS})
  # The C++ half of tests/test_calibration.py and tests/test_head_shape.py: asks a calibration, and the head shapes'
  # reader, what the tests ask Python's.
  add_executable(xspectator_calibration_replay tests/cpp/calibration_replay.cpp)
  target_link_libraries(xspectator_calibration_replay PRIVATE xspectator)
  target_compile_options(xspectator_calibration_replay PRIVATE ${XSPECTATOR_WARNINGS})
endif()
