# Xonotic 0.8.6: Stormkeep timedemo

**Decision: keep the stock build.** Feeding the compiler branch counts
from another replay improved p99 in the first pair only. Stock p99 ranged
from 3.20 to 4.42 ms, much wider than the median difference. Four pairs
don't establish a precise cost or a repeatable gain.

![Stock and candidate p99 for all four pairs](xonotic-p99.svg)

| Median of four runs | Stock | Candidate | Change |
|---|---:|---:|---:|
| Average FPS | 612.79 | 602.50 | −1.68% |
| p99 frame time | 3.58 ms | 3.72 ms | +4.05% |
| 1% low FPS | 224.39 | 214.12 | −4.58% |
| 0.1% low FPS | 138.42 | 134.14 | −3.09% |

Percentages use unrounded medians. The [numeric traces](../benchmarks/xonotic)
contain all 284,272 measured frame intervals. A is stock, B is the
candidate. The order was B1, A1, A2, B2, B3, A3, A4, B4. Both executables
were local Release builds with the same timing instrumentation. All runs
exited normally, loaded the same client script (CRC 14140), and matched
the engine's frame count and elapsed time. The separate training, CPU
profiling and screenshot runs are excluded.

Recalculate every row and redraw the chart from the repository root:

```sh
cargo build --locked
python3 benchmarks/xonotic/report.py target/debug/game-opt-tool --svg xonotic.svg
```

## Investigation

On Xonotic 0.8.6's bundled `the-big-keybench` replay, the client script
interpreter `CLVM_ExecuteProgram` accounted for **2,366 of 6,973** samples
in the executable (33.9%; 22.9% of all 10,324 samples). We collected
18 seconds at 499 Hz per thread starting 14 seconds after launch, with
no reported losses. These are self CPU samples from part of the replay.
They don't measure GPU work or time blocked in the driver.

The public `sample` command expects a Windows executable. For this native
Linux build we called [`sample_process`](../src/sampler/perf.rs) from a
local harness, matched instruction pointers to the executable's `r-xp`
mapping using `/proc/<pid>/maps`, and resolved the addresses with
`addr2line -f`. For this PIE the executable segment's virtual address
equals its file offset, so we used `IP - mapping_start + file_offset`.

The experiment changed the compiler's branch probabilities for
`prvm_exec.c`, the file containing the interpreter. We trained on
`little-bot-orchestra`, a different demo. No renderer settings, script
instructions or game assets were edited.

## Visual check

For separate diagnostic runs we added
`+timedemo_screenshotframelist "1000 6000 12000 18000 24000 30000"`.
The engine captures the 3D scene before the HUD. Two captures matched
byte for byte across both stock runs and the candidate. The other four
also differed between the two stock runs. The table reports the mean
absolute difference per 8-bit color channel across each 1024×768 image.

| Frame | Stock vs. repeat stock | Stock vs. candidate |
|---|---:|---:|
| 1,000 | 0.6084 | 0.5322 |
| 6,000 | 5.3075 | 4.8212 |
| 12,000 | 0.0021 | 0.0027 |
| 18,000 | 0 | 0 |
| 24,000 | 1.0294 | 0.9863 |
| 30,000 | 0 | 0 |

These spot checks show comparable variation. They cannot prove equivalent
rendering or game behavior throughout the replay.

## Repeating the build

