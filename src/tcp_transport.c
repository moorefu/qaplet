/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "tcp_transport.h"
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <netinet/in.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#ifdef __COSMOPOLITAN__
#include "libc/dce.h"
#include "libc/nt/errors.h"
#endif

#ifdef QAPLET_TCP_M2
#include "runtime_internal.h"

static qaplet_code room_locked(void *context) {
  qaplet_runtime *r = context;
  if (!r || !r->m2_enabled || r->snapshot.lifecycle != QAPLET_OPEN || r->loop_closed)
    return QAPLET_BAD_STATE;
  if (!qaplet_native_handles_room_locked(r, 1) ||
      r->reactor_registrations >= r->m2_limits.reactor_registrations)
    return QAPLET_RESOURCE_LIMIT;
  return QAPLET_OK;
}

static void acquired_locked(void *context, int watched) {
  qaplet_runtime *r = context;
  if (++r->native_handles > r->native_handles_peak)
    r->native_handles_peak = r->native_handles;
  if (watched && ++r->reactor_registrations > r->reactor_registrations_peak)
    r->reactor_registrations_peak = r->reactor_registrations;
}

static void retired_locked(void *context, int watched, int error) {
  qaplet_runtime *r = context;
  --r->native_handles;
  if (watched) --r->reactor_registrations;
  if (error) {
    ++r->native_uncertain_handles;
    if (!r->cleanup_reason) {
      r->cleanup_reason = QAPLET_IO_ERROR;
      r->cleanup_error = error;
      r->process_cleanup_error_domain = QAPLET_ERROR_DOMAIN_ERRNO;
    }
  }
}

qaplet_tcp_owner qaplet_tcp_m2_locked(qaplet_runtime *r) {
  return (qaplet_tcp_owner){r, room_locked, acquired_locked, retired_locked,
                            r->m2_limits.io_block_bytes};
}
#endif

static int defer_io(int error) {
  return error == EAGAIN || error == EWOULDBLOCK || error == EINTR;
}

static int live(const qaplet_tcp *s) {
  return s->state == QAPLET_TCP_LISTENING || s->state == QAPLET_TCP_CONNECTING ||
         s->state == QAPLET_TCP_CONNECTED;
}

static int release_fd(const qaplet_tcp_owner *owner, int fd, int watched) {
  int error = close(fd) ? errno : 0;
  owner->retired(owner->context, watched, error);
  return error;
}

static qaplet_code retire(qaplet_tcp *s, qaplet_tcp_state state, int error) {
  if (!s) return QAPLET_INVALID_ARGUMENT;
  if (!live(s) && s->state != QAPLET_TCP_NEW)
    return s->close_error ? QAPLET_IO_ERROR : QAPLET_OK;
  /* Invalidate before the one close attempt. Even on EINTR the number
   * might already refer to another resource. Keep both errors. */
  int fd = live(s) ? s->fd : -1;
  s->state = state;
  s->error = error;
  s->fd = -1;
  if (fd >= 0) {
    int close_error = release_fd(s->owner, fd, 1);
    if (!s->close_error) s->close_error = close_error;
    s->owner = NULL;
  }
  return error || s->close_error ? QAPLET_IO_ERROR : QAPLET_OK;
}

qaplet_code qaplet_tcp_close(qaplet_tcp *s) {
  return retire(s, QAPLET_TCP_CLOSED, 0);
}

qaplet_code qaplet_tcp_cancel(qaplet_tcp *s) {
  return retire(s, QAPLET_TCP_CANCELLED, 0);
}

static qaplet_code fail(qaplet_tcp *s, int error) {
  return retire(s, QAPLET_TCP_FAILED, error);
}

static struct sockaddr_in loopback(uint16_t port) {
  struct sockaddr_in address = {0};
  address.sin_family = AF_INET;
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  address.sin_port = htons(port);
  return address;
}

