/* SPDX-License-Identifier: MIT */
/* Package-only consumer with a real Linux FIFO for the physical retirement barrier. */
#include "qaplet.h"
#include <dirent.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "file stream C line %d: %s\n", __LINE__, #test); return 1; } } while (0)

static pthread_t owner;
static struct stat guard_file;
static _Atomic int watch_guard, guard_closing, release_guard;
extern int __real_close(int);

int __wrap_close(int fd) {
  struct stat file;
  if (watch_guard && fstat(fd, &file) == 0 &&
      file.st_dev == guard_file.st_dev && file.st_ino == guard_file.st_ino) {
    if (pthread_equal(pthread_self(), owner)) guard_closing = -1;
    else {
      guard_closing = 1;
      while (!release_guard) usleep(1000);
    }
  }
  return __real_close(fd);
}

static qaplet_code observe(qaplet_runtime *runtime, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *opaque) {
  (void)runtime;
  (void)call;
  unsigned *phase = opaque;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE)
    return QAPLET_HOST_ERROR;
  if (argv[0].number < 0) {
    *phase = ~0u;
    return QAPLET_HOST_ERROR;
  }
  if (argv[0].number == 0) return release_guard ? QAPLET_OK : QAPLET_HOST_ERROR;
  if (argv[0].number != *phase + 1)
    return QAPLET_HOST_ERROR;
  ++*phase;
  return QAPLET_OK;
}

static qaplet_code register_host(qaplet_runtime *runtime, unsigned *phase, const char *mode) {
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "observe";
  exports[0].name_length = strlen(exports[0].name);
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = observe;
  exports[0].userdata = phase;
  exports[1].name = "mode";
  exports[1].name_length = strlen(exports[1].name);
  exports[1].kind = QAPLET_HOST_CONSTANT;
  exports[1].value.type = QAPLET_VALUE_STRING;
  exports[1].value.data = mode;
  exports[1].value.length = strlen(mode);
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:file-streams";
  module.name_length = strlen(module.name);
  module.exports = exports;
  module.export_count = sizeof(exports) / sizeof(*exports);
  return qaplet_register_host_module(runtime, &module, NULL);
}

static int pipe_reader_blocked(void) {
  /* The pool may report running before read(2) enters the kernel. */
  DIR *tasks = opendir("/proc/self/task");
  if (!tasks) return 0;
  int blocked = 0;
  struct dirent *task;
  while ((task = readdir(tasks))) {
    if (task->d_name[0] == '.') continue;
    char path[96], channel[64];
    int length = snprintf(path, sizeof(path), "/proc/self/task/%s/wchan", task->d_name);
    if (length < 0 || (size_t)length >= sizeof(path)) continue;
    int descriptor = open(path, O_RDONLY);
    if (descriptor < 0) continue;
    ssize_t count = read(descriptor, channel, sizeof(channel) - 1);
    close(descriptor);
    if (count <= 0) continue;
    channel[count] = 0;
    if (strstr(channel, "pipe_read")) {
      blocked = 1;
      break;
    }
  }
  closedir(tasks);
  return blocked;
}

