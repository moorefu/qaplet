/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "net_socket.h"
#ifdef QAPLET_NET_SOCKET
#include "node_checkpoints.h"
#include "tls_client.h"
#include <errno.h>
#include <string.h>

/* Owner-only. Never borrow JS storage past a binding call. A write that
 * returns false is queued in full. Reject excess before copying any bytes. */
enum { HIGH_WATER = 65536, MAX_QUEUE = 1048576, BLOCK = 16384, BULK_READ = 65536 };
typedef struct packet {
  struct packet *next;
  size_t length, offset, capacity;
  unsigned char bytes[];
} packet;

typedef enum { IDLE, HANDSHAKE, READ_DATA, WRITE_DATA, NOTIFY } operation;
typedef struct qaplet_net_socket {
  struct qaplet_net_socket *next;
  qaplet_tcp_client client;
  qaplet_tls *tls;
  JSValue callback;
  uint32_t id;
  uint64_t deadline, idle_ns;
  packet *head, *tail;
  size_t queued;
  int bulk_read;
  int last_receipt, connected, paused, ending, eof, closing, drain, receipt, prefer_read, notified;
  operation retry;
  short want, events, registered;
  const char *error;
} stream;

static short interest(stream *);
#include "net_backend.h"

/* The JS owner samples before allocating the public result. No socket or
 * provider pointer escapes. Queued payload is a subset of native storage. */
qaplet_net_usage qaplet_net_measure(const qaplet_runtime *r) {
  qaplet_net_usage usage = {0};
  for (const stream *s = r->net_sockets; s; s = s->next) {
    ++usage.sockets;
    usage.tls += s->tls != NULL;
    usage.queued += s->queued;
  }
  return usage;
}

static void pop_packet(qaplet_runtime *r, stream *s) {
  packet *p = s->head;
  s->head = p->next;
  if (!s->head) s->tail = NULL;
  pthread_mutex_lock(&r->mutex);
  qaplet_operation_data_retire_locked(r, sizeof(*p) + p->capacity);
  pthread_mutex_unlock(&r->mutex);
  qaplet_native_free(r, p, sizeof(*p) + p->capacity);
}

static void dispose(qaplet_runtime *r, stream *s) {
  pthread_mutex_lock(&r->mutex);
  qaplet_tcp_close(&s->client.socket);
  if (!r->net_sockets) retire_backend(r);
  pthread_mutex_unlock(&r->mutex);
  if (s->bulk_read && !--r->net_bulk_users) {
    qaplet_native_free(r, r->net_read_scratch, BULK_READ);
    r->net_read_scratch = NULL;
  }
  while (s->head) pop_packet(r, s);
  if (s->tls) {
    qaplet_tls_free(s->tls);
    qaplet_native_free(r, s->tls, sizeof(*s->tls));
  }
  JS_FreeValue(r->context, s->callback);
  qaplet_native_free(r, s, sizeof(*s));
}

void qaplet_net_shutdown(qaplet_runtime *r) {
  r->net_sampled = 0;
  while (r->net_sockets) {
    stream *s = r->net_sockets;
    r->net_sockets = s->next;
    dispose(r, s);
  }
}

static int number(JSContext *ctx, JSValueConst v, uint32_t *out) {
  double d;
  if (!JS_IsNumber(v) || JS_ToFloat64(ctx, &d, v) || !(d >= 0 && d <= UINT32_MAX) ||
      (uint32_t)d != d) return 0;
  *out = (uint32_t)d;
  return 1;
}

static const char *connect_error(stream *s) {
  return s->client.socket.error == ECONNREFUSED ? "ECONNREFUSED" : "TCP connect failed";
}

