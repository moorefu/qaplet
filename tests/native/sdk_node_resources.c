/* SPDX-License-Identifier: MIT */
/* Compile using only the supplied public SDK include directory/archive. */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"node resources line %d: %s\n",__LINE__,#x);return 1;} } while(0)
static qaplet_m3_config config(void){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;
}
static int finish(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
typedef struct {qaplet_runtime *r;uint64_t expected_listeners;int ok;} foreign;
typedef struct {qaplet_runtime *r;unsigned calls,failures;} notify_probe;
static void notify(void *opaque){
  notify_probe *p=opaque;++p->calls;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT,before=l;
  qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT,saved=s;
  qaplet_diagnostic d=QAPLET_DIAGNOSTIC_INIT,old=d;d.code=QAPLET_HOST_ERROR;old=d;
  if(qaplet_get_node_resource_limits(p->r,&l,&d)!=QAPLET_BUSY || memcmp(&l,&before,sizeof(l)) ||
     memcmp(&d,&old,sizeof(d)) || qaplet_get_node_resource_snapshot(p->r,&s,&d)!=QAPLET_BUSY ||
     memcmp(&s,&saved,sizeof(s)) || memcmp(&d,&old,sizeof(d)))++p->failures;
}
static void *query(void *opaque){
  foreign *f=opaque;f->ok=1;
  for(unsigned i=0;i<100;++i){
    qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
    qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
    if(qaplet_get_node_resource_limits(f->r,&l,NULL) || qaplet_get_node_resource_snapshot(f->r,&s,NULL) ||
       l.listeners_per_object!=256 || l.listeners!=4096 ||
       s.listeners_current!=f->expected_listeners || s.backing_current_bytes)f->ok=0;
  }
  return NULL;
}

static int grouped_defaults(qaplet_runtime *r) {
  enum { KiB = 1024, MiB = 1024 * KiB };
  qaplet_m3_snapshot instance = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_node_execution_snapshot execution = QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(r, &instance, NULL) == QAPLET_OK &&
        qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK &&
        qaplet_get_m2_snapshot(r, &native, NULL) == QAPLET_OK &&
        qaplet_get_node_execution_snapshot(r, &execution, NULL) == QAPLET_OK);
  CHECK(instance.mode == QAPLET_MODE_NODE && instance.lifecycle == QAPLET_OPEN &&
        instance.application == QAPLET_APP_NOT_STARTED && !instance.termination_reason && !instance.cleanup_reason);
  const qaplet_limits *base = &instance.base_limits;
  const qaplet_m2_limits *resources = &instance.native_limits;
  CHECK(base->engine_heap_bytes == 64 * MiB && base->engine_stack_bytes == MiB &&
        base->native_storage_bytes == 16 * MiB && base->source_bytes == 4 * MiB &&
        base->source_cache_bytes == 32 * MiB && base->module_count == 256);
  CHECK(base->event_queue_slots == 256 && base->event_payload_bytes == KiB &&
        base->bridge_value_bytes == MiB && base->host_arguments == 32);
  CHECK(base->pump_jobs == 256 && base->pump_events == 32 && resources->pump_io_bytes == 256 * KiB);
  CHECK(execution.active_timeout_ms == 30000 && execution.dispatch_limit == 100000 &&
        !execution.total_timeout_ms && !execution.ledger_active && !execution.application_started);
  puts("B22 base storage, source, events, bridge, drive quotas and Node execution defaults: pass");

  CHECK(resources->worker_threads == 2 && resources->helper_threads == 4 &&
        resources->worker_stack_bytes == MiB && resources->helper_stack_bytes == MiB &&
        resources->work_handlers == 64 && resources->handler_concurrency == 1);
  CHECK(resources->timers == 1024 && resources->reactor_registrations == 256 &&
        resources->native_handles == 256 && resources->processes == 32 && resources->keepalive_tokens == 64);
  CHECK(resources->operations == 128 && resources->operation_data_bytes == 8 * MiB &&
        resources->work_input_bytes == MiB && resources->work_output_bytes == MiB &&
        resources->io_block_bytes == 64 * KiB && resources->process_arguments == 256 &&
        resources->process_data_bytes == MiB);
  CHECK(instance.limits.argv_items == 256 && instance.limits.argv_bytes == MiB &&
        instance.limits.env_pairs == 1024 && instance.limits.env_bytes == MiB && instance.limits.path_bytes == 32 * KiB);
  CHECK(core.engine_current_bytes <= core.engine_peak_bytes && core.engine_peak_bytes <= base->engine_heap_bytes &&
        core.native_current_bytes == instance.native_current_bytes && core.native_current_bytes <= core.native_peak_bytes &&
        core.native_peak_bytes <= base->native_storage_bytes &&
        native.native_handles == instance.native_handles && native.native_handles <= native.native_handles_peak &&
        native.native_handles_peak <= resources->native_handles &&
        native.reactor_registrations <= native.reactor_registrations_peak &&
        native.reactor_registrations_peak <= resources->reactor_registrations);
  puts("B22 native counts, requested stacks, data, argv/environment and construction snapshots: pass");
  return 0;
}

