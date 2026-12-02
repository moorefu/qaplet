/* SPDX-License-Identifier: MIT */
/* Package-external test using the public SDK, a native worker and a real child. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"
#include "libc/nt/synchronization.h"

#define CHECK(test) do { \
  if (!(test)) { fprintf(stderr, "mixed Node SDK line %d: %s\n", __LINE__, #test); return 1; } \
} while (0)

enum { event_slots = 256, payload_bytes = 1024 };
enum { held_output_bytes = 4096 };

typedef struct {
  qaplet_runtime *runtime;
  pthread_t owner;
  FILE *evidence;
  char marks[16][16];
  unsigned count;
  unsigned io_callbacks_before_terminal, io_callbacks_after_terminal;
  int child_pid;
  int64_t child_handle;
  pthread_mutex_t mutex;
  pthread_cond_t condition;
  bool abrupt, terminal_boundary, wait_for_claim, claimed, producer_finished;
  bool work_entered, release_work, work_returned, held_data_valid;
  qaplet_code stop_code;
} trace;

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t argc,
                        const qaplet_value *argv, void *userdata) {
  (void)call;
  trace *t = userdata;
  if (runtime != t->runtime || !pthread_equal(t->owner, pthread_self()) || argc != 1)
    return QAPLET_HOST_ERROR;
  if (argv[0].type == QAPLET_VALUE_DOUBLE) {
    if (t->child_pid || argv[0].number <= 1 || argv[0].number > INT_MAX) return QAPLET_HOST_ERROR;
    t->child_pid = (int)argv[0].number;
    if (IsWindows()) {
      t->child_handle = OpenProcess(0x100000, false, t->child_pid);
      if (!t->child_handle) return QAPLET_HOST_ERROR;
    }
    return QAPLET_OK;
  }
  if (argv[0].type != QAPLET_VALUE_STRING || argv[0].length >= sizeof(t->marks[0]) ||
      t->count == sizeof(t->marks) / sizeof(t->marks[0])) return QAPLET_HOST_ERROR;
  char next[sizeof(t->marks[0])] = {0};
  memcpy(next, argv[0].data, argv[0].length);
  if (t->abrupt && (!strcmp(next, "file") || !strcmp(next, "stdio"))) {
    if (t->terminal_boundary) ++t->io_callbacks_after_terminal;
    else ++t->io_callbacks_before_terminal;
    fprintf(t->evidence, "owner %s callback before terminal boundary=%d\n", next, !t->terminal_boundary);
    return QAPLET_OK;
  }
  if (!strcmp(next, "stdio")) {
    struct stat output;
    if (fstat(STDOUT_FILENO, &output) || !S_ISREG(output.st_mode) || output.st_size != sizeof("stdio\n") - 1)
      return QAPLET_HOST_ERROR;
    fprintf(t->evidence, "owner stdout already written bytes=%lld\n", (long long)output.st_size);
  }
  memcpy(t->marks[t->count++], next, sizeof(next));
  if (!strcmp(next, "claimed")) {
    t->terminal_boundary = true;
    if (t->wait_for_claim) {
      pthread_mutex_lock(&t->mutex);
      t->claimed = true;
      pthread_cond_broadcast(&t->condition);
      while (!t->producer_finished) pthread_cond_wait(&t->condition, &t->mutex);
      pthread_mutex_unlock(&t->mutex);
    }
  }
  return QAPLET_OK;
}

static qaplet_code echo(qaplet_work_context *context, const void *input, size_t size,
                        qaplet_work_output *output, void *userdata) {
  (void)context;
  (void)userdata;
  if (size != 1 || output->capacity != 1) return QAPLET_HOST_ERROR;
  memcpy(output->data, input, size);
  output->length = size;
  return QAPLET_OK;
}

static qaplet_code held(qaplet_work_context *context, const void *input, size_t size,
                        qaplet_work_output *output, void *userdata) {
  trace *t = userdata;
  pthread_mutex_lock(&t->mutex);
  t->work_entered = true;
  pthread_cond_broadcast(&t->condition);
  while (!t->release_work) pthread_cond_wait(&t->condition, &t->mutex);
  t->held_data_valid = qaplet_work_cancelled(context) && size == 1 &&
                       *(const unsigned char *)input == 17 && output->capacity == held_output_bytes;
  if (t->held_data_valid) {
    memset(output->data, 42, output->capacity);
    output->length = output->capacity;
  }
  t->work_returned = true;
  pthread_mutex_unlock(&t->mutex);
  return QAPLET_OK;
}

static int register_bindings(qaplet_runtime *runtime, trace *t) {
  qaplet_host_export export = QAPLET_HOST_EXPORT_INIT;
  export.name = "mark";
  export.name_length = 4;
  export.kind = QAPLET_HOST_FUNCTION;
  export.function = mark;
  export.userdata = t;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:mixed";
  module.name_length = 10;
  module.exports = &export;
  module.export_count = 1;
  CHECK(!qaplet_register_host_module(runtime, &module, NULL));

  qaplet_work_handler work = QAPLET_WORK_HANDLER_INIT;
  work.name = "echo";
  work.name_length = 4;
  work.function = echo;
  work.input_bytes = 1;
  work.output_bytes = 1;
  CHECK(!qaplet_register_work_handler(runtime, &work, NULL));
  work.name = "held";
  work.function = held;
  work.userdata = t;
  work.output_bytes = held_output_bytes;
  CHECK(!qaplet_register_work_handler(runtime, &work, NULL));
  return 0;
}

static double milliseconds(void) {
  struct timespec now;
  clock_gettime(CLOCK_MONOTONIC, &now);
  return now.tv_sec * 1000.0 + now.tv_nsec / 1000000.0;
}

static qaplet_string string(const char *data) {
  return (qaplet_string){data, strlen(data)};
}

static int fill(qaplet_runtime *runtime) {
  unsigned char data[payload_bytes + 1] = {0};
  CHECK(qaplet_post_event(runtime, 0, 0, data, sizeof(data), NULL) == QAPLET_PAYLOAD_TOO_LARGE);
  for (unsigned slot = 0; slot < event_slots; ++slot) {
    for (unsigned i = 0; i < payload_bytes; ++i) data[i] = (unsigned char)(slot + i);
    CHECK(!qaplet_post_event(runtime, slot, 1000 + slot, data, payload_bytes, NULL));
  }
  memset(data, 0, sizeof(data));
  CHECK(qaplet_post_event(runtime, 256, 0, data, payload_bytes, NULL) == QAPLET_QUEUE_FULL);
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  CHECK(!qaplet_get_snapshot(runtime, &snapshot, NULL));
  CHECK(snapshot.queue_depth == 256 && snapshot.events_accepted == 256 && !snapshot.events_consumed);
  return 0;
}

static int published(qaplet_runtime *runtime, qaplet_work_task *task) {
  unsigned char input = 17;
  CHECK(!qaplet_work_submit(runtime, "echo", 4, &input, 1, task, NULL));
  input = 0;
  qaplet_work_status work = QAPLET_WORK_STATUS_INIT;
  double deadline = milliseconds() + 5000;
  do {
    CHECK(!qaplet_get_work_status(runtime, task, &work, NULL));
    if (work.state == QAPLET_WORK_SUCCEEDED && !work.physical_pending) break;
    sched_yield();
  } while (milliseconds() < deadline);
  CHECK(work.state == QAPLET_WORK_SUCCEEDED && work.pending_handoff && !work.physical_pending);
  return 0;
}

static int quiescent(trace *t) {
  qaplet_runtime *runtime = t->runtime;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_quiesce(runtime, 2000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.lifecycle == QAPLET_CLOSED &&
        app.native_state == QAPLET_NATIVE_QUIESCENT && !app.cleanup_reason && !app.native_handles);
  CHECK(!qaplet_get_snapshot(runtime, &state, NULL) && !state.engine_current_bytes);
  CHECK(!qaplet_get_resource_snapshot(runtime, &resources, NULL) && !resources.operations &&
        !resources.operation_data_bytes && !resources.io_endpoints && !resources.helper_threads &&
        !resources.helper_stack_bytes);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(!qaplet_get_work_snapshot(runtime, &work, NULL) && !work.worker_threads && !work.worker_stack_bytes);
  CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_BAD_STATE);
  fprintf(t->evidence, "quiescent reason=%u lifecycle=%u native=%u primary=%u cleanup=%u handles=%llu"
          " engine_bytes=%llu operations=%llu operation_bytes=%llu io_endpoints=%llu helper_threads=%llu"
          " helper_stack_bytes=%llu worker_threads=%llu worker_stack_bytes=%llu\n",
          (unsigned)drive.reason, (unsigned)app.lifecycle, (unsigned)app.native_state,
          (unsigned)app.termination_reason, (unsigned)app.cleanup_reason, (unsigned long long)app.native_handles,
          (unsigned long long)state.engine_current_bytes, (unsigned long long)resources.operations,
          (unsigned long long)resources.operation_data_bytes, (unsigned long long)resources.io_endpoints,
          (unsigned long long)resources.helper_threads, (unsigned long long)resources.helper_stack_bytes,
          (unsigned long long)work.worker_threads, (unsigned long long)work.worker_stack_bytes);
  return 0;
}

static int destroy(trace *t) {
  qaplet_code code = qaplet_destroy(t->runtime, NULL);
  fprintf(t->evidence, "destroy code=%u\n", (unsigned)code);
  CHECK(!code);
  return 0;
}

static void record_application(trace *t, const qaplet_m3_snapshot *app) {
  fprintf(t->evidence, "application state=%u reason=%u code=%d lifecycle=%u primary=%u cleanup=%u\n",
          (unsigned)app->application, (unsigned)app->application_reason, app->exit_code, (unsigned)app->lifecycle,
          (unsigned)app->termination_reason, (unsigned)app->cleanup_reason);
}

static qaplet_code drive_application(qaplet_runtime *runtime) {
  char message[512] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run(runtime, &drive, &diagnostic);
  if (code && code != QAPLET_EXECUTION_STOPPED && code != QAPLET_DEADLINE_EXCEEDED)
    fprintf(stderr, "drive code %d: %s\n", code, message);
  return code;
}

static void print_trace(const trace *t) {
  for (unsigned i = 0; i < t->count; ++i) fprintf(t->evidence, "owner %s\n", t->marks[i]);
}

static int saturation(trace *t) {
  qaplet_runtime *runtime = t->runtime;
  qaplet_work_task work = QAPLET_WORK_TASK_INIT;
  CHECK(!published(runtime, &work));
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(!qaplet_get_resource_snapshot(runtime, &resources, NULL));
  CHECK(resources.operations >= 1 && resources.operation_data_bytes >= 2);
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(!qaplet_get_snapshot(runtime, &state, NULL) && state.queue_depth == 256);
  CHECK(qaplet_work_cancel(runtime, &work, NULL) == QAPLET_ALREADY_COMPLETED);
  CHECK(!qaplet_post_signal(runtime, QAPLET_SIGNAL_SIGTERM, NULL));
  qaplet_code completed = drive_application(runtime);
  print_trace(t);
  CHECK(!completed);

  CHECK(t->count == 9 && !strcmp(t->marks[7], "beforeExit") && !strcmp(t->marks[8], "exit"));
  const char *expected[] = {"child", "file", "stdio", "timer", "signal", "fifo"};
  for (unsigned i = 0; i < sizeof(expected) / sizeof(expected[0]); ++i) {
    unsigned seen = 0;
    for (unsigned j = 1; j < 7; ++j) seen += !strcmp(t->marks[j], expected[i]);
    CHECK(seen == 1);
  }
  CHECK(!qaplet_get_snapshot(runtime, &state, NULL));
  CHECK(state.events_consumed == 256 && !state.queue_depth && !state.events_dropped);
  CHECK(state.limits.engine_heap_bytes == 64 * 1024 * 1024 && state.limits.native_storage_bytes == 16 * 1024 * 1024);

  unsigned char output = 0;
  qaplet_work_result result = QAPLET_WORK_RESULT_INIT;
  result.buffer = &output;
  result.capacity = 1;
  qaplet_work_status work_status = QAPLET_WORK_STATUS_INIT;
  CHECK(!qaplet_get_work_status(runtime, &work, &work_status, NULL) && !work_status.pending_handoff);
  CHECK(!qaplet_work_copy_result(runtime, &work, &result, NULL) && result.state == QAPLET_WORK_SUCCEEDED && output == 17);
  CHECK(!qaplet_work_release(runtime, &work, NULL));
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.application == QAPLET_APP_FINISHED &&
        app.application_reason == QAPLET_APP_REASON_NATURAL && !app.exit_code &&
        app.lifecycle == QAPLET_OPEN && !app.termination_reason && !app.cleanup_reason);
  CHECK(app.native_limits.operations == 128 && app.native_limits.operation_data_bytes == 8 * 1024 * 1024);
  record_application(t, &app);
  fprintf(t->evidence, "saturation events=%llu dropped=%llu queue=%llu engine_limit=%llu storage_limit=%llu"
          " operation_limit=%llu data_limit=%llu\n",
          (unsigned long long)state.events_consumed, (unsigned long long)state.events_dropped,
          (unsigned long long)state.queue_depth, (unsigned long long)state.limits.engine_heap_bytes,
          (unsigned long long)state.limits.native_storage_bytes, (unsigned long long)app.native_limits.operations,
          (unsigned long long)app.native_limits.operation_data_bytes);
  CHECK(!qaplet_close(runtime, NULL) && !qaplet_close(runtime, NULL));
  CHECK(!quiescent(t) && !destroy(t));
  fputs("mixed Node SDK saturation: pass\n", t->evidence);
  return 0;
}

static int refused_write(qaplet_runtime *runtime, const qaplet_io_endpoint *stdout_endpoint) {
  qaplet_io_operation refused = QAPLET_IO_OPERATION_INIT;
  CHECK(qaplet_io_write(runtime, stdout_endpoint, "NO", 2, &refused, NULL) == QAPLET_RESOURCE_LIMIT);
  CHECK(!refused.runtime_id && !refused.slot && !refused.generation);
  qaplet_io_snapshot shared = QAPLET_IO_SNAPSHOT_INIT;
  CHECK(!qaplet_get_io_snapshot(runtime, &shared, NULL) && !shared.accepted &&
        shared.shared_operations == 1 && shared.shared_data_bytes == 2);
  return 0;
}

static int shared_limit(trace *t, const char *mode) {
  qaplet_runtime *runtime = t->runtime;
  qaplet_io_endpoint stdout_endpoint = QAPLET_IO_ENDPOINT_INIT;
  qaplet_stdio_info info = QAPLET_STDIO_INFO_INIT;
  CHECK(!qaplet_stdio_get(runtime, 1, &stdout_endpoint, &info, NULL) && info.attached && info.kind == QAPLET_STDIO_FILE);
  qaplet_work_task work = QAPLET_WORK_TASK_INIT;
  CHECK(!published(runtime, &work));
  CHECK(!refused_write(runtime, &stdout_endpoint));
  CHECK(!drive_application(runtime));
  qaplet_work_status status = QAPLET_WORK_STATUS_INIT;
  CHECK(!qaplet_get_work_status(runtime, &work, &status, NULL) && !status.pending_handoff && !status.physical_pending);
  CHECK(!refused_write(runtime, &stdout_endpoint));
  CHECK(!qaplet_work_release(runtime, &work, NULL));
  qaplet_io_operation accepted = QAPLET_IO_OPERATION_INIT;
  CHECK(!qaplet_io_write(runtime, &stdout_endpoint, "OK", 2, &accepted, NULL));
  CHECK(!drive_application(runtime));
  qaplet_io_result result = QAPLET_IO_RESULT_INIT;
  CHECK(!qaplet_io_copy_result(runtime, &accepted, &result, NULL) && !result.code && result.length == 2);
  CHECK(!qaplet_io_release(runtime, &accepted, NULL));
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.lifecycle == QAPLET_OPEN &&
        !app.termination_reason && !app.cleanup_reason);
  fprintf(t->evidence, "shared limits operations=%llu bytes=%llu; I/O refused before accept and during retained result, accepted after release\n",
          (unsigned long long)app.native_limits.operations, (unsigned long long)app.native_limits.operation_data_bytes);
  CHECK(!qaplet_close(runtime, NULL) && !quiescent(t) && !destroy(t));
  fprintf(t->evidence, "mixed Node SDK %s: pass\n", mode);
  return 0;
}

static void *request_stop(void *userdata) {
  trace *t = userdata;
  pthread_mutex_lock(&t->mutex);
  while (t->wait_for_claim && !t->claimed) pthread_cond_wait(&t->condition, &t->mutex);
  t->stop_code = qaplet_request_stop(t->runtime, NULL);
  t->producer_finished = true;
  pthread_cond_broadcast(&t->condition);
  pthread_mutex_unlock(&t->mutex);
  return NULL;
}

static int verify_child(const trace *t, bool exited) {
  if (IsWindows()) {
    CHECK(t->child_handle && WaitForSingleObject(t->child_handle, exited ? 2000 : 0) == (exited ? 0 : 258));
  } else if (exited) {
    double deadline = milliseconds() + 2000;
    while (!kill(t->child_pid, 0) && milliseconds() < deadline) usleep(1000);
    CHECK(kill(t->child_pid, 0) == -1 && errno == ESRCH);
    int status;
    CHECK(waitpid(t->child_pid, &status, WNOHANG) == -1 && errno == ECHILD);
  } else {
    CHECK(!kill(t->child_pid, 0));
  }
  return 0;
}

static int pending_quiescence(trace *t) {
  qaplet_runtime *runtime = t->runtime;
  unsigned waits[] = {0, 10, 10};
  for (unsigned i = 0; i < sizeof(waits) / sizeof(waits[0]); ++i) {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    double start = milliseconds();
    CHECK(!qaplet_quiesce(runtime, waits[i], &drive, NULL) && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    qaplet_code busy = qaplet_destroy(runtime, NULL);
    CHECK(busy == QAPLET_BUSY);
    qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
    qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
    qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
    CHECK(!qaplet_get_resource_snapshot(runtime, &resources, NULL));
    CHECK(!qaplet_get_work_snapshot(runtime, &work, NULL));
    CHECK(!qaplet_get_snapshot(runtime, &snapshot, NULL));
    CHECK(snapshot.lifecycle == QAPLET_CLOSED && !snapshot.engine_current_bytes && !snapshot.queue_depth);
    CHECK(resources.operations >= 1 && resources.operation_data_bytes >= held_output_bytes + 1 &&
          work.worker_threads >= 1 && work.worker_stack_bytes >= 1024 * 1024);
    fprintf(t->evidence, "held wait_ms=%u elapsed_ms=%.3f reason=%u destroy=%u lifecycle=%u"
           " engine_bytes=%llu queue=%llu operations=%llu operation_bytes=%llu worker_threads=%llu worker_stack_bytes=%llu\n",
           waits[i], milliseconds() - start, (unsigned)drive.reason, (unsigned)busy, (unsigned)snapshot.lifecycle,
           (unsigned long long)snapshot.engine_current_bytes, (unsigned long long)snapshot.queue_depth,
           (unsigned long long)resources.operations, (unsigned long long)resources.operation_data_bytes,
           (unsigned long long)work.worker_threads, (unsigned long long)work.worker_stack_bytes);
  }
  return 0;
}

static int abrupt(trace *t, const char *mode) {
  qaplet_runtime *runtime = t->runtime;
  bool early_stop = !strcmp(mode, "stop-before-claim");
  bool late_stop = !strcmp(mode, "stop-after-claim");
  bool strong_exit = !strcmp(mode, "strong-exit");
  bool core_failure = !strcmp(mode, "core-failure");
  bool pending_close = !strcmp(mode, "pending-close");
  CHECK(early_stop || late_stop || strong_exit || core_failure || pending_close);
  pthread_mutex_lock(&t->mutex);
  while (!t->work_entered) pthread_cond_wait(&t->condition, &t->mutex);
  pthread_mutex_unlock(&t->mutex);
  CHECK(t->child_pid > 1 && !verify_child(t, false));
  fprintf(t->evidence, "live managed child pid=%d backend=%s\n", t->child_pid,
          IsWindows() ? "win32" : "posix");

  pthread_t producer;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  if (early_stop || late_stop) {
    if (early_stop) CHECK(!qaplet_post_signal(runtime, QAPLET_SIGNAL_SIGTERM, NULL));
    t->terminal_boundary = early_stop;
    t->wait_for_claim = late_stop;
    CHECK(!pthread_create(&producer, NULL, request_stop, t));
  }
  if (early_stop) {
    CHECK(!pthread_join(producer, NULL) && !t->stop_code);
    CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.lifecycle == QAPLET_STOP_REQUESTED);
    CHECK(!qaplet_get_timer_snapshot(runtime, &timers, NULL) && timers.current && !verify_child(t, false));
    CHECK(qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) == QAPLET_BAD_STATE);
  }
  qaplet_code expected = core_failure ? QAPLET_DEADLINE_EXCEEDED :
                        early_stop || late_stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK;
  if (!pending_close) {
    qaplet_code execution = drive_application(runtime);
    if (late_stop) CHECK(!pthread_join(producer, NULL) && !t->stop_code);
    fprintf(t->evidence, "owner drive code=%u\n", (unsigned)execution);
    CHECK(execution == expected);
    CHECK(!verify_child(t, true));
    fprintf(t->evidence, "managed child retired pid=%d phase=before-close\n", t->child_pid);
    CHECK(!qaplet_get_timer_snapshot(runtime, &timers, NULL) && !timers.current);
    CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.application == QAPLET_APP_FINISHED);
    CHECK(app.lifecycle == (strong_exit ? QAPLET_OPEN : core_failure ? QAPLET_FAILED : QAPLET_STOPPED));
    CHECK(app.application_reason == (strong_exit ? QAPLET_APP_REASON_EXIT :
                                    core_failure ? QAPLET_APP_REASON_CORE_FAILURE : QAPLET_APP_REASON_STOP));
    CHECK(app.termination_reason == expected && !app.cleanup_reason);
    if (strong_exit) CHECK(app.exit_code == 7);
    record_application(t, &app);
    if (core_failure) CHECK(!qaplet_request_stop(runtime, NULL));
  }
  if (pending_close) t->terminal_boundary = true;
  CHECK(!qaplet_close(runtime, NULL) && !qaplet_close(runtime, NULL));
  if (pending_close) {
    CHECK(!verify_child(t, true));
    fprintf(t->evidence, "managed child retired pid=%d phase=after-close\n", t->child_pid);
  }
  if (IsWindows()) CHECK(CloseHandle(t->child_handle));
  CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.lifecycle == QAPLET_CLOSED &&
        app.termination_reason == expected && !app.cleanup_reason && app.native_state == QAPLET_NATIVE_CLEANING);
  record_application(t, &app);
  fprintf(t->evidence, "closed native=%u\n", (unsigned)app.native_state);
  CHECK(qaplet_post_signal(runtime, QAPLET_SIGNAL_SIGTERM, NULL) == QAPLET_BAD_STATE);
  CHECK(!qaplet_request_stop(runtime, NULL));
  CHECK(!pending_quiescence(t));
  print_trace(t);
  CHECK(t->count == (strong_exit ? 3u : late_stop || core_failure ? 2u : 1u));
  if (strong_exit || late_stop || core_failure) CHECK(!strcmp(t->marks[1], "claimed"));
  if (strong_exit) CHECK(!strcmp(t->marks[2], "exit"));
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(!qaplet_get_m2_diagnostic(runtime, &detail, NULL) && detail.primary_reason == expected && !detail.cleanup_reason);
  fprintf(t->evidence, "diagnostic primary=%u cleanup=%u\n", (unsigned)detail.primary_reason, (unsigned)detail.cleanup_reason);
  pthread_mutex_lock(&t->mutex);
  CHECK(t->work_entered && !t->work_returned);
  t->release_work = true;
  pthread_cond_broadcast(&t->condition);
  pthread_mutex_unlock(&t->mutex);
  fputs("released held worker\n", t->evidence);
  CHECK(!quiescent(t) && t->work_returned && t->held_data_valid);
  fprintf(t->evidence, "worker returned=%d data_valid=%d\n", t->work_returned, t->held_data_valid);
  CHECK(t->terminal_boundary && !t->io_callbacks_after_terminal);
  fprintf(t->evidence, "owner I/O callbacks before terminal=%u after terminal=%u\n",
          t->io_callbacks_before_terminal, t->io_callbacks_after_terminal);
  CHECK(!destroy(t));
  fprintf(t->evidence, "mixed Node SDK %s: pass\n", mode);
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 2 && !strcmp(argv[1], "--child-emit")) return puts("child") < 0;
  if (argc == 2 && !strcmp(argv[1], "--child-hold")) {
    for (;;) sleep(10);
  }
  CHECK(argc == 7);
  /* Protect Native Windows paths from CRT argv filename conversion. These
   * strings are passed to Node child_process and fs, which accept drive paths. */
  CHECK(!strncmp(argv[1], "path=", 5) && !strncmp(argv[2], "path=", 5) &&
        !strncmp(argv[5], "path=", 5) && !strncmp(argv[6], "path=", 5));
  const char *fixture = argv[1] + 5, *self = argv[2] + 5, *loader = argv[3], *mode = argv[4];
  bool ordinary = !strcmp(mode, "saturation"), loaded = strcmp(loader, "-");
  bool operation_limit = !strcmp(mode, "shared-operation-limit"), data_limit = !strcmp(mode, "shared-data-limit");
  bool limits_case = operation_limit || data_limit;
  const char *child_mode = ordinary ? "--child-emit" : "--child-hold";
  qaplet_string args[] = {string(mode), string(argv[5] + 5), string(argv[6] + 5),
                        string(loaded ? loader : self), string(loaded ? self : child_mode), string(child_mode)};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argc = loaded ? 6 : 5;
  config.base.argv = args;
  if (!strcmp(mode, "core-failure")) config.base.limits.execution_timeout_ms = 1000;
  if (limits_case) {
    config.native.limits.operations = operation_limit ? 1 : 4;
    config.native.limits.operation_data_bytes = operation_limit ? 64 : 3;
    config.native.limits.io_block_bytes = 2;
  }
  config.stdio[0] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  if (!strcmp(mode, "strong-exit")) execution.total_timeout_ms = 5000;
  static trace t = {.mutex = PTHREAD_MUTEX_INITIALIZER, .condition = PTHREAD_COND_INITIALIZER};
  t.owner = pthread_self();
  t.abrupt = !ordinary && !limits_case;
  struct stat stdout_stat;
  CHECK(!fstat(STDOUT_FILENO, &stdout_stat) && S_ISREG(stdout_stat.st_mode) && !stdout_stat.st_size);
  t.evidence = fopen("owner.log", "wb");
  CHECK(t.evidence);
  CHECK(!setvbuf(t.evidence, NULL, _IONBF, 0));
  CHECK(!qaplet_create_m3_with_execution(&config, NULL, &execution, &t.runtime, NULL, NULL));
  CHECK(!register_bindings(t.runtime, &t));
  if (limits_case) {
    CHECK(!shared_limit(&t, mode));
    CHECK(!fclose(t.evidence));
    return 0;
  }
  CHECK(qaplet_post_event(t.runtime, 0, 0, NULL, 0, NULL) == QAPLET_NO_HANDLER);
  char message[512] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_progress entry = QAPLET_PROGRESS_INIT;
  qaplet_code started = qaplet_run_entry(t.runtime, fixture, strlen(fixture), &entry, &diagnostic);
  if (started) fprintf(stderr, "entry code %d: %s\n", started, message);
  CHECK(!started && t.count == 1 && !strcmp(t.marks[0], "ready"));
  if (!ordinary) {
    CHECK(entry.phase == QAPLET_PHASE_PENDING);
    fprintf(t.evidence, "entry phase=%u\n", (unsigned)entry.phase);
  }
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(t.runtime, 0, &drive, NULL) == QAPLET_BAD_STATE);
  CHECK(!fill(t.runtime));
  CHECK(!(ordinary ? saturation(&t) : abrupt(&t, mode)));
  CHECK(!pthread_cond_destroy(&t.condition) && !pthread_mutex_destroy(&t.mutex));
  CHECK(!fclose(t.evidence));
  return 0;
}
