/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <inttypes.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(condition) do { if (!(condition)) { \
  fprintf(stderr, "exception consumer line %d: %s\n", __LINE__, #condition); return 1; \
} } while (0)

static const char setup[] =
  "const {appendFileSync}=require('node:fs');"
  "const log=text=>appendFileSync('trace.log',text+'\\n');"
  "const forbid=()=>appendFileSync('forbidden.log','unexpected');";
static const char watched[] =
  "process.on('uncaughtExceptionMonitor',forbid);"
  "process.on('uncaughtException',forbid);"
  "process.on('unhandledRejection',forbid);"
  "process.on('rejectionHandled',forbid);"
  "process.on('beforeExit',forbid);"
  "process.on('exit',forbid);";

static int missing(const char *path) {
  FILE *file = fopen(path, "rb");
  if (!file) return 1;
  fclose(file);
  return 0;
}

static int verify_diagnostic(qaplet_runtime *runtime, int long_message) {
  char full[1024], short_message[3] = {'?', '?', '?'};
  qaplet_result result = QAPLET_RESULT_INIT;
  qaplet_diagnostic zero = QAPLET_DIAGNOSTIC_INIT, truncated = QAPLET_DIAGNOSTIC_INIT;
  qaplet_diagnostic copied = QAPLET_DIAGNOSTIC_INIT;
  truncated.message = short_message;
  truncated.capacity = sizeof(short_message);
  copied.message = full;
  copied.capacity = sizeof(full);
  CHECK(qaplet_get_result(runtime, &result, &zero) == QAPLET_JS_EXCEPTION);
  CHECK(qaplet_get_result(runtime, &result, &truncated) == QAPLET_JS_EXCEPTION);
  CHECK(qaplet_get_result(runtime, &result, &copied) == QAPLET_JS_EXCEPTION);
  CHECK(zero.code == QAPLET_JS_EXCEPTION && truncated.code == zero.code && copied.code == zero.code);
  CHECK(zero.length == truncated.length && copied.length == zero.length && copied.length == strlen(full));
  CHECK((zero.flags & QAPLET_DIAGNOSTIC_TRUNCATED) && (truncated.flags & QAPLET_DIAGNOSTIC_TRUNCATED));
  if (long_message) {
    CHECK(copied.length == sizeof(full) - 1 && (copied.flags & QAPLET_DIAGNOSTIC_TRUNCATED));
    CHECK(!memcmp(full, "A\xc3\xa9\\0", 5) && !strcmp(short_message, "A"));
  } else {
    CHECK(!strcmp(full, "JS_EXCEPTION") && !(copied.flags & QAPLET_DIAGNOSTIC_TRUNCATED));
  }
  return 0;
}

static int check_trace(const char *expected) {
  FILE *file = fopen("trace.log", "rb");
  CHECK(file);
  char text[256] = {0};
  size_t length = fread(text, 1, sizeof(text) - 1, file);
  CHECK(!fclose(file) && length < sizeof(text) - 1);
  CHECK(!strcmp(text, expected));
  return 0;
}

typedef struct {
  const char *mode, *body;
  int watch;
  qaplet_code code;
  qaplet_application_reason reason;
} scenario;

static const scenario cases[] = {
  {"diagnostic", "process.on('exit',()=>queueMicrotask(forbid));"
   "throw new TypeError('A\\u00e9\\0'+'x'.repeat(2000));",
   0, QAPLET_JS_EXCEPTION, QAPLET_APP_REASON_EXCEPTION},
  {"getter", "const error=new Error();"
   "Object.defineProperty(error,'message',{get:forbid});"
   "Object.setPrototypeOf(error,{toString:forbid});throw error;",
   0, QAPLET_JS_EXCEPTION, QAPLET_APP_REASON_EXCEPTION},
  {"proxy", "throw new Proxy(new Error(),{get:forbid,getPrototypeOf:forbid,getOwnPropertyDescriptor:forbid});",
   0, QAPLET_JS_EXCEPTION, QAPLET_APP_REASON_EXCEPTION},
  {"rejection-shape",
   "const original=new Error();delete original.stack;"
   "Object.defineProperty(original,'stack',{get:forbid});"
   "const proxy=new Proxy(new Error(),{get:forbid,getPrototypeOf:forbid,getOwnPropertyDescriptor:forbid});"
   "process.on('uncaughtException',(error,origin)=>{"
   "if(origin!=='unhandledRejection')log('bad');"
   "else if(error===original)log('original');"
   "else if(error!==proxy&&error.code==='ERR_UNHANDLED_REJECTION')log('wrapped');"
   "else log('bad');});"
   "Promise.reject(original);Promise.reject(proxy);",
   0, QAPLET_OK, QAPLET_APP_REASON_NATURAL},
  {"late", "const error=new TypeError('original');"
   "const promise=Promise.reject(error);"
   "process.on('unhandledRejection',(e,p)=>{"
      "log(e===error&&p===promise?'unhandled:original':'bad');"
      "setImmediate(()=>{log('attach');promise.catch(x=>log(x===error?'catch:original':'bad'));});"
    "});"
    "process.on('rejectionHandled',p=>log(p===promise?'handled:original':'bad'));"
    "process.on('exit',n=>log('exit:'+n));",
   0, QAPLET_OK, QAPLET_APP_REASON_NATURAL},
  {"budget", "Promise.reject(new Error('ordinary'));"
   "process.nextTick(function again(){process.nextTick(again);});",
   1, QAPLET_DISPATCH_LIMIT, QAPLET_APP_REASON_CORE_FAILURE},
  {"allocation", "Promise.reject(new Error('ordinary'));"
   "try { new ArrayBuffer(24*1024*1024); } catch(error) {}",
   1, QAPLET_MEMORY_LIMIT, QAPLET_APP_REASON_CORE_FAILURE},
  {"stop", "Promise.reject(new Error('ordinary'));",
   1, QAPLET_EXECUTION_STOPPED, QAPLET_APP_REASON_STOP},
  {"close", "Promise.reject(new Error('ordinary'));",
   1, QAPLET_OK, QAPLET_APP_REASON_CLOSED}
};

static int run(const scenario *test) {
  const char *entry = "entry.cjs";
  FILE *file = fopen(entry, "wb");
  CHECK(file && fputs(setup, file) >= 0);
  CHECK(!test->watch || fputs(watched, file) >= 0);
  CHECK(fputs(test->body, file) >= 0 && !fclose(file));
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.limits.pump_jobs = 1;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  if (!strcmp(test->mode, "budget")) config.base.limits.execution_dispatches = 2;
  if (!strcmp(test->mode, "allocation")) config.base.limits.engine_heap_bytes = 20 * 1024 * 1024;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (test->reason == QAPLET_APP_REASON_CLOSED || test->reason == QAPLET_APP_REASON_STOP) {
    CHECK(code == QAPLET_OK && progress.phase == QAPLET_PHASE_PENDING);
    if (test->reason == QAPLET_APP_REASON_CLOSED) code = qaplet_close(runtime, NULL);
    else {
      CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
      code = qaplet_pump(runtime, &progress, NULL);
    }
  } else if (!code) code = qaplet_run(runtime, &drive, NULL);
  CHECK(code == test->code && missing("forbidden.log"));
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK);
  CHECK(app.application == QAPLET_APP_FINISHED && app.application_reason == test->reason);
  qaplet_code first_cause = QAPLET_OK;
  if (test->reason == QAPLET_APP_REASON_EXCEPTION) {
    CHECK(core.lifecycle == QAPLET_OPEN && app.exit_code == 1);
    CHECK(!verify_diagnostic(runtime, !strcmp(test->mode, "diagnostic")));
    CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_BAD_STATE);
  } else if (test->reason == QAPLET_APP_REASON_NATURAL) {
    const char *trace = !strcmp(test->mode, "late") ?
      "unhandled:original\nattach\ncatch:original\nhandled:original\nexit:0\n" : "original\nwrapped\n";
    CHECK(core.lifecycle == QAPLET_OPEN && app.exit_code == 0 && !check_trace(trace));
  } else if (test->reason == QAPLET_APP_REASON_CORE_FAILURE || test->reason == QAPLET_APP_REASON_STOP) {
    CHECK(core.lifecycle == (test->reason == QAPLET_APP_REASON_STOP ? QAPLET_STOPPED : QAPLET_FAILED));
    first_cause = test->code;
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  }
  CHECK(core.termination_reason == first_cause);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED);
  CHECK(!core.engine_current_bytes && core.termination_reason == first_cause);
  CHECK(qaplet_quiesce(runtime, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK && missing("forbidden.log"));
  return 0;
}

