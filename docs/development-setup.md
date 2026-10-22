# Development setup

Inspected on Pop!_OS 24.04 LTS, x86-64. The initial compatible selection is
C++17, GCC/G++ 13.3.0 and LLVM development libraries/tools 18.1.3 (Ubuntu packages
`1:18.1.3-1ubuntu1`). CMake is 3.28.3; GNU Make is used to avoid depending on the
Vivado-specific Ninja found on this host. Python is 3.12.3; Flex is 2.6.4.
LLVM version changes require header/API, pipeline and correctness checks.

The host's `bison` is actually bison++ 1.21.9 (package 1.21.11), incompatible with
GNU Bison's modern C++ skeleton. GNU Bison 3.8.2 is the selected generator.
`clang++-18` also auto-selects an incomplete GCC 14 installation and cannot link
`-lstdc++`. The preset deliberately uses working GCC 13 to build LLVM API clients;
version-matched `clang-18` remains the planned IR backend. No system packages were
removed or replaced during setup. A local GNU Bison/clang-format extraction is
available under ignored `.tools/`.

On a clean Ubuntu/Pop 24.04 machine, inspect any bison++ conflict before installing:

```bash
sudo apt-get update
sudo apt-get install g++-13 cmake make flex bison python3.12-venv \
  llvm-18-dev=1:18.1.3-1ubuntu1 llvm-18=1:18.1.3-1ubuntu1 \
  clang-18=1:18.1.3-1ubuntu1 clang-format-18=1:18.1.3-1ubuntu1
llvm-config-18 --version
clang-18 --version
bison --version
```

GNU Bison and bison++ conflict as packages. Review apt's proposed replacement
before proceeding. A no-root alternative retaining bison++:

```bash
mkdir -p .tools/debs
(cd .tools/debs && apt-get download bison=2:3.8.2+dfsg-1ubuntu0.24.04.1)
dpkg-deb -x .tools/debs/bison_*.deb .tools
export BISON_PKGDATADIR="$PWD/.tools/usr/share/bison"
cmake --preset dev -DOPTILEARN_REQUIRE_FRONTEND_TOOLS=ON \
  -DBISON_EXECUTABLE="$PWD/.tools/usr/bin/bison"
```

`BISON_PKGDATADIR` must remain set when actually generating parsers. The scaffold
detects Bison but does not generate a grammar. T09/T10 will use `FLEX_TARGET`,
`BISON_TARGET` and their dependency in the binary directory, never source control.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r ml/requirements.txt
.venv/bin/python -m pip check
cmake --preset dev
cmake --build --preset dev
ctest --preset dev
.venv/bin/python -m pytest ml/tests -q
build/dev/optilearn --version
```

Default configure allows scaffold-only builds with an explicit frontend-tools
warning. CI enables `OPTILEARN_REQUIRE_FRONTEND_TOOLS=ON` and fails if tools are
incompatible. LLVM is required in all builds, pinned EXACT to 18.1.3, including
its CMake config. Use `-DLLVM_DIR=...` to point to the same version elsewhere.
Missing/incompatible LLVM causes configure failure. Version-suffixed tool names
avoid mixing installations. Neither ML nor a real compiler is implemented.

CI uses Ubuntu 24.04, commit-pinned Actions, Python 3.12.3, exact LLVM/Clang packages,
and exact Python dependencies. OS package repositories/host images are not a fully
hermetic snapshot; Flex/Bison/CMake require the documented compatible versions.
The configure log records versions and CI fails on missing packages rather than
skipping tests. A future container with an immutable digest may further lock the OS.
No hosted CI success is assumed until its run is inspected.

Additional local backend verification used a hand-written LLVM IR fixture through
`opt-18 -passes='default<O1>'` (and O2/O3), then `clang-18` and execution. All three
binaries returned 42 as expected. Clang warned that it supplied the host target
triple, because the fixture omitted one. This is toolchain verification, not an
OptiLang compilation result or performance measurement.
