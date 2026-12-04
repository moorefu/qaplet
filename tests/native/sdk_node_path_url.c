/* SPDX-License-Identifier: MIT */
/* Sealed public header/archive application; GC variant is separately labelled. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"path08 line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {unsigned observed,stops,unsafe,gcs,prechecks;} observation;
#ifdef URL_GC_PROBE
extern void qaplet_test_url_collect(void);
#endif
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){
  observation *o=data;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
  if(qaplet_get_snapshot(r,&s,NULL) || s.lifecycle!=QAPLET_OPEN || s.termination_reason)return QAPLET_HOST_ERROR;
  if(argc){
    /* The first precheck observation carries the constructed path's UTF-8 byte count. */
    if(o->observed || argc!=1 || argv[0].type!=QAPLET_VALUE_DOUBLE ||
       !(argv[0].number>s.limits.engine_heap_bytes-s.engine_current_bytes))return QAPLET_HOST_ERROR;
    ++o->prechecks;
  }
  ++o->observed;qaplet_value value=QAPLET_VALUE_INIT;value.type=QAPLET_VALUE_DOUBLE;value.number=s.engine_current_bytes;
  return qaplet_host_set_result(r,call,&value,NULL);
}
static qaplet_code collect(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){
#ifdef URL_GC_PROBE
  qaplet_test_url_collect();++((observation *)data)->gcs;return observe(r,call,argc,argv,data);
#else
  (void)r;(void)call;(void)argc;(void)argv;(void)data;return QAPLET_UNSUPPORTED;
#endif
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){
  (void)call;(void)argc;(void)argv;++((observation *)data)->stops;return qaplet_request_stop(r,NULL);
}
static qaplet_code unsafe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){
  (void)r;(void)call;(void)argc;(void)argv;++((observation *)data)->unsafe;return QAPLET_HOST_ERROR;
}
static int retire(qaplet_runtime *r){
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_resource_snapshot native=QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_CLOSED && !s.engine_current_bytes && !s.module_count && !s.source_cache_bytes);
  /* CLOSED releases the engine graph. The native instance view remains owned
   * until destroy; do not pretend the whole Runtime allocation is zero. */
  qaplet_result cwd=QAPLET_RESULT_INIT;CHECK(qaplet_get_m3_string(r,QAPLET_M3_CURRENT_CWD,0,&cwd,NULL)==QAPLET_BUFFER_TOO_SMALL && cwd.length);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(r,&native,NULL)==QAPLET_OK && !native.operations && !native.operation_data_bytes && !native.helper_threads);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int current(qaplet_runtime *r,char *out,size_t size){qaplet_result result=QAPLET_RESULT_INIT;result.buffer=out;result.capacity=size-1;CHECK(qaplet_get_m3_string(r,QAPLET_M3_CURRENT_CWD,0,&result,NULL)==QAPLET_OK && result.length<size);out[result.length]=0;return 0;}
