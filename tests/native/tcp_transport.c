/* SPDX-License-Identifier: MIT */
#include "tcp_transport.h"
#include "net_wait.h"
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "TCP line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

static unsigned handles;
static int retirement_error;

static qaplet_code room(void *context) {
  (void)context;
  return handles < 3 ? QAPLET_OK : QAPLET_RESOURCE_LIMIT;
}

static void acquired(void *context, int watched) {
  (void)context;
  (void)watched;
  CHECK(++handles <= 3);
}

static void retired(void *context, int watched, int error) {
  (void)context;
  (void)watched;
  CHECK(handles);
  if (error) {
    CHECK(!retirement_error);
    retirement_error = error;
  }
  --handles;
}

static const qaplet_tcp_owner owner = {NULL, room, acquired, retired, 4096};

static void verify_fd(const qaplet_tcp *s) {
  int flags = fcntl(s->fd, F_GETFL);
  CHECK(s->fd >= 3 && flags >= 0 && (flags & O_NONBLOCK));
  flags = fcntl(s->fd, F_GETFD);
  CHECK(flags >= 0 && (flags & FD_CLOEXEC));
  struct sockaddr_in local;
  socklen_t size = sizeof(local);
  CHECK(!getsockname(s->fd, (void *)&local, &size));
  CHECK(size == sizeof(local) && local.sin_family == AF_INET && local.sin_port);
  CHECK(local.sin_addr.s_addr == htonl(INADDR_LOOPBACK));
}

static struct pollfd watch(const qaplet_tcp *s, short events) {
  struct pollfd p = qaplet_tcp_watch(s, s->state == QAPLET_TCP_CONNECTED ? events : 0);
  CHECK(p.fd == s->fd && p.events == events);
  return p;
}

static short wait_ready(struct pollfd p) {
  CHECK(poll(&p, 1, 2000) == 1);
  return p.revents;
}

static short ready(const qaplet_tcp *s, short events) {
  return wait_ready(watch(s, events));
}

/* A short burst must be able to complete the handshakes before the
 * application starts accepting. Pending connections consume no owner slots.
 * At the admission limit a refused accept must leave the next peer queued. */
static void pending_peers(void) {
  qaplet_tcp server = {0}, peers[4] = {0};
  CHECK(!handles && qaplet_tcp_listen(&server, &owner) == QAPLET_OK);
  struct sockaddr_in address = {.sin_family = AF_INET, .sin_port = htons(server.port),
                                .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  int clients[4];
  for (int i = 0; i < 4; ++i) {
    clients[i] = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    CHECK(clients[i] >= 0);
    CHECK(!connect(clients[i], (void *)&address, sizeof(address)) || errno == EINPROGRESS);
  }
  for (int i = 0; i < 4; ++i) {
    struct pollfd p = {.fd = clients[i], .events = POLLOUT};
    CHECK(wait_ready(p) & POLLOUT);
    int error = -1;
    socklen_t size = sizeof(error);
    CHECK(!getsockopt(clients[i], SOL_SOCKET, SO_ERROR, &error, &size) && !error);
  }
  CHECK(handles == 1);
  for (int i = 0; i < 4; ++i) {
    CHECK(ready(&server, POLLIN) & POLLIN);
    if (i >= 2) {
      CHECK(qaplet_tcp_accept(&server, &peers[i]) == QAPLET_RESOURCE_LIMIT);
      CHECK(peers[i].state == QAPLET_TCP_NEW && handles == 3);
      CHECK(qaplet_tcp_close(&peers[i - 2]) == QAPLET_OK);
    }
    CHECK(qaplet_tcp_accept(&server, &peers[i]) == QAPLET_OK);
  }
  CHECK(qaplet_tcp_close(&peers[2]) == QAPLET_OK);
  CHECK(qaplet_tcp_close(&peers[3]) == QAPLET_OK);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && !handles);
  for (int i = 0; i < 4; ++i) CHECK(!close(clients[i]));
}

