/* SPDX-License-Identifier: MIT */
/* Public C consumer: active work, Host dwell, and quota-independent ledgers. */
#include "qaplet.h"
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(condition) do { \
  if (!(condition)) { fprintf(stderr, "active execution line %d: %s\n", __LINE__, #condition); return 1; } \
} while (0)

typedef struct {
  unsigned delays, marks;
  uint64_t milliseconds;
} observation;

static int sleep_ms(uint64_t ms) {
  struct timespec remaining = {ms / 1000, (ms % 1000) * 1000000};
  while (nanosleep(&remaining, &remaining)) {
    if (errno != EINTR) return 0;
  }
  return 1;
}

static qaplet_code delay(qaplet_runtime *runtime, uint64_t call, size_t count,
                         const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  (void)count;
  (void)values;
  observation *observed = userdata;
  if (!sleep_ms(observed->milliseconds)) return QAPLET_HOST_ERROR;
  ++observed->delays;
  return QAPLET_OK;
}

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t count,
                        const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  (void)count;
  (void)values;
  observation *observed = userdata;
  ++observed->marks;
  return QAPLET_OK;
}

static qaplet_m3_config config(void) {
  qaplet_m3_config value = QAPLET_M3_CONFIG_INIT;
  value.stdio[0] = value.stdio[1] = value.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  return value;
}

static int register_host(qaplet_runtime *runtime, observation *observed) {
  qaplet_host_export exports[2] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "delay";
  exports[0].name_length = 5;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = delay;
  exports[0].userdata = observed;
  exports[1].name = "mark";
  exports[1].name_length = 4;
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].function = mark;
  exports[1].userdata = observed;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:execution";
  module.name_length = 14;
  module.exports = exports;
  module.export_count = 2;
  return qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK;
}

static int close_runtime(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK);
  CHECK(drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static qaplet_code advance(qaplet_runtime *runtime, qaplet_progress *progress, unsigned iteration) {
  if (iteration % 2) return qaplet_pump(runtime, progress, NULL);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_once(runtime, 0, &drive, NULL);
  progress->phase = drive.phase;
  return code;
}

static int effective_limits_case(const char *entry) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  options.base.limits.execution_timeout_ms = 5000;
  options.base.limits.execution_dispatches = 97;
  options.base.limits.pump_jobs = 1;
  qaplet_execution_options entry_limits = QAPLET_EXECUTION_OPTIONS_INIT;
  entry_limits.timeout_ms = 1200;
  entry_limits.max_dispatches = 11;
  observation observed = {0};
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &observed));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry_with_options(runtime, entry, strlen(entry), &entry_limits, &progress, NULL) == QAPLET_OK);
  qaplet_node_execution_snapshot limits = QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  for (unsigned i = 0; i < 3; ++i) {
    CHECK(progress.phase == QAPLET_PHASE_PENDING);
    CHECK(qaplet_get_node_execution_snapshot(runtime, &limits, NULL) == QAPLET_OK);
    CHECK(limits.ledger_active && limits.application_started);
    CHECK(limits.active_timeout_ms == 1200 && limits.dispatch_limit == 11);
    if (i < 2) CHECK(advance(runtime, &progress, i) == QAPLET_OK);
  }
  for (unsigned i = 0; i < 12 && progress.phase == QAPLET_PHASE_PENDING; ++i)
    CHECK(advance(runtime, &progress, i) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_DONE);
  CHECK(qaplet_get_node_execution_snapshot(runtime, &limits, NULL) == QAPLET_OK);
  CHECK(!limits.ledger_active && limits.application_started);
  CHECK(limits.active_timeout_ms == 5000 && limits.dispatch_limit == 97);
  CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  CHECK(advance(runtime, &progress, 0) == QAPLET_OK);
  CHECK(qaplet_get_node_execution_snapshot(runtime, &limits, NULL) == QAPLET_OK);
  CHECK(limits.ledger_active && limits.active_timeout_ms == 5000 && limits.dispatch_limit == 97);
  for (unsigned i = 0; i < 8 && progress.phase == QAPLET_PHASE_PENDING; ++i)
    CHECK(advance(runtime, &progress, i) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_DONE && observed.marks == 1);
  CHECK(!close_runtime(runtime));
  return 0;
}

