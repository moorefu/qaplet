/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(test) do { if (!(test)) { \
  fprintf(stderr, "natural finish C line %d: %s\n", __LINE__, #test); return 1; \
} } while (0)

typedef struct {
  pthread_mutex_t mutex;
  pthread_cond_t ready;
  int entered, release, returned, cancelled;
  char trace[16];
  size_t used;
  int32_t exit_argument;
  uint64_t heap_before_exit;
} observation;

static qaplet_code record(qaplet_runtime *runtime, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *opaque) {
  (void)call;
  observation *seen = opaque;
  if (!argc || argv[0].type != QAPLET_VALUE_STRING || argv[0].length != 1 ||
      seen->used == sizeof(seen->trace) - 1) return QAPLET_HOST_ERROR;
  char event = ((const char *)argv[0].data)[0];
  if (event == 'w' || event == 'm') {
    qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
    if (qaplet_get_work_snapshot(runtime, &work, NULL) || work.pending_handoffs != 1)
      return QAPLET_HOST_ERROR;
  }
  if (event == 'x') {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
    if (argc != 2 || argv[1].type != QAPLET_VALUE_DOUBLE ||
        qaplet_get_snapshot(runtime, &core, NULL) != QAPLET_OK ||
        core.phase != QAPLET_PHASE_RUNNING ||
        qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) != QAPLET_BAD_STATE ||
        qaplet_run(runtime, &drive, NULL) != QAPLET_BUSY ||
        qaplet_close(runtime, NULL) != QAPLET_BUSY) return QAPLET_HOST_ERROR;
    seen->exit_argument = (int32_t)argv[1].number;
    seen->heap_before_exit = core.engine_current_bytes;
  }
  seen->trace[seen->used++] = event;
  return QAPLET_OK;
}

static qaplet_code wait_for_host(qaplet_work_context *context, const void *bytes, size_t length,
                               qaplet_work_output *output, void *opaque) {
  observation *seen = opaque;
  pthread_mutex_lock(&seen->mutex);
  seen->entered = 1;
  pthread_cond_broadcast(&seen->ready);
  while (!seen->release) pthread_cond_wait(&seen->ready, &seen->mutex);
  pthread_mutex_unlock(&seen->mutex);
  if (length != 1 || *(const unsigned char *)bytes != 17 || output->capacity != 1)
    return QAPLET_HOST_ERROR;
  *(unsigned char *)output->data = 42;
  output->length = 1;
  seen->cancelled = qaplet_work_cancelled(context);
  seen->returned = 1;
  return QAPLET_OK;
}

static void release_worker(observation *seen) {
  pthread_mutex_lock(&seen->mutex);
  seen->release = 1;
  pthread_cond_broadcast(&seen->ready);
  pthread_mutex_unlock(&seen->mutex);
}