static JSValue socket_open(JSContext *ctx, JSValueConst self, int argc, JSValueConst *a) {
  (void)self;
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  uint32_t port, timeout, idle;
  if (argc < 7 || !JS_IsString(a[0]) || !number(ctx, a[1], &port) || !port || port > 65535 ||
      !(JS_IsNull(a[2]) || JS_IsString(a[2])) || !(JS_IsNull(a[3]) || JS_IsString(a[3])) ||
      !number(ctx, a[4], &timeout) || !JS_IsFunction(ctx, a[5]) ||
      !number(ctx, a[6], &idle) || !idle)
    return JS_ThrowTypeError(ctx, "invalid socket arguments");
  if (!r->m2_enabled || r->net_last_id == UINT32_MAX || r->node_exit_requested)
    return JS_ThrowInternalError(ctx, "sockets unavailable");
  stream **slot = &r->net_sockets;
  unsigned count = 0;
  while (*slot) { ++count; slot = &(*slot)->next; }
  if (count >= QAPLET_NET_MAX) return JS_ThrowRangeError(ctx, "socket limit");

  size_t len, host_len = 0, ca_len = 0;
  const char *ip = JS_ToCStringLen(ctx, &len, a[0]);
  if (!ip) return JS_EXCEPTION;
  const char *host = NULL, *ca = NULL;
  JSValue result = JS_EXCEPTION;
  if (!JS_IsNull(a[2])) {
    host = JS_ToCStringLen(ctx, &host_len, a[2]);
    if (!host) goto done;
    if (!JS_IsNull(a[3])) {
      ca = JS_ToCStringLen(ctx, &ca_len, a[3]);
      if (!ca) goto done;
    }
  }
  stream *s = qaplet_native_alloc(r, sizeof(*s));
  if (!s) { result = JS_ThrowOutOfMemory(ctx); goto done; }
  s->callback = JS_DupValue(ctx, a[5]);
  s->idle_ns = (uint64_t)idle * 1000000;
  s->deadline = UINT64_MAX;
  pthread_mutex_lock(&r->mutex);
  uint64_t now, delta = (uint64_t)timeout * 1000000;
  if (!qaplet_clock_locked(r, &now) || now > UINT64_MAX - delta)
    s->error = "socket clock failure";
  else if (timeout) s->deadline = now + delta;
  pthread_mutex_unlock(&r->mutex);
  if (host && !s->error) {
    if (!host_len || host_len > 255 || memchr(host, 0, host_len) ||
        !ca_len || ca_len >= MAX_QUEUE || memchr(ca, 0, ca_len)) {
      s->error = "TLS requires a hostname and CA PEM";
    } else {
      qaplet_tls *t = s->tls = qaplet_native_alloc(r, sizeof(*t));
      if (!t) { dispose(r, s); result = JS_ThrowOutOfMemory(ctx); goto done; }
      t->runtime = r;
      t->socket = &s->client.socket;
      if (qaplet_tls_configure(t, host, (const unsigned char *)ca, ca_len + 1))
        s->error = "TLS configuration failed";
    }
  }
  if (!s->error) {
    pthread_mutex_lock(&r->mutex);
    yield_backend(r);
    s->client.owner = qaplet_tcp_m2_locked(r);
    qaplet_code code = qaplet_tcp_connect_numeric(&s->client.socket, &s->client.owner,
                                                   ip, len, (uint16_t)port);
    pthread_mutex_unlock(&r->mutex);
    if (code) s->error = code == QAPLET_RESOURCE_LIMIT ? "socket limit" : connect_error(s);
  }
  *slot = s;
  s->id = ++r->net_last_id;
  result = JS_NewUint32(ctx, s->id);
done:
  JS_FreeCString(ctx, ca);
  JS_FreeCString(ctx, host);
  JS_FreeCString(ctx, ip);
  return result;
}

static stream *lookup(JSContext *ctx, int argc, JSValueConst *a) {
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  uint32_t id;
  if (argc && number(ctx, a[0], &id))
    for (stream *s = r->net_sockets; s; s = s->next)
      if (s->id == id) return s;
  return NULL;
}

