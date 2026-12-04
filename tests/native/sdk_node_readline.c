/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Readline line %d: %s\n", __LINE__, #test); return 1; } } while (0)

enum scenario { FLOW, LIMITS, STOP, CLOSE, FAILED, FILE_CLOSE, TERMINAL_LIMITS };
typedef struct {
  unsigned count, unwanted;
  uint64_t listeners[5];
  int gate_file_read;
} observations;

/* Gate the real file syscall at the OS boundary after the app is loaded. */
static const char file_line[] = "late\n";
static pthread_mutex_t read_mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t read_changed = PTHREAD_COND_INITIALIZER;
static int armed, entered, released, read_line;

static int hold_read(size_t length) {
  if (length != sizeof(file_line) - 1) return 0;
  pthread_mutex_lock(&read_mutex);
  int hold = armed;
  if (hold) {
    armed = 0;
    entered = 1;
    pthread_cond_broadcast(&read_changed);
    while (!released) pthread_cond_wait(&read_changed, &read_mutex);
  }
  pthread_mutex_unlock(&read_mutex);
  return hold;
}

static void record_read(const void *bytes, size_t length) {
  pthread_mutex_lock(&read_mutex);
  read_line = length == sizeof(file_line) - 1 && !memcmp(bytes, file_line, length);
  pthread_mutex_unlock(&read_mutex);
}

ssize_t __real_read(int, void *, size_t);
ssize_t __wrap_read(int fd, void *bytes, size_t length) {
  int held = hold_read(length);
  ssize_t actual = __real_read(fd, bytes, length);
  if (held) record_read(bytes, actual > 0 ? (size_t)actual : 0);
  return actual;
}

struct NtOverlapped;
int32_t __real_ReadFile(int64_t, void *, uint32_t, uint32_t *, struct NtOverlapped *);
int32_t __wrap_ReadFile(int64_t handle, void *bytes, uint32_t length, uint32_t *actual, struct NtOverlapped *overlap) {
  int held = hold_read(length);
  int32_t ok = __real_ReadFile(handle, bytes, length, actual, overlap);
  if (held) record_read(bytes, ok ? *actual : 0);
  return ok;
}

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t argc,
                            const qaplet_value *argv, void *userdata) {
  (void)call;
  observations *seen = userdata;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE || argv[0].number < 0 || argv[0].number > 4) {
    ++seen->unwanted;
    return QAPLET_HOST_ERROR;
  }
  qaplet_node_resource_snapshot js = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_code code = qaplet_get_node_resource_snapshot(r, &js, NULL);
  seen->listeners[(unsigned)argv[0].number] = js.listeners_current;
  ++seen->count;
  if (seen->gate_file_read && argv[0].number == 1) {
    pthread_mutex_lock(&read_mutex);
    armed = 1;
    pthread_mutex_unlock(&read_mutex);
  }
  return code;
}

static qaplet_code register_observer(qaplet_runtime *r, observations *seen) {
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "observe";
  item.name_length = sizeof("observe") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = observe;
  item.userdata = seen;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:readline";
  module.name_length = sizeof("host:readline") - 1;
  module.exports = &item;
  module.export_count = 1;
  return qaplet_register_host_module(r, &module, NULL);
}

static int held_read(qaplet_runtime *r, qaplet_progress *progress) {
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  for (unsigned i = 0; i != 32; ++i) {
    CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK);
    if (native.io_operations && native.operation_data_bytes) return 0;
    CHECK(qaplet_pump(r, progress, NULL) == QAPLET_OK);
  }
  CHECK(native.io_operations && native.operation_data_bytes);
  return 0;
}

static int check_context_closed(qaplet_runtime *r, qaplet_code reason) {
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot js = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == reason && !core.engine_current_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r, &js, NULL) == QAPLET_OK &&
        !js.listeners_current && !js.backing_current_bytes && !js.stream_objects_current);
  return 0;
}

static int finish_closed(qaplet_runtime *r) {
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.io_endpoints &&
        !native.io_operations && !native.helper_threads);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

static int wait_for_file_read(void) {
  struct timespec limit;
  CHECK(!clock_gettime(CLOCK_REALTIME, &limit));
  limit.tv_sec += 5;
  pthread_mutex_lock(&read_mutex);
  while (!entered && !pthread_cond_timedwait(&read_changed, &read_mutex, &limit)) {}
  int ready = entered;
  pthread_mutex_unlock(&read_mutex);
  CHECK(ready);
  return 0;
}

