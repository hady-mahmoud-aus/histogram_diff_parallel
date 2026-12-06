## Manuscript checklist

Check off each section or subsection when its manuscript text is complete
and reviewed. Sections may be completed in any order.

- [x] **Abstract:** Problem, research gap, methodology, principal findings and conclusions.
- [x] **Keywords:** Histogram Diff, OpenMP, parallel computing, file synchronization, task granularity.
- [x] **I. Introduction**
  - [x] Motivation and problem statement
  - [x] Research gap and objectives
  - [x] Novelty and contributions
- [x] **II. Background and Related Work**
  - [x] A. File comparison and version management
  - [x] B. Histogram Diff algorithm
  - [x] C. Existing parallel approaches and research gap
  - [x] D. OpenMP parallelization strategies
- [x] **III. Intra-File Parallelization**
  - [x] A. Serial Histogram Diff implementation
  - [x] B. Recursive task decomposition
  - [x] C. Dependencies, synchronization and task granularity
- [x] **IV. Inter-File Parallelization**
  - [x] A. Motivation for coarser-grained parallelism
  - [x] B. Independent file-pair decomposition
  - [x] C. Work distribution and scheduling
  - [x] D. Deterministic result collection
- [x] **V. Parallel Directory Synchronization**
  - [x] A. System requirements and architecture
  - [x] B. File comparison and version tracking
  - [x] C. Serial synchronization baseline
  - [x] D. OpenMP parallelization strategy
  - [x] E. Synchronization, correctness and failure handling
  - [x] F. Desktop interface
- [x] **VI. Experimental Setup**
  - [x] A. Hardware and software environment
  - [x] B. Datasets and workloads
  - [x] C. Baselines and experimental configurations
  - [x] D. Correctness and race testing
  - [x] E. Performance metrics and measurement protocol
- [x] **VII. Results and Discussion**
  - [x] A. Correctness validation
  - [x] B. Intra-file performance and bottlenecks
  - [x] C. Inter-file performance
  - [x] D. Directory synchronization performance
  - [x] E. Scheduling and load balancing
  - [x] F. Stage ablation and optimization
  - [x] G. Comparative analysis of parallelization granularity
  - [x] H. Limitations and threats to validity
- [x] **VIII. Conclusion and Future Work**
  - [x] Summary of contributions and findings
  - [x] Lessons on parallelization granularity
  - [x] Future research directions
- [x] **References:** Bibliography corrections supplied; all 11 remaining
      citation keys resolved by static inspection. No project repository
      or external evidence repository citations.

## Final manuscript review

- [x] Confirm final paper title: Parallelization Granularity in
      File Version Management: From Histogram Diff to Directory
      Synchronization.
- [x] Establish research novelty through an extensive literature
      and existing implementation review (student-confirmed).
- [ ] Upload completed manuscript sections and corrected bibliography.
- [ ] Verify numerical consistency across the abstract, introduction,
      results, figures, tables and conclusion.
- [ ] Confirm instructor disposition of novelty and
      published-baseline requirements.
- [ ] Compile complete manuscript without citation,
      cross-reference or LaTeX errors.
- [ ] Verify IEEE formatting, column widths, figure readability,
      table placement and bibliography formatting.
- [ ] Complete final academic proofreading.
- [ ] Approve manuscript for submission.

## Writing and evidence requirements

- Maintain academic conciseness and consistent terminology.
- Verify implementation claims against source code.
- Preserve measured results, negative findings and evidence provenance.
- Distinguish correctness validation from general correctness guarantees.
- Distinguish measured performance from theoretical expectations.
- Use matched serial C implementations as performance baselines.
- Use Git 2.47.3 as the restricted diff correctness reference.
- Keep methodology and results separate.
- Qualify novelty claims with "to the best of our knowledge."
- Restrict novelty to recursive intra-file Histogram Diff parallelization;
  do not claim novelty for Histogram Diff itself, inter-file parallelism
  or parallel directory synchronization.
- Include equations and figures only when academically useful.
- Cite verified academic literature and official technical sources.
- Do not cite the main project repository or external evidence repository.
- Retain reproducibility evidence separately from the manuscript.