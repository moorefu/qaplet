/* SPDX-License-Identifier: MIT */
/* Private M2 fixture. Use only AI_NUMERICHOST and ports held by this process.
 * From the checkout with the matching private headers and Runtime library:
 * cosmocc -D_GNU_SOURCE -DQAPLET_TCP_M2 -Iinclude -Isrc -I"$QUICKJS" \
 *   tests/native/tcp_client.c src/dns_lookup.c src/dns_work.c \
 *   src/tcp_transport.c src/tcp_client.c "$LIBQAPLET" -lm -lpthread -o client.com
 */
#include "tcp_client.h"
#include "dns_lookup.h"
#include <errno.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "TCP client line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

static qaplet_runtime *runtime;
static qaplet_tcp_client *pending;
static uint16_t port;
static qaplet_code start;
static int delivered;

static JSValue receive(JSContext *ctx, JSValueConst self, int argc, JSValueConst *args) {
  (void)self;
  CHECK(ctx == runtime->context && argc == 2 && !delivered);
  ++delivered;
  CHECK(pthread_equal(runtime->owner, pthread_self()));
  start = qaplet_tcp_connect_dns(runtime, pending, port, args[0], args[1]);
  CHECK(start != QAPLET_JS_EXCEPTION);
  if (!JS_IsNull(args[0])) {
    JSValue gai = JS_GetPropertyStr(ctx, args[0], "gai");
    int32_t value;
    CHECK(!JS_ToInt32(ctx, &value, gai) && value && JS_IsUndefined(args[1]));
    JS_FreeValue(ctx, gai);
  }
  return JS_UNDEFINED;
}

static void ledger(unsigned sockets) {
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m2_snapshot(runtime, &state, NULL));
  CHECK(!qaplet_get_work_snapshot(runtime, &work, NULL));
  CHECK(!work.operations && !work.data_bytes && !work.pending_handoffs && !work.retained_results);
  CHECK(!state.native_uncertain_handles);
  /* While open, the Loop owns two waker handles and a watch. */
  unsigned open = state.lifecycle == QAPLET_OPEN;
  CHECK(state.native_handles == sockets + 2 * open && state.reactor_registrations == sockets + open);
}

static qaplet_code lookup(qaplet_tcp_client *client, const char *host, int family, int cancel) {
  pending = client;
  delivered = 0;
  JSValue callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  uint64_t id = 0;
  CHECK(!qaplet_dns_lookup(runtime, host, strlen(host), family, callback, &id));
  JS_FreeValue(runtime->context, callback);
  CHECK(id && !delivered);
  if (cancel) qaplet_native_work_cancel(runtime, id);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_run(runtime, &drive, NULL) && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(delivered == 1);
  pending = NULL;
  return start;
}

static short wait_for(qaplet_tcp *socket, short events, int timeout_ms) {
  struct pollfd pollfd = qaplet_tcp_watch(socket, events);
  pthread_mutex_unlock(&runtime->mutex);
  CHECK(poll(&pollfd, 1, timeout_ms) == 1);
  pthread_mutex_lock(&runtime->mutex);
  return pollfd.revents;
}

static short ready(qaplet_tcp *socket, short events) {
  return wait_for(socket, events, 2000);
}

static void open_runtime(unsigned watches) {
  qaplet_config base = QAPLET_CONFIG_INIT;
  qaplet_m2_config config = QAPLET_M2_CONFIG_INIT;
  config.limits.worker_threads = config.limits.operations = 1;
  config.limits.operation_data_bytes = sizeof(qaplet_dns_request);
  config.limits.native_handles = 5;
  config.limits.reactor_registrations = watches;
  config.limits.io_block_bytes = 1;
  CHECK(!qaplet_create_m2(&base, &config, &runtime, NULL));
  ledger(0);
}