static void refresh_idle_deadline(stream *s, uint64_t now) {
  s->deadline = now > UINT64_MAX - s->idle_ns ? UINT64_MAX : now + s->idle_ns;
}

/* Loopback only, ephemeral port. The accepted stream copies the ledger
 * adapter before the listener can close. Both share the regular poll list. */
static JSValue server_socket(JSContext *ctx, JSValueConst self, int argc, JSValueConst *a) {
  (void)self;
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  if (argc < 2 || !JS_IsFunction(ctx, a[1]) || !r->m2_enabled ||
      r->net_last_id == UINT32_MAX || r->node_exit_requested)
    return JS_ThrowTypeError(ctx, "listener unavailable");
  stream *parent = NULL;
  if (!JS_IsNull(a[0])) {
    parent = lookup(ctx, argc, a);
    if (!parent || parent->closing || parent->client.socket.state != QAPLET_TCP_LISTENING)
      return JS_ThrowTypeError(ctx, "invalid listener");
  }
  unsigned count = 0;
  for (stream *p = r->net_sockets; p; p = p->next) ++count;
  if (parent && count >= QAPLET_NET_MAX) return JS_FALSE;
  if (count >= QAPLET_NET_MAX) return JS_ThrowRangeError(ctx, "socket limit");
  stream *s = qaplet_native_alloc(r, sizeof(*s));
  if (!s) return JS_ThrowOutOfMemory(ctx);
  s->callback = JS_DupValue(ctx, a[1]);
  s->deadline = UINT64_MAX;
  pthread_mutex_lock(&r->mutex);
  s->client.owner = qaplet_tcp_m2_locked(r);
  yield_backend(r);
  qaplet_tcp *tcp = &s->client.socket;
  qaplet_code code = parent ? qaplet_tcp_accept(&parent->client.socket, tcp)
                            : qaplet_tcp_listen(tcp, &s->client.owner);
  if (!code && parent) {
    tcp->owner = &s->client.owner;
    s->connected = 1;
    s->idle_ns = UINT64_C(30000000000);
    uint64_t now;
    if (qaplet_clock_locked(r, &now)) refresh_idle_deadline(s, now);
    else code = QAPLET_IO_ERROR;
  }
  pthread_mutex_unlock(&r->mutex);
  if (code) {
    dispose(r, s);
    if (code == QAPLET_BUSY) return JS_NULL;
    if (parent && code == QAPLET_RESOURCE_LIMIT) return JS_FALSE;
    return JS_ThrowInternalError(ctx, "loopback socket admission failed");
  }
  s->id = ++r->net_last_id;
  JSValue result = JS_NewObjectProto(ctx, JS_NULL);
  if (JS_IsException(result) ||
      JS_DefinePropertyValueStr(ctx, result, "id", JS_NewUint32(ctx, s->id), 0) < 0 ||
      JS_DefinePropertyValueStr(ctx, result, "port", JS_NewUint32(ctx, tcp->port), 0) < 0) {
    JS_FreeValue(ctx, result);
    dispose(r, s);
    return JS_EXCEPTION;
  }
  s->next = r->net_sockets;
  r->net_sockets = s;
  return result;
}

