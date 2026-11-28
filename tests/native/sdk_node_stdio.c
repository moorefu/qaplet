/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "stdio line %d: %s\n", __LINE__, #condition); return 1; } } while (0)

enum route { IGNORE, ATTACH, INPUT, EXIT };
typedef struct { enum route route; unsigned samples; } observation;

static qaplet_code sample(qaplet_runtime *runtime, uint64_t call,
                          size_t count, const qaplet_value *values, void *opaque) {
  (void)call;
  observation *seen = opaque;
  if (count != 1 || values[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  double stage = values[0].number;
  if (stage == 2 && seen->route == ATTACH) {
    if (qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) ||
        qaplet_post_event(runtime, 2, 0, NULL, 0, NULL) != QAPLET_QUEUE_FULL) return QAPLET_HOST_ERROR;
    return QAPLET_OK;
  }
  if (stage != seen->samples || stage > 1) return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(runtime, &streams, NULL) ||
      qaplet_get_resource_snapshot(runtime, &native, NULL)) return QAPLET_HOST_ERROR;
  if (stage == 0) {
    if (seen->route == IGNORE && (streams.stream_objects_current != 3 || native.operations)) return QAPLET_HOST_ERROR;
    if (seen->route == ATTACH && (streams.stream_objects_current != 1 || streams.stream_queued_current_bytes != 8 ||
        native.operations != 2 || native.operation_data_bytes != 8)) return QAPLET_HOST_ERROR;
    if (seen->route == EXIT && (native.operations != 1 || !native.operation_data_bytes)) return QAPLET_HOST_ERROR;
  }
  seen->samples++;
  return QAPLET_OK;
}

static qaplet_m3_config configuration(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (int stream = 0; stream < 3; ++stream) config.stdio[stream] = QAPLET_NODE_STDIO_IGNORE;
  return config;
}

static int run(const char *fixture, enum route route) {
  qaplet_m3_config config = configuration();
  if (route == ATTACH || route == EXIT) config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  if (route == INPUT) config.stdio[0] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.operations = route == INPUT ? 1 : 2;
  config.native.limits.io_block_bytes = 3;
  config.base.limits.event_queue_slots = 1;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.stream_objects = route == IGNORE ? 3 : 1;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);

  observation seen = {.route = route};
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "sample";
  item.name_length = sizeof("sample") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = sample;
  item.userdata = &seen;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:stdio";
  module.name_length = sizeof("host:stdio") - 1;
  module.exports = &item;
  module.export_count = 1;
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);

  char text[256];
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = text;
  diagnostic.capacity = sizeof(text);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_entry(runtime, fixture, strlen(fixture), &progress, &diagnostic);
  if (!code && route != EXIT) code = qaplet_run(runtime, &drive, &diagnostic);
  if (code) fprintf(stderr, "fixture code %u: %s\n", (unsigned)code, text);
  CHECK(!code && seen.samples == 2);
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK && app.application == QAPLET_APP_FINISHED &&
        app.application_reason == (route == EXIT ? QAPLET_APP_REASON_EXIT : QAPLET_APP_REASON_NATURAL) &&
        app.exit_code == (route == EXIT ? 17 : 0) && !app.termination_reason && !app.cleanup_reason);
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  CHECK(qaplet_get_io_snapshot(runtime, &io, NULL) == QAPLET_OK);
  if (route == EXIT) CHECK(io.accepted == 2 && io.cancelled == 2 && !io.completed && !io.transferred_bytes);
  if (route == ATTACH) CHECK(io.accepted == 2 && io.completed == 2 && !io.cancelled && io.transferred_bytes == 8);
  if (route == INPUT) CHECK(io.accepted > 1 && io.completed == io.accepted && !io.cancelled && io.transferred_bytes == 10);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.helper_threads);
  CHECK(qaplet_get_node_resource_snapshot(runtime, &streams, NULL) == QAPLET_OK &&
        !streams.stream_objects_current && !streams.stream_queued_current_bytes);
  CHECK(seen.samples == 2 && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 5);
  int flags = fcntl(STDOUT_FILENO, F_GETFL);
  CHECK(flags >= 0);
  qaplet_m3_config config = configuration();
  config.stdio[2] = QAPLET_NODE_STDIO_UNSET;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_INVALID_ARGUMENT && !runtime);
  config = configuration();
  config.stdio[0] = config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.reactor_registrations = 2;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&config, &runtime, &detail, NULL) == QAPLET_RESOURCE_LIMIT && !runtime &&
        detail.creation_rollback == QAPLET_ROLLBACK_COMPLETE && detail.native_state == QAPLET_NATIVE_QUIESCENT);
  CHECK(!run(argv[1], IGNORE));
  CHECK(!run(argv[2], ATTACH));
  CHECK(!run(argv[3], EXIT));
  CHECK(!run(argv[4], INPUT));
  CHECK(fcntl(STDOUT_FILENO, F_GETFL) == flags);
  /* The Host C library can track its own cursor. Check the actual file extent
   * and position the Host cursor before using the surviving descriptor. */
  CHECK(lseek(STDOUT_FILENO, 0, SEEK_END) == 8);
  CHECK(write(STDOUT_FILENO, "borrowed handle intact\n", 23) == 23);
  return 0;
}
