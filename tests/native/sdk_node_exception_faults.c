/* SPDX-License-Identifier: MIT */
/* Separate link-controlled test. The product package supplies the public ABI. */
#include "qaplet.h"
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define CHECK(condition) do { if (!(condition)) { \
  fprintf(stderr, "exception fault line %d: %s\n", __LINE__, #condition); return 1; \
} } while (0)

static enum { ENGINE, NATIVE, CONTROL } fault;
static int armed, observed, forbidden, entered;

void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
int __real_clock_gettime(clockid_t, struct timespec *);

void *__wrap_malloc(size_t size) {
  if (armed && fault == ENGINE) { ++observed; return NULL; }
  return __real_malloc(size);
}

void *__wrap_calloc(size_t count, size_t size) {
  if (armed && fault == NATIVE) { ++observed; return NULL; }
  return __real_calloc(count, size);
}

int __wrap_clock_gettime(clockid_t clock, struct timespec *now) {
  if (armed && fault == CONTROL && clock == CLOCK_MONOTONIC) {
    ++observed;
    armed = 0;
    errno = EIO;
    return -1;
  }
  return __real_clock_gettime(clock, now);
}

static qaplet_code arm_fault(qaplet_runtime *runtime, uint64_t call, size_t count,
                             const qaplet_value *arguments, void *data) {
  (void)runtime; (void)call; (void)count; (void)arguments; (void)data;
  ++entered;
  armed = 1;
  return QAPLET_OK;
}

static qaplet_code unexpected(qaplet_runtime *runtime, uint64_t call, size_t count,
                              const qaplet_value *arguments, void *data) {
  (void)runtime; (void)call; (void)count; (void)arguments; (void)data;
  ++forbidden;
  return QAPLET_OK;
}

static int fixture(void) {
  const char *trigger = fault == ENGINE ? "new ArrayBuffer(1024)" :
                        "process.nextTick(forbidden)";
  FILE *file = fopen("entry.mjs", "wb");
  CHECK(file);
  CHECK(fputs("import {arm,forbidden} from 'host:exception-fault';"
              "process.on('unhandledRejection',forbidden);"
              "process.on('rejectionHandled',forbidden);"
              "process.on('uncaughtException',forbidden);"
              "process.on('exit',forbidden);"
              "process.on('beforeExit',forbidden);", file) >= 0);
  if (fault == CONTROL) {
    CHECK(fputs("process.on('uncaughtExceptionMonitor',forbidden);"
                "Promise.reject(new Error('pending'));", file) >= 0);
  } else {
    CHECK(fprintf(file, "process.on('uncaughtExceptionMonitor',()=>{"
                        "arm();try{%s}catch(error){} forbidden();"
                        "});setImmediate(()=>{throw new Error('original');});", trigger) > 0);
  }
  CHECK(!fclose(file));
  return 0;
}

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  if (!strcmp(argv[1], "engine")) fault = ENGINE;
  else if (!strcmp(argv[1], "native")) fault = NATIVE;
  else if (!strcmp(argv[1], "control")) fault = CONTROL;
  else return 2;
  CHECK(!fixture());
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "arm"; exports[0].name_length = 3; exports[0].function = arm_fault;
  exports[1].name = "forbidden"; exports[1].name_length = 9; exports[1].function = unexpected;
  exports[0].kind = exports[1].kind = QAPLET_HOST_FUNCTION;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:exception-fault"; module.name_length = strlen(module.name);
  module.exports = exports; module.export_count = 2;
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, "entry.mjs", 9, &progress, NULL) == QAPLET_OK);
  qaplet_code first = fault == CONTROL ? QAPLET_CONTROL_FAILURE : QAPLET_MEMORY_LIMIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (fault == CONTROL) {
    CHECK(progress.phase == QAPLET_PHASE_PENDING);
    armed = 1;
  }
  qaplet_code code = qaplet_run(runtime, &drive, NULL);
  armed = 0;
  CHECK(code == first && observed && !forbidden && entered == (fault != CONTROL));
  CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_m2_diagnostic native = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_diagnostic(runtime, &native, NULL) == QAPLET_OK);
  CHECK(core.lifecycle == QAPLET_FAILED && core.termination_reason == first);
  CHECK(app.application_reason == QAPLET_APP_REASON_CORE_FAILURE && native.primary_reason == first);
  if (fault == CONTROL) CHECK(native.primary_error_domain == QAPLET_ERROR_DOMAIN_ERRNO && native.primary_error == EIO);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && !core.engine_current_bytes);
  CHECK(core.lifecycle == QAPLET_CLOSED && core.termination_reason == first);
  CHECK(qaplet_quiesce(runtime, 2000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK && !forbidden);
  printf("exception controlled %s: pass\n", argv[1]);
  return 0;
}