static qaplet_code acquire(qaplet_tcp *s, const qaplet_tcp_owner *owner,
                           qaplet_tcp_state state, int listener, int family) {
  if (!s || !owner || !owner->room || !owner->acquired || !owner->retired || !owner->block_bytes)
    return QAPLET_INVALID_ARGUMENT;
  if (s->state != QAPLET_TCP_NEW) return QAPLET_BAD_STATE;
  qaplet_code code = owner->room(owner->context);
  if (code) return code;

  struct sockaddr_in remote;
  socklen_t size = sizeof(remote);
  int flags = SOCK_NONBLOCK | SOCK_CLOEXEC;
  int fd = listener < 0 ? socket(family, SOCK_STREAM | flags, 0)
                        : accept4(listener, (void *)&remote, &size, flags);
  if (fd < 0) {
    int error = errno;
    if (listener >= 0 && defer_io(error)) return QAPLET_BUSY;
    return fail(s, error);
  }
  /* Match the Loop waker. Count both descriptors during relocation, but
   * only the private copy gets a watch. Never publish a standard fd. */
  int low = -1;
  if (fd < 3) {
    low = fd;
    owner->acquired(owner->context, 0);
    code = owner->room(owner->context);
    fd = code ? -1 : fcntl(low, F_DUPFD_CLOEXEC, 3);
    if (fd < 0) {
      int error = code ? 0 : errno;
      s->close_error = release_fd(owner, low, 0);
      if (code && !s->close_error) return code;
      return fail(s, error);
    }
  }
  s->owner = owner;
  s->fd = fd;
  s->state = state;
  owner->acquired(owner->context, 1);
  if (low >= 0) {
    s->close_error = release_fd(owner, low, 0);
    if (s->close_error) return fail(s, 0);
  }
  if (listener >= 0 && (size != sizeof(remote) || remote.sin_family != AF_INET ||
                        remote.sin_addr.s_addr != htonl(INADDR_LOOPBACK)))
    return fail(s, EACCES);
  return QAPLET_OK;
}

qaplet_code qaplet_tcp_listen(qaplet_tcp *s, const qaplet_tcp_owner *owner) {
  qaplet_code code = acquire(s, owner, QAPLET_TCP_LISTENING, -1, AF_INET);
  if (code) return code;
  struct sockaddr_in local = loopback(0);
  socklen_t size = sizeof(local);
  /* A burst of loopback clients can connect before the next accept.
   * With only one pending slot Windows delays even the second client.
   * Admission still checks the owner's handle and watch limits per peer. */
  enum { pending_clients = 8 };
  if (bind(s->fd, (void *)&local, size) || listen(s->fd, pending_clients) ||
      getsockname(s->fd, (void *)&local, &size)) return fail(s, errno);
  if (size != sizeof(local) || !local.sin_port) return fail(s, EIO);
  s->port = ntohs(local.sin_port);
  return QAPLET_OK;
}

qaplet_code qaplet_tcp_accept(const qaplet_tcp *listener, qaplet_tcp *peer) {
  if (!listener) return QAPLET_INVALID_ARGUMENT;
  if (listener->state != QAPLET_TCP_LISTENING) return QAPLET_BAD_STATE;
  return acquire(peer, listener->owner, QAPLET_TCP_CONNECTED, listener->fd, AF_INET);
}

qaplet_code qaplet_tcp_connect(qaplet_tcp *s, const qaplet_tcp_owner *owner, uint16_t port) {
  static const char local[] = "127.0.0.1";
  return qaplet_tcp_connect_address(s, owner, 4, local, sizeof(local) - 1, port);
}

