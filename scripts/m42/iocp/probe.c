/* SPDX-License-Identifier: MIT
 * Standalone Windows x64 completion experiment. No libc descriptors. */
#define _COSMO_SOURCE 1
#include <arpa/inet.h>
#include <inttypes.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#include "libc/dce.h"
#include "nt_completion.h"

#ifdef __x86_64__
#include "libc/nt/accounting.h"
#include "libc/nt/enum/sio.h"
#include "libc/nt/enum/wsaid.h"
#include "libc/nt/errors.h"
#include "libc/nt/thread.h"
#include "libc/nt/winsock.h"

/* Pinned 5.1.0 exports these Winsock names via import slots (see M4.1). */
__msabi extern typeof(__sys_bind_nt) *const __imp_bind;
__msabi extern typeof(__sys_listen_nt) *const __imp_listen;
__msabi extern typeof(__sys_getsockname_nt) *const __imp_getsockname;
__msabi extern typeof(__sys_setsockopt_nt) *const __imp_setsockopt;
__msabi extern typeof(__sys_shutdown_nt) *const __imp_shutdown;
__msabi extern typeof(__sys_closesocket_nt) *const __imp_closesocket;

/* Get provider functions from the very sockets which submit the requests. */
typedef bool32 __msabi (*AcceptFn)(uint64_t, uint64_t, void *, uint32_t,
                                   uint32_t, uint32_t, uint32_t *, struct NtOverlapped *);
typedef bool32 __msabi (*ConnectFn)(uint64_t, const struct sockaddr *, int,
                                    void *, uint32_t, uint32_t *, struct NtOverlapped *);

enum { PAIRS = 64, LIMIT = 1500, ADDRESS = sizeof(struct sockaddr_in) + 16 };
enum state { IDLE, ACCEPT, CONNECT, SEND, RECEIVE, RETIRED };
struct slot {
  uint64_t socket;
  struct NtOverlapped ov;
  enum state state;
  uint32_t flags, bytes;
  char data[2 * ADDRESS];
};
static struct slot slots[1 + 2 * PAIRS];
#define LISTENER (&slots[0])
#define CLIENT(i) (&slots[1 + 2 * (i)])
#define SERVER(i) (&slots[2 + 2 * (i)])
static int64_t port;
static uint32_t live_handles;
static int submitted, drained, opened, closed, immediate, aborted, late;
static struct sockaddr_in local = {.sin_family = AF_INET}, target;
static AcceptFn accept_ex;

#define CHECK(test) do { if (!(test)) { \
  fprintf(stderr, "line %d: %s failed (last error %u)\n", __LINE__, #test, GetLastError()); \
  return 0; \
} } while (0)

static uint64_t stamp(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1000000000ull + t.tv_nsec;
}

static uint64_t cpu_us(void) {
  struct rusage r = {0};
  getrusage(RUSAGE_SELF, &r);
  return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000ull +
         r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}

static int create(struct slot *s) {
  CHECK(s->state == IDLE && s->socket == UINT64_MAX);
  s->socket = WSASocket(AF_INET, SOCK_STREAM, IPPROTO_TCP, NULL, 0,
                        kNtWsaFlagOverlapped | kNtWsaFlagNoHandleInherit);
  CHECK(s->socket != UINT64_MAX);
  ++opened;
  CHECK(CreateIoCompletionPort(s->socket, port, s - slots + 1, 1) == port);
  return 1;
}

static int release(struct slot *s) {
  int result = __imp_closesocket(s->socket);
  s->socket = UINT64_MAX;
  CHECK(!result);
  ++closed;
  return 1;
}

static int extension(struct slot *s, struct NtGuid id, void *fn) {
  uint32_t size;
  CHECK(!WSAIoctl(s->socket, kNtSioGetExtensionFunctionPointer, &id, sizeof(id),
                  fn, sizeof(void *), &size, NULL, NULL));
  CHECK(size == sizeof(void *));
  return 1;
}

/* No skip-on-success mode. Inline success also incurs exactly one packet. */
static int track(struct slot *s, enum state state, int success) {
  if (success) ++immediate;
  else CHECK(WSAGetLastError() == kNtErrorIoPending);
  s->state = state;
  ++submitted;
  return 1;
}

static int take(struct qaplet_nt_packet *p, unsigned ms) {
  int result = qaplet_nt_take(port, ms, p);
  if (result != 1) {
    fprintf(stderr, "dequeue rc=%d error=%u\n", result, p->error);
    return 0;
  }
  CHECK(p->operation && p->key && p->key <= sizeof(slots) / sizeof(*slots));
  struct slot *s = &slots[p->key - 1];
  CHECK(p->operation == &s->ov && s->state != IDLE);
  ++drained;
  s->state = IDLE;
  return 1;
}

/* A phase can complete in either order. Other armed reads must stay quiet. */
static int finish(struct slot *a, struct slot *b) {
  while (a->state != IDLE || (b && b->state != IDLE)) {
    struct qaplet_nt_packet p;
    CHECK(take(&p, LIMIT));
    struct slot *s = &slots[p.key - 1];
    CHECK(s == a || s == b);
    if (p.error) fprintf(stderr, "I/O error=%u\n", p.error);
    CHECK(!p.error);
    s->bytes = p.bytes;
  }
  return 1;
}

