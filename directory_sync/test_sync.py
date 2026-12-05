#!/usr/bin/env python3
"""Independent Python byte/tree/manifest oracle; no implementation imports."""
import hashlib
import os
from pathlib import Path
import random
import resource
import signal
import stat
import subprocess
import sys
import tempfile

EXE = str(Path(sys.argv[1]).resolve())
COUNT = 0
CASES = 0


def snapshot(root):
    result = {}
    for base, dirs, files in os.walk(os.fsencode(root), followlinks=False):
        for name in dirs + files:
            p = os.path.join(base, name)
            rel = os.path.relpath(p, os.fsencode(root))
            mode = os.lstat(p).st_mode
            if stat.S_ISREG(mode):
                with open(p, 'rb') as f:
                    result[rel] = ('file', f.read())
            elif stat.S_ISDIR(mode):
                result[rel] = ('dir', None)
            elif stat.S_ISLNK(mode):
                result[rel] = ('link', os.readlink(p))
            else:
                result[rel] = ('special', stat.S_IFMT(mode))
    return result


def put(root, rel, data):
    p = os.path.join(os.fsencode(root), rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)


def mkdir(root, rel):
    os.makedirs(os.path.join(os.fsencode(root), rel), exist_ok=True)


def ids(tree):
    return {p: (len(data), hashlib.sha256(data).hexdigest())
            for p, (kind, data) in tree.items() if kind == 'file'}


def expected_state(s, d, tree):
    body = b'PARSYNC\t1\nS\t' + os.fsencode(s.resolve()).hex().encode() + b'\nD\t' + os.fsencode(d.resolve()).hex().encode() + b'\n'
    for p, (n, h) in sorted(ids(tree).items()):
        body += f'F\t{n}\t{h}\t{p.hex()}\n'.encode()
    return body + b'END\t' + hashlib.sha256(body).hexdigest().encode() + b'\n'


def expected_plan(s, d, prior):
    ops = []
    for p, (kind, data) in sorted(s.items()):
        op = ('skip' if p in d else 'mkdir') if kind == 'dir' else ('copy' if p not in d else 'skip' if d[p] == (kind, data) else 'update')
        ops.append((op, p))
    for p in sorted(d.keys() - s.keys(), reverse=True):
        ops.append(('rmdir' if d[p][0] == 'dir' else 'delete', p))
    current = ids(s)
    for p in sorted(current.keys() | prior.keys()):
        if p not in prior:
            ops.append(('version-new', p))
        elif p not in current:
            ops.append(('version-removed', p))
        elif current[p] != prior[p]:
            ops.append(('version-changed', p))
    return b''.join(f'{op}\t{p.hex()}\n'.encode() for op, p in ops)


def run(s, d, m, apply=False, code=0, limit=None, stdout=None):
    global COUNT
    cmd = [EXE, str(s), str(d), '--manifest', str(m)] + (['--apply'] if apply else [])
    def setlimit():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    r = subprocess.run(cmd, stdout=subprocess.PIPE if stdout is None else stdout,
                       stderr=subprocess.PIPE, preexec_fn=setlimit if limit is not None else None)
    COUNT += 1
    print(f'RUN {COUNT} {cmd!r} limit={limit} rc={r.returncode} stdout={r.stdout!r} stderr={r.stderr!r}', flush=True)
    assert r.returncode == code, r
    assert b'AddressSanitizer' not in r.stderr and b'LeakSanitizer' not in r.stderr and b'runtime error:' not in r.stderr, r
    return r.stdout


def state_bytes(m):
    return m.read_bytes() if m.is_file() else None


def stable_stat(p):
    if not p.exists():
        return None
    st = p.stat()
    return st.st_ino, st.st_mtime_ns, st.st_size


def good(s, d, m, prior):
    global CASES
    a, b = snapshot(s), snapshot(d)
    before, meta = state_bytes(m), stable_stat(m)
    want = expected_plan(a, b, prior)
    for _ in range(2):
        assert run(s, d, m) == want
        assert snapshot(s) == a and snapshot(d) == b and state_bytes(m) == before and stable_stat(m) == meta
    assert run(s, d, m, True) == want
    assert snapshot(s) == a and snapshot(d) == a and m.read_bytes() == expected_state(s, d, a)
    meta = stable_stat(m)
    file_meta = {p: stable_stat(Path(os.fsdecode(os.path.join(os.fsencode(d), p)))) for p in a}
    assert run(s, d, m, True) == expected_plan(a, a, ids(a))
    assert snapshot(s) == a and snapshot(d) == a and m.read_bytes() == expected_state(s, d, a)
    assert stable_stat(m) == meta
    assert file_meta == {p: stable_stat(Path(os.fsdecode(os.path.join(os.fsencode(d), p)))) for p in a}
    CASES += 1
    return ids(a)


def reject(s, d, m, actual_s=None, actual_d=None, actual_m=None):
    global CASES
    a, b, before = snapshot(s), snapshot(d), state_bytes(m)
    for apply in (False, True):
        run(actual_s or s, actual_d or d, actual_m or m, apply, code=1)
        assert snapshot(s) == a and snapshot(d) == b and state_bytes(m) == before
    CASES += 1


