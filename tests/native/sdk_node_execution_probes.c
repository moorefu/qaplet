/* SPDX-License-Identifier: MIT */
/* Link-controlled engine and clock probes using public SDK outcomes. */
#include "qaplet.h"
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>

#define CHECK(condition) do { \
  if (!(condition)) { fprintf(stderr, "execution probe line %d: %s\n", __LINE__, #condition); return 1; } \
} while (0)

typedef struct JSRuntime JSRuntime;
typedef struct JSContext JSContext;
extern void JS_RunGC(JSRuntime *);
extern int __real_JS_ExecutePendingJob(JSRuntime *, JSContext **);
extern int __real_clock_gettime(clockid_t, struct timespec *);
extern int __real_poll(struct pollfd *, nfds_t, int);
extern void *__real_malloc(size_t);
extern ssize_t __real_send(int, const void *, size_t, int);

static uint64_t gc_ns;
static int collect_before_job;
static _Thread_local unsigned fail_clock_in;
static _Thread_local int failed_clock;
static _Thread_local qaplet_runtime *stop_at_poll;
static _Thread_local qaplet_code reason_before_clock;
static _Thread_local int deny_malloc, denied_malloc, deny_wake, denied_wake;

int __wrap_clock_gettime(clockid_t clock, struct timespec *now) {
  if (clock == CLOCK_MONOTONIC && fail_clock_in && !--fail_clock_in) {
    failed_clock = 1;
    errno = EIO;
    return -1;
  }
  return __real_clock_gettime(clock, now);
}

int __wrap_poll(struct pollfd *fds, nfds_t count, int timeout) {
  qaplet_runtime *runtime = stop_at_poll;
  if (!runtime) return __real_poll(fds, count, timeout);
  stop_at_poll = NULL;
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  if (qaplet_request_stop(runtime, NULL) == QAPLET_OK &&
      qaplet_get_snapshot(runtime, &snapshot, NULL) == QAPLET_OK)
    reason_before_clock = snapshot.termination_reason;
  int result = __real_poll(fds, count, timeout);
  /* The current driver samples monotonic time after the actual poll returns. */
  fail_clock_in = 1;
  return result;
}

void *__wrap_malloc(size_t size) {
  if (deny_malloc) {
    denied_malloc = 1;
    errno = ENOMEM;
    return NULL;
  }
  return __real_malloc(size);
}

ssize_t __wrap_send(int socket, const void *data, size_t size, int flags) {
  if (deny_wake) {
    deny_wake = 0;
    denied_wake = 1;
    errno = EIO;
    return -1;
  }
  return __real_send(socket, data, size, flags);
}

static uint64_t monotonic_ns(void) {
  struct timespec now;
  if (__real_clock_gettime(CLOCK_MONOTONIC, &now)) return 0;
  return (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

int __wrap_JS_ExecutePendingJob(JSRuntime *runtime, JSContext **context) {
  if (collect_before_job) {
    collect_before_job = 0;
    for (unsigned i = 0; i < 1000000 && gc_ns < 800000000; ++i) {
      uint64_t before = monotonic_ns();
      JS_RunGC(runtime);
      uint64_t after = monotonic_ns();
      if (!before || after < before) break;
      gc_ns += after - before;
    }
  }
  return __real_JS_ExecutePendingJob(runtime, context);
}

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t count,
                        const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  (void)count;
  (void)values;
  ++*(unsigned *)userdata;
  return QAPLET_OK;
}

static qaplet_code arm_clock(qaplet_runtime *runtime, uint64_t call, size_t count,
                             const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  (void)count;
  (void)values;
  /* The receiver descriptor trap runs this public Host binding. Allow the
   * binding's return-boundary clock check; fail the next sample in now(). */
  if (*(const int *)userdata) fail_clock_in = 2;
  return QAPLET_OK;
}

static int register_host(qaplet_runtime *runtime, unsigned *marks, int *arm_failure) {
  qaplet_host_export exports[2] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "mark";
  exports[0].name_length = 4;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = mark;
  exports[0].userdata = marks;
  exports[1].name = "armClock";
  exports[1].name_length = 8;
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].function = arm_clock;
  exports[1].userdata = arm_failure;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:execution";
  module.name_length = 14;
  module.exports = exports;
  module.export_count = 2;
  return qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK;
}

static qaplet_m3_config configuration(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.execution_timeout_ms = 600;
  return config;
}

static int close_runtime(qaplet_runtime *runtime) {
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int first_cause(qaplet_m2_diagnostic detail, qaplet_code primary, int control_error) {
  CHECK(detail.primary_reason == primary && detail.control_error == control_error);
  CHECK(detail.primary_error == (primary == QAPLET_CONTROL_FAILURE ? EIO : 0));
  CHECK(detail.primary_error_domain == (detail.primary_error ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE));
  CHECK(detail.control_error_domain == (control_error ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE));
  CHECK(!detail.cleanup_reason && !detail.cleanup_error);
  return 0;
}

static int creation_clock_case(void) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  fail_clock_in = 1;
  CHECK(qaplet_create_m3_with_execution(&config, NULL, NULL, &runtime, &detail, NULL) == QAPLET_CONTROL_FAILURE);
  CHECK(failed_clock && !runtime && !first_cause(detail, QAPLET_CONTROL_FAILURE, EIO));
  CHECK(detail.creation_rollback == QAPLET_ROLLBACK_COMPLETE);
  CHECK(detail.native_state == QAPLET_NATIVE_QUIESCENT && !detail.native_uncertain_handles);
  CHECK(qaplet_create_m3_with_execution(&config, NULL, NULL, &runtime, &detail, NULL) == QAPLET_OK);
  CHECK(detail.creation_rollback == QAPLET_ROLLBACK_NONE && !detail.primary_reason);
  return close_runtime(runtime);
}

static int performance_clock_case(const char *entry, int fault) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  unsigned marks = 0;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &marks, &fault));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code expected = fault ? QAPLET_CONTROL_FAILURE : QAPLET_OK;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == expected);
  CHECK(progress.phase == QAPLET_PHASE_DONE && progress.code == expected);
  CHECK(failed_clock == fault && marks == (fault ? 1u : 3u));
  if (fault) {
    qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
    CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == expected);
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_pump(runtime, &progress, NULL) == expected && marks == 1);
    CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_BAD_STATE);
  }
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK && !first_cause(detail, expected, fault ? EIO : 0));
  return close_runtime(runtime);
}

