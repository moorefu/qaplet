/* SPDX-License-Identifier: MIT */
/* Included by the private Installer factory test. All QuickJS calls here run
 * on the owning thread, between drives, using values from this Runtime only. */
#include <string.h>

static void check_files(qaplet_runtime *r, unsigned expected) {
  pthread_mutex_lock(&r->mutex);
  uint64_t files = r->node_files_current;
  pthread_mutex_unlock(&r->mutex);
  CHECK(files == expected);
}

static qaplet_runtime *open_reader(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.limits.engine_heap_bytes = 12 * 1024 * 1024;
  for (int i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);
  check_files(r, 0);
  qaplet_progress p = QAPLET_PROGRESS_INIT;
  const char entry[] = "runtime.mjs";
  CHECK(qaplet_run_entry(r, entry, sizeof entry - 1, &p, NULL) == QAPLET_OK);
  qaplet_drive_result d = QAPLET_DRIVE_RESULT_INIT;
  do {
    CHECK(!qaplet_run_once(r, 1000, &d, NULL));
    CHECK(d.phase == QAPLET_PHASE_PENDING);
  } while (d.reason != QAPLET_DRIVE_UNSETTLED_ENTRY);
  check_files(r, 1);
  return r;
}

static void resume_reader(qaplet_runtime *r, const char *action, qaplet_code expected) {
  CHECK(!qaplet_post_event(r, 1, 0, action, strlen(action), NULL));
  qaplet_drive_result d = QAPLET_DRIVE_RESULT_INIT;
  char message[256] = {0};
  qaplet_diagnostic diag = QAPLET_DIAGNOSTIC_INIT;
  diag.message = message;
  diag.capacity = sizeof message;
  qaplet_code result = qaplet_run(r, &d, &diag);
  if (result != expected) fprintf(stderr, "%s returned %d %s\n", action, result, message);
  CHECK(result == expected);
  if (expected == QAPLET_OK) {
    qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
    CHECK(!qaplet_get_m3_snapshot(r, &app, NULL) && app.root_settled && !app.exit_code);
    check_files(r, 0);
  } else if (expected == QAPLET_MEMORY_LIMIT) {
    qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
    CHECK(!qaplet_get_snapshot(r, &state, NULL));
    CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == expected);
  } else CHECK(strstr(message, "Abandoned resource"));
}

static void retire_reader(qaplet_runtime *r) {
  qaplet_drive_result d = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_close(r, NULL));
  CHECK(!qaplet_quiesce(r, 5000, &d, NULL) && d.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m2_snapshot(r, &state, NULL));
  CHECK(!qaplet_get_work_snapshot(r, &work, NULL));
  CHECK(!state.native_handles && !state.native_uncertain_handles && !state.engine_current_bytes);
  CHECK(!work.operations && !work.data_bytes && !work.pending_handoffs && !work.retained_results);
  check_files(r, 0);
  CHECK(!qaplet_destroy(r, NULL));
}

static int resource_runtimes(void) {
  const char *actions[] = {"cancel", "abandon", "exhaust"};
  const qaplet_code results[] = {QAPLET_OK, QAPLET_JS_EXCEPTION, QAPLET_MEMORY_LIMIT};
  for (int i = 0; i < 3; ++i) {
    qaplet_runtime *a = open_reader(), *b = open_reader();
    CHECK(a->engine != b->engine);
    JS_RunGC(a->engine);
    JS_RunGC(b->engine);
    check_files(a, 1);
    check_files(b, 1);
    resume_reader(a, actions[i], results[i]);
    retire_reader(a);
    JS_RunGC(b->engine);
    check_files(b, 1);
    resume_reader(b, "continue", QAPLET_OK);
    retire_reader(b);
    printf("%s returned %d, peer read after GC, both quiescent\n", actions[i], results[i]);
  }
  return 0;
}
