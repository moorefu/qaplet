/* SPDX-License-Identifier: MIT */
/* External public-header/archive consumer. Controlled calloc variant is labelled separately. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"process07 line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {qaplet_runtime *runtime;unsigned observed,unsafe;int stop_first,armed,injected,foreign_ok;} observation;
#ifdef PROCESS_FAULT
static observation *fault;
void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t a,size_t b){
  if(fault && fault->armed){fault->armed=0;fault->injected=1;return NULL;}
  return __real_calloc(a,b);
}
#endif
static void *foreign_query(void *opaque){
  observation *o=opaque;qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;qaplet_result text=QAPLET_RESULT_INIT;
  o->foreign_ok=qaplet_get_m3_snapshot(o->runtime,&s,NULL)==QAPLET_OK &&
    qaplet_get_m3_string(o->runtime,QAPLET_M3_CWD,0,&text,NULL)==QAPLET_WRONG_THREAD;
  return NULL;
}
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;observation *o=opaque;
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_result text=QAPLET_RESULT_INIT;pthread_t thread;
  if(qaplet_get_snapshot(r,&s,NULL) || s.lifecycle!=QAPLET_OPEN || s.termination_reason ||
     qaplet_get_m3_string(r,QAPLET_M3_CWD,0,&text,NULL)!=QAPLET_BUSY || qaplet_close(r,NULL)!=QAPLET_BUSY ||
     pthread_create(&thread,NULL,foreign_query,o) || pthread_join(thread,NULL) || !o->foreign_ok)return QAPLET_HOST_ERROR;
  ++o->observed;return QAPLET_OK;
}
static qaplet_code unsafe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)r;(void)call;(void)argc;(void)argv;++((observation *)opaque)->unsafe;return QAPLET_OK;
}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;observation *o=opaque;
  if(o->stop_first)qaplet_request_stop(r,NULL);
#ifdef PROCESS_FAULT
  fault=o;o->armed=1;return QAPLET_OK;
#else
  return QAPLET_UNSUPPORTED;
#endif
}
static int retire(qaplet_runtime *r){
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot listeners=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_CLOSED && !s.engine_current_bytes && !s.module_count && !s.source_cache_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r,&listeners,NULL)==QAPLET_OK && !listeners.listeners_current);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(r,&resources,NULL)==QAPLET_OK && !resources.operations && !resources.operation_data_bytes && !resources.helper_threads);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
int main(int argc,char **argv){
  CHECK(argc==3);const char *mode=argv[1],*fixture=argv[2];observation o={0};
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(!strcmp(mode,"--limits")){c.limits.env_pairs=2;c.limits.env_bytes=16;}
  if(!strcmp(mode,"--native")){
    c.base.limits.native_storage_bytes=32768;
    c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=c.native.limits.io_block_bytes=4096;
  }
  o.stop_first=!strcmp(mode,"--stop-first");
  CHECK(qaplet_create_m3(&c,&o.runtime,NULL)==QAPLET_OK);
  qaplet_host_export exports[3];for(unsigned i=0;i<3;++i)exports[i]=(qaplet_host_export)QAPLET_HOST_EXPORT_INIT;
  const char *names[]={"observe","arm","unsafe"};qaplet_host_function functions[]={observe,arm,unsafe};
  for(unsigned i=0;i<3;++i){exports[i].name=names[i];exports[i].name_length=strlen(names[i]);exports[i].kind=QAPLET_HOST_FUNCTION;exports[i].function=functions[i];exports[i].userdata=&o;}
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:process07";module.name_length=14;module.exports=exports;module.export_count=3;
  CHECK(qaplet_register_host_module(o.runtime,&module,NULL)==QAPLET_OK);
  char bytes[16];memset(bytes,'!',sizeof(bytes));qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=bytes;diagnostic.capacity=sizeof(bytes);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(o.runtime,fixture,strlen(fixture),&progress,&diagnostic);
  for(unsigned i=0;!code && progress.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(o.runtime,&progress,&diagnostic);
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK);
  if(!strcmp(mode,"--fault") || o.stop_first){
    CHECK(code==(o.stop_first ? QAPLET_EXECUTION_STOPPED : QAPLET_MEMORY_LIMIT));
    CHECK(s.termination_reason==code && s.lifecycle==(o.stop_first ? QAPLET_STOPPED : QAPLET_FAILED) && (o.stop_first ? !o.injected : o.injected));
    o.armed=0;CHECK(qaplet_request_stop(o.runtime,NULL)==QAPLET_OK && qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK && s.termination_reason==code);
  }else if(!strcmp(mode,"--safe-error")){
    CHECK(code==QAPLET_JS_EXCEPTION && !o.unsafe && s.lifecycle==QAPLET_OPEN && !s.termination_reason);
    CHECK(diagnostic.length && bytes[sizeof(bytes)-1]==0);
  }else CHECK(code==QAPLET_OK && o.observed==1 && !s.termination_reason && s.lifecycle==QAPLET_OPEN);
#ifdef PROCESS_FAULT
  fault=NULL;
#endif
  CHECK(!retire(o.runtime));
  CHECK(qaplet_create_m3(&c,&o.runtime,NULL)==QAPLET_OK && !retire(o.runtime));
  puts("process07 public budgets, owner/POD, first cause, safe diagnostics and quiescent destruction: pass");return 0;
}
