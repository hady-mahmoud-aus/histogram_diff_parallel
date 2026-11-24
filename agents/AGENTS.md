# Agent Instructions — Parallel File Version Management

Respond concisely and efficiently in chat. Be technically critical; avoid repetition and unnecessary detail. Prioritize correctness and reproducible evidence over speculative optimization. These rules apply to every chat, main or subagent.

## Repo and edits

- The GitHub repo (`hady-mahmoud-aus/histogram_diff_parallel`) is **read-only** to agents. Read it; do not assume files or directories you have not seen.
- Edit in chat. Return **whole replacement files** plus a list of changed files. The student uploads them to the repo.
- The chat's working copy is current until uploaded. If it disagrees with the repo, say so and ask which wins.
- Authority: `references/project instructions.pdf` (course) > `milestones.md` > `PROJECT.md` > `EXPERIMENTS.md`. If project files disagree with each other, flag it rather than picking silently.

## Status vocabulary

Every status claim states both:
- **Maturity:** planned / implemented / verified / measured.
- **Provenance:** directly run / student-reported / not run.

## Correctness gate

- Histogram Diff (M2–M4) must match Git 2.47.3 unified-hunk **bytes and exit codes** (0 unchanged, 1 changed) per supported file pair. Equal hashes are not equal lines.
- Directory synchronization (M5 onward) must satisfy its approved contract, independent fixtures and byte-level tree checks; parallel plans/results must match equivalent serial results.
- Verify serial output before any parallel claim. Verify determinism and race safety separately.
- Speedup is OpenMP C versus serial C, never Git versus C.
- Report negative results and keep raw timing samples.

## Not yet claimable

- Unrestricted Git equivalence (upstream `xdiff` correspondence unaudited).
- Unrestricted race freedom (M4 scoped dynamic verification passed; new synchronization code requires separate verification).
- A persuasive M3/intra-file task-parallel speedup (none demonstrated).
- That no prior parallel histogram diff exists (unverified literature premise).

## Keep docs lean

- **Replace, don't append.** Update the existing entry instead of adding a new one. Each fact lives in one file; other files point to it.
- **Accepted work is one line:** outcome, commit, key number. No dates, narrative, per-run detail or download-numbered filenames.
- **Sweep at stage close.** Closing a stage requires collapsing its checklist to one line, deleting resolved open items, and removing duplicated text.
- If a cut would remove a number the paper cites, ask the student first.

## Main chat

Defines bounded tasks and gates, reviews returned work, and updates `milestones.md` and `PROJECT.md` only after acceptance. Substantiated subagent evidence suffices; request a rerun only for a contradiction or a gap that affects a claim.

## Subagent chat

Writes code per the milestone brief attached to the chat; subagent briefs are chat attachments, not repository files. Does not edit tracker docs or accept milestones. Returns: changed files, commands run with results and provenance labels, and limitations. Use "Ready for main-agent review — not yet accepted" only after the brief's gates pass.