static JSValue socket_write(JSContext *ctx, JSValueConst self, int argc, JSValueConst *a) {
  (void)self;
  stream *s = lookup(ctx, argc, a);
  if (!s || s->closing || s->ending || argc < 2)
    return JS_ThrowTypeError(ctx, "socket is not writable");
  /* Empty writes share the same ordered flush receipt as queued data. */
  if (JS_IsNull(a[1])) {
    s->receipt = 1;
    return JS_NewBool(ctx, !s->drain);
  }
  size_t n;
  uint8_t *bytes = JS_GetArrayBuffer(ctx, &n, a[1]);
  if (!bytes) return JS_EXCEPTION;
  if (argc > 3) {
    uint32_t start, size;
    if (argc != 5 || !number(ctx, a[3], &start) || !number(ctx, a[4], &size) ||
        start > n || size > n - start)
      return JS_ThrowRangeError(ctx, "invalid socket view");
    bytes += start;
    n = size;
  }
  if (!n) return JS_NewBool(ctx, !s->drain);
  if (n > MAX_QUEUE - s->queued) return JS_ThrowRangeError(ctx, "socket queue limit");
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  /* Coalesce tiny writes, but never change a pending TLS retry's input. */
  packet *tail = s->tail;
  if (tail && n <= tail->capacity - tail->length &&
      !(tail == s->head && s->retry == WRITE_DATA)) {
    if (argc > 2 && JS_ToBool(ctx, a[2])) s->receipt = 1;
    memcpy(tail->bytes + tail->length, bytes, n);
    tail->length += n;
    s->queued += n;
    if (s->queued >= HIGH_WATER) s->drain = 1;
    return JS_NewBool(ctx, !s->drain);
  }
  size_t capacity = n < 4096 && r->m2_limits.operation_data_bytes >= 8192 ? 4096 : n;
  size_t size = sizeof(packet) + capacity;
  pthread_mutex_lock(&r->mutex);
  qaplet_code code = qaplet_operation_data_reserve_locked(r, size);
  packet *p = code ? NULL : qaplet_native_alloc_locked(r, size);
  if (!code && !p) qaplet_operation_data_retire_locked(r, size);
  pthread_mutex_unlock(&r->mutex);
  if (code) return JS_ThrowRangeError(ctx, "socket storage limit");
  if (!p) return JS_ThrowOutOfMemory(ctx);
  if (argc > 2 && JS_ToBool(ctx, a[2])) s->receipt = 1;
  memcpy(p->bytes, bytes, n);
  p->length = n;
  p->capacity = capacity;
  if (s->tail) s->tail->next = p;
  else s->head = p;
  s->tail = p;
  s->queued += n;
  if (s->queued >= HIGH_WATER) s->drain = 1;
  return JS_NewBool(ctx, !s->drain);
}

enum { END, CLOSE, PAUSE, RENEW };
static JSValue control(JSContext *ctx, JSValueConst self, int argc, JSValueConst *a, int action) {
  (void)self;
  stream *s = lookup(ctx, argc, a);
  if (!s) return JS_UNDEFINED;
  if (action == RENEW) {
    qaplet_runtime *r = JS_GetContextOpaque(ctx);
    uint64_t now;
    pthread_mutex_lock(&r->mutex);
    int valid = s->connected && !s->closing && !s->error && !s->eof && !s->ending &&
                qaplet_clock_locked(r, &now) && now < s->deadline;
    if (valid) refresh_idle_deadline(s, now);
    pthread_mutex_unlock(&r->mutex);
    return JS_NewBool(ctx, valid);
  }
  if (action == CLOSE) {
    s->closing = 1;
    s->error = NULL;
  } else if (action == END) s->ending = 1;
  else if (argc > 1) s->paused = JS_ToBool(ctx, a[1]);
  return JS_UNDEFINED;
}

int qaplet_network_bind_socket(JSContext *ctx, JSValueConst bindings) {
  static const JSCFunctionListEntry methods[] = {
    JS_CFUNC_DEF("server", 2, server_socket),
    JS_CFUNC_DEF("open", 7, socket_open),
    JS_CFUNC_DEF("write", 3, socket_write),
    JS_CFUNC_MAGIC_DEF("renew", 1, control, RENEW),
    JS_CFUNC_MAGIC_DEF("end", 1, control, END),
    JS_CFUNC_MAGIC_DEF("close", 1, control, CLOSE),
    JS_CFUNC_MAGIC_DEF("pause", 2, control, PAUSE),
  };
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  if (JS_DefinePropertyValueStr(ctx, bindings, "abort", JS_DupValue(ctx, r->node_abort_service), 0) < 0)
    return -1;
  return JS_SetPropertyFunctionList(ctx, bindings, methods, sizeof(methods) / sizeof(*methods));
}

