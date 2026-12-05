#define _XOPEN_SOURCE 700
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#include <dirent.h>
#include <errno.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <openssl/evp.h>
#include <omp.h>

#define PATH_LIMIT 4095u
#define DEPTH_LIMIT 128u
#define BLOCK 65536u
#define LINE_LIMIT (4u * PATH_LIMIT + 128u)
#define HASH_LEN 64u

/* Trees are byte-sorted; file contents are streamed through fixed buffers. */
typedef struct { char *path; bool dir; uintmax_t size; char hash[HASH_LEN+1]; char op; int error; dev_t dev; ino_t ino; } Entry;
typedef struct { Entry *v; size_t n, cap; } Tree;
static Tree src, dst, old, verified;
static bool state_exists;
typedef struct { dev_t dev; ino_t ino; } DirId;
static DirId *dir_ids;
static EVP_MD_CTX *active_digest;
static char *source, *dest, *state;
static char pending[PATH_LIMIT+1];
static bool report_teams;
static void team_report(const char *stage,int team) {if(report_teams) fprintf(stderr,"TEAM %s=%d\n",stage,team);}
static const char hexchars[]="0123456789abcdef";

static void fail(const char *fmt, ...) {
    va_list ap; va_start(ap,fmt); fputs("parsync: ",stderr); vfprintf(stderr,fmt,ap);
    va_end(ap); fputc('\n',stderr); exit(1);
}
static void sysfail(const char *what, const char *path) { int e=errno; fail("%s %s: %s",what,path,strerror(e)); }
static void cleanup(void) {
    Tree *all[]={&src,&dst,&old,&verified};
    if (*pending) (void)unlink(pending);
    EVP_MD_CTX_free(active_digest);
    free(dir_ids);
    for(size_t i=0;i<sizeof all/sizeof *all;i++) {
        for(size_t j=0;j<all[i]->n;j++) free(all[i]->v[j].path);
        free(all[i]->v);
    }
    free(source); free(dest); free(state);
}
static char *dupstr(const char *p) { char *q=strdup(p); if(!q) fail("out of memory"); return q; }
static void join(char out[PATH_LIMIT+1],const char *root,const char *rel) {
    int n=snprintf(out,PATH_LIMIT+1,"%s%s%s",root,*root && root[strlen(root)-1]!='/'?"/":"",rel);
    if(n<0 || (unsigned)n>PATH_LIMIT) fail("path exceeds limit");
}
static bool within(const char *root,const char *p) {
    size_t n=strlen(root); return !strcmp(root,p) || (!strncmp(root,p,n) && (root[n-1]=='/' || p[n]=='/'));
}
static void check_path(const char *p) {
    if(!*p || strlen(p)>PATH_LIMIT) fail("empty or oversized path");
}
static char *canonical_dir(const char *p) {
    struct stat st; check_path(p);
    if(lstat(p,&st)) sysfail("lstat",p);
    if(!S_ISDIR(st.st_mode)) fail("not a directory: %s",p);
    char *q=realpath(p,NULL); if(!q) sysfail("realpath",p); check_path(q); return q;
}
static char *canonical_state(const char *p) {
    char parent[PATH_LIMIT+1], full[PATH_LIMIT+1]; check_path(p);
    const char *slash=strrchr(p,'/'), *name=slash?slash+1:p;
    if(!*name || !strcmp(name,".") || !strcmp(name,"..")) fail("invalid state basename");
    if(!slash) strcpy(parent,"."); else if(slash==p) strcpy(parent,"/");
    else {size_t n=(size_t)(slash-p); memcpy(parent,p,n); parent[n]='\0';}
    char *q=realpath(parent,NULL); if(!q) sysfail("realpath",parent);
    struct stat st; if(stat(q,&st)) sysfail("stat",q); if(!S_ISDIR(st.st_mode)) fail("state parent not directory");
    join(full,q,name); free(q); return dupstr(full);
}
static Entry *add(Tree *t,const char *path,bool dir,uintmax_t size) {
    if(t->n==t->cap) {
        size_t c=t->cap?t->cap*2:64;
        if(c<t->cap || c>SIZE_MAX/sizeof *t->v) fail("too many entries");
        Entry *v=realloc(t->v,c*sizeof *v); if(!v) fail("out of memory"); t->v=v;t->cap=c;
    }
    Entry *e=&t->v[t->n++]; *e=(Entry){.path=dupstr(path),.dir=dir,.size=size}; return e;
}
static int cmp(const void *a,const void *b) {return strcmp(((const Entry *)a)->path,((const Entry *)b)->path);}
static Entry *lookup(const Tree *t,const char *p) {
    Entry key={.path=(char *)p}; return t->n?bsearch(&key,t->v,t->n,sizeof *t->v,cmp):NULL;
}
static void scan_dir(Tree *t,const char *root,const char *rel,unsigned depth) {
    char path[PATH_LIMIT+1]; join(path,root,rel);
    DIR *d=opendir(path); if(!d) sysfail("opendir",path);
    for(;;) {
        errno=0; struct dirent *de=readdir(d); if(!de) {if(errno) sysfail("readdir",path); break;}
        if(!strcmp(de->d_name,".") || !strcmp(de->d_name,"..")) continue;
        if(depth>=DEPTH_LIMIT) fail("depth exceeds limit: %s",path);
        char child[PATH_LIMIT+1],full[PATH_LIMIT+1]; join(child,rel,de->d_name); join(full,root,child);
        struct stat st; if(lstat(full,&st)) sysfail("lstat",full);
        if(S_ISDIR(st.st_mode)) {Entry *e=add(t,child,true,0);e->dev=st.st_dev;e->ino=st.st_ino;scan_dir(t,root,child,depth+1);}
        else if(S_ISREG(st.st_mode) && st.st_size>=0) add(t,child,false,(uintmax_t)st.st_size);
        else fail("unsupported entry: %s",full);
    }
    if(closedir(d)) sysfail("closedir",path);
}
static void scan(Tree *t,const char *root) {scan_dir(t,root,"",0);if(t->n>1) qsort(t->v,t->n,sizeof *t->v,cmp);}
static FILE *open_read(const char *path) {
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK); if(fd<0) sysfail("open",path);
    struct stat st; if(fstat(fd,&st)) sysfail("fstat",path); if(!S_ISREG(st.st_mode)) fail("not regular: %s",path);
    FILE *f=fdopen(fd,"rb"); if(!f) sysfail("fdopen",path);return f;
}
static void close_file(FILE *f,const char *p) {if(fclose(f)) sysfail("close",p);}
static void encode(const unsigned char *p,size_t n,char *out) {for(size_t i=0;i<n;i++){out[2*i]=hexchars[p[i]>>4];out[2*i+1]=hexchars[p[i]&15];}out[2*n]='\0';}
static int unhex(char c) {const char *p=strchr(hexchars,c);return c && p?(int)(p-hexchars):-1;}
static void decode(const char *p,char out[PATH_LIMIT+1]) {
    size_t n=strlen(p);if(!n || n%2 || n/2>PATH_LIMIT) fail("invalid manifest path encoding");
    for(size_t i=0;i<n/2;i++){int x=unhex(p[2*i]),y=unhex(p[2*i+1]);if(x<0||y<0||!(x*16+y))fail("invalid manifest path encoding");out[i]=(char)(x*16+y);}out[n/2]='\0';
}
static bool valid_hash(const char *p) {if(strlen(p)!=HASH_LEN)return false;for(size_t i=0;i<HASH_LEN;i++)if(unhex(p[i])<0)return false;return true;}
static EVP_MD_CTX *digest_start(void) {EVP_MD_CTX *c=EVP_MD_CTX_new();active_digest=c;if(!c||EVP_DigestInit_ex(c,EVP_sha256(),NULL)!=1)fail("SHA-256 init failed");return c;}
static void digest_add(EVP_MD_CTX *c,const void *p,size_t n) {if(EVP_DigestUpdate(c,p,n)!=1)fail("SHA-256 update failed");}
static void digest_end(EVP_MD_CTX *c,char out[HASH_LEN+1]) {unsigned char h[EVP_MAX_MD_SIZE];unsigned n;if(EVP_DigestFinal_ex(c,h,&n)!=1||n!=32)fail("SHA-256 final failed");EVP_MD_CTX_free(c);active_digest=NULL;encode(h,n,out);}
/* Workers never call fail/exit or touch serial pending/digest state.
 * Each returns a local error; callers join and inspect all slots in path order. */