typedef enum {
  ROOT_LEDGER,
  CALLBACK_CHECKPOINT,
  INDEPENDENT_CALLBACKS,
} budget_scenario;

static int budget_case(const char *entry, budget_scenario scenario) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  options.base.limits.execution_timeout_ms = 900;
  options.base.limits.pump_jobs = 1;
  if (scenario == INDEPENDENT_CALLBACKS) options.base.limits.execution_dispatches = 2;
  observation observed = {.milliseconds = 550};
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &observed));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  if (scenario != ROOT_LEDGER) {
    for (unsigned i = 0; i < 8 && progress.phase == QAPLET_PHASE_PENDING; ++i)
      CHECK(advance(runtime, &progress, i) == QAPLET_OK);
    CHECK(progress.phase == QAPLET_PHASE_DONE);
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  }
  for (unsigned i = 0; i < 8 && !observed.delays; ++i)
    CHECK(advance(runtime, &progress, i) == QAPLET_OK);
  CHECK(observed.delays == 1);
  CHECK(sleep_ms(1100));
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  if (scenario == INDEPENDENT_CALLBACKS) {
    for (unsigned repeat = 0; repeat < 3; ++repeat) {
      for (unsigned i = 0; i < 8 && (observed.marks < repeat + 1 || progress.phase == QAPLET_PHASE_PENDING); ++i)
        CHECK(advance(runtime, &progress, i) == QAPLET_OK);
      CHECK(observed.marks == repeat + 1 && observed.delays == repeat + 1);
      CHECK(progress.phase == QAPLET_PHASE_DONE);
      CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
      CHECK(state.lifecycle == QAPLET_OPEN && !state.termination_reason && state.execution_dispatches == 2);
      if (repeat + 1 < 3) CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
    }
  } else {
    qaplet_code code = QAPLET_OK;
    for (unsigned i = 0; i < 8 && !code; ++i) code = advance(runtime, &progress, i+1);
    CHECK(code == QAPLET_DEADLINE_EXCEEDED);
    CHECK(observed.delays == 2 && !observed.marks);
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
    CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == QAPLET_DEADLINE_EXCEEDED);
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
    CHECK(state.termination_reason == QAPLET_DEADLINE_EXCEEDED);
  }
  CHECK(!close_runtime(runtime));
  return 0;
}

static int host_dwell_case(const char *entry) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  CHECK(sleep_ms(650));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  CHECK(sleep_ms(31000));
  CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  for (unsigned i = 0; i < 8 && progress.phase == QAPLET_PHASE_PENDING; ++i)
    CHECK(advance(runtime, &progress, i) == QAPLET_OK);
  qaplet_m3_snapshot state = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &state, NULL) == QAPLET_OK && state.root_settled);
  CHECK(progress.phase == QAPLET_PHASE_DONE);
  CHECK(!close_runtime(runtime));
  return 0;
}

static int dispatch_case(const char *entry) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  for (unsigned i = 0; i < 500 && !code && progress.phase == QAPLET_PHASE_PENDING; ++i)
    code = advance(runtime, &progress, i);
  CHECK(code == QAPLET_DISPATCH_LIMIT);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == QAPLET_DISPATCH_LIMIT);
  CHECK(state.execution_dispatches == 100000);
  CHECK(!close_runtime(runtime));
  return 0;
}

