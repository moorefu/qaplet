/* SPDX-License-Identifier: MIT */
/* Private to net_socket.c. Only the loop owner may change stream membership.
 * Release the runtime lock across a kernel wait, never across registration.
 * No kernel cookie points at runtime, stream or JS memory. */
#include "net_wait.h"
#include <stdbool.h>
#include <stdlib.h>
#include <unistd.h>
#ifdef __COSMOPOLITAN__
#include "libc/nt/dll.h"
#include "libc/nt/struct/pollfd.h"
#include "libc/sysv/pib.h"
#endif

enum { AUTOMATIC = 1, PORTABLE, LINUX_LT, WINDOWS_SET, UNAVAILABLE };

static int backend(qaplet_runtime *r) {
  if (!r->net_backend) {
    const char *v = getenv("QAPLET_NET_BACKEND");
    r->net_backend = !v || !*v || !strcmp(v, "auto") ? AUTOMATIC :
                     !strcmp(v, "poll") ? PORTABLE : UNAVAILABLE;
#ifdef __COSMOPOLITAN__
    if (IsLinux() && v && !strcmp(v, "epoll")) r->net_backend = LINUX_LT;
#if defined(__x86_64__)
    if (IsWindows() && v && !strcmp(v, "wsapoll")) r->net_backend = WINDOWS_SET;
#endif
#endif
  }
  return r->net_backend;
}

static void retire_backend(qaplet_runtime *r) {
  if (!r->net_epoll_plus_one) return;
  int fd = r->net_epoll_plus_one - 1;
  r->net_epoll_plus_one = 0;
  qaplet_tcp_owner owner = qaplet_tcp_m2_locked(r);
  int error = close(fd) ? errno : 0;
  owner.retired(owner.context, 0, error);
}

/* Do not let an optional accelerator reserve the two slots needed for low-fd relocation.
 * This runs on the owner before accept/connect, never on an issuing worker. */
static void yield_backend(qaplet_runtime *r) {
  if (r->net_epoll_plus_one && r->net_backend == AUTOMATIC &&
      !qaplet_native_handles_room_locked(r, 2)) {
    retire_backend(r);
    for (stream *s = r->net_sockets; s; s = s->next) s->registered = 0;
    r->net_backend = PORTABLE;
  }
}

#ifdef __COSMOPOLITAN__
/* 5.1 supplies Linux syscall thunks but no public epoll header. */
struct lt_event {
  uint32_t events;
  uint64_t cookie;
}
#ifdef __x86_64__
__attribute__((packed))
#endif
;
#ifdef __x86_64__
_Static_assert(sizeof(struct lt_event) == 12, "Linux x64");
#else
_Static_assert(sizeof(struct lt_event) == 16, "Linux arm64");
#endif
extern long sys_epoll_create1(int);
extern long sys_epoll_ctl(int, int, int, struct lt_event *);
extern long sys_epoll_pwait(int, struct lt_event *, int, int, void *, size_t);

static int prepare_lt(qaplet_runtime *r) {
  if (!r->net_epoll_plus_one) {
    if (!qaplet_native_handles_room_locked(r, r->net_backend == AUTOMATIC ? 3 : 1)) { errno = EMFILE; return 0; }
    int fd = sys_epoll_create1(02000000); /* CLOEXEC */
    if (fd < 0) return 0;
    qaplet_tcp_owner owner = qaplet_tcp_m2_locked(r);
    owner.acquired(owner.context, 0);
    fd = qaplet_net_private_fd_locked(r, fd);
    if (fd < 0) return 0;
    r->net_epoll_plus_one = fd + 1;
    struct lt_event wake = {1, 0};
    if (sys_epoll_ctl(fd, 1, r->wake_fd[0], &wake)) return 0;
  }
  for (stream *s = r->net_sockets; s; s = s->next) {
    /* The transport can retire before JS error delivery. Linux removes
     * watches on final close. Never DEL a stale fd or its replacement. */
    if (s->client.socket.fd < 0) { s->registered = 0; continue; }
    short want = interest(s);
    if (want == s->registered) continue;
    int op = !want ? 2 : s->registered ? 3 : 1; /* DEL, MOD, ADD */
    struct lt_event ev = {want, s->id};
    if (sys_epoll_ctl(r->net_epoll_plus_one - 1, op, s->client.socket.fd, &ev)) return 0;
    s->registered = want;
  }
  return 1;
}

static int wait_lt(qaplet_runtime *r, struct pollfd *wake, int ms) {
  struct lt_event events[QAPLET_NET_MAX + 1];
  int fd = r->net_epoll_plus_one - 1;
  pthread_mutex_unlock(&r->mutex);
  int n = sys_epoll_pwait(fd, events, QAPLET_NET_MAX + 1, ms, NULL, 8);
  int error = errno;
  pthread_mutex_lock(&r->mutex);
  for (int i = 0; i < n; ++i) {
    if (!events[i].cookie) {
      if (wake) wake->revents = events[i].events;
      continue;
    }
    /* IDs never repeat within a runtime, even if the fd was recycled. */
    for (stream *s = r->net_sockets; s; s = s->next) {
      if (s->id != events[i].cookie) continue;
      s->events |= events[i].events;
      if (wake) r->net_sampled = 1;
      break;
    }
  }
  errno = error;
  return n;
}

#ifdef __x86_64__
/* Borrow socket handles only while the owner pins all descriptors. Never
 * associate libc's sockets with a second completion port. Winsock masks
 * differ from poll(2). A failed provider call must not leak stale flags. */
static int windows_set(struct pollfd *fds, nfds_t n, int ms) {
  struct sys_pollfd_nt set[QAPLET_NET_MAX + 1];
  intptr_t ws = GetModuleHandleW(u"ws2_32.dll");
  int (__attribute__((ms_abi)) *wait_set)(struct sys_pollfd_nt *, uint32_t, int) =
      ws ? (void *)GetProcAddress(ws, "WSAPoll") : NULL;
  if (!wait_set || !n || n > QAPLET_NET_MAX + 1) return -1;
  struct Fds *table = &__get_pib()->fds;
  for (unsigned i = 0; i < n; ++i) {
    unsigned fd = fds[i].fd;
    if (fd >= table->n || table->p[fd].kind != kFdSocket) return -1;
    short mask = (fds[i].events & POLLIN ? 0x100 : 0) |
                 (fds[i].events & POLLOUT ? 0x10 : 0);
    set[i] = (struct sys_pollfd_nt){table->p[fd].handle, mask, 0};
  }
  int rc = wait_set(set, n, ms);
  if (rc > 0) for (unsigned i = 0; i < n; ++i) {
    short mask = set[i].revents;
    fds[i].revents = (mask & 0x100 ? POLLIN : 0) | (mask & 0x10 ? POLLOUT : 0) |
                     (mask & 1 ? POLLERR : 0) | (mask & 2 ? POLLHUP : 0) |
                     (mask & 4 ? POLLNVAL : 0);
  }
  return rc;
}
#endif
#endif