static void pair(qaplet_tcp *client, qaplet_tcp *peer) {
  qaplet_tcp server = {0};
  CHECK(qaplet_tcp_listen(&server, &owner) == QAPLET_OK && server.port);
  verify_fd(&server);
  CHECK(qaplet_tcp_accept(&server, peer) == QAPLET_BUSY && handles == 1);
  CHECK(errno == EAGAIN || errno == EWOULDBLOCK);
  CHECK(qaplet_tcp_connect(client, &owner, server.port) == QAPLET_OK);
  verify_fd(client);
  CHECK(client->state == QAPLET_TCP_CONNECTING);
  CHECK(qaplet_tcp_finish(client, 0) == QAPLET_BUSY);
  CHECK(qaplet_tcp_finish(client, ready(client, POLLOUT)) == QAPLET_OK);
  CHECK(ready(&server, POLLIN) & POLLIN);
  CHECK(qaplet_tcp_accept(&server, client) == QAPLET_BAD_STATE);
  CHECK(qaplet_tcp_accept(&server, peer) == QAPLET_OK && handles == 3);
  qaplet_tcp denied = {0};
  CHECK(qaplet_tcp_listen(&denied, &owner) == QAPLET_RESOURCE_LIMIT);
  CHECK(denied.state == QAPLET_TCP_NEW && handles == 3);
  verify_fd(peer);
  CHECK(peer->state == QAPLET_TCP_CONNECTED && client->state == QAPLET_TCP_CONNECTED);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && handles == 2);
}

static void closed(const qaplet_tcp *s, int old_fd) {
  struct pollfd p = qaplet_tcp_watch(s, POLLIN | POLLOUT);
  CHECK(s->fd == -1 && p.fd == -1 && !p.events);
  CHECK(fcntl(old_fd, F_GETFD) == -1 && errno == EBADF);
}

static void read_bytewise(qaplet_tcp *s, const char *expected, size_t length) {
  char buf[8] = {0};
  CHECK(length <= sizeof(buf));
  for (size_t i = 0; i < length; ++i) {
    CHECK(ready(s, POLLIN) & POLLIN);
    uint64_t budget = 1;
    size_t n;
    CHECK(qaplet_tcp_read(s, buf + i, sizeof(buf) - i, &budget, &n) == QAPLET_OK);
    CHECK(n == 1 && !budget && !s->read_eof);
  }
  CHECK(!memcmp(buf, expected, length));
}

static void half_close(void) {
  qaplet_tcp client = {0}, peer = {0};
  pair(&client, &peer);
  CHECK(qaplet_tcp_watch(&client, 0).fd == -1);
  uint64_t budget = 2;
  size_t n = 99;
  char buf[8] = {0};
  CHECK(qaplet_tcp_read(&peer, buf, sizeof(buf), &budget, &n) == QAPLET_BUSY);
  CHECK((errno == EAGAIN || errno == EWOULDBLOCK) && !n && budget == 2 && !peer.read_eof);
  CHECK(qaplet_tcp_write(&client, "ab\0d", 4, &budget, &n) == QAPLET_OK && n == 2 && !budget);
  CHECK(qaplet_tcp_write(&client, "!", 1, &budget, &n) == QAPLET_RESOURCE_LIMIT && !n);
  CHECK(qaplet_tcp_read(&peer, buf, sizeof(buf), &budget, &n) == QAPLET_RESOURCE_LIMIT && !n);
  budget = 8;
  CHECK(qaplet_tcp_write(&client, "\0d", 2, &budget, &n) == QAPLET_OK && n == 2 && budget == 6);
  CHECK(qaplet_tcp_shutdown_write(&client) == QAPLET_OK);
  CHECK(qaplet_tcp_shutdown_write(&client) == QAPLET_OK);
  CHECK(qaplet_tcp_watch(&client, POLLIN | POLLOUT).events == POLLIN);
  CHECK(qaplet_tcp_write(&client, "!", 1, &budget, &n) == QAPLET_BAD_STATE && !n && budget == 6);

  /* A FIN can arrive with unread bytes. Consume small prefixes before EOF. */
  read_bytewise(&peer, "ab\0d", 4);
  budget = 5;
  /* Windows can signal the FIN with POLLHUP alone. Confirm it by reading
   * EOF below and still require the entire reverse-direction response. */
  CHECK(ready(&peer, POLLIN) & (POLLIN | POLLHUP));
  CHECK(qaplet_tcp_read(&peer, buf, sizeof(buf), &budget, &n) == QAPLET_OK);
  CHECK(!n && budget == 5 && peer.read_eof);
  CHECK(qaplet_tcp_watch(&peer, POLLIN | POLLOUT).events == POLLOUT);
  CHECK(qaplet_tcp_read(&peer, buf, sizeof(buf), &budget, &n) == QAPLET_OK && !n);
  /* The peer can still reply after EOF. Split both directions across pumps. */
  const char reply[] = {'R', '\0', 'e', 'd'};
  for (size_t i = 0; i < sizeof(reply); i += n) {
    budget = 2;
    CHECK(qaplet_tcp_write(&peer, reply + i, sizeof(reply) - i, &budget, &n) == QAPLET_OK);
    CHECK(n && n <= 2 && budget == 2 - n);
  }
  CHECK(qaplet_tcp_shutdown_write(&peer) == QAPLET_OK);
  CHECK(qaplet_tcp_watch(&peer, POLLIN | POLLOUT).fd == -1);
  read_bytewise(&client, reply, sizeof(reply));
  budget = 3;
  CHECK(ready(&client, POLLIN) & (POLLIN | POLLHUP));
  CHECK(qaplet_tcp_read(&client, buf, sizeof(buf), &budget, &n) == QAPLET_OK);
  CHECK(!n && budget == 3 && client.read_eof);
  int a = client.fd, b = peer.fd;
  CHECK(qaplet_tcp_close(&client) == QAPLET_OK);
  CHECK(qaplet_tcp_close(&peer) == QAPLET_OK && !handles);
  closed(&client, a);
  closed(&peer, b);
  CHECK(qaplet_tcp_close(&peer) == QAPLET_OK && peer.state == QAPLET_TCP_CLOSED);
}

