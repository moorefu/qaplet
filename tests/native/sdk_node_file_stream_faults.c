/* SPDX-License-Identifier: MIT */
/* Faults are injected at the OS/allocator boundary of the supplied static SDK. */
#include "qaplet.h"
#include <errno.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "file stream fault C line %d: %s\n", __LINE__, #test); return 1; } } while (0)

enum { NONE, PARTIAL, ALLOCATOR, DESTROY_WRITE };
static int selected;
static _Atomic int armed, seen, writes, released;
static unsigned unexpected;
extern ssize_t __real_pwrite(int, const void *, size_t, off_t);
extern void *__real_calloc(size_t, size_t);

ssize_t __wrap_pwrite(int fd, const void *bytes, size_t length, off_t position) {
  if (armed == DESTROY_WRITE) {
    atomic_fetch_add(&writes, 1);
    ssize_t count = __real_pwrite(fd, bytes, length, position);
    seen = count == 6 ? 1 : -1;
    while (!released) usleep(1000);
    return count;
  }
  if (armed == PARTIAL && atomic_fetch_add(&writes, 1)) {
    armed = NONE;
    seen = 1;
    errno = ENOSPC;
    return -1;
  }
  return __real_pwrite(fd, bytes, length, position);
}

void *__wrap_calloc(size_t count, size_t length) {
  if (armed == ALLOCATOR) {
    seen = 1;
    errno = ENOMEM;
    return NULL;
  }
  return __real_calloc(count, length);
}

static qaplet_code set_fault(qaplet_runtime *runtime, uint64_t call, size_t argc,
                             const qaplet_value *args, void *opaque) {
  (void)runtime;
  (void)call;
  (void)args;
  if (opaque == &released) {
    if (argc || seen != 1) return QAPLET_HOST_ERROR;
    released = 1;
    return QAPLET_OK;
  }
  if (opaque) {
    ++unexpected;
    return QAPLET_HOST_ERROR;
  }
  if (argc) return QAPLET_HOST_ERROR;
  armed = selected;
  return QAPLET_OK;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  selected = !strcmp(argv[1], "partial") ? PARTIAL : !strcmp(argv[1], "failed") ? ALLOCATOR :
             !strcmp(argv[1], "destroy-write") ? DESTROY_WRITE : NONE;
  CHECK(selected);
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (size_t i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.io_block_bytes = selected == DESTROY_WRITE ? 6 : 2;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "arm";
  exports[0].name_length = strlen(exports[0].name);
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = set_fault;
  exports[1].name = "late";
  exports[1].name_length = strlen(exports[1].name);
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].function = set_fault;
  exports[1].userdata = &unexpected;
  exports[2].name = "release";
  exports[2].name_length = strlen(exports[2].name);
  exports[2].kind = QAPLET_HOST_FUNCTION;
  exports[2].function = set_fault;
  exports[2].userdata = &released;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:stream-fault";
  module.name_length = strlen(module.name);
  module.exports = exports;
  module.export_count = sizeof(exports) / sizeof(*exports);
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, argv[2], strlen(argv[2]), &progress, NULL);
  if (selected == DESTROY_WRITE) {
    for (unsigned i = 0; i < 1000 && !seen && code == QAPLET_OK; ++i) {
      code = qaplet_pump(runtime, &progress, NULL);
      usleep(1000);
    }
    CHECK(code == QAPLET_OK && seen == 1 && writes == 1);
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  }
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (code == QAPLET_OK) code = qaplet_run(runtime, &drive, NULL);
  armed = NONE;
  CHECK(seen && !unexpected);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK);
  if (selected != ALLOCATOR) {
    CHECK(code == QAPLET_OK && drive.phase == QAPLET_PHASE_DONE && state.termination_reason == QAPLET_OK);
    if (selected == DESTROY_WRITE) CHECK(released && writes == 1);
  } else {
    CHECK(code == QAPLET_MEMORY_LIMIT && state.termination_reason == QAPLET_MEMORY_LIMIT);
    CHECK(state.lifecycle == QAPLET_FAILED);
  }
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(!unexpected);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  printf("file stream controlled %s: pass\n", argv[1]);
  return 0;
}