static void finish(void) {
  ledger(0);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_close(runtime, NULL));
  CHECK(!qaplet_quiesce(runtime, 3000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  ledger(0);
  CHECK(!qaplet_destroy(runtime, NULL));
  runtime = NULL;
}

static void exchange(void) {
  qaplet_tcp server = {0}, peer = {0};
  qaplet_tcp_client client = {0};
  pthread_mutex_lock(&runtime->mutex);
  qaplet_tcp_owner owner = qaplet_tcp_m2_locked(runtime);
  CHECK(!qaplet_tcp_listen(&server, &owner));
  port = server.port;
  CHECK(qaplet_tcp_connect_address(&client.socket, &owner, 4, "127.0.0.1\0x", 11, port)
        == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_tcp_connect_address(&client.socket, &owner, 4, "127.0.0.1", SIZE_MAX, port)
        == QAPLET_INVALID_ARGUMENT);
  pthread_mutex_unlock(&runtime->mutex);

  CHECK(lookup(&client, "::1", 4, 0) == QAPLET_IO_ERROR);
  CHECK(lookup(&client, "::1", 6, 0) == QAPLET_UNSUPPORTED);
  CHECK(lookup(&client, "127.0.0.2", 4, 0) == QAPLET_UNSUPPORTED);
  CHECK(lookup(&client, "127.0.0.1", 4, 1) == QAPLET_CANCELLED);
  CHECK(client.socket.state == QAPLET_TCP_NEW);
  ledger(1);
  CHECK(!lookup(&client, "127.0.0.1", 0, 0));
  ledger(2);

  pthread_mutex_lock(&runtime->mutex);
  CHECK(client.socket.state == QAPLET_TCP_CONNECTING);
  CHECK(!qaplet_tcp_finish(&client.socket, ready(&client.socket, POLLOUT)));
  CHECK(ready(&server, POLLIN) & POLLIN);
  CHECK(!qaplet_tcp_accept(&server, &peer));
  uint64_t budget = 2;
  size_t n;
  char byte;
  CHECK(!qaplet_tcp_write(&client.socket, "OK", 2, &budget, &n) && n == 1 && budget == 1);
  CHECK(ready(&peer, POLLIN) & POLLIN);
  CHECK(!qaplet_tcp_read(&peer, &byte, 1, &budget, &n) && n == 1 && byte == 'O' && !budget);
  CHECK(qaplet_tcp_write(&peer, "R", 1, &budget, &n) == QAPLET_RESOURCE_LIMIT && !n);
  budget = 2;
  CHECK(!qaplet_tcp_write(&peer, "R", 1, &budget, &n) && n == 1);
  CHECK(ready(&client.socket, POLLIN) & POLLIN);
  CHECK(!qaplet_tcp_read(&client.socket, &byte, 1, &budget, &n) && n == 1 && byte == 'R' && !budget);
  CHECK(!qaplet_tcp_close(&peer) && !qaplet_tcp_close(&client.socket));
  pthread_mutex_unlock(&runtime->mutex);
  ledger(1);

  qaplet_tcp_client cancelled = {0};
  CHECK(!lookup(&cancelled, "127.0.0.1", 4, 0));
  pthread_mutex_lock(&runtime->mutex);
  CHECK(!qaplet_tcp_cancel(&cancelled.socket) && !qaplet_tcp_close(&cancelled.socket));
  CHECK(cancelled.socket.state == QAPLET_TCP_CANCELLED);
  CHECK(!qaplet_tcp_close(&server));
  pthread_mutex_unlock(&runtime->mutex);
  ledger(0);
}

static void refusal_and_budget(void) {
  int guard = socket(AF_INET, SOCK_STREAM, 0);
  struct sockaddr_in local = {.sin_family = AF_INET};
  local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  socklen_t size = sizeof(local);
  CHECK(guard >= 0 && !bind(guard, (void *)&local, size));
  CHECK(!getsockname(guard, (void *)&local, &size) && local.sin_port);
  port = ntohs(local.sin_port); /* Bound, never listening. */
  qaplet_tcp_client client = {0};
  qaplet_code code = lookup(&client, "127.0.0.1", 4, 0);
  pthread_mutex_lock(&runtime->mutex);
  /* A refused loopback connect can take just over two seconds on Windows. */
  if (!code) code = qaplet_tcp_finish(&client.socket, wait_for(&client.socket, POLLOUT, 5000));
  CHECK(code == QAPLET_IO_ERROR && client.socket.state == QAPLET_TCP_FAILED);
  CHECK(client.socket.error == ECONNREFUSED && !qaplet_tcp_close(&client.socket));
  pthread_mutex_unlock(&runtime->mutex);
  finish();

  /* Only the waker fits. The resolver must still retire its operation. */
  open_runtime(1);
  qaplet_tcp_client limited = {0};
  CHECK(lookup(&limited, "127.0.0.1", 4, 0) == QAPLET_RESOURCE_LIMIT);
  CHECK(limited.socket.state == QAPLET_TCP_NEW);
  finish();
  CHECK(!close(guard));
}

int main(void) {
  open_runtime(4);
  exchange();
  refusal_and_budget();
  puts("M4.1 DNS to TCP client: pass");
  return 0;
}
