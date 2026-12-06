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
- [x] **M7.5 — Desktop interface**: `a12c813` (reviewed official snapshot), CI `4e58faa`; 4/4 Tk suites, 51 real CLI invocations (verified, subagent directly run; main reviewed code, CI and hashes).
- [x] **Independent reproducibility audit**: CI `0bed80f`; clean build, 120/120 exact Git comparisons, serial/parallel synchronization suites and M7 raw-statistics verification passed (main-agent executed via CI); see `EXPERIMENTS.md`.

## Remaining deliverables

### M8 / Week 13 — Paper & reproducibility (§§9, 12–13; current)
- [ ] Complete the IEEE-style manuscript; track sections in `OUTLINE.md`.
- [ ] Document datasets, environment, matched baselines, validation, metrics, scheduling, ablations, figures and limitations using `EXPERIMENTS.md`.
- [ ] Finalize reproducibility package: code revisions, build/run instructions, inputs, scripts, environment and evidence provenance.

### Week 14 — Presentation (§14)
- [ ] Present motivation, gap, method, parallel strategy, results, limitations and future work; demonstrate the parallel application.

### Course-wide sign-off (§§2, 4–5, 9, 15–16)
- [ ] Confirm course disposition of the published-baseline and domain-specific novelty requirements with the instructor. Git 2.47.3 is the correctness reference; matched serial C is the speedup baseline. The professor-directed pivot is student-reported.
- [ ] Demonstrate each member's substantial contribution and understanding of the problem, innovation, evidence and parallel benefit.
