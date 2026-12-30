# Game Opt Tool · game performance investigations

**Did a change actually make the game smoother?** This Rust CLI compares
frame times, samples CPU hotspots in Windows games running under Wine, and
records reversible binary experiments. It runs locally on games you own.

[Reproduce the numbers](#reproduce-the-numbers) · [SuperTuxKart](docs/benchmark-supertuxkart.md) · [Xonotic](docs/benchmark-xonotic.md) · [Install](INSTALL.md) · [Measurement guide](METRICS.md) · [Patch workflow](WORKFLOW.md)

## SuperTuxKart: does a faster lookup help the slowest frames?

CPU sampling led us to scene animation and level-of-detail (LOD) checks.
We replaced a tree lookup with a search of the existing list of child nodes,
then replayed Black Forest with both builds. Median average FPS barely moved
(142.02 → 142.23). The slowest frames told a mixed story: **p99 worsened
from 8.90 to 9.04 ms**, while the 1% low rose from 90.94 to 92.74 FPS.
Both builds crashed on exit after saving complete reports. We rejected the
change. A separate driver experiment under Wine also showed no reliable win.

In a [fixed-resolution follow-up](docs/benchmark-supertuxkart.md#disabling-opengl-threading),
disabling OpenGL threading looked promising on the first launch. After
warmup, **all four pairs favored the default** on p99.

![Every measured run, with stock and changed median p99 engine frame times](docs/supertuxkart-p99.svg)

## Xonotic: does tuning the busiest function help?

The client script interpreter accounted for 34% of CPU samples inside
the executable. We rebuilt its source file using branch counts from a
different demo. Across eight runs of the same 35,534-frame replay, the
candidate improved p99 in only one pair. Median p99 went from **3.58 to
3.72 ms**. [See the paired chart, visual checks and build recipe](docs/benchmark-xonotic.md).

## Reproduce the numbers

Use Rust and Python 3 to reanalyze the [28 captured runs](benchmarks).
No game, GPU, or Ghidra installation is needed for this demo.

```sh
cargo build --locked
python3 benchmarks/supertuxkart/report.py target/debug/game-opt-tool --svg replay.svg
python3 benchmarks/xonotic/report.py target/debug/game-opt-tool --svg xonotic.svg
```

For one pair of runs, use just the CLI:

```sh
target/debug/game-opt-tool compare \
  --baseline benchmarks/supertuxkart/lod/a1.csv \
  --patched benchmarks/supertuxkart/lod/b1.csv
```

This reproduces the **analysis**. Each game's report describes how to
collect new timings. The traces measure engine-loop durations. Compare
within each experiment; display latency and GPU time are separate metrics.

## Investigate your own game

1. [Capture frame times](#optional-measurement) for the same route several times.
2. Run `sample --game Game.exe --duration 20 --no-ghidra` during gameplay on Linux.
   CPU samples don't measure waits or GPU time.
3. [Inspect one hot address](#decompile-a-function), test one change and repeat
   the route. Keep the original settings and a rollback path.

The static scanner below is a separate, optional workflow for PE x86/x64.
It proposes unverified locations. It cannot tell you which edits improve frame
times. Read [the safety limits](#what-safe-means-and-what-it-does-not-mean)
before using a patch.

<details>
<summary>Optional binary workflow: scan, review, patch a copy, and revert</summary>

## The loop in six steps

### 1. Identify the binary

You point the tool at an executable. It detects the container format
(PE/ELF/Mach-O) and the architecture. REA also hashes the exact file so the
patch spec is tied to that build. REA currently accepts **PE, x86 or x86-64**
only.

```text
your game .exe
      │
      ▼
format + architecture + exact-file SHA-256
```

### 2. Scan the executable sections

`rea` decodes executable sections with `iced-x86`, one instruction at a time. It
is a linear sweep: it does not build a control-flow graph, and it does not know
which bytes are code versus embedded data.

```text
PE executable sections
      │  iced-x86 linear sweep
      ▼
instruction stream + data skips
```

### 3. Propose instruction patterns for review

The catalog is deliberately small:

| Candidate | What was found | Replacement |
|-----------|----------------|-------------|
| `dead_move` | A true self-move, e.g. `mov rax, rax` | Same-length NOP |
| `dead_jump` | A near `jmp` whose target is the next instruction | Same-length NOP |

Every replacement is **exactly the same length** as the original bytes, so no
following instruction moves and no relocation is needed.

Some things are deliberately *not* rewritten:

- `test reg, reg` and `and reg, reg` are **not** turned into `xor`. That would
  zero the register and change flags.
- `mov eax, eax` in 64-bit mode is **not** treated as dead. A 32-bit write
  zeroes the upper 32 bits of `RAX`, so removing it can change the register.

### 4. Turn the candidates into a guarded patch spec

Each candidate becomes one entry in a JSON `PatchSpec`:

```json
{
  "schema_version": 1,
  "name": "rea-your-game",
  "target_sha256": "<hash of the exact input file>",
  "allow_signed": false,
  "patches": [
    {
      "address": "0x140001000",
      "expected": "4889c0",
      "replace": "0f1f00",
      "note": "[rea:dead_move ...]"
    }
  ],
  "sections": []
}
```

The `expected` bytes are a version guard: if the binary is not the one that was
scanned, the patch refuses to apply. The patcher independently re-checks the
address, the PE section, the expected bytes, and the target SHA-256.

### 5. Apply to a copy and back up anything you overwrite

Pass the exact reviewed file to `patch --spec`. Use a **separate output path**
so the original game executable is untouched.

```text
original .exe ──────────────► unchanged
      │
      └── scan ──► spec ──► patcher ──► patched copy
                                      + manifest
```

If the output path already exists, it is backed up first with a SHA-256 record.
The undo manifest is published before the patched file. A different existing
manifest is never overwritten. If the executable write fails after the manifest
is published, the manifest is retained and an identical retry can reuse it.
Signed PE binaries are refused by default because patching would invalidate the
signature.

### 6. Record and revert

The manifest records, for every change:

- the virtual address and file offset;
- the original and replacement bytes;
- the input and output SHA-256;
- the PE metadata needed to recognize the patched file.

Revert verifies the patched file's SHA-256 and the recorded bytes before it
changes anything. If the file was modified after patching, revert refuses
instead of forcing a restore.

```text
manifest ──► verify patched file ──► restore original bytes ──► verify result
```

## Patch workflow example

```bash
# Build
cargo build --release --bins

# Check the environment (no game required)
./target/release/game-opt-tool doctor

# Find potential fixes and how to check them
./target/release/game-opt-tool fixes deus-ex

# Work on a copy while testing
cp "/path/to/your/game/Game.exe" /tmp/Game.exe

# 1. Scan only. Nothing is written.
./target/release/game-opt-tool rea --game /tmp/Game.exe

# 2. Machine-readable report
./target/release/game-opt-tool rea --game /tmp/Game.exe --json

# 3. Export candidates, then edit the spec to keep only reviewed entries
./target/release/game-opt-tool rea --game /tmp/Game.exe --spec-only > /tmp/Game.reviewed.json
# If the result is null, there are no candidates; stop here.

# 4. Apply the reviewed spec to a separate copy with a named manifest
./target/release/game-opt-tool patch \
  --game /tmp/Game.exe \
  --spec /tmp/Game.reviewed.json \
  --output /tmp/Game-patched.exe \
  --manifest /tmp/Game.rea.json

# 5. Revert that copy exactly
./target/release/game-opt-tool rea \
  --game /tmp/Game-patched.exe \
  --revert --manifest /tmp/Game.rea.json
```

Optional backup commands for a file you intend to overwrite in place:

```bash
./target/release/game-opt-tool backup --game /tmp/Game.exe
./target/release/game-opt-tool backup --game /tmp/Game.exe --list
./target/release/game-opt-tool backup --game /tmp/Game.exe --verify
./target/release/game-opt-tool revert --game /tmp/Game.exe --dry-run
./target/release/game-opt-tool revert --game /tmp/Game.exe
```

</details>

## Commands

| Command | What it does today |
|---------|--------------------|
| `fixes <game> [--json]` | Offline catalog of source-linked community fixes, with suggested checks. Currently covers Deus Ex (2000) only. |
| `rea --game <path> [--json] [--spec-only]` | Static scan for unverified candidates. Export with `--spec-only`, then use `patch --spec` to apply reviewed edits. |
| `unpatch --manifest <json> [--game <file>] [--dry-run]` | Reverts the exact byte changes recorded in a patch manifest. |
| `backup --game <file> [--list] [--verify]` | Creates, lists, or verifies SHA-256 backups. |
| `revert --game <file> [--backup <manifest>] [--dry-run]` | Restores the newest or a specific verified backup. |
| `doctor [--game <path>]` | Checks config, tools, binary, backup directory, and the sampling probe. |
| `analyze --game <path> [--log <csv>] [--log-dir <dir>]` | Detects format/architecture; adds measured statistics only if you give it a log. |
| `decompile --game <path> [--address <hex>] [--focused] [--assembly] [--json]` | Decompiles one function with Ghidra; focused mode requires an x64 PE address. |
| `patch --game <path> --output <file> [--spec <json>] [--manifest <json>] [--dry-run] [--json]` | Applies a hand-written spec, or writes a byte-identical copy when no spec is supplied. |
| `verify --original <a> --patched <b>` | Compares bytes only; runtime equivalence is not implemented. |
| `profile --game <path> [--log <csv>] [--log-dir <dir>] [--frames N] [--json]` | Optional MangoHud frame-time statistics. Not part of REA. |
| `compare --baseline <csv> --patched <csv> [--frames N] [--json]` | Optional A/B comparison of two measured runs. |
| `sample --game <path> [--pid N\|--process NAME] [--duration N] [--frequency N] [--top N] [--no-ghidra] [--refresh-functions] [--json]` | Optional Linux per-function self-CPU sampling of a running game. |
| `mcp-server [--transport stdio\|http] [--port P]` | Exposes the same commands over MCP (JSON-RPC). |
| `list-games`, `help <game>` | Lists configured targets / shows target notes. |

## Safety model

- **Original stays intact** when you use a separate `--output` copy.
- **Existing output is backed up** before it is overwritten.
- **Expected-byte guard** — every patch must match the bytes that were scanned.
- **Target SHA-256** — the spec records the exact input file hash.
- **Signed PE refusal** — Authenticode-signed binaries are rejected by default.
- **No symlinks or special files** as patch, backup, or restore targets.
- **Atomic writes** — temp file + `fsync` + rename.
- **Manifest** — every byte change, offset, and hash is recorded.
- **Verified revert** — the patched file's hash and bytes are checked before
  anything is restored.
- **No network, no telemetry, no elevated privileges.**

## What "safe" means, and what it does not mean

**What the tool checks:** replacements are the same byte length, and the exact
scanned bytes must match before a replacement can be applied. REA's JSON
reports mark code locations as unverified. The patterns are only meaningful
when decoded at real instruction boundaries.

**Safe does not mean:**

- that the game behaves identically at runtime — REA does not run it;
- that a candidate is definitely code and not embedded data — the sweep is
  linear, so a candidate inside data is a false positive;
- that the change improves FPS, frame time, stutter, or latency — nothing is
  measured;
- that the binary is compatible with a different game build or patch version.

The expected-byte guard protects against a **different build**. It cannot
protect against a **false positive in the same build**. Review the reported
addresses before applying a patch to a game you care about.

## Optional measurement

These commands exist and are tested, but they are **not used by REA**:

```bash
# Frame-time statistics from a MangoHud CSV you captured
./target/release/game-opt-tool profile \
  --game "/path/to/your/game/Game.exe" \
  --log-dir /tmp/mangohud

# Compare two measured runs
./target/release/game-opt-tool compare \
  --baseline /tmp/mangohud/before.csv \
  --patched /tmp/mangohud/after.csv

# Sample self CPU time per function while the game runs (Linux only)
./target/release/game-opt-tool sample \
  --game "/path/to/your/game/Game.exe" \
  --duration 20 --top 20
```

Read [METRICS.md](METRICS.md) before treating a metric as a verdict. The
sampler sees self CPU time only; it is blind to GPU time, blocked time, and
kernel time. A hot function is a hypothesis, not a proven frame-time win.

## Decompile a function

For a large Windows x64 game, start with an address from `sample --no-ghidra`.
Use the reported virtual **address**, not the offset:

```sh
target/debug/game-opt-tool decompile --game Game.exe --address 0x1410E3F99 --focused
```

`--focused` skips global auto-analysis and starts disassembly at the beginning
of the matching PE runtime-function range. It requires a unique file-backed
executable range up to 1 MiB. Some functions have no entry, and one entry may
describe only a fragment. Expect less context for types and calls. If no
range matches, the command stops rather than retrying a full analysis.

**Mortal Shell case study:** full analysis ran out of Java heap at 2 and 3 GiB.
With Ghidra 12.2 and a 2 GiB heap, a focused run returned pseudocode and
130 assembly lines for the sampled address in 28.6 seconds. The code polls a
result and checks elapsed time. This is an investigation lead, not proof of
what caused a stutter. The example address is build-specific.

`decompile` runs Ghidra in headless mode, imports the binary into a temporary
project, and prints the pseudocode and signature. With no `--address`, it uses
the executable entry point:

```bash
export JAVA_HOME="$HOME/.local/opt/jdk-25.0.5+8"
export GHIDRA_INSTALL_DIR="$HOME/.local/opt/ghidra_12.2_PUBLIC"

./target/release/game-opt-tool decompile \
  --game "/path/to/your/game/Game.exe"

./target/release/game-opt-tool decompile \
  --game "/path/to/your/game/Game.exe" \
  --address 0x109214b6 --assembly
```

If Ghidra cannot start or returns nothing, the command fails. It never falls
back to placeholder pseudocode. Each invocation re-analyzes the binary, which
takes roughly 20–30 seconds for Deus Ex. See [INSTALL.md](INSTALL.md) for the
portable Ghidra/JDK setup.

Headless analysis defaults to a 600-second timeout. For large binaries, set
`GAME_OPT_GHIDRA_TIMEOUT` to a positive number of seconds or `unlimited` before
starting the command. Unlimited analysis can consume CPU and memory indefinitely.
The separate per-function decompiler still has its own 120-second limit.

## MCP server

The tool can expose the same validated commands over MCP, so an MCP client can
inspect, decompile, patch, and revert without shell access.

```bash
# stdio (default)
./target/release/game-opt-tool mcp-server

# HTTP for a local client
./target/release/game-opt-tool mcp-server --transport http --port 9000
# endpoint: http://127.0.0.1:9000/mcp
```

Exposed tools: `game_info`, `decompile`, `list_functions`, `sample`, `profile`,
`compare`, `patch`, `unpatch`, `backup`, `backup_verify`, `verify`.

Responses are capped (60 KB by default, `GAME_OPT_MCP_MAX_BYTES` overrides),
decompilation is paginated, and `profile`/`compare` return statistics rather
than raw CSV rows. The server binds to `127.0.0.1` by default and stores no API
keys or credentials.

A non-loopback bind is refused unless you pass `--allow-remote`, because the
tools can patch and overwrite files and the transport has no authentication.
Browser requests are also rejected unless their `Origin` is this machine, which
blocks DNS-rebinding attempts against the local port.

## Status

| Area | Status |
|------|--------|
| PE / ELF / Mach-O detection and architecture detection | **Working** |
| Game config loading (`config/games.yaml`) | **Working** |
| `doctor` prerequisite checks | **Working** |
| Backup with SHA-256 + JSON manifest | **Working, tested** |
| Revert with checksum verification and atomic write | **Working, tested** |
| Community fix catalog (`fixes`) | **Working, tested** — source links and verification ideas for Deus Ex (2000) |
| Static REA analysis (`rea`) | **Working, tested** — PE + x86/x64, unverified candidates, JSON reports, reviewed-spec export |
| Frame-time profiling from MangoHud CSV | **Working, tested** — optional |
| A/B log comparison | **Working, tested** — optional |
| Per-function CPU sampling (`sample`) | **Working on Linux** — real `perf_event_open` self-CPU samples, no `sudo` |
| Decompilation | **Working for one function at a time** — real Ghidra headless output |
| Verify | **Byte comparison only** — runtime equivalence is not implemented |
| MCP server | **Working, tested** — stdio and HTTP, bounded responses |

There are **no measured speedups** for any game in this repository. The tool
does not fabricate frame-time numbers: `profile` explains what is missing when
no log is available, and `verify` never reports a changed binary as runtime-safe.

## Supported games

| Game | Status |
|------|--------|
| **Deus Ex (2000)** | Reference target: PE32/x86 detection, backup/revert, and Ghidra decompilation of the entry point verified against a real executable |
| Anything else | REA is not limited to a list. It scans any PE x86/x86-64 executable you are allowed to modify |

## Tests

```bash
cargo test
```

The default suite skips the real Ghidra checks; they need Ghidra, a matching
JDK, and a game binary.

The suite covers SHA-256 vectors, backup/restore round-trips, tampered and
truncated backups, symlink refusal, permission preservation, PE/ELF/Mach-O
detection, trampoline encoding, config parsing, verifier truthfulness, MangoHud
header and metric math, log discovery, A/B delta math, decompiler output
parsing, MCP transports and response caps, the real `perf_event_open` probe,
`/proc` map parsing, Ghidra function-map caching, and the REA scan → spec →
apply → revert flow, including refusal after a guarded byte changes.

Run the Ghidra test explicitly:

```bash
export JAVA_HOME="$HOME/.local/opt/jdk-25.0.5+8"
export GHIDRA_INSTALL_DIR="$HOME/.local/opt/ghidra_12.2_PUBLIC"
export GAME_OPT_TEST_BINARY="/path/to/your/game/DeusEx.exe"
cargo test --test cli_decompile \
  decompiles_a_real_binary_entry_point -- --ignored

# Windows x64 game and a sampled instruction VA from that same build
GAME_OPT_TEST_PE64="/path/to/Game.exe" GAME_OPT_TEST_SAMPLE_VA=0x1410E3F99 \
  cargo test --test cli_decompile focused_decompile_includes_real_sample -- --ignored
```

## Documentation

- [docs/rea.md](docs/rea.md) — the static analysis and patching contract
- [ARCHITECTURE.md](ARCHITECTURE.md) — modules and data flow
- [INSTALL.md](INSTALL.md) — build, Ghidra, sampling, platform notes
- [WORKFLOW.md](WORKFLOW.md) — how a scan becomes a reviewed patch
- [METRICS.md](METRICS.md) — optional measurement policy
- [ROADMAP.md](ROADMAP.md) — what is not built yet

## Legal

Personal use only, on games you own. No DRM circumvention, no asset
distribution, single-player only. See [LEGAL.md](LEGAL.md).

## License

MIT — see [LICENSE](LICENSE).
