/* SPDX-License-Identifier: MIT */
/* M4.1 R3: one owner, one request in flight, separate matched TCP pairs. */
#define _COSMO_SOURCE 1
#include "tcp_transport.h"
#include "libc/dce.h"
#include <errno.h>
#include <inttypes.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { \
  fprintf(stderr, "r3 line %d: %s (errno=%d)\n", __LINE__, #x, errno); \
  exit(1); \
} } while (0)

enum { BLOCK = 16384, MAX_BYTES = 1048576, MAX_ROUNDS = 2048, REPS = 5 };
static unsigned char request[MAX_BYTES], echo[MAX_BYTES], reply[MAX_BYTES];
static uint64_t samples[MAX_ROUNDS];

static uint64_t now_ns(void) {
  struct timespec t;
  CHECK(!clock_gettime(CLOCK_MONOTONIC, &t));
  return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

static int handles;
static qaplet_code room(void *ctx) {
  (void)ctx;
  return handles < 3 ? QAPLET_OK : QAPLET_RESOURCE_LIMIT;
}
static void acquired(void *ctx, int watched) {
  (void)ctx;
  (void)watched;
  CHECK(++handles <= 3);
}
static void retired(void *ctx, int watched, int error) {
  (void)ctx;
  (void)watched;
  CHECK(!error && --handles >= 0);
}
static const qaplet_tcp_owner owner = {NULL, room, acquired, retired, BLOCK};

/* Raw descriptors are independently owned. Never send on a borrowed fd. */
typedef struct {
  int raw;
  qaplet_tcp tcp;
} endpoint;

static short wait_for(endpoint *s, int wrapped, short events) {
  struct pollfd p = wrapped ? qaplet_tcp_watch(&s->tcp, events)
                            : (struct pollfd){s->raw, events, 0};
  CHECK(p.fd >= 0 && p.events == events);
  int rc;
  do rc = poll(&p, 1, 2000); while (rc < 0 && errno == EINTR);
  CHECK(rc == 1 && !(p.revents & POLLNVAL));
  return p.revents;
}

static void open_pair(endpoint *a, endpoint *b, int wrapped) {
  endpoint server = {0};
  if (wrapped) {
    CHECK(!qaplet_tcp_listen(&server.tcp, &owner));
    CHECK(!qaplet_tcp_connect(&a->tcp, &owner, server.tcp.port));
    CHECK(!qaplet_tcp_finish(&a->tcp, wait_for(a, 1, POLLOUT)));
    CHECK(wait_for(&server, 1, POLLIN) & POLLIN);
    CHECK(!qaplet_tcp_accept(&server.tcp, &b->tcp));
    CHECK(!qaplet_tcp_close(&server.tcp) && handles == 2);
    return;
  }
  int flags = SOCK_NONBLOCK | SOCK_CLOEXEC;
  struct sockaddr_in addr = {.sin_family = AF_INET,
                             .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  socklen_t len = sizeof(addr);
  server.raw = socket(AF_INET, SOCK_STREAM | flags, 0);
  CHECK(server.raw >= 0 && !bind(server.raw, (void *)&addr, len));
  CHECK(!listen(server.raw, 1) && !getsockname(server.raw, (void *)&addr, &len));
  CHECK(len == sizeof(addr) && addr.sin_port && addr.sin_addr.s_addr == htonl(INADDR_LOOPBACK));
  a->raw = socket(AF_INET, SOCK_STREAM | flags, 0);
  CHECK(a->raw >= 0);
  CHECK(!connect(a->raw, (void *)&addr, len) || errno == EINPROGRESS);
  CHECK(wait_for(a, 0, POLLOUT) & POLLOUT);
  int error;
  socklen_t n = sizeof(error);
  CHECK(!getsockopt(a->raw, SOL_SOCKET, SO_ERROR, &error, &n) && !error);
  CHECK(wait_for(&server, 0, POLLIN) & POLLIN);
  b->raw = accept4(server.raw, (void *)&addr, &len, flags);
  CHECK(b->raw >= 0 && len == sizeof(addr) && addr.sin_addr.s_addr == htonl(INADDR_LOOPBACK));
  CHECK(!close(server.raw));
}

static size_t step(endpoint *s, int wrapped, int writing, unsigned char *buf, size_t len) {
  for (int attempt = 0; attempt < 16; ++attempt) {
    if (wrapped) {
      uint64_t budget = len;
      size_t n;
      qaplet_code rc = writing ? qaplet_tcp_write(&s->tcp, buf, len, &budget, &n)
                               : qaplet_tcp_read(&s->tcp, buf, len, &budget, &n);
      CHECK(n <= len && budget == len - n);
      if (rc == QAPLET_OK) return n;
      CHECK(rc == QAPLET_BUSY && !n);
    } else {
      ssize_t n = writing ? send(s->raw, buf, len, MSG_NOSIGNAL)
                          : recv(s->raw, buf, len, 0);
      if (n >= 0) return (size_t)n;
    }
    if (errno == EINTR) continue;
    CHECK(errno == EAGAIN || errno == EWOULDBLOCK);
    wait_for(s, wrapped, writing ? POLLOUT : POLLIN);
  }
  CHECK(0);
  return 0;
}

/* Drain each successful send before issuing another, including short sends. */
static void transfer(endpoint *src, endpoint *dst, int wrapped,
                     unsigned char *out, unsigned char *in, size_t len) {
  size_t sent = 0, got = 0;
  while (sent < len) {
    size_t n = step(src, wrapped, 1, out + sent, len - sent > BLOCK ? BLOCK : len - sent);
    CHECK(n);
    sent += n;
    while (got < sent) {
      n = step(dst, wrapped, 0, in + got, sent - got);
      CHECK(n);
      got += n;
    }
  }
}

static void fin(endpoint *src, endpoint *dst, int wrapped) {
  unsigned char byte;
  if (wrapped) CHECK(!qaplet_tcp_shutdown_write(&src->tcp) && src->tcp.write_shutdown);
  else CHECK(!shutdown(src->raw, SHUT_WR));
  CHECK(wait_for(dst, wrapped, POLLIN) & (POLLIN | POLLHUP));
  CHECK(!step(dst, wrapped, 0, &byte, 1));
  CHECK(!wrapped || dst->tcp.read_eof);
}

static int compare(const void *a, const void *b) {
  uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
  return (x > y) - (x < y);
}

static void run(int wrapped, int rep, int bytes, int rounds) {
  endpoint a = {0}, b = {0};
  open_pair(&a, &b, wrapped);
  /* As in tests/native/tcp_transport.c, tune both sockets before the probe.
   * A drain between small writes otherwise stalls on delayed ACKs. */
  int one = 1;
  CHECK(!setsockopt(wrapped ? a.tcp.fd : a.raw, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one)));
  CHECK(!setsockopt(wrapped ? b.tcp.fd : b.raw, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one)));
  int warmup = rounds / 8;
  uint64_t total = 0;
  for (int i = 0; i < warmup + rounds; ++i) {
    memcpy(request, &i, sizeof(i));
    uint64_t start = now_ns();
    transfer(&a, &b, wrapped, request, echo, bytes);
    transfer(&b, &a, wrapped, echo, reply, bytes);
    uint64_t elapsed = now_ns() - start;
    CHECK(!memcmp(request, echo, bytes) && !memcmp(request, reply, bytes));
    if (i >= warmup) {
      samples[i - warmup] = elapsed;
      total += elapsed;
    }
  }
  fin(&a, &b, wrapped);
  unsigned char ack = 0x5a, received = 0;
  transfer(&b, &a, wrapped, &ack, &received, 1);
  CHECK(received == ack);
  fin(&b, &a, wrapped);
  if (wrapped) CHECK(!qaplet_tcp_close(&a.tcp) && !qaplet_tcp_close(&b.tcp) && !handles);
  else CHECK(!close(a.raw) && !close(b.raw));

  CHECK(total);
  qsort(samples, rounds, sizeof(*samples), compare);
  uint64_t payload = 2ull * bytes * rounds;
  printf("%s,%s,%d,%d,%d,%d,%d,%" PRIu64 ",%" PRIu64 ",%.6f,%.6f,%.3f,%.3f,%.3f,ok,ok\n",
         IsWindows() ? "windows" : "linux", wrapped ? "qaplet" : "cosmocc",
         bytes, BLOCK, rep, warmup, rounds, payload, total, payload * 1e9 / total / 1048576,
         total / 1000.0 / rounds, samples[rounds / 2 - 1] / 1000.0,
         samples[(95 * rounds - 1) / 100] / 1000.0, samples[(99 * rounds - 1) / 100] / 1000.0);
  CHECK(!fflush(stdout));
}

int main(void) {
  const int sizes[] = {64, 1024, 16384, 65536, MAX_BYTES};
  unsigned seed = 42;
  for (int i = 0; i < MAX_BYTES; ++i) {
    seed = seed * 1664525u + 1013904223u;
    request[i] = seed >> 24;
  }
  puts("os,path,bytes,block_bytes,rep,warmup,rounds,payload_bytes,elapsed_ns,MiB_s,"
       "mean_rtt_us,p50_rtt_us,p95_rtt_us,p99_rtt_us,contents,half_close");
  for (size_t i = 0; i < sizeof(sizes) / sizeof(*sizes); ++i) {
    int rounds = 16 * MAX_BYTES / sizes[i];
    if (rounds > MAX_ROUNDS) rounds = MAX_ROUNDS;
    for (int rep = 1; rep <= REPS; ++rep) {
      int first = (rep + i + 1) % 2;
      run(first, rep, sizes[i], rounds);
      run(!first, rep, sizes[i], rounds);
    }
  }
  return 0;
}