static void refused(void) {
  /* Keep the port bound but not listening until refusal is observed. */
  int guard = socket(AF_INET, SOCK_STREAM, 0);
  struct sockaddr_in local = {0};
  local.sin_family = AF_INET;
  local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  socklen_t size = sizeof(local);
  CHECK(guard >= 0 && !bind(guard, (void *)&local, size));
  CHECK(!getsockname(guard, (void *)&local, &size) && local.sin_port);
  qaplet_tcp client = {0};
  CHECK(qaplet_tcp_connect(&client, &owner, 0) == QAPLET_INVALID_ARGUMENT && !handles);
  qaplet_code code = qaplet_tcp_connect(&client, &owner, ntohs(local.sin_port));
  if (!code) {
    CHECK(client.state == QAPLET_TCP_CONNECTING && handles == 1);
    int fd = client.fd;
    /* Only refusal waits for the Windows retransmission interval. */
    struct pollfd p = watch(&client, POLLOUT);
    CHECK(poll(&p, 1, 5000) == 1);
    code = qaplet_tcp_finish(&client, p.revents);
    closed(&client, fd);
  }
  CHECK(code == QAPLET_IO_ERROR && client.state == QAPLET_TCP_FAILED);
  CHECK(client.error == ECONNREFUSED && !client.close_error && !handles);
  CHECK(qaplet_tcp_close(&client) == QAPLET_OK && client.error == ECONNREFUSED);
  CHECK(!close(guard));
}

static void cancelled(void) {
  qaplet_tcp server = {0}, client = {0}, replacement = {0};
  CHECK(qaplet_tcp_listen(&server, &owner) == QAPLET_OK);
  CHECK(qaplet_tcp_connect(&client, &owner, server.port) == QAPLET_OK);
  CHECK(client.state == QAPLET_TCP_CONNECTING);
  int fd = client.fd;
  CHECK(qaplet_tcp_cancel(&client) == QAPLET_OK && handles == 1);
  closed(&client, fd);
  CHECK(qaplet_tcp_listen(&replacement, &owner) == QAPLET_OK && handles == 2);
  CHECK(replacement.fd == fd);
  CHECK(qaplet_tcp_finish(&client, POLLOUT) == QAPLET_BAD_STATE);
  CHECK(qaplet_tcp_cancel(&client) == QAPLET_OK && qaplet_tcp_close(&client) == QAPLET_OK);
  CHECK(client.state == QAPLET_TCP_CANCELLED && handles == 2);
  verify_fd(&replacement);
  CHECK(qaplet_tcp_cancel(&server) == QAPLET_OK);
  CHECK(qaplet_tcp_accept(&server, &client) == QAPLET_BAD_STATE);
  CHECK(qaplet_tcp_close(&replacement) == QAPLET_OK && !handles);
}