static int pump_case(const char *entry, int clock_fault, int gc) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  unsigned marks = 0;
  int no_fault = 0;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &marks, &no_fault));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  collect_before_job = gc;
  fail_clock_in = clock_fault;
  qaplet_code code = qaplet_pump(runtime, &progress, NULL);
  qaplet_code expected = clock_fault ? QAPLET_CONTROL_FAILURE : gc ? QAPLET_DEADLINE_EXCEEDED : QAPLET_OK;
  CHECK(code == expected && progress.phase == QAPLET_PHASE_DONE);
  CHECK(marks == !expected && failed_clock == clock_fault);
  if (gc) CHECK(gc_ns >= 800000000);
  if (expected) CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK);
  CHECK(!first_cause(detail, expected, clock_fault ? EIO : 0));
  return close_runtime(runtime);
}

static int recorded_cause(qaplet_runtime *runtime, qaplet_code primary, int control_error) {
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK);
  return first_cause(detail, primary, control_error);
}

static int finish_ordering(qaplet_runtime *runtime, const char *entry, qaplet_code primary, int control_error) {
  CHECK(!recorded_cause(runtime, primary, control_error));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_pump(runtime, &progress, NULL) == primary);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(!recorded_cause(runtime, primary, control_error));
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &snapshot, NULL) == QAPLET_OK);
  CHECK(snapshot.lifecycle == QAPLET_CLOSED && snapshot.termination_reason == primary);
  CHECK(!snapshot.engine_current_bytes && qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_BAD_STATE);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int stop_before_clock(const char *entry) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_keepalive keepalive = QAPLET_KEEPALIVE_INIT;
  CHECK(qaplet_keepalive_create(runtime, &keepalive, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  stop_at_poll = runtime;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_once(runtime, 1000, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  CHECK(!stop_at_poll && reason_before_clock == QAPLET_EXECUTION_STOPPED && failed_clock);
  CHECK(drive.reason == QAPLET_DRIVE_STOPPED && drive.code == QAPLET_EXECUTION_STOPPED);
  return finish_ordering(runtime, entry, QAPLET_EXECUTION_STOPPED, EIO);
}

typedef struct {
  qaplet_code competitor;
  int allocation_first;
  int completed;
  unsigned forbidden;
} allocation_order;

static qaplet_code allocate_result(qaplet_runtime *runtime, uint64_t call) {
  static const unsigned char data[4096] = {1};
  qaplet_value value = QAPLET_VALUE_INIT;
  value.type = QAPLET_VALUE_BYTES;
  value.data = data;
  value.length = sizeof(data);
  deny_malloc = 1;
  qaplet_code code = qaplet_host_set_result(runtime, call, &value, NULL);
  deny_malloc = 0;
  return code;
}

static qaplet_code publish_competitor(qaplet_runtime *runtime, qaplet_code reason) {
  if (reason == QAPLET_EXECUTION_STOPPED) return qaplet_request_stop(runtime, NULL);
  deny_wake = 1;
  qaplet_code code = qaplet_wake(runtime, NULL);
  deny_wake = 0;
  return code;
}

static qaplet_code compete_in_host(qaplet_runtime *runtime, uint64_t call, size_t count,
                                   const qaplet_value *values, void *userdata) {
  (void)count;
  (void)values;
  allocation_order *order = userdata;
  qaplet_code first = order->allocation_first ? QAPLET_MEMORY_LIMIT : order->competitor;
  if (order->allocation_first) {
    if (allocate_result(runtime, call) != QAPLET_MEMORY_LIMIT || !denied_malloc) return QAPLET_HOST_ERROR;
  } else if (publish_competitor(runtime, order->competitor) != QAPLET_OK) return QAPLET_HOST_ERROR;
  if (recorded_cause(runtime, first, first == QAPLET_CONTROL_FAILURE ? EIO : 0)) return QAPLET_HOST_ERROR;
  if (order->allocation_first) {
    if (publish_competitor(runtime, order->competitor) != QAPLET_OK) return QAPLET_HOST_ERROR;
  } else if (allocate_result(runtime, call) != QAPLET_MEMORY_LIMIT || !denied_malloc) return QAPLET_HOST_ERROR;
  order->completed = 1;
  return QAPLET_OK;
}

static int allocation_order_case(const char *entry, qaplet_code competitor, int allocation_first) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  allocation_order order = {competitor, allocation_first, 0, 0};
  qaplet_host_export exports[2] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "compete";
  exports[0].name_length = 7;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = compete_in_host;
  exports[0].userdata = &order;
  exports[1].name = "mark";
  exports[1].name_length = 4;
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].function = mark;
  exports[1].userdata = &order.forbidden;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:execution";
  module.name_length = 14;
  module.exports = exports;
  module.export_count = 2;
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code first = allocation_first ? QAPLET_MEMORY_LIMIT : competitor;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == first);
  CHECK(progress.phase == QAPLET_PHASE_DONE && progress.code == first);
  CHECK(order.completed && denied_malloc && !order.forbidden);
  CHECK(denied_wake == (competitor == QAPLET_CONTROL_FAILURE));
  return finish_ordering(runtime, entry, first, denied_wake ? EIO : 0);
}

