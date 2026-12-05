# Experiments — Protocol and Results

## Protocol

**Diff oracle:** Git 2.47.3, `--no-index --no-ext-diff --histogram -U3`, indent heuristic off. The 24 fixtures (`tests/fixtures/`, `tests/git-oracle.json`) cover empty/identical, reorder/ties, repeats, whitespace, CRLF/EOF and 256–16,384-line edits. Preserve exact fixture bytes. Git self-check alone does not test C.

```sh
python3 -m tests.baseline check
python3 -m tests.baseline check --candidate /absolute/path/to/executable
python3 -m tests.baseline capture  # intentional regeneration only
```

Candidate: `OLD NEW`, hunks without file headers, exit 0/1. Sync oracle: `../directory_sync/test_sync.py` and component contract.

- Compare equivalent correct serial C vs OpenMP C; Git is a reference, not a speedup baseline.
- Vary size, edits, repetition, recursion balance, threads, cutoff; include real and small inputs. Sync: file count, size skew, changed fraction, cache/storage. Record dataset revisions, paths, selection, sizes, hashes.
- Primary time: M3 core (after preparation through flags/fallback, includes team setup/join, before compaction/output); M4 batch wall; M5–M7 CLI wall. Report secondary core/CLI or phase times; never sum worker times as wall time.
- ~3 warmups, ≥15 shuffled/interleaved measured runs/configuration; retain raw CSV/JSON; median/IQR. Speedup `Ts/Tp(n)`, efficiency `S(n)/n`, overhead `Tp(1)/Ts`, break-even at first faster workload. Intra-file gains must exceed zero-task IQR.
- Log machine, RAM, OS, compiler/flags, Git version, commit, hashes, commands, threads/cutoff, CPU quota/cores, SMT, `OMP_PROC_BIND`, `OMP_PLACES`, `OMP_WAIT_POLICY`, governor; label oversubscription.
- Profile first: diff preparation/index/anchor/recursion/fallback/output; sync scan/content/plan/apply/verify.

**Race gate:** fixed Clang/libomp/Archer, predeclared workloads, injected race detected, safe controls and application clean; repeat outputs at 1/2/4/8 threads.

## M3 results (student-reported; raw data not in repo)

Verified/measured, student-reported (`M3_summary`); student holds uninspected raw archive.

- **Correctness:** 9,649/9,649 byte/exit matches against Git 2.47.3 on 421 pairs, including 7,792 repeated OpenMP and 594 ASan/UBSan comparisons (not additive). Cutoffs 2/1,024 broadly, 64/1,000,000 focused.
- **Environment:** Linux x86-64 VM, AMD EPYC 9V74, four-CPU quota, 4 GiB, GCC 14.2.0, strict C11 `-O2`. Eight workloads × nine configurations (serial; OpenMP 1/2/4/8 threads at cutoffs 64/1,024), 3 warmups, 15 runs each, shuffled: 1,080 measured samples.
- **Result:** best core ratio 1.085× (2 threads, 4,096-line sparse edits, zero tasks). Best four-thread ratios 0.053–0.932×. One-thread ratios 0.511–0.957×. No task-creating configuration beat serial. No break-even found. Preparation 63.94 ms vs 1.96 ms core in one sample; anchor/index 93–99% of profiled core (Amdahl limit). Eight workers oversubscribe the quota.
- **Historical race attempt:** GCC/libgomp TSan task-descriptor warnings in 6/6 controls; LLVM 14 failed; LLVM 22 caught an injected race but warned on a safe control. Application-level Archer runs not done at M3; see M4 follow-up.
- **Limits:** historical 24+160 cases not run at M3; native Windows untested. Upstream audit tracked in `milestones.md`.

Older `benchmarks/results/`: exploratory Git CLI, five repetitions, startup/I/O included; below protocol.

## M4 results (accepted; verified/measured, subagent directly run)

