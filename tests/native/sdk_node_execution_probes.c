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
static _Thread_local int fail_clock, failed_clock;

int __wrap_clock_gettime(clockid_t clock, struct timespec *now) {
  if (clock == CLOCK_MONOTONIC && fail_clock) {
    fail_clock = 0;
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

static int register_host(qaplet_runtime *runtime, unsigned *marks) {
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "mark";
  item.name_length = 4;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = mark;
  item.userdata = marks;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:execution";
  module.name_length = 14;
  module.exports = &item;
  module.export_count = 1;
  return qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK;
}

int main(int argc, char **argv) {
  if (argc != 3) return 2;
  int clock_fault = !strcmp(argv[1], "clock");
  int gc = !strcmp(argv[1], "gc");
  if (!clock_fault && !gc && strcmp(argv[1], "reference")) return 2;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.execution_timeout_ms = 600;
  qaplet_runtime *runtime = NULL;
  unsigned marks = 0;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &marks));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, argv[2], strlen(argv[2]), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  collect_before_job = gc;
  fail_clock = clock_fault;
  qaplet_code code = qaplet_pump(runtime, &progress, NULL);
  qaplet_code expected = clock_fault ? QAPLET_CONTROL_FAILURE : gc ? QAPLET_DEADLINE_EXCEEDED : QAPLET_OK;
  CHECK(code == expected && progress.phase == QAPLET_PHASE_DONE);
  CHECK(marks == !expected && failed_clock == clock_fault);
  if (gc) CHECK(gc_ns >= 800000000);
  if (expected) CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK);
  CHECK(detail.primary_reason == expected);
  CHECK(detail.primary_error == (clock_fault ? EIO : 0));
  CHECK(detail.primary_error_domain == (clock_fault ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE));
  CHECK(detail.control_error == (clock_fault ? EIO : 0) && !detail.cleanup_reason);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  puts("controlled execution probe: pass");
  return 0;
}
