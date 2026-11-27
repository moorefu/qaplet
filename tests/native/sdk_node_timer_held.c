/* SPDX-License-Identifier: MIT */
/* Public SDK consumer with a blocked worker callback and TLS destructor. */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>

#define MIB UINT64_C(1048576)
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "timer held worker line %d: %s\n", __LINE__, #x); return 1; } } while (0)

typedef struct {
  pthread_mutex_t mutex;
  pthread_cond_t changed;
  pthread_key_t key;
  unsigned entered, release_callback, returned, observed_cancel;
  unsigned tls_entered, release_tls, tls_returned;
  unsigned submitted, stopping, unexpected;
} observation;

static void wait_for(observation *s, unsigned *flag) {
  pthread_mutex_lock(&s->mutex);
  while (!*flag) pthread_cond_wait(&s->changed, &s->mutex);
  pthread_mutex_unlock(&s->mutex);
}

static void signal_flag(observation *s, unsigned *flag) {
  pthread_mutex_lock(&s->mutex);
  *flag = 1;
  pthread_cond_broadcast(&s->changed);
  pthread_mutex_unlock(&s->mutex);
}

static void worker_exit(void *opaque) {
  observation *s = opaque;
  signal_flag(s, &s->tls_entered);
  wait_for(s, &s->release_tls);
  signal_flag(s, &s->tls_returned);
}

static qaplet_code held(qaplet_work_context *context, const void *data, size_t length,
                        qaplet_work_output *output, void *opaque) {
  observation *s = opaque;
  if (length != 1 || *(const unsigned char *)data != 17 || output->capacity < 1 ||
      pthread_setspecific(s->key, s)) return QAPLET_HOST_ERROR;
  signal_flag(s, &s->entered);
  wait_for(s, &s->release_callback);
  if (qaplet_work_cancelled(context)) signal_flag(s, &s->observed_cancel);
  *(unsigned char *)output->data = 42;
  output->length = 1;
  signal_flag(s, &s->returned);
  return QAPLET_OK;
}

static qaplet_code mark(qaplet_runtime *r, uint64_t call, size_t n,
                        const qaplet_value *args, void *opaque) {
  (void)r;
  (void)call;
  observation *s = opaque;
  if (n == 1 && args[0].type == QAPLET_VALUE_STRING && args[0].length == 9 &&
      !memcmp(args[0].data, "submitted", 9) && !s->submitted) {
    s->submitted = 1;
    return QAPLET_OK;
  }
  ++s->unexpected;
  return QAPLET_HOST_ERROR;
}

static qaplet_code stop(qaplet_runtime *r, uint64_t call, size_t n,
                        const qaplet_value *args, void *opaque) {
  (void)call;
  (void)args;
  observation *s = opaque;
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot data = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if (n || s->stopping || qaplet_get_timer_snapshot(r, &timers, NULL) != QAPLET_OK ||
      timers.current != 1 || qaplet_get_node_resource_snapshot(r, &data, NULL) != QAPLET_OK ||
      data.backing_current_bytes != 3 * MIB) return QAPLET_HOST_ERROR;
  s->stopping = 1;
  return qaplet_request_stop(r, NULL);
}

static int retained_work(qaplet_runtime *r, uint64_t pending_handoffs) {
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  return qaplet_get_work_snapshot(r, &work, NULL) == QAPLET_OK &&
    work.operations == 1 && work.running == 1 && work.data_bytes == 2 &&
    !work.queued && work.pending_handoffs == pending_handoffs;
}

static int still_cleaning(qaplet_runtime *r) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  return qaplet_quiesce(r, 0, &drive, NULL) == QAPLET_OK &&
    drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT &&
    qaplet_quiesce(r, 5, &drive, NULL) == QAPLET_OK &&
    drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && qaplet_destroy(r, NULL) == QAPLET_BUSY;
}

