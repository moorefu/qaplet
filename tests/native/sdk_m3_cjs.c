/* SPDX-License-Identifier: MIT */
/* Package-only public C seam; filesystem mutation uses an explicit Host. */
#include "qaplet.h"
#include "sdk_temp.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
#include <sys/stat.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"CJS contract line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {char directory[4096];unsigned calls;int stopped,scanned;} fixture_state;
static qaplet_m3_config config(void){qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;}
static uint64_t field(const char *json,const char *name){char key[80];snprintf(key,sizeof(key),"\"%s\":",name);const char *p=strstr(json,key);return p ? strtoull(p+strlen(key),NULL,10) : UINT64_MAX;}
static uint64_t resolver_bytes(qaplet_runtime *r){
  qaplet_result out=QAPLET_RESULT_INIT;if(qaplet_get_instance_capabilities(r,&out,NULL)!=QAPLET_BUFFER_TOO_SMALL)return UINT64_MAX;
  char *bytes=malloc(out.length+1);if(!bytes)return UINT64_MAX;out.buffer=bytes;out.capacity=out.length;
  uint64_t value=UINT64_MAX;if(qaplet_get_instance_capabilities(r,&out,NULL)==QAPLET_OK){bytes[out.length]=0;const char *json=strstr(bytes,"\"cjs_exact_file_resolver\":");if(json)value=field(json,"current_bytes");}free(bytes);return value;
}
static int query_aliases(qaplet_runtime *r,int closed){
  qaplet_result out=QAPLET_RESULT_INIT;CHECK(qaplet_get_instance_capabilities(r,&out,NULL)==QAPLET_BUFFER_TOO_SMALL && out.length);
  char *bytes=malloc(out.length+1);CHECK(bytes);memset(bytes,'!',out.length+1);out.buffer=bytes;out.capacity=out.length-1;
  CHECK(qaplet_get_instance_capabilities(r,&out,NULL)==QAPLET_BUFFER_TOO_SMALL && bytes[0]=='!');out.capacity=out.length;
  CHECK(qaplet_get_instance_capabilities(r,&out,NULL)==QAPLET_OK && bytes[out.length]=='!');bytes[out.length]=0;
  const char *json=strstr(bytes,"\"cjs_exact_file_resolver\":");CHECK(json);
  uint64_t count=field(json,"current_entries"),peak=field(json,"peak_entries"),current=field(json,"current_bytes"),high=field(json,"peak_bytes");
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;CHECK(qaplet_get_node_resource_limits(r,&limits,NULL)==QAPLET_OK);
  CHECK(count<=peak && peak<=limits.resolver_entries && current<=high && high<=limits.resolver_bytes);
  CHECK(field(json,"entries_limit")==limits.resolver_entries && field(json,"bytes_limit")==limits.resolver_bytes);
  if(closed)CHECK(!count && !current);free(bytes);return 0;
}
typedef struct {qaplet_runtime *runtime;int passed;} query_state;
static void *foreign_query(void *opaque){query_state *s=opaque;s->passed=!query_aliases(s->runtime,0);return NULL;}
static int write_file(const char *directory,const char *name,const char *source){char path[8192];snprintf(path,sizeof(path),"%s/%s",directory,name);FILE *f=fopen(path,"wb");if(!f)return -1;size_t length=strlen(source);int bad=fwrite(source,1,length,f)!=length;return fclose(f) || bad ? -1 : 0;}
static int finish(qaplet_runtime *r){
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && !s.module_count && !s.source_cache_bytes && !s.engine_current_bytes);
  CHECK(!query_aliases(r,1));query_state q={r,0};pthread_t thread;CHECK(!pthread_create(&thread,NULL,foreign_query,&q) && !pthread_join(thread,NULL) && q.passed);
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static qaplet_code host(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  fixture_state *s=opaque;if(argc!=1 || argv[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
  const char *word=argv[0].data;size_t length=argv[0].length;
  qaplet_value v=QAPLET_VALUE_INIT;v.type=QAPLET_VALUE_UINT64;
  if(length==6 && !memcmp(word,"repair",6)){
    if(write_file(s->directory,"repair.cjs","module.exports=42;\n"))return QAPLET_HOST_ERROR;
    if(write_file(s->directory,"syntax.cjs","module.exports=44;\n"))return QAPLET_HOST_ERROR;
    ++s->calls;
  }else if(length==6 && !memcmp(word,"create",6)){
    if(write_file(s->directory,"missing.cjs","module.exports=43;\n"))return QAPLET_HOST_ERROR;
    ++s->calls;
  }else if(length==6 && !memcmp(word,"unlink",6)){
    char path[8192];snprintf(path,sizeof(path),"%s/repair.cjs",s->directory);if(unlink(path))return QAPLET_HOST_ERROR;++s->calls;
  }else if(length==4 && !memcmp(word,"stop",4)){s->stopped=1;return qaplet_request_stop(r,NULL);}
  else if(length==4 && !memcmp(word,"scan",4)){s->scanned=1;}
  else {
    qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;if(qaplet_get_snapshot(r,&snapshot,NULL))return QAPLET_HOST_ERROR;
    v.unsigned_integer=length==6 && !memcmp(word,"source",6) ? snapshot.source_cache_bytes : length==6 && !memcmp(word,"native",6) ? snapshot.native_current_bytes : snapshot.module_count;
  }
  return qaplet_host_set_result(r,call,&v,NULL);
}
static int registration(qaplet_runtime *r,fixture_state *s){
  qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="act";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=host;e.userdata=s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:cjs";m.name_length=8;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);return 0;
}
static qaplet_code execute(qaplet_runtime *r,const char *path){
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  for(unsigned i=0;!code && p.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(r,&p,NULL);
  return code;
}
static int files(fixture_state *s){
  const char source[]="import('host:cjs').then(({act})=>{let a,b,syntax;try{require('./repair.cjs')}catch(e){a=e}"
    "try{require('./syntax.cjs')}catch(e){syntax=e}if(!(syntax instanceof SyntaxError))throw Error('syntax failure');"
    "if(a!=='broken')throw Error('first failure');act('repair');if(require('./repair.cjs')!==42||require('./syntax.cjs')!==44)throw Error('repaired source');"
    "try{require('./missing.cjs')}catch(e){b=e}if(b.code!=='MODULE_NOT_FOUND')throw Error('initial missing');"
    "act('create');if(require('./missing.cjs')!==43)throw Error('missing retry');"
    "const cached=module.children.find(m=>m.filename.endsWith('repair.cjs'));act('unlink');if(require('./repair.cjs')!==42)throw Error('cached unlink');"
    "delete require.cache[cached.filename];let open;try{require('./repair.cjs')}catch(e){open=e}"
    "if(open.code!=='ENOENT'||open.syscall!=='open'||open.path!==cached.filename||typeof open.errno!=='number')throw Error('deleted source open fields');act('repair');});\n";
  CHECK(!write_file(s->directory,"entry.cjs",source) && !write_file(s->directory,"repair.cjs","throw 'broken';\n") && !write_file(s->directory,"syntax.cjs","module.exports=;\n"));
  char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !registration(r,s));
  CHECK(execute(r,path)==QAPLET_OK && s->calls==4);
  query_state q={r,0};pthread_t thread;CHECK(!query_aliases(r,0) && !pthread_create(&thread,NULL,foreign_query,&q) && !pthread_join(thread,NULL) && q.passed);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_BAD_STATE && qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_OPEN && !snapshot.termination_reason);
  CHECK(!finish(r));return 0;
}
static int retention(fixture_state *s,uint64_t registered){
  const char source[]="import('host:cjs').then(({act})=>{let first=require('./held.cjs');"
    "let count=act('count'),bytes=act('source');delete require.cache[first.filename];module.children.length=0;"
    "let e;try{require('./held.cjs')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('held limit');"
    "if(act('count')!==count||act('source')!==bytes)throw Error('held ownership');first=null;"
    "const next=require('./held.cjs');if(next.runs!==2||act('count')!==count||act('source')!==bytes)throw Error('retirement and reload');});\n";
  CHECK(!write_file(s->directory,"entry.cjs",source));
  CHECK(!write_file(s->directory,"held.cjs","globalThis.heldRuns=(globalThis.heldRuns||0)+1;module.exports={filename:__filename,require,runs:globalThis.heldRuns};\n"));
  char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  qaplet_m3_config c=config();c.base.limits.module_count=registered+3; /* Host, entry, one held file. */
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !registration(r,s));
  CHECK(execute(r,path)==QAPLET_OK && !finish(r));return 0;
}
static int limits(fixture_state *s){
  const char source[]="let e;try{require('./large.cjs')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('source rejection');if(require('./small.cjs')!==42)throw Error('precheck recovery');\n";
  char large[2049];memset(large,' ',2048);large[2048]=0;
  CHECK(!write_file(s->directory,"entry.cjs",source) && !write_file(s->directory,"large.cjs",large) && !write_file(s->directory,"small.cjs","module.exports=42;\n"));
  char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  for(unsigned cache=0;cache<2;++cache){qaplet_m3_config c=config();c.base.limits.source_bytes=cache ? 4096 : 1024;c.base.limits.source_cache_bytes=cache ? 1024 : 4096;
    qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,path)==QAPLET_OK);
    qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_OPEN && !snapshot.termination_reason && snapshot.source_cache_bytes<1024 && !finish(r));}
  return 0;
}
static int termination(fixture_state *s){
  CHECK(!write_file(s->directory,"entry.cjs","import('host:cjs').then(({act})=>{try{act('stop')}catch(e){}delete require.cache[__filename];try{require('./small.cjs')}catch(e){}globalThis.afterStop=true;});\n"));
  char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !registration(r,s));
  CHECK(execute(r,path)==QAPLET_EXECUTION_STOPPED && s->stopped);
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.termination_reason==QAPLET_EXECUTION_STOPPED && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","try{for(;;){}}catch(e){}delete require.cache[__filename];try{require('./small.cjs')}catch(e){}\n"));
  c=config();c.base.limits.execution_timeout_ms=20;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,path)==QAPLET_DEADLINE_EXCEEDED);
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_FAILED && snapshot.termination_reason==QAPLET_DEADLINE_EXCEEDED && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","module.children.length=0xffffffff;try{require('./small.cjs')}catch(e){}\n"));
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,path)==QAPLET_DEADLINE_EXCEEDED);
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.termination_reason==QAPLET_DEADLINE_EXCEEDED && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","import('host:cjs').then(({act})=>{act('scan');module.parent=module;try{require('./never-created.cjs')}catch(e){}});\n"));
  /* Allow the import and scan marker to run under full-system TCG. */
  c.base.limits.execution_timeout_ms=500;
  c.base.limits.module_count=100000000;c.base.limits.engine_heap_bytes=268435456;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !registration(r,s) && execute(r,path)==QAPLET_DEADLINE_EXCEEDED && s->scanned);
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.termination_reason==QAPLET_DEADLINE_EXCEEDED && !finish(r));return 0;
}
static int native_budget(fixture_state *s){
  const char source[]="import('host:cjs').then(({act})=>{let e;for(let i=0;i<4096;i++){try{const value=require('./held.cjs');delete require.cache[value.filename]}catch(x){e=x;break}}"
    "if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('finite native metadata');"
    "module.children.length=0;if(require('./small.cjs')!==42)throw Error('native precheck recovery');});\n";
  CHECK(!write_file(s->directory,"entry.cjs",source));char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  qaplet_m3_config c=config();c.base.limits.native_storage_bytes=131072;c.base.limits.event_queue_slots=1;c.base.limits.event_payload_bytes=1;c.base.limits.module_count=8192;
  c.native.limits.operation_data_bytes=4096;c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=1024;
  c.native.limits.work_input_bytes=c.native.limits.work_output_bytes=1024;c.native.limits.keepalive_tokens=1;c.native.limits.timers=1;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !registration(r,s));
  CHECK(execute(r,path)==QAPLET_OK);qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_OPEN && !snapshot.termination_reason && snapshot.native_peak_bytes<=131072 && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","try{const a=[];for(;;)a.push(new Array(4096).fill('retained'));}catch(e){}delete require.cache[__filename];try{require('./small.cjs')}catch(e){}\n"));
  c=config();c.base.limits.engine_heap_bytes=12*1024*1024;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,path)==QAPLET_MEMORY_LIMIT);
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_FAILED && snapshot.termination_reason==QAPLET_MEMORY_LIMIT && !finish(r));return 0;
}
static int resolver_budgets(fixture_state *s){
  const char source[]="let first=require('./held.cjs');let error;try{require('./small.cjs')}catch(e){error=e}"
    "if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT')throw Error('held resolver limit');"
    "const selected=first.filename;delete require.cache[selected];module.children.length=0;first=null;"
    "let repeated;try{require('./small.cjs')}catch(e){repeated=e}"
    "if(!(repeated instanceof RangeError)||repeated.code!=='ERR_QAPLET_LIMIT')throw Error('fixed resolver admission after retirement');"
    "if(require('./held.cjs').filename!==selected)throw Error('fixed resolver identity reuse');\n";
  CHECK(!write_file(s->directory,"entry.cjs",source));char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);
  qaplet_m3_config c=config();qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;limits.resolver_entries=2;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK && execute(r,path)==QAPLET_OK);
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_OPEN && !snapshot.termination_reason && !finish(r));
  limits=(qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;limits.resolver_bytes=1;
  CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK && execute(r,path)==QAPLET_RESOURCE_LIMIT);
  snapshot=(qaplet_snapshot)QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_OPEN && !snapshot.termination_reason && !snapshot.source_cache_bytes && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","module.exports=1;\n"));
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,path)==QAPLET_OK);uint64_t root_bytes=resolver_bytes(r);CHECK(root_bytes && root_bytes<UINT64_MAX && !finish(r));
  CHECK(!write_file(s->directory,"entry.cjs","let e;try{require('./small.cjs')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('resolver bytes');if(!require('node:module').isBuiltin('module'))throw Error('byte precheck recovery');\n"));
  limits.resolver_bytes=root_bytes+1;CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK && execute(r,path)==QAPLET_OK && !finish(r));return 0;
}
typedef struct {pthread_mutex_t mutex;pthread_cond_t condition;int entered,released,exited;} native_gate;
static qaplet_code worker(qaplet_work_context *c,const void *input,size_t length,qaplet_work_output *out,void *opaque){
  (void)c;(void)input;(void)length;(void)out;native_gate *g=opaque;pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);
  while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);g->exited=1;pthread_mutex_unlock(&g->mutex);return QAPLET_OK;
}
static int retirement(const char *fixture){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  native_gate g={PTHREAD_MUTEX_INITIALIZER,PTHREAD_COND_INITIALIZER,0,0,0};
  qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name="held";h.name_length=4;h.function=worker;h.userdata=&g;h.input_bytes=h.output_bytes=1;
  qaplet_work_task task=QAPLET_WORK_TASK_INIT;CHECK(qaplet_register_work_handler(r,&h,NULL)==QAPLET_OK && qaplet_work_submit(r,"held",4,NULL,0,&task,NULL)==QAPLET_OK);
  pthread_mutex_lock(&g.mutex);while(!g.entered)pthread_cond_wait(&g.condition,&g.mutex);pthread_mutex_unlock(&g.mutex);
  CHECK(execute(r,fixture)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && !snapshot.module_count && !snapshot.source_cache_bytes && !snapshot.engine_current_bytes);
  CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK && d.reason!=QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
  pthread_mutex_lock(&g.mutex);g.released=1;pthread_cond_broadcast(&g.condition);pthread_mutex_unlock(&g.mutex);
  CHECK(qaplet_quiesce(r,2000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT && g.exited && qaplet_destroy(r,NULL)==QAPLET_OK);
  CHECK(!pthread_cond_destroy(&g.condition) && !pthread_mutex_destroy(&g.mutex));return 0;
}
int sdk_m3_cjs(const char *fixture){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK && !finish(r));
  uint64_t registered=snapshot.module_count;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,fixture)==QAPLET_OK && !finish(r) && !retirement(fixture));
  c.base.limits.engine_heap_bytes=12*1024*1024;
  uint64_t warmup=0;
  for(unsigned i=0;i<1024;++i){
    CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && execute(r,fixture)==QAPLET_OK && qaplet_get_snapshot(r,&snapshot,NULL)==QAPLET_OK);
    if(!i)warmup=snapshot.engine_current_bytes;
    CHECK(snapshot.engine_current_bytes<=warmup+4096 && !finish(r));
  }
  fixture_state state={0};int fd=sdk_temporary_file(state.directory,sizeof(state.directory),"qaplet-cjs");CHECK(fd>=0 && !close(fd) && !unlink(state.directory) && !mkdir(state.directory,0700));
  CHECK(!files(&state) && !retention(&state,registered) && !limits(&state) && !termination(&state) && !native_budget(&state) && !resolver_budgets(&state));
  const char *names[]={"entry.cjs","repair.cjs","syntax.cjs","missing.cjs","held.cjs","large.cjs","small.cjs"};
  for(size_t i=0;i<sizeof(names)/sizeof(*names);++i){char path[8192];snprintf(path,sizeof(path),"%s/%s",state.directory,names[i]);CHECK(!unlink(path));}
  CHECK(!rmdir(state.directory));
  puts("M3 CJS: wrapper, real repair/retry, cache ownership, finite limits, stop/deadline and close: pass");return 0;
}
#ifdef SDK_STANDALONE
int main(int argc,char **argv){return argc==2 ? sdk_m3_cjs(argv[1]) : 2;}
#endif
