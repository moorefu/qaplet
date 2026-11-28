/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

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

static int check_trace(void) {
  FILE *file = fopen("trace.log", "rb");
  CHECK(file);
  char text[256] = {0};
  size_t length = fread(text, 1, sizeof(text) - 1, file);
  CHECK(!fclose(file) && length < sizeof(text) - 1);
  CHECK(!strcmp(text, "unhandled:original\nattach\ncatch:original\nhandled:original\nexit:0\n"));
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
    CHECK(core.lifecycle == QAPLET_OPEN && app.exit_code == 0 && !check_trace());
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

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
    if (strcmp(argv[1], cases[i].mode)) continue;
    if (run(&cases[i])) return 1;
    printf("exception public C %s: pass\n", cases[i].mode);
    return 0;
  }
  return 2;
}
