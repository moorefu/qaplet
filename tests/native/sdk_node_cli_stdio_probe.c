/* SPDX-License-Identifier: MIT */
/* OS I/O gates and public SDK observations for a controlled Node CLI build. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include "libc/dce.h"
#include "libc/nt/errors.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"
#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static int hold_write, watch_pipe;
static pthread_mutex_t log_mutex = PTHREAD_MUTEX_INITIALIZER;

__attribute__((constructor)) static void setup(void) {
  const char *mode = getenv("QAPLET_NODE_CLI_STDIO_PROBE");
  hold_write = mode && !strcmp(mode, "budget");
  watch_pipe = mode && !strcmp(mode, "sync-pipe");
}

static void record(const char *operation, const char *fields, ...) {
  int saved_errno = errno;
  uint32_t saved_error = IsWindows() ? GetLastError() : 0;
  pthread_mutex_lock(&log_mutex);
  FILE *log = fopen("native.ndjson", "ab");
  if (log) {
    fprintf(log, "{\"operation\":\"%s\"", operation);
    va_list args;
    va_start(args, fields);
    vfprintf(log, fields, args);
    va_end(args);
    fputs("}\n", log);
    fclose(log);
  }
  pthread_mutex_unlock(&log_mutex);
  errno = saved_errno;
  if (IsWindows()) SetLastError(saved_error);
}

static void wait_for_file(const char *path) {
  while (access(path, F_OK)) nanosleep(&(struct timespec){.tv_nsec = 1000000}, NULL);
}

static void hold_output(const void *bytes, size_t length) {
  static const char marker[] = "QAPLET-STDIO-BUDGET\n";
  if (hold_write && length == sizeof(marker) - 1 && !memcmp(bytes, marker, length)) {
    record("write-held", ",\"bytes\":%zu", length);
    wait_for_file("release-native");
    record("write-released", ",\"buffer_intact\":%d", !memcmp(bytes, marker, length));
  }
}

ssize_t __real_write(int, const void *, size_t);
ssize_t __wrap_write(int fd, const void *bytes, size_t length) {
  hold_output(bytes, length);
  return __real_write(fd, bytes, length);
}

struct NtOverlapped;
bool32 __real_WriteFile(int64_t, const void *, uint32_t, uint32_t *, struct NtOverlapped *);
bool32 __wrap_WriteFile(int64_t handle, const void *bytes, uint32_t length, uint32_t *actual,
                        struct NtOverlapped *overlap) {
  hold_output(bytes, length);
  return __real_WriteFile(handle, bytes, length, actual, overlap);
}

uint32_t GetFileType(int64_t);
bool32 __real_ReadFile(int64_t, void *, uint32_t, uint32_t *, struct NtOverlapped *);
bool32 __wrap_ReadFile(int64_t handle, void *bytes, uint32_t length, uint32_t *actual,
                       struct NtOverlapped *overlap) {
  int observed = watch_pipe && GetFileType(handle) == 3;
  if (observed) record("pipe-read-enter", ",\"overlapped\":%d,\"bytes\":%u", overlap != NULL, length);
  bool32 ok = __real_ReadFile(handle, bytes, length, actual, overlap);
  if (observed) {
    uint32_t error = ok ? 0 : GetLastError();
    record("pipe-read-return", ",\"ok\":%d,\"error\":%u", ok, error);
    if (!ok && error == 995) wait_for_file("release-native"); /* ERROR_OPERATION_ABORTED */
    if (!ok) SetLastError(error);
  }
  return ok;
}

bool32 __real_CancelSynchronousIo(int64_t);
bool32 __wrap_CancelSynchronousIo(int64_t thread) {
  bool32 ok = __real_CancelSynchronousIo(thread);
  if (watch_pipe) record("cancel-sync-io", ",\"ok\":%d,\"error\":%u", ok, ok ? 0 : GetLastError());
  return ok;
}

qaplet_code __real_qaplet_close(qaplet_runtime *, qaplet_diagnostic *);
qaplet_code __wrap_qaplet_close(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_code code = qaplet_get_m3_snapshot(runtime, &app, NULL);
  record("close", ",\"application_explicitly_finished\":%d,\"application_exit\":%d,\"termination_reason\":%u",
         !code && app.application == QAPLET_APP_FINISHED && app.application_reason == QAPLET_APP_REASON_EXIT,
         app.exit_code, app.termination_reason);
  return __real_qaplet_close(runtime, diagnostic);
}

static int64_t monotonic_ms(void) {
  struct timespec now;
  return clock_gettime(CLOCK_MONOTONIC, &now) ? -1 : now.tv_sec * INT64_C(1000) + now.tv_nsec / 1000000;
}

static void native_state(qaplet_runtime *runtime, const char *operation, qaplet_code code,
                         qaplet_drive_reason reason, int64_t elapsed) {
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  int observed = !qaplet_get_resource_snapshot(runtime, &resources, NULL) &&
                 !qaplet_get_io_snapshot(runtime, &io, NULL);
  record(operation, ",\"observed\":%d,\"code\":%u,\"timed_out\":%d,\"quiescent\":%d,\"elapsed_ms\":%" PRId64
         ",\"operations\":%" PRIu64 ",\"bytes\":%" PRIu64 ",\"helpers\":%" PRIu64
         ",\"cancelled\":%" PRIu64 ",\"completed\":%" PRIu64,
         observed, code, reason == QAPLET_DRIVE_WAIT_TIMEOUT, reason == QAPLET_DRIVE_QUIESCENT, elapsed,
         resources.operations, resources.operation_data_bytes, resources.helper_threads, io.cancelled, io.completed);
}

qaplet_code __real_qaplet_quiesce(qaplet_runtime *, uint64_t, qaplet_drive_result *, qaplet_diagnostic *);
qaplet_code __wrap_qaplet_quiesce(qaplet_runtime *runtime, uint64_t wait, qaplet_drive_result *drive,
                                  qaplet_diagnostic *diagnostic) {
  native_state(runtime, "quiesce-enter", QAPLET_OK, QAPLET_DRIVE_IDLE, 0);
  int64_t start = monotonic_ms();
  qaplet_code code = __real_qaplet_quiesce(runtime, wait, drive, diagnostic);
  native_state(runtime, "quiesce-return", code, drive->reason, monotonic_ms() - start);
  return code;
}

qaplet_code __real_qaplet_destroy(qaplet_runtime *, qaplet_diagnostic *);
qaplet_code __wrap_qaplet_destroy(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  record("destroy", "");
  return __real_qaplet_destroy(runtime, diagnostic);
}
