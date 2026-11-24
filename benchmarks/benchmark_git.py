#!/usr/bin/env python3
"""Exploratory end-to-end CLI timings (NOT xdiff kernel timings)."""
from __future__ import annotations
import argparse
import csv
import json
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from tests.baseline import BASELINE, FIXTURES, run_oracle

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--cases', default='sparse_256,sparse_4096,sparse_16384,bulk_4096,bulk_16384,repeated_alphabet_4,tie_ambiguity')
    parser.add_argument('--out', type=Path, default=ROOT / 'benchmarks' / 'results' / 'git-cli-timings.csv')
    args = parser.parse_args()
    if args.repeats < 3:
        parser.error('--repeats should be at least 3')
    if not BASELINE.exists():
        parser.error('Missing oracle; run python3 -m tests.baseline capture first')
    manifest = json.loads(BASELINE.read_text())
    known = {c['name'] for c in manifest['cases']}
    wanted = [x.strip() for x in args.cases.split(',')]
    unknown = set(wanted) - known
    if unknown:
        parser.error(f'Unknown cases: {sorted(unknown)}')
    rows = []
    for name in wanted:
        folder = FIXTURES / name
        # Warm up command and file caches once. Do not include warmup time.
        run_oracle(folder / 'old.txt', folder / 'new.txt')
        times = []
        for _ in range(args.repeats):
            start = time.perf_counter_ns()
            run_oracle(folder / 'old.txt', folder / 'new.txt')
            times.append((time.perf_counter_ns() - start) / 1e6)
        row = {
            'case': name,
            'old_bytes': (folder / 'old.txt').stat().st_size,
            'new_bytes': (folder / 'new.txt').stat().st_size,
            'samples': args.repeats,
            'median_cli_ms': round(statistics.median(times), 4),
            'min_cli_ms': round(min(times), 4),
            'max_cli_ms': round(max(times), 4),
        }
        print(f'{name:24} median {row["median_cli_ms"]:9.4f} ms, n={args.repeats}')
        rows.append(row)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', newline='', encoding='utf8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    metadata = {
        'git_version': manifest['git_version'],
        'date_utc': datetime.now(timezone.utc).isoformat(),
        'system': platform.platform(),
        'python': platform.python_version(),
        'timing_scope': 'end-to-end subprocess CLI latency, includes process startup, file I/O, and diff formatting; exploratory',
        'warmup': 'one call before measurements',
        'repeats': args.repeats,
        'case_names': wanted,
    }
    args.out.with_suffix('.metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(f'Saved: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
