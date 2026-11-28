/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Writable line %d: %s\n", __LINE__, #test); return 1; } } while (0)
enum { MOMENTS = 11 };
typedef enum { SETTLE_WRITES, STOP_HELD_WRITES, CLOSE_HELD_WRITES } retirement;
typedef struct {
  unsigned seen;
  int sampled_admission;
  int forbidden_delivery;
  qaplet_node_resource_snapshot before_admission;
  qaplet_node_resource_snapshot resources[MOMENTS];
  uint64_t operation_bytes[MOMENTS];
} observations;

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *userdata) {
  (void)call;
  observations *trace = userdata;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  if (argv[0].number == 11) {
    trace->forbidden_delivery = 1;
    return QAPLET_HOST_ERROR;
  }
  int before_admission = argv[0].number == -1;
  if (before_admission ? trace->seen || trace->sampled_admission :
      argv[0].number != trace->seen || trace->seen >= MOMENTS) return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot resources = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &resources, NULL) ||
      qaplet_get_resource_snapshot(r, &native, NULL)) return QAPLET_HOST_ERROR;
  if (before_admission) {
    trace->before_admission = resources;
    trace->sampled_admission = 1;
  } else {
    trace->resources[trace->seen] = resources;
    trace->operation_bytes[trace->seen++] = native.operation_data_bytes;
  }
  return QAPLET_OK;
}

static int register_host(qaplet_runtime *r, observations *trace) {
  qaplet_host_export observe_export = QAPLET_HOST_EXPORT_INIT;
  observe_export.name = "observe";
  observe_export.name_length = 7;
  observe_export.kind = QAPLET_HOST_FUNCTION;
  observe_export.function = observe;
  observe_export.userdata = trace;
  qaplet_host_module m = QAPLET_HOST_MODULE_INIT;
  m.name = "host:writable";
  m.name_length = 13;
  m.exports = &observe_export;
  m.export_count = 1;
  return qaplet_register_host_module(r, &m, NULL);
}

static int counts(const qaplet_node_resource_snapshot *s, uint64_t streams, uint64_t bytes, uint64_t items) {
  return s->stream_objects_current == streams && s->stream_queued_current_bytes == bytes &&
    s->stream_queued_current_items == items;
}

static int close_runtime(qaplet_runtime *r, qaplet_code reason) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_node_resource_snapshot resources = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_m2_diagnostic cleanup = QAPLET_M2_DIAGNOSTIC_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(qaplet_get_node_resource_snapshot(r, &resources, NULL) == QAPLET_OK);
  CHECK(counts(&resources, 0, 0, 0) && resources.backing_current_bytes == 0 && resources.listeners_current == 0);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK);
  CHECK(core.lifecycle == QAPLET_CLOSED && core.termination_reason == reason && core.engine_current_bytes == 0);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.io_endpoints &&
        !native.io_operations && !native.helper_threads);
  CHECK(qaplet_get_timer_snapshot(r, &timers, NULL) == QAPLET_OK && !timers.current);
  CHECK(qaplet_get_m2_diagnostic(r, &cleanup, NULL) == QAPLET_OK &&
        cleanup.native_state == QAPLET_NATIVE_QUIESCENT && !cleanup.cleanup_reason &&
        !cleanup.native_uncertain_handles);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