- **Implementation:** quiet loader (`src/file.c`, `src/file.h`), `benchmarks/m4/batch.c`; serial/intra/static/dynamic modes; one team, private result slots, ordered frames. Exact M2/M3 reference blobs recovered; ancestry not checked.
- **Correctness:** 2,025 supported pairs + 3 error entries, 858 batch invocations, 289,146 pair checks; exact Git 2.47.3 hunks/status, repeats at 1/2/4/8 threads; 6,045 M2/M3/M4 primary CLI checks. ASan/UBSan clean in 88 batch runs (1,122 pair checks). All 24 committed historical pairs match fresh Git; 23/24 match stored oracle due to known LF-normalized CRLF fixture; independent CRLF passed.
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
- **Race:** fixed Clang/libomp/Archer 18.1.8, 9/9 injected-race and 9/9 safe controls passed; 240/240 application runs clean (8,460 exact pair comparisons), verified team/task counts. CI Ubuntu 24.04, EPYC 9V45, four logical CPUs; no CI timing pooled. [CI report](https://github.com/hady-mahmoud-aus/chatgpt_tester/blob/fc1ad4e58b844ef443c65f16ecf26c31c48cf535/m4/CI_REPORT.md), [successful run](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47507059318), as-run `fc1ad4e58b844ef443c65f16ecf26c31c48cf535`. Earlier failed tooling attempts retained.
- **Evidence:** `M4_final_code.zip`, `M4_final_evidence.zip` (subagent-reported). Main reviewed handoff/CI, not raw archive; official file presence confirmed (not tested-archive hash match).

## M5 results (accepted; verified/measured, subagent directly run)

- **Baseline:** `directory_sync/parsync.c` at `1b2acf1`, SHA-256 `1c0e8f9c1293baa3c9527556920719c46d7fffdbcd68f9adf2735b17838a1ee7` matched by main agent. Contract: `../directory_sync/README.md`.
- **Correctness:** 51 independent cases; 141 invocations each on strict GCC and Clang ASan/UBSan builds (282 total), all passed; failure preservation, exact tree equality and idempotence.
- **Measurement:** six synthetic workloads, 90 measured + 18 warmups, shuffled, equivalent destination recreated per run, independently checked. GCC 14.2.0 `-O2`, OpenSSL 3.5.7, Linux/EPYC 9V74 VM, four-CPU quota, 4 GiB, overlay storage, warm-biased cache. Wall median/IQR (ms):

| Files / changed | Median | IQR |
|---|---:|---:|
| 16 / 0 | 3.93 | 0.41 |
| 512 / 0 | 15.60 | 0.95 |
| 512 / 26 | 29.12 | 2.80 |
| 512 / 512 | 226.80 | 21.76 |
| 16 large / 4 | 27.48 | 2.64 |
| 128 mixed / 64 | 48.39 | 4.82 |

- **Profile:** apply 210.04 ms median for 512 changed files; content checks 13.17 ms for 16 large files; comparison/verification dominate unchanged trees, planning negligible. No speedup claim. No cold-cache, physical-disk, bind-mount-specific or native Windows validation.
- **Evidence:** `M5_final_code.zip`, `M5_final_evidence.zip` (subagent-reported; raw archive not inspected).

## M6 results (accepted; verified/measured, subagent directly run)

- **Correctness:** 5,676 CLI invocations passed (half ASan/UBSan), static/dynamic at 1/2/4/8 threads; deterministic plans/state against exact M5 baseline.
- **Race:** LLVM/libomp/Archer 18.1.8; 9/9 injected-race and 9/9 safe controls passed, 72/72 application runs clean. Earlier failed attempts retained.
- **Performance:** eight workloads × nine configurations; 216 warmups, 1,080 measured runs. Best four-thread wall speedup 2.43×; best eight-thread 2.97× (oversubscribed). Tiny workload regressed; one-thread relative time 0.96–1.08× serial. Four logical CPUs, exact quota unknown, warm-biased ext4, stable POSIX trees.
- **Evidence:** [CI 47513425630](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47513425630), `68805869b4540cbfd19c1f9a9a537ae60479bf8c`; correctness/race/benchmark jobs successful. `M6_final_code.zip`, `M6_final_evidence.zip` (subagent-reported). Main agent matched all ten `directory_sync/` file blobs (seven M6 files and three restored M5 files) to the tested CI snapshot.

## M7 results (accepted; verified/measured, subagent directly run)

- **Correctness:** preserved M5/M6 baselines; 22,560 oracle invocations in expanded strict/ASan/UBSan variant validation. LLVM/libomp/Archer 18.1.8: 468 application runs clean, 45/45 injected-race and 45/45 safe controls passed; scoped, not proof of race freedom.
- **Protocol:** ten synthetic workloads (up to 4,096 files, mixed binary sizes), static/dynamic/guided and chunk sweep, 1/2/4/8 threads, three stage ablations. 4,335 measured runs + 867 warmups (primary 2,685 + 537; candidate 1,650 + 330); 3/15 shuffled per configuration, independent tree/plan/state checks; no host pooling.
- **Results:** best four-thread speedup 2.34× (58.5% efficiency, 458.8 source MiB/s): 512 skewed files, half changed, dynamic, 167.974 → 71.789 ms (parallel IQR 2.907 ms). Best eight-thread 2.72× (oversubscribed), guided on 512 changed files. One-thread relative time 0.981–1.080×; observed unchanged small-file break-even between 16 and 512 files, not a precise threshold.
- **Profile/decision:** copy-only 1.91× on all-changed trees; content-only 1.28× on unchanged trees. Tiny-work/empty-copy bypass candidate improved target median 3.9% (4.137 → 3.975 ms), below 10% adoption threshold; no material regressions under subagent screening rule (not formal significance). Retain M6 unchanged; research variants only.
- **Limits:** Ubuntu CI, EPYC 7763, four logical CPUs, warm-biased ext4; exact quota unavailable. CPU utilization recorded, isolated synchronization cost not measured. Initial syntax failure corrected; failed evidence reported retained.
- **Evidence:** `M7_final_evidence.zip` (subagent-reported; raw archive not inspected). CI: [primary `fe922ad`](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47517072689), [candidate `49b9c8d`](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47517444163), [variant validation `3069c18`](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47517200828), [candidate race `69533af`](https://github.com/hady-mahmoud-aus/chatgpt_tester/actions/runs/47517552398). Main reviewed all successful CI runs, log spot checks, workflows and matching hashes for ten baseline files and four executed research scripts at official snapshot `e51d019`. Original full M7 brief not available during review.

## Evidence custody

Main-agent review has been documentary (handoffs, CI records/logs and repository hashes), not an independent execution or raw-data audit. Keep M3–M7 archives outside the disposable sandbox and supply the relevant raw files for paper figures. CI links are provenance, not permanent archival storage.
