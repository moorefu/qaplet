/* SPDX-License-Identifier: MIT */
/* Application elapsed deadline through the package-external public C ABI. */
#include "qaplet.h"
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(condition) do { \
  if (!(condition)) { fprintf(stderr, "node deadline line %d: %s\n", __LINE__, #condition); return 1; } \
} while (0)

static const uint64_t total_ms = 1200;

static int sleep_ms(uint64_t ms) {
  struct timespec remaining = {ms / 1000, (ms % 1000) * 1000000};
  while (nanosleep(&remaining, &remaining)) {
    if (errno != EINTR) return 0;
  }
  return 1;
}

static int read_ms(uint64_t *value) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now)) return 0;
  *value = (uint64_t)now.tv_sec * 1000 + (uint64_t)now.tv_nsec / 1000000;
  return 1;
}

static int deadline_case(const char *path, int dwell, int root_pending) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  execution.total_timeout_ms = total_ms;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_execution(&config, NULL, &execution, &runtime, NULL, NULL) == QAPLET_OK);

  qaplet_keepalive keepalive = QAPLET_KEEPALIVE_INIT;
  CHECK(qaplet_keepalive_create(runtime, &keepalive, NULL) == QAPLET_OK);
  if (dwell) CHECK(sleep_ms(total_ms + 30)); /* Before the accepted application start. */
  uint64_t started, ended;
  CHECK(read_ms(&started));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == (root_pending ? QAPLET_PHASE_PENDING : QAPLET_PHASE_DONE));
  qaplet_node_execution_snapshot execution_state = QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_execution_snapshot(runtime, &execution_state, NULL) == QAPLET_OK);
  CHECK(execution_state.application_started && execution_state.ledger_active == !!root_pending);
  CHECK(execution_state.total_timeout_ms == total_ms);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_once(runtime, 25, &drive, NULL) == QAPLET_OK);
  CHECK(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && drive.code == QAPLET_OK);

  if (dwell) CHECK(sleep_ms(total_ms + 30)); /* Real time outside a driver. */
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  qaplet_code code = qaplet_run_once(runtime, dwell ? 0 : total_ms * 4, &drive, &diagnostic);
  if (code != QAPLET_DEADLINE_EXCEEDED) fprintf(stderr, "actual code %u, drive reason %u\n", code, drive.reason);
  CHECK(code == QAPLET_DEADLINE_EXCEEDED && drive.reason == QAPLET_DRIVE_ERROR);
  CHECK(drive.code == QAPLET_DEADLINE_EXCEEDED && diagnostic.code == QAPLET_DEADLINE_EXCEEDED);
  CHECK(drive.phase == QAPLET_PHASE_DONE);
  CHECK(read_ms(&ended) && ended >= started && ended - started >= total_ms);
  if (!dwell) CHECK(ended - started < total_ms * 3);

  CHECK(qaplet_get_node_execution_snapshot(runtime, &execution_state, NULL) == QAPLET_OK);
  CHECK(execution_state.application_started && !execution_state.ledger_active);
  CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_m3_snapshot application = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &application, NULL) == QAPLET_OK);
  CHECK(application.application == QAPLET_APP_FINISHED);
  CHECK(application.application_reason == QAPLET_APP_REASON_CORE_FAILURE);
  CHECK(application.root_settled == !root_pending);
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(native.lifecycle == QAPLET_FAILED && native.termination_reason == QAPLET_DEADLINE_EXCEEDED);
  CHECK(!native.keepalive_tokens && !native.native_handles);
  CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_BAD_STATE);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int stop_before_deadline(const char *path) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  execution.total_timeout_ms = total_ms;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_execution(&config, NULL, &execution, &runtime, NULL, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &snapshot, NULL) == QAPLET_OK);
  CHECK(snapshot.lifecycle == QAPLET_STOP_REQUESTED && snapshot.termination_reason == QAPLET_EXECUTION_STOPPED);
  uint64_t before, after;
  CHECK(read_ms(&before) && sleep_ms(total_ms + 30));
  CHECK(read_ms(&after) && after >= before && after - before >= total_ms);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  CHECK(drive.reason == QAPLET_DRIVE_STOPPED && drive.code == QAPLET_EXECUTION_STOPPED);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_snapshot(runtime, &snapshot, NULL) == QAPLET_OK);
  CHECK(snapshot.lifecycle == QAPLET_CLOSED && snapshot.termination_reason == QAPLET_EXECUTION_STOPPED);
  CHECK(!snapshot.engine_current_bytes && qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_BAD_STATE);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  if (argc != 3) return 2;
  int result = !strcmp(argv[1], "wait") ? deadline_case(argv[2], 0, 1) :
               !strcmp(argv[1], "dwell") ? deadline_case(argv[2], 1, 0) :
               !strcmp(argv[1], "stop-first") ? stop_before_deadline(argv[2]) : 2;
  if (!result) puts("application elapsed deadline: pass");
  return result;
}