static int run(const char *fixture, retirement scenario) {
  int held_writes = scenario != SETTLE_WRITES;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned fd = 0; fd < 3; fd++) config.stdio[fd] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.stream_objects = 2;
  limits.stream_side_bytes = 5;
  limits.stream_side_items = 2;
  limits.stream_queued_bytes = 8;
  limits.stream_queued_items = 3;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &r, NULL, NULL) == QAPLET_OK);
  observations trace = {.seen = held_writes ? 8 : 0};
  CHECK(register_host(r, &trace) == QAPLET_OK);
  qaplet_progress p = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(r, fixture, strlen(fixture), &p, NULL) == QAPLET_OK);
  for (unsigned attempt = 0; trace.seen < MOMENTS && attempt < 32; ++attempt)
    CHECK(qaplet_pump(r, &p, NULL) == QAPLET_OK);

  CHECK(trace.seen == MOMENTS && !trace.forbidden_delivery);
  if (held_writes) {
    CHECK(counts(&trace.resources[8], 1, 4, 1));
    uint64_t backing = trace.resources[8].backing_current_bytes;
    CHECK(backing >= 10);
    for (unsigned i = 9; i < MOMENTS; ++i) CHECK(counts(&trace.resources[i], 2, 8, 2));
    for (unsigned i = 8; i < MOMENTS; ++i)
      CHECK(trace.resources[i].backing_current_bytes == backing && trace.operation_bytes[i] == 0);
    qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
    qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
          core.lifecycle == QAPLET_OPEN && !core.termination_reason &&
          p.phase == QAPLET_PHASE_PENDING);
    CHECK(qaplet_get_timer_snapshot(r, &timers, NULL) == QAPLET_OK && timers.current == 1);
    qaplet_node_resource_snapshot held = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
    CHECK(qaplet_get_node_resource_snapshot(r, &held, NULL) == QAPLET_OK);
    CHECK(counts(&held, 2, 8, 2) && held.backing_current_bytes == backing);

    if (scenario == CLOSE_HELD_WRITES) {
      CHECK(!close_runtime(r, QAPLET_OK) && !trace.forbidden_delivery);
      puts("Writable direct close with held writes: pass");
      return 0;
    }
    CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    CHECK(qaplet_run(r, &drive, NULL) == QAPLET_EXECUTION_STOPPED && !trace.forbidden_delivery);
    CHECK(qaplet_get_node_resource_snapshot(r, &held, NULL) == QAPLET_OK);
    /* Stop suppresses the timer and its late write callback. The JavaScript
     * heap still owns the write until the Context is physically closed. */
    CHECK(counts(&held, 2, 8, 2) && held.backing_current_bytes == backing);
    CHECK(!close_runtime(r, QAPLET_EXECUTION_STOPPED) && !trace.forbidden_delivery);
    return 0;
  }

  CHECK(trace.sampled_admission && counts(&trace.before_admission, 2, 0, 0));
  CHECK(counts(&trace.resources[0], 2, 0, 0));
  CHECK(trace.resources[0].backing_current_bytes == trace.before_admission.backing_current_bytes &&
        trace.resources[0].backing_peak_bytes == trace.before_admission.backing_peak_bytes);
  for (unsigned i = 1; i <= 3; ++i) CHECK(counts(&trace.resources[i], 2, 8, 3));
  CHECK(counts(&trace.resources[4], 1, 4, 2));
  CHECK(counts(&trace.resources[5], 2, 0, 2));
  CHECK(counts(&trace.resources[6], 1, 3, 1));
  CHECK(counts(&trace.resources[7], 0, 0, 0));
  CHECK(counts(&trace.resources[8], 0, 0, 0));
  CHECK(counts(&trace.resources[9], 1, 5, 2));
  CHECK(counts(&trace.resources[10], 1, 2, 1));
  for (unsigned i = 0; i < MOMENTS; ++i) CHECK(trace.operation_bytes[i] == 0);
  CHECK(trace.resources[7].stream_objects_peak == 2);
  CHECK(trace.resources[7].stream_queued_peak_bytes == 8);
  CHECK(trace.resources[7].stream_queued_peak_items == 3);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
        core.lifecycle == QAPLET_OPEN && !core.termination_reason);
  CHECK(!close_runtime(r, QAPLET_OK) && !trace.forbidden_delivery);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  CHECK(!run(argv[1], SETTLE_WRITES));
  CHECK(!run(argv[2], STOP_HELD_WRITES));
  CHECK(!run(argv[2], CLOSE_HELD_WRITES));
  puts("Writable budget and retirement: pass");
  return 0;
}
