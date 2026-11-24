# Parallel File Version Management — Project Plan

**Course:** COE 694-07 · Fall 2026. Progress lives in `milestones.md`, evidence and protocol in `EXPERIMENTS.md`.

## Objective and scope

One experimental study of parallelization granularity in file version management using C/OpenMP. The student reports that the professor requested a shift toward inter-file synchronization after M3 showed no task-parallel speedup. Preserve the initial investigation, use the accepted inter-file differencing bridge (M4), then extend to format-independent, whole-file directory synchronization (M5–M7). No new diff algorithm or research novelty claim is required by the revised working plan; course sign-off remains tracked in `milestones.md`.

| Area | Design |
|---|---|
| Phase 1 — M2/M3 | Serial and recursive-task Histogram Diff; supported text and Git-compatible hunks |
| Bridge — M4 | Batch independent text-file pairs; serial, intra-file and inter-file modes |
| Phase 2 — M5/M6 | One-way directory synchronization; persistent manifest, whole-file versions, dry-run plan, parallel file work |
| M7 | Profile-led scheduling and performance evaluation |
| M8 | One paper and demonstration (`OUTLINE.md`) |
| References | Git 2.47.3; serial Histogram Diff `450dd1c`; task-only `9f854dc`; equivalent serial directory sync baseline to be implemented |

Histogram Diff supports whitespace-sensitive text, three context lines and deterministic hunks; other Git options, binaries and Git integration remain excluded. Directory sync supports arbitrary regular-file contents; initially local, stable input trees and one authoritative source. Bidirectional conflicts, historical content restoration, networking, GUI and background monitoring are outside the initial scope. CUDA/MPI excluded.

## Phase 1 processing design

```text
Read/classify lines (serial)
  → per-region histogram index and anchor (serial per region)
  → diff independent left/right regions (OpenMP tasks above cutoff)
  → join; compact and emit unified hunks (serial)
```

Match Git's occurrence counts, scan/tie rules, anchor extension, thresholds, partitioning, fallback and compaction; use exact equality beyond hashes. Parallel tasks need read-only inputs, private search state, disjoint flag writes and joined, error-checked completion. Phase 1 uses a persistent team, `single`, one explicit child task plus one inline child, and `taskgroup`.

## Revised processing design

M4: manifest of independent OLD/NEW pairs → existing per-file diff (serial within each inter-file worker) → ordered results. No nested teams or algorithm changes. Inter-file scheduling distributes preparation and diff work; results in `EXPERIMENTS.md`.

M5–M7: scan trees → determine file identities and version changes → deterministic synchronization plan → dependency-safe application → commit manifest after successful verification. Profile before selecting parallel stages. Exact synchronization semantics and failure policy require an M5 brief before implementation.

## ID map

M2 serial (`450dd1c`) → M3 intra-file tasks (`9f854dc`) → M4 inter-file diff → M5 serial sync → M6 parallel sync → M7 evaluation → M8 paper/demo. M4 accepted (verified/measured, subagent directly run); M5 current, M5–M8 planned/not run. Prior intra-region optimization is superseded, not completed.

## Risks

- **Amdahl bound.** In one sample, preparation took 63.94 ms against 1.96 ms core, and anchor search including index was 93–99% of profiled core. Even perfect core parallelism barely moves end-to-end time. Report core and end-to-end separately; inter-file processing can also distribute preparation. These profile numbers are student-reported.
- **Phase 1 result is negative.** No task-creating configuration beat serial (student-reported, measured). Preserve the result; M4 demonstrated batch-level benefit on tested workloads only.
- **Phase 2 bottlenecks.** Storage bandwidth, metadata operations and cheap version comparisons can limit speedup. Compare each phase against its own equivalent serial baseline, never different operations.
- **Source correspondence.** The literature used Git `c514088…`; behavior was tested against Git 2.47.3 (`a52a24e…`). Exact `xdiff/` correspondence is unaudited.
- **Literature premise.** "No prior parallel histogram diff" is unverified.
