#!/usr/bin/env python3
"""Recreate initial destination and manifest each trial; independent oracle outside timing."""
import csv, hashlib, json, os, platform, random, shutil, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from test_sync import snapshot, expected_state, expected_plan, ids
from test_m6 import configurations, env_for

def cmdtext(*cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return dict(command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr)

def optional(p):
    try: return Path(p).read_text()
    except OSError as e: return str(e)

def tree_id(tree):
    h=hashlib.sha256()
    for p,(kind,data) in sorted(tree.items()):
        h.update(len(p).to_bytes(4,'big')+p+kind.encode()+b'\0')
        if kind=='file': h.update(len(data).to_bytes(8,'big')+hashlib.sha256(data).digest())
    return h.hexdigest()

def main():
    serial,parallel=map(lambda x:str(Path(x).resolve()),sys.argv[1:3]); modes=configurations(serial,parallel); exe=serial; out=Path(sys.argv[3]); out.mkdir(parents=True,exist_ok=True)
    configs=[('tiny-unchanged',16,'small',0),('many-unchanged',512,'small',0),('many-sparse',512,'small',.05),('many-all',512,'small',1),('few-large',16,'large',.25),('mixed-half',128,'skewed',.5),('larger-many-half',2048,'small',.5),('larger-skew-half',512,'skewed',.5)]
    meta=dict(platform=platform.platform(),python=sys.version,cpu_count=os.cpu_count(),affinity=sorted(os.sched_getaffinity(0)),commands=[cmdtext('lscpu'),cmdtext('free','-b'),cmdtext('gcc','--version'),cmdtext('clang','--version'),cmdtext('pkg-config','--modversion','openssl'),cmdtext('openssl','version'),cmdtext('git','--version'),cmdtext('git','rev-parse','HEAD')],files={p:optional(p) for p in ['/etc/os-release','/proc/self/cgroup','/proc/self/mountinfo','/sys/fs/cgroup/cpu.max','/sys/fs/cgroup/cpu/cpu.cfs_quota_us','/sys/fs/cgroup/cpu/cpu.cfs_period_us','/sys/fs/cgroup/cpu,cpuacct/cpu.cfs_quota_us','/sys/fs/cgroup/cpu,cpuacct/cpu.cfs_period_us','/sys/fs/cgroup/memory/memory.limit_in_bytes','/sys/fs/cgroup/memory.max','/sys/fs/cgroup/cpuset.cpus.effective','/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor']},omp_env={k:os.environ.get(k) for k in ('OMP_PROC_BIND','OMP_PLACES','OMP_WAIT_POLICY')},exe_sha256=hashlib.sha256(Path(exe).read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).with_name('parsync.c').read_bytes()).hexdigest(),build='make CC=gcc CFLAGS=-O2; strict C11; OpenSSL EVP',cache='warm-biased: fixtures read/copied before each trial, no cache drop; fsync copied files and replaced manifest; shared virtual storage',seed=20261205,warmups_per_config=3,samples_per_config=15,configs=configs,modes=modes,parallel_exe_sha256=hashlib.sha256(Path(parallel).read_bytes()).hexdigest(),parallel_source_sha256=hashlib.sha256(Path(__file__).with_name('parsync_omp.c').read_bytes()).hexdigest(),per_worker='128 KiB buffers maximum; 2 file descriptors; additional bounded paths, stdio, EVP and runtime stacks',oversubscription='compare threads with affinity/quota; 8 exceeds 4 if runner has 4 logical CPUs')
    meta['effective_omp_env']={tag:{k:v for k,v in env_for(n,mode).items() if k.startswith('OMP_')} for tag,_,n,mode in modes}
    rng=random.Random(meta['seed']); rows=[]; cases={}; workloads={}
    with tempfile.TemporaryDirectory(prefix='m5-bench-') as tmp:
        base=Path(tmp);meta['filesystem']=cmdtext('df','-T',tmp)
        for name,count,dist,fraction in configs:
            root=base/name;root.mkdir();s=root/'source';d=root/'destination';template=root/'template';m=root/'state'
            for p in (s,d,template):p.mkdir()
            changed=set(rng.sample(range(count),round(count*fraction)))
            for i in range(count):
                size=1024 if dist=='small' else 1024*1024 if dist=='large' or i%16==0 else 2048
                p=Path(f'd{i%8:02d}')/f'f{i:04d}.bin';data=rng.randbytes(size)
                for target in (s,template):
                    (target/p).parent.mkdir(exist_ok=True);(target/p).write_bytes(data)
                if i in changed:(s/p).write_bytes(bytes([data[0]^1])+data[1:])
            (s/'empty').mkdir();(template/'empty').mkdir()
            before=snapshot(template);after=snapshot(s);oldids=ids(before);prior=expected_state(s,d,before);plan=expected_plan(after,before,oldids);final=expected_state(s,d,after)
            workloads[name]=dict(count=count,bytes=sum(len(data) for kind,data in after.values() if kind=='file'),distribution=dist,changed_files=len(changed),changed_fraction=len(changed)/count,changed_indices=sorted(changed),source_tree_sha256=tree_id(after),destination_initial_tree_sha256=tree_id(before),initial_manifest_sha256=hashlib.sha256(prior).hexdigest(),plan_sha256=hashlib.sha256(plan).hexdigest(),files=[dict(path_hex=p.hex(),size=n,source_sha256=h,destination_initial_sha256=oldids[p][1]) for p,(n,h) in sorted(ids(after).items())])
            cases[name]=(s,d,template,m,prior,plan,final,before,after)
        (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n');(out/'workloads.json').write_text(json.dumps(workloads,indent=2)+'\n')
        fields=['order','kind','rep','workload','configuration','threads','schedule','wall_s','scan','content','plan','apply','verify_commit','total','rc','plan_sha256','command','timing_stderr']
        with (out/'samples.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();order=0
            for kind,n in [('warmup',3),('measured',15)]:
                schedule=[(name,i,tag,exe,threads,mode) for name,*_ in configs for tag,exe,threads,mode in modes for i in range(n)];rng.shuffle(schedule)
                for name,rep,tag,exe,threads,mode in schedule:
                    s,d,template,m,prior,plan,final,before,after=cases[name]
                    shutil.rmtree(d);shutil.copytree(template,d);m.write_bytes(prior)
                    assert snapshot(d)==before and snapshot(s)==after
                    cmd=[exe,str(s),str(d),'--manifest',str(m),'--apply'];start=time.perf_counter_ns();r=subprocess.run(cmd,capture_output=True,env=env_for(threads,mode));wall=(time.perf_counter_ns()-start)/1e9
                    assert r.returncode==0 and r.stdout==plan,r
                    assert snapshot(s)==after and snapshot(d)==after and m.read_bytes()==final
                    line=r.stderr.decode().strip();assert line.startswith('TIMING '),line
                    phases=dict(kv.split('=') for kv in line.split()[1:]);assert set(phases)=={'scan','content','plan','apply','verify_commit','total'}
                    row=dict(order=order,kind=kind,rep=rep,workload=name,configuration=tag,threads=threads,schedule=mode,wall_s=wall,rc=r.returncode,plan_sha256=hashlib.sha256(r.stdout).hexdigest(),command=json.dumps(cmd),timing_stderr=line,**phases);writer.writerow(row);f.flush();rows.append(row);order+=1
                    print(f'{kind} {name} {tag} {rep} {wall:.6f}',flush=True)
    summary={}
    for name,*_ in configs:
        summary[name]={}
        for tag,_,threads,_ in modes:
            rr=[r for r in rows if r['workload']==name and r['configuration']==tag and r['kind']=='measured'];summary[name][tag]={}
            for metric in ('wall_s','scan','content','plan','apply','verify_commit','total'):
                v=[float(r[metric]) for r in rr];q=statistics.quantiles(v,n=4,method='inclusive');summary[name][tag][metric]=dict(median_ms=statistics.median(v)*1000,q1_ms=q[0]*1000,q3_ms=q[2]*1000,iqr_ms=(q[2]-q[0])*1000)
        baseline=summary[name]['serial']['wall_s']['median_ms']
        for tag,_,threads,_ in modes:
            item=summary[name][tag];ms=item['wall_s']['median_ms']
            item.update(speedup=baseline/ms,efficiency=baseline/ms/threads,relative_time=ms/baseline,source_MiB_per_s=workloads[name]['bytes']/1048576/(ms/1000))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(f'PASS warmups={sum(r["kind"]=="warmup" for r in rows)} measured={sum(r["kind"]=="measured" for r in rows)} independent_checks={len(rows)}')

if __name__=='__main__':main()
