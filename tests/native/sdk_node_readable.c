/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Readable line %d: %s\n", __LINE__, #test); return 1; } } while (0)

typedef struct {
  unsigned next;
  int forbidden_delivery;
  qaplet_node_resource_snapshot held;
} observation;

static int counts(const qaplet_node_resource_snapshot *s, uint64_t streams, uint64_t bytes, uint64_t items) {
  return s->stream_objects_current == streams && s->stream_queued_current_bytes == bytes &&
    s->stream_queued_current_items == items;
}

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *userdata) {
  (void)call;
  observation *trace = userdata;
  static const uint64_t expected[][3] = {{2,6,2}, {2,8,2}, {2,8,2}, {1,1,1}, {2,1,3}, {1,4,2}, {0,0,0}, {1,2,1}};
  if (argc == 1 && argv[0].type == QAPLET_VALUE_DOUBLE && argv[0].number == 99) {
    trace->forbidden_delivery = 1;
    return QAPLET_HOST_ERROR;
  }
  unsigned index = trace->next;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE || argv[0].number != index ||
      index >= sizeof(expected) / sizeof(*expected)) return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &state, NULL) || qaplet_get_resource_snapshot(r, &native, NULL) ||
      !counts(&state, expected[index][0], expected[index][1], expected[index][2]) ||
      state.backing_current_bytes < 4 || native.operation_data_bytes) {
    fprintf(stderr, "Readable sample %u: streams %llu bytes %llu items %llu backing %llu\n", index,
            (unsigned long long)state.stream_objects_current, (unsigned long long)state.stream_queued_current_bytes,
            (unsigned long long)state.stream_queued_current_items, (unsigned long long)state.backing_current_bytes);
    return QAPLET_HOST_ERROR;
  }
  trace->next++;
  trace->held = state;
  return QAPLET_OK;
}

static int run(const char *fixture, int pending, int request_stop) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned fd = 0; fd < 3; fd++) config.stdio[fd] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.buffer_bytes = 8;
  limits.stream_objects = 2;
  limits.stream_side_bytes = 5;
  limits.stream_side_items = 2;
  limits.stream_queued_bytes = 8;
  limits.stream_queued_items = 3;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &r, NULL, NULL) == QAPLET_OK);

  observation trace = {.next = pending ? 7 : 0};
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "observe";
  item.name_length = sizeof("observe") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = observe;
  item.userdata = &trace;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:readable";
  module.name_length = sizeof("host:readable") - 1;
  module.exports = &item;
  module.export_count = 1;
  CHECK(qaplet_register_host_module(r, &module, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(r, fixture, strlen(fixture), &progress, NULL) == QAPLET_OK);
  unsigned samples = pending ? 8 : 7;
  for (unsigned pass = 0; trace.next < samples && pass < 32; pass++)
    CHECK(qaplet_pump(r, &progress, NULL) == QAPLET_OK);
  CHECK(trace.next == samples && !trace.forbidden_delivery);
  if (pending) CHECK(progress.phase == QAPLET_PHASE_PENDING);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
        core.lifecycle == QAPLET_OPEN && core.termination_reason == QAPLET_OK);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if (request_stop) {
    CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
    CHECK(qaplet_run(r, &drive, NULL) == QAPLET_EXECUTION_STOPPED && !trace.forbidden_delivery);
    CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK && counts(&state, 1, 2, 1) &&
          state.backing_current_bytes == trace.held.backing_current_bytes);
  }
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && !trace.forbidden_delivery);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == (request_stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK) && !core.engine_current_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK && counts(&state, 0, 0, 0) &&
        !state.backing_current_bytes && !state.listeners_current);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  CHECK(!run(argv[1], 0, 0));
  CHECK(!run(argv[2], 1, 1));
  CHECK(!run(argv[2], 1, 0));
  puts("Readable queue budgets and Context retirement: pass");
  return 0;
}