qaplet_code qaplet_tcp_connect_address(qaplet_tcp *s, const qaplet_tcp_owner *owner,
                                        int family, const char *address, size_t length,
                                        uint16_t port) {
  if (!port || !address || !length) return QAPLET_INVALID_ARGUMENT;
  if (family != 4) return QAPLET_UNSUPPORTED;
  char text[INET_ADDRSTRLEN] = {0};
  if (length >= sizeof(text) || memchr(address, 0, length)) return QAPLET_INVALID_ARGUMENT;
  memcpy(text, address, length);
  struct sockaddr_in remote = {.sin_family = AF_INET, .sin_port = htons(port)};
  if (inet_pton(AF_INET, text, &remote.sin_addr) != 1) return QAPLET_INVALID_ARGUMENT;
  if (remote.sin_addr.s_addr != htonl(INADDR_LOOPBACK)) return QAPLET_UNSUPPORTED;

  qaplet_code code = acquire(s, owner, QAPLET_TCP_CONNECTING, -1, AF_INET);
  if (code) return code;
  /* A retryable I/O error is not evidence of an outstanding connect.
   * Even immediate success goes through the same completion gate. */
  if (connect(s->fd, (void *)&remote, sizeof(remote)) && errno != EINPROGRESS)
    return fail(s, errno);
  return QAPLET_OK;
}

#ifdef QAPLET_NET_SOCKET
qaplet_code qaplet_tcp_connect_numeric(qaplet_tcp *s, const qaplet_tcp_owner *owner,
                                        const char *address, size_t length, uint16_t port) {
  char text[INET6_ADDRSTRLEN] = {0};
  if (!port || !address || !length || length >= sizeof(text) || memchr(address, 0, length))
    return QAPLET_INVALID_ARGUMENT;
  memcpy(text, address, length);
  struct sockaddr_in v4 = {.sin_family = AF_INET, .sin_port = htons(port)};
  struct sockaddr_in6 v6 = {.sin6_family = AF_INET6, .sin6_port = htons(port)};
  int ipv6 = strchr(text, ':') != NULL;
  int family = ipv6 ? AF_INET6 : AF_INET;
  if (inet_pton(family, text, ipv6 ? (void *)&v6.sin6_addr : (void *)&v4.sin_addr) != 1)
    return QAPLET_INVALID_ARGUMENT;
  qaplet_code code = acquire(s, owner, QAPLET_TCP_CONNECTING, -1, family);
  if (code) return code;
  if (connect(s->fd, ipv6 ? (void *)&v6 : (void *)&v4, ipv6 ? sizeof(v6) : sizeof(v4)) &&
      errno != EINPROGRESS) return fail(s, errno);
  return QAPLET_OK;
}
#endif

qaplet_code qaplet_tcp_finish(qaplet_tcp *s, short revents) {
  if (!s) return QAPLET_INVALID_ARGUMENT;
  if (s->state != QAPLET_TCP_CONNECTING) return QAPLET_BAD_STATE;
  if (revents & POLLNVAL) return fail(s, EBADF);
  if (!(revents & (POLLOUT | POLLERR | POLLHUP))) return QAPLET_BUSY;
  int error = 0;
  socklen_t size = sizeof(error);
  if (getsockopt(s->fd, SOL_SOCKET, SO_ERROR, &error, &size))
    return errno == EINTR ? QAPLET_BUSY : fail(s, errno);
  if (size != sizeof(error)) return fail(s, EIO);
#ifdef __COSMOPOLITAN__
  /* Cosmo 5.1 returns the raw Winsock value in a successful SO_ERROR
   * query. Keep the asynchronous refusal consistent with connect errno. */
  if (IsWindows() && error == WSAECONNREFUSED) error = ECONNREFUSED;
#endif
  if (error) return fail(s, error);
  if (!(revents & POLLOUT) || (revents & (POLLERR | POLLHUP))) return fail(s, ECONNABORTED);
  s->state = QAPLET_TCP_CONNECTED;
  return QAPLET_OK;
}

struct pollfd qaplet_tcp_watch(const qaplet_tcp *s, short wanted) {
  short events = 0;
  if (s && s->state == QAPLET_TCP_LISTENING) events = POLLIN;
  if (s && s->state == QAPLET_TCP_CONNECTING) events = POLLOUT;
  if (s && s->state == QAPLET_TCP_CONNECTED) {
    if (!s->read_eof) events |= wanted & POLLIN;
    if (!s->write_shutdown) events |= wanted & POLLOUT;
  }
  return (struct pollfd){events ? s->fd : -1, events, 0};
}