def main():
    global CASES
    with tempfile.TemporaryDirectory(prefix='m5-oracle-') as tmp:
        base = Path(tmp); s = base/'source'; d = base/'dest'; m = base/'state'; s.mkdir(); d.mkdir()
        prior = good(s, d, m, {})
        mkdir(s, b'empty/nested'); put(s, b'a/file', bytes(range(256))*513); put(s, b'zero', b''); put(s, b'newline\n\t \xff\\.bin', b'\0\xff\r\n'); put(s, b'prefix', b'abc'); put(s, b'prefix-', b'old'); mkdir(d, b'obsolete/sub'); put(d, b'obsolete/sub/old', b'extra')
        prior = good(s, d, m, prior)
        put(s, b'prefix', b'xyz'); (s/'prefix-').unlink(); put(s, b'a/new', b'added'); put(d, b'a/file', b'!'* (256*513)); put(d, b'diverged', b'junk'); (d/'zero').unlink()
        # Same length and same mtime are deliberately not equality evidence.
        os.utime(d/'prefix', ns=((s/'prefix').stat().st_atime_ns, (s/'prefix').stat().st_mtime_ns))
        prior = good(s, d, m, prior)
        put(d, b'prefix', b'bad'); prior = good(s, d, m, prior)
        data=(s/'a/file').read_bytes(); put(s,b'a/file',data[:-1]+bytes([data[-1]^1])); put(d,b'zero',b'not empty'); mkdir(s,b'only-directory'); prior=good(s,d,m,prior)
        (s/'only-directory').rmdir(); prior=good(s,d,m,prior)
        rng = random.Random(573)
        for i in range(12):
            for j in range(5):
                p = f'random/{rng.randrange(9)}'.encode()
                if rng.randrange(3) == 0:
                    Path(os.fsdecode(os.path.join(os.fsencode(s), p))).unlink(missing_ok=True)
                else:
                    put(s, p, rng.randbytes(rng.randrange(0, 2000)))
            put(d, f'extra/{i}'.encode(), rng.randbytes(17))
            prior = good(s, d, m, prior)
        # Valid manifest with canonical aliases.
        assert run(str(s)+'/./', str(d)+'/./', m) == expected_plan(snapshot(s), snapshot(d), prior)
        reject(s, d, m, actual_d=s); reject(s, d, m, actual_d=s/'a'); reject(s,d,m,actual_s=base); reject(s, d, m, actual_s=base/'absent'); reject(s, d, m, actual_s=s/'prefix'); reject(s, d, m, actual_m=d/'state'); reject(s, d, m, actual_m=base/'missing'/'state')
        (base/'other').mkdir(); reject(s, d, m, actual_d=base/'other')
        os.symlink(s, base/'alias'); reject(s, d, m, actual_d=base/'alias'); reject(s,d,m,actual_m=base/'alias'/'state')
        real = m.read_bytes()
        for bad in (b'', real[:-1], real+b'junk', real.replace(b'PARSYNC\t1', b'PARSYNC\t2'), real.replace(b'F\t3\t', b'F\t4\t', 1)):
            assert bad != real
            m.write_bytes(bad); reject(s, d, m)
        # Structurally invalid but recomputed checksum: parser must reject independently.
        lines = real.splitlines(keepends=True); header = b''.join(lines[:3]); recs = lines[3:-1]
        for bad_body in (header+b''.join(reversed(recs)), header+recs[0]+recs[0], header+b'F\t01\t'+b'0'*64+b'\t61\n', header+b'F\t0\t'+b'0'*64+b'\t2e2e2f61\n', header+b'F\t0\t'+b'0'*64+b'\t61\nF\t0\t'+b'0'*64+b'\t612f62\n'):
            m.write_bytes(bad_body+b'END\t'+hashlib.sha256(bad_body).hexdigest().encode()+b'\n'); reject(s,d,m)
        m.write_bytes(real)
        os.symlink(s/'prefix', base/'linkstate'); reject(s,d,m,actual_m=base/'linkstate')
        (base/'dirstate').mkdir(); reject(s,d,m,actual_m=base/'dirstate')
        for root in (s,d):
            os.symlink('missing',root/'link'); reject(s,d,m); (root/'link').unlink()
            os.mkfifo(root/'fifo'); reject(s,d,m); (root/'fifo').unlink()
        (s/'conflict').mkdir(); put(d,b'conflict',b'file'); reject(s,d,m); (s/'conflict').rmdir(); (d/'conflict').unlink()
        (d/'conflict').mkdir(); put(s,b'conflict',b'file'); reject(s,d,m); (d/'conflict').rmdir(); (s/'conflict').unlink()
        # Controlled copy failure and state-write failure, each preserving prior manifest.
        a,b,previous=snapshot(s),snapshot(d),m.read_bytes()
        put(s,b'zz-large',b'x'*10000); run(s,d,m,True,code=1,limit=128)
        assert snapshot(d)==b and m.read_bytes()==previous and not list(d.rglob('.parsync-*'))
        (s/'zz-large').unlink(); assert snapshot(s)==a
        put(s,b'zz-empty',b''); after=snapshot(s); run(s,d,m,True,code=1,limit=128)
        assert snapshot(d)==after and snapshot(s)==after and m.read_bytes()==previous and not list(base.glob('.parsync-*'))
        prior=good(s,d,m,prior); CASES+=2
        put(s,b'output-fail',b'new'); before=snapshot(d); state_before=m.read_bytes()
        with open('/dev/full','wb') as full:
            run(s,d,m,True,code=1,stdout=full)
        assert snapshot(d)==before and m.read_bytes()==state_before; CASES+=1
        good(s,d,m,prior)
        # Standalone invalid CLI exit code.
        r=subprocess.run([EXE],capture_output=True); assert r.returncode==2; print(f'CLI rc={r.returncode} stderr={r.stderr!r}')
    print(f'PASS cases={CASES} sync_invocations={COUNT} usage_invocations=1')


if __name__ == '__main__':
    main()