typedef struct {
  pthread_mutex_t mutex;
  pthread_cond_t condition;
  int entered, released, exited, cancelled;
} worker_gate;

static int wait_for_gate(worker_gate *gate, const int *flag) {
  struct timespec until;
  if (timespec_get(&until, TIME_UTC) != TIME_UTC) return 0;
  until.tv_sec += 10;
  while (!*flag) {
    if (pthread_cond_timedwait(&gate->condition, &gate->mutex, &until)) return *flag;
  }
  return 1;
}

static qaplet_code held_worker(qaplet_work_context *context, const void *input, size_t length,
                               qaplet_work_output *output, void *opaque) {
  worker_gate *gate = opaque;
  pthread_mutex_lock(&gate->mutex);
  gate->entered = 1;
  pthread_cond_broadcast(&gate->condition);
  int released = wait_for_gate(gate, &gate->released);
  gate->cancelled = qaplet_work_cancelled(context);
  gate->exited = 1;
  pthread_mutex_unlock(&gate->mutex);
  if (!released || length != 1 || *(const unsigned char *)input != 17 || output->capacity < 1)
    return QAPLET_HOST_ERROR;
  *(unsigned char *)output->data = 42;
  output->length = 1;
  return QAPLET_OK;
}

static qaplet_code record_delivery(qaplet_runtime *runtime, uint64_t call, size_t argc,
                                    const qaplet_value *argv, void *opaque) {
  (void)runtime;
  (void)call;
  (void)opaque;
  int first = argc == 1 && argv[0].type == QAPLET_VALUE_STRING && argv[0].length == 5 &&
              !memcmp(argv[0].data, "first", 5);
  FILE *file = fopen(first ? "trace.log" : "forbidden.log", "ab");
  if (!file) return QAPLET_HOST_ERROR;
  int written = fputs(first ? "first\n" : "unexpected\n", file);
  return fclose(file) || written < 0 ? QAPLET_HOST_ERROR : QAPLET_OK;
}