static void backpressure(int half_closed) {
  qaplet_tcp client = {0}, peer = {0};
  pair(&client, &peer);
  if (half_closed) {
    char byte;
    size_t received;
    uint64_t left = 1;
    CHECK(!qaplet_tcp_shutdown_write(&peer));
    CHECK(ready(&client, POLLIN) & (POLLIN | POLLHUP));
    CHECK(!qaplet_tcp_read(&client, &byte, 1, &left, &received));
    CHECK(client.read_eof && !received && left == 1);
  }
  int small = 4096;
  CHECK(!setsockopt(client.fd, SOL_SOCKET, SO_SNDBUF, &small, sizeof(small)));
  CHECK(!setsockopt(peer.fd, SOL_SOCKET, SO_RCVBUF, &small, sizeof(small)));
  char data[8192] = {0};
  size_t n;
  uint64_t budget = 4 * 1024 * 1024;
  /* No reader. Stop at the first would-block, never spin on a full socket. */
  while (budget) {
    uint64_t before = budget;
    errno = 0;
    qaplet_code code = qaplet_tcp_write(&client, data, sizeof(data), &budget, &n);
    if (code == QAPLET_BUSY) {
      CHECK(errno == EAGAIN || errno == EWOULDBLOCK);
      CHECK(!n && budget == before && before < 4 * 1024 * 1024);
      break;
    }
    CHECK(!code && n && n <= owner.block_bytes && budget == before - n);
  }
  CHECK(budget && qaplet_tcp_watch(&client, POLLOUT).events == POLLOUT);
  CHECK(qaplet_tcp_cancel(&client) == QAPLET_OK);
  CHECK(qaplet_tcp_write(&client, data, 1, &budget, &n) == QAPLET_BAD_STATE && !n);
  CHECK(qaplet_tcp_close(&peer) == QAPLET_OK && !handles);
}

/* Change only the fixture's descriptor table. Restore the standard stream
 * before inspecting the result, including when the vacant slot was stderr. */
typedef struct { int fd, saved, flags; } saved_stream;

static saved_stream vacate(int fd) {
  saved_stream stream = {fd, fcntl(fd, F_DUPFD_CLOEXEC, 3), fcntl(fd, F_GETFD)};
  CHECK(stream.flags >= 0 && stream.saved >= 3 && !close(fd));
  return stream;
}

static void restore(saved_stream stream) {
  int vacant = fcntl(stream.fd, F_GETFD) < 0 && errno == EBADF;
  CHECK(dup2(stream.saved, stream.fd) == stream.fd);
  CHECK(!fcntl(stream.fd, F_SETFD, stream.flags) && !close(stream.saved));
  CHECK(vacant);
}

static void vacant_stream(int fd) {
  saved_stream stream = vacate(fd);
  qaplet_tcp server = {0};
  qaplet_code code = qaplet_tcp_listen(&server, &owner);
  restore(stream);
  CHECK(code == QAPLET_OK && handles == 1);
  verify_fd(&server);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && !handles);
}

#ifdef QAPLET_TCP_FAULTS
/* The synchronous case changes only the return convention of a real
 * loopback connect. Other cases leave the new socket unconnected. */
int __real_connect(int, const struct sockaddr *, socklen_t);
int __real_getsockopt(int, int, int, void *, socklen_t *);
static int start_error, synchronous, error_checks;

int __wrap_connect(int fd, const struct sockaddr *address, socklen_t length) {
  if (start_error) {
    errno = start_error;
    return -1;
  }
  int result = __real_connect(fd, address, length);
  if (synchronous) {
    synchronous = 0;
    if (result < 0 && errno == EINPROGRESS) return 0;
  }
  return result;
}

int __wrap_getsockopt(int fd, int level, int option, void *value, socklen_t *length) {
  if (level == SOL_SOCKET && option == SO_ERROR) ++error_checks;
  return __real_getsockopt(fd, level, option, value, length);
}

static void failed_start(int error) {
  qaplet_tcp server = {0}, client = {0};
  CHECK(qaplet_tcp_listen(&server, &owner) == QAPLET_OK);
  start_error = error;
  CHECK(qaplet_tcp_connect(&client, &owner, server.port) == QAPLET_IO_ERROR);
  start_error = 0;
  CHECK(client.state == QAPLET_TCP_FAILED && client.error == error && handles == 1);
  CHECK(qaplet_tcp_finish(&client, POLLOUT) == QAPLET_BAD_STATE);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && !handles);
}

