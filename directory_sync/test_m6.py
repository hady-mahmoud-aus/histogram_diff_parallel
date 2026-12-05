#!/usr/bin/env python3
"""M5 independent oracle plus deterministic M6 stress and failure checks."""
import concurrent.futures, json, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path
import test_sync as o

def configurations(serial, parallel):
    return [('serial',serial,1,'static')]+[(f'{mode}-{n}',parallel,n,mode if mode=='static' else 'dynamic,1') for mode in ('static','dynamic') for n in (1,2,4,8)]

def env_for(n,mode):
    return dict(os.environ,OMP_NUM_THREADS=str(n),OMP_SCHEDULE=mode,OMP_DYNAMIC='FALSE',OMP_MAX_ACTIVE_LEVELS='1',OMP_THREAD_LIMIT='8',OMP_PROC_BIND='FALSE',OMP_WAIT_POLICY='PASSIVE')

def stress():
    with tempfile.TemporaryDirectory(prefix='m6-stress-') as tmp:
        root=Path(tmp);s=root/'source';d=root/'dest';m=root/'state';s.mkdir();d.mkdir()
        rng=random.Random(601)
        for i in range(256):
            o.put(s,f'wide/f{i:04}'.encode(),rng.randbytes(1024*1024 if i%31==0 else i%1024))
        o.put(s,b'/'.join([b'd']*100+[b'file']),b'deep')
        o.put(s,b'line\n\t \xff\\',b'unusual')
        for i in range(24):
            o.put(s,f'.parsync-{i:06x}'.encode(),bytes([i])*64)
        o.put(d,b'.parsync-000018',b'obsolete temp-shaped name')
        prior=o.good(s,d,m,{})
        # Source-linked destination path must be replaced, not written through.
        (d/'wide/f0000').unlink();os.link(s/'wide/f0001',d/'wide/f0000')
        for i in range(1,256):
            if i%5==0:(s/f'wide/f{i:04}').unlink()
            elif i%3==0:o.put(s,f'wide/f{i:04}'.encode(),b'changed'*i)
        for i in range(40):o.put(s,f'new/f{i}'.encode(),b'new')
        prior=o.good(s,d,m,prior)
        before=o.snapshot(s);state=m.read_bytes()
        for i in range(12):o.put(s,f'fail/f{i}'.encode(),b'x'*16384)
        o.put(d,b'obsolete',b'keep on failed copy')
        expected_source=o.snapshot(s)
        o.run(s,d,m,True,code=1,limit=128)
        assert o.state_bytes(m)==state and o.snapshot(s)==expected_source and expected_source!=before
        assert (d/'obsolete').read_bytes()==b'keep on failed copy'
        assert all(os.fsencode(p.relative_to(d)) in expected_source for p in d.rglob('.parsync-*'))
        assert not list(root.glob('.parsync-*'))
        o.good(s,d,m,prior)
    print('PASS stress',flush=True)

def direct_crosscheck(serial,parallel,out):
    """Same canonical root pair: exact serial and parallel output/state bytes."""
    with tempfile.TemporaryDirectory(prefix='m6-crosscheck-') as tmp:
        root=Path(tmp);s=root/'source';d=root/'dest';template=root/'template';m=root/'state'
        for p in (s,d,template):p.mkdir()
        for i in range(48):
            o.put(s,f'sub/f{i}'.encode(),bytes([i])*8192)
            if i%3==0:o.put(template,f'sub/f{i}'.encode(),b'!'*8192)
        o.put(template,b'obsolete/file',b'old')
        o.mkdir(s,b'empty')
        before=o.snapshot(template);after=o.snapshot(s)
        prior=o.expected_state(s,d,before);expected=o.expected_state(s,d,after)
        reference=None
        for tag,exe,n,mode in configurations(serial,parallel):
            shutil.rmtree(d);shutil.copytree(template,d);m.write_bytes(prior)
            records=[]
            for apply in (False,True,True):
                cmd=[exe,str(s),str(d),'--manifest',str(m)]+(['--apply'] if apply else [])
                prior_tree=o.snapshot(d);prior_state=m.read_bytes()
                r=subprocess.run(cmd,env=env_for(n,mode),capture_output=True)
                assert r.returncode==0 and b'AddressSanitizer' not in r.stderr and b'runtime error:' not in r.stderr
                assert r.stdout==o.expected_plan(after,prior_tree,o.ids(before if prior_state==prior else after))
                assert o.snapshot(s)==after
                assert o.snapshot(d)==(after if apply else prior_tree)
                assert m.read_bytes()==(expected if apply else prior_state)
                records.append((r.returncode,r.stdout,m.read_bytes()))
                with (out/'crosscheck.log').open('a') as f:print(tag,cmd,r.returncode,repr(r.stdout),repr(m.read_bytes()),repr(r.stderr),file=f)
            if reference is None:reference=records
            else:assert records==reference
    print('PASS direct same-root serial equivalence (27 invocations)',flush=True)

def main():
    serial,parallel=map(lambda x:str(Path(x).resolve()),sys.argv[1:3]);out=Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
    for tag,exe,n,mode in configurations(serial,parallel):
        for rep in range(2):
            env=env_for(n,mode)
            for script,args in [('test_sync.py',[exe]),('test_m6.py',[exe,'--stress'])]:
                log=out/f'{tag}-{rep}-{script}.log'
                with log.open('wb') as f:
                    p=subprocess.run([sys.executable,script,*args],env=env,stdout=f,stderr=subprocess.STDOUT)
                assert p.returncode==0,(log,p.returncode)
            print('PASS',tag,rep,flush=True)
    direct_crosscheck(serial,parallel,out)
    # Independent root pairs running concurrently, not concurrent mutation of a pair.
    def independent(i):
        exe=parallel
        p=subprocess.run([sys.executable,'test_m6.py',exe,'--stress'],env=env_for(4,'dynamic,1'),capture_output=True)
        (out/f'concurrent-{i}.log').write_bytes(p.stdout+p.stderr)
        assert p.returncode==0
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(independent,range(3)))
    print('PASS concurrent independent pairs',flush=True)
if __name__=='__main__':
    if len(sys.argv)>2 and sys.argv[2]=='--stress':stress()
    else:main()
