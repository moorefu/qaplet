/* SPDX-License-Identifier: MIT */
/* Controlled GC before pending jobs. The fixture sees only the public SDK. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define MIB UINT64_C(1048576)
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "timer GC line %d: %s\n", __LINE__, #x); return 1; } } while (0)

typedef struct JSRuntime JSRuntime;
typedef struct JSContext JSContext;
extern void JS_RunGC(JSRuntime *);
extern int __real_JS_ExecutePendingJob(JSRuntime *, JSContext **);
static unsigned collections;

int __wrap_JS_ExecutePendingJob(JSRuntime *engine, JSContext **context) {
  JS_RunGC(engine);
  ++collections;
  return __real_JS_ExecutePendingJob(engine, context);
}

typedef struct {
  unsigned samples, previous_collections;
} observation;

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t n,
                           const qaplet_value *args, void *opaque) {
  (void)call;
  static const char *const labels[] = {"baseline", "active", "collected", "retained", "refreshed", "released"};
  static const uint64_t backings[] = {2 * MIB, 5 * MIB, 2 * MIB, 5 * MIB, 5 * MIB, 2 * MIB};
  static const uint64_t timers[] = {0, 1, 0, 0, 0, 0};
  observation *s = opaque;
  unsigned sample = s->samples;
  if (sample >= sizeof(labels) / sizeof(*labels) || n != 1 || args[0].type != QAPLET_VALUE_STRING ||
      args[0].length != strlen(labels[sample]) ||
      memcmp(args[0].data, labels[sample], args[0].length)) return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot data = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_timer_snapshot state = QAPLET_TIMER_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &data, NULL) != QAPLET_OK ||
      qaplet_get_timer_snapshot(r, &state, NULL) != QAPLET_OK) return QAPLET_HOST_ERROR;
  if (data.backing_current_bytes != backings[sample] || state.current != timers[sample] ||
      collections <= s->previous_collections) {
    fprintf(stderr, "timer GC %s: backing=%llu timers=%llu collections=%u\n", labels[sample],
            (unsigned long long)data.backing_current_bytes, (unsigned long long)state.current,
            collections);
    return QAPLET_HOST_ERROR;
  }
  s->previous_collections = collections;
  ++s->samples;
  return QAPLET_OK;
}

int main(int argc, char **argv) {
  CHECK(argc == 2);
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.timers = 1;
  config.base.limits.pump_jobs = 1;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);
  observation observed = {0};
  qaplet_host_export entry = QAPLET_HOST_EXPORT_INIT;
  entry.name = "observe";
  entry.name_length = strlen(entry.name);
  entry.kind = QAPLET_HOST_FUNCTION;
  entry.function = observe;
  entry.userdata = &observed;
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:timer-gc";
  host.name_length = strlen(host.name);
  host.exports = &entry;
  host.export_count = 1;
  CHECK(qaplet_register_host_module(r, &host, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(r, argv[1], strlen(argv[1]), &progress, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  for (unsigned i = 0; i < 256 && observed.samples < 6; ++i)
    CHECK(qaplet_run_once(r, 10, &drive, NULL) == QAPLET_OK);
  CHECK(observed.samples == 6);
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  qaplet_node_resource_snapshot data = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r, &data, NULL) == QAPLET_OK && !data.backing_current_bytes);
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && !core.engine_current_bytes);
  CHECK(qaplet_quiesce(r, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  puts("timer controlled GC: active and retained payloads survive, unreachable cycles retire: pass");
  return 0;
}