static void synchronous_start(void) {
  qaplet_tcp server = {0}, client = {0};
  CHECK(qaplet_tcp_listen(&server, &owner) == QAPLET_OK);
  int before = error_checks;
  synchronous = 1;
  CHECK(qaplet_tcp_connect(&client, &owner, server.port) == QAPLET_OK);
  CHECK(!synchronous && client.state == QAPLET_TCP_CONNECTING);
  CHECK(qaplet_tcp_finish(&client, 0) == QAPLET_BUSY && error_checks == before);
  CHECK(qaplet_tcp_finish(&client, ready(&client, POLLOUT)) == QAPLET_OK);
  CHECK(client.state == QAPLET_TCP_CONNECTED && error_checks == before + 1);
  CHECK(qaplet_tcp_close(&client) == QAPLET_OK);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && !handles);
}

static void false_ready(short events) {
  qaplet_tcp server = {0}, client = {0};
  CHECK(qaplet_tcp_listen(&server, &owner) == QAPLET_OK);
  start_error = EINPROGRESS;
  CHECK(qaplet_tcp_connect(&client, &owner, server.port) == QAPLET_OK);
  start_error = 0;
  int fd = client.fd, before = error_checks;
  CHECK(qaplet_tcp_finish(&client, events) == QAPLET_IO_ERROR);
  CHECK(client.state == QAPLET_TCP_FAILED && client.error == ECONNABORTED && error_checks == before + 1);
  closed(&client, fd);
  CHECK(qaplet_tcp_close(&server) == QAPLET_OK && !handles);
}

/* Really send the short prefix and close each fd before reporting errors.
 * The relocation case records both closes during a single listen call. */
ssize_t __real_send(int, const void *, size_t, int);
int __real_close(int);
static int target = -1, sends, closes, close_error;
static int *rollback_fds;

ssize_t __wrap_send(int fd, const void *data, size_t length, int flags) {
  if (target < 0 || fd != target) return __real_send(fd, data, length, flags);
  CHECK((flags & MSG_NOSIGNAL) && length == 2);
  if (++sends == 2) return __real_send(fd, data, 1, flags);
  errno = sends == 1 ? EINTR : EPIPE;
  return -1;
}

int __wrap_close(int fd) {
  if (rollback_fds) {
    CHECK(closes < 2 && !__real_close(fd));
    rollback_fds[closes++] = fd;
    errno = closes == 1 ? EINTR : EIO;
    return -1;
  }
  if (target < 0 || fd != target) return __real_close(fd);
  CHECK(++closes == 1 && !__real_close(fd));
  errno = close_error;
  return -1;
}

static void interrupted(void) {
  qaplet_tcp client = {0}, peer = {0};
  pair(&client, &peer);
  target = client.fd;
  close_error = EINTR;
  size_t n;
  uint64_t budget = 3;
  CHECK(qaplet_tcp_write(&client, "ab", 2, &budget, &n) == QAPLET_BUSY);
  CHECK(errno == EINTR && sends == 1 && !n && budget == 3);
  CHECK(qaplet_tcp_write(&client, "ab", 2, &budget, &n) == QAPLET_OK);
  CHECK(sends == 2 && n == 1 && budget == 2);
  CHECK(qaplet_tcp_write(&client, "bc", 2, &budget, &n) == QAPLET_IO_ERROR);
  CHECK(sends == 3 && !n && budget == 2);
  CHECK(client.state == QAPLET_TCP_FAILED && client.error == EPIPE && client.close_error == EINTR);
  closed(&client, target);
  CHECK(qaplet_tcp_close(&client) == QAPLET_IO_ERROR && qaplet_tcp_cancel(&client) == QAPLET_IO_ERROR);
  CHECK(closes == 1 && handles == 1 && retirement_error == EINTR);
  target = -1;
  CHECK(qaplet_tcp_close(&peer) == QAPLET_OK && !handles);
}
#endif

#ifdef QAPLET_TCP_M2
#include "runtime_internal.h"

static qaplet_runtime *create_runtime(unsigned handle_limit, unsigned watch_limit) {
  qaplet_config base = QAPLET_CONFIG_INIT;
  qaplet_m2_config config = QAPLET_M2_CONFIG_INIT;
  config.limits.native_handles = handle_limit;
  config.limits.reactor_registrations = watch_limit;
  config.limits.io_block_bytes = 1;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m2(&base, &config, &r, NULL) == QAPLET_OK);
  return r;
}