static int shared_dispatch_case(const char *entry) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  options.base.limits.pump_jobs = 256;
  observation observed = {0};
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  CHECK(register_host(runtime, &observed));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING && !observed.marks);
  CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);

  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  for (unsigned i = 0; i < 2; ++i) {
    uint64_t before = state.execution_dispatches;
    CHECK(advance(runtime, &progress, i) == QAPLET_OK && progress.phase == QAPLET_PHASE_PENDING);
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
    CHECK(state.execution_dispatches > before && state.execution_dispatches < 50000);
    CHECK(observed.marks == 1);
  }
  qaplet_code code = QAPLET_OK;
  for (unsigned i = 2; i < 500 && !code && progress.phase == QAPLET_PHASE_PENDING; ++i)
    code = advance(runtime, &progress, i);
  CHECK(code == QAPLET_DISPATCH_LIMIT && progress.phase == QAPLET_PHASE_DONE);
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == QAPLET_DISPATCH_LIMIT);
  CHECK(state.execution_dispatches == 100000 && observed.marks == 4);
  CHECK(!close_runtime(runtime));
  return 0;
}

typedef struct {
  pthread_mutex_t mutex;
  pthread_cond_t changed;
  int entered, released, returned, cancelled;
} work_gate;

static qaplet_code held_work(qaplet_work_context *context, const void *input, size_t length,
                             qaplet_work_output *output, void *userdata) {
  work_gate *gate = userdata;
  pthread_mutex_lock(&gate->mutex);
  gate->entered = 1;
  pthread_cond_broadcast(&gate->changed);
  while (!gate->released) pthread_cond_wait(&gate->changed, &gate->mutex);
  gate->cancelled = qaplet_work_cancelled(context);
  gate->returned = 1;
  pthread_mutex_unlock(&gate->mutex);
  if (length != 1 || *(const unsigned char *)input != 17 || output->capacity < 1) return QAPLET_HOST_ERROR;
  *(unsigned char *)output->data = 42;
  output->length = 1;
  return QAPLET_OK;
}

static int held_deadline_case(const char *entry) {
  qaplet_m3_config options = config();
  options.native.limits.operations = 1;
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  execution.total_timeout_ms = 1200;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_execution(&options, NULL, &execution, &runtime, NULL, NULL) == QAPLET_OK);
  work_gate gate = {PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, 0, 0, 0, 0};
  qaplet_work_handler handler = QAPLET_WORK_HANDLER_INIT;
  handler.name = "held";
  handler.name_length = 4;
  handler.function = held_work;
  handler.userdata = &gate;
  handler.input_bytes = handler.output_bytes = 1;
  CHECK(qaplet_register_work_handler(runtime, &handler, NULL) == QAPLET_OK);
  const unsigned char input = 17;
  qaplet_work_task accepted = QAPLET_WORK_TASK_INIT;
  qaplet_work_task refused = QAPLET_WORK_TASK_INIT;
  CHECK(qaplet_work_submit(runtime, "held", 4, &input, 1, &accepted, NULL) == QAPLET_OK);
  pthread_mutex_lock(&gate.mutex);
  while (!gate.entered) pthread_cond_wait(&gate.changed, &gate.mutex);
  pthread_mutex_unlock(&gate.mutex);
  CHECK(qaplet_work_submit(runtime, "held", 4, &input, 1, &refused, NULL) == QAPLET_RESOURCE_LIMIT);
  CHECK(!refused.generation);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  qaplet_drive_result result = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_once(runtime, 4000, &result, NULL) == QAPLET_DEADLINE_EXCEEDED);
  CHECK(result.reason == QAPLET_DRIVE_ERROR);
  qaplet_work_status status = QAPLET_WORK_STATUS_INIT;
  CHECK(qaplet_get_work_status(runtime, &accepted, &status, NULL) == QAPLET_OK);
  CHECK(status.code == QAPLET_CANCELLED && status.physical_pending);
  CHECK(qaplet_work_release(runtime, &accepted, NULL) == QAPLET_OK);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 0, &result, NULL) == QAPLET_OK && result.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(work.operations == 1 && work.running == 1 && work.data_bytes);

  pthread_mutex_lock(&gate.mutex);
  int returned_early = gate.returned;
  gate.released = 1;
  pthread_cond_broadcast(&gate.changed);
  pthread_mutex_unlock(&gate.mutex);
  CHECK(!returned_early);
  CHECK(qaplet_quiesce(runtime, 1000, &result, NULL) == QAPLET_OK && result.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(!work.operations && !work.running && !work.data_bytes && !work.worker_threads);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_CLOSED && state.termination_reason == QAPLET_DEADLINE_EXCEEDED);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(gate.returned && gate.cancelled);
  CHECK(!pthread_cond_destroy(&gate.changed) && !pthread_mutex_destroy(&gate.mutex));
  return 0;
}

