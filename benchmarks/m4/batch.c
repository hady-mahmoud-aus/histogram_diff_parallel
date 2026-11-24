#define _POSIX_C_SOURCE 200809L
#include "histogram_output.h"
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>
#include <sys/types.h>
#ifdef _OPENMP
#include <omp.h>
#endif

/* M4: three matched batch phases. Slots own all file-pair state; a phase
 * barrier transfers ownership safely before the next phase. Only the caller
 * writes the ordered result stream. The original single-pair CLI is unchanged. */
typedef enum { SERIAL, INTRA, INTER_STATIC, INTER_DYNAMIC } Mode;
typedef struct {
    char *old_path, *new_path;
    FileData old_file, new_file;
    LineClasses classes;
    HistogramChangeFlags flags;
    char *hunks;
    size_t hunk_size;
    int status; /* 2 on failure, -1 prepared, -2 partitioned, 0/1 completed */
    int actual_threads;
    size_t tasks;
} Pair;
typedef struct {
    Mode mode;
    int threads, diagnostics;
    size_t cutoff;
} Config;

static double now(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}

static void release_work(Pair *p)
{
    histogram_change_flags_free(&p->flags);
    line_classes_free(&p->classes);
    file_free(&p->old_file);
    file_free(&p->new_file);
}

static void release_pairs(Pair *pairs, size_t n)
{
    for (size_t i = 0; i < n; ++i) {
        release_work(&pairs[i]);
        free(pairs[i].old_path);
        free(pairs[i].new_path);
        free(pairs[i].hunks);
    }
    free(pairs);
}

/* Manifest: one OLD<TAB>NEW per LF-terminated line, no escapes; spaces are
 * allowed. Reject embedded NUL, CR, extra tabs, blank fields and empty list. */
static int read_manifest(const char *path, Pair **out, size_t *count)
{
    FILE *f = fopen(path, "rb");
    Pair *pairs = NULL;
    size_t n = 0, cap = 0, linecap = 0;
    char *line = NULL;
    ssize_t len;
    int ok = 0;
    if (!f) return -1;
    while ((len = getline(&line, &linecap, f)) >= 0) {
        size_t size = (size_t)len;
        if (memchr(line, '\0', size) || memchr(line, '\r', size)) goto done;
        if (size && line[size-1] == '\n') line[--size] = '\0';
        char *tab = strchr(line, '\t');
        if (!tab || tab == line || !tab[1] || strchr(tab+1, '\t')) goto done;
        *tab = '\0';
        if (n == cap) {
            size_t next = cap ? cap * 2 : 16;
            if (next < cap || next > SIZE_MAX / sizeof *pairs || next > (size_t)PTRDIFF_MAX) goto done;
            Pair *grown = realloc(pairs, next * sizeof *pairs);
            if (!grown) goto done;
            pairs = grown;
            cap = next;
        }
        pairs[n] = (Pair){.status = 2};
        ++n;
        pairs[n-1].old_path = strdup(line);
        pairs[n-1].new_path = strdup(tab+1);
        if (!pairs[n-1].old_path || !pairs[n-1].new_path) goto done;
    }
    if (!ferror(f) && feof(f) && n) ok = 1;
done:
    free(line);
    if (fclose(f)) ok = 0;
    if (!ok) { release_pairs(pairs, n); return -1; }
    *out = pairs;
    *count = n;
    return 0;
}

static int regular(const char *path)
{
    struct stat st;
    return stat(path, &st) == 0 && S_ISREG(st.st_mode);
}

static void prepare(Pair *p)
{
    /* Only stable regular text files are in scope. Quiet load prevents
     * worker diagnostics from sharing stderr. Error results have no hunks. */
    if (!regular(p->old_path) || !regular(p->new_path) ||
        file_load_quiet(p->old_path, &p->old_file) ||
        file_load_quiet(p->new_path, &p->new_file) ||
        (p->old_file.byte_count && memchr(p->old_file.bytes, 0, p->old_file.byte_count)) ||
        (p->new_file.byte_count && memchr(p->new_file.bytes, 0, p->new_file.byte_count)) ||
        file_split_lines(&p->old_file) || file_split_lines(&p->new_file) ||
        line_classes_build(&p->old_file, &p->new_file, &p->classes) ||
        histogram_change_flags_init(&p->flags, p->old_file.line_count, p->new_file.line_count)) {
        release_work(p);
        return;
    }
    p->status = -1;
}

static void partition(Pair *p, const Config *c)
{
    if (p->status != -1) return;
    HistogramRange pending = {0};
    HistogramPartitionStatus rc;
#ifdef _OPENMP
    if (c->mode == INTRA) {
        HistogramParallelStats stats = {0};
        rc = histogram_partition_parallel(&p->old_file, &p->new_file, &p->classes,
                 &p->flags, histogram_myers_fallback, NULL, &pending,
                 c->threads, c->cutoff, c->diagnostics ? &stats : NULL);
        p->actual_threads = stats.actual_threads;
        p->tasks = stats.explicit_tasks;
    } else
#else
    (void)c;
#endif
    {
        rc = histogram_partition_all(&p->old_file, &p->new_file, &p->classes,
                 &p->flags, histogram_myers_fallback, NULL, &pending);
    }
    p->status = rc == HISTOGRAM_PARTITION_OK ? -2 : 2;
}

static void format(Pair *p)
{
    HistogramEditScript script = {0};
    if (p->status == -2) {
        p->status = 2;
        if (!histogram_compact(&p->old_file, &p->new_file, &p->classes, &p->flags) &&
            !histogram_build_script(&p->flags, &script)) {
            FILE *f = open_memstream(&p->hunks, &p->hunk_size);
            if (f) {
                int rc = histogram_emit_unified(f, &p->old_file, &p->new_file, &script);
                if (fclose(f)) rc = -1;
                if (!rc) p->status = script.count ? 1 : 0;
            }
        }
    }
    if (p->status == 2) {
        free(p->hunks); p->hunks = NULL; p->hunk_size = 0;
    }
    histogram_script_free(&script);
    release_work(p);
}

