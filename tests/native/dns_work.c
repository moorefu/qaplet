/* SPDX-License-Identifier: MIT */
/* Private Runtime fixture. Link with --wrap=getaddrinfo and --wrap=freeaddrinfo. */
#include "dns_work.h"
#include "dns_lookup.h"
#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "DNS work line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

static pthread_t owner;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition = PTHREAD_COND_INITIALIZER;
static int held, entered;
static atomic_int calls, frees, fail_system, real_gai;
static double owner_gai, owner_errno;
static int expected_cancel_frees;
static int delivered, cancelled, errors, ipv4, ipv6;
static struct addrinfo mixed[2];

int __real_getaddrinfo(const char *, const char *, const struct addrinfo *, struct addrinfo **);
void __real_freeaddrinfo(struct addrinfo *);

int __wrap_getaddrinfo(const char *name, const char *service, const struct addrinfo *hints,
                       struct addrinfo **list) {
  CHECK(!pthread_equal(owner, pthread_self()));
  ++calls;
  if (!strcmp(name, "dual.example.test")) {
    static struct sockaddr_in v4;
    static struct sockaddr_in6 v6;
    CHECK(hints && hints->ai_family == AF_UNSPEC && !(hints->ai_flags & AI_NUMERICHOST));
    CHECK(inet_pton(AF_INET, "127.0.0.1", &v4.sin_addr) == 1);
    CHECK(inet_pton(AF_INET6, "::1", &v6.sin6_addr) == 1);
    mixed[0] = (struct addrinfo){.ai_family = AF_INET, .ai_addr = (struct sockaddr *)&v4,
        .ai_addrlen = sizeof(v4), .ai_next = &mixed[1]};
    mixed[1] = (struct addrinfo){.ai_family = AF_INET6, .ai_addr = (struct sockaddr *)&v6,
        .ai_addrlen = sizeof(v6)};
    *list = mixed;
    return 0;
  }
  CHECK(hints && (hints->ai_flags & AI_NUMERICHOST));
  if (atomic_exchange(&fail_system, 0)) {
    errno = EMFILE;
    return EAI_SYSTEM;
  }
  int code = __real_getaddrinfo(name, service, hints, list);
  if (code) real_gai = code;
  /* Keep the real result live across a cancellation or close. */
  pthread_mutex_lock(&mutex);
  entered = 1;
  pthread_cond_broadcast(&condition);
  while (held) pthread_cond_wait(&condition, &mutex);
  pthread_mutex_unlock(&mutex);
  return code;
}

void __wrap_freeaddrinfo(struct addrinfo *list) {
  CHECK(!pthread_equal(owner, pthread_self()) && list);
  if (list != mixed) __real_freeaddrinfo(list);
  ++frees;
}

static void hold(int enabled) {
  pthread_mutex_lock(&mutex);
  held = enabled;
  entered = 0;
  pthread_cond_broadcast(&condition);
  pthread_mutex_unlock(&mutex);
}

static double number_field(JSContext *ctx, JSValueConst object, const char *name) {
  JSValue field = JS_GetPropertyStr(ctx, object, name);
  double value;
  CHECK(JS_IsNumber(field) && !JS_ToFloat64(ctx, &value, field));
  JS_FreeValue(ctx, field);
  return value;
}

static JSValue receive(JSContext *ctx, JSValueConst self, int argc, JSValueConst *args) {
  (void)self;
  CHECK(pthread_equal(owner, pthread_self()) && argc == 2);
  ++delivered;
  if (!JS_IsNull(args[0])) {
    CHECK(JS_IsUndefined(args[1]));
    owner_gai = number_field(ctx, args[0], "gai");
    owner_errno = number_field(ctx, args[0], "systemError");
    CHECK(owner_gai != 0);
    ++errors;
  } else if (JS_IsUndefined(args[1])) {
    CHECK(frees == expected_cancel_frees);
    ++cancelled;
  } else {
    double family = number_field(ctx, args[1], "family");
    JSValue address = JS_GetPropertyStr(ctx, args[1], "address");
    CHECK(JS_IsString(address));
    const char *text = JS_ToCString(ctx, address);
    CHECK(text);
    if (family == 4) {
      CHECK(!strcmp(text, "127.0.0.1"));
      ++ipv4;
    } else {
      CHECK(family == 6 && !strcmp(text, "::1"));
      ++ipv6;
    }
    JS_FreeCString(ctx, text);
    JS_FreeValue(ctx, address);
  }
  return JS_UNDEFINED;
}

