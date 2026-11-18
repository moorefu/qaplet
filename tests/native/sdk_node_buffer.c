/* SPDX-License-Identifier: MIT */
/* Ordinary package-only public C consumer; no engine/private headers. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"Buffer public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {unsigned checks,failed;} observations;
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  observations *o=opaque;qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;++o->checks;
  if(argc>1 || (argc && argv[0].type!=QAPLET_VALUE_DOUBLE) || qaplet_get_node_resource_snapshot(r,&s,NULL) ||
     qaplet_get_snapshot(r,&core,NULL) || (argc && s.backing_current_bytes!=(uint64_t)argv[0].number) ||
     core.termination_reason || core.lifecycle!=QAPLET_OPEN)o->failed=1;
  if(o->failed)return QAPLET_HOST_ERROR;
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
static int native_failure(const char *fixture){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
  c.base.limits.native_storage_bytes=s.native_current_bytes+8192;CHECK(!finish(r));
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  char *path=malloc(strlen(fixture)+32);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,"native-memory.mjs");
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  while(!code && p.phase==QAPLET_PHASE_PENDING)code=qaplet_pump(r,&p,NULL);
  qaplet_node_resource_snapshot b=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(code==QAPLET_MEMORY_LIMIT && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_FAILED && s.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_get_node_resource_snapshot(r,&b,NULL)==QAPLET_OK && b.backing_current_bytes>0);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(!finish(r));free(path);return 0;
}
int main(int argc,char **argv){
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
  CHECK(!finish(r));CHECK(!terminal(argv[1],0) && !terminal(argv[1],1) && !native_failure(argv[1]));
  puts("Buffer public C: physical backing, aliases, transfer, resize, shared growth, reusable precheck, permanent heap failure, stop and CLOSED retirement: pass");return 0;
}