#ifdef QAPLET_TCP_FAULTS
static void check_uncertain_cleanup(qaplet_runtime *r) {
  CHECK(qaplet_close(r, NULL) == QAPLET_IO_ERROR);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r, 0, &drive, NULL) == QAPLET_IO_ERROR);
  CHECK(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && drive.code == QAPLET_IO_ERROR);
  qaplet_m2_snapshot snapshot = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(r, &snapshot, NULL) == QAPLET_OK);
  CHECK(snapshot.lifecycle == QAPLET_CLOSED && snapshot.native_state == QAPLET_NATIVE_CLEANING);
  CHECK(!snapshot.native_handles && !snapshot.reactor_registrations && snapshot.native_uncertain_handles == 2);
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(r, &detail, NULL) == QAPLET_OK);
  CHECK(detail.cleanup_reason == QAPLET_IO_ERROR && detail.cleanup_error_domain == QAPLET_ERROR_DOMAIN_ERRNO);
  CHECK(detail.cleanup_error == EINTR && detail.native_uncertain_handles == 2);
  /* As in sdk_m2_faults, the CLOSED control must survive until process exit.
   * Never clear its uncertain handles to make destroy succeed. */
  CHECK(qaplet_destroy(r, NULL) == QAPLET_BUSY);
}

static void relocation_close_faults(void) {
  qaplet_runtime *r = create_runtime(4, 8);
  qaplet_tcp server = {0};
  pthread_mutex_lock(&r->mutex);
  qaplet_tcp_owner host = qaplet_tcp_m2_locked(r);
  saved_stream stream = vacate(0);
  int fds[2] = {-1, -1};
  closes = 0;
  rollback_fds = fds;
  CHECK(qaplet_tcp_listen(&server, &host) == QAPLET_IO_ERROR);
  CHECK(server.state == QAPLET_TCP_FAILED && server.close_error == EINTR);
  CHECK(closes == 2 && fds[0] == 0 && fds[1] >= 3);
  closed(&server, fds[1]);
  CHECK(qaplet_tcp_close(&server) == QAPLET_IO_ERROR);
  rollback_fds = NULL;
  restore(stream);
  CHECK(r->native_handles == 2 && r->reactor_registrations == 1);
  CHECK(r->native_uncertain_handles == 2 && !qaplet_native_handles_room_locked(r, 1));
  pthread_mutex_unlock(&r->mutex);
  check_uncertain_cleanup(r);
}

static void runtime_close_faults(void) {
  qaplet_runtime *r = create_runtime(4, 8);
  qaplet_tcp sockets[2] = {0}, denied = {0};
  pthread_mutex_lock(&r->mutex);
  qaplet_tcp_owner host = qaplet_tcp_m2_locked(r);
  CHECK(qaplet_tcp_listen(&sockets[0], &host) == QAPLET_OK);
  /* One spare handle cannot cover the temporary descriptor and its copy.
   * A clean refusal leaves the same slot usable after restoring stdin. */
  saved_stream stream = vacate(0);
  CHECK(qaplet_tcp_listen(&sockets[1], &host) == QAPLET_RESOURCE_LIMIT);
  restore(stream);
  CHECK(sockets[1].state == QAPLET_TCP_NEW && !r->native_uncertain_handles);
  CHECK(r->native_handles == 3 && r->reactor_registrations == 2);
  CHECK(qaplet_tcp_listen(&sockets[1], &host) == QAPLET_OK);
  for (int i = 0; i < 2; ++i) {
    target = sockets[i].fd;
    close_error = i ? EIO : EINTR;
    closes = 0;
    CHECK(qaplet_tcp_close(&sockets[i]) == QAPLET_IO_ERROR);
    CHECK(qaplet_tcp_cancel(&sockets[i]) == QAPLET_IO_ERROR);
    CHECK(closes == 1 && sockets[i].close_error == close_error);
    closed(&sockets[i], target);
    target = -1;
    CHECK(r->native_handles == 3u - i && r->reactor_registrations == 2u - i);
    CHECK(r->native_uncertain_handles == 1u + i);
    CHECK(!qaplet_native_handles_room_locked(r, 1));
    CHECK(qaplet_tcp_listen(&denied, &host) == QAPLET_RESOURCE_LIMIT);
  }
  pthread_mutex_unlock(&r->mutex);
  check_uncertain_cleanup(r);
}
#endif

/* Snapshot each watch and inspect its result under the owner lock. */
static short wait_locked(qaplet_runtime *r, const qaplet_tcp *s, short events) {
  struct pollfd p = watch(s, events);
  pthread_mutex_unlock(&r->mutex);
  int count = poll(&p, 1, 2000);
  pthread_mutex_lock(&r->mutex);
  CHECK(count == 1);
  return p.revents;
}

