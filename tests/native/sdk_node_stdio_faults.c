/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "stdio held line %d: %s\n", __LINE__, #condition); return 1; } } while (0)

static const char expected[] = "held native output\n";
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static int entered, released, intact;

static void hold(const void *bytes, size_t length) {
  if (length != sizeof(expected) - 1 || memcmp(bytes, expected, length)) return;
  pthread_mutex_lock(&mutex);
  entered = 1;
  pthread_cond_broadcast(&changed);
  while (!released) pthread_cond_wait(&changed, &mutex);
  intact = !memcmp(bytes, expected, length);
  pthread_mutex_unlock(&mutex);
}

ssize_t __real_write(int, const void *, size_t);
ssize_t __wrap_write(int fd, const void *bytes, size_t length) {
  hold(bytes, length);
  return __real_write(fd, bytes, length);
}

struct NtOverlapped;
int32_t __real_WriteFile(int64_t, const void *, uint32_t, uint32_t *, struct NtOverlapped *);
int32_t __wrap_WriteFile(int64_t handle, const void *bytes, uint32_t length, uint32_t *actual, struct NtOverlapped *overlap) {
  hold(bytes, length);
  return __real_WriteFile(handle, bytes, length, actual, overlap);
}

int main(int argc, char **argv) {
  CHECK(argc == 3 && (!strcmp(argv[1], "stop") || !strcmp(argv[1], "close")));
  int stop = !strcmp(argv[1], "stop");
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_entry(runtime, argv[2], strlen(argv[2]), &progress, NULL) == QAPLET_OK &&
        progress.phase == QAPLET_PHASE_PENDING);
  CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_OK);

  struct timespec limit;
  CHECK(!clock_gettime(CLOCK_REALTIME, &limit));
  limit.tv_sec += 5;
  pthread_mutex_lock(&mutex);
  while (!entered && !pthread_cond_timedwait(&changed, &mutex, &limit)) {}
  pthread_mutex_unlock(&mutex);
  CHECK(entered);

  if (stop) {
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  }
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == (stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK) && !core.engine_current_bytes);
  CHECK(qaplet_get_resource_snapshot(runtime, &native, NULL) == QAPLET_OK && native.operations == 1 &&
        native.operation_data_bytes == sizeof(expected) - 1 && native.helper_threads);
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  CHECK(qaplet_get_io_snapshot(runtime, &io, NULL) == QAPLET_OK && io.cancelled == 1 && !io.completed);

  pthread_mutex_lock(&mutex);
  released = 1;
  pthread_cond_broadcast(&changed);
  pthread_mutex_unlock(&mutex);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.helper_threads);
  pthread_mutex_lock(&mutex);
  int copied = intact;
  pthread_mutex_unlock(&mutex);
  CHECK(copied && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}