static int defaults(void){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  qaplet_node_execution_config execution=QAPLET_NODE_EXECUTION_CONFIG_INIT;
  CHECK(qaplet_create_m3_with_execution(&c,&l,&execution,&r,NULL,NULL)==QAPLET_OK);
  c.base.limits.engine_heap_bytes=1;c.native.limits.native_handles=1;
  l.backing_bytes=1;execution.total_timeout_ms=1;
  CHECK(!grouped_defaults(r));
  CHECK(qaplet_get_node_resource_limits(r,&l,NULL)==QAPLET_OK);
  notify_probe probe={r,0,0};qaplet_host_notify hook=QAPLET_HOST_NOTIFY_INIT;
  hook.function=notify;hook.userdata=&probe;
  CHECK(qaplet_set_host_notify(r,&hook,NULL)==QAPLET_OK && qaplet_wake(r,NULL)==QAPLET_OK && probe.calls && !probe.failures);
  CHECK(l.buffer_bytes==8388608 && l.backing_bytes==16777216);
  CHECK(l.stream_objects==128 &&
    l.stream_side_bytes==1048576 && l.stream_side_items==256 && l.stream_queued_bytes==8388608 &&
    l.stream_queued_items==4096);
  CHECK(l.file_descriptors==64 && l.whole_file_bytes==8388608 &&
    l.json_bytes==1048576 && l.directory_items==4096 && l.directory_name_bytes==1048576 &&
    l.recursive_depth==64 && l.recursive_items==4096);
  CHECK(l.package_json_bytes==262144 &&
    l.package_scopes==256 && l.package_metadata_bytes==2097152 && l.resolver_entries==1024 &&
    l.resolver_bytes==1048576);
  CHECK(l.listeners_per_object==256 && l.listeners==4096);
  CHECK(l.readline_line_bytes==65536 && l.readline_paste_bytes==262144 && l.readline_history_items==30 &&
    l.readline_history_bytes==262144 && l.readline_escape_bytes==4096);
  CHECK(l.text_bytes==1048576 && l.exec_stdout_bytes==1048576 && l.exec_stderr_bytes==1048576);
  puts("B22 Buffer, Stream, files, package/resolver, listeners, Readline, text and execFile defaults: pass");
  /* The default warning printer owns one process listener until Context close. */
  foreign f={r,1,0};pthread_t t;
  CHECK(!pthread_create(&t,NULL,query,&f) && !pthread_join(t,NULL) && f.ok);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  f.expected_listeners=0;
  CHECK(!pthread_create(&t,NULL,query,&f) && !pthread_join(t,NULL) && f.ok);
  CHECK(!finish(r));
  c=config();
  qaplet_m2_diagnostic detail=QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&c,&r,&detail,NULL)==QAPLET_OK && !finish(r));
  CHECK(qaplet_create_m3_with_resources(&c,NULL,&r,&detail,NULL)==QAPLET_OK && !finish(r));
  c.base.limits.engine_heap_bytes=1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_MEMORY_LIMIT && !r);
  CHECK(qaplet_create_m3_with_resources(&c,NULL,&r,NULL,NULL)==QAPLET_MEMORY_LIMIT && !r);
  return 0;
}
static int configuration(void){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  l.listeners_per_object=7;l.listeners=3;l.backing_bytes=1;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_OK);
  l.listeners=99;l.backing_bytes=99;
  qaplet_node_resource_limits got=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_OK && got.listeners_per_object==7 &&
        got.listeners==3 && got.backing_bytes==1 && got.buffer_bytes==8388608);
  qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r,&s,NULL)==QAPLET_OK && s.listeners_current==1 &&
    s.listeners_peak==1 && !s.backing_current_bytes && !s.backing_peak_bytes);
  struct {qaplet_node_resource_limits v;uint64_t tail;} extended={QAPLET_NODE_RESOURCE_LIMITS_INIT,0};
  extended.v.struct_size=sizeof(extended);
  CHECK(qaplet_get_node_resource_limits(r,&extended.v,NULL)==QAPLET_OK && !extended.tail);
  extended.tail=1;
  qaplet_node_resource_limits before=extended.v;
  CHECK(qaplet_get_node_resource_limits(r,&extended.v,NULL)==QAPLET_ABI_MISMATCH &&
    !memcmp(&before,&extended.v,sizeof(before)) && extended.tail==1);
  got.struct_size--;before=got;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_ABI_MISMATCH && !memcmp(&got,&before,sizeof(got)));
  s.abi_version++;qaplet_node_resource_snapshot saved=s;
  CHECK(qaplet_get_node_resource_snapshot(r,&s,NULL)==QAPLET_ABI_MISMATCH && !memcmp(&s,&saved,sizeof(s)));
  CHECK(!finish(r));
  l=(qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;l.listeners=UINT64_MAX;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  l.listeners=0;l.backing_bytes=UINT64_MAX;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  extended.tail=0;
  CHECK(qaplet_create_m3_with_resources(&c,&extended.v,&r,NULL,NULL)==QAPLET_OK && !finish(r));
  extended.tail=1;
  CHECK(qaplet_create_m3_with_resources(&c,&extended.v,&r,NULL,NULL)==QAPLET_ABI_MISMATCH && !r);
  qaplet_config legacy=QAPLET_CONFIG_INIT;
  CHECK(qaplet_create(&legacy,&r,NULL)==QAPLET_OK);
  got=(qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;before=got;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_UNSUPPORTED && !memcmp(&got,&before,sizeof(got)));
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
int main(void){
  CHECK(!defaults() && !configuration());
  puts("Node resource public C: immutable independent limits; intersecting caps; old factory low heap; ABI; foreign OPEN/CLOSED copies; retired cleanly: pass");return 0;
}