static void connect_locked(qaplet_runtime *r, const qaplet_tcp *server, qaplet_tcp *client) {
  CHECK(qaplet_tcp_connect(client, server->owner, server->port) == QAPLET_OK);
  short events = wait_locked(r, client, POLLOUT);
  short incoming = wait_locked(r, server, POLLIN);
  CHECK(incoming & POLLIN);
  CHECK(qaplet_tcp_finish(client, events) == QAPLET_OK);
}

/* accept4 consumes the connection before discovering that fd 0 needs a
 * second handle. The listener and empty peer slot can accept a new client. */
static void reject_low_accept_locked(qaplet_runtime *r, qaplet_tcp *server, qaplet_tcp *peer) {
  qaplet_tcp client = {0};
  connect_locked(r, server, &client);
  CHECK(qaplet_native_handles_room_locked(r, 1) && !qaplet_native_handles_room_locked(r, 2));
  saved_stream stream = vacate(0);
  CHECK(qaplet_tcp_accept(server, peer) == QAPLET_RESOURCE_LIMIT);
  restore(stream);
  CHECK(r->native_handles == 4 && r->reactor_registrations == 3);
  CHECK(!r->native_uncertain_handles && !r->cleanup_reason);
  CHECK(server->state == QAPLET_TCP_LISTENING && peer->state == QAPLET_TCP_NEW);
  CHECK(qaplet_tcp_accept(server, peer) == QAPLET_BUSY);
  CHECK(errno == EAGAIN || errno == EWOULDBLOCK);
  CHECK(wait_locked(r, &client, POLLIN) & (POLLIN | POLLHUP));
  uint64_t budget = 1;
  size_t n;
  char byte;
  CHECK(qaplet_tcp_read(&client, &byte, 1, &budget, &n) == QAPLET_OK);
  CHECK(!n && client.read_eof && budget == 1);
  CHECK(qaplet_tcp_close(&client) == QAPLET_OK);
}

/* Exercise the same admission and retirement path against each real M2 limit.
 * The Loop waker already owns two handles and one registration. */
enum fd_case { STANDARD_FDS, RELOCATE_FDS, REJECT_LOW_ACCEPT };

static void runtime_ledger(unsigned handle_limit, unsigned watch_limit, enum fd_case scenario) {
  int low = scenario == RELOCATE_FDS;
  qaplet_runtime *r = create_runtime(handle_limit, watch_limit);
  qaplet_tcp server = {0}, client = {0}, peer = {0}, extra = {0};
  pthread_mutex_lock(&r->mutex);
  qaplet_tcp_owner host = qaplet_tcp_m2_locked(r);
  CHECK(r->native_handles == 2 && r->reactor_registrations == 1);
  saved_stream stream = {0};
  if (low) stream = vacate(0);
  CHECK(qaplet_tcp_listen(&server, &host) == QAPLET_OK);
  if (scenario == REJECT_LOW_ACCEPT) reject_low_accept_locked(r, &server, &peer);
  connect_locked(r, &server, &client);
  CHECK(qaplet_tcp_accept(&server, &peer) == QAPLET_OK);
  if (low) {
    restore(stream);
    verify_fd(&server);
    verify_fd(&client);
    verify_fd(&peer);
  }
  CHECK(qaplet_tcp_listen(&extra, &host) == QAPLET_RESOURCE_LIMIT && extra.state == QAPLET_TCP_NEW);
  CHECK(r->native_handles == 5 && r->reactor_registrations == 4);
  uint64_t budget = r->m2_limits.pump_io_bytes;
  size_t n;
  CHECK(qaplet_tcp_write(&client, "ab", 2, &budget, &n) == QAPLET_OK);
  CHECK(n == 1 && budget == r->m2_limits.pump_io_bytes - 1);
  CHECK(qaplet_tcp_cancel(&server) == QAPLET_OK && qaplet_tcp_close(&server) == QAPLET_OK);
  CHECK(qaplet_tcp_listen(&extra, &host) == QAPLET_OK);
  CHECK(qaplet_tcp_close(&extra) == QAPLET_OK);
  pthread_mutex_unlock(&r->mutex);
  CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
  pthread_mutex_lock(&r->mutex);
  qaplet_tcp stopped = {0};
  CHECK(qaplet_tcp_listen(&stopped, &host) == QAPLET_BAD_STATE && stopped.state == QAPLET_TCP_NEW);
  CHECK(qaplet_tcp_close(&client) == QAPLET_OK && qaplet_tcp_close(&peer) == QAPLET_OK);
  pthread_mutex_unlock(&r->mutex);
  qaplet_m2_snapshot snapshot = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(r, &snapshot, NULL) == QAPLET_OK);
  CHECK(snapshot.native_handles == 2 && snapshot.native_handles_peak == (low ? 6u : 5u));
  CHECK(snapshot.reactor_registrations == 1 && snapshot.reactor_registrations_peak == 4);
  CHECK(!snapshot.native_uncertain_handles && !snapshot.cleanup_reason);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(r, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_m2_snapshot(r, &snapshot, NULL) == QAPLET_OK);
  CHECK(!snapshot.native_handles && !snapshot.reactor_registrations && !snapshot.native_uncertain_handles);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
}
#endif