static int werror(void) { return errno ? errno : EIO; }
static int wjoin(char out[PATH_LIMIT+1],const char *root,const char *rel) {
    int n=snprintf(out,PATH_LIMIT+1,"%s%s%s",root,*root && root[strlen(root)-1]!='/'?"/":"",rel);
    return n<0 || (unsigned)n>PATH_LIMIT ? ENAMETOOLONG : 0;
}
static int wopen(const char *path,FILE **out) {
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return werror();
    struct stat st; int err=0;
    if(fstat(fd,&st))err=werror();else if(!S_ISREG(st.st_mode))err=EINVAL;
    if(!err){*out=fdopen(fd,"rb");if(!*out)err=werror();}
    if(err)(void)close(fd);
    return err;
}
static void wclose(FILE *f,int *err) {if(f && fclose(f) && !*err)*err=werror();}
static int hash_file(const char *path,Entry *e) {
    FILE *f=NULL; int err=wopen(path,&f); if(err)return err;
    EVP_MD_CTX *c=EVP_MD_CTX_new(); unsigned char buf[BLOCK],h[EVP_MAX_MD_SIZE];
    unsigned hn=0; uintmax_t total=0; size_t n;
    if(!c || EVP_DigestInit_ex(c,EVP_sha256(),NULL)!=1)err=EIO;
    while(!err && (n=fread(buf,1,sizeof buf,f))){
        if(UINTMAX_MAX-total<n){err=EOVERFLOW;break;}
        if(EVP_DigestUpdate(c,buf,n)!=1){err=EIO;break;}
        total+=n;
    }
    if(ferror(f) && !err)err=werror();
    wclose(f,&err);
    if(!err && total!=e->size)err=EIO;
    if(!err && (EVP_DigestFinal_ex(c,h,&hn)!=1 || hn!=32))err=EIO;
    if(!err)encode(h,hn,e->hash);
    EVP_MD_CTX_free(c);return err;
}
static int equal_files(const char *p,const char *q,bool *equal) {
    FILE *a=NULL,*b=NULL; unsigned char ab[BLOCK],bb[BLOCK];
    int err=wopen(p,&a);if(!err)err=wopen(q,&b);*equal=true;
    while(!err){
        size_t n=fread(ab,1,sizeof ab,a),m=fread(bb,1,sizeof bb,b);
        if(ferror(a)||ferror(b)){err=werror();break;}
        if(n!=m||memcmp(ab,bb,n)){*equal=false;break;}
        if(!n)break;
    }
    wclose(a,&err);wclose(b,&err);return err;
}
static void check_jobs(const Tree *t,const char *stage) {
    for(size_t i=0;i<t->n;i++)if(t->v[i].error)
        fail("%s %s: %s",stage,t->v[i].path,strerror(t->v[i].error));
}
static void validate_rel(const char *p) {
    unsigned depth=0;const char *s=p;for(;;){const char *q=strchr(s,'/');size_t n=q?(size_t)(q-s):strlen(s);
        if(!n || (n==1&&s[0]=='.') || (n==2&&s[0]=='.'&&s[1]=='.') || ++depth>DEPTH_LIMIT)fail("invalid manifest relative path");
        if(!q)break;
        s=q+1;
    }
}
static void read_line(FILE *f,char line[LINE_LIMIT]) {
    if(!fgets(line,LINE_LIMIT,f))fail("truncated/unreadable manifest");
    size_t n=strlen(line);if(!n||line[n-1]!='\n')fail("invalid manifest line");
}
static void load_state(void) {
    struct stat st;if(lstat(state,&st)){if(errno==ENOENT)return;sysfail("lstat",state);}if(!S_ISREG(st.st_mode))fail("manifest not regular");
    state_exists=true;
    FILE *f=open_read(state);EVP_MD_CTX *c=digest_start();char line[LINE_LIMIT],p[PATH_LIMIT+1],h[HASH_LEN+1];
    read_line(f,line);if(strcmp(line,"PARSYNC\t1\n"))fail("unsupported manifest schema");digest_add(c,line,strlen(line));
    for(int i=0;i<2;i++){read_line(f,line);digest_add(c,line,strlen(line));if(line[0]!=(i?'D':'S')||line[1]!='\t')fail("invalid manifest roots");line[strlen(line)-1]='\0';decode(line+2,p);if(strcmp(p,i?dest:source))fail("manifest root mismatch");}
    for(;;){read_line(f,line);size_t n=strlen(line);
        if(!strncmp(line,"END\t",4)){line[n-1]='\0';digest_end(c,h);if(strcmp(h,line+4)||fgetc(f)!=EOF||ferror(f))fail("manifest checksum/trailing data invalid");break;}
        digest_add(c,line,n);line[n-1]='\0';if(strncmp(line,"F\t",2))fail("invalid manifest record");
        char *size=line+2,*hash=strchr(size,'\t');if(!hash)fail("invalid manifest size");*hash++='\0';char *path=strchr(hash,'\t');if(!path)fail("invalid manifest hash");*path++='\0';
        if(!*size || (*size=='0'&&size[1]))fail("invalid manifest size");
        for(char *s=size;*s;s++)if(*s<'0'||*s>'9')fail("invalid manifest size");
        errno=0;char *end;uintmax_t bytes=strtoumax(size,&end,10);if(errno||*end||!valid_hash(hash))fail("invalid manifest record");
        decode(path,p);validate_rel(p);if(old.n && strcmp(old.v[old.n-1].path,p)>=0)fail("unsorted/duplicate manifest path");
        Entry *e=add(&old,p,false,bytes);strcpy(e->hash,hash);
    }
    close_file(f,state);
    for(size_t i=0;i<old.n;i++){strcpy(p,old.v[i].path);for(char *s=p;*s;s++)if(*s=='/'){*s='\0';if(lookup(&old,p))fail("manifest file ancestor conflict");*s='/';}}
}
/* Also compare directory identities: canonical strings alone cannot detect
 * Linux bind-mount aliases. Reject shared/aliased directories before writes. */
