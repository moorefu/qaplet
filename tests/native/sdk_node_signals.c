/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <errno.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "signal SDK line %d: %s\n", __LINE__, #x); return 1; } } while (0)

typedef struct {
  qaplet_runtime *runtime;
  pthread_t owner;
  unsigned marks[8], count;
  pthread_mutex_t mutex;
  pthread_cond_t condition;
  int hold_notify, stop_after_claim, notified, release;
  qaplet_code posted, reentered;
} trace;

static volatile sig_atomic_t host_signal;
static void host_handler(int number) { host_signal = number; }

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t argc,
                        const qaplet_value *argv, void *userdata) {
  (void)runtime;
  (void)call;
  trace *t = userdata;
  if (!pthread_equal(pthread_self(), t->owner) || argc != 1 ||
      argv[0].type != QAPLET_VALUE_DOUBLE || t->count == 8) return QAPLET_HOST_ERROR;
  t->marks[t->count++] = (unsigned)argv[0].number;
  if (t->stop_after_claim && argv[0].number == 6) {
    pthread_mutex_lock(&t->mutex);
    t->notified = 1;
    pthread_cond_signal(&t->condition);
    while (!t->release) pthread_cond_wait(&t->condition, &t->mutex);
    pthread_mutex_unlock(&t->mutex);
  }
  return QAPLET_OK;
}

static void notify(void *userdata) {
  trace *t = userdata;
  if (pthread_equal(pthread_self(), t->owner)) return;
  t->reentered = qaplet_post_signal(t->runtime, QAPLET_SIGNAL_SIGINT, NULL);
  pthread_mutex_lock(&t->mutex);
  t->notified = 1;
  pthread_cond_signal(&t->condition);
  while (t->hold_notify && !t->release) pthread_cond_wait(&t->condition, &t->mutex);
  pthread_mutex_unlock(&t->mutex);
}

static int start(trace *t, const char *fixture, const char *mode) {
  t->owner = pthread_self();
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.limits.event_queue_slots = 2;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_string arg = {mode, strlen(mode)};
  config.base.argc = 1;
  config.base.argv = &arg;
  CHECK(!qaplet_create_m3(&config, &t->runtime, NULL));
  if (t->hold_notify) {
    qaplet_host_notify hook = QAPLET_HOST_NOTIFY_INIT;
    hook.function = notify;
    hook.userdata = t;
    CHECK(!qaplet_set_host_notify(t->runtime, &hook, NULL));
  }
  qaplet_host_export export = QAPLET_HOST_EXPORT_INIT;
  export.name = "mark";
  export.name_length = 4;
  export.kind = QAPLET_HOST_FUNCTION;
  export.function = mark;
  export.userdata = t;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:signals";
  module.name_length = 12;
  module.exports = &export;
  module.export_count = 1;
  CHECK(!qaplet_register_host_module(t->runtime, &module, NULL));
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(!qaplet_run_entry(t->runtime, fixture, strlen(fixture), &progress, NULL));
  while (progress.phase == QAPLET_PHASE_PENDING) CHECK(!qaplet_pump(t->runtime, &progress, NULL));
  CHECK(progress.phase == QAPLET_PHASE_DONE);
  return 0;
}

static int fill(qaplet_runtime *runtime) {
  CHECK(!qaplet_post_event(runtime, 1, 0, NULL, 0, NULL));
  CHECK(!qaplet_post_event(runtime, 2, 0, NULL, 0, NULL));
  CHECK(qaplet_post_event(runtime, 9, 0, NULL, 0, NULL) == QAPLET_QUEUE_FULL);
  return 0;
}

static int offers_signals(qaplet_runtime *runtime, int enabled) {
  char bytes[4096] = {0};
  qaplet_result result = QAPLET_RESULT_INIT;
  result.buffer = bytes;
  result.capacity = sizeof(bytes)-1;
  CHECK(!qaplet_get_instance_capabilities(runtime, &result, NULL));
  const char *value = enabled ? "\"signal_injection\":[\"SIGINT\",\"SIGTERM\"]" : "\"signal_injection\":[]";
  CHECK(strstr(bytes, value));
  return 0;
}

