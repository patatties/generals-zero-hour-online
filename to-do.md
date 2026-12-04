# To-do

All open work. Done items move to `changelog-decisions.md`.

- [ ] Toolchain: Visual Studio 2022 Build Tools (MSVC x86) + CMake
- [ ] Decide hosting of `engine/` (own GitHub fork, private?); build a Zero Hour exe that runs against the Steam data
- [ ] Exe finds the Steam install itself and can live in any folder; writes nothing to the Steam folder
- [ ] Embed mod files in the exe (resource archive mounted by the file system)
- [ ] Stability: collect crashes (crash dumps + log), fix out-of-memory/large-address, known crash bugs
- [ ] Map-tick benchmark: headless replay runner + per-subsystem timing for the target maps
- [ ] Optimize the hot paths found by the benchmark (pathfinding, AI, object updates, ...)
- [ ] Make baseline replays on large 8-player maps (7 AI) for the tick benchmark