static int held_close(void) {
  static const char entry[] = "entry.mjs";
  static const char script[] =
    "import {mark} from 'host:exceptions';"
    "import {submit} from 'qaplet:work';"
    "const forbid=()=>mark('unexpected');"
    "process.on('unhandledRejection',reason=>mark(reason));"
    "process.on('rejectionHandled',forbid);process.on('beforeExit',forbid);process.on('exit',forbid);"
    "submit('held',new Uint8Array([17])).promise.then(forbid,forbid);"
    "Promise.reject('first');Promise.reject('second');";
  FILE *file = fopen(entry, "wb");
  CHECK(file && fputs(script, file) >= 0 && !fclose(file));
  worker_gate gate = {PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, 0, 0, 0, 0};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.limits.pump_jobs = 1;
  config.native.limits.operations = 1;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_host_export mark = QAPLET_HOST_EXPORT_INIT;
  mark.name = "mark";
  mark.name_length = 4;
  mark.kind = QAPLET_HOST_FUNCTION;
  mark.function = record_delivery;
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:exceptions";
  host.name_length = sizeof("host:exceptions") - 1;
  host.exports = &mark;
  host.export_count = 1;
  CHECK(qaplet_register_host_module(runtime, &host, NULL) == QAPLET_OK);
  qaplet_work_handler handler = QAPLET_WORK_HANDLER_INIT;
  handler.name = "held";
  handler.name_length = 4;
  handler.input_bytes = handler.output_bytes = 1;
  handler.function = held_worker;
  handler.userdata = &gate;
  CHECK(qaplet_register_work_handler(runtime, &handler, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, sizeof(entry) - 1, &progress, NULL) == QAPLET_OK);
  for (int i = 0; i < 32 && missing("trace.log"); ++i) {
    char buffer[256];
    qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
    diagnostic.message = buffer;
    diagnostic.capacity = sizeof(buffer);
    qaplet_code code = qaplet_pump(runtime, &progress, &diagnostic);
    if (code) fprintf(stderr, "held worker fixture pump: %s\n", buffer);
    CHECK(code == QAPLET_OK);
  }
  CHECK(progress.phase == QAPLET_PHASE_PENDING && !check_trace("first\n") && missing("forbidden.log"));
  pthread_mutex_lock(&gate.mutex);
  int entered = wait_for_gate(&gate, &gate.entered);
  pthread_mutex_unlock(&gate.mutex);
  CHECK(entered);

  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(app.application == QAPLET_APP_FINISHED && app.application_reason == QAPLET_APP_REASON_CLOSED);
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(native.lifecycle == QAPLET_CLOSED && native.native_state == QAPLET_NATIVE_CLEANING);
  CHECK(!native.engine_current_bytes && !native.termination_reason);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(work.running == 1 && work.operations == 1 && work.data_bytes > 0 && work.worker_threads == 1);
  qaplet_work_snapshot held = work;
  CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason != QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY && missing("forbidden.log"));

  pthread_mutex_lock(&gate.mutex);
  int still_running = !gate.exited;
  gate.released = 1;
  pthread_cond_broadcast(&gate.condition);
  pthread_mutex_unlock(&gate.mutex);
  CHECK(still_running);
  CHECK(qaplet_quiesce(runtime, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(native.lifecycle == QAPLET_CLOSED && native.native_state == QAPLET_NATIVE_QUIESCENT);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
  CHECK(!work.operations && !work.data_bytes && !work.worker_threads && gate.exited && gate.cancelled);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(!check_trace("first\n") && missing("forbidden.log"));
  file = fopen("held-observation.json", "wb");
  CHECK(file && fprintf(file,
    "{\"at_close\":{\"operations\":%" PRIu64 ",\"data_bytes\":%" PRIu64 ",\"worker_threads\":%" PRIu64
    "},\"after_quiesce\":{\"operations\":%" PRIu64 ",\"data_bytes\":%" PRIu64 ",\"worker_threads\":%" PRIu64
    "},\"worker_cancelled\":true,\"runtime_destroyed\":true}\n",
    held.operations, held.data_bytes, held.worker_threads, work.operations, work.data_bytes,
    work.worker_threads) > 0 && !fclose(file));
  pthread_cond_destroy(&gate.condition);
  pthread_mutex_destroy(&gate.mutex);
  puts("exception public C held-close: pass");
  return 0;
}

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  if (!strcmp(argv[1], "held-close")) return held_close();
  for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
    if (strcmp(argv[1], cases[i].mode)) continue;
    if (run(&cases[i])) return 1;
    printf("exception public C %s: pass\n", cases[i].mode);
    return 0;
  }
  return 2;
}
