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

static qaplet_string argument(const char *value) {
  return (qaplet_string){value, strlen(value)};
}

static int absent(const char *path) {
  struct stat info;
  return stat(path, &info) < 0 && errno == ENOENT;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  const char *mode = argv[1], *entry = argv[2];
  const int budget = !strcmp(mode, "budget"), stop = !strcmp(mode, "stop");
  CHECK(budget || stop || !strcmp(mode, "missing"));

  const char *source = budget || stop ? "input.txt" : "missing.txt";
  const char *destination = "converted.txt";
  CHECK(absent(destination));
  qaplet_string arguments[] = {
    argument(argv[0]), argument(entry), argument("--source"), argument(source),
    argument("--output"), argument(destination),
  };
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argc = sizeof(arguments) / sizeof(*arguments);
  config.base.argv = arguments;
  for (unsigned i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.file_descriptors = 1;
  if (budget) limits.whole_file_bytes = 8;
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
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 0 && resources.operation_data_bytes == 0);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(app.native_state == QAPLET_NATIVE_QUIESCENT && app.native_handles == 0 && app.cleanup_reason == QAPLET_OK);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(absent(destination));
  printf("Commander %s: destination absent, application finished, native resources retired, host alive\n", mode);
  return 0;
}