static int connect_pair(int i) {
  struct slot *l = LISTENER, *c = CLIENT(i), *s = SERVER(i);
  ConnectFn connect_ex;
  CHECK(l->state == IDLE && create(c) && create(s));
  c->ov = (struct NtOverlapped){0};
  CHECK(!__imp_bind(c->socket, &local, sizeof(local)));
  CHECK(extension(c, (struct NtGuid)WSAID_CONNECTEX, &connect_ex));
  l->ov = (struct NtOverlapped){0};
  CHECK(track(l, ACCEPT, accept_ex(l->socket, s->socket, l->data, 0, ADDRESS,
                                    ADDRESS, &l->bytes, &l->ov)));
  CHECK(track(c, CONNECT, connect_ex(c->socket, (void *)&target, sizeof(target),
                                     NULL, 0, NULL, &c->ov)));
  CHECK(finish(l, c) && !l->bytes && !c->bytes);
  CHECK(!__imp_setsockopt(c->socket, SOL_SOCKET, kNtSoUpdateConnectContext, NULL, 0));
  CHECK(!__imp_setsockopt(s->socket, SOL_SOCKET, kNtSoUpdateAcceptContext,
                          &l->socket, sizeof(l->socket)));
  return 1;
}

static int transfer(struct slot *s, enum state state, unsigned length) {
  CHECK(s->state == IDLE && length && length <= sizeof(s->data));
  struct NtIovec buf = {length, s->data};
  s->ov = (struct NtOverlapped){0};
  s->flags = 0;
  int result = state == SEND
      ? WSASend(s->socket, &buf, 1, NULL, 0, &s->ov, NULL)
      : WSARecv(s->socket, &buf, 1, NULL, &s->flags, &s->ov, NULL);
  return track(s, state, !result);
}

/* Force multiple receive completions. Never assume TCP preserves writes. */
static int exchange(struct slot *from, struct slot *to, const char *text) {
  size_t length = strlen(text), sent = 0, got = 0;
  CHECK(length <= sizeof(from->data));
  while (sent < length) {
    memcpy(from->data, text + sent, length - sent);
    CHECK(transfer(from, SEND, length - sent) && finish(from, NULL));
    CHECK(from->bytes && from->bytes <= length - sent);
    sent += from->bytes;
  }
  CHECK(!__imp_shutdown(from->socket, SHUT_WR));
  for (;;) {
    CHECK(transfer(to, RECEIVE, 3) && finish(to, NULL));
    if (!to->bytes) break;
    CHECK(to->bytes <= 3 && to->bytes <= length - got);
    CHECK(!memcmp(to->data, text + got, to->bytes));
    got += to->bytes;
  }
  CHECK(got == length);
  return 1;
}

struct producer {
  int control, ok;
  uint64_t started;
};

static void *delayed(void *arg) {
  struct producer *p = arg;
  struct NtIovec buf = {1, "q"};
  uint32_t sent = 0;
  usleep(2000);
  p->started = stamp();
  if (p->control) p->ok = qaplet_nt_post(port);
  else {
    /* Match m41/reactor.c's synchronous one-byte peer, outside the backend. */
    p->ok = !WSASend(CLIENT(PAIRS - 1)->socket, &buf, 1, &sent, 0, NULL, NULL)
            && sent == 1;
  }
  return NULL;
}

static int measure(void) {
  struct slot *tail = SERVER(PAIRS - 1);
  uint32_t timeout = LIMIT;
  CHECK(!__imp_setsockopt(CLIENT(PAIRS - 1)->socket, SOL_SOCKET, SO_SNDTIMEO,
                          &timeout, sizeof(timeout)));
  for (int i = 0; i < PAIRS; ++i) CHECK(transfer(SERVER(i), RECEIVE, 1));
  for (int rep = -2; rep < 9; ++rep) {
    struct producer p = {.control = rep == -2};
    struct qaplet_nt_packet event;
    pthread_t worker;
    CHECK(!pthread_create(&worker, NULL, delayed, &p));
    int ok = p.control ? qaplet_nt_take(port, LIMIT, &event) : finish(tail, NULL);
    uint64_t end = stamp();
    /* A live producer borrows p. Never unwind the stack or close the
     * port if the join could not prove it has stopped. */
    if (pthread_join(worker, NULL)) _exit(2);
    CHECK(p.ok && ok == 1 && end >= p.started);
    if (p.control) {
      CHECK(!event.operation && !event.key && !event.bytes && !event.error);
      printf("post_ns=%" PRIu64 "\n", end - p.started);
    } else {
      CHECK(tail->bytes == 1 && tail->data[0] == 'q');
      printf("wake,%d,%d,%" PRIu64 "\n", PAIRS, rep, end - p.started);
      CHECK(transfer(tail, RECEIVE, 1));
    }
  }
  return 1;
}

