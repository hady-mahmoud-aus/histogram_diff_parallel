# Milestones — Parallel File Version Management

Course: `references/project instructions.pdf` (§ references). Checkboxes are main-agent decisions, not independent proof; justify N/A gates.

## Closed

- [x] **Literature review** (§8).
- [x] **Serial implementation** (§10, §11): commit `450dd1c`; 9,211/9,211 Git 2.47.3 byte/exit matches; 240/240 ASan/UBSan runs (student-reported).
- [x] **OpenMP tasks, M3** (§11): `9f854dc`; 9,649/9,649 matches, no demonstrated task speedup (student-reported); see `EXPERIMENTS.md`.
- [x] **M4 — Inter-file Histogram Diff**: `55b9dc6` (official files), `fc1ad4e` (race CI); best four-thread batch wall speedup 2.62× (verified/measured, subagent directly run).
- [x] **M5 — Serial directory synchronization**: `1b2acf1`; 282 strict/sanitizer invocations passed (verified/measured, subagent directly run).
- [x] **M6 — Parallel directory synchronization**: `0c36150` (M6 files), CI `6880586`; best four-thread wall speedup 2.43× (verified/measured, subagent directly run).
- [x] **M7 — Scheduling and performance evaluation**: `e51d019` (reviewed official snapshot), primary CI `fe922ad`; best four-thread wall speedup 2.34×; M6 retained (verified/measured, subagent directly run; main reviewed CI logs and hashes).

## Open stages

### Week 9 — Baseline & protocol (§9)
- [ ] Document accessible inputs/datasets (manifest: source, revisions, paths, sizes, hashes).
- [ ] Document hardware/software environment and reproducible baseline results.
- [ ] Strong published baseline: propose N/A (Git is the reference; no published parallel histogram diff to reproduce). Needs approval.

### M7.5 — Desktop interface (current; planned/not run)
- [ ] Issue a bounded GUI brief; verify preview, deletion confirmation, serial/parallel apply, errors and responsive UI on supported POSIX systems.

### Week 12 — Demonstration & complete experiments (§12)
- [ ] Live parallel demonstration and correctness evidence; final race-gate disposition.
- [ ] Credible baselines, Git-hunk agreement (M3/M4), directory-sync correctness (M5/M6), ablations, final results.
- [ ] Times, speedup, efficiency, scaling, throughput; synchronization/utilization costs (or N/A).
- [ ] Profile-led pre/post comparison and regressions (M7).
- [ ] Final figures, tables, interpretation draft.

### M8 / Week 13 — Paper & reproducibility (§13)
- [ ] Single IEEE-style paper linking intra-file results, inter-file bridge and directory synchronization; see `OUTLINE.md`.
- [ ] Suitable comparisons and statistics; report course novelty requirement disposition separately (see course-wide sign-off).
- [ ] Reproducibility package: code, versions, build/run instructions, inputs, scripts, environment.
- [ ] Every result traces to code, configuration and raw evidence.

### Week 14 — Presentation (§14)
- [ ] Motivation, gap, method, parallel strategy, results, limitations, future work.

### Course-wide sign-off (§§2, 4–5, 15–16)
- [ ] Domain-specific novelty, not OpenMP alone: student reports professor-directed pivot; no separate novelty study planned, formal waiver/disposition not independently verified.
- [ ] Decomposition, dependencies, granularity, load balance, synchronization and bottlenecks explained.
- [ ] Correctness, novelty and performance supported beyond speedup alone.
- [ ] Substantial contribution from every member; can answer problem, innovation, evidence, parallel benefit.

## Open items

| Item | Needed to resolve |
|---|---|
| Upstream `xdiff` correspondence unaudited (literature `c514088…` vs Git 2.47.3 `a52a24e…`) | Audit, or keep the "no unrestricted equivalence" restriction |
| Historical 160 cases not established against C | Locate and run or formally retire them |
| M3 raw evidence not in repo (student holds archive) | Push it, or accept that M3 numbers are not reproducible from the repo |
| M4 tested-source correspondence and raw evidence | Three changed files committed in `55b9dc6`; match against tested archive and preserve/publish raw evidence |
| Committed `crlf` fixture is LF-normalized, so oracle scores 23/24 on a fresh clone | Add `.gitattributes` (`tests/fixtures/** -text`) and recommit fixtures |
| M5–M7 evidence archives not in official repo | Preserve/publish raw evidence |
| Independent main-agent verification | One oracle rerun and raw-data spot check before the paper; root Makefile build not independently exercised |
