CC ?= cc
PYTHON ?= python3
CFLAGS ?= -O2
STRICT = -std=c11 -Wall -Wextra -Wpedantic -Werror
OPENMP ?= -fopenmp

DIFF_SRC := $(wildcard src/*.c)
DIFF_HDR := $(wildcard src/*.h)
SERIAL_SRC := $(wildcard src_serial/*.c)
SERIAL_HDR := $(wildcard src_serial/*.h)
BATCH_SRC := $(filter-out src/main.c,$(DIFF_SRC)) benchmarks/m4/batch.c

.PHONY: all diff batch sync test test-diff test-sync clean
all: diff batch sync

diff: bin/histdiff bin/histdiff_serial
batch: bin/histbatch bin/histbatch_serial
sync:
	$(MAKE) -C directory_sync CC="$(CC)" CFLAGS="$(CFLAGS)" all

bin:
	mkdir -p $@

bin/histdiff: $(DIFF_SRC) $(DIFF_HDR) Makefile | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) -Isrc $(DIFF_SRC) -o $@ $(LDFLAGS) $(LDLIBS)

bin/histdiff_serial: $(SERIAL_SRC) $(SERIAL_HDR) Makefile | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) -Isrc_serial $(SERIAL_SRC) -o $@ $(LDFLAGS) $(LDLIBS)

bin/histbatch: $(BATCH_SRC) $(DIFF_HDR) Makefile | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $(OPENMP) -Isrc $(BATCH_SRC) -o $@ $(LDFLAGS) $(LDLIBS)

bin/histbatch_serial: $(BATCH_SRC) $(DIFF_HDR) Makefile | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) -Isrc $(BATCH_SRC) -o $@ $(LDFLAGS) $(LDLIBS)

test: test-diff test-sync

test-diff: diff
	$(PYTHON) -m tests.baseline check --candidate bin/histdiff_serial
	$(PYTHON) -m tests.baseline check --candidate bin/histdiff

test-sync:
	$(MAKE) -C directory_sync CC="$(CC)" CFLAGS="$(CFLAGS)" test

clean:
	rm -f bin/histdiff bin/histdiff_serial bin/histbatch bin/histbatch_serial
	$(MAKE) -C directory_sync clean
