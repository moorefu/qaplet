/* SPDX-License-Identifier: MIT */
#include "qaplet.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>

#define CHECK(test) do { if (!(test)) { \
  fprintf(stderr, "Commander Host line %d: %s\n", __LINE__, #test); \
  return 1; \
} } while (0)

enum { WHOLE_FILE_LIMIT = 8 };

static qaplet_string argument(const char *value) {
  return (qaplet_string){value, strlen(value)};
}

static int absent(const char *path) {
  struct stat info;
  return stat(path, &info) < 0 && errno == ENOENT;
}

static int readable_over_limit(const char *path) {
  unsigned char prefix[WHOLE_FILE_LIMIT + 1];
  FILE *file = fopen(path, "rb");
  if (!file) return 0;
  const int readable = fread(prefix, 1, sizeof(prefix), file) == sizeof(prefix) && !ferror(file);
  return fclose(file) == 0 && readable;
}

static int retire(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 0 && resources.operation_data_bytes == 0);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(app.native_state == QAPLET_NATIVE_QUIESCENT && app.native_handles == 0 && app.cleanup_reason == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && core.engine_current_bytes == 0);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int stack_budget(const char *binary, const char *mode, const char *entry, int expect_limit) {
  qaplet_string arguments[] = {argument(binary), argument(entry), argument(mode)};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argc = sizeof(arguments) / sizeof(*arguments);
  config.base.argv = arguments;
  config.base.limits.engine_heap_bytes = 8 * 1024 * 1024;
  config.base.limits.execution_timeout_ms = 5000;
  for (unsigned i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  if (code == QAPLET_OK) code = qaplet_run(runtime, &drive, NULL);
  const qaplet_code expected = expect_limit ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
  CHECK(code == expected);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK);
  CHECK(core.termination_reason == expected && core.engine_peak_bytes <= config.base.limits.engine_heap_bytes);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(app.application == QAPLET_APP_FINISHED);
  if (expect_limit) {
    CHECK(!app.root_settled && app.application_reason == QAPLET_APP_REASON_CORE_FAILURE);
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && core.termination_reason == expected);
  } else {
    CHECK(app.root_settled && app.application_reason == QAPLET_APP_REASON_NATURAL && app.exit_code == 0);
  }
  CHECK(retire(runtime) == 0);
  printf("Commander %s: heap ceiling honored, terminal cause preserved, resources retired\n", mode);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  const char *mode = argv[1], *entry = argv[2];
  if (!strcmp(mode, "stack-fit") || !strcmp(mode, "stack-heap"))
    return stack_budget(argv[0], mode, entry, !strcmp(mode, "stack-heap"));
  const int budget = !strcmp(mode, "budget"), stop = !strcmp(mode, "stop");
  CHECK(budget || stop || !strcmp(mode, "missing"));

  const char *source = budget || stop ? "input.txt" : "missing.txt";
  const char *destination = "converted.txt";
  CHECK(budget || stop ? readable_over_limit(source) : absent(source));
  CHECK(absent(destination));
  qaplet_string arguments[] = {
    argument(argv[0]), argument(entry), argument("--source"), argument(source),
    argument("--output"), argument(destination),
  };
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argc = sizeof(arguments) / sizeof(*arguments);
  config.base.argv = arguments;
  for (unsigned i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  config.stdio[2] = QAPLET_NODE_STDIO_ATTACH;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.file_descriptors = 1;
  if (budget) limits.whole_file_bytes = WHOLE_FILE_LIMIT;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  if (stop) {
    CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
    CHECK(progress.phase == QAPLET_PHASE_PENDING && resources.operations > 0);
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  } else {
    CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK);
  }

  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(app.application == QAPLET_APP_FINISHED);
  if (stop) {
    CHECK(app.application_reason == QAPLET_APP_REASON_STOP && !app.root_settled);
  } else {
    CHECK(app.application_reason == QAPLET_APP_REASON_NATURAL && app.root_settled);
    CHECK(app.exit_code == 2 && app.termination_reason == QAPLET_OK);
  }
  CHECK(absent(destination));
  CHECK(retire(runtime) == 0);
  CHECK(absent(destination));
  printf("Commander %s: destination absent, application finished, native resources retired, host alive\n", mode);
  return 0;
}