static int cmp_id(const void *a,const void *b) {
    const DirId *x=a,*y=b;
    if(x->dev!=y->dev)return x->dev<y->dev?-1:1;
    return x->ino==y->ino?0:x->ino<y->ino?-1:1;
}
static DirId get_id(const char *p) {
    struct stat st;if(stat(p,&st))sysfail("stat",p);
    return (DirId){st.st_dev,st.st_ino};
}
static void preflight(void) {
    char path[PATH_LIMIT+1];size_t n=2;
    const Tree *trees[]={&src,&dst};
    for(size_t t=0;t<2;t++)for(size_t i=0;i<trees[t]->n;i++)if(trees[t]->v[i].dir){if(n==SIZE_MAX)fail("too many directories");n++;}
    if(n>SIZE_MAX/sizeof *dir_ids)fail("too many directories");
    dir_ids=malloc(n*sizeof *dir_ids);if(!dir_ids)fail("out of memory");
    size_t j=0;dir_ids[j++]=get_id(source);dir_ids[j++]=get_id(dest);
    for(size_t t=0;t<2;t++)for(size_t i=0;i<trees[t]->n;i++){Entry *e=&trees[t]->v[i];if(e->dir)dir_ids[j++]=(DirId){e->dev,e->ino};}
    qsort(dir_ids,n,sizeof *dir_ids,cmp_id);
    for(size_t i=1;i<n;i++)if(!cmp_id(&dir_ids[i-1],&dir_ids[i]))fail("overlapping or aliased directories");
    strcpy(path,state);char *last=strrchr(path,'/');if(last==path)last[1]='\0';else *last='\0';
    DirId parent=get_id(path);if(bsearch(&parent,dir_ids,n,sizeof *dir_ids,cmp_id))fail("state parent aliases a tree directory");
    free(dir_ids);dir_ids=NULL;
    for(size_t i=0;i<src.n;i++){
        Entry *e=&src.v[i],*d=lookup(&dst,e->path);join(path,dest,e->path);
        if(d&&d->dir!=e->dir)fail("file/directory conflict: %s",e->path);
    }
}
static void classify(void) {
    int team=0;
    for(size_t i=0;i<src.n;i++){Entry *e=&src.v[i];if(e->dir)e->op=lookup(&dst,e->path)?'s':'m';}
    #pragma omp parallel for schedule(runtime) reduction(max:team)
    for(size_t i=0;i<src.n;i++){
        int actual=omp_get_num_threads();if(actual>team)team=actual;
        Entry *e=&src.v[i];if(e->dir)continue;
        const Entry *d=lookup(&dst,e->path);char p[PATH_LIMIT+1],q[PATH_LIMIT+1];bool eq=false;
        int err=wjoin(p,source,e->path);
        if(!err)err=hash_file(p,e);
        if(!err)err=wjoin(q,dest,e->path);
        if(!err && d && d->size==e->size)err=equal_files(p,q,&eq);
        e->op=!d?'c':eq?'s':'u';e->error=err;
    }
    team_report("content",team);check_jobs(&src,"content");
}
static void output(const char *kind,const char *path) {char h[2*PATH_LIMIT+1];encode((const unsigned char *)path,strlen(path),h);if(printf("%s\t%s\n",kind,h)<0)sysfail("write","stdout");}
static void plan(void) {
    for(size_t i=0;i<src.n;i++){Entry *e=&src.v[i];const char *k=e->op=='m'?"mkdir":e->op=='c'?"copy":e->op=='u'?"update":"skip";output(k,e->path);}
    for(size_t i=dst.n;i>0;i--){Entry *e=&dst.v[i-1];if(!lookup(&src,e->path)){e->op='d';output(e->dir?"rmdir":"delete",e->path);}}
    size_t i=0,j=0;
    while(i<src.n || j<old.n){if(i<src.n&&src.v[i].dir){i++;continue;}Entry *a=i<src.n?&src.v[i]:NULL,*b=j<old.n?&old.v[j]:NULL;int order=!a?1:!b?-1:strcmp(a->path,b->path);
        if(order<0){output("version-new",a->path);i++;}else if(order>0){output("version-removed",b->path);j++;}else{if(a->size!=b->size||strcmp(a->hash,b->hash))output("version-changed",a->path);i++;j++;}}
    if(fflush(stdout))sysfail("flush","stdout");
}
static FILE *temp_for(const char *target) {
    char parent[PATH_LIMIT+1];const char *s=strrchr(target,'/');if(!s)fail("internal target path error");size_t n=(size_t)(s-target);if(!n)n=1;memcpy(parent,target,n);parent[n]='\0';
    char pattern[PATH_LIMIT+1];join(pattern,parent,".parsync-XXXXXX");int fd=mkstemp(pattern);if(fd<0)sysfail("mkstemp",pattern);strcpy(pending,pattern);
    FILE *f=fdopen(fd,"wb");if(!f)sysfail("fdopen",pending);return f;
}
static void write_bytes(FILE *f,const void *p,size_t n) {if(fwrite(p,1,n,f)!=n)sysfail("write",pending);}
static void publish(FILE *f,const char *target) {
    if(fflush(f))sysfail("flush",pending);
    if(fsync(fileno(f)))sysfail("fsync",pending);
    close_file(f,pending);
    if(rename(pending,target))sysfail("rename",target);
    *pending='\0';
}
/* Exclude every planned source path before O_EXCL creation. A worker must
 * never temporarily occupy another worker's legitimate destination name. */
