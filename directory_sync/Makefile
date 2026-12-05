CC ?= cc
CPPFLAGS += $(shell pkg-config --cflags openssl)
CFLAGS ?= -O2
STRICT = -std=c11 -Wall -Wextra -Wpedantic -Werror
LDLIBS += $(shell pkg-config --libs openssl)
.PHONY: all sanitize test clean
all: parsync parsync-omp
parsync: parsync.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $< -o $@ $(LDFLAGS) $(LDLIBS)
sanitize: parsync-san
parsync-san: parsync.c
	$(CC) $(CPPFLAGS) -O1 -g $(STRICT) -fsanitize=address,undefined -fno-omit-frame-pointer $< -o $@ $(LDFLAGS) $(LDLIBS)
test: parsync
	python3 test_sync.py ./parsync
clean:
	rm -f parsync parsync-san parsync-omp parsync-omp-san

OMPFLAGS ?= -fopenmp
parsync-omp: parsync_omp.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) $(OMPFLAGS) $< -o $@ $(LDFLAGS) $(LDLIBS)
parsync-omp-san: parsync_omp.c
	$(CC) $(CPPFLAGS) -O1 -g $(STRICT) $(OMPFLAGS) -fsanitize=address,undefined -fno-omit-frame-pointer $< -o $@ $(LDFLAGS) $(LDLIBS)