Use the [official game ZIP](https://xonotic.org/download/) and the
[corresponding DarkPlaces source](https://gitlab.com/xonotic/darkplaces/-/tree/f244ef2525c9c018f1b077d49959df3c77ebc7b1).
Verify the ZIP with the [release checksums](https://dl.xonotic.org/xonotic-0.8.6.sha512).
The tested setup was Linux x86-64, GCC 16.2.1, Ryzen 5 5600H, integrated
Radeon graphics (Renoir), Mesa 26.3.3, and Gamescope 3.17.4 in headless mode.
Install the engine's SDL2 build prerequisites. Use a fresh source directory.

The original benchmark prints an aggregate result. Add the same three
snippets to `cl_demo.c` **before building either executable**. First, at
file scope above `CL_ReadDemoMessage`:

```c
static double bench_stamps[131073];
```

Immediately after `cls.td_frames++;` in that function:

```c
if (cls.td_frames >= 0 && cls.td_frames < 131073)
    bench_stamps[cls.td_frames] = realtime;
```

In `CL_FinishTimeDemo`, after `time = realtime - cls.td_starttime;`:

```c
if (frames > 0 && frames < 131073) {
    fprintf(stderr, "TRACE %d %.9f\n", frames, time);
    for (i = 1; i <= frames; ++i)
        fprintf(stderr, "FRAME %.6f\n", 1000 * (bench_stamps[i] - bench_stamps[i - 1]));
    fprintf(stderr, "ENDTRACE\n");
}
```

This uses the engine's clock and keeps file I/O outside the timed
interval. These are engine-loop intervals, not display presentation times.

From the engine directory, use Bash and create a separate directory for
the results. Set `assets` to the absolute path of the extracted Xonotic
folder containing `data/`.

```bash
set -eu
out=$(mktemp -d)
export XDG_CACHE_HOME="$out/cache"
build() {
  make -j4 sdl-release STRIP=true CFLAGS_EXTRA="-std=gnu11 -g -fcommon $1" "${@:2}"
}
run_demo() {
  mkdir -p "$out/$1/user"
  gamescope --backend headless -w 1024 -h 768 -W 1024 -H 768 -- \
    env SDL_VIDEODRIVER=x11 ./darkplaces-sdl \
    -xonotic -basedir "$assets" -userdir "$out/$1/user" -nosound \
    -window -width 1024 -height 768 +exec effects-normal.cfg \
    +vid_desktopfullscreen 0 +vid_vsync 0 +cl_curl_enabled 0 \
    +r_texture_dds_load 1 +cl_playerdetailreduction 0 +developer 1 \
    -benchmarkruns 1 -benchmark "demos/$2.dem" >"$out/$1/log" 2>&1
}

build ""
cp darkplaces-sdl "$out/stock"
obj=build-obj/release/darkplaces-sdl/prvm_exec
mv "$obj.o" "$out/stock.o"
build -fprofile-arcs 'LDFLAGS_RELEASE=-fprofile-arcs -DBUILDTYPE=release'
run_demo train little-bot-orchestra
test -s "$obj.gcda"
mv "$obj.o" "$out/training.o"
build -fbranch-probabilities
cp darkplaces-sdl "$out/candidate"

for id in a-warmup b-warmup b1 a1 a2 b2 b3 a3 a4 b4; do
  case "$id" in
    a*) cp "$out/stock" ./darkplaces-sdl ;;
    b*) cp "$out/candidate" ./darkplaces-sdl ;;
  esac
  run_demo "$id" the-big-keybench
  awk 'BEGIN {print "frametime"}
       $1 == "TRACE" {n=$2; seconds=$3; traces++}
       $1 == "FRAME" {if ($2 <= 0) exit 1; print $2; sum+=$2; count++}
       $1 == "ENDTRACE" {ends++}
       END {d=sum-1000*seconds
            if (traces!=1 || ends!=1 || n!=35534 || count!=n || d < -0.1 || d > 0.1) exit 1}' \
    "$out/$id/log" > "$out/$id.csv"
done
```

Check that only `prvm_exec.c` recompiles in each incremental build and
there are no missing-profile warnings. The loop above uses fresh user
directories and shares the shader cache. Check each game log for a normal
exit, the same GPU, 1024×768, Normal preset and exactly 35,534 frames.
Our pre-measurement runs included the diagnostic captures described above;
the example uses plain warmups. Keep CPU sampling and screenshots out of
the measured runs. Copy `benchmarks/xonotic/report.py` into `$out` to
analyze your own traces. To undo the experiment, use the stock executable.
