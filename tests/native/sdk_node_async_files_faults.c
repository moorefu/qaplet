/* SPDX-License-Identifier: MIT */
/* Controlled allocator refusal and a separate engine heap probe. Public SDK only. */
#include "qaplet.h"
#include <errno.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr,"async allocation C line %d: %s\n",__LINE__,#test); return 1; } } while (0)

static _Atomic int armed, refused;
static unsigned observed, continued;

extern void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t count,size_t size){
  if(atomic_load(&armed)){
    atomic_store(&refused,1);
    errno=ENOMEM;
    return NULL;
  }
  return __real_calloc(count,size);
}

static qaplet_code arm(qaplet_runtime *runtime,uint64_t call,size_t argc,const qaplet_value *argv,void *userdata){
  (void)runtime;(void)call;(void)argv;(void)userdata;
  if(argc)return QAPLET_HOST_ERROR;
  atomic_store(&armed,1);
  return QAPLET_OK;
}

static qaplet_code observe(qaplet_runtime *runtime,uint64_t call,size_t argc,const qaplet_value *argv,void *userdata){
  (void)runtime;(void)call;(void)userdata;
  if(argc!=1 || argv[0].type!=QAPLET_VALUE_DOUBLE || argv[0].number<3)return QAPLET_HOST_ERROR;
  ++observed;
  return QAPLET_OK;
}

static qaplet_code crossed(qaplet_runtime *runtime,uint64_t call,size_t argc,const qaplet_value *argv,void *userdata){
  (void)runtime;(void)call;(void)argc;(void)argv;(void)userdata;
  ++continued;
  return QAPLET_OK;
}

static qaplet_code register_faults(qaplet_runtime *runtime){
  const char *names[]={"arm","observe","crossed"};
  qaplet_host_function functions[]={arm,observe,crossed};
  qaplet_host_export exports[]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  for(size_t i=0;i<3;++i){
    exports[i].name=names[i];
    exports[i].name_length=strlen(names[i]);
    exports[i].kind=QAPLET_HOST_FUNCTION;
    exports[i].function=functions[i];
  }
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;
  module.name="host:async-file-faults";
  module.name_length=strlen(module.name);
  module.exports=exports;
  module.export_count=3;
  return qaplet_register_host_module(runtime,&module,NULL);
}

int main(int argc,char **argv){
  CHECK(argc==3);
  int engine=!strcmp(argv[1],"engine");
  CHECK(engine || !strcmp(argv[1],"native"));
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
  for(size_t i=0;i<3;++i)config.stdio[i]=QAPLET_NODE_STDIO_IGNORE;
  if(engine)config.base.limits.engine_heap_bytes=12*1024*1024;
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3(&config,&runtime,NULL)==QAPLET_OK);
  CHECK(register_faults(runtime)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  qaplet_code result=qaplet_run_entry(runtime,argv[2],strlen(argv[2]),&progress,NULL);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(!result)result=qaplet_run(runtime,&drive,NULL);
  atomic_store(&armed,0);
  CHECK(result==QAPLET_MEMORY_LIMIT && !continued);
  CHECK(engine ? observed==1 : atomic_load(&refused));
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_FAILED && snapshot.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_request_stop(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime,&snapshot,NULL)==QAPLET_OK && snapshot.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  if(engine)CHECK(unlink("engine-refused.txt")==0);
  else CHECK(access("native-refused.txt",F_OK)<0 && errno==ENOENT);
  printf("async file %s allocation first cause and retirement: pass\n",argv[1]);
  return 0;
}
