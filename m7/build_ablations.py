#!/usr/bin/env python3
"""Generate research-only stage ablations; never overwrite M6."""
from pathlib import Path
p=Path('parsync_omp.c').read_text()
pragma='#pragma omp parallel for schedule(runtime) reduction(max:team)'
assert p.count(pragma)==3
for keep,stage in enumerate(('content','copy','verify')):
    parts=p.split(pragma)
    result=parts[0]+''.join(pragma+('' if i==keep else ' if(0)')+part for i,part in enumerate(parts[1:]))
    Path('parsync-'+stage+'.c').write_text(result)