#ifdef __COSMOPOLITAN__
/* Windows send can wait even on O_NONBLOCK. Only the owner retires a socket.
 * Never hold the M2 mutex across poll or use a hangup as write permission. */
static qaplet_code writable(qaplet_tcp *s) {
  struct pollfd p = {s->fd, POLLOUT, 0};
#ifdef QAPLET_TCP_M2
  qaplet_runtime *r = s->owner->room == room_locked ? s->owner->context : NULL;
  if (r) pthread_mutex_unlock(&r->mutex);
#endif
  int ready = poll(&p, 1, 0);
  int error = errno;
#ifdef QAPLET_TCP_M2
  if (r) {
    pthread_mutex_lock(&r->mutex);
    if (r->snapshot.lifecycle != QAPLET_OPEN || r->loop_closed ||
        s->fd != p.fd || s->state != QAPLET_TCP_CONNECTED || s->write_shutdown)
      return QAPLET_BAD_STATE;
  }
#endif
  if (ready < 0) {
    errno = error;
    return defer_io(error) ? QAPLET_BUSY : fail(s, error);
  }
  if (p.revents & POLLNVAL) return fail(s, EBADF);
  if (p.revents & POLLERR) return fail(s, EIO);
  if (ready && (p.revents & POLLOUT)) return QAPLET_OK;
  errno = EAGAIN;
  return QAPLET_BUSY;
}
#endif

static qaplet_code transfer(qaplet_tcp *s, void *input, const void *output, size_t length,
                            uint64_t *remaining, size_t *done) {
  if (!done) return QAPLET_INVALID_ARGUMENT;
  *done = 0;
  if (!s || (!input && !output) || !length || !remaining) return QAPLET_INVALID_ARGUMENT;
  if (s->state != QAPLET_TCP_CONNECTED || (output && s->write_shutdown)) return QAPLET_BAD_STATE;
  if (input && s->read_eof) return QAPLET_OK;
  if (!*remaining) return QAPLET_RESOURCE_LIMIT;
  if (length > *remaining) length = *remaining;
  if (length > s->owner->block_bytes) length = s->owner->block_bytes;
  if (length > INT_MAX) length = INT_MAX;
#ifdef __COSMOPOLITAN__
  if (output && IsWindows()) {
    qaplet_code code = writable(s);
    if (code) return code;
  }
#endif
  ssize_t n = output ? send(s->fd, output, length, MSG_NOSIGNAL)
                     : recv(s->fd, input, length, 0);
  if (n < 0) return defer_io(errno) ? QAPLET_BUSY : fail(s, errno);
  if (!n && output) return fail(s, EIO);
  if (!n) s->read_eof = 1;
  *done = (size_t)n;
  *remaining -= *done;
  return QAPLET_OK;
}

qaplet_code qaplet_tcp_read(qaplet_tcp *s, void *data, size_t length, uint64_t *budget, size_t *done) {
  return transfer(s, data, NULL, length, budget, done);
}

qaplet_code qaplet_tcp_write(qaplet_tcp *s, const void *data, size_t length, uint64_t *budget, size_t *done) {
  return transfer(s, NULL, data, length, budget, done);
}

qaplet_code qaplet_tcp_shutdown_write(qaplet_tcp *s) {
  if (!s) return QAPLET_INVALID_ARGUMENT;
  if (s->state != QAPLET_TCP_CONNECTED) return QAPLET_BAD_STATE;
  if (s->write_shutdown) return QAPLET_OK;
  if (shutdown(s->fd, SHUT_WR)) return defer_io(errno) ? QAPLET_BUSY : fail(s, errno);
  s->write_shutdown = 1;
  return QAPLET_OK;
}