static void ledger(qaplet_runtime *runtime, unsigned count) {
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(resources.operations == count && resources.operation_data_bytes == count * sizeof(qaplet_dns_request));
  CHECK(work.operations == count && work.data_bytes == resources.operation_data_bytes);
  CHECK(work.worker_threads <= 1 && !work.handlers);
  if (!count) CHECK(!work.running && !work.queued && !work.pending_handoffs && !work.retained_results);
}

static qaplet_runtime *create(unsigned limit, size_t bytes) {
  qaplet_config base = QAPLET_CONFIG_INIT;
  qaplet_m2_config config = QAPLET_M2_CONFIG_INIT;
  config.limits.worker_threads = 1;
  config.limits.operations = limit;
  config.limits.operation_data_bytes = bytes;
  config.limits.io_block_bytes = 1;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m2(&base, &config, &runtime, NULL) == QAPLET_OK);
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.m2_limits.operations == limit && (!bytes || state.m2_limits.operation_data_bytes == bytes));
  return runtime;
}

static void finish(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 3000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  ledger(runtime, 0);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(!work.worker_threads && !work.worker_stack_bytes);
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.native_state == QAPLET_NATIVE_QUIESCENT && !state.native_handles && !state.engine_current_bytes);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
}

/* No synchronous callbacks. Refusals must never deliver at all. */
static qaplet_code lookup(qaplet_runtime *runtime, const char *host, int family,
                          JSValueConst callback, uint64_t *id) {
  int before = delivered;
  qaplet_code code = qaplet_dns_lookup(runtime, host, strlen(host), family, callback, id);
  CHECK(delivered == before);
  return code;
}

static uint64_t submit_held(qaplet_runtime *runtime, JSValueConst callback) {
  uint64_t id;
  hold(1);
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &id) == QAPLET_OK);
  pthread_mutex_lock(&mutex);
  while (!entered) pthread_cond_wait(&condition, &mutex);
  pthread_mutex_unlock(&mutex);
  return id;
}

static size_t native_room(qaplet_runtime *runtime) {
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_OPEN && !state.termination_reason);
  CHECK(state.native_current_bytes <= state.limits.native_storage_bytes);
  return state.limits.native_storage_bytes - state.native_current_bytes;
}

static void drain_ipv4(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  int before = delivered, successes = ipv4;
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(delivered == before + 1 && ipv4 == successes + 1);
  ledger(runtime, 0);
}

static uint64_t retry_ipv4(qaplet_runtime *runtime, JSValueConst callback, uint64_t previous, size_t room) {
  uint64_t id = 0;
  CHECK(native_room(runtime) == room);
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &id) == QAPLET_OK);
  CHECK(id && id != previous);
  drain_ipv4(runtime);
  CHECK(native_room(runtime) == room);
  return id;
}