int main(int argc,char **argv){
  CHECK(argc==3);const char *mode=argv[1],*fixture=argv[2];
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(!strcmp(mode,"--limits"))c.limits.path_bytes=512;
  int precheck_heap=!strcmp(mode,"--precheck-heap");
  if(!strcmp(mode,"--heap") || precheck_heap)c.base.limits.engine_heap_bytes=12*1024*1024;
  char *environment=NULL;qaplet_string env;
  if(!strcmp(mode,"--native")){
    const size_t bytes=524288;environment=malloc(bytes+5);CHECK(environment);
    memcpy(environment,"PAD=",4);memset(environment+4,'x',bytes);environment[bytes+4]=0;
    env=(qaplet_string){environment,bytes+4};c.env=&env;c.env_count=1;
    c.native.limits.operation_data_bytes=c.native.limits.io_block_bytes=4096;
    c.native.limits.process_data_bytes=1048576;
    c.base.limits.native_storage_bytes=4*1024*1024;
    qaplet_runtime *baseline=NULL;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
    qaplet_code created=qaplet_create_m3(&c,&baseline,NULL);
    if(created)fprintf(stderr,"native baseline creation code=%u\n",(unsigned)created);
    CHECK(created==QAPLET_OK && qaplet_get_snapshot(baseline,&s,NULL)==QAPLET_OK);
    c.base.limits.native_storage_bytes=s.native_peak_bytes+16384;CHECK(!retire(baseline));
  }
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);free(environment);
  char host_cwd[32769],host_after[32769],initial[32769],changed[32769];
  int isolation=!strcmp(mode,"--isolation");if(isolation)CHECK(getcwd(host_cwd,sizeof(host_cwd)) && !current(r,initial,sizeof(initial)));
  qaplet_snapshot before=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&before,NULL)==QAPLET_OK);
  observation o={0};qaplet_host_export exports[5];for(unsigned i=0;i<5;i++)exports[i]=(qaplet_host_export)QAPLET_HOST_EXPORT_INIT;
  const char *names[]={"observe","collect","stop","unsafe"};qaplet_host_function methods[]={observe,collect,stop,unsafe};
  for(unsigned i=0;i<4;i++){exports[i].name=names[i];exports[i].name_length=strlen(names[i]);exports[i].kind=QAPLET_HOST_FUNCTION;exports[i].function=methods[i];exports[i].userdata=&o;}
  qaplet_m3_snapshot limits=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&limits,NULL)==QAPLET_OK);
  exports[4].name="pathBytes";exports[4].name_length=9;exports[4].kind=QAPLET_HOST_CONSTANT;exports[4].value.type=QAPLET_VALUE_DOUBLE;exports[4].value.number=limits.limits.path_bytes;
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:path08";module.name_length=11;module.exports=exports;module.export_count=5;
  CHECK(qaplet_register_host_module(r,&module,NULL)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,fixture,strlen(fixture),&progress,NULL);
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
  if(!strcmp(mode,"--pending")){
    CHECK(code==QAPLET_OK && progress.phase==QAPLET_PHASE_PENDING && s.engine_current_bytes>before.engine_current_bytes+65536);
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_STOP_REQUESTED && s.engine_current_bytes>before.engine_current_bytes+65536);
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&drive,NULL)==QAPLET_EXECUTION_STOPPED);
    CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_STOPPED && s.engine_current_bytes>before.engine_current_bytes+65536 && !o.unsafe);
  }else{
    for(unsigned i=0;!code && progress.phase==QAPLET_PHASE_PENDING && i<100;i++)code=qaplet_pump(r,&progress,NULL);
    CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
    if(!strcmp(mode,"--heap")){
      CHECK(code==QAPLET_MEMORY_LIMIT && s.lifecycle==QAPLET_FAILED && s.termination_reason==QAPLET_MEMORY_LIMIT && !o.unsafe);
      CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_MEMORY_LIMIT);
    }else if(!strcmp(mode,"--stop"))CHECK(code==QAPLET_EXECUTION_STOPPED && s.lifecycle==QAPLET_STOPPED && s.termination_reason==code && o.stops==1 && !o.unsafe);
    else {
      if(code || progress.phase!=QAPLET_PHASE_DONE || !o.observed)fprintf(stderr,"public state code=%u phase=%u lifecycle=%u termination=%u observed=%u gc=%u\n",(unsigned)code,(unsigned)progress.phase,(unsigned)s.lifecycle,(unsigned)s.termination_reason,o.observed,o.gcs);
      if(code){char message[1024];qaplet_result result=QAPLET_RESULT_INIT;qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=message;diagnostic.capacity=sizeof(message);
        qaplet_get_result(r,&result,&diagnostic);fprintf(stderr,"public result code=%u: %s\n",(unsigned)code,message);}
      CHECK(code==QAPLET_OK && progress.phase==QAPLET_PHASE_DONE && s.lifecycle==QAPLET_OPEN && !s.termination_reason && o.observed && !o.unsafe);
    }
  }
  if(!strcmp(mode,"--gc"))CHECK(o.gcs);
  if(precheck_heap)CHECK(o.prechecks==1 && o.observed==2);
  if(!strcmp(mode,"--native"))CHECK(s.limits.native_storage_bytes-s.native_current_bytes<524288);
  if(isolation){
    CHECK(getcwd(host_after,sizeof(host_after)) && !strcmp(host_cwd,host_after) && !current(r,changed,sizeof(changed)) && strcmp(initial,changed));
    qaplet_runtime *second=NULL;CHECK(qaplet_create_m3(&c,&second,NULL)==QAPLET_OK && !current(second,host_after,sizeof(host_after)) && !strcmp(initial,host_after));
    observation second_observation={0};for(unsigned i=0;i<4;i++)exports[i].userdata=&second_observation;
    CHECK(qaplet_register_host_module(second,&module,NULL)==QAPLET_OK);progress=(qaplet_progress)QAPLET_PROGRESS_INIT;
    CHECK(qaplet_run_entry(second,fixture,strlen(fixture),&progress,NULL)==QAPLET_OK);
    for(unsigned i=0;progress.phase==QAPLET_PHASE_PENDING && i<100;i++)CHECK(qaplet_pump(second,&progress,NULL)==QAPLET_OK);
    CHECK(progress.phase==QAPLET_PHASE_DONE && second_observation.observed && !retire(second));
    CHECK(!current(r,host_after,sizeof(host_after)) && !strcmp(changed,host_after) && getcwd(host_after,sizeof(host_after)) && !strcmp(host_cwd,host_after));
  }
  CHECK(s.engine_peak_bytes<=s.limits.engine_heap_bytes && s.native_peak_bytes<=s.limits.native_storage_bytes);
  printf("Path/URL snapshot: engine_current=%llu engine_peak=%llu native_current=%llu native_peak=%llu heap_limit=%llu native_limit=%llu\n",(unsigned long long)s.engine_current_bytes,(unsigned long long)s.engine_peak_bytes,(unsigned long long)s.native_current_bytes,(unsigned long long)s.native_peak_bytes,(unsigned long long)s.limits.engine_heap_bytes,(unsigned long long)s.limits.native_storage_bytes);
  CHECK(!retire(r));puts("Path/URL public ownership and quiescent retirement: pass");return 0;
}
