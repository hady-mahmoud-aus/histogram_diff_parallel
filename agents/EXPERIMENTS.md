# Experiments — Protocol and Results

## Correctness oracle

Git **2.47.3** is the Histogram Diff behavioral authority. `tests/git-oracle.json` and `tests/fixtures/` hold 24 deterministic pairs (empty/identical, reorder/ties, repeats, whitespace, CRLF/EOF, 256–16,384-line edits). The Git self-check does not test C.

```bash
python3 -m tests.baseline check
python3 -m tests.baseline check --candidate /absolute/path/to/executable
python3 -m tests.baseline capture   # intentional regeneration only, then check
```

Candidate contract: `OLD NEW`, unified-hunk bytes without file headers, exit 0 unchanged / 1 changed. Git invocation: `--no-index --no-ext-diff --histogram -U3`, indent heuristic off. Tests do not cover binaries, Git integration or other options. Fixtures must keep their exact bytes; a line-ending rewrite breaks the `crlf` case. Directory sync has a separate contract: independent fixtures, deterministic plans and byte-exact source/destination trees after successful application.

## Measurement protocol

- **Workloads:** vary size, edit density, repetition, recursion balance, threads and cutoff; include small/slow cases and real-source pairs. For real data record repository, revisions, path, selection rule, sizes and hashes. For sync, also vary file count, file-size skew, changed fraction and cache/storage state.
- **Compare:** Git CLI (diff reference), serial C, OpenMP C. Only time equivalent, correct workloads. Sync speedup uses its own equivalent serial baseline.
- **Time boundaries:** M3 core primary (after preparation through change flags/fallback, before compaction/output; includes team setup/join), CLI secondary. M4 batch wall primary, core separately; M5–M7 end-to-end wall primary, phase times separately. Never sum worker times as elapsed time.
- **Runs:** ~3 warmups, ≥15 measured runs per configuration, interleaved or shuffled; keep raw CSV/JSON; report median + IQR.
- **Metrics:** speedup `S(n)=T_s/T_p(n)`, efficiency `E(n)=S(n)/n`, one-thread overhead `T_p(1)/T_s`, break-even at the smallest workload where `T_p(n)<T_s`. Git-versus-C is not speedup.
- **Log:** CPU/RAM/OS, compiler and flags, Git version where applicable, commit, input hashes, threads, cutoff, commands.
- **Environment controls:** record cgroup quota versus physical cores, SMT, `OMP_PROC_BIND`, `OMP_PLACES`, `OMP_WAIT_POLICY`, frequency governor. Do not run more threads than the quota allows without labeling it oversubscribed.
- **Null control:** an intra-file speedup claim must exceed the IQR of a zero-task configuration. M3's best result was a zero-task configuration, which is noise, not parallelism.
- **Profile before optimizing:** diff preparation, index, anchor, recursion/fallback, formatting; sync scan, hashing/comparison, planning, application and verification.

## Race-verification gate

Identical outputs and sanitizers do not prove race freedom. Predeclare a fixed Clang/libomp/Archer pairing and named workload set; require an injected race detected, safe controls clean and application runs clean. Validate outputs repeatedly at 1/2/4/8 threads. M4 passed for tested intra-file and inter-file batch modes; M6 requires separate application verification.

## M3 results (student-reported; raw data not in repo)

Reported by the subagent from `M3_summary`; the raw archive is held by the student and was never inspected by the main agent. Treat as unreproducible from the repo until pushed.