static int worker_temp(const char *parent,size_t job,char tmp[PATH_LIMIT+1],int *fd) {
    const unsigned mask=0xffffffu;
    for(unsigned attempt=0;attempt<=mask;attempt++){
        char name[16];unsigned slot=((unsigned)job+attempt)&mask;
        (void)snprintf(name,sizeof name,".parsync-%06x",slot);
        int err=wjoin(tmp,parent,name);if(err)return err;
        if(lookup(&src,tmp+strlen(dest)+1))continue;
        *fd=open(tmp,O_WRONLY|O_CREAT|O_EXCL,0600);
        if(*fd>=0)return 0;
        if(errno!=EEXIST)return werror();
    }
    return EEXIST;
}
static int copy_file(const char *p,const char *q,size_t job) {
    char parent[PATH_LIMIT+1],tmp[PATH_LIMIT+1];unsigned char buf[BLOCK];
    const char *slash=strrchr(q,'/');if(!slash)return EINVAL;
    size_t len=(size_t)(slash-q);if(!len)len=1;memcpy(parent,q,len);parent[len]='\0';
    FILE *a=NULL,*b=NULL;int err=wopen(p,&a);if(err)return err;
    int fd=-1;err=worker_temp(parent,job,tmp,&fd);bool created=fd>=0;
    if(!err){b=fdopen(fd,"wb");if(!b){err=werror();(void)close(fd);}}
    while(!err){
        size_t n=fread(buf,1,sizeof buf,a);
        if(ferror(a)){err=werror();break;}
        if(!n)break;
        if(fwrite(buf,1,n,b)!=n){err=werror();break;}
    }
    wclose(a,&err);
    if(!err && fflush(b))err=werror();
    if(!err && fsync(fileno(b)))err=werror();
    wclose(b,&err);
    if(!err && rename(tmp,q))err=werror();
    if(err && created)(void)unlink(tmp);
    return err;
}
static void apply_plan(void) {
    char q[PATH_LIMIT+1];int team=0;
    for(size_t i=0;i<src.n;i++){const Entry *e=&src.v[i];if(e->op=='m'){join(q,dest,e->path);if(mkdir(q,0700))sysfail("mkdir",q);}}
    #pragma omp parallel for schedule(runtime) reduction(max:team)
    for(size_t i=0;i<src.n;i++){
        int actual=omp_get_num_threads();if(actual>team)team=actual;
        Entry *e=&src.v[i];if(e->op!='c' && e->op!='u')continue;
        char p[PATH_LIMIT+1],target[PATH_LIMIT+1];int err=wjoin(p,source,e->path);
        if(!err)err=wjoin(target,dest,e->path);
        if(!err)err=copy_file(p,target,i);
        e->error=err;
    }
    team_report("apply",team);check_jobs(&src,"copy/update");
    for(size_t i=dst.n;i>0;i--){Entry *e=&dst.v[i-1];if(e->op!='d')continue;join(q,dest,e->path);if((e->dir?rmdir(q):unlink(q)))sysfail("delete",q);}
}
static void verify(void) {
    scan(&verified,dest);if(src.n!=verified.n)fail("verification: entry count differs");
    for(size_t i=0;i<src.n;i++){const Entry *a=&src.v[i],*b=&verified.v[i];if(strcmp(a->path,b->path)||a->dir!=b->dir||a->size!=b->size)fail("verification: path/type/size differs");}
    int team=0;
    #pragma omp parallel for schedule(runtime) reduction(max:team)
    for(size_t i=0;i<src.n;i++){
        int actual=omp_get_num_threads();if(actual>team)team=actual;
        const Entry *a=&src.v[i];Entry *b=&verified.v[i];if(a->dir)continue;
        char p[PATH_LIMIT+1],q[PATH_LIMIT+1];bool eq=false;int err=wjoin(p,source,a->path);
        if(!err)err=wjoin(q,dest,b->path);
        if(!err)err=equal_files(p,q,&eq);
        b->error=err?err:eq?0:EIO;
    }
    team_report("verify",team);check_jobs(&verified,"verification");
}
static void state_line(FILE *f,EVP_MD_CTX *c,const char *line) {size_t n=strlen(line);digest_add(c,line,n);write_bytes(f,line,n);}
static bool same_state(void) {
    if(!state_exists)return false;
    size_t j=0;
    for(size_t i=0;i<src.n;i++){Entry *a=&src.v[i];if(a->dir)continue;if(j>=old.n)return false;Entry *b=&old.v[j++];if(strcmp(a->path,b->path)||a->size!=b->size||strcmp(a->hash,b->hash))return false;}
    return j==old.n;
}
static void save_state(void) {
    if(same_state())return;
    char line[LINE_LIMIT],h[2*PATH_LIMIT+1],checksum[HASH_LEN+1];FILE *f=temp_for(state);EVP_MD_CTX *c=digest_start();state_line(f,c,"PARSYNC\t1\n");
    for(int i=0;i<2;i++){const char *p=i?dest:source;encode((const unsigned char *)p,strlen(p),h);snprintf(line,sizeof line,"%c\t%s\n",i?'D':'S',h);state_line(f,c,line);}
    for(size_t i=0;i<src.n;i++){Entry *e=&src.v[i];if(e->dir)continue;encode((const unsigned char *)e->path,strlen(e->path),h);snprintf(line,sizeof line,"F\t%" PRIuMAX "\t%s\t%s\n",e->size,e->hash,h);state_line(f,c,line);}
    digest_end(c,checksum);snprintf(line,sizeof line,"END\t%s\n",checksum);write_bytes(f,line,strlen(line));publish(f,state);
}
static double now(void) {struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))sysfail("clock_gettime","monotonic");return (double)t.tv_sec+(double)t.tv_nsec/1e9;}
int main(int argc,char **argv) {
    if((argc!=5&&argc!=6)||strcmp(argv[3],"--manifest")||(argc==6&&strcmp(argv[5],"--apply"))){fputs("usage: parsync SOURCE DESTINATION --manifest STATE [--apply]\n",stderr);return 2;}
    omp_set_dynamic(0);omp_set_max_active_levels(1);
    if(!getenv("OMP_NUM_THREADS"))omp_set_num_threads(1);
    if(!getenv("OMP_SCHEDULE"))omp_set_schedule(omp_sched_static,0);
    report_teams=getenv("PARSYNC_REPORT_TEAMS")!=NULL;
    if(atexit(cleanup))fail("atexit failed");
    double t=now();source=canonical_dir(argv[1]);dest=canonical_dir(argv[2]);state=canonical_state(argv[4]);
    if(within(source,dest)||within(dest,source)||within(source,state)||within(dest,state))fail("overlapping roots/state");
    scan(&src,source);scan(&dst,dest);load_state();preflight();double s=now();classify();double c=now();plan();double p=now();
    double a=p,v=p;if(argc==6){apply_plan();a=now();verify();save_state();/* No fallible operation after state rename affects exit status. */struct timespec ts;if(!clock_gettime(CLOCK_MONOTONIC,&ts))v=(double)ts.tv_sec+(double)ts.tv_nsec/1e9;else v=a;}
    fprintf(stderr,"TIMING scan=%.9f content=%.9f plan=%.9f apply=%.9f verify_commit=%.9f total=%.9f\n",s-t,c-s,p-c,a-p,v-a,v-t);return 0;
}