int main(int argc, char **argv) {
  CHECK(argc == 2);
  observation s = {.mutex = PTHREAD_MUTEX_INITIALIZER, .changed = PTHREAD_COND_INITIALIZER};
  CHECK(!pthread_key_create(&s.key, worker_exit));
  qaplet_runtime *r = NULL;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.pump_jobs = 1;
  config.native.limits.timers = 1;
  config.native.limits.operations = config.native.limits.worker_threads = 1;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);

  qaplet_work_handler worker = QAPLET_WORK_HANDLER_INIT;
  worker.name = "held";
  worker.name_length = strlen(worker.name);
  worker.function = held;
  worker.userdata = &s;
  worker.input_bytes = worker.output_bytes = 1;
  CHECK(qaplet_register_work_handler(r, &worker, NULL) == QAPLET_OK);
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "mark";
  exports[0].function = mark;
  exports[1].name = "stop";
  exports[1].function = stop;
  for (unsigned i = 0; i < 2; ++i) {
    exports[i].name_length = strlen(exports[i].name);
    exports[i].kind = QAPLET_HOST_FUNCTION;
    exports[i].userdata = &s;
  }
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:timer-worker";
  host.name_length = strlen(host.name);
  host.exports = exports;
  host.export_count = 2;
  CHECK(qaplet_register_host_module(r, &host, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_entry(r, argv[1], strlen(argv[1]), &progress, NULL) == QAPLET_OK);
  for (unsigned i = 0; i < 64 && !s.submitted; ++i)
    CHECK(qaplet_run_once(r, 10, &drive, NULL) == QAPLET_OK);
  CHECK(s.submitted);
  wait_for(&s, &s.entered);
  CHECK(retained_work(r, 1));
  const unsigned char input = 17;
  qaplet_work_task refused = {17, 31, 42};
  const qaplet_work_task unchanged = refused;
  CHECK(qaplet_work_submit(r, "held", 4, &input, 1, &refused, NULL) == QAPLET_RESOURCE_LIMIT &&
        !memcmp(&refused, &unchanged, sizeof(refused)));
  CHECK(qaplet_post_event(r, 1, 0, NULL, 0, NULL) == QAPLET_OK);
  qaplet_code code = QAPLET_OK;
  for (unsigned i = 0; i < 64 && !code; ++i) code = qaplet_run_once(r, 10, &drive, NULL);
  CHECK(code == QAPLET_EXECUTION_STOPPED && s.stopping && !s.unexpected);

  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_m2_snapshot core = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_timer_snapshot timers = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot data = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(r, &app, NULL) == QAPLET_OK &&
        app.application == QAPLET_APP_FINISHED && app.application_reason == QAPLET_APP_REASON_STOP);
  CHECK(qaplet_get_timer_snapshot(r, &timers, NULL) == QAPLET_OK && !timers.current);
  CHECK(qaplet_get_node_resource_snapshot(r, &data, NULL) == QAPLET_OK && !data.backing_current_bytes);
  CHECK(retained_work(r, 0));
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.native_state == QAPLET_NATIVE_CLEANING && !core.engine_current_bytes);
  CHECK(still_cleaning(r) && retained_work(r, 0));

  signal_flag(&s, &s.release_callback);
  wait_for(&s, &s.tls_entered);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(s.returned && s.observed_cancel && still_cleaning(r));
  CHECK(qaplet_get_work_snapshot(r, &work, NULL) == QAPLET_OK &&
        work.worker_threads == 1 && work.worker_stack_bytes > 0);
  signal_flag(&s, &s.release_tls);
  CHECK(qaplet_quiesce(r, 2000, &drive, NULL) == QAPLET_OK &&
        drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_work_snapshot(r, &work, NULL) == QAPLET_OK && !work.operations &&
        !work.data_bytes && !work.worker_threads && !work.worker_stack_bytes);
  pthread_mutex_lock(&s.mutex);
  unsigned tls_returned = s.tls_returned;
  pthread_mutex_unlock(&s.mutex);
  CHECK(tls_returned && !s.unexpected && qaplet_destroy(r, NULL) == QAPLET_OK);
  CHECK(!pthread_key_delete(s.key) && !pthread_cond_destroy(&s.changed) && !pthread_mutex_destroy(&s.mutex));
  puts("timer terminal worker: copied bytes retained through close, blocked TLS exit, actual native quiescence: pass");
  return 0;
}
