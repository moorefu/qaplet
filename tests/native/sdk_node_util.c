/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "util line %d: %s\n", __LINE__, #condition); return 1; } } while (0)

typedef struct { unsigned samples, forbidden; } observation;

static qaplet_code sample(qaplet_runtime *runtime, uint64_t call, size_t count,
                         const qaplet_value *values, void *userdata) {
  (void)call;
  (void)values;
  observation *seen = userdata;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (count || seen->samples || qaplet_get_node_resource_snapshot(runtime, &streams, NULL) ||
      qaplet_get_resource_snapshot(runtime, &native, NULL) ||
      streams.stream_objects_current != 2 || streams.stream_queued_current_bytes != 10 ||
      native.operations != 2 || native.operation_data_bytes != 10)
    return QAPLET_HOST_ERROR;
  ++seen->samples;
  return QAPLET_OK;
}

static qaplet_code forbidden(qaplet_runtime *runtime, uint64_t call, size_t count,
                            const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  (void)count;
  (void)values;
  observation *seen = userdata;
  ++seen->forbidden;
  return QAPLET_HOST_ERROR;
}

int main(int argc, char **argv) {
  CHECK(argc == 3 && (!strcmp(argv[1], "budget") || !strcmp(argv[1], "diagnostic")));
  int budget = !strcmp(argv[1], "budget");
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = QAPLET_NODE_STDIO_IGNORE;
  config.stdio[1] = config.stdio[2] = budget ? QAPLET_NODE_STDIO_ATTACH : QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.io_block_bytes = 3;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.text_bytes = 16;
  limits.stream_side_bytes = 9;
  limits.stream_queued_bytes = 12;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);
  qaplet_node_resource_limits effective = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_get_node_resource_limits(runtime, &effective, NULL) == QAPLET_OK &&
        effective.text_bytes == 16 && effective.stream_side_bytes == 9 && effective.stream_queued_bytes == 12);

  observation seen = {0};
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "sample";
  exports[0].name_length = sizeof("sample") - 1;
  exports[0].function = sample;
  exports[1].name = "forbidden";
  exports[1].name_length = sizeof("forbidden") - 1;
  exports[1].function = forbidden;
  for (unsigned i = 0; i < sizeof(exports)/sizeof(*exports); ++i) {
    exports[i].kind = QAPLET_HOST_FUNCTION;
    exports[i].userdata = &seen;
  }
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:util";
  module.name_length = sizeof("host:util") - 1;
  module.exports = exports;
  module.export_count = sizeof(exports)/sizeof(*exports);
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  char message[64];
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_run_entry(runtime, argv[2], strlen(argv[2]), &progress, &diagnostic);
  if (!code) code = qaplet_run(runtime, &drive, &diagnostic);
  if (budget && code) fprintf(stderr, "util application %u: %s\n", (unsigned)code, message);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK &&
        core.lifecycle == QAPLET_OPEN && !core.termination_reason &&
        qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK &&
        app.application == QAPLET_APP_FINISHED && !seen.forbidden);
  if (budget) {
    qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
    qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
    CHECK(code == QAPLET_OK && seen.samples == 1 && app.application_reason == QAPLET_APP_REASON_NATURAL);
    CHECK(qaplet_get_io_snapshot(runtime, &io, NULL) == QAPLET_OK &&
          io.accepted == 2 && io.completed == 2 && !io.cancelled && io.transferred_bytes == 10);
    CHECK(qaplet_get_node_resource_snapshot(runtime, &streams, NULL) == QAPLET_OK &&
          streams.stream_queued_peak_bytes == 10 && !streams.stream_queued_current_bytes);
  } else {
    CHECK(code == QAPLET_JS_EXCEPTION && !seen.samples && app.application_reason == QAPLET_APP_REASON_EXCEPTION);
    qaplet_result result = QAPLET_RESULT_INIT;
    diagnostic.capacity = 3;
    CHECK(qaplet_get_result(runtime, &result, &diagnostic) == QAPLET_JS_EXCEPTION &&
          (diagnostic.flags & QAPLET_DIAGNOSTIC_TRUNCATED) && diagnostic.length > diagnostic.capacity &&
          message[diagnostic.capacity - 1] == '\0' && !seen.forbidden);
  }
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK &&
        core.lifecycle == QAPLET_CLOSED && !core.engine_current_bytes);
  CHECK(qaplet_get_resource_snapshot(runtime, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.helper_threads);
  CHECK(qaplet_get_node_resource_snapshot(runtime, &streams, NULL) == QAPLET_OK &&
        !streams.stream_objects_current && !streams.stream_queued_current_bytes && !seen.forbidden);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}