static int retire(struct slot *s) {
  CHECK(s->state != IDLE && s->state != RETIRED);
  s->state = RETIRED; /* terminal at the application boundary, storage still live */
  if (!CancelIoEx(s->socket, &s->ov))
    CHECK(GetLastError() == kNtErrorNotFound);
  return 1;
}

static int cancel_one(struct slot *s, int completed) {
  CHECK(retire(s));
  struct qaplet_nt_packet p;
  CHECK(take(&p, LIMIT) && p.operation == &s->ov);
  if (completed) {
    CHECK(!p.error && p.bytes == 1 && s->data[0] == 'q');
    ++late;
  } else {
    CHECK(p.error == kNtErrorOperationAborted);
    ++aborted;
  }
  return 1;
}

static int exercise(void) {
  uint32_t len = sizeof(target);
  local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  port = CreateIoCompletionPort(-1, 0, 0, 1);
  CHECK(port && create(LISTENER));
  CHECK(!__imp_bind(LISTENER->socket, &local, sizeof(local)));
  CHECK(!__imp_listen(LISTENER->socket, 4));
  CHECK(!__imp_getsockname(LISTENER->socket, &target, &len));
  CHECK(extension(LISTENER, (struct NtGuid)WSAID_ACCEPTEX, &accept_ex));
  for (int i = 0; i < PAIRS; ++i) CHECK(connect_pair(i));
  CHECK(exchange(CLIENT(0), SERVER(0), "half close"));
  CHECK(exchange(SERVER(0), CLIENT(0), "still writable"));
  /* Replace the closed pair before measuring 64 live reads. */
  CHECK(release(SERVER(0)) && release(CLIENT(0)) && connect_pair(0));
  CHECK(measure());
  struct qaplet_nt_packet p;
  CHECK(GetProcessHandleCount(GetCurrentProcess(), &live_handles));
  /* Match M4.1 wait. The final expiration is the deadline for read 0. */
  for (int i = -1; i < 3; ++i) {
    uint64_t cpu = cpu_us(), begin = stamp();
    CHECK(qaplet_nt_take(port, 180, &p) == 0 && submitted - drained == PAIRS);
    uint64_t elapsed = stamp() - begin;
    printf("wait,%d,%d,%" PRIu64 ",%" PRIu64 "\n", PAIRS, i, elapsed, cpu_us() - cpu);
  }
  CHECK(cancel_one(SERVER(0), 0));
  CHECK(cancel_one(SERVER(1), 0));

  /* The opposite race: cancel after an inline send, before its packet.
   * Its peer has no armed read. No more traffic on this pair. */
  struct slot *client = CLIENT(0);
  client->data[0] = 'q';
  int before = immediate;
  CHECK(transfer(client, SEND, 1) && immediate == before + 1);
  CHECK(cancel_one(client, 1));
  CHECK(submitted - drained == PAIRS - 2);
  return 1;
}

static int cleanup(void) {
  int ok = 1;
  /* Cancel before closing peers so FIN cannot win the race. Keep all
   * OVERLAPPEDs and buffers live across close and the final drain. */
  for (unsigned i = 0; i < sizeof(slots) / sizeof(*slots); ++i) {
    struct slot *s = &slots[i];
    if (s->state != IDLE && s->state != RETIRED && !retire(s)) ok = 0;
  }
  for (unsigned i = 0; i < sizeof(slots) / sizeof(*slots); ++i) {
    struct slot *s = &slots[i];
    if (s->socket == UINT64_MAX) continue;
    if (!release(s)) ok = 0;
  }
  struct qaplet_nt_packet p;
  while (drained < submitted) {
    if (!take(&p, LIMIT)) {
      ok = 0;
      break;
    }
    if (p.error == kNtErrorOperationAborted) ++aborted;
    else {
      fprintf(stderr, "shutdown key=%" PRIu64 " error=%u bytes=%u\n", p.key, p.error, p.bytes);
      ok = 0;
    }
  }
  if (port) {
    if (qaplet_nt_take(port, 0, &p) != 0) ok = 0;
    if (!CloseHandle(port)) ok = 0;
  }
  uint32_t after;
  CHECK(GetProcessHandleCount(GetCurrentProcess(), &after));
  printf("handles_live=%u handles_after=%u\n", live_handles, after);
  printf("opened=%d closed=%d submitted=%d immediate=%d drained=%d aborted=%d late=%d\n",
         opened, closed, submitted, immediate, drained, aborted, late);
  CHECK(ok && opened == closed && submitted == drained);
  return 1;
}

static int probe(void) {
  struct NtWsaData data;
  CHECK(!WSAStartup(0x0202, &data));
  for (unsigned i = 0; i < sizeof(slots) / sizeof(*slots); ++i)
    slots[i].socket = UINT64_MAX;
  int ok = exercise();
  int clean = cleanup();
  CHECK(!WSACleanup());
  CHECK(ok && clean && aborted == PAIRS && late == 1);
  puts("PASS connect accept send recv half-close post timeout cancel late shutdown");
  return 1;
}
#endif

int main(void) {
#ifdef __x86_64__
  if (IsWindows()) return !probe();
#endif
  puts("not-run: requires Windows x64");
  return 77;
}
