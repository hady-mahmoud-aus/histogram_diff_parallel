#!/usr/bin/env python3
"""Same-host candidate vs unmodified reference; reuse M7 independent oracle."""
import sys
from pathlib import Path
p=Path('benchmark_m7.py').read_text()
start=p.index('def m7_modes(')
end=p.index('def cmdtext(',start)
p=p[:start]+"""def m7_modes(serial, parallel):
    candidate=str(Path(parallel).with_name('parsync-candidate'))
    return [('serial',serial,1,'static')]+[(f'{kind}-{mode}-{n}',exe,n,mode if mode=='static' else 'dynamic,1') for kind,exe in (('ref',parallel),('candidate',candidate)) for mode in ('static','dynamic') for n in (1,2,4,8) if mode=='dynamic' or n==4]

def eligible(name,tag):
    return True

"""+p[end:]
start=p.index("expected={'content':threads")
end=p.index(';assert {k:int(v)',start)
p=p[:start]+"""expected={'content':threads,'apply':threads,'verify':threads} if tag!='serial' else {}; expected=({k:(0 if k=='apply' and not workloads[name]['changed_files'] else 1 if k in ('content','verify') and len(after)<64 and not any(len(data)>=65536 for kind,data in after.values() if kind=='file') else v) for k,v in expected.items()} if tag.startswith('candidate-') else expected)"""+p[end:]
p=p.replace("meta['chunk_rationale']=", "meta['candidate_rule']='Serialize content and verification for fewer than 64 entries and no file >=64 KiB; bypass empty copy loop entirely; thresholds conservative and not tuned by exhaustive search.'\n    meta['chunk_rationale']=")
Path('benchmark_candidate.py').write_text(p)
