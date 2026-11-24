#!/usr/bin/env python3
"""Reproducible Git Histogram Diff output oracle for text-file pairs.

This is a test harness, NOT a Histogram Diff implementation. Uses the installed
Git executable, records its version, and compares unified diff hunk bytes.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / 'tests' / 'fixtures'
BASELINE = ROOT / 'tests' / 'git-oracle.json'
GIT_ARGS = [
    'git', '-c', 'core.quotePath=false', '-c', 'diff.noprefix=false',
    'diff', '--no-index', '--histogram', '--no-color', '--no-ext-diff',
    '--no-textconv', '--no-renames', '--unified=3', '--'
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_pair(name: str, before: bytes, after: bytes) -> None:
    folder = FIXTURES / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'old.txt').write_bytes(before)
    (folder / 'new.txt').write_bytes(after)


def blob(lines: list[str], newline: str = '\n', final: bool = True) -> bytes:
    return (newline.join(lines) + (newline if final and lines else '')).encode('utf-8')


def generate_cases() -> int:
    cases: list[tuple[str, bytes, bytes]] = []
    a = blob(['header', 'alpha', 'beta', 'omega'])
    cases.extend([
        ('empty_both', b'', b''),
        ('empty_to_text', b'', a),
        ('text_to_empty', a, b''),
        ('identical', a, a),
        ('one_line_replacement', blob(['alpha','old','omega']), blob(['alpha','new','omega'])),
        ('insertion', a, blob(['header','alpha','INSERT','beta','omega'])),
        ('deletion', a, blob(['header','beta','omega'])),
        ('reorder', blob(['A','B','C','D','E']), blob(['A','D','E','B','C'])),
        ('tie_ambiguity', blob(['A','X','B','X','C','X','D']), blob(['A','X','C','X','B','X','D'])),
        ('many_repeats', blob(['{'] * 100 + ['unique old'] + ['}'] * 100), blob(['{'] * 100 + ['unique new'] + ['}'] * 100)),
        ('no_final_newline', blob(['alpha','beta'], final=False), blob(['alpha','gamma'], final=False)),
        ('newline_change', blob(['alpha','beta'], final=False), blob(['alpha','beta'], final=True)),
        ('crlf', blob(['alpha','beta'], newline='\r\n'), blob(['alpha','gamma'], newline='\r\n')),
        ('whitespace', blob(['header','a b','footer']), blob(['header','a  b','footer'])),
        ('multiple_hunks', blob([f'line {i}' for i in range(40)]), blob([f'new {i}' if i in (5, 35) else f'line {i}' for i in range(40)])),
        ('all_different', blob([f'a{i}' for i in range(100)]), blob([f'b{i}' for i in range(100)])),
    ])
    # Deterministic source-like inputs; both local and spread-out modifications.
    for n in (256, 4096, 16384):
        lines = [f'int function_{i}(void) {{ return {i}; }}' for i in range(n)]
        sparse = lines.copy()
        for i in range(32, n, max(1, n // 24)):
            sparse[i] = f'int function_{i}(void) {{ return {i + 100}; }}'
        cases.append((f'sparse_{n}', blob(lines), blob(sparse)))
        bulk = lines.copy()
        start, end = n // 3, 2 * n // 3
        bulk[start:end] = [f'int replacement_{i}(void) {{ return 0; }}' for i in range(start, end)]
        cases.append((f'bulk_{n}', blob(lines), blob(bulk)))
    # Repeated-line density without embedding non-text bytes.
    rng = random.Random(6942026)
    for alphabet in (4, 16):
        old = [f'token_{rng.randrange(alphabet)}' for _ in range(2048)]
        new = old.copy()
        for i in range(0, len(new), 70):
            new[i] = f'changed_{i}'
        cases.append((f'repeated_alphabet_{alphabet}', blob(old), blob(new)))
    for name, before, after in cases:
        write_pair(name, before, after)
    return len(cases)


def hunks(diff: bytes) -> bytes:
    """Keep only canonical unified hunk headers and contents, excluding path metadata.

    Hunk contents include diff body prefixes, context and missing-newline notes.
    This intentionally does not validate Git patch metadata or binary handling.
    """
    # One file pair per invocation: everything after the first unified hunk
    # header belongs to the patch body. Do not mistake removed text like
    # '--- heading' or added text like '+++ heading' for patch metadata.
    lines = diff.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(b'@@ '):
            return b''.join(lines[index:])
    return b''


def run_oracle(old: Path, new: Path) -> tuple[bytes, int]:
    env = os.environ.copy()
    for key in ('GIT_EXTERNAL_DIFF', 'GIT_DIFF_OPTS', 'GIT_CONFIG_PARAMETERS'):
        env.pop(key, None)
    env['GIT_CONFIG_NOSYSTEM'] = '1'
    env['GIT_CONFIG_GLOBAL'] = os.devnull
    env['GIT_ATTR_NOSYSTEM'] = '1'
    completed = subprocess.run(GIT_ARGS + [str(old), str(new)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env=env, cwd=ROOT, check=False)
    if completed.returncode not in (0, 1):
        raise RuntimeError(f'git diff failed ({completed.returncode}): {completed.stderr.decode(errors="replace")}')
    return hunks(completed.stdout), completed.returncode


def capture() -> None:
    total = generate_cases()
    version = subprocess.check_output(['git', '--version'], text=True).strip()
    records = []
    for folder in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
        old, new = folder / 'old.txt', folder / 'new.txt'
        output, status = run_oracle(old, new)
        records.append({
            'name': folder.name, 'old_sha256': sha(old.read_bytes()),
            'new_sha256': sha(new.read_bytes()),
            'hunk_sha256': sha(output),
            'hunks_base64': base64.b64encode(output).decode(),
            'reference_exit_code': status,
        })
    BASELINE.parent.mkdir(exist_ok=True)
    BASELINE.write_text(json.dumps({
        'purpose': 'hunk-level correctness oracle; NOT a serial reimplementation',
        'git_version': version, 'git_args': GIT_ARGS,
        'notes': 'Hunks only; patch metadata, options, environment and integrated Git behavior require additional tests.',
        'cases': records,
    }, indent=2) + '\n', encoding='utf8')
    print(f'Captured {len(records)} cases (generated {total}); Git reference: {version}')
    print(f'Oracle manifest: {BASELINE}')


def check(candidate: Path | None) -> int:
    if not BASELINE.exists():
        print('No oracle manifest: run capture first', file=sys.stderr)
        return 2
    manifest = json.loads(BASELINE.read_text(encoding='utf8'))
    failures = 0
    for case in manifest['cases']:
        folder = FIXTURES / case['name']
        old, new = folder / 'old.txt', folder / 'new.txt'
        if not old.exists() or not new.exists() or sha(old.read_bytes()) != case['old_sha256'] or sha(new.read_bytes()) != case['new_sha256']:
            print(f'FAIL {case["name"]}: fixture changed or missing')
            failures += 1
            continue
        expected = base64.b64decode(case['hunks_base64'])
        if candidate is None:
            actual, code = run_oracle(old, new)
        else:
            # Candidate contract (proposed, not implemented): program OLD NEW,
            # stdout = Git-style unified diff, exit = 0 (equal) or 1 (different).
            proc = subprocess.run([str(candidate), str(old), str(new)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            if proc.returncode not in (0, 1):
                print(f'FAIL {case["name"]}: candidate failed ({proc.returncode}): {proc.stderr.decode(errors="replace")[:200]}')
                failures += 1
                continue
            actual, code = hunks(proc.stdout), proc.returncode
        if actual != expected or code != case['reference_exit_code']:
            print(f'FAIL {case["name"]}: hunk or exit-status mismatch (expected {sha(expected)[:12]}, got {sha(actual)[:12]})')
            failures += 1
        else:
            print(f'PASS {case["name"]}')
    print(f'{len(manifest["cases"]) - failures}/{len(manifest["cases"])} cases passed')
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('capture', help='generate fixtures and capture installed-Git oracle')
    ck = sub.add_parser('check', help='check reference reproducibility or candidate against captured oracle')
    ck.add_argument('--candidate', type=Path, help='executable accepting OLD NEW and emitting a unified diff')
    ns = ap.parse_args()
    if ns.cmd == 'capture':
        capture()
        return 0
    return check(ns.candidate.resolve() if ns.candidate else None)


if __name__ == '__main__':
    raise SystemExit(main())