static short interest(stream *s) {
  if (s->closing || s->error) return 0;
  if (s->client.socket.state == QAPLET_TCP_CONNECTING) return POLLOUT;
  if (s->retry == READ_DATA && s->paused) return 0;
  if (s->retry) return s->want;
  return (!s->paused && !s->eof ? POLLIN : 0) |
         (s->head || (s->ending && !s->client.socket.write_shutdown) ? POLLOUT : 0);
}

/* The owner cannot dispatch or mutate the list between watch and observe.
 * Exclude paused readers entirely: even events=0 can report HUP forever. */
static nfds_t qaplet_net_watch(qaplet_runtime *r, struct pollfd *fds) {
  nfds_t n = 0;
  for (stream *s = r->net_sockets; s; s = s->next) {
    short wanted = interest(s);
    if (wanted) fds[n++] = qaplet_tcp_watch(&s->client.socket, wanted);
  }
  return n;
}

static int observe(qaplet_runtime *r, const struct pollfd *fds) {
  int ready = 0;
  for (stream *s = r->net_sockets; s; s = s->next) {
    if (!interest(s)) continue;
    short events = (fds++)->revents;
    s->events |= events;
    if (events) ready = 1;
  }
  return ready;
}

/* A NULL prefix is a nonblocking slice probe. The blocking driver supplies
 * at least the waker. Mixed M2 / standalone TLS waits keep one atomic poll. */
int qaplet_net_sleep_locked(qaplet_runtime *r, struct pollfd *fds, nfds_t prefix, int ms) {
  int mode = r->net_sockets ? backend(r) : PORTABLE;
  if (mode == UNAVAILABLE) { errno = ENOTSUP; return -1; }
#ifdef __COSMOPOLITAN__
  if (IsLinux() && prefix <= 1 && (mode == LINUX_LT || mode == AUTOMATIC)) {
    if (prepare_lt(r)) {
      int ready = wait_lt(r, prefix ? fds : NULL, ms);
      if (ready >= 0 || mode == LINUX_LT ||
          (errno != ENOSYS && errno != EPERM && errno != EACCES)) return ready;
      // Recheck the original deadline and control state before sleeping again.
      ms = 0;
    }
    int error = errno;
    retire_backend(r);
    for (stream *s = r->net_sockets; s; s = s->next) s->registered = 0;
    if (mode == LINUX_LT) { errno = error; return -1; }
    r->net_backend = PORTABLE;
  }
#endif
  nfds_t n = prefix + qaplet_net_watch(r, fds + prefix);
  if (!n) return 0;
  int rc = -1;
  pthread_mutex_unlock(&r->mutex);
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows() && prefix <= 1 && (mode == WINDOWS_SET ||
      (mode == AUTOMATIC && n > 63 && ms))) {
    /* Let libc finish its ConnectEx bookkeeping before borrowing handles. */
    stream *s = r->net_sockets;
    while (s && s->client.socket.state != QAPLET_TCP_CONNECTING) s = s->next;
    if (!s) {
      rc = windows_set(fds, n, ms);
      if (rc < 0 && mode == WINDOWS_SET) {
        pthread_mutex_lock(&r->mutex);
        errno = EIO;
        return -1;
      }
    }
  }
#endif
  if (rc < 0) rc = qaplet_net_wait(fds, n, ms);
  int error = errno;
  pthread_mutex_lock(&r->mutex);
  if (rc > 0) {
    int hit = observe(r, fds + prefix);
    if (prefix) r->net_sampled = hit;
  }
  errno = error;
  return rc;
}

/* Manual pumps and otherwise continuously runnable loops never have to
 * reach the blocking poll in drive(). Sample readiness once per slice. */