static int positive(const char *s, uintmax_t max, uintmax_t *out)
{
    if (!*s) return -1;
    for (const char *p = s; *p; ++p) if (*p < '0' || *p > '9') return -1;
    errno = 0;
    char *end;
    uintmax_t n = strtoumax(s, &end, 10);
    if (errno || *end || !n || n > max) return -1;
    *out = n;
    return 0;
}

int main(int argc, char **argv)
{
    /* Fixed positional arguments simplify reproducible commands. */
    if (argc != 5 && argc != 6) goto usage;
    Config c = {0};
    if (!strcmp(argv[1], "serial")) c.mode = SERIAL;
    else if (!strcmp(argv[1], "intra")) c.mode = INTRA;
    else if (!strcmp(argv[1], "static")) c.mode = INTER_STATIC;
    else if (!strcmp(argv[1], "dynamic")) c.mode = INTER_DYNAMIC;
    else goto usage;
    uintmax_t threads, cutoff;
    if (positive(argv[2], 1024, &threads) || positive(argv[3], SIZE_MAX, &cutoff) ||
        (c.mode == SERIAL && threads != 1)) goto usage;
    c.threads = (int)threads; c.cutoff = (size_t)cutoff;
    if (argc == 6) { if (strcmp(argv[5], "--diagnostics")) goto usage; c.diagnostics = 1; }
#ifndef _OPENMP
    if (c.mode != SERIAL) goto usage;
#endif
    Pair *pairs = NULL;
    size_t n = 0;
    double start = now();
    if (read_manifest(argv[4], &pairs, &n)) {
        fputs("histbatch: invalid or unreadable manifest\n", stderr);
        return 2;
    }
    double t0 = now(), t1 = t0, t2 = t0, t3 = t0;
    int actual = 1;
#ifdef _OPENMP
    omp_set_dynamic(0);
    omp_set_max_active_levels(1);
    if (c.mode == INTER_STATIC || c.mode == INTER_DYNAMIC) {
        omp_set_schedule(c.mode == INTER_STATIC ? omp_sched_static : omp_sched_dynamic,
                         c.mode == INTER_STATIC ? 0 : 1);
        /* One team for all three phases; the master alone records elapsed
         * boundaries on CLOCK_MONOTONIC. No sum of worker clocks. */
        #pragma omp parallel num_threads(c.threads) default(none) shared(c,pairs,n,actual,t1,t2)
        {
            #pragma omp master
            actual = omp_get_num_threads();
            #pragma omp for schedule(runtime)
            for (size_t i = 0; i < n; ++i) prepare(&pairs[i]);
            #pragma omp master
            t1 = now();
            #pragma omp barrier
            #pragma omp for schedule(runtime)
            for (size_t i = 0; i < n; ++i) partition(&pairs[i], &c);
            #pragma omp master
            t2 = now();
            #pragma omp barrier
            #pragma omp for schedule(runtime)
            for (size_t i = 0; i < n; ++i) format(&pairs[i]);
        }
        t3 = now();
    } else
#endif
    {
        for (size_t i = 0; i < n; ++i) prepare(&pairs[i]);
        t1 = now();
        for (size_t i = 0; i < n; ++i) partition(&pairs[i], &c);
        t2 = now();
        for (size_t i = 0; i < n; ++i) format(&pairs[i]);
        t3 = now();
    }
    /* Binary-safe framing: header + exact bytes; no separator after payload. */
    int aggregate = 0, write_error = fputs("M4B1\n", stdout) == EOF;
    for (size_t i = 0; i < n; ++i) {
        Pair *p = &pairs[i];
        if (p->status > aggregate) aggregate = p->status;
        if (!write_error && (fprintf(stdout, "%zu %d %zu\n", i, p->status, p->hunk_size) < 0 ||
            (p->hunk_size && fwrite(p->hunks, 1, p->hunk_size, stdout) != p->hunk_size)))
            write_error = 1;
    }
    if (fflush(stdout)) write_error = 1;
    double t4 = now();
    /* Optional M3 task diagnostics are NOT enabled during timing. */
    if (c.mode == INTRA) {
        actual = 0;
        if (c.diagnostics) {
            actual = c.threads;
            int seen = 0;
            for (size_t i = 0; i < n; ++i) {
                if (pairs[i].actual_threads) {
                    seen = 1;
                    if (pairs[i].actual_threads < actual) actual = pairs[i].actual_threads;
                }
            }
            if (!seen) actual = 0;
        }
    }
    if (c.diagnostics) for (size_t i = 0; i < n; ++i)
        fprintf(stderr, "pair %zu status=%d actual=%d tasks=%zu\n", i, pairs[i].status,
                c.mode == INTRA ? pairs[i].actual_threads : actual, pairs[i].tasks);
    release_pairs(pairs, n);
    double end = now();
    fprintf(stderr, "M4TIMING count=%zu actual=%d manifest=%.9f prep=%.9f core=%.9f format=%.9f emit=%.9f cleanup=%.9f wall=%.9f\n",
            n, actual, t0-start, t1-t0, t2-t1, t3-t2, t4-t3, end-t4, end-start);
    return write_error ? 2 : aggregate;
usage:
    fputs("Usage: histbatch serial|intra|static|dynamic THREADS CUTOFF MANIFEST [--diagnostics]\n", stderr);
    return 2;
}
