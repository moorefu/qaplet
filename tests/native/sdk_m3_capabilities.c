/* SPDX-License-Identifier: MIT */
/* Public header/archive consumer, also shipped for external compilation. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <unistd.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"capabilities line %d: %s\n",__LINE__,#x);return 1;} } while(0)
static int copied(qaplet_runtime *r,int instance,char **bytes){
  qaplet_result out=QAPLET_RESULT_INIT;
  qaplet_code code=instance ? qaplet_get_instance_capabilities(r,&out,NULL) : qaplet_get_capabilities(&out,NULL);
  CHECK(code==QAPLET_BUFFER_TOO_SMALL && out.type==QAPLET_VALUE_STRING && out.length>10);
  size_t size=out.length;char *buffer=malloc(size+1);CHECK(buffer);memset(buffer,'!',size+1);
  out.buffer=buffer;out.capacity=size-1;
  CHECK((instance ? qaplet_get_instance_capabilities(r,&out,NULL) : qaplet_get_capabilities(&out,NULL))==QAPLET_BUFFER_TOO_SMALL && buffer[0]=='!' && out.length==size);
  out.capacity=size;
  CHECK((instance ? qaplet_get_instance_capabilities(r,&out,NULL) : qaplet_get_capabilities(&out,NULL))==QAPLET_OK && out.length==size && buffer[size]=='!');
  buffer[size]=0;*bytes=buffer;return 0;
}
typedef struct {qaplet_runtime *runtime;int ok;} foreign;
static void *query(void *opaque){foreign *f=opaque;char *b=NULL;f->ok=!copied(f->runtime,1,&b);free(b);return NULL;}
static int retire(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && !s.engine_current_bytes && !s.module_count);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int budgets(const char *fixture){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK);
  uint64_t registered=s.module_count;CHECK(registered>2 && !retire(r));
  c.base.limits.module_count=registered-1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_MODULE_LIMIT && !r);
  c.base.limits.module_count=registered;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  CHECK(qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL)==QAPLET_MODULE_LIMIT);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_OPEN && !s.termination_reason && !retire(r));
  c.base.limits.module_count=registered+1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL)==QAPLET_OK);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&d,NULL)==QAPLET_OK && !retire(r));
  c.base.limits.module_count=0;c.base.limits.native_storage_bytes=1;
  c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=c.native.limits.io_block_bytes=1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_MEMORY_LIMIT && !r);
  c.base.limits.native_storage_bytes=0;c.base.limits.engine_heap_bytes=12*1024*1024;
  c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=c.native.limits.io_block_bytes=0;
  qaplet_code code=qaplet_create_m3(&c,&r,NULL);
  CHECK(code==QAPLET_OK);
  char *path=malloc(strlen(fixture)+64);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,"node-builtin-heap-limit.mjs");
  code=qaplet_run_entry(r,path,strlen(path),&p,NULL);free(path);
  for(unsigned i=0;!code && p.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(r,&p,NULL);
  CHECK(code==QAPLET_MEMORY_LIMIT && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_FAILED && s.termination_reason==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.termination_reason==QAPLET_MEMORY_LIMIT && !retire(r));
  return 0;
}
static int attached(void){
  /* The OS fixture supplies an actual synchronous regular-file stdout. C
   * tmpfile/dup2 is not a promise about the native Windows standard route. */
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.stdio[1]=QAPLET_NODE_STDIO_ATTACH;
  qaplet_runtime *r=NULL;char *b=NULL;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !copied(r,1,&b));
  CHECK(strstr(b,"\"configured\":\"attach\",\"attached\":true,\"kind\":2") && strstr(b,"\"node_stream_api\":false"));free(b);
  CHECK(!retire(r));puts("M3 actual inherited file attachment and Host output survive close: pass");return 0;
}
static qaplet_code during_drive(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;
  char *b=NULL;foreign f={r,0};pthread_t thread;
  if(copied(r,1,&b))return QAPLET_HOST_ERROR;
  free(b);
  if(pthread_create(&thread,NULL,query,&f) || pthread_join(thread,NULL) || !f.ok)return QAPLET_HOST_ERROR;
  ++*(unsigned *)opaque;return QAPLET_OK;
}
static int live_query(const char *fixture){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  unsigned calls=0;qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;
  e.name="query";e.name_length=5;e.kind=QAPLET_HOST_FUNCTION;e.function=during_drive;e.userdata=&calls;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:capabilities";m.name_length=17;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  char *path=malloc(strlen(fixture)+64);CHECK(path);strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,"node-builtin-host-query.mjs");
  qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_OK);free(path);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&d,NULL)==QAPLET_OK && calls==1 && !retire(r));
  return 0;
}
int sdk_m3_capabilities(const char *fixture){
  (void)fixture;char *s=NULL,*b=NULL;CHECK(!copied(NULL,0,&s));
  CHECK(strstr(s,"\"registered\":true") && strstr(s,"\"engine\":\"QuickJS\"") && strstr(s,"node:module"));
  qaplet_result out=QAPLET_RESULT_INIT;out.abi_version++;
  CHECK(qaplet_get_capabilities(&out,NULL)==QAPLET_ABI_MISMATCH);
  out=(qaplet_result)QAPLET_RESULT_INIT;out.struct_size--;
  CHECK(qaplet_get_capabilities(&out,NULL)==QAPLET_ABI_MISMATCH);
  out=(qaplet_result)QAPLET_RESULT_INIT;out.capacity=1;
  CHECK(qaplet_get_capabilities(&out,NULL)==QAPLET_INVALID_ARGUMENT);
  qaplet_diagnostic bad=QAPLET_DIAGNOSTIC_INIT;bad.abi_version++;
  CHECK(qaplet_get_capabilities(NULL,&bad)==QAPLET_ABI_MISMATCH);
  char diagnostic_bytes[2];qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message=diagnostic_bytes;diagnostic.capacity=sizeof(diagnostic_bytes);
  out=(qaplet_result)QAPLET_RESULT_INIT;
  CHECK(qaplet_get_capabilities(&out,&diagnostic)==QAPLET_BUFFER_TOO_SMALL && diagnostic.code==QAPLET_BUFFER_TOO_SMALL &&
      diagnostic.length>1 && (diagnostic.flags&QAPLET_DIAGNOSTIC_TRUNCATED) && !diagnostic_bytes[1]);
  struct {qaplet_result value;uint64_t tail;} extended={QAPLET_RESULT_INIT,0};extended.value.struct_size=sizeof(extended);
  CHECK(qaplet_get_capabilities(&extended.value,NULL)==QAPLET_BUFFER_TOO_SMALL);
  extended.tail=1;CHECK(qaplet_get_capabilities(&extended.value,NULL)==QAPLET_ABI_MISMATCH);
  CHECK(qaplet_get_instance_capabilities(NULL,&out,NULL)==QAPLET_INVALID_ARGUMENT);
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !copied(r,1,&b));
  CHECK(strstr(b,"\"mode\":\"node\"") && strstr(b,"\"configured\":\"ignore\",\"attached\":false"));free(b);
  foreign f={r,0};pthread_t thread;CHECK(!pthread_create(&thread,NULL,query,&f) && !pthread_join(thread,NULL) && f.ok);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && !copied(r,1,&b));free(b);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && !copied(r,1,&b));
  CHECK(strstr(b,"\"lifecycle\":4") && strstr(b,"\"native_state\":2"));free(b);
  f.ok=0;CHECK(!pthread_create(&thread,NULL,query,&f) && !pthread_join(thread,NULL) && f.ok);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_OK);
  qaplet_config legacy=QAPLET_CONFIG_INIT;
  CHECK(qaplet_create(&legacy,&r,NULL)==QAPLET_OK && !copied(r,1,&b));
  CHECK(strstr(b,"\"mode\":\"legacy\"") && strstr(b,"\"configured\":\"unset\""));free(b);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_destroy(r,NULL)==QAPLET_OK);
  if(fixture)CHECK(!budgets(fixture) && !live_query(fixture));
  free(s);puts("M3 copied static/instance capabilities and truthful Node module discovery: pass");return 0;
}
#ifdef SDK_STANDALONE
int main(int argc,char **argv){return argc==2 && !strcmp(argv[1],"--attached") ? attached() : sdk_m3_capabilities(argc>1 ? argv[1] : NULL);}
#endif
