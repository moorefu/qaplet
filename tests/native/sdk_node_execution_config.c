/* SPDX-License-Identifier: MIT */
/* Package-external public header/archive execution configuration contract. */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"execution config line %d: %s\n",__LINE__,#x); return 1; } } while(0)
static qaplet_m3_config configuration(void) {
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  return c;
}
static int finish(qaplet_runtime *r) {
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_close(r,NULL));CHECK(!qaplet_quiesce(r,1000,&d,NULL));
  CHECK(d.reason==QAPLET_DRIVE_QUIESCENT);CHECK(!qaplet_destroy(r,NULL));return 0;
}

typedef struct {
  qaplet_runtime *runtime;
  qaplet_node_execution_snapshot value;
  qaplet_code result;
  unsigned notify_calls;
  int notify_untouched;
} snapshot_observation;

static void *query_from_thread(void *userdata) {
  snapshot_observation *observation = userdata;
  observation->result = qaplet_get_node_execution_snapshot(observation->runtime, &observation->value, NULL);
  return NULL;
}

static void query_from_notify(void *userdata) {
  snapshot_observation *observation = userdata;
  qaplet_node_execution_snapshot value = QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  value.total_timeout_ms = 456;
  diagnostic.code = QAPLET_HOST_ERROR;
  unsigned char before_value[sizeof(value)], before_diagnostic[sizeof(diagnostic)];
  memcpy(before_value, &value, sizeof(value));
  memcpy(before_diagnostic, &diagnostic, sizeof(diagnostic));
  ++observation->notify_calls;
  observation->result = qaplet_get_node_execution_snapshot(observation->runtime, &value, &diagnostic);
  observation->notify_untouched = !memcmp(before_value, &value, sizeof(value)) &&
                                  !memcmp(before_diagnostic, &diagnostic, sizeof(diagnostic));
}

static int query_contract(qaplet_runtime *runtime) {
  qaplet_node_execution_snapshot value = QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  value.struct_size--;
  value.total_timeout_ms = 456;
  unsigned char before[sizeof(value)];
  memcpy(before, &value, sizeof(value));
  CHECK(qaplet_get_node_execution_snapshot(runtime, &value, NULL) == QAPLET_ABI_MISMATCH);
  CHECK(!memcmp(before, &value, sizeof(value)));

  snapshot_observation observation = {runtime, QAPLET_NODE_EXECUTION_SNAPSHOT_INIT, QAPLET_HOST_ERROR, 0, 0};
  pthread_t thread;
  CHECK(!pthread_create(&thread, NULL, query_from_thread, &observation));
  CHECK(!pthread_join(thread, NULL));
  CHECK(observation.result == QAPLET_OK);
  CHECK(observation.value.active_timeout_ms == 37 && observation.value.dispatch_limit == 29 &&
        observation.value.total_timeout_ms == 123);
  CHECK(!observation.value.ledger_active && !observation.value.application_started);

  qaplet_host_notify hook = QAPLET_HOST_NOTIFY_INIT;
  hook.function = query_from_notify;
  hook.userdata = &observation;
  CHECK(qaplet_set_host_notify(runtime, &hook, NULL) == QAPLET_OK);
  CHECK(qaplet_wake(runtime, NULL) == QAPLET_OK);
  CHECK(observation.notify_calls == 1 && observation.result == QAPLET_BUSY && observation.notify_untouched);
  return finish(runtime);
}

int main(void) {
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;
  qaplet_node_execution_config e=QAPLET_NODE_EXECUTION_CONFIG_INIT;
  qaplet_node_execution_snapshot s=QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  CHECK(!qaplet_create_m3(&c,&r,NULL));
  CHECK(!qaplet_get_node_execution_snapshot(r,&s,NULL));
  CHECK(s.active_timeout_ms==30000&&s.dispatch_limit==100000&&!s.total_timeout_ms);
  CHECK(!s.ledger_active&&!s.application_started);
  CHECK(!finish(r));r=NULL;
  CHECK(!qaplet_create_m3_with_execution(&c,NULL,NULL,&r,NULL,NULL));
  CHECK(!qaplet_get_node_execution_snapshot(r,&s,NULL)&&!s.total_timeout_ms);
  CHECK(!finish(r));r=NULL;
  e.total_timeout_ms=123;c.base.limits.execution_timeout_ms=37;c.base.limits.execution_dispatches=29;
  CHECK(!qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL));
  e.total_timeout_ms=999; /* creation copied the original configuration */
  CHECK(!qaplet_get_node_execution_snapshot(r,&s,NULL));
  CHECK(s.active_timeout_ms==37&&s.dispatch_limit==29&&s.total_timeout_ms==123);
  CHECK(!qaplet_close(r,NULL));
  CHECK(!qaplet_get_node_execution_snapshot(r,&s,NULL)&&s.total_timeout_ms==123);
  CHECK(!finish(r));r=NULL;
  c.flags = 1;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT&&!r);
  c.flags = 0;
  e=(qaplet_node_execution_config)QAPLET_NODE_EXECUTION_CONFIG_INIT;e.reserved[0]=1;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT&&!r);
  e=(qaplet_node_execution_config)QAPLET_NODE_EXECUTION_CONFIG_INIT;e.total_timeout_ms=UINT64_MAX;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT&&!r);
  e=(qaplet_node_execution_config)QAPLET_NODE_EXECUTION_CONFIG_INIT;e.struct_size--;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL)==QAPLET_ABI_MISMATCH&&!r);
  e=(qaplet_node_execution_config)QAPLET_NODE_EXECUTION_CONFIG_INIT;e.abi_version++;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&e,&r,NULL,NULL)==QAPLET_ABI_MISMATCH&&!r);
  struct {qaplet_node_execution_config value;uint64_t tail;} extended={QAPLET_NODE_EXECUTION_CONFIG_INIT,1};
  extended.value.struct_size=sizeof(extended);
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&extended.value,&r,NULL,NULL)==QAPLET_ABI_MISMATCH&&!r);
  extended.tail = 0;
  extended.value.total_timeout_ms = 123;
  CHECK(qaplet_create_m3_with_execution(&c,NULL,&extended.value,&r,NULL,NULL)==QAPLET_OK);
  CHECK(!query_contract(r));r=NULL;
  qaplet_config old=QAPLET_CONFIG_INIT;CHECK(!qaplet_create(&old,&r,NULL));
  s=(qaplet_node_execution_snapshot)QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;s.total_timeout_ms=456;
  CHECK(qaplet_get_node_execution_snapshot(r,&s,NULL)==QAPLET_UNSUPPORTED&&s.total_timeout_ms==456);
  CHECK(!qaplet_close(r,NULL)&&!qaplet_destroy(r,NULL));puts("execution config public C: pass");return 0;
}
