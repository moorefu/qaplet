/* SPDX-License-Identifier: MIT */
/* Controlled public Host using named POSIX clock and allocator wrappers. */
#include "qaplet.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "timer fault line %d: %s\n", __LINE__, #x); return 1; } } while (0)

enum scenario { ALLOCATION, CONTROL_FIRST, STOP_FIRST };
static _Thread_local int armed_allocator, armed_clock;
static unsigned observed_null, observed_clock;
void *__real_malloc(size_t);
int __real_clock_gettime(clockid_t, struct timespec *);

void *__wrap_malloc(size_t size) {
  if (!armed_allocator) return __real_malloc(size);
  ++observed_null;
  errno = ENOMEM;
  return NULL;
}

int __wrap_clock_gettime(clockid_t clock, struct timespec *now) {
  if (!armed_clock || clock != CLOCK_MONOTONIC) return __real_clock_gettime(clock, now);
  armed_clock = 0;
  ++observed_clock;
  errno = EIO;
  return -1;
}

typedef struct {
  enum scenario mode;
  unsigned called, unexpected;
} observation;

static qaplet_code arm(qaplet_runtime *r, uint64_t call, size_t n,
                       const qaplet_value *args, void *opaque) {
  (void)r;
  (void)call;
  (void)args;
  observation *seen = opaque;
  if (n || seen->mode != ALLOCATION || seen->called++) return QAPLET_HOST_ERROR;
  armed_allocator = 1;
  return QAPLET_OK;
}

static qaplet_code forbidden(qaplet_runtime *r, uint64_t call, size_t n,
                             const qaplet_value *args, void *opaque) {
  (void)r;
  (void)call;
  (void)n;
  (void)args;
  ++((observation *)opaque)->unexpected;
  return QAPLET_HOST_ERROR;
}

static void unexpected_timer(qaplet_runtime *r, const qaplet_timer *t, void *opaque) {
  (void)r;
  (void)t;
  ++((observation *)opaque)->unexpected;
}

static qaplet_code fault(qaplet_runtime *r, uint64_t call, size_t n,
                         const qaplet_value *args, void *opaque) {
  (void)call;
  (void)args;
  observation *seen = opaque;
  if (n || seen->mode == ALLOCATION || seen->called++) return QAPLET_HOST_ERROR;
  if (seen->mode == CONTROL_FIRST) {
    qaplet_timer timer = {17, 31, 42};
    qaplet_timer unchanged = timer;
    armed_clock = 1;
    if (qaplet_timer_create(r, 1000, unexpected_timer, seen, &timer, NULL) != QAPLET_CONTROL_FAILURE ||
        memcmp(&timer, &unchanged, sizeof(timer))) return QAPLET_HOST_ERROR;
    return qaplet_request_stop(r, NULL);
  }
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  if (qaplet_request_stop(r, NULL) != QAPLET_OK) return QAPLET_HOST_ERROR;
  armed_clock = 1;
  if (qaplet_get_timer_snapshot(r, &timers, NULL) != QAPLET_CONTROL_FAILURE) return QAPLET_HOST_ERROR;
  return QAPLET_OK;
}

static int diagnostic(qaplet_runtime *r, qaplet_code expected, int control) {
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  if (qaplet_get_m2_diagnostic(r, &detail, NULL) != QAPLET_OK || detail.primary_reason != expected ||
      detail.cleanup_reason || detail.control_error != (control ? EIO : 0) ||
      detail.control_error_domain != (control ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE)) return 0;
  if (expected == QAPLET_CONTROL_FAILURE)
    return detail.primary_error == EIO && detail.primary_error_domain == QAPLET_ERROR_DOMAIN_ERRNO;
  return !detail.primary_error && detail.primary_error_domain == QAPLET_ERROR_DOMAIN_NONE;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  const char *mode = argv[1];
  enum scenario kind = !strcmp(mode, "allocation") ? ALLOCATION :
    !strcmp(mode, "control-first") ? CONTROL_FIRST : STOP_FIRST;
  CHECK(kind != STOP_FIRST || !strcmp(mode, "stop-first"));
  observation seen = {.mode = kind};
  qaplet_runtime *r = NULL;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.timers = 2;
  config.base.limits.pump_jobs = 1;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);
  static const char *const names[] = {"arm", "fault", "forbidden", "mode"};
  static const qaplet_host_function functions[] = {arm, fault, forbidden};
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT,
                                  QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  for (unsigned i = 0; i < 4; ++i) {
    exports[i].name = names[i];
    exports[i].name_length = strlen(names[i]);
    exports[i].userdata = &seen;
    if (i < 3) {
      exports[i].kind = QAPLET_HOST_FUNCTION;
      exports[i].function = functions[i];
    }
  }
  exports[3].kind = QAPLET_HOST_CONSTANT;
  exports[3].value.type = QAPLET_VALUE_STRING;
  exports[3].value.data = mode;
  exports[3].value.length = strlen(mode);
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:timer-faults";
  host.name_length = strlen(host.name);
  host.exports = exports;
  host.export_count = 4;
  CHECK(qaplet_register_host_module(r, &host, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_entry(r, argv[2], strlen(argv[2]), &progress, NULL);
  for (unsigned i = 0; i < 64 && !code; ++i) code = qaplet_run_once(r, 10, &drive, NULL);
  armed_allocator = 0;
  if (seen.called != 1 || seen.unexpected)
    fprintf(stderr, "timer fault %s: host calls=%u continuation calls=%u nulls=%u clock faults=%u drive code=%u\n",
            mode, seen.called, seen.unexpected, observed_null, observed_clock, code);
  CHECK(seen.called == 1 && !seen.unexpected);
  qaplet_code expected = kind == ALLOCATION ? QAPLET_MEMORY_LIMIT :
    kind == CONTROL_FIRST ? QAPLET_CONTROL_FAILURE : QAPLET_EXECUTION_STOPPED;
  CHECK(code == expected);
  CHECK(kind == ALLOCATION ? observed_null > 0 && !observed_clock : observed_clock == 1 && !observed_null);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &state, NULL) == QAPLET_OK && state.termination_reason == expected &&
        state.lifecycle == (kind == STOP_FIRST ? QAPLET_STOPPED : QAPLET_FAILED));
  CHECK(diagnostic(r, expected, kind != ALLOCATION));
  CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK && diagnostic(r, expected, kind != ALLOCATION));
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && diagnostic(r, expected, kind != ALLOCATION));
  CHECK(qaplet_get_snapshot(r, &state, NULL) == QAPLET_OK &&
        state.lifecycle == QAPLET_CLOSED && !state.engine_current_bytes);
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  CHECK(qaplet_get_timer_snapshot(r, &timers, NULL) == QAPLET_OK && !timers.current && !timers.reserved_bytes);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK && !seen.unexpected);
  printf("timer controlled %s: observed fault, retained first cause, native quiescence: pass\n", mode);
  return 0;
}