int main(int argc, char **argv) {
  int result = 2;
  if (argc == 2 && !strcmp(argv[1], "creation-clock")) result = creation_clock_case();
  if (argc == 3) {
    const char *mode = argv[1];
    if (!strcmp(mode, "reference")) result = pump_case(argv[2], 0, 0);
    if (!strcmp(mode, "clock")) result = pump_case(argv[2], 1, 0);
    if (!strcmp(mode, "gc")) result = pump_case(argv[2], 0, 1);
    if (!strcmp(mode, "performance-reference")) result = performance_clock_case(argv[2], 0);
    if (!strcmp(mode, "performance-clock")) result = performance_clock_case(argv[2], 1);
    if (!strcmp(mode, "stop-before-clock")) result = stop_before_clock(argv[2]);
    if (!strcmp(mode, "stop-before-allocation")) result = allocation_order_case(argv[2], QAPLET_EXECUTION_STOPPED, 0);
    if (!strcmp(mode, "allocation-before-stop")) result = allocation_order_case(argv[2], QAPLET_EXECUTION_STOPPED, 1);
    if (!strcmp(mode, "control-before-allocation")) result = allocation_order_case(argv[2], QAPLET_CONTROL_FAILURE, 0);
    if (!strcmp(mode, "allocation-before-control")) result = allocation_order_case(argv[2], QAPLET_CONTROL_FAILURE, 1);
  }
  if (!result) puts("controlled execution probe: pass");
  return result;
}