static int owner_js_case(const char *entry) {
  qaplet_runtime *runtime = NULL;
  qaplet_m3_config options = config();
  options.base.limits.execution_timeout_ms = 250;
  CHECK(qaplet_create_m3(&options, &runtime, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_DEADLINE_EXCEEDED);
  CHECK(progress.code == QAPLET_DEADLINE_EXCEEDED && progress.phase == QAPLET_PHASE_DONE);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == QAPLET_DEADLINE_EXCEEDED);
  CHECK(!close_runtime(runtime));
  return 0;
}

static int legacy_case(int native) {
  qaplet_runtime *runtime = NULL;
  qaplet_config base = QAPLET_CONFIG_INIT;
  qaplet_m2_config options = QAPLET_M2_CONFIG_INIT;
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  qaplet_code code;
  if (native) {
    qaplet_keepalive token = QAPLET_KEEPALIVE_INIT;
    CHECK(qaplet_create_m2(&base, &options, &runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_keepalive_create(runtime, &token, NULL) == QAPLET_OK);
  } else {
    CHECK(qaplet_create(&base, &runtime, NULL) == QAPLET_OK);
  }
  const char pending[] = "new Promise(() => {})";
  CHECK(qaplet_eval(runtime, pending, sizeof(pending) - 1, &progress, NULL) == QAPLET_OK);
  CHECK(progress.phase == QAPLET_PHASE_PENDING);
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK && state.limits.execution_timeout_ms == 30000);
  if (native) {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    code = qaplet_run_once(runtime, 40000, &drive, NULL);
    CHECK(drive.reason == QAPLET_DRIVE_ERROR);
  } else {
    CHECK(sleep_ms(31000));
    code = qaplet_pump(runtime, &progress, NULL);
  }
  CHECK(code == QAPLET_DEADLINE_EXCEEDED);
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  CHECK(state.lifecycle == QAPLET_FAILED && state.termination_reason == QAPLET_DEADLINE_EXCEEDED);
  if (native) CHECK(!close_runtime(runtime));
  else CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 2 && (!strcmp(argv[1], "legacy-m1") || !strcmp(argv[1], "legacy-m2"))) {
    int result = legacy_case(!strcmp(argv[1], "legacy-m2"));
    if (!result) puts("legacy absolute deadline: pass");
    return result;
  }
  if (argc != 3) return 2;
  const char *mode = argv[1];
  const char *entry = argv[2];
  int result = 2;
  if (!strcmp(mode, "root")) result = budget_case(entry, ROOT_LEDGER);
  if (!strcmp(mode, "checkpoint")) result = budget_case(entry, CALLBACK_CHECKPOINT);
  if (!strcmp(mode, "callbacks")) result = budget_case(entry, INDEPENDENT_CALLBACKS);
  if (!strcmp(mode, "effective-limits")) result = effective_limits_case(entry);
  if (!strcmp(mode, "long-host-dwell")) result = host_dwell_case(entry);
  if (!strcmp(mode, "dispatch")) result = dispatch_case(entry);
  if (!strcmp(mode, "shared-dispatch")) result = shared_dispatch_case(entry);
  if (!strcmp(mode, "owner-js")) result = owner_js_case(entry);
  if (!strcmp(mode, "held-deadline")) result = held_deadline_case(entry);
  if (!result) puts("active execution: pass");
  return result;
}
