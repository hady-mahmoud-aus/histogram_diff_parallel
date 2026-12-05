#!/usr/bin/env python3
"""Predeclared LLVM 18.1.8/Archer gate; no claims beyond exercised workloads."""
import os,re,subprocess,sys,tempfile,hashlib,json
from pathlib import Path
import test_sync as o
from test_m6 import env_for
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
lib=Path('/usr/lib/llvm-18/lib');clang='/usr/lib/llvm-18/bin/clang'
flags=['-std=c11','-Wall','-Wextra','-Wpedantic','-Werror','-O1','-g','-fsanitize=thread','-fno-omit-frame-pointer','-fopenmp']
for source,exe,extra in [('race_control.c','control',[]),('parsync_omp.c','app',['-lcrypto'])]:
    cmd=[clang,*flags,source,'-o',str(out/exe),*extra]
    subprocess.run(cmd,check=True)
(out/'toolchain.json').write_text(json.dumps({p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (clang,str(lib/'libomp.so'),str(lib/'libarcher.so'))},indent=2))
def run(tag,cmd,n,mode):
    env=env_for(n,mode);env.update(OMP_TOOL='enabled',OMP_TOOL_LIBRARIES=str(lib/'libarcher.so'),OMP_TOOL_VERBOSE_INIT='stderr',LD_LIBRARY_PATH=str(lib),ARCHER_OPTIONS='verbose=0',TSAN_OPTIONS='ignore_noninstrumented_modules=1:halt_on_error=1:exitcode=66',PARSYNC_REPORT_TEAMS='1')
    r=subprocess.run(cmd,env=env,capture_output=True)
    (out/f'{tag}.stdout').write_bytes(r.stdout);(out/f'{tag}.stderr').write_bytes(r.stderr)
    (out/f'{tag}.json').write_text(json.dumps(dict(cmd=list(map(str,cmd)),rc=r.returncode,threads=n,schedule=mode),indent=2))
    assert re.search(rb'Tool was started|OMPT.*(initialized|activated)|Archer.*(enabled|initialized)',r.stderr,re.I),(tag,r.stderr)
    return r
for n in (2,4,8):
    for rep in range(3):
        for inject in (0,1):
            tag=f'control-{n}-{rep}-{inject}';r=run(tag,[out/'control',str(inject),str(n)],n,'static')
            if inject:assert r.returncode==66 and b'data race' in r.stderr,(tag,r.stderr)
            else:assert r.returncode==0 and b'ThreadSanitizer:' not in r.stderr and f'actual={n}'.encode() in r.stdout,(tag,r.stderr)
        print('PASS controls',n,rep,flush=True)
# Named workloads: mixed initial copy/update/delete, same-size drift, unchanged;
# each mode/thread/repetition verified against independent byte-level oracle.
for mode in ('static','dynamic,1'):
    for n in (1,2,4,8):
        for rep in range(3):
            with tempfile.TemporaryDirectory() as t:
                root=Path(t);s=root/'s';d=root/'d';m=root/'state';s.mkdir();d.mkdir()
                for i in range(32):
                    o.put(s,f'sub/f{i}'.encode(),bytes([i])*((i+1)*4096))
                    if i%3==0:o.put(d,f'sub/f{i}'.encode(),b'!'*((i+1)*4096))
                o.put(d,b'obsolete/x',b'old');o.mkdir(s,b'empty')
                for workload in ('mixed','drift','unchanged'):
                    if workload=='drift':o.put(d,b'sub/f1',b'?'*8192)
                    a,b=o.snapshot(s),o.snapshot(d);prior=o.ids(a) if m.exists() else {}
                    tag=f'app-{mode}-{n}-{rep}-{workload}'
                    r=run(tag,[out/'app',s,d,'--manifest',m,'--apply'],n,mode)
                    assert r.returncode==0 and b'ThreadSanitizer:' not in r.stderr and b'WARNING: ' not in r.stderr,(tag,r.stderr)
                    for stage in ('content','apply','verify'):assert f'TEAM {stage}={n}\n'.encode() in r.stderr,(tag,r.stderr)
                    assert r.stdout==o.expected_plan(a,b,prior) and o.snapshot(s)==a and o.snapshot(d)==a and m.read_bytes()==o.expected_state(s,d,a),tag
                print('PASS app',mode,n,rep,flush=True)
print('PASS 9 injected races, 9 safe controls, 72 application runs',flush=True)