/* Exercise the portable wait API with real, distinct descriptors. A pending
 * connection in the tail must survive the Windows bounded sleep path. */
static void wait_boundary(void) {
  struct pollfd fds[64];
  struct sockaddr_in address = {.sin_family = AF_INET,
                                .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  for (int i = 0; i < 64; ++i) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    CHECK(fd >= 0);
    CHECK(!bind(fd, (void *)&address, sizeof(address)));
    CHECK(!listen(fd, 1));
    fds[i] = (struct pollfd){.fd = fd, .events = POLLIN, .revents = POLLERR};
  }
  CHECK(qaplet_net_wait(fds, 63, 1) == 0);
  CHECK(qaplet_net_wait(fds, 64, 10) == 0);
  for (int i = 0; i < 64; ++i) CHECK(!fds[i].revents);

  socklen_t length = sizeof(address);
  CHECK(!getsockname(fds[63].fd, (void *)&address, &length));
  int client = socket(AF_INET, SOCK_STREAM, 0);
  CHECK(client >= 0 && !connect(client, (void *)&address, length));
  CHECK(wait_ready(fds[63]) & POLLIN);
  CHECK(qaplet_net_wait(fds, 63, 0) == 0);
  CHECK(qaplet_net_wait(fds, 64, 100) == 1 && (fds[63].revents & POLLIN));
  int peer = accept(fds[63].fd, NULL, NULL);
  CHECK(peer >= 0);
  CHECK(qaplet_net_wait(fds, 64, 0) == 0);
  CHECK(!close(peer) && !close(client));
  for (int i = 0; i < 64; ++i) CHECK(!close(fds[i].fd));
  CHECK(puts("socket wait 63/64 tail readiness and cleanup passed") >= 0 && !fflush(stdout));
}

int main(int argc, char **argv) {
  if (argc == 2 && !strcmp(argv[1], "--wait-boundary")) {
    wait_boundary();
    return 0;
  }
  CHECK(argc == 1);
  /* Ordinary quota cases start with occupied standard fds even under a
   * headless runner. The relocation cases create their own vacancies. */
  int supplied[3] = {0};
  for (int fd = 0; fd < 3; ++fd) {
    if (fcntl(fd, F_GETFD) >= 0) continue;
    CHECK(errno == EBADF && open("/dev/null", O_RDWR | O_CLOEXEC) == fd);
    supplied[fd] = 1;
  }
  pending_peers();
  half_close();
  refused();
  cancelled();
  backpressure(0);
  backpressure(1);
  CHECK(!retirement_error);
#ifdef QAPLET_TCP_FAULTS
  failed_start(EAGAIN);
  failed_start(EINTR);
  synchronous_start();
  false_ready(POLLERR);
  false_ready(POLLHUP);
  false_ready(POLLOUT | POLLHUP);
  false_ready(POLLOUT | POLLERR);
  interrupted();
#endif
#ifdef QAPLET_TCP_M2
  runtime_ledger(5, 8, REJECT_LOW_ACCEPT);
  runtime_ledger(8, 4, STANDARD_FDS);
  runtime_ledger(6, 4, RELOCATE_FDS);
#ifdef QAPLET_TCP_FAULTS
  runtime_close_faults();
  relocation_close_faults();
#endif
#endif
  for (int fd = 0; fd < 3; ++fd) vacant_stream(fd);
#if defined(QAPLET_TCP_M2) && defined(QAPLET_TCP_FAULTS)
  CHECK(puts("M4 TCP loopback with M2 faults: pass") >= 0 && !fflush(stdout));
#else
  CHECK(puts("M4 TCP loopback: pass") >= 0 && !fflush(stdout));
#endif
  for (int fd = 0; fd < 3; ++fd) if (supplied[fd]) CHECK(!close(fd));
  return 0;
}