void qaplet_net_probe(qaplet_runtime *r) {
  /* Reuse at most one ready snapshot from drive(). Never suppress the
   * next slice's probe on a busy loop or after a waker-only return. */
  if (r->net_sampled) {
    r->net_sampled = 0;
    return;
  }
  struct pollfd fds[QAPLET_NET_MAX];
  pthread_mutex_lock(&r->mutex);
  int rc = qaplet_net_sleep_locked(r, fds, 0, 0);
  int error = errno;
  pthread_mutex_unlock(&r->mutex);
  if (rc < 0 && error != EINTR)
    for (stream *s = r->net_sockets; s; s = s->next)
      if (interest(s)) s->error = "socket poll failed";
}

static int transport_ready(stream *s) {
  if (s->retry == READ_DATA && s->paused) return 0;
  if (s->retry && !s->want) return 1;
  short wanted = interest(s);
  return wanted && (s->events & (wanted | POLLERR | POLLHUP | POLLNVAL));
}

static int runnable(stream *s, uint64_t now) {
  if (s->closing || s->error || now >= s->deadline) return 1;
  if (s->connected && s->receipt && !s->queued) return 1;
  if (s->connected && s->eof && s->client.socket.write_shutdown) return 1;
  return transport_ready(s);
}

uint64_t qaplet_net_wait_locked(qaplet_runtime *r, uint64_t now) {
  uint64_t wait = UINT64_MAX;
  for (stream *s = r->net_sockets; s; s = s->next) {
    if (runnable(s, now)) return 0;
    if (s->deadline != UINT64_MAX && s->deadline - now < wait) wait = s->deadline - now;
  }
  return wait;
}

int qaplet_net_ready_locked(qaplet_runtime *r) {
  uint64_t now;
  return r->net_sockets && qaplet_clock_locked(r, &now) && !qaplet_net_wait_locked(r, now);
}

static const char *connected(qaplet_runtime *r, stream *s) {
  /* Verification may have crossed the deadline since selection. */
  uint64_t now;
  pthread_mutex_lock(&r->mutex);
  int measured = qaplet_clock_locked(r, &now);
  pthread_mutex_unlock(&r->mutex);
  if (!measured || now >= s->deadline) {
    s->error = measured ? "ETIMEDOUT" : "socket clock failure";
    return NULL;
  }
  s->connected = 1;
  refresh_idle_deadline(s, now);
  return "connect";
}

/* A retrying TLS write retains the exact packet, offset and length.
 * Ordinary WANT_READ from read must still allow independent app writes. */
