#!/usr/bin/env python3
"""Research candidate only: never overwrite M6."""
from pathlib import Path
p=Path('parsync_omp.c').read_text()
old='static void classify(void) {\n    int team=0;\n    for(size_t i=0;i<src.n;i++){Entry *e=&src.v[i];if(e->dir)e->op=lookup(&dst,e->path)?\'s\':\'m\';}'
new='static bool parallel_content;\nstatic void classify(void) {\n    int team=0;parallel_content=src.n>=64;\n    for(size_t i=0;i<src.n;i++){Entry *e=&src.v[i];if(e->dir)e->op=lookup(&dst,e->path)?\'s\':\'m\';else if(e->size>=65536)parallel_content=true;}'
assert p.count(old)==1
p=p.replace(old,new)
pragma='#pragma omp parallel for schedule(runtime) reduction(max:team)'
parts=p.split(pragma); assert len(parts)==4
p=parts[0]+pragma+' if(parallel_content)'+parts[1]+pragma+parts[2]+pragma+' if(parallel_content)'+parts[3]
old='char q[PATH_LIMIT+1];int team=0;\n    for(size_t i=0;i<src.n;i++){const Entry *e=&src.v[i];if(e->op==\'m\'){join(q,dest,e->path);if(mkdir(q,0700))sysfail("mkdir",q);}}\n    '+pragma
new='char q[PATH_LIMIT+1];int team=0;bool copy_work=false;\n    for(size_t i=0;i<src.n;i++){const Entry *e=&src.v[i];if(e->op==\'m\'){join(q,dest,e->path);if(mkdir(q,0700))sysfail("mkdir",q);}else if(e->op==\'c\'||e->op==\'u\')copy_work=true;}\n    if(copy_work){\n    '+pragma
assert p.count(old)==1
p=p.replace(old,new)
old='    team_report("apply",team);check_jobs(&src,"copy/update");'
assert p.count(old)==1
p=p.replace(old,'    }\n'+old)
Path('parsync-candidate.c').write_text(p)
