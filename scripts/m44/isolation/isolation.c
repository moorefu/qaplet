/* SPDX-License-Identifier: MIT */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "isolation line %d: %s\n", __LINE__, #x); \
  exit(1); } } while (0)
#define MIB (1024 * 1024)

/* Same test-only interception as tests/native/sdk_node_timer_gc.c. */
typedef struct JSRuntime JSRuntime;
typedef struct JSContext JSContext;
extern void JS_RunGC(JSRuntime *);
extern int __real_JS_ExecutePendingJob(JSRuntime *, JSContext **);
static _Thread_local unsigned collections;

int __wrap_JS_ExecutePendingJob(JSRuntime *engine, JSContext **context) {
  JS_RunGC(engine);
  ++collections;
  return __real_JS_ExecutePendingJob(engine, context);
}

typedef struct {
  unsigned char tag;
  pthread_barrier_t worker;
  qaplet_work_task task;
  unsigned exits, step, previous_gc;
} lane;
static lane lanes[2] = {{.tag = 1}, {.tag = 2}};
static pthread_barrier_t owners;
static const char *fixture;

static void meet(pthread_barrier_t *gate) {
  int rc = pthread_barrier_wait(gate);
  CHECK(!rc || rc == PTHREAD_BARRIER_SERIAL_THREAD);
}

/* Both workers return success. A's result must lose to cancellation even
 * though it touches its borrowed storage after the engine has gone away. */
static qaplet_code held(qaplet_work_context *context, const void *input, size_t length,
                        qaplet_work_output *output, void *opaque) {
  lane *side = opaque;
  meet(&side->worker);
  meet(&side->worker);
  CHECK(!!qaplet_work_cancelled(context) == (side == lanes));
  CHECK(length == 1 && *(const unsigned char *)input == side->tag);
  CHECK(output->capacity == 1);
  *(unsigned char *)output->data = side->tag;
  output->length = 1;
  ++side->exits;
  return QAPLET_OK;
}

static void backing(qaplet_runtime *r, size_t bytes) {
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK);
  CHECK(state.backing_current_bytes == bytes);
}

static qaplet_work_snapshot work(qaplet_runtime *r) {
  qaplet_work_snapshot s = QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(qaplet_get_work_snapshot(r, &s, NULL) == QAPLET_OK);
  return s;
}

static void retire(qaplet_runtime *r, lane *side) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r, 3000, &drive, NULL) == QAPLET_OK);
  CHECK(drive.reason == QAPLET_DRIVE_QUIESCENT && side->exits == 1);
  qaplet_work_snapshot s = work(r);
  CHECK(!s.operations && !s.data_bytes && !s.worker_threads && !s.worker_stack_bytes);
  CHECK(!s.handlers && !s.retained_results && !s.pending_handoffs);
  CHECK(s.accepted == 1 && s.cancelled == (side == lanes));
  CHECK(s.completed == (side != lanes));
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(r, &state, NULL) == QAPLET_OK);
  CHECK(!state.engine_current_bytes && !state.native_handles);
  backing(r, 0);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
}

static qaplet_code sample(qaplet_runtime *r, uint64_t call, size_t n,
                          const qaplet_value *args, void *opaque) {
  lane *side = opaque;
  CHECK(!n);
  switch (side->step++) {
    case 0: {
      qaplet_value tag = QAPLET_VALUE_INIT;
      tag.type = QAPLET_VALUE_DOUBLE;
      tag.number = side->tag;
      return qaplet_host_set_result(r, call, &tag, NULL);
    }
    case 1:
      backing(r, side->tag * MIB + 65536);
      side->previous_gc = collections;
      meet(&owners);
      break;
    case 2:
      CHECK(collections > side->previous_gc);
      backing(r, side->tag * MIB);
      meet(&owners);
      if (side != lanes) meet(&owners);  /* Retain B's bytes through A's close. */
      break;
    default: return QAPLET_HOST_ERROR;
  }
  return QAPLET_OK;
}

static qaplet_code run_fixture(qaplet_runtime *r) {
  qaplet_progress p = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(r, fixture, strlen(fixture), &p, NULL);
  while (!code && p.phase == QAPLET_PHASE_PENDING) code = qaplet_pump(r, &p, NULL);
  return code;
}

