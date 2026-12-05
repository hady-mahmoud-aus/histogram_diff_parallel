#!/usr/bin/env python3
"""Recreate initial destination and manifest each trial; independent oracle outside timing."""
import csv, hashlib, json, os, platform, random, shutil, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from test_sync import snapshot, expected_state, expected_plan, ids
from test_m6 import configurations, env_for
import resource, re

def m7_modes(serial, parallel):
    modes = configurations(serial, parallel)
    modes += [(f'guided-{n}',parallel,n,'guided,1') for n in (1,2,4,8)]
    modes += [(f'{mode}{chunk}-4',parallel,4,f'{mode},{chunk}') for mode,chunk in [('static',8),('dynamic',4),('dynamic',16),('guided',8)]]
    modes += [(f'{stage}-4',str(Path(parallel).with_name('parsync-'+stage)),4,'dynamic,1') for stage in ('content','copy','verify')]
    return modes

def eligible(name,tag):
    return tag not in ('content-4','copy-4','verify-4') or name in ('many-unchanged','many-all','larger-skew-half')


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
    serial,parallel=map(lambda x:str(Path(x).resolve()),sys.argv[1:3]); modes=m7_modes(serial,parallel); exe=serial; out=Path(sys.argv[3]); out.mkdir(parents=True,exist_ok=True)
    configs=[('tiny-unchanged',16,'small',0),('many-unchanged',512,'small',0),('many-sparse',512,'small',.05),('many-all',512,'small',1),('few-large',16,'large',.25),('mixed-half',128,'skewed',.5),('larger-many-half',2048,'small',.5),('larger-skew-half',512,'skewed',.5),('filecount-4096-sparse',4096,'small',.05),('binary-mixed',128,'binary',.5)]
    meta=dict(platform=platform.platform(),python=sys.version,cpu_count=os.cpu_count(),affinity=sorted(os.sched_getaffinity(0)),commands=[cmdtext('lscpu'),cmdtext('free','-b'),cmdtext('gcc','--version'),cmdtext('clang','--version'),cmdtext('pkg-config','--modversion','openssl'),cmdtext('openssl','version'),cmdtext('git','--version'),cmdtext('git','rev-parse','HEAD')],files={p:optional(p) for p in ['/etc/os-release','/proc/self/cgroup','/proc/self/mountinfo','/sys/fs/cgroup/cpu.max','/sys/fs/cgroup/cpu/cpu.cfs_quota_us','/sys/fs/cgroup/cpu/cpu.cfs_period_us','/sys/fs/cgroup/cpu,cpuacct/cpu.cfs_quota_us','/sys/fs/cgroup/cpu,cpuacct/cpu.cfs_period_us','/sys/fs/cgroup/memory/memory.limit_in_bytes','/sys/fs/cgroup/memory.max','/sys/fs/cgroup/cpuset.cpus.effective','/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor']},omp_env={k:os.environ.get(k) for k in ('OMP_PROC_BIND','OMP_PLACES','OMP_WAIT_POLICY')},exe_sha256=hashlib.sha256(Path(exe).read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).with_name('parsync.c').read_bytes()).hexdigest(),build='make CC=gcc CFLAGS=-O2; strict C11; OpenSSL EVP',cache='warm-biased: fixtures read/copied before each trial, no cache drop; fsync copied files and replaced manifest; shared virtual storage',seed=20261205,warmups_per_config=3,samples_per_config=15,configs=configs,modes=modes,parallel_exe_sha256=hashlib.sha256(Path(parallel).read_bytes()).hexdigest(),parallel_source_sha256=hashlib.sha256(Path(__file__).with_name('parsync_omp.c').read_bytes()).hexdigest(),per_worker='128 KiB buffers maximum; 2 file descriptors; additional bounded paths, stdio, EVP and runtime stacks',oversubscription='compare threads with affinity/quota; 8 exceeds 4 if runner has 4 logical CPUs')
    meta['variant_executable_sha256']={tag:hashlib.sha256(Path(exe).read_bytes()).hexdigest() for tag,exe,_,_ in modes}
    meta['fd_limit']=resource.getrlimit(resource.RLIMIT_NOFILE)
    meta['utilization']='child user+system CPU seconds / CLI wall / requested threads; includes serial stages and runtime, not barrier-specific time'
    meta['synchronization']='No isolated barrier measurement: stage timings include team setup, scheduling, join, and work; exact barrier costs cannot be inferred.'
    meta['chunk_rationale']='At four threads compare static block vs static,8; dynamic,1 vs 4 and 16; guided,1 vs 8 to trade dispatch cost for skew balance.'
    meta['effective_omp_env']={tag:{k:v for k,v in env_for(n,mode).items() if k.startswith('OMP_')} for tag,_,n,mode in modes}
    rng=random.Random(meta['seed']); rows=[]; cases={}; workloads={}
    with tempfile.TemporaryDirectory(prefix='m5-bench-') as tmp:
        base=Path(tmp);meta['filesystem']=cmdtext('df','-T',tmp)
        for name,count,dist,fraction in configs:
            root=base/name;root.mkdir();s=root/'source';d=root/'destination';template=root/'template';m=root/'state'
            for p in (s,d,template):p.mkdir()
            changed=set(rng.sample(range(count),round(count*fraction)))
            for i in range(count):
                size=(0,1,127,4096,65537,262144,1048576)[i%7] if dist=='binary' else 1024 if dist=='small' else 1024*1024 if dist=='large' or i%16==0 else 2048
                p=Path(f'd{i%8:02d}')/f'f{i:04d}.bin';data=rng.randbytes(size)
                for target in (s,template):
                    (target/p).parent.mkdir(exist_ok=True);(target/p).write_bytes(data)
                if i in changed:(s/p).write_bytes((bytes([data[0]^1])+data[1:] if data else b'\x00\xff'))
            (s/'empty').mkdir();(template/'empty').mkdir()
            before=snapshot(template);after=snapshot(s);oldids=ids(before);prior=expected_state(s,d,before);plan=expected_plan(after,before,oldids);final=expected_state(s,d,after)
            workloads[name]=dict(count=count,bytes=sum(len(data) for kind,data in after.values() if kind=='file'),distribution=dist,changed_files=len(changed),changed_fraction=len(changed)/count,changed_indices=sorted(changed),source_tree_sha256=tree_id(after),destination_initial_tree_sha256=tree_id(before),initial_manifest_sha256=hashlib.sha256(prior).hexdigest(),plan_sha256=hashlib.sha256(plan).hexdigest(),files=[dict(path_hex=p.hex(),size=n,source_sha256=h,destination_initial_sha256=oldids[p][1]) for p,(n,h) in sorted(ids(after).items())])
            cases[name]=(s,d,template,m,prior,plan,final,before,after)
        (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n');(out/'workloads.json').write_text(json.dumps(workloads,indent=2)+'\n')
        fields=['order','kind','rep','workload','configuration','threads','schedule','wall_s','scan','content','plan','apply','verify_commit','total','rc','plan_sha256','command','timing_stderr','team_content','team_apply','team_verify','cpu_s','utilization','state_sha256']
        with (out/'samples.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();order=0
            for kind,n in [('warmup',3),('measured',15)]:
                schedule=[(name,i,tag,exe,threads,mode) for name,*_ in configs for tag,exe,threads,mode in modes if eligible(name,tag) for i in range(n)];rng.shuffle(schedule)
                for name,rep,tag,exe,threads,mode in schedule:
                    s,d,template,m,prior,plan,final,before,after=cases[name]
                    shutil.rmtree(d);shutil.copytree(template,d);m.write_bytes(prior)
                    assert snapshot(d)==before and snapshot(s)==after
                    cmd=[exe,str(s),str(d),'--manifest',str(m),'--apply'];usage0=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter_ns();r=subprocess.run(cmd,capture_output=True,env=dict(env_for(threads,mode),PARSYNC_REPORT_TEAMS='1'));wall=(time.perf_counter_ns()-start)/1e9;usage1=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=usage1.ru_utime+usage1.ru_stime-usage0.ru_utime-usage0.ru_stime
                    assert r.returncode==0 and r.stdout==plan,r
                    assert snapshot(s)==after and snapshot(d)==after and m.read_bytes()==final
                    stderr=r.stderr.decode().strip();line=next(x for x in stderr.splitlines() if x.startswith('TIMING '));teams=dict(re.findall(r'^TEAM (\w+)=(\d+)$',stderr,re.M));expected={'content':threads,'apply':threads,'verify':threads} if tag!='serial' else {}; active={'content-4':'content','copy-4':'apply','verify-4':'verify'}.get(tag);expected={k:(1 if active and k!=active else v) for k,v in expected.items()};assert {k:int(v) for k,v in teams.items()}==expected,(tag,teams,expected)
                    phases=dict(kv.split('=') for kv in line.split()[1:]);assert set(phases)=={'scan','content','plan','apply','verify_commit','total'}
                    row=dict(order=order,kind=kind,rep=rep,workload=name,configuration=tag,threads=threads,schedule=mode,wall_s=wall,rc=r.returncode,plan_sha256=hashlib.sha256(r.stdout).hexdigest(),command=json.dumps(cmd),timing_stderr=stderr,team_content=teams.get('content',1),team_apply=teams.get('apply',1),team_verify=teams.get('verify',1),cpu_s=cpu,utilization=cpu/wall/threads,state_sha256=hashlib.sha256(m.read_bytes()).hexdigest(),**phases);writer.writerow(row);f.flush();rows.append(row);order+=1
                    print(f'{kind} {name} {tag} {rep} {wall:.6f}',flush=True)
    summary={}
    for name,*_ in configs:
        summary[name]={}
        for tag,_,threads,_ in modes:
            if not eligible(name,tag):continue
            rr=[r for r in rows if r['workload']==name and r['configuration']==tag and r['kind']=='measured'];summary[name][tag]={}
            for metric in ('wall_s','scan','content','plan','apply','verify_commit','total'):
                v=[float(r[metric]) for r in rr];q=statistics.quantiles(v,n=4,method='inclusive');summary[name][tag][metric]=dict(median_ms=statistics.median(v)*1000,q1_ms=q[0]*1000,q3_ms=q[2]*1000,iqr_ms=(q[2]-q[0])*1000)
        baseline=summary[name]['serial']['wall_s']['median_ms']
        for tag,_,threads,_ in modes:
            if not eligible(name,tag):continue
            item=summary[name][tag];ms=item['wall_s']['median_ms']
            item.update(speedup=baseline/ms,efficiency=baseline/ms/threads,relative_time=ms/baseline,source_MiB_per_s=workloads[name]['bytes']/1048576/(ms/1000),files_per_s=workloads[name]['count']/(ms/1000),median_cpu_utilization=statistics.median(float(r['utilization']) for r in rows if r['workload']==name and r['configuration']==tag and r['kind']=='measured'))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with (out/'paper_table.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['workload','configuration','wall_ms','IQR_ms','speedup','efficiency','relative_time','MiB_s','files_s','CPU_utilization','scan_ms','content_ms','plan_ms','apply_ms','verify_commit_ms'])
        for name,group in summary.items():
            for tag,item in group.items():
                writer.writerow([name,tag,item['wall_s']['median_ms'],item['wall_s']['iqr_ms'],item['speedup'],item['efficiency'],item['relative_time'],item['source_MiB_per_s'],item['files_per_s'],item['median_cpu_utilization']]+[item[k]['median_ms'] for k in ('scan','content','plan','apply','verify_commit')])
    print(f'PASS warmups={sum(r["kind"]=="warmup" for r in rows)} measured={sum(r["kind"]=="measured" for r in rows)} independent_checks={len(rows)}')

if __name__=='__main__':main()