static const char *step(qaplet_runtime *r, stream *s, uint64_t now, uint64_t *budget,
                        unsigned char **buffer, size_t *received) {
  qaplet_tcp *tcp = &s->client.socket;
  qaplet_tls *t = s->tls;
  short events = s->events;
  s->events = 0;
  if (events & POLLNVAL) { s->error = "invalid socket"; return NULL; }
  if (tcp->state == QAPLET_TCP_LISTENING) {
    if (events & (POLLERR | POLLHUP)) s->error = "listener poll error";
    return s->error ? NULL : "ready";
  }
  if (tcp->state == QAPLET_TCP_CONNECTING) {
    pthread_mutex_lock(&r->mutex);
    qaplet_code code = qaplet_tcp_finish(tcp, events);
    pthread_mutex_unlock(&r->mutex);
    if (code == QAPLET_BUSY) return NULL;
    if (code) { s->error = connect_error(s); return NULL; }
    if (!t) return connected(r, s);
    s->retry = HANDSHAKE;
  }

  operation op = s->retry;
  if (!op) {
    int writing = (interest(s) & POLLOUT) && (events & (POLLOUT | POLLHUP | POLLERR));
    int reading = (interest(s) & POLLIN) && (events & (POLLIN | POLLHUP | POLLERR));
    if (reading && (!writing || s->prefer_read)) op = READ_DATA;
    else if (writing) op = s->head ? WRITE_DATA : NOTIFY;
    else return NULL;
  }
  s->retry = IDLE;
  s->want = 0;
  s->prefer_read = op == WRITE_DATA;
  packet *p = s->head;
  size_t n = op == WRITE_DATA ? p->length - p->offset : BLOCK;
  if (n > BLOCK) n = BLOCK;
  if (n > r->m2_limits.io_block_bytes) n = r->m2_limits.io_block_bytes;
  size_t done = 0;
  if (t && (op != NOTIFY || !s->notified)) {
    uint64_t start = *budget < BLOCK ? *budget : BLOCK;
    t->budget = start;
    int rc;
    if (op == HANDSHAKE) rc = qaplet_tls_handshake(t);
    else if (op == WRITE_DATA) rc = qaplet_tls_write(t, p->bytes + p->offset, n);
    else if (op == NOTIFY) rc = qaplet_tls_notify(t);
    else rc = qaplet_tls_read(t, *buffer, n);
    *budget -= start - t->budget;
    if (rc == MBEDTLS_ERR_SSL_WANT_READ || rc == MBEDTLS_ERR_SSL_WANT_WRITE) {
      if (op != READ_DATA || rc == MBEDTLS_ERR_SSL_WANT_WRITE) {
        s->retry = op;
        if (t->budget) s->want = rc == MBEDTLS_ERR_SSL_WANT_READ ? POLLIN : POLLOUT;
      } else if (!t->budget) s->events |= POLLIN;
      return NULL;
    }
    if (op == HANDSHAKE) {
      if (rc) {
        s->error = "TLS handshake or certificate verification failed";
        return NULL;
      }
      if (mbedtls_ssl_check_pending(&t->ssl)) s->events |= POLLIN;
      return connected(r, s);
    }
    if (op == READ_DATA && rc == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET) {
      s->events |= POLLIN;
      return NULL;
    }
    if (op == NOTIFY && !rc) s->notified = 1;
    else if (op == READ_DATA && rc == MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY) done = 0;
    else if (rc > 0) done = (size_t)rc;
    else { s->error = "TLS stream error or unexpected EOF"; return NULL; }
    if (mbedtls_ssl_check_pending(&t->ssl)) s->events |= POLLIN;
  }
  if (!t || op == NOTIFY) {
    pthread_mutex_lock(&r->mutex);
    if (op == READ_DATA && s->bulk_read && *budget > BLOCK) {
      /* Owner-only scratch is shared across streams, never with JS. Leave
       * small native quotas on the stack path. Real allocation failure is
       * terminal as for all other metered allocations. */
      if (!r->net_read_scratch &&
          r->snapshot.limits.native_storage_bytes - r->snapshot.native_current_bytes >= BULK_READ) {
        r->net_read_scratch = qaplet_native_alloc_locked(r, BULK_READ);
        if (!r->net_read_scratch) {
          pthread_mutex_unlock(&r->mutex);
          s->error = "TCP receive allocation failed";
          return NULL;
        }
      }
      if (r->net_read_scratch) {
        *buffer = r->net_read_scratch;
        n = BULK_READ;
      }
    }
    qaplet_code code = op == NOTIFY ? qaplet_tcp_shutdown_write(tcp) :
        op == READ_DATA ? qaplet_tcp_read(tcp, *buffer, n, budget, &done) :
                          qaplet_tcp_write(tcp, p->bytes + p->offset, n, budget, &done);
    pthread_mutex_unlock(&r->mutex);
    if (code == QAPLET_BUSY) return NULL;
    if (code) { s->error = "TCP stream error"; return NULL; }
  }
  /* Readiness alone (including TLS WANT_*) is not transport progress. */
  if (done) refresh_idle_deadline(s, now);
  if (op == READ_DATA) {
    if (!done) { s->eof = 1; return "end"; }
    if (!t && !s->bulk_read && done == BLOCK && r->m2_limits.io_block_bytes >= BULK_READ) {
      s->bulk_read = 1;
      ++r->net_bulk_users;
    }
    *received = done;
    return "data";
  }
  if (op == WRITE_DATA) {
    p->offset += done;
    s->queued -= done;
    if (p->offset == p->length) pop_packet(r, s);
    if (!s->queued && (s->drain || s->receipt)) {
      const char *event = s->drain ? "drain" : "flushed";
      s->drain = s->receipt = 0;
      return event;
    }
  }
  return NULL;
}

