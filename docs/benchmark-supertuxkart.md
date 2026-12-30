# SuperTuxKart 1.5: Black Forest replay

**Result:** None of three changes reliably improved this replay. In the
[fixed-resolution trial](#disabling-opengl-threading), an apparent
16.5% reduction in p99 disappeared in all four confirmation pairs.

## Recalculate the results

From the repository root, `cargo build --locked` followed by
`python3 benchmarks/supertuxkart/report.py target/debug/game-opt-tool --svg replay.svg`
recomputes all medians and the chart using the CLI's `compare` command.
Each CSV contains one column of measured main-loop durations in milliseconds.
Files starting with `a` are controls and those starting with `b` are
experiments. The number identifies the pair. Each dot is one run. Compare
only within an experiment: the renderer setup and frame limits differ.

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

## Disabling OpenGL threading

An uncapped stock replay spent a median 1.54 ms per frame in the engine's
`Sync Stall` marker. We tested whether disabling Mesa's OpenGL worker thread
would shorten the wait. The first two launches doubled as warmups: p99 fell
from 6.97 to 5.82 ms, but the median wait **rose** to 1.80 ms. We excluded
both warmups and reversed the starting order for confirmation.

| Pair | Order | Default p99 (ms) | Thread off p99 (ms) | Default 1% low | Thread off 1% low |
|---|---|---:|---:|---:|---:|
| 1 | B, A | 7.93 | 8.44 | 109.93 | 101.31 |
| 2 | A, B | 6.25 | 8.42 | 133.44 | 102.08 |
| 3 | A, B | 6.74 | 6.87 | 125.87 | 126.05 |
| 4 | B, A | 5.49 | 6.20 | 160.20 | 136.49 |
| **Median** | | **6.49** | **7.64** | **129.65** | **114.07** |

The same native stock executable completed all eight runs at 1280×720 with
identical reported settings. A thread named `supertuxka:gl0` was present
in every default run (A) and absent with `mesa_glthread=false` (B). Median
average FPS fell from 246.05 to 240.64. Every pair favored the default on
p99. Performance also drifted over time, and a separate download finished
during the batch. These results reject the proposed override for this
setup; they don't establish a universal cost for disabling threading.

### Keeping the replay at 1280×720 on a tiling desktop

For this native Linux experiment we used Gamescope 3.17.4 with a
headless display and X11 inside it. This kept the desktop compositor from
resizing the game. The game still rendered on the Radeon GPU. The host was
a Ryzen 5 5600H with integrated Radeon graphics, running Mesa 26.3.3.

Use an unmodified [1.5 source tree][source] and matching release assets.
Our CMake Release build used `BUILD_RECORDER=0` and `CHECK_ASSETS=OFF` with
the assets supplied at runtime. Point `STK` at that executable and
`SUPERTUXKART_DATADIR` at the extracted `stk-code` directory containing
`data/`. Use a dedicated configuration and cache for the whole experiment:

```bash
work=$(mktemp -d)
export XDG_CONFIG_HOME="$work/config" XDG_CACHE_HOME="$work/cache"
export SUPERTUXKART_DATADIR=/path/to/stk-code
STK=/path/to/supertuxkart
conf="$XDG_CONFIG_HOME/supertuxkart/config-0.10"

replay() {
  env -u mesa_glthread gamescope --backend headless \
    -w 1280 -h 720 -W 1280 -H 720 -- \
    env SDL_VIDEODRIVER=x11 LD_PRELOAD=/usr/lib/libGL.so.1 "$@" \
    "$STK" --benchmark --windowed --screensize=1280x720 \
    --render-driver=opengl --no-sound
}
```

Check the local path to `libGL.so.1` first. Run `replay` once to initialize
the isolated profile. In `$conf/config.xml` set `swap-interval-vsync="0"`.
Benchmark mode [skips the normal FPS throttle][throttle]. Save a copy of
this configuration and restore it before each measured launch. Warm both
variants and keep the cache. Use `replay` for the driver default and
`replay mesa_glthread=false` for the override. The override applies only
to that launch.

Archive `$conf/stdout.log.*.csv` after every run. Check the game log for
the hardware renderer and normal exit. Compare line 8 of each
`stdout.log.perf-report-black_forest.csv` **in full** with the warmup:
the first three fields must be `Values, 1280, 720` and all graphics fields
must match. Check the frame count and duration as above. A headless
replay measures engine performance; it cannot establish display latency
or smoothness on a physical monitor.

[release]: https://github.com/supertuxkart/stk-code/releases/tag/1.5
[source]: https://github.com/supertuxkart/stk-code/tree/1fb491f507216c5d181ccd85f29ff08eca003827
[throttle]: https://github.com/supertuxkart/stk-code/blob/1fb491f507216c5d181ccd85f29ff08eca003827/src/main_loop.cpp#L711-L735
