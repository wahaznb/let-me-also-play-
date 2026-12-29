# SuperTuxKart 1.5: Black Forest replay

**Result:** Neither forcing Mesa's threaded OpenGL option nor simplifying
level-of-detail child lookup yielded a verified improvement on this replay.

## Recalculate the results

From the repository root, `cargo build --locked` followed by
`python3 benchmarks/supertuxkart/report.py target/debug/game-opt-tool --svg replay.svg`
recomputes all medians and the chart using the CLI's `compare` command.
Each CSV contains one column of measured main-loop durations in milliseconds.
The files `a1.csv` through `a3.csv` are controls; `b1.csv` through `b3.csv`
are experiments. Each dot is one run, not an average across frames from
multiple runs.

![p99 frame times for every trial](supertuxkart-p99.svg)

## Threaded OpenGL setup

- Official [SuperTuxKart 1.5 Windows x86-64 build][release] under Wine.
- AMD Radeon Renoir with Mesa 26.3.1, OpenGL, audio disabled.
- The game reported identical graphics settings across all six runs and an
  actual window resolution of 949×1028.
- A = driver default (`mesa_glthread` unset); B = `mesa_glthread=true`.
  After one warmup and one separate CPU-sampling run, the measured order was
  A1, B1, B2, A2, A3, B3.

From the Windows ZIP's `stk-code/build-x86_64/bin` directory, launch the game's
fixed Black Forest replay with
`wine ./supertuxkart.exe --benchmark --windowed --screensize=1280x720 --no-sound`.
Use the same Wine prefix and display settings for each run, and archive the
reports between launches because the game writes to the same filenames.

In `stdout.log.profile-black_forest-cpu-0.csv`, the first column is the game's
main-loop duration in microseconds. Drop the zero-duration startup row, divide
by 1,000, and save the result under a `frametime` CSV header for
`game-opt-tool profile --game <exe> --log <csv>`. Check the parsed frame count
against `stdout.log.perf-report-black_forest.csv`. These are engine timings
rather than display-present timings. The 1% low uses the mean duration of the
slowest 1% of frames.

## Measured runs

| Run | Average FPS | p99 frame time (ms) | 1% low FPS |
|---|---:|---:|---:|
| A1 | 140.15 | 13.42 | 60.37 |
| B1 | 140.54 | 12.85 | 64.49 |
| B2 | 141.41 | 11.90 | 62.04 |
| A2 | 143.40 | 8.07 | 88.71 |
| A3 | 143.06 | 8.23 | 77.95 |
| B3 | 141.33 | 10.67 | 65.70 |
| **A median** | **143.06** | **8.23** | **77.95** |
| **B median** | **141.33** | **11.90** | **64.49** |

Stock p99 varied from 8.07 to 13.42 ms. The results do not support using the
override, and the spread is too wide to claim a precise regression.

The separate 25-second `game-opt-tool sample` run collected 1,856 samples,
with 1,133 inside the game executable and none reported lost. Mapping the
top sampled addresses to the shipped debug symbols highlighted scene
animation and level-of-detail work. CPU self-time identifies code worth
investigating; it does not explain which frames overran their budget.

## Level-of-detail lookup trial

This separate native Linux trial used the SuperTuxKart 1.5 source tag, GCC
16.2.1, a Release build, and the same release assets and Black Forest replay
for both builds. The experimental build looked up level-of-detail children in
the existing vector of child pointers instead of maintaining a separate
`std::set`. It kept the existing child selection and traversal order.

After one warmup per build, run order was stock, modified, modified, stock,
stock, modified. The game reported the same graphics settings and 949×1028
window for all six runs.

| Run | Average FPS | p99 frame time (ms) | 1% low FPS |
|---|---:|---:|---:|
| Stock 1 | 142.93 | 8.51 | 98.05 |
| Modified 1 | 142.23 | 8.87 | 99.54 |
| Modified 2 | 142.04 | 9.04 | 89.71 |
| Stock 2 | 142.02 | 8.90 | 90.94 |
| Stock 3 | 141.47 | 13.80 | 69.03 |
| Modified 3 | 142.54 | 9.10 | 92.74 |
| **Stock median** | **142.02** | **8.90** | **90.94** |
| **Modified median** | **142.23** | **9.04** | **92.74** |

The median changes were small and mixed relative to stock run-to-run variation.
Both builds completed the timed replay and wrote reports with matching frame
counts, then crashed on shutdown. A backtrace from stock placed the fault in
mesh destruction after timing ended. This is usable replay timing evidence;
it does not establish a stable release build or a verified performance win.

### Uncapped follow-up

Eight more timed replays with VSync disabled all exited normally with
`libGL.so.1` preloaded in both variants. The game reported three different
window sizes despite identical requested dimensions. Three runs (stock 1,
stock 3, and modified 4) did not match the original 949×1028 window; the
remaining two stock and three modified runs were too variable to establish
a win. This follow-up is excluded from the published chart. For a rerun,
verify the actual window dimensions after each launch before collecting a
comparison set.

[release]: https://github.com/supertuxkart/stk-code/releases/tag/1.5
