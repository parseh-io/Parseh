/* SPDX-License-Identifier: GPL-3.0-or-later
 * The wall clock moved by PARSEH_CLOCK_SHIFT seconds for every program under it (tests/onday.py, LD_PRELOAD):
 * servers, sqlite, deno and the browser's pages.  A file's dates move with it, read and written (on the disk they
 * are the real ones), so "a minute ago" is that for a file too.  Monotonic clocks stay real, and so does a wait until
 * a time of the wall clock (Python's waits with a limit are made so): its deadline is moved back. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <semaphore.h>
#include <fcntl.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <utime.h>
static long shift(void) { static long s; static int read; if (!read) { const char *v = getenv("PARSEH_CLOCK_SHIFT"); s = v ? atol(v) : 0; read = 1; } return s; }
int clock_gettime(clockid_t c, struct timespec *t) {
  static int (*real)(clockid_t, struct timespec *);
  if (!real) real = dlsym(RTLD_NEXT, "clock_gettime");
  int r = real(c, t);
  if (!r && (c == CLOCK_REALTIME || c == CLOCK_REALTIME_COARSE)) t->tv_sec += shift();
  return r;
}
int gettimeofday(struct timeval *restrict t, void *restrict z) {
  struct timespec s; (void)z;
  if (clock_gettime(CLOCK_REALTIME, &s)) return -1;
  t->tv_sec = s.tv_sec; t->tv_usec = s.tv_nsec / 1000; return 0;
}
time_t time(time_t *out) { struct timespec s; clock_gettime(CLOCK_REALTIME, &s); if (out) *out = s.tv_sec; return s.tv_sec; }

/* a deadline on the wall clock, back to the real one; one on the monotonic clock (small: since the boot) as it is */
static const struct timespec *back(const struct timespec *at, struct timespec *own) {
  if (!at || at->tv_sec < 1000000000L) return at;
  *own = *at; own->tv_sec -= shift(); return own;
}
#define UNTIL(ret, name, params, call) \
  ret name params { static ret (*real) params; struct timespec own; if (!real) real = dlsym(RTLD_NEXT, #name); return real call; }
UNTIL(int, sem_timedwait, (sem_t *restrict s, const struct timespec *restrict at), (s, back(at, &own)))
UNTIL(int, pthread_mutex_timedlock, (pthread_mutex_t *restrict m, const struct timespec *restrict at), (m, back(at, &own)))
/* the version every program of today is linked with: dlsym alone may answer the one of 1997 */
int pthread_cond_timedwait(pthread_cond_t *restrict c, pthread_mutex_t *restrict m, const struct timespec *restrict at) {
  static int (*real)(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);
  struct timespec own;
  if (!real) real = dlvsym(RTLD_NEXT, "pthread_cond_timedwait", "GLIBC_2.3.2");
  if (!real) real = dlsym(RTLD_NEXT, "pthread_cond_timedwait");
  return real(c, m, back(at, &own));
}

/* a file's dates: read forward, written back.  stat and stat64 are one structure where this runs (64 bits) */
#define REAL(ret, name, params) static ret (*real) params; if (!real) real = dlsym(RTLD_NEXT, #name)
static int on(int r, struct stat *b) {
  if (!r) { b->st_mtim.tv_sec += shift(); b->st_ctim.tv_sec += shift(); b->st_atim.tv_sec += shift(); }
  return r;
}
#define STAT(name, params, call, b) int name params { REAL(int, name, params); return on(real call, (struct stat *)(b)); }
STAT(stat, (const char *restrict p, struct stat *restrict b), (p, b), b)
STAT(lstat, (const char *restrict p, struct stat *restrict b), (p, b), b)
STAT(fstat, (int f, struct stat *b), (f, b), b)
STAT(fstatat, (int d, const char *restrict p, struct stat *restrict b, int g), (d, p, b, g), b)
STAT(stat64, (const char *restrict p, struct stat64 *restrict b), (p, b), b)
STAT(lstat64, (const char *restrict p, struct stat64 *restrict b), (p, b), b)
STAT(fstat64, (int f, struct stat64 *b), (f, b), b)
STAT(fstatat64, (int d, const char *restrict p, struct stat64 *restrict b, int g), (d, p, b, g), b)
STAT(__xstat, (int v, const char *p, struct stat *b), (v, p, b), b)
STAT(__lxstat, (int v, const char *p, struct stat *b), (v, p, b), b)
STAT(__fxstat, (int v, int f, struct stat *b), (v, f, b), b)
STAT(__fxstatat, (int v, int d, const char *p, struct stat *b, int g), (v, d, p, b, g), b)
STAT(__xstat64, (int v, const char *p, struct stat64 *b), (v, p, b), b)
STAT(__lxstat64, (int v, const char *p, struct stat64 *b), (v, p, b), b)
STAT(__fxstat64, (int v, int f, struct stat64 *b), (v, f, b), b)
STAT(__fxstatat64, (int v, int d, const char *p, struct stat64 *b, int g), (v, d, p, b, g), b)
int statx(int d, const char *restrict p, int g, unsigned m, struct statx *restrict b) {
  REAL(int, statx, (int, const char *, int, unsigned, struct statx *));
  int r = real(d, p, g, m, b);
  if (!r) { b->stx_mtime.tv_sec += shift(); b->stx_ctime.tv_sec += shift(); b->stx_atime.tv_sec += shift(); b->stx_btime.tv_sec += shift(); }
  return r;
}
static const struct timespec *dated(const struct timespec t[2], struct timespec own[2]) {
  if (!t) return t;
  for (int i = 0; i < 2; i++) { own[i] = t[i]; if (t[i].tv_nsec != UTIME_NOW && t[i].tv_nsec != UTIME_OMIT) own[i].tv_sec -= shift(); }
  return own;
}
int utimensat(int d, const char *p, const struct timespec t[2], int g) {
  REAL(int, utimensat, (int, const char *, const struct timespec *, int)); struct timespec own[2]; return real(d, p, dated(t, own), g);
}
int futimens(int f, const struct timespec t[2]) {
  REAL(int, futimens, (int, const struct timespec *)); struct timespec own[2]; return real(f, dated(t, own));
}
int utimes(const char *p, const struct timeval t[2]) {
  REAL(int, utimes, (const char *, const struct timeval *)); struct timeval own[2];
  if (t) for (int i = 0; i < 2; i++) { own[i] = t[i]; own[i].tv_sec -= shift(); }
  return real(p, t ? own : t);
}
int utime(const char *p, const struct utimbuf *t) {
  REAL(int, utime, (const char *, const struct utimbuf *)); struct utimbuf own;
  if (t) { own.actime = t->actime - shift(); own.modtime = t->modtime - shift(); }
  return real(p, t ? &own : t);
}
