## Manuscript Checklist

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
- [x] **References:** All 11 bibliography entries and citation keys
      resolved. No main project or external evidence repository citations.

## Final Manuscript Review

### Completed

- [x] Confirm final paper title: *Parallelization Granularity in
      File Version Management: From Histogram Diff to Directory
      Synchronization*.
- [x] Establish research novelty through comprehensive literature
      and existing implementation review (student-confirmed).
- [x] Complete and upload initial manuscript and bibliography.
- [x] Verify numerical consistency across the abstract, introduction,
      results, figures, tables and conclusion.
- [x] Verify implementation claims against source code.
- [x] Verify experimental configurations against benchmark scripts.
- [x] Verify extended synchronization results against original CI summaries.
- [x] Verify terminology, equations, citations and cross-references.
- [x] Correct numerical and editorial issues.
- [x] Resolve bibliography formatting warnings.
- [x] Improve table readability and remove visible hyperlink borders.
- [x] Verify IEEE formatting, column widths, figure readability,
      table placement and bibliography formatting.
- [x] Balance final-page columns.
- [x] Compile revised manuscript without errors, unresolved citations,
      unresolved cross-references or box warnings.
- [x] Render and visually inspect all nine pages.
- [x] Complete final academic proofreading.
- [x] Complete technical manuscript review.

### Remaining

- [ ] Upload final corrected manuscript files:
  - `paper/commands.tex`
  - `paper/main.tex`
  - `paper/text/results_discussion.tex`
- [ ] Confirm author names, affiliations and email addresses.
- [ ] Confirm instructor acceptance of novelty and published-baseline
      requirements.
- [ ] Confirm applicable submission page limit.
- [ ] Recompile final uploaded manuscript in Prism.
- [ ] Approve manuscript for submission.

## Final Review Record

The revised nine-page manuscript passed numerical, technical,
compilation and visual review. All 17 original manuscript files
were checked against repository Git blob hashes before local revision.

The final review corrected the mixed-binary serial IQR from 2.32 ms
to 2.34 ms, clarified experimental timing boundaries and task cutoff,
qualified the observed break-even behavior, improved table readability,
resolved bibliography URL wrapping, removed visible hyperlink borders
and balanced the final-page columns.

Historical M3, M5 and non-CI M4 performance measurements remain
report-derived. Extended M7 wall-time statistics were independently
audited from retained raw samples. See `EXPERIMENTS.md` for evidence
and provenance.

The official repository remains read-only to agents. Local corrections
require student upload before final submission.

## Writing and Evidence Requirements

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
- Respect IEEE column widths and formatting requirements.
- Cite verified academic literature and official technical sources.
- Do not cite the main project repository or external evidence repository.
- Retain reproducibility evidence separately from the manuscript.
- Do not introduce unverified measurements, references or claims.
- Do not remove reported numerical results without student approval.
- Return complete replacement LaTeX files in copyable code blocks.
- Return figures separately and reference them using `\input{...}`.
- Provide new BibTeX entries only when additional references are required.
- Specify repository-relative paths for all replacement files.
- Disclose compilation and verification limitations.
- Keep the manuscript checklist current.