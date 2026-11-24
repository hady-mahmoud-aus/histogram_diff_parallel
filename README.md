# Parallel Git Histogram Diff

Standalone C/OpenMP implementation planned to parallelize **recursive subregions within one text-file comparison** while preserving Git-equivalent unified hunks. A Git external-diff adapter is planned; Git itself will not be patched.

## Quick start (existing oracle)

Requires Python **3.9+** and Git on `PATH`:

```bash
python3 -m tests.baseline check
```

Oracle reference: Git **2.47.3**. See [EXPERIMENTS.md](EXPERIMENTS.md) before regenerating fixtures. A C compiler with OpenMP support is required once the implementation exists.

## Project files

| Path | Purpose |
|---|---|
| [milestones.md](milestones.md) | Weekly course requirements and approvals |
| [PROJECT.md](PROJECT.md) | Scope, design, project-level progress |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Correctness, performance protocol, and evidence |
| [AGENTS.md](AGENTS.md) | Main/subagent workflow and verification gate |
| `src/` | Planned C implementation |
| `tests/` | Fixtures, oracle, checker |
| `benchmarks/` | Benchmark runner and raw results |
| `references/` | Course PDF, literature review, project definition |

**Implementation status:** consult [PROJECT.md](PROJECT.md#progress-tracker); do not assume the historical snapshot reflects newer chat work.