static int retire(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(!qaplet_close(runtime, NULL));
  CHECK(!offers_signals(runtime, 0));
  CHECK(qaplet_post_signal(runtime, QAPLET_SIGNAL_SIGTERM, NULL) == QAPLET_BAD_STATE);
  CHECK(!qaplet_quiesce(runtime, 1000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(!qaplet_get_m3_snapshot(runtime, &app, NULL) && app.lifecycle == QAPLET_CLOSED &&
        app.native_state == QAPLET_NATIVE_QUIESCENT && !app.native_handles && !app.cleanup_reason);
  CHECK(!qaplet_destroy(runtime, NULL));
  return 0;
}

static void *post_term(void *userdata) {
  trace *t = userdata;
  t->posted = qaplet_post_signal(t->runtime, QAPLET_SIGNAL_SIGTERM, NULL);
  return NULL;
}

static void *stop_after_mark(void *userdata) {
  trace *t = userdata;
  pthread_mutex_lock(&t->mutex);
  while (!t->notified) pthread_cond_wait(&t->condition, &t->mutex);
  t->posted = qaplet_request_stop(t->runtime, NULL);
  t->release = 1;
  pthread_cond_signal(&t->condition);
  pthread_mutex_unlock(&t->mutex);
  return NULL;
}

#ifdef QAPLET_SIGNAL_WAKE_PROBE
static int reject_wake;
static _Thread_local trace *owner_wait;
static int observed_wait_wake;
ssize_t __real_send(int, const void *, size_t, int);
ssize_t __wrap_send(int fd, const void *bytes, size_t count, int flags) {
  if (reject_wake && count == 1 && *(const char *)bytes == 'W') {
    reject_wake = 0;
    errno = EIO;
    return -1;
  }
  return __real_send(fd, bytes, count, flags);
}

int __real_poll(struct pollfd *,nfds_t,int);
int __wrap_poll(struct pollfd *fds,nfds_t count,int timeout) {
  trace *t = owner_wait;
  if (!t || timeout == 0) return __real_poll(fds, count, timeout);
  owner_wait = NULL;
  pthread_mutex_lock(&t->mutex);
  t->notified = 1;
  pthread_cond_signal(&t->condition);
  while (!t->release) pthread_cond_wait(&t->condition, &t->mutex);
  pthread_mutex_unlock(&t->mutex);
  int ready = __real_poll(fds, count, timeout < 0 || timeout > 1000 ? 1000 : timeout);
  observed_wait_wake = ready > 0 && count && (fds[0].revents & POLLIN);
  return ready;
}

static void *post_at_wait(void *userdata) {
  trace *t = userdata;
  pthread_mutex_lock(&t->mutex);
  while (!t->notified) pthread_cond_wait(&t->condition, &t->mutex);
  t->posted = qaplet_post_signal(t->runtime, QAPLET_SIGNAL_SIGTERM, NULL);
  t->release = 1;
  pthread_cond_signal(&t->condition);
  pthread_mutex_unlock(&t->mutex);
  return NULL;
}

static int wait_handoff(const char *fixture) {
  trace waiting = {.mutex = PTHREAD_MUTEX_INITIALIZER, .condition = PTHREAD_COND_INITIALIZER};
  CHECK(!start(&waiting, fixture, "listen"));
  pthread_t worker;
  CHECK(!pthread_create(&worker, NULL, post_at_wait, &waiting));
  owner_wait = &waiting;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_run(waiting.runtime, &drive, NULL));
  CHECK(!pthread_join(worker, NULL) && !waiting.posted && observed_wait_wake);
  CHECK(waiting.count == 3 && waiting.marks[0] == 7 && waiting.marks[1] == 3 && waiting.marks[2] == 4);
  CHECK(!retire(waiting.runtime));
  CHECK(!pthread_mutex_destroy(&waiting.mutex) && !pthread_cond_destroy(&waiting.condition));
  puts("controlled owner wait handoff: signal posted after wake drain, native poll readable, owner callback completed");
  return 0;
}

static int wake_fault(const char *fixture) {
  trace fault = {0};
  CHECK(!start(&fault, fixture, "listen"));
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_run_once(fault.runtime, 0, &drive, NULL) && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
  reject_wake = 1;
  CHECK(!qaplet_post_signal(fault.runtime, QAPLET_SIGNAL_SIGINT, NULL) && !reject_wake);
  CHECK(!qaplet_request_stop(fault.runtime, NULL));
  CHECK(qaplet_run(fault.runtime, &drive, NULL) == QAPLET_CONTROL_FAILURE && !fault.count);
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(!qaplet_get_m2_diagnostic(fault.runtime, &detail, NULL));
  CHECK(detail.primary_reason == QAPLET_CONTROL_FAILURE && detail.primary_error_domain == QAPLET_ERROR_DOMAIN_ERRNO &&
        detail.primary_error == EIO && detail.control_error == EIO && !detail.cleanup_reason);
  CHECK(!retire(fault.runtime));
  puts("controlled wake failure: accepted signal, independent ERRNO/EIO core first cause, no late JS, native quiescent");
  return 0;
}
#endif

int main(int argc, char **argv) {
#ifdef QAPLET_SIGNAL_WAKE_PROBE
  if (argc == 3 && !strcmp(argv[2], "--wake-fault")) return wake_fault(argv[1]);
  if (argc == 3 && !strcmp(argv[2], "--wait-handoff")) return wait_handoff(argv[1]);
#endif
  CHECK(argc == 2);
  CHECK(signal(SIGINT, host_handler) != SIG_ERR && signal(SIGTERM, host_handler) != SIG_ERR);
  trace first = {0}, second = {0};
  CHECK(!start(&first, argv[1], "listen") && !start(&second, argv[1], "default"));
  CHECK(!offers_signals(first.runtime, 1));
  CHECK(!raise(SIGINT) && host_signal == SIGINT);
  CHECK(!raise(SIGTERM) && host_signal == SIGTERM);
  CHECK(!first.count && !second.count);
  CHECK(!fill(first.runtime));
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  CHECK(qaplet_post_signal(first.runtime, (qaplet_signal)3, &diagnostic) == QAPLET_UNSUPPORTED);
  CHECK(diagnostic.code == QAPLET_UNSUPPORTED);
  CHECK(!qaplet_post_signal(first.runtime, QAPLET_SIGNAL_SIGINT, NULL));
  CHECK(!qaplet_post_signal(first.runtime, QAPLET_SIGNAL_SIGINT, NULL));
  pthread_t worker;
  CHECK(!pthread_create(&worker, NULL, post_term, &first));
  CHECK(!pthread_join(worker, NULL) && !first.posted);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_run(first.runtime, &drive, NULL));
  CHECK(first.count == 6 && ((first.marks[0] == 6 && first.marks[1] == 7) ||
                            (first.marks[0] == 7 && first.marks[1] == 6)));
  CHECK(first.marks[2] == 1 && first.marks[3] == 2 && first.marks[4] == 3 && first.marks[5] == 4);
  CHECK(!second.count && !retire(first.runtime));
  puts("explicit SIGINT/SIGTERM: coalesced identities on owner, full queue FIFO, second Runtime isolated");

  CHECK(!fill(second.runtime) && !qaplet_post_signal(second.runtime, QAPLET_SIGNAL_SIGTERM, NULL));
  CHECK(!qaplet_run(second.runtime, &drive, NULL) && !second.count);
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m3_snapshot(second.runtime, &app, NULL) && app.lifecycle == QAPLET_OPEN &&
        app.application == QAPLET_APP_FINISHED && app.application_reason == QAPLET_APP_REASON_SIGTERM &&
        app.exit_code == 143 && !app.termination_reason && !app.cleanup_reason);
  CHECK(!retire(second.runtime));
  puts("default SDK SIGTERM: application 143, no hooks, no core first cause, native quiescent");

  trace stopped = {0};
  CHECK(!start(&stopped, argv[1], "listen") && !fill(stopped.runtime));
  CHECK(!qaplet_post_signal(stopped.runtime, QAPLET_SIGNAL_SIGINT, NULL));
  CHECK(!qaplet_request_stop(stopped.runtime, NULL));
  CHECK(qaplet_post_signal(stopped.runtime, QAPLET_SIGNAL_SIGTERM, NULL) == QAPLET_BAD_STATE);
  CHECK(qaplet_run(stopped.runtime, &drive, NULL) == QAPLET_EXECUTION_STOPPED && !stopped.count);
  CHECK(!qaplet_get_m3_snapshot(stopped.runtime, &app, NULL) && app.application_reason == QAPLET_APP_REASON_STOP &&
        app.termination_reason == QAPLET_EXECUTION_STOPPED && !app.cleanup_reason);
  CHECK(!retire(stopped.runtime));
  puts("stop before claim: application stop and core first cause preserved with full queue");

  trace claimed = {.mutex = PTHREAD_MUTEX_INITIALIZER, .condition = PTHREAD_COND_INITIALIZER, .stop_after_claim = 1};
  CHECK(!start(&claimed, argv[1], "claim") && !fill(claimed.runtime));
  CHECK(!qaplet_post_signal(claimed.runtime, QAPLET_SIGNAL_SIGINT, NULL));
  CHECK(!pthread_create(&worker, NULL, stop_after_mark, &claimed));
  CHECK(qaplet_run(claimed.runtime, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
  CHECK(!pthread_join(worker, NULL) && !claimed.posted && claimed.count == 1 && claimed.marks[0] == 6);
  CHECK(!qaplet_get_m3_snapshot(claimed.runtime, &app, NULL) && app.application_reason == QAPLET_APP_REASON_STOP &&
        app.termination_reason == QAPLET_EXECUTION_STOPPED && !app.cleanup_reason);
  CHECK(!retire(claimed.runtime));
  CHECK(!pthread_mutex_destroy(&claimed.mutex) && !pthread_cond_destroy(&claimed.condition));
  puts("claim before stop: entered signal callback, then core stop prevented later JS and full queue delivery");

  trace closing = {.mutex = PTHREAD_MUTEX_INITIALIZER, .condition = PTHREAD_COND_INITIALIZER, .hold_notify = 1};
  CHECK(!start(&closing, argv[1], "listen"));
  CHECK(!pthread_create(&worker, NULL, post_term, &closing));
  pthread_mutex_lock(&closing.mutex);
  while (!closing.notified) pthread_cond_wait(&closing.condition, &closing.mutex);
  pthread_mutex_unlock(&closing.mutex);
  CHECK(!qaplet_close(closing.runtime, NULL));
  CHECK(qaplet_destroy(closing.runtime, NULL) == QAPLET_BUSY);
  pthread_mutex_lock(&closing.mutex);
  closing.release = 1;
  pthread_cond_signal(&closing.condition);
  pthread_mutex_unlock(&closing.mutex);
  CHECK(!pthread_join(worker, NULL) && !closing.posted && closing.reentered == QAPLET_BUSY && !closing.count);
  CHECK(!retire(closing.runtime));
  CHECK(!pthread_mutex_destroy(&closing.mutex) && !pthread_cond_destroy(&closing.condition));
  CHECK(!raise(SIGINT) && host_signal == SIGINT);
  puts("close during accepted notification: destroy busy until publisher exits, no late JS; Host handler preserved");
  qaplet_config legacy = QAPLET_CONFIG_INIT;
  qaplet_runtime *unsupported = NULL;
  CHECK(!qaplet_create(&legacy, &unsupported, NULL));
  CHECK(!offers_signals(unsupported, 0));
  CHECK(qaplet_post_signal(unsupported, QAPLET_SIGNAL_SIGTERM, NULL) == QAPLET_UNSUPPORTED);
  CHECK(!qaplet_close(unsupported, NULL) && !qaplet_destroy(unsupported, NULL));
  return 0;
}
