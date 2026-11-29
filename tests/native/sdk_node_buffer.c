/* SPDX-License-Identifier: MIT */
/* Ordinary package-only public C consumer; no engine/private headers. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"Buffer public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {unsigned checks,failed;uint64_t last;} observations;
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  observations *o=opaque;qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;++o->checks;
  if(argc>1 || (argc && argv[0].type!=QAPLET_VALUE_DOUBLE) || qaplet_get_node_resource_snapshot(r,&s,NULL) ||
     qaplet_get_snapshot(r,&core,NULL) || (argc && s.backing_current_bytes!=(uint64_t)argv[0].number) ||
     core.termination_reason || core.lifecycle!=QAPLET_OPEN)o->failed=1;
  if(o->failed)return QAPLET_HOST_ERROR;
  o->last=s.backing_current_bytes;
  qaplet_value value=QAPLET_VALUE_INIT;value.type=QAPLET_VALUE_DOUBLE;value.number=s.backing_current_bytes;
  return qaplet_host_set_result(r,call,&value,NULL);
}
static int finish(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_node_resource_snapshot(r,&s,NULL)==QAPLET_OK && !s.backing_current_bytes);
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int terminal(const char *fixture,int oom){
  char *path=malloc(strlen(fixture)+32);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,oom ? "heap.mjs" : "stop.mjs");
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(oom)c.base.limits.engine_heap_bytes=12*1024*1024;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  while(!code && p.phase==QAPLET_PHASE_PENDING && oom)code=qaplet_pump(r,&p,NULL);
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot b=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if(oom){
    CHECK(code==QAPLET_MEMORY_LIMIT && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_FAILED && s.termination_reason==QAPLET_MEMORY_LIMIT);
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_MEMORY_LIMIT);
  }else{
    CHECK(!code && p.phase==QAPLET_PHASE_PENDING);
    CHECK(qaplet_get_node_resource_snapshot(r,&b,NULL)==QAPLET_OK && b.backing_current_bytes>=8);
    uint64_t retained=b.backing_current_bytes;
    qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_run(r,&d,NULL)==QAPLET_EXECUTION_STOPPED);
    CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_EXECUTION_STOPPED);
    CHECK(qaplet_get_node_resource_snapshot(r,&b,NULL)==QAPLET_OK && b.backing_current_bytes==retained);
  }
  CHECK(!finish(r));free(path);return 0;
}
static int metadata_budget(const char *fixture){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.native.limits.operation_data_bytes=c.native.limits.io_block_bytes=c.native.limits.process_data_bytes=1;
  qaplet_runtime *r=NULL;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
  c.base.limits.native_storage_bytes=s.native_current_bytes+8192;CHECK(!finish(r));
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  observations o={0};qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;
  e.name="check";e.name_length=5;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&o;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:backing";m.name_length=12;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  char *path=malloc(strlen(fixture)+32);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,"metadata-budget.mjs");
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  while(!code && p.phase==QAPLET_PHASE_PENDING)code=qaplet_pump(r,&p,NULL);
  qaplet_node_resource_snapshot b=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
  if(code)fprintf(stderr,"metadata precheck: code=%u lifecycle=%u cause=%u\n",code,s.lifecycle,s.termination_reason);
  CHECK(code==QAPLET_OK && p.phase==QAPLET_PHASE_DONE && s.lifecycle==QAPLET_OPEN && !s.termination_reason && o.checks>=4 && !o.failed);
  CHECK(qaplet_get_node_resource_snapshot(r,&b,NULL)==QAPLET_OK && !b.backing_current_bytes);
  CHECK(!finish(r));free(path);return 0;
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;(void)opaque;return qaplet_request_stop(r,NULL);
}
static int stopped_conversion(const char *fixture,const char *leaf){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  observations o={0};qaplet_host_export exports[2]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  exports[0].name="check";exports[0].name_length=5;exports[0].kind=QAPLET_HOST_FUNCTION;exports[0].function=observe;exports[0].userdata=&o;
  exports[1].name="stop";exports[1].name_length=4;exports[1].kind=QAPLET_HOST_FUNCTION;exports[1].function=stop;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:backing";m.name_length=12;m.exports=exports;m.export_count=2;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  char *path=malloc(strlen(fixture)+32);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,leaf);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  while(!code && p.phase==QAPLET_PHASE_PENDING)code=qaplet_pump(r,&p,NULL);
  qaplet_node_resource_snapshot b=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(code==QAPLET_EXECUTION_STOPPED && o.checks==1 && !o.failed && o.last>0);
  CHECK(qaplet_get_node_resource_snapshot(r,&b,NULL)==QAPLET_OK && b.backing_current_bytes==o.last);
  CHECK(!finish(r));free(path);return 0;
}

typedef struct {
  unsigned step;
  int heap_pressure;
  uint64_t side_bytes,engine_peak,unqueued_heap;
} alias_observation;

static qaplet_code sample_aliases(qaplet_runtime *r, uint64_t call, size_t argc,
                                  const qaplet_value *argv, void *data) {
  (void)call;
  alias_observation *trace = data;
  static const uint64_t backing[] = {0, 2, 2, 2, 2, 2, 0, 1, 0};
  static const uint64_t queue[] = {0, 0, 1, 2, 1, 0, 0, 0, 0};
  const unsigned step = trace->step;
  if (argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE ||
      step >= sizeof(backing) / sizeof(*backing) || argv[0].number != step)
    return QAPLET_HOST_ERROR;

  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(r, &state, NULL) != QAPLET_OK ||
      qaplet_get_snapshot(r, &core, NULL) != QAPLET_OK)
    return QAPLET_HOST_ERROR;

  printf("Buffer and Stream sample %u: backing %llu/%llu, queue bytes %llu/%llu, "
         "items %llu/%llu, engine bytes %llu/%llu\n", step,
         (unsigned long long)state.backing_current_bytes, (unsigned long long)state.backing_peak_bytes,
         (unsigned long long)state.stream_queued_current_bytes, (unsigned long long)state.stream_queued_peak_bytes,
         (unsigned long long)state.stream_queued_current_items, (unsigned long long)state.stream_queued_peak_items,
         (unsigned long long)core.engine_current_bytes, (unsigned long long)core.engine_peak_bytes);
  const uint64_t side_bytes = trace->side_bytes;
  const uint64_t queue_peak = queue[step < 3 ? step : 3];
  if (state.backing_current_bytes != backing[step] * side_bytes ||
      state.backing_peak_bytes != backing[step != 0] * side_bytes ||
      state.stream_queued_current_bytes != queue[step] * side_bytes ||
      state.stream_queued_peak_bytes != queue_peak * side_bytes ||
      state.stream_queued_current_items != queue[step] || state.stream_queued_peak_items != queue_peak ||
      core.lifecycle != QAPLET_OPEN || core.termination_reason != QAPLET_OK ||
      core.engine_current_bytes < state.backing_current_bytes || core.engine_current_bytes > core.engine_peak_bytes ||
      core.engine_peak_bytes < trace->engine_peak || core.engine_peak_bytes > core.limits.engine_heap_bytes)
    return QAPLET_HOST_ERROR;
  if (step == 1) trace->unqueued_heap = core.engine_current_bytes;
  if (trace->heap_pressure && step == 1 &&
      core.limits.engine_heap_bytes - trace->unqueued_heap >= 2 * side_bytes) {
    fputs("Engine budget must have less headroom than the logical queue total\n", stderr);
    return QAPLET_HOST_ERROR;
  }
  if (trace->heap_pressure && step == 3 &&
      core.engine_current_bytes >= trace->unqueued_heap + 2 * side_bytes) {
    fputs("Aliased queue bytes were charged again to the owning engine heap\n", stderr);
    return QAPLET_HOST_ERROR;
  }
  trace->engine_peak = core.engine_peak_bytes;
  ++trace->step;
  return QAPLET_OK;
}

static int stream_aliases(const char *fixture, int heap_pressure) {
  const uint64_t side_bytes = heap_pressure ? 1024 * 1024 : 8;
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (unsigned i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  if (heap_pressure) config.base.limits.engine_heap_bytes = 10 * 1024 * 1024;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.buffer_bytes = limits.stream_side_bytes = side_bytes;
  limits.backing_bytes = limits.stream_queued_bytes = 2 * side_bytes;
  qaplet_runtime *r = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &r, NULL, NULL) == QAPLET_OK);

  alias_observation trace = {.heap_pressure=heap_pressure,.side_bytes=side_bytes};
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "sample";
  exports[0].name_length = sizeof("sample") - 1;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = sample_aliases;
  exports[0].userdata = &trace;
  exports[1].name = "sideBytes";
  exports[1].name_length = sizeof("sideBytes") - 1;
  exports[1].kind = QAPLET_HOST_CONSTANT;
  exports[1].value.type = QAPLET_VALUE_DOUBLE;
  exports[1].value.number = side_bytes;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:backing";
  module.name_length = sizeof("host:backing") - 1;
  module.exports = exports;
  module.export_count = sizeof(exports) / sizeof(*exports);
  CHECK(qaplet_register_host_module(r, &module, NULL) == QAPLET_OK);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  char message[256] = {0};
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_run_entry(r, fixture, strlen(fixture), &progress, &diagnostic);
  for (unsigned i = 0; code == QAPLET_OK && progress.phase == QAPLET_PHASE_PENDING && i < 32; ++i)
    code = qaplet_pump(r, &progress, &diagnostic);
  if (code != QAPLET_OK) fprintf(stderr, "Buffer and Stream entry: %u %s\n", code, message);
  CHECK(code == QAPLET_OK && progress.phase == QAPLET_PHASE_DONE && trace.step == 9);

  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  qaplet_node_resource_snapshot state = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r, &core, NULL) == QAPLET_OK && core.lifecycle == QAPLET_CLOSED &&
        core.termination_reason == QAPLET_OK && !core.engine_current_bytes && core.engine_peak_bytes >= trace.engine_peak);
  CHECK(qaplet_get_node_resource_snapshot(r, &state, NULL) == QAPLET_OK &&
        !state.backing_current_bytes && state.backing_peak_bytes == 2 * side_bytes &&
        !state.stream_objects_current && !state.stream_queued_current_bytes && !state.stream_queued_current_items &&
        state.stream_queued_peak_bytes == 2 * side_bytes && state.stream_queued_peak_items == 2);
  CHECK(!finish(r));
  return 0;
}

int main(int argc,char **argv){
  if(argc==3 && !strcmp(argv[1],"--metadata-budget"))return metadata_budget(argv[2]);
  if(argc==3 && !strcmp(argv[1],"--stream-aliases"))return stream_aliases(argv[2],0);
  if(argc==3 && !strcmp(argv[1],"--heap-queue"))return stream_aliases(argv[2],1);
  CHECK(argc==2);
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;l.buffer_bytes=8;l.backing_bytes=16;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_OK);
  observations o={0};qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;
  e.name="check";e.name_length=5;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&o;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:backing";m.name_length=12;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&p,NULL);
  while(!code && p.phase==QAPLET_PHASE_PENDING)code=qaplet_pump(r,&p,NULL);
  CHECK(code==QAPLET_OK && p.phase==QAPLET_PHASE_DONE && o.checks>=20 && !o.failed);
  CHECK(!finish(r));CHECK(!terminal(argv[1],0) && !terminal(argv[1],1) && !metadata_budget(argv[1]) && !stopped_conversion(argv[1],"stop-coercion.mjs") && !stopped_conversion(argv[1],"numeric-stop-coercion.mjs"));
  puts("Buffer public C: physical backing, aliases, transfer, resize, shared growth, reusable precheck, permanent heap failure, stop and CLOSED retirement: pass");return 0;
}