static void budget_recovery(void) {
  const size_t charge = sizeof(qaplet_dns_request);
  qaplet_runtime *runtime = create(2, charge);
  JSValue callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  /* Allocate pool metadata before measuring the request's own native cost. */
  CHECK(qaplet_native_work_prepare(runtime) == QAPLET_OK);
  size_t room = native_room(runtime);
  CHECK(room >= 2 * charge);
  int started = calls, released = frees;
  uint64_t first = submit_held(runtime, callback), retry = 0;
  ledger(runtime, 1);
  CHECK(native_room(runtime) == room - charge);
  /* A slot and native storage remain, but the only payload is still live. */
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &retry) == QAPLET_RESOURCE_LIMIT);
  CHECK(!retry && native_room(runtime) == room - charge);
  ledger(runtime, 1);
  hold(0);
  drain_ipv4(runtime);
  retry = retry_ipv4(runtime, callback, first, room);
  CHECK(calls == started + 2 && frees == released + 2);

  /* Both slots and the full operation budget are free. Leave native storage
   * one byte short without changing any limit or accounting counter. */
  size_t reserved = room - (charge - 1);
  void *reservation = qaplet_native_alloc(runtime, reserved);
  CHECK(reservation && native_room(runtime) == charge - 1);
  uint64_t next = 0;
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &next) == QAPLET_RESOURCE_LIMIT);
  CHECK(!next && native_room(runtime) == charge - 1);
  ledger(runtime, 0);
  qaplet_native_free(runtime, reservation, reserved);
  retry_ipv4(runtime, callback, retry, room);
  CHECK(calls == started + 3 && frees == released + 3);
  JS_FreeValue(runtime->context, callback);
  finish(runtime);
}

static void system_error_delivery(void) {
  qaplet_runtime *runtime = create(1, 0);
  JSValue callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  int before = delivered, failures = errors, started = calls, released = frees;
  uint64_t id;
  fail_system = 1;
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &id) == QAPLET_OK);
  JS_FreeValue(runtime->context, callback);
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(!fail_system && calls == started + 1 && frees == released);
  CHECK(delivered == before + 1 && errors == failures + 1);
  CHECK(owner_gai == EAI_SYSTEM && owner_errno == EMFILE);
  ledger(runtime, 0);
  finish(runtime);
}

static void close_pending(qaplet_runtime *runtime, int stop_first) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  JSValue callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  int before = delivered, started = calls, released = frees;
  uint64_t first = submit_held(runtime, callback), queued;
  CHECK(lookup(runtime, "::1", 6, callback, &queued) == QAPLET_OK && queued != first);
  JS_FreeValue(runtime->context, callback);
  ledger(runtime, 2);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(work.running == 1 && work.queued == 1 && qaplet_get_lifecycle(runtime) == QAPLET_OPEN);
  if (stop_first) {
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  }
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(delivered == before && calls == started + 1 && frees == released);
  CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
  CHECK(lookup(runtime, "::1", 6, JS_UNDEFINED, &queued) == QAPLET_BAD_STATE);
  ledger(runtime, 1);
  hold(0);
  finish(runtime);
  CHECK(delivered == before && calls == started + 1 && frees == released + 1);
}

static int lists;
static JSValue receive_list(JSContext *ctx, JSValueConst self, int argc, JSValueConst *args) {
  (void)self;
  CHECK(pthread_equal(owner, pthread_self()) && argc == 2 && JS_IsNull(args[0]));
  CHECK(number_field(ctx, args[1], "length") == 2);
  for (unsigned i = 0; i < 2; ++i) {
    JSValue item = JS_GetPropertyUint32(ctx, args[1], i);
    CHECK(number_field(ctx, item, "family") == (i ? 6 : 4));
    JSValue address = JS_GetPropertyStr(ctx, item, "address");
    const char *text = JS_ToCString(ctx, address);
    CHECK(text && !strcmp(text, i ? "::1" : "127.0.0.1"));
    JS_FreeCString(ctx, text);
    JS_FreeValue(ctx, address);
    JS_FreeValue(ctx, item);
  }
  ++lists;
  return JS_UNDEFINED;
}

static void binding_delivery(void) {
  qaplet_runtime *runtime = create(1, 0);
  JSContext *ctx = runtime->context;
  JSValue bindings = JS_NewObjectProto(ctx, JS_NULL);
  CHECK(!qaplet_network_bind_dns(ctx, bindings));
  JSValue start = JS_GetPropertyStr(ctx, bindings, "lookup");
  JSValue args[] = {JS_NewString(ctx, "dual.example.test"), JS_NewInt32(ctx, 0),
                    JS_NewCFunction(ctx, receive_list, "receive_list", 2)};
  JSValue id = JS_Call(ctx, start, JS_UNDEFINED, 3, args);
  CHECK(JS_IsBigInt(ctx, id) && !lists);
  JS_FreeValue(ctx, id);
  JS_FreeValue(ctx, args[0]);
  JS_FreeValue(ctx, args[2]);
  JS_FreeValue(ctx, start);
  JS_FreeValue(ctx, bindings);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && lists == 1);
  ledger(runtime, 0);
  finish(runtime);
}

