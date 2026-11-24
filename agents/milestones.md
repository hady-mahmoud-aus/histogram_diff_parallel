# Milestones — Parallel File Version Management

Course requirements are in `references/project instructions.pdf` (§ numbers below). Checkboxes record main-agent decisions, not independent proof. Close a stage only when all applicable items pass; justify N/A items. Closed stages stay as one line.

## Closed

- [x] **Literature review** (§8).
- [x] **Serial implementation** (§10, §11): preprocessing, histogram, Myers fallback, compaction, hunks. Serial reference commit `450dd1c`. 9,211/9,211 Git 2.47.3 byte/exit matches; 240/240 ASan/UBSan runs (student-reported).
- [x] **OpenMP tasks, M3** (§11): commit `9f854dc`. 9,649/9,649 byte/exit matches; no task-parallel speedup demonstrated. Historical race attempt inconclusive; scoped follow-up passed in M4. Details in `EXPERIMENTS.md`.

- [x] **M4 — Inter-file Histogram Diff**: accepted (verified/measured, subagent directly run); best reported four-thread batch wall speedup 2.62×; race CI snapshot `fc1ad4e`; official code/evidence upload pending. See `EXPERIMENTS.md`.

## Open stages

### Week 9 — Baseline & protocol (§9)
- [ ] Document accessible inputs/datasets (manifest: source, revisions, paths, sizes, hashes).
- [ ] Document hardware/software environment and reproducible baseline results.
- [ ] Strong published baseline: propose N/A (Git is the reference; no published parallel histogram diff to reproduce). Needs approval.

### M5 — Serial directory synchronization (current; planned/not run)
- [ ] Define one-way synchronization contract, persistent file-version manifest, supported paths/types and error handling.
- [ ] Implement and verify serial scan, comparison, dry-run plan and synchronization against independent fixtures and byte-level tree checks.

### M6 — Parallel directory synchronization (planned/not run)
- [ ] Profile scan, hashing, comparison and transfer; approve bounded parallel design.
- [ ] Implement inter-file workers with dependency-safe operations and deterministic plans; verify against serial and independent fixtures.
- [ ] Verify repeatability, memory safety and race evidence; measure matched serial/parallel workloads.

### M7 — Scheduling and performance evaluation (planned/not run)
- [ ] Compare static/dynamic/guided scheduling where relevant; optimize only measured bottlenecks.
- [ ] Quantify scaling, efficiency, throughput, overhead, I/O limits and regressions; retain raw evidence.

### Week 12 — Demonstration & complete experiments (§12)
- [ ] Live parallel demonstration and correctness evidence; final race-gate disposition.
- [ ] Credible baselines, Git-hunk agreement (M3/M4), directory-sync correctness (M5/M6), ablations, final results.
- [ ] Times, speedup, efficiency, scaling, throughput; synchronization/utilization costs (or N/A).
- [ ] Profile before optimizing; quantify pre/post and regressions.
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

Delete each entry when resolved.

| Item | Needed to resolve |
|---|---|
| Upstream `xdiff` correspondence unaudited (literature `c514088…` vs Git 2.47.3 `a52a24e…`) | Audit, or keep the "no unrestricted equivalence" restriction |
| Historical 160 cases not established against C | Locate and run or formally retire them |
| M3 raw evidence not in repo (student holds archive) | Push it, or accept that M3 numbers are not reproducible from the repo |
| M4 code and evidence not in official repo | Upload `M4_final_code.zip` contents and preserve/publish `M4_final_evidence.zip`; record official commit |
| Committed `crlf` fixture is LF-normalized, so oracle scores 23/24 on a fresh clone | Add `.gitattributes` (`tests/fixtures/** -text`) and recommit fixtures |
| Main agent has not independently rerun any milestone | One oracle rerun and raw-data spot check before the paper |