static int held_read(const char *entry, const char *mode) {
  int aborting = !strcmp(mode, "abort");
  int stopping = !strcmp(mode, "stop");
  int failing = !strcmp(mode, "failed-held");
  int peer = open("held.fifo", O_RDWR | O_NONBLOCK);
  struct stat fixture;
  CHECK(peer >= 0 && fstat(peer, &fixture) == 0 && S_ISFIFO(fixture.st_mode));
  int guard = open("guard.txt", O_WRONLY | O_CREAT | O_EXCL, 0600);
  CHECK(guard >= 0 && fstat(guard, &guard_file) == 0 && close(guard) == 0);
  owner = pthread_self();
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (size_t i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.operations = 1;
  if (failing) config.base.limits.execution_dispatches = 128;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  unsigned phase = 0;
  CHECK(register_host(runtime, &phase, mode) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL) == QAPLET_OK);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  int blocked = 0;
  for (unsigned i = 0; i < 1000; ++i) {
    CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK);
    CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK);
    if (phase == 1 && work.running == 1 && (blocked = pipe_reader_blocked())) break;
    usleep(1000);
  }
  CHECK(blocked && progress.phase == QAPLET_PHASE_PENDING);
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 1 && resources.operation_data_bytes >= 8);
  qaplet_m2_snapshot held = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &held, NULL) == QAPLET_OK && held.native_handles >= 2);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (!aborting) {
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
    qaplet_code cause = QAPLET_OK;
    if (stopping) {
      CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
      CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
      CHECK(drive.reason == QAPLET_DRIVE_STOPPED);
      cause = QAPLET_EXECUTION_STOPPED;
    } else if (failing) {
      qaplet_code code = QAPLET_OK;
      for (unsigned i = 0; i < 128 && code == QAPLET_OK; ++i)
        code = qaplet_pump(runtime, &progress, NULL);
      CHECK(code == QAPLET_DISPATCH_LIMIT);
      cause = QAPLET_DISPATCH_LIMIT;
    }
    qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK && state.termination_reason == cause);
    CHECK(state.lifecycle == (stopping ? QAPLET_STOPPED : failing ? QAPLET_FAILED : QAPLET_OPEN));
    CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_get_snapshot(runtime, &state, NULL) == QAPLET_OK && state.termination_reason == cause);
    CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    CHECK(qaplet_get_m2_snapshot(runtime, &held, NULL) == QAPLET_OK && held.native_handles == 1);
    CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
    CHECK(phase == 1);
  } else {
    watch_guard = 1;
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_OK);
    for (unsigned i = 0; i < 100 && phase < 2; ++i)
      CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK);
    CHECK(phase == 2);
    qaplet_m2_snapshot after = QAPLET_M2_SNAPSHOT_INIT;
    CHECK(qaplet_get_m2_snapshot(runtime, &after, NULL) == QAPLET_OK);
    CHECK(guard_closing == 0 && after.native_handles == held.native_handles);
  }
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 1 && resources.operation_data_bytes >= 8 && pipe_reader_blocked());
  CHECK(write(peer, "x", 1) == 1);
  if (aborting) {
    for (unsigned i = 0; i < 1000 && !guard_closing; ++i) {
      CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK);
      usleep(1000);
    }
    CHECK(guard_closing == 1);
    CHECK(qaplet_pump(runtime, &progress, NULL) == QAPLET_OK);
    CHECK(phase == 2 && progress.phase == QAPLET_PHASE_PENDING);
    CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
    CHECK(resources.operations == 1);
    qaplet_m2_snapshot closing = QAPLET_M2_SNAPSHOT_INIT;
    CHECK(qaplet_get_m2_snapshot(runtime, &closing, NULL) == QAPLET_OK && closing.native_handles > 0);
    release_guard = 1;
    CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && phase == 3);
    CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  }
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 0 && resources.operation_data_bytes == 0);
  CHECK(qaplet_get_m2_snapshot(runtime, &held, NULL) == QAPLET_OK && held.native_handles == 0);
  CHECK(phase == (aborting ? 3 : 1));
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(close(peer) == 0 && unlink("held.fifo") == 0 && unlink("guard.txt") == 0);
  return 0;
}

static int limits(const char *entry, const char *mode) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (size_t i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  if (!strcmp(mode, "limits")) config.native.limits.operation_data_bytes = 64;
  config.native.limits.io_block_bytes = 2;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.buffer_bytes = 4096;
  limits.backing_bytes = 8192;
  limits.file_descriptors = 2;
  limits.stream_objects = 2;
  limits.stream_side_bytes = 8;
  limits.stream_queued_bytes = 10;
  if (!strcmp(mode, "read-close-limit")) limits.listeners_per_object = 2;
  if (!strcmp(mode, "handle-close-throws") || !strcmp(mode, "handle-close-promise-hooks"))
    limits.file_descriptors = 1;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  char message[256];
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, &diagnostic);
  if (code != QAPLET_OK) fprintf(stderr, "limits entry returned %d: %s\n", code, message);
  CHECK(code == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  code = qaplet_run(runtime, &drive, &diagnostic);
  if (code != QAPLET_OK) fprintf(stderr, "limits drive returned %d: %s\n", code, message);
  CHECK(code == QAPLET_OK);
  CHECK(drive.phase == QAPLET_PHASE_DONE);
  qaplet_node_resource_snapshot node = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(runtime, &node, NULL) == QAPLET_OK);
  CHECK(node.stream_objects_current == 0 && node.stream_queued_current_bytes == 0);
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK);
  CHECK(resources.operations == 0 && resources.operation_data_bytes == 0);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_node_resource_snapshot(runtime, &node, NULL) == QAPLET_OK && node.backing_current_bytes == 0);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  if (!strcmp(argv[1], "limits") || !strcmp(argv[1], "read-close-limit") ||
      !strcmp(argv[1], "handle-close-throws") || !strcmp(argv[1], "handle-close-promise-hooks")) {
    CHECK(limits(argv[2], argv[1]) == 0);
    printf("file stream %s: pass\n", argv[1]);
    return 0;
  }
  CHECK(!strcmp(argv[1], "stop") || !strcmp(argv[1], "abort") ||
        !strcmp(argv[1], "close-held") || !strcmp(argv[1], "failed-held"));
  CHECK(held_read(argv[2], argv[1]) == 0);
  printf("file stream %s physical retirement: pass\n", argv[1]);
  return 0;
}
