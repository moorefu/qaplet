/* SPDX-License-Identifier: MIT */
/* Link-controlled engine and clock probes using public SDK outcomes. */
#include "qaplet.h"
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(condition) do { \
  if (!(condition)) { fprintf(stderr, "execution probe line %d: %s\n", __LINE__, #condition); return 1; } \
} while (0)

typedef struct JSRuntime JSRuntime;
typedef struct JSContext JSContext;
extern void JS_RunGC(JSRuntime *);
extern int __real_JS_ExecutePendingJob(JSRuntime *, JSContext **);
extern int __real_clock_gettime(clockid_t, struct timespec *);

static uint64_t gc_ns;
static int collect_before_job;
static _Thread_local unsigned fail_clock_in;
static _Thread_local int failed_clock;

int __wrap_clock_gettime(clockid_t clock, struct timespec *now) {
  if (clock == CLOCK_MONOTONIC && fail_clock_in && !--fail_clock_in) {
    failed_clock = 1;
    errno = EIO;
    return -1;
  }
  return __real_clock_gettime(clock, now);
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

static int first_cause(qaplet_m2_diagnostic detail, qaplet_code code) {
  int clock_fault = code == QAPLET_CONTROL_FAILURE;
  int error = clock_fault ? EIO : 0;
  qaplet_error_domain domain = clock_fault ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE;
  CHECK(detail.primary_reason == code && detail.primary_error == error && detail.primary_error_domain == domain);
  CHECK(detail.control_error == error && detail.control_error_domain == domain && !detail.cleanup_reason);
  return 0;
}

static int creation_clock_case(void) {
  qaplet_m3_config config = configuration();
  qaplet_runtime *runtime = NULL;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  fail_clock_in = 1;
  CHECK(qaplet_create_m3_with_execution(&config, NULL, NULL, &runtime, &detail, NULL) == QAPLET_CONTROL_FAILURE);
  CHECK(failed_clock && !runtime && !first_cause(detail, QAPLET_CONTROL_FAILURE));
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
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK && !first_cause(detail, expected));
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
  CHECK(!first_cause(detail, expected));
  return close_runtime(runtime);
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
  }
  if (!result) puts("controlled execution probe: pass");
  return result;
}
