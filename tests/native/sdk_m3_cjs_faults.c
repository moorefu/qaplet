/* SPDX-License-Identifier: MIT */
/* Controlled native allocation refusal, distinct from real OS validation. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"CJS fault line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static int reject;
void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t a,size_t b){if(reject){reject=0;return NULL;}return __real_calloc(a,b);}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){(void)r;(void)call;(void)argc;(void)argv;(void)opaque;reject=1;return QAPLET_OK;}
int main(int argc,char **argv){
  CHECK(argc==2);qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="arm";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=arm;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:cjs-fault";m.name_length=14;m.exports=&e;m.export_count=1;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&p,NULL);
  for(unsigned i=0;!code && p.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(r,&p,NULL);
  CHECK(code==QAPLET_MEMORY_LIMIT && !reject);
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_FAILED && s.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && !s.module_count && !s.source_cache_bytes && !s.engine_current_bytes);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_OK);
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK && qaplet_destroy(r,NULL)==QAPLET_OK);
  puts("M3 CJS controlled allocation: caught reload cannot clear core first cause; close and fresh Runtime: pass");return 0;
}
