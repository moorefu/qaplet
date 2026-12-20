/* SPDX-License-Identifier: MIT
 * A5 stand-in for established readers only. No runtime, JS, TLS or DNS. */
#define _COSMO_SOURCE 1
#include <arpa/inet.h>
#include <errno.h>
#include <inttypes.h>
#include <netinet/in.h>
#include <poll.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

enum { QAPLET_TCP_LISTENING, QAPLET_TCP_CONNECTING, QAPLET_TCP_CONNECTED, READ_DATA };
typedef struct { int fd, state, read_eof, write_shutdown; } qaplet_tcp;
typedef struct stream {
  struct stream *next;
  struct { qaplet_tcp socket; } client;
  uint32_t id;
  int closing, error, retry, paused, eof, head, ending;
  short want, events, registered;
} stream;
typedef struct {
  pthread_mutex_t mutex;
  stream *net_sockets;
  int wake_fd[2], net_backend, net_epoll_plus_one, net_sampled, handles;
} qaplet_runtime;
typedef struct {
  void *context;
  void (*acquired)(void *, int);
  void (*retired)(void *, int, int);
} qaplet_tcp_owner;
static void acquire(void *p, int unused) { ++((qaplet_runtime *)p)->handles; }
static void retire(void *p, int unused, int error) {
  if (error) abort();
  --((qaplet_runtime *)p)->handles;
}
static qaplet_tcp_owner qaplet_tcp_m2_locked(qaplet_runtime *r) {
  return (qaplet_tcp_owner){r, acquire, retire};
}
static int qaplet_native_handles_room_locked(qaplet_runtime *r, int n) {
  return r->handles + n <= 1;
}
static short interest(stream *);
#include "net_backend.h"
#include "watch.inc"
#include "sleep.inc"

static stream readers[QAPLET_NET_MAX];
static struct pollfd fds[QAPLET_NET_MAX + 1];
static qaplet_runtime rt = {.mutex = PTHREAD_MUTEX_INITIALIZER};
static uint64_t ns(void) {
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
  return t.tv_sec * 1000000000ull + t.tv_nsec;
}
static uint64_t cpu(void) {
  struct rusage r;
  if (getrusage(RUSAGE_SELF, &r)) abort();
  return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000ull +
         r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}

/* Match m41/owner.h early-return deadline handling. */
static int drive(int ms, int *calls) {
  uint64_t end = ns() + ms * 1000000ull;
  *calls = 0;
  for (;;) {
    fds[0] = (struct pollfd){rt.wake_fd[0], POLLIN, 0};
    ++*calls;
    int rc = qaplet_net_sleep_locked(&rt, fds, 1, ms);
    uint64_t now = ns();
    if (rc || now >= end) return rc;
    ms = (int)((end - now + 999999) / 1000000);
  }
}

int main(int argc, char **argv) {
  if (argc != 4) return 2;
  int count = atoi(argv[1]), port = atoi(argv[2]), rounds = atoi(argv[3]);
  if (count < 1 || count > QAPLET_NET_MAX || port < 1 || port > 65535 ||
      rounds < 1 || rounds > 50) return 2;
  int mode = backend(&rt);
  if (mode != PORTABLE && mode != LINUX_LT && mode != WINDOWS_SET) return 2;
  struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(port),
                             .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  for (int i = 0; i <= count; ++i) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0 || connect(fd, (void *)&addr, sizeof(addr))) {
      int err = errno;
      fprintf(stderr, "connected=%d errno=%d %s\n", i, err, strerror(err));
      return err == EMFILE ? 3 : 4;
    }
    if (!i) {
      rt.wake_fd[0] = fd;
    } else {
      stream *s = &readers[i-1];
      s->client.socket = (qaplet_tcp){fd, QAPLET_TCP_CONNECTED, 0, 0};
      s->id = i;
      s->next = rt.net_sockets;
      rt.net_sockets = s;
    }
  }
  pthread_mutex_lock(&rt.mutex);
  int calls, tail = readers[0].client.socket.fd;
  if (drive(1, &calls) || rt.handles != (mode == LINUX_LT)) return 5;
  uint64_t c = cpu(), t = ns();
  if (drive(180, &calls)) return 6;
  printf("idle,%" PRIu64 ",%" PRIu64 ",%d\n", ns()-t, cpu()-c, calls);
  for (int j = -1; j < rounds; ++j) {
    char b;
    t = ns();
    if (send(tail, "q", 1, 0) != 1) return 7;
    int ready = drive(1000, &calls);
    short flags = readers[0].events;
    if (ready != 1 || !(flags & POLLIN) || (flags & (POLLERR|POLLHUP|POLLNVAL)) ||
        recv(tail, &b, 1, 0) != 1 || b != 'q') {
      fprintf(stderr, "ready=%d flags=%#x\n", ready, flags);
      perror("round");
      return 7;
    }
    printf("%d,%" PRIu64 ",%d,%d\n", j, ns()-t, calls, flags);
    readers[0].events = rt.net_sampled = 0;
  }
  retire_backend(&rt);
  pthread_mutex_unlock(&rt.mutex);
  for (int i = 0; i < count; ++i) if (close(readers[i].client.socket.fd)) return 8;
  if (close(rt.wake_fd[0]) || rt.handles) return 9;
  return 0;
}