static int release_held_file_read(qaplet_runtime *r) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_quiesce(r, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_BUSY);
  CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK && native.io_operations &&
        native.operation_data_bytes == sizeof(file_line) - 1 && native.helper_threads);
  pthread_mutex_lock(&read_mutex);
  released = 1;
  pthread_cond_broadcast(&read_changed);
  pthread_mutex_unlock(&read_mutex);
  return 0;
}

static int run(enum scenario scenario, const char *fixture) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned fd = 0; fd < 3; ++fd) config.stdio[fd] = QAPLET_NODE_STDIO_IGNORE;
  if (scenario != LIMITS && scenario != TERMINAL_LIMITS) config.stdio[0] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.io_block_bytes = scenario == FILE_CLOSE ? sizeof(file_line) - 1 : 3;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  if (scenario == LIMITS) {
    limits.readline_line_bytes = 4;
    limits.readline_history_items = 2;
    limits.readline_history_bytes = 4;
    limits.listeners_per_object = 4;
  } else if (scenario == TERMINAL_LIMITS) {
    limits.readline_line_bytes = 4;
    limits.readline_paste_bytes = 5;
    limits.readline_history_items = 2;
    limits.readline_history_bytes = 4;
    limits.readline_escape_bytes = 6;
    limits.listeners_per_object = 16;
  }
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  if (scenario == FAILED) execution.total_timeout_ms = 1000;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_execution(&config, &limits, &execution, &r, NULL, NULL) == QAPLET_OK);
  observations seen = {.gate_file_read = scenario == FILE_CLOSE};
  CHECK(register_observer(r, &seen) == QAPLET_OK);
  qaplet_progress p = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  char message[256];
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_run_entry(r, fixture, strlen(fixture), &p, &diagnostic);
  if (code) fprintf(stderr, "%s\n", message);
  CHECK(code == QAPLET_OK);
  qaplet_code reason = QAPLET_OK;
  if (scenario == FLOW || scenario == LIMITS || scenario == TERMINAL_LIMITS) {
    code = qaplet_run(r, &drive, &diagnostic);
    if (code) fprintf(stderr, "%s\n", message);
    CHECK(code == QAPLET_OK);
    qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
          core.lifecycle == QAPLET_OPEN && !core.termination_reason);
    if (scenario == TERMINAL_LIMITS) {
      CHECK(seen.count == 5 && seen.listeners[1] > seen.listeners[0]);
      CHECK(seen.listeners[0] == seen.listeners[2] && seen.listeners[0] == seen.listeners[3] &&
            seen.listeners[0] == seen.listeners[4]);
    } else if (scenario == LIMITS) {
      CHECK(seen.count == 5);
      CHECK(seen.listeners[1] > seen.listeners[2] && seen.listeners[2] > seen.listeners[0]);
      CHECK(seen.listeners[0] == seen.listeners[3] && seen.listeners[0] == seen.listeners[4]);
    } else {
      CHECK(seen.count == 1);
      qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
      CHECK(qaplet_get_io_snapshot(r, &io, NULL) == QAPLET_OK &&
            io.accepted > 1 && io.completed == io.accepted && !io.cancelled && io.transferred_bytes == 13);
    }
  } else {
    CHECK(seen.count == 1 && seen.listeners[1]);
    CHECK(!held_read(r, &p));
    if (scenario == FILE_CLOSE) {
      CHECK(qaplet_run_once(r, 0, &drive, NULL) == QAPLET_OK);
      CHECK(!wait_for_file_read());
    }
    if (scenario == STOP) {
      CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
      reason = QAPLET_EXECUTION_STOPPED;
    } else if (scenario == FAILED) reason = QAPLET_DEADLINE_EXCEEDED;
    if (reason) {
      CHECK(qaplet_run(r, &drive, NULL) == reason);
      qaplet_node_resource_snapshot js = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
      CHECK(qaplet_get_node_resource_snapshot(r, &js, NULL) == QAPLET_OK && !js.listeners_current);
    }
  }
  CHECK(!check_context_closed(r, reason));
  if (scenario == FILE_CLOSE) CHECK(!release_held_file_read(r));
  CHECK(!finish_closed(r) && seen.count == ((scenario == LIMITS || scenario == TERMINAL_LIMITS) ? 5u : 1u) && !seen.unwanted);
  if (scenario == FILE_CLOSE) {
    pthread_mutex_lock(&read_mutex);
    int transferred = read_line;
    pthread_mutex_unlock(&read_mutex);
    CHECK(transferred);
  }
  puts("Readline SDK contract passed");
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 3);
  const char *const names[] = {"flow", "limits", "stop", "close", "failed", "file-close", "terminal-limits"};
  for (unsigned i = 0; i < sizeof(names) / sizeof(*names); ++i)
    if (!strcmp(argv[1], names[i])) return run(i, argv[2]);
  return 1;
}
