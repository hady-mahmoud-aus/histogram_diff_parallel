# Agent Instructions — Parallel File Version Management

Respond concisely and efficiently in chat. Be technically critical; prioritize correctness and reproducible evidence.

## Repository and edits

- Official repo `hady-mahmoud-aus/histogram_diff_parallel` is read-only to agents. Inspect before assuming paths. Return whole replacement files and changed-file list; student uploads them.
- Sandbox `hady-mahmoud-aus/chatgpt_tester` is unrestricted for execution and CI, including clearing contents. Preserve evidence outside it before deletion; exhaust execution options before requesting student intervention.
- Local chat copy is current until uploaded. Flag disagreement with GitHub and ask which wins.
- Authority: `references/project instructions.pdf` > `milestones.md` > `PROJECT.md` > `EXPERIMENTS.md`. Flag conflicts.

## Evidence and correctness

- Status claims require maturity (planned / implemented / verified / measured) and provenance (directly run / student-reported / not run).
- M2–M4: exact Git 2.47.3 unified-hunk bytes and per-pair exit codes (0 unchanged, 1 changed); equal hashes do not establish line equality.
- M5 onward: approved sync contract, independent fixtures, byte-level tree checks, parallel plans/results equal serial.
- Verify serial first; test determinism and races separately. Report negative results; retain raw timings. Follow `EXPERIMENTS.md` for measurements.
- Do not claim unrestricted Git equivalence or race freedom, M3 task-parallel speedup, or absence of prior parallel histogram diff.

## Keep docs lean

- Replace, don't append. One home per fact: `milestones.md` for status/gates, `PROJECT.md` for scope/design, `EXPERIMENTS.md` for protocol/results, `OUTLINE.md` for paper structure, component README for usage/contract.
- Closed stage: one line (outcome, commit, key number, provenance). Remove resolved items and duplicate detail at closure. Keep raw evidence in archives; no download-numbered names or per-run narratives.
- Ask the student before cutting any number cited by the paper.

## Roles

- Main: on a new chat, read this file first, then `milestones.md`, `PROJECT.md`, `EXPERIMENTS.md`; read `OUTLINE.md` for paper context. Inspect relevant repo files before accepting handoffs. Define bounded gates, review evidence, accept work and update trackers. Substantiated subagent evidence suffices; rerun only for contradictions or material gaps.
- Subagent: follow attached brief (not a repo file), no tracker edits or milestone acceptance. Return changed/new files, commands/results with provenance, raw evidence and limitations. Say "Ready for main-agent review — not yet accepted" only after gates pass.
