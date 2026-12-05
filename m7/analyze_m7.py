#!/usr/bin/env python3
"""Audit one host's raw M7 samples and emit paper-ready, matched summaries.

Usage: python3 analyze_m7.py primary.zip candidate.zip output_dir
Do not pool hosts; compare each candidate with the M6 reference in its own run.
"""
import collections
import csv
import io
import json
import statistics
import sys
import zipfile
from pathlib import Path

STAGES = ('scan', 'content', 'plan', 'apply', 'verify_commit', 'total')

def load(path):
    with zipfile.ZipFile(path) as z:
        def read(name):
            matches = [p for p in z.namelist() if p == 'benchmark/' + name]
            assert len(matches) == 1, (path, name, matches)
            return z.read(matches[0]).decode()
        raw = list(csv.DictReader(io.StringIO(read('samples.csv'))))
        workload = json.loads(read('workloads.json'))
        env = json.loads(read('environment.json'))
        summary = json.loads(read('summary.json'))
    groups = collections.defaultdict(list)
    for r in raw:
        assert int(r['rc']) == 0
        assert r['plan_sha256'] == workload[r['workload']]['plan_sha256']
        assert float(r['wall_s']) > 0
        assert all(float(r[k]) >= 0 for k in STAGES)
        groups[(r['workload'], r['configuration'])].append(r)
    assert [int(r['order']) for r in raw] == list(range(len(raw)))
    for w, cfgs in summary.items():
        assert set(cfgs) == {c for ww,c in groups if ww==w}
        assert len({r['state_sha256'] for r in raw if r['workload']==w}) == 1
        for cfg, item in cfgs.items():
            rows = groups[w,cfg]
            assert collections.Counter(r['kind'] for r in rows) == {'warmup':3, 'measured':15}, (w,cfg)
            for kind,n in [('warmup',3),('measured',15)]:
                assert sorted(int(r['rep']) for r in rows if r['kind']==kind) == list(range(n))
            for metric in ('wall_s',)+STAGES:
                vals = [float(r[metric])*1000 for r in rows if r['kind']=='measured']
                q=statistics.quantiles(vals,n=4,method='inclusive')
                assert abs(statistics.median(vals)-item[metric]['median_ms']) < 1e-8
                assert abs((q[2]-q[0])-item[metric]['iqr_ms']) < 1e-8
    assert len(raw) == 18*len(groups)
    return raw,workload,env,summary

def fmt(x): return f'{x:.3f}'

def median(d): return d['wall_s']['median_ms']

def q1(d): return d['wall_s']['q1_ms']

def q3(d): return d['wall_s']['q3_ms']

def table(path,rows):
    with path.open('w',newline='') as f:
        writer=csv.writer(f); writer.writerows(rows)

def main(primary,candidate,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    p,pw,pe,ps=load(primary); c,cw,ce,cs=load(candidate)
    assert set(pw)==set(cw) and all(pw[w]['source_tree_sha256']==cw[w]['source_tree_sha256'] and pw[w]['destination_initial_tree_sha256']==cw[w]['destination_initial_tree_sha256'] for w in pw)
    assert pe['source_sha256']==ce['source_sha256']=='1c0e8f9c1293baa3c9527556920719c46d7fffdbcd68f9adf2735b17838a1ee7'
    assert pe['parallel_source_sha256']==ce['parallel_source_sha256']
    assert len(p)==3222 and len(c)==1980
    hdr=['workload','files','changed','serial_ms','serial_IQR_ms','threads','best_schedule','parallel_ms','parallel_IQR_ms','speedup','efficiency','source_MiB_s','files_s','utilization']
    rows=[hdr]
    for w,g in ps.items():
        for n in (1,2,4,8):
            opts=[k for k in g if k.endswith(f'-{n}') and not k.startswith(('content-','copy-','verify-'))]
            best=min(opts,key=lambda k:median(g[k]));v=g[best]
            rows.append([w,pw[w]['count'],pw[w]['changed_files'],fmt(median(g['serial'])),fmt(g['serial']['wall_s']['iqr_ms']),n,best,fmt(median(v)),fmt(v['wall_s']['iqr_ms']),fmt(v['speedup']),fmt(v['efficiency']),fmt(v['source_MiB_per_s']),fmt(v['files_per_s']),fmt(v['median_cpu_utilization'])])
    table(out/'best_schedules.csv',rows)
    ab=[['workload','mode','wall_ms','IQR_ms','speedup']+list(STAGES)]
    for w in ('many-unchanged','many-all','larger-skew-half'):
        for k in ('serial','content-4','copy-4','verify-4','dynamic-4'):
            v=ps[w][k];ab.append([w,k,fmt(median(v)),fmt(v['wall_s']['iqr_ms']),fmt(v['speedup'])]+[fmt(v[s]['median_ms']) for s in STAGES])
    table(out/'stage_ablations.csv',ab)
    comparisons=[['workload','schedule_threads','M6_median_ms','candidate_median_ms','M6_IQR_ms','candidate_IQR_ms','candidate_relative_time','IQR_separated','material_regression']]
    reg=[]
    for w,g in cs.items():
        for k in g:
            if not k.startswith('ref-'):continue
            a,b=g[k],g[k.replace('ref-','candidate-',1)];ratio=median(b)/median(a)
            separated=q3(b)<q1(a) or q3(a)<q1(b)
            bad=ratio>1.05 and q3(a)<q1(b)
            if bad:reg.append((w,k,ratio))
            comparisons.append([w,k[4:],fmt(median(a)),fmt(median(b)),fmt(a['wall_s']['iqr_ms']),fmt(b['wall_s']['iqr_ms']),fmt(ratio),separated,bad])
    table(out/'candidate_comparison.csv',comparisons)
    a,b=cs['tiny-unchanged']['ref-dynamic-4'],cs['tiny-unchanged']['candidate-dynamic-4']
    targeted=(median(b)<=0.90*median(a) and q3(b)<q1(a))
    report={
        'primary_counts':dict(collections.Counter(r['kind'] for r in p)),
        'candidate_counts':dict(collections.Counter(r['kind'] for r in c)),
        'candidate_decision_rule':'Require >=10% lower median and non-overlapping IQR on tiny-unchanged dynamic,1 at 4 threads, with no >5% slower median and separated IQR on any other matched configuration; conservative screening, not a formal significance test.',
        'candidate_target_ratio':median(b)/median(a), 'target_IQR_separated':q3(b)<q1(a),
        'candidate_material_regressions':reg,'candidate_timing_screen':'pass' if targeted and not reg else 'reject',
        'primary_affinity':pe['affinity'],'candidate_affinity':ce['affinity'],
        'primary_cpu_quota_raw':pe['files']['/sys/fs/cgroup/cpu.max'],'candidate_cpu_quota_raw':ce['files']['/sys/fs/cgroup/cpu.max'],
        'break_even_note':'Observed only: compare tiny-unchanged 16 files vs many-unchanged 512 files; many-sparse 512 vs filecount-4096-sparse; changes in size/distribution prevent claiming a precise threshold.',
        'one_thread_relative_time':{w:{k:g[k]['relative_time'] for k in ('static-1','dynamic-1','guided-1')} for w,g in ps.items()},
    }
    (out/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main(*sys.argv[1:])
