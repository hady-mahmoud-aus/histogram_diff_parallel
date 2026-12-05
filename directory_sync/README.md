# Directory synchronization

One-way C11/POSIX synchronization of regular files and directories. `parsync` is the unchanged M5 serial baseline; `parsync-omp` uses the same CLI and output format.

## Build and use

Requires a C11 compiler with OpenMP, make, pkg-config, OpenSSL headers and Python 3.9+ for tests.

```sh
make
./parsync SOURCE DESTINATION --manifest STATE
OMP_NUM_THREADS=4 OMP_SCHEDULE=dynamic,1 ./parsync-omp SOURCE DESTINATION --manifest STATE --apply
```

Without `--apply`, only print the plan. **Apply deletes destination-only entries.** Both roots and the state parent must exist; roots must be disjoint and state external to both. Missing state means first run. Exit 0 = success, 1 = failure, 2 = invalid CLI. Plans use stdout; diagnostics/timing use stderr.

OpenMP defaults to one thread and static scheduling; set `OMP_NUM_THREADS` and `OMP_SCHEDULE=static` or `dynamic,1`. No nested or dynamic teams. `PARSYNC_REPORT_TEAMS=1` prints actual team sizes (0 for empty loops).

## Contract

- Mirror raw POSIX paths, regular-file bytes and directories (including empty ones). Excludes metadata, hard-link topology, sparse allocation, history, networking, bidirectional sync and rename inference. New files/directories use 0600/0700 subject to umask; unchanged entries stay in place. Reads may change atime and unlinking changes link counts.
- Stable, nonhostile trees/state only. Reject symlinks, special entries, overlapping roots, aliased directory identities/state parent, type conflicts and invalid manifests before mutation. Parent aliases resolve via realpath; mount aliases not independently tested. Limit: 4095 bytes for supplied/canonical/relative/joined/temporary paths; 128 components.
- Plan: operation, tab, lowercase hex relative path, LF. Ascending source paths (mkdir/copy/update/skip), descending obsolete paths (delete/rmdir), ascending version events (version-new/changed/removed). Version events compare source with prior state, not destination.
- SHA-256 identifies versions; same-size files are compared byte-for-byte. Parallelize content checks, copy/update and final byte checks only; traversal, topology, plan, deletion and manifest commit stay serial. O(entries + path bytes) shared memory, up to 128 KiB streaming buffers and two file descriptors per worker, plus bounded path/stdio/EVP/runtime overhead.
- Copy via same-directory temporary file, checked I/O, fsync and atomic rename; never write through hard links. Join and check workers before dependent stages. Verify structure and all bytes before atomic state publication; unchanged state stays untouched. Failure preserves prior state but may leave partial destination changes; no whole-tree atomicity or crash durability. Forced termination may leave temporaries.

## Manifest v1

ASCII, LF-terminated; lowercase hex paths; records sorted by decoded path.

```text
PARSYNC<TAB>1
S<TAB>hex-canonical-source-root
D<TAB>hex-canonical-destination-root
F<TAB>decimal-byte-size<TAB>64-lowercase-hex-SHA256<TAB>hex-relative-path
END<TAB>SHA256-of-all-preceding-lines-including-LF
```

Current regular files only. Reject noncanonical/malformed records, duplicates, ordering or file-ancestor conflicts, invalid sizes, root mismatch, truncation, trailing data and checksum mismatch. Footer detects corruption, not tampering. Manifest never substitutes for destination comparison.

## Evaluation

```sh
make test
python3 test_m6.py ./parsync ./parsync-omp evidence/tests
make sanitize parsync-omp-san CC=gcc LDFLAGS=-no-pie
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 python3 test_m6.py ./parsync-san ./parsync-omp-san evidence/sanitizer
python3 race_m6.py evidence/race  # LLVM/libomp/Archer 18.1.8
python3 benchmark_m6.py ./parsync ./parsync-omp evidence/benchmark
```

M5 scripts remain available. Primary metric: CLI wall time; stderr reports scan/content/plan/apply/verify_commit/total seconds. Protocol and results: `../agents/EXPERIMENTS.md`.
