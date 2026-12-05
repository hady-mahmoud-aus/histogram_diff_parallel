# M7 experiments

M5/M6 remain unchanged. Candidate rejected; ablations are research-only.

Requires Linux, Python 3.9+, GCC/OpenMP and OpenSSL headers. Run the archived CI workflows in `M7_final_evidence.zip` → `M7_research_source.zip` for exact build, test and benchmark commands.

Regenerate tables from the extracted raw evidence ZIPs:

```sh
python3 m7/analyze_m7.py M7_primary.zip M7_candidate.zip analysis
```

Do not pool host timings.
