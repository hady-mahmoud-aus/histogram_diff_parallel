# From Intra-File to Inter-File Parallelism in File Version Management

- **Abstract:** Problem, two phases, findings.
- **I. Introduction:** Version comparison and parallelism granularity.
- **II. Background:** Histogram Diff, file versioning, synchronization, OpenMP.
- **III. Intra-file study:** Serial diff, recursive tasks, correctness and measured limitations.
- **IV. Transition:** Negative M3 results motivate coarser work; matched inter-file diff experiment isolates granularity.
- **V. Directory synchronization:** Whole-file versions, serial baseline, parallel design and correctness.
- **VI. Evaluation:** Matched baselines, scaling, scheduling, bottlenecks and limitations.
- **VII. Conclusion:** Lessons across both phases; future work.
- **References**

Each operation has its own equivalent serial baseline; do not compare unlike operations as speedup. M4 bridge accepted; directory synchronization results pending.