int main(void) {
  owner = pthread_self();
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_runtime *runtime = create(2, sizeof(qaplet_dns_request) - 1);
  JSValue callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  uint64_t id = 0;
  CHECK(lookup(runtime, "127.0.0.1", 4, callback, &id) == QAPLET_RESOURCE_LIMIT);
  CHECK(!id && !calls);
  ledger(runtime, 0);
  JS_FreeValue(runtime->context, callback);
  finish(runtime);

  runtime = create(2, 0);
  callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  CHECK(lookup(runtime, "bad..host", 0, callback, &id) == QAPLET_INVALID_ARGUMENT);
  CHECK(lookup(runtime, "::1", 6, JS_NULL, &id) == QAPLET_INVALID_ARGUMENT);
  ledger(runtime, 0);
  uint64_t first = submit_held(runtime, callback);
  CHECK(lookup(runtime, "::1", 6, callback, &id) == QAPLET_OK && id != first);
  uint64_t rejected = 0;
  CHECK(lookup(runtime, "::1", 6, callback, &rejected) == QAPLET_RESOURCE_LIMIT && !rejected);
  ledger(runtime, 2);
  expected_cancel_frees = frees; /* The queued request never ran. */
  qaplet_native_work_cancel(runtime, id);
  qaplet_native_work_cancel(runtime, id);
  CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_OK);
  CHECK(delivered == 1 && cancelled == 1 && calls == 1 && !frees);
  ++expected_cancel_frees; /* The running request must free its list before delivery. */
  qaplet_native_work_cancel(runtime, first);
  CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_OK && delivered == 1);
  ledger(runtime, 1);
  hold(0);
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK);
  CHECK(delivered == 2 && cancelled == 2 && frees == 1);
  ledger(runtime, 0);

  CHECK(lookup(runtime, "127.0.0.1", 0, callback, &id) == QAPLET_OK && id != first);
  qaplet_native_work_cancel(runtime, first);
  CHECK(lookup(runtime, "::1", 4, callback, &id) == QAPLET_OK);
  JS_FreeValue(runtime->context, callback);
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(delivered == 4 && cancelled == 2 && errors == 1 && ipv4 == 1 && calls == 3 && frees == 2);
  CHECK(owner_gai == real_gai && !owner_errno);
  ledger(runtime, 0);

  callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  CHECK(lookup(runtime, "::1", 6, callback, &id) == QAPLET_OK);
  CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(delivered == 5 && ipv6 == 1 && calls == 4 && frees == 3);
  ledger(runtime, 0);
  JS_FreeValue(runtime->context, callback);
  close_pending(runtime, 1);
  CHECK(delivered == 5 && calls == 5 && frees == 4);
  close_pending(create(2, 0), 0);
  budget_recovery();
  system_error_delivery();
  /* Hold the first Runtime's only worker and operation slot. The dual
   * record fixture bypasses the numeric lookup gate, so the second
   * Runtime must fully deliver and retire before releasing the first. */
  runtime = create(1, 0);
  callback = JS_NewCFunction(runtime->context, receive, "receive", 2);
  submit_held(runtime, callback);
  JS_FreeValue(runtime->context, callback);
  ledger(runtime, 1);
  int started = calls, released = frees;
  binding_delivery();
  CHECK(calls == started + 1 && frees == released + 1);
  ledger(runtime, 1);
  hold(0);
  drain_ipv4(runtime);
  finish(runtime);
  puts("M4 DNS WorkPool and Loop: pass");
  return 0;
}