/* Detach one stream, rotate it to the tail before calling JS. A callback
 * can request close, but only this handoff or shutdown can free a stream. */
qaplet_code qaplet_net_handoff(qaplet_runtime *r, uint64_t *budget) {
  uint64_t now;
  pthread_mutex_lock(&r->mutex);
  int measured = qaplet_clock_locked(r, &now);
  pthread_mutex_unlock(&r->mutex);
  if (!measured) return QAPLET_IO_ERROR;
  stream **link = &r->net_sockets;
  while (*link && !runnable(*link, now)) link = &(*link)->next;
  stream *s = *link;
  if (!s) return QAPLET_OK;
  unsigned char local[BLOCK], *buffer = local;
  size_t received = 0;
  const char *event = NULL;
  if (s->eof && s->client.socket.write_shutdown && !s->receipt) s->closing = 1;
  if (!s->closing && now >= s->deadline) s->error = "ETIMEDOUT";
  if (!s->closing && !s->error) {
    /* A chain of empty writes must let ready transport work make progress. */
    if (s->connected && s->receipt && !s->queued &&
        (!s->last_receipt || s->ending || !transport_ready(s))) {
      s->receipt = 0;
      s->last_receipt = 1;
      event = "flushed";
    } else {
      s->last_receipt = 0;
      event = step(r, s, now, budget, &buffer, &received);
    }
  }
  const char *error = s->error;
  if (error) {
    s->closing = 1;
    s->error = NULL;
    event = "error";
  } else if (s->closing) event = "close";
  *link = s->next;
  int retire = s->closing && !error;
  if (!retire) {
    while (*link) link = &(*link)->next;
    *link = s;
    s->next = NULL;
  }
  if (!event) return QAPLET_OK;
  JSContext *ctx = r->context;
  JSValue callback = JS_DupValue(ctx, s->callback);
  if (retire) dispose(r, s);
  qaplet_code code = QAPLET_OK;
  if (!r->execution_active) {
    qaplet_execution_budget limits;
    code = qaplet_execution_prepare(r, NULL, &limits);
    if (!code) code = qaplet_execution_begin(r, &limits);
    if (!code) r->module_execution = 0;
  }
  if (!code) code = qaplet_execution_dispatch(r);
  if (!code) {
    qaplet_node_checkpoint_delivery(r);
    JSValue args[2] = {JS_NewString(ctx, event), JS_UNDEFINED};
    if (!JS_IsException(args[0])) {
      if (error) args[1] = JS_NewString(ctx, error);
      else if (received) args[1] = JS_NewArrayBufferCopy(ctx, buffer, received);
    }
    JSValue result = JS_IsException(args[0]) || JS_IsException(args[1]) ? JS_EXCEPTION :
                     JS_Call(ctx, callback, JS_UNDEFINED, 2, args);
    if (JS_IsException(result)) {
      JSValue exception = JS_GetException(ctx);
      qaplet_execution_capture_callback_exception(r, exception);
      JS_FreeValue(ctx, exception);
    }
    JS_FreeValue(ctx, result);
    JS_FreeValue(ctx, args[0]);
    JS_FreeValue(ctx, args[1]);
  }
  JS_FreeValue(ctx, callback);
  return code;
}
#endif
