# Roadmap

What exists is listed in the README status table. This file is what does not
exist yet, in rough order of usefulness.

## Next

- **Two reproducible game wins.** Use repeated, matched replays to test one
  change at a time. Record frame-time tails, run-to-run variation, graphics
  settings, and any gameplay or stability tradeoffs. The
  [SuperTuxKart trial](docs/benchmark-supertuxkart.md) establishes the workflow;
  it does not count as a win.
- **Community fixes and measurement.** Expand the source-linked `fixes`
  catalog with symptom, version, and compatibility notes. Record repeated,
  matched captures before recommending a change for performance.
- **Control-flow awareness.** The linear sweep cannot tell code from data. A
  proper disassembly pass would cut false positives, at the cost of a much
  larger analyzer.
- **Richer manifests.** Record the candidate rule and the reason for each patch
  so a revert can explain what it is undoing.
- **Windows verification.** CI builds the Windows binaries; I have not run the
  patch/revert loop on a real Windows host yet.

## Later

- **Reversible game customization.** Once the performance workflow is proven,
  explore supported settings and game-specific changes for startup, camera,
  and visual preferences.
- **Runtime equivalence checks.** `verify` compares bytes today. Real behavioral
  verification needs a way to run the game deterministically, which this tool
  deliberately does not do.
- **Multi-run comparison.** `compare` treats one pair of logs as one sample.
  Run-to-run variance should be reported explicitly.
- **More REA candidate rules.** Add rules after establishing how to confirm code
  locations. Instruction semantics alone are insufficient.
- **GPU and off-CPU attribution.** The sampler sees self CPU time only.
  Frame-duration data from MangoHud stays a separate input.
- **Chunked backups.** Backups are full copies. Very large games would benefit
  from a content-addressed store.
- **Relocation support.** Patches are same-length by design, so nothing moves.
  Supporting code caves that move instructions is a much larger project.

## Explicitly out of scope

- Automatic "optimization" without evidence.
- Fabricated speedup numbers or placeholder percentages.
- DRM circumvention, anti-cheat bypass, or multiplayer targets.
- Distributing game assets or patched executables.
