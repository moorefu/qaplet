/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Duplex line %d: %s\n", __LINE__, #test); return 1; } } while (0)

typedef struct {
  unsigned next;
  int forbidden;
  unsigned baselines;
  uint64_t backing;
  uint64_t listeners;
} observation;

enum { HELD_SAMPLE = 14 };

static int counts(const qaplet_node_resource_snapshot *state, uint64_t streams, uint64_t bytes,
                  uint64_t items, uint64_t listeners) {
  return state->stream_objects_current == streams && state->stream_queued_current_bytes == bytes &&
    state->stream_queued_current_items == items && state->listeners_current == listeners;
}

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t argc, const qaplet_value *argv, void *userdata) {
  (void)call;
  static const uint64_t expected[][4] = {
    {1,7,2,0}, {1,7,2,0}, {1,4,1,0}, {0,0,0,0}, {1,0,3,0}, {0,0,0,0}, {2,0,0,5}, {0,0,0,0},
    {1,5,3,0}, {1,4,2,0}, {1,4,2,0}, {1,3,1,0}, {0,0,0,0}, {0,0,0,0}, {1,4,2,0}
  };
  observation *trace = userdata;
  unsigned index = trace->next;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  double marker = argv[0].number;
  if (marker == 99) {
    trace->forbidden = 1;
    return QAPLET_HOST_ERROR;
  }
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &state, NULL) ||
      qaplet_get_resource_snapshot(r, &native, NULL) || native.operation_data_bytes) return QAPLET_HOST_ERROR;
  if (marker == -1 && !trace->baselines && counts(&state, 0, 0, 0, state.listeners_current)) {
    trace->backing = state.backing_current_bytes;
    trace->listeners = state.listeners_current;
    trace->baselines++;
    return QAPLET_OK;
  }
  if (marker == -2 && trace->baselines == 1 && counts(&state, 0, 0, 0, trace->listeners) &&
      state.backing_current_bytes > trace->backing) {
    trace->backing = state.backing_current_bytes;
    trace->baselines++;
    return QAPLET_OK;
  }
  if (marker != index || index >= sizeof(expected) / sizeof(*expected) || trace->baselines != 2)
    return QAPLET_HOST_ERROR;
  const uint64_t *sample = expected[index];
  if (!counts(&state, sample[0], sample[1], sample[2], trace->listeners + sample[3]) ||
      state.backing_current_bytes != trace->backing) {
    fprintf(stderr, "Duplex sample %u: streams %llu bytes %llu items %llu listeners %llu backing %llu\n", index,
            (unsigned long long)state.stream_objects_current, (unsigned long long)state.stream_queued_current_bytes,
            (unsigned long long)state.stream_queued_current_items, (unsigned long long)state.listeners_current,
            (unsigned long long)state.backing_current_bytes);
    return QAPLET_HOST_ERROR;
  }
  trace->next++;
  return QAPLET_OK;
}

static int run(const char *fixture, int held, int stop) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned fd = 0; fd < 3; ++fd) config.stdio[fd] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.stream_objects = 2;
  limits.stream_side_bytes = 4;
  limits.stream_side_items = 2;
  limits.stream_queued_bytes = 7;
  limits.stream_queued_items = 3;
  limits.listeners_per_object = 3;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &r, NULL, NULL) == QAPLET_OK);

  observation trace = {.next = held ? HELD_SAMPLE : 0};
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "observe";
  item.name_length = sizeof("observe") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = observe;
  item.userdata = &trace;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:duplex";
  module.name_length = sizeof("host:duplex") - 1;
  module.exports = &item;
  module.export_count = 1;
  CHECK(qaplet_register_host_module(r, &module, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  char message[256] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code entry = qaplet_run_entry(r, fixture, strlen(fixture), &progress, &diagnostic);
  if (entry) fprintf(stderr, "Duplex entry error %d at sample %u: %s\n", entry, trace.next, message);
  CHECK(entry == QAPLET_OK);
  unsigned samples = held ? HELD_SAMPLE + 1 : HELD_SAMPLE;
  for (unsigned pass = 0; trace.next < samples && pass < 32; ++pass)
    CHECK(qaplet_pump(r, &progress, NULL) == QAPLET_OK);
  CHECK(trace.next == samples && !trace.forbidden);
  if (held) CHECK(progress.phase == QAPLET_PHASE_PENDING);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
        core.lifecycle == QAPLET_OPEN && core.termination_reason == QAPLET_OK);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if (stop) {
    CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
    CHECK(qaplet_run(r, &drive, NULL) == QAPLET_EXECUTION_STOPPED && !trace.forbidden);
    CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK);
    CHECK(counts(&state, 1, 4, 2, 0) && state.backing_current_bytes == trace.backing);
  }
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && !trace.forbidden);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == (stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK) && !core.engine_current_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK &&
        counts(&state, 0, 0, 0, 0) && !state.backing_current_bytes);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  CHECK(!run(argv[1], 0, 0));
  CHECK(!run(argv[2], 1, 1));
  CHECK(!run(argv[2], 1, 0));
  puts("Duplex side budgets and Context retirement: pass");
  return 0;
}