static int create(qaplet_runtime **runtime, observation *seen, int budget) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.pump_jobs = 1;
  if (budget) config.base.limits.execution_dispatches = 20;
  CHECK(qaplet_create_m3(&config, runtime, NULL) == QAPLET_OK);

  qaplet_host_export entry = QAPLET_HOST_EXPORT_INIT;
  entry.name = "record";
  entry.name_length = 6;
  entry.kind = QAPLET_HOST_FUNCTION;
  entry.function = record;
  entry.userdata = seen;
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:finish";
  host.name_length = 11;
  host.exports = &entry;
  host.export_count = 1;
  CHECK(qaplet_register_host_module(*runtime, &host, NULL) == QAPLET_OK);

  qaplet_work_handler worker = QAPLET_WORK_HANDLER_INIT;
  worker.name = "gate";
  worker.name_length = 4;
  worker.input_bytes = worker.output_bytes = 1;
  worker.function = wait_for_host;
  worker.userdata = seen;
  CHECK(qaplet_register_work_handler(*runtime, &worker, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 2);
  const char *mode = argv[1];
  int revive = !strcmp(mode, "revive"), ref = !strcmp(mode, "ref"), held = !strcmp(mode, "held");
  int budget = !strcmp(mode, "budget"), stop = !strcmp(mode, "stop"), close_pending = !strcmp(mode, "close");
  int unsettled_throw = !strcmp(mode, "unsettled-throw");
  int unsettled = !strcmp(mode, "unsettled") || unsettled_throw || close_pending || stop;
  CHECK(revive || ref || held || budget || unsettled);
  observation seen = {.mutex = PTHREAD_MUTEX_INITIALIZER, .ready = PTHREAD_COND_INITIALIZER};
  qaplet_runtime *runtime = NULL;
  CHECK(!create(&runtime, &seen, budget));
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK &&
        app.application == QAPLET_APP_NOT_STARTED && app.native_state == QAPLET_NATIVE_RUNNING);

  const char *path = "entry.mjs";
  FILE *source = fopen(path, "wb");
  CHECK(source);
  CHECK(fputs("import {record} from 'host:finish';\n"
              "import {onEvent} from 'qaplet:events';\n"
              "import {submit} from 'qaplet:work';\n"
              "onEvent(() => record('v'));\n"
              "function deferred(tag){globalThis.kept=new Uint8Array(3*1024*1024);record(tag)}\n"
              "process.on('exit', code => {record('x',code);process.exitCode=CODE;"
              "process.nextTick(() => deferred('n'));queueMicrotask(() => deferred('q'));"
              "Promise.resolve().then(() => deferred('p'));setImmediate(() => deferred('i'));",
              source) >= 0);
  if (unsettled_throw) CHECK(fputs("throw Error('unsettled final hook');", source) >= 0);
  CHECK(fputs("});\n", source) >= 0);
  CHECK(fprintf(source, "const CODE=%d;\n", unsettled ? 0 : 7) > 0);
  if (revive) {
    CHECK(fputs("let passes=0;process.on('beforeExit',()=>{record('b');"
                "if(++passes===1)setTimeout(()=>record('t'),1)});\n", source) >= 0);
  } else if (budget) {
    CHECK(fputs("process.on('beforeExit',()=>{record('b');"
                "function again(){process.nextTick(again)}again()});\n", source) >= 0);
  } else CHECK(fputs("process.on('beforeExit',()=>record('b'));\n", source) >= 0);
  if (ref || held) {
    CHECK(fputs("const task=submit('gate',new Uint8Array([17]));"
                "task.promise.then(value=>{if(value[0]!==42)throw Error();"
                "record('w');queueMicrotask(()=>record('m'))},()=>record('r'));\n", source) >= 0);
    if (held) CHECK(fputs("task.unref();\n", source) >= 0);
  }
  if (unsettled) CHECK(fputs("await new Promise(()=>{});record('s');\n", source) >= 0);
  CHECK(!fclose(source));

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_OK);
  if (!unsettled) {
    for (int i = 0; i < 100 && progress.phase == QAPLET_PHASE_PENDING; ++i)
      CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK);
    CHECK(progress.phase == QAPLET_PHASE_DONE);
  }
  CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK && !seen.used);
  CHECK(qaplet_run_once(runtime, 5, &drive, NULL) == QAPLET_OK && !seen.used);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK &&
        app.application == QAPLET_APP_RUNNING && app.root_settled == !unsettled);

  if (revive) {
    qaplet_keepalive token;
    CHECK(qaplet_keepalive_create(runtime, &token, NULL) == QAPLET_OK);
    CHECK(qaplet_run_once(runtime, 5, &drive, NULL) == QAPLET_OK &&
          drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && !seen.used);
    CHECK(qaplet_keepalive_release(runtime, &token, NULL) == QAPLET_OK);
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  }
  if (ref || held) {
    pthread_mutex_lock(&seen.mutex);
    while (!seen.entered) pthread_cond_wait(&seen.ready, &seen.mutex);
    pthread_mutex_unlock(&seen.mutex);
  }
  if (ref) {
    release_worker(&seen);
    const struct timespec poll = {0, 1000000};
    qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
    for (int i = 0; i < 2000; ++i) {
      CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
      if (work.completed) break;
      nanosleep(&poll, NULL);
    }
    CHECK(work.completed == 1 && work.pending_handoffs == 1 && !seen.used);
  }
  if (stop) CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_code termination = budget ? QAPLET_DISPATCH_LIMIT : stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK;
  qaplet_code expected = unsettled_throw ? QAPLET_JS_EXCEPTION : termination;
  qaplet_application_reason reason = budget ? QAPLET_APP_REASON_CORE_FAILURE : stop ? QAPLET_APP_REASON_STOP :
    close_pending ? QAPLET_APP_REASON_CLOSED : unsettled ? QAPLET_APP_REASON_UNSETTLED_ENTRY : QAPLET_APP_REASON_NATURAL;
  if (!close_pending) {
    char message[128];
    qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
    diagnostic.message = message;
    diagnostic.capacity = sizeof(message);
    CHECK(qaplet_run(runtime, &drive, &diagnostic) == expected && drive.code == expected);
    if (unsettled_throw) CHECK(diagnostic.code == QAPLET_JS_EXCEPTION &&
                               strstr(message, "unsettled final hook"));
    CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK &&
          app.application == QAPLET_APP_FINISHED && app.application_reason == reason &&
          app.lifecycle == (budget ? QAPLET_FAILED : stop ? QAPLET_STOPPED : QAPLET_OPEN) &&
          app.termination_reason == termination && app.root_settled == !unsettled);
    qaplet_m2_diagnostic native = QAPLET_M2_DIAGNOSTIC_INIT;
    CHECK(qaplet_get_m2_diagnostic(runtime, &native, NULL) == QAPLET_OK &&
          native.primary_reason == termination && native.cleanup_reason == QAPLET_OK);
    if (!termination) {
      qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
      CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK &&
            core.engine_current_bytes < seen.heap_before_exit + 2 * 1024 * 1024);
      CHECK(app.exit_code == (unsettled ? 0 : 7) && seen.exit_argument == (unsettled ? 13 : 0));
      CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_BAD_STATE);
      CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_BAD_STATE);
      CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_BAD_STATE);
      if (unsettled) {
        qaplet_result result = QAPLET_RESULT_INIT;
        CHECK(drive.reason == QAPLET_DRIVE_UNSETTLED_ENTRY && drive.phase == QAPLET_PHASE_PENDING &&
              app.phase == QAPLET_PHASE_PENDING);
        CHECK(qaplet_get_result(runtime, &result, NULL) == QAPLET_BAD_STATE);
      } else CHECK(drive.reason == QAPLET_DRIVE_IDLE && drive.phase == QAPLET_PHASE_DONE);
    }
  }
  CHECK(!strcmp(seen.trace, revive ? "vbtbx" : ref ? "wmbx" : budget ? "b" :
                stop || close_pending ? "" : "bx"));
  if (held) {
    qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
    CHECK(app.native_state == QAPLET_NATIVE_CLEANING &&
          qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK &&
          work.operations == 1 && work.running == 1 && work.data_bytes == 2 &&
          work.cancelled == 1 && !work.pending_handoffs);
  }
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK &&
        app.lifecycle == QAPLET_CLOSED && app.application_reason == reason);
  if (held) {
    CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    CHECK(qaplet_quiesce(runtime, 5, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
    release_worker(&seen);
  }
  CHECK(qaplet_quiesce(runtime, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK && app.native_state == QAPLET_NATIVE_QUIESCENT);
  if (held || ref) CHECK(seen.returned && seen.cancelled == held);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  if (revive) {
    qaplet_runtime *next = NULL;
    CHECK(!create(&next, &seen, 0));
    CHECK(qaplet_run_entry(next, path, strlen(path), &progress, NULL) == QAPLET_OK);
    CHECK(qaplet_close(next, NULL) == QAPLET_OK);
    CHECK(qaplet_quiesce(next, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
    CHECK(qaplet_destroy(next, NULL) == QAPLET_OK && !strcmp(seen.trace, "vbtbx"));
  }
  CHECK(!pthread_cond_destroy(&seen.ready) && !pthread_mutex_destroy(&seen.mutex));
  printf("natural finish %s: pass\n", mode);
  return 0;
}
