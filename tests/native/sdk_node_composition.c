/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Composition line %d: %s\n", __LINE__, #test); return 1; } } while (0)

typedef struct {
  uint64_t baseline;
  const unsigned *steps;
  size_t step_count;
  size_t next;
  int forbidden;
} observation;

static qaplet_code sample(qaplet_runtime *r, uint64_t call, size_t argc,
                          const qaplet_value *argv, void *data) {
  (void)call;
  observation *trace = data;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  double marker = argv[0].number;
  if (marker == 99) { trace->forbidden = 1; return QAPLET_HOST_ERROR; }
  if (marker < 0 || marker > 12 || marker != (int)marker) return QAPLET_HOST_ERROR;
  unsigned step = (unsigned)marker;
  if (trace->next == trace->step_count || step != trace->steps[trace->next]) return QAPLET_HOST_ERROR;
  static const uint64_t streams[] = {0, 2, 2, 0, 2, 1, 1, 0, 2, 1, 1, 0, 0};
  static const uint64_t bytes[] = {0, 0, 0, 0, 4, 4, 4, 0, 0, 0, 0, 0, 0};
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &state, NULL) != QAPLET_OK) return QAPLET_HOST_ERROR;
  if (step == 0) trace->baseline = state.listeners_current;
  if (state.stream_objects_current != streams[step] || state.stream_queued_current_bytes != bytes[step] ||
      state.stream_queued_current_items != (bytes[step] > 0) ||
      (step == 1 && state.listeners_current != trace->baseline + 2) ||
      (step == 2 && state.listeners_current != trace->baseline + 4) ||
      (step == 8 && state.listeners_current <= trace->baseline) ||
      (step == 9 && state.listeners_current != trace->baseline + 1) ||
      ((step == 10 || step == 12) && state.listeners_current != trace->baseline) ||
      (step == 11 && state.listeners_current != trace->baseline + 3)) {
    fprintf(stderr, "Composition sample %u: streams %llu, queue bytes %llu, listeners %llu\n", step,
      (unsigned long long)state.stream_objects_current, (unsigned long long)state.stream_queued_current_bytes,
      (unsigned long long)state.listeners_current);
    return QAPLET_HOST_ERROR;
  }
  trace->next++;
  return QAPLET_OK;
}

static int run(const char *fixture, int held, qaplet_code cause) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned i = 0; i < 3; i++) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  if (cause == QAPLET_DISPATCH_LIMIT) config.base.limits.execution_dispatches = 32;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.stream_objects = 4;
  limits.listeners_per_object = held ? 12 : 7;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &r, NULL, NULL) == QAPLET_OK);

  static const unsigned budget_steps[] = {0, 11, 12, 1, 1, 2, 2, 3, 9, 10, 3, 4, 5, 6, 7};
  static const unsigned held_steps[] = {0, 8};
  observation trace = {
    .steps = held ? held_steps : budget_steps,
    .step_count = held ? sizeof(held_steps) / sizeof(*held_steps) : sizeof(budget_steps) / sizeof(*budget_steps),
  };
  qaplet_host_export items[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  items[0].name = "sample";
  items[0].name_length = sizeof("sample") - 1;
  items[0].kind = QAPLET_HOST_FUNCTION;
  items[0].function = sample;
  items[0].userdata = &trace;
  items[1].name = "exhaustDispatches";
  items[1].name_length = sizeof("exhaustDispatches") - 1;
  items[1].kind = QAPLET_HOST_CONSTANT;
  items[1].value.type = QAPLET_VALUE_DOUBLE;
  items[1].value.number = cause == QAPLET_DISPATCH_LIMIT;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:composition";
  module.name_length = sizeof("host:composition") - 1;
  module.exports = items;
  module.export_count = sizeof(items) / sizeof(*items);
  CHECK(qaplet_register_host_module(r, &module, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  char message[256] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code result = qaplet_run_entry(r, fixture, strlen(fixture), &progress, &diagnostic);
  for (unsigned i = 0; result == QAPLET_OK && trace.next < trace.step_count && i < 32; i++)
    result = qaplet_pump(r, &progress, &diagnostic);
  if (result != QAPLET_OK) fprintf(stderr, "Composition entry error %d: %s\n", result, message);
  CHECK(result == QAPLET_OK && trace.next == trace.step_count && !trace.forbidden);
  if (held) CHECK(progress.phase == QAPLET_PHASE_PENDING);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_OPEN &&
        core.termination_reason == QAPLET_OK);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (cause == QAPLET_EXECUTION_STOPPED)
    CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
  if (cause != QAPLET_OK) {
    CHECK(qaplet_run(r, &drive, NULL) == cause && !trace.forbidden);
    CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.termination_reason == cause);
  }
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && !trace.forbidden);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == cause && !core.engine_current_bytes);
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK && !state.stream_objects_current &&
        !state.stream_queued_current_bytes && !state.stream_queued_current_items && !state.listeners_current &&
        !state.backing_current_bytes);
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  CHECK(!run(argv[1], 0, QAPLET_OK));
  CHECK(!run(argv[2], 1, QAPLET_EXECUTION_STOPPED));
  CHECK(!run(argv[2], 1, QAPLET_DISPATCH_LIMIT));
  CHECK(!run(argv[2], 1, QAPLET_OK));
  puts("Stream composition admission and retirement: pass");
  return 0;
}