- **Correctness:** 9,649/9,649 byte/exit matches against Git 2.47.3 on 421 pairs, including 7,792 repeated OpenMP and 594 ASan/UBSan comparisons (not additive). Cutoffs 2/1,024 broadly, 64/1,000,000 focused.
- **Environment:** Linux x86-64 VM, AMD EPYC 9V74, four-CPU quota, 4 GiB, GCC 14.2.0, strict C11 `-O2`. Eight workloads × nine configurations (serial; OpenMP 1/2/4/8 threads at cutoffs 64/1,024), 3 warmups, 15 runs each, shuffled: 1,080 measured samples.
- **Result:** best core ratio 1.085× (2 threads, 4,096-line sparse edits, zero tasks). Best four-thread ratios 0.053–0.932×. One-thread ratios 0.511–0.957×. No task-creating configuration beat serial. No break-even found. Anchor search including index was 93–99% of profiled core. Eight workers oversubscribe the quota.
- **Historical race attempt:** GCC/libgomp TSan task-descriptor warnings in 6/6 controls; LLVM 14 failed; LLVM 22 caught an injected race but warned on a safe control. Application-level Archer runs not done at M3; see M4 follow-up.
- **Not established:** historical 24+160 cases against C at M3, native Windows execution, upstream `xdiff` correspondence.

An older Git CLI timing sample (five repetitions, exploratory, includes startup and I/O) is in `benchmarks/results/`. It is below the protocol's run count and is not a core timing.

## M4 results (accepted; verified/measured, subagent directly run)

- **Implementation:** quiet loader (`src/file.c`, `src/file.h`), `benchmarks/m4/batch.c`; equivalent serial, M3 intra-file and inter-file static/dynamic modes; one team, private result slots, ordered exact hunk/status frames; original CLI and algorithm unchanged. M2/M3 reference blobs recovered by exact hash; full ancestry check unavailable.
- **Correctness:** 2,025 supported pairs + 3 error entries, 858 batch invocations, 289,146 pair checks; exact Git 2.47.3 hunks/status, repeats at 1/2/4/8 threads; 6,045 M2/M3/M4 primary CLI checks. ASan/UBSan clean in 88 batch runs (1,122 pair checks). All 24 committed historical pairs match fresh Git; 23/24 match stored oracle due to known LF-normalized CRLF fixture; independent CRLF passed. Historical 160 still open.
- **Performance:** 3,630 measured runs, 726 warmups (3/15 shuffled per configuration); GCC 14.2.0, Debian 13.3, EPYC 9V74, four-CPU quota. Eight threads oversubscribed. Median wall speedups vs equivalent serial batch at four threads:

| Batch | Intra (64) | Static inter | Dynamic inter |
|---|---:|---:|---:|
| Uniform 1 | 0.72× | 0.70× | 0.68× |
| Uniform 100 | 0.41× | 1.32× | 1.37× |
| Uniform 1000 | 0.36× | 1.94× | 2.17× |
| Skewed 1000 | 0.48× | 1.20× | 2.55× |
| Real 100 | 0.61× | 1.56× | 1.64× |
| Task-positive 10 | 1.04× | 2.07× | 2.62× |

- **Interpretation:** parallel preparation provides main benefit; dynamic scheduling helps large/skewed batches, one-pair regressions. Primary inputs created zero M3 tasks; separately timed supplement created tasks at cutoffs 64/1024 and none at SIZE_MAX. No persuasive intra-file gain. Staged barriers increase peak memory; real samples low-diversity, warm-cache, include EOL changes. Inspect raw IQR before claiming statistical significance or precise break-even.
- **Race:** fixed Clang/libomp/Archer 18.1.8, 9/9 injected-race and 9/9 safe controls passed; 240/240 application runs clean (8,460 exact pair comparisons), verified team/task counts. CI Ubuntu 24.04, EPYC 9V45, four logical CPUs; no CI timing pooled. [CI report](https://github.com/hady-mahmoud-aus/chatgpt_tester/blob/main/m4/CI_REPORT.md), [successful run](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47507059318), as-run `fc1ad4e58b844ef443c65f16ecf26c31c48cf535`. Earlier failed tooling attempts retained. Scope limited to tested configurations, not universal race freedom.
- **Evidence:** `M4_final_code.zip`, `M4_final_evidence.zip` (reported retained by subagent; not inspected in full by main agent or uploaded to official repo). Main-agent review covered concise handoff and linked CI report; no independent rerun. Official commit pending.