static void fail_owner(qaplet_runtime *r, lane *side) {
  CHECK(qaplet_work_cancel(r, &side->task, NULL) == QAPLET_OK);
  qaplet_work_status status = QAPLET_WORK_STATUS_INIT;
  CHECK(qaplet_get_work_status(r, &side->task, &status, NULL) == QAPLET_OK);
  CHECK(status.state == QAPLET_WORK_CANCELLED && status.code == QAPLET_CANCELLED);
  CHECK(status.physical_pending && !status.length);
  CHECK(qaplet_work_release(r, &side->task, NULL) == QAPLET_OK);

  CHECK(run_fixture(r) == QAPLET_MEMORY_LIMIT);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK);
  CHECK(core.lifecycle == QAPLET_FAILED && core.termination_reason == QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  backing(r, 0);
  qaplet_work_snapshot s = work(r);
  CHECK(s.running == 1 && s.operations == 1 && s.data_bytes == 2);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r, 0, &drive, NULL) == QAPLET_OK);
  CHECK(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && qaplet_destroy(r, NULL) == QAPLET_BUSY);
  meet(&owners);  /* A closed */
  meet(&owners);  /* B delivered */
  meet(&side->worker);
  retire(r, side);
  meet(&owners);  /* A destroyed */
}

static void survive(qaplet_runtime *r, lane *side) {
  CHECK(run_fixture(r) == QAPLET_OK);
  qaplet_work_snapshot s = work(r);
  CHECK(s.running == 1 && !s.cancelled && s.operations == 1 && s.data_bytes == 2);
  backing(r, 0);
  meet(&side->worker);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run(r, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  qaplet_work_result result = QAPLET_WORK_RESULT_INIT;
  unsigned char byte = 0;
  result.buffer = &byte;
  result.capacity = 1;
  CHECK(qaplet_work_copy_result(r, &side->task, &result, NULL) == QAPLET_OK);
  CHECK(result.state == QAPLET_WORK_SUCCEEDED && result.length == 1 && byte == side->tag);
  CHECK(qaplet_work_release(r, &side->task, NULL) == QAPLET_OK);
  meet(&owners);
  meet(&owners);
  backing(r, 0);
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  retire(r, side);
}

static void *owner(void *opaque) {
  lane *side = opaque;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.worker_threads = config.native.limits.operations = 1;
  if (side == lanes) config.base.limits.engine_heap_bytes = 12 * MIB;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);
  qaplet_work_handler h = QAPLET_WORK_HANDLER_INIT;
  h.name = "held";
  h.name_length = 4;
  h.function = held;
  h.userdata = side;
  h.input_bytes = h.output_bytes = 1;
  CHECK(qaplet_register_work_handler(r, &h, NULL) == QAPLET_OK);
  qaplet_host_export e = QAPLET_HOST_EXPORT_INIT;
  e.name = "sample";
  e.name_length = 6;
  e.kind = QAPLET_HOST_FUNCTION;
  e.function = sample;
  e.userdata = side;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:isolation";
  module.name_length = strlen(module.name);
  module.exports = &e;
  module.export_count = 1;
  CHECK(qaplet_register_host_module(r, &module, NULL) == QAPLET_OK);
  unsigned char input = side->tag;
  CHECK(qaplet_work_submit(r, "held", 4, &input, 1, &side->task, NULL) == QAPLET_OK);
  input = 0;
  meet(&side->worker);
  meet(&owners);
  lane *peer = side == lanes ? lanes + 1 : lanes;
  CHECK(qaplet_work_cancel(r, &peer->task, NULL) == QAPLET_INVALID_HANDLE);
  meet(&owners);
  if (side == lanes) fail_owner(r, side);
  else survive(r, side);
  CHECK(side->step == 3);
  return NULL;
}

int main(int argc, char **argv) {
  CHECK(argc == 2);
  fixture = argv[1];
  pthread_t threads[2];
  pthread_attr_t attr;
  CHECK(!pthread_attr_init(&attr));
  CHECK(!pthread_attr_setstacksize(&attr, 8 * MIB));
  CHECK(!pthread_barrier_init(&owners, NULL, 2));
  for (int i = 0; i < 2; ++i) {
    CHECK(!pthread_barrier_init(&lanes[i].worker, NULL, 2));
    CHECK(!pthread_create(&threads[i], &attr, owner, &lanes[i]));
  }
  for (int i = 0; i < 2; ++i) {
    CHECK(!pthread_join(threads[i], NULL));
    CHECK(!pthread_barrier_destroy(&lanes[i].worker));
  }
  CHECK(!pthread_attr_destroy(&attr));
  CHECK(!pthread_barrier_destroy(&owners));
  puts("M4.4 concurrent SDK owners, GC, heap limit, cancellation and late retirement: pass");
  return 0;
}
