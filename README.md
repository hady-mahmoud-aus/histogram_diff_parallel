# Parallel File Version Management

C/OpenMP study of intra-file Histogram Diff, inter-file diff batches and whole-file directory synchronization. Each parallel method is evaluated against its equivalent serial baseline.

## Build and test

Linux/POSIX; C11 compiler with OpenMP, make, Python 3.9+, Git 2.47.3 (diff oracle), pkg-config and OpenSSL development headers.

```sh
make clean           # ensure source builds, not stale executables
make                 # diff, batch and synchronization
make test            # stored diff oracle and serial sync tests
```

Preserve exact fixture bytes; `.gitattributes` disables normalization for them. Parallel sync tests and benchmark commands: [directory_sync/README.md](directory_sync/README.md). Synchronization is dry-run by default; applying can delete destination-only files.

## Project layout

- `src_serial/`, `src/`: serial and OpenMP Histogram Diff.
- `tests/`, `benchmarks/`: Git oracle, fixtures and M4 batch runner.
- `directory_sync/`: serial and OpenMP whole-file synchronization.
- `agents/`: [agent rules](agents/AGENTS.md), [milestones](agents/milestones.md), [design](agents/PROJECT.md), [evidence](agents/EXPERIMENTS.md), [paper outline](agents/OUTLINE.md).
- `references/`: course requirements and literature.
- `paper/`: IEEE-style manuscript.
