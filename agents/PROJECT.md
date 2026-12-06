# Parallel File Version Management — Project Plan

COE 694-07 · Fall 2026. One C/OpenMP study of parallelization granularity: intra-file Histogram Diff → matched inter-file diff bridge → whole-file directory synchronization. The professor-directed pivot is student-reported. See `milestones.md` for status/course requirements, `EXPERIMENTS.md` for evidence, `OUTLINE.md` for the single paper.

## Scope

- Diff: whitespace-sensitive text, three context lines, Git-compatible deterministic hunks. Excludes binaries, other Git options and Git integration.
- Sync: arbitrary regular-file contents; local stable trees, one authoritative source, persistent version manifest. Contract: `../directory_sync/README.md`. Excludes bidirectional conflicts, historical restoration, networking and background monitoring.
- C/OpenMP backend; Python/Tkinter demonstration interface only; no CUDA/MPI. No new diff algorithm or novelty claim in the working plan. Preserve both phases in the same repository and paper.

## Design

**M2/M3:** Serial preparation → histogram index/anchor per region → recursive left/right diff (tasks above cutoff) → serial compaction/output. Preserve Git occurrence counts, tie/scan rules, extension, thresholds, fallback and compaction. Persistent team, `single`, one child task + one inline child, `taskgroup`; read-only inputs, private search state, disjoint flag writes, checked joins.

**M4:** Independent OLD/NEW pairs → serial diff within each inter-file worker → ordered results. No nested teams or algorithm changes. Distributes preparation and diff work. Supersedes the abandoned intra-region optimization.

**M5–M6:** Scan → content identity/comparison → deterministic plan → apply → verify → commit manifest. M6: parallel content checks, independent copies and final byte verification; serial traversal, topology, ordered plan, removals and state commit. Preserve M5 baseline and failure policy.

**M7:** Same-host M5/M6 comparison, stage ablations and scheduling; optimize only measured bottlenecks. Storage bandwidth, metadata cost and cheap comparisons may limit gains.

**M7.5:** Python/Tkinter desktop wrapper in `directory_sync/gui/`: select roots/state, serial or parallel mode, threads/schedule, preview decoded plan, confirm deletions explicitly, apply and report elapsed time/errors. Invoke existing CLI without a shell; keep UI responsive. No backend changes or GUI timing in benchmarks.# Parallel File Version Management — Project Plan

COE 694-07 · Fall 2026. One C/OpenMP study of parallelization granularity: intra-file Histogram Diff → matched inter-file diff bridge → whole-file directory synchronization. The professor-directed pivot is student-reported. See `milestones.md` for status/course requirements, `EXPERIMENTS.md` for evidence, `OUTLINE.md` for the single paper.

## Scope

- Diff: whitespace-sensitive text, three context lines, Git-compatible deterministic hunks. Excludes binaries, other Git options and Git integration.
- Sync: arbitrary regular-file contents; local stable trees, one authoritative source, persistent version manifest. Contract: `../directory_sync/README.md`. Excludes bidirectional conflicts, historical restoration, networking and background monitoring.
- C/OpenMP backend; Python/Tkinter demonstration interface only; no CUDA/MPI. No new diff algorithm or novelty claim in the working plan. Preserve both phases in the same repository and paper.

## Design

**M2/M3:** Serial preparation → histogram index/anchor per region → recursive left/right diff (tasks above cutoff) → serial compaction/output. Preserve Git occurrence counts, tie/scan rules, extension, thresholds, fallback and compaction. Persistent team, `single`, one child task + one inline child, `taskgroup`; read-only inputs, private search state, disjoint flag writes, checked joins.

**M4:** Independent OLD/NEW pairs → serial diff within each inter-file worker → ordered results. No nested teams or algorithm changes. Distributes preparation and diff work. Supersedes the abandoned intra-region optimization.

**M5–M6:** Scan → content identity/comparison → deterministic plan → apply → verify → commit manifest. M6: parallel content checks, independent copies and final byte verification; serial traversal, topology, ordered plan, removals and state commit. Preserve M5 baseline and failure policy.

**M7:** Same-host M5/M6 comparison, stage ablations and scheduling; optimize only measured bottlenecks. Storage bandwidth, metadata cost and cheap comparisons may limit gains.

**M7.5:** Python/Tkinter desktop wrapper in `directory_sync/gui/`: select roots/state, serial or parallel mode, threads/schedule, preview decoded plan, confirm deletions explicitly, apply and report elapsed time/errors. Invoke existing CLI without a shell; keep UI responsive. No backend changes or GUI timing in benchmarks.