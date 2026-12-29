# SuperTuxKart 1.5: Black Forest replay

**Result:** Forcing Mesa's threaded OpenGL option did not improve this replay
on the test machine. This is a completed benchmark trial, not a verified
optimization or a binary patch.

## Setup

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

[release]: https://github.com/supertuxkart/stk-code/releases/tag/1.5
