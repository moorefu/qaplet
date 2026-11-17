/* SPDX-License-Identifier: MIT */
/* Package-only public C boundary. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <pthread.h>
#include <unistd.h>
#include <time.h>
#include <fcntl.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"M3 contract line %d: %s\n",__LINE__,#x); return 1; } } while(0)
static int path_budget(const char *fixture){
  (void)fixture;
  char cwd[4096];CHECK(getcwd(cwd,sizeof(cwd)));
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.base.cwd=cwd;c.base.cwd_length=strlen(cwd);c.limits.path_bytes=strlen(cwd);
  qaplet_runtime *r=NULL;qaplet_progress p=QAPLET_PROGRESS_INIT;
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  char *path=malloc(strlen(cwd)+2);CHECK(path);memset(path,'x',strlen(cwd)+1);path[strlen(cwd)+1]=0;
  CHECK(qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_RESOURCE_LIMIT);free(path);
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.application==QAPLET_APP_NOT_STARTED && s.lifecycle==QAPLET_OPEN);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_quiesce(r,100,&d,NULL)==QAPLET_OK && qaplet_destroy(r,NULL)==QAPLET_OK);
  return 0;
}
static int finish(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static qaplet_m3_config configuration(void){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;
}
static int copied_configuration(void){
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;
  char arg[]="value",env[]="APP=one",host[]="host",launcher[]="launcher",cwd[4096];CHECK(getcwd(cwd,sizeof(cwd)));
  qaplet_string a={arg,5},e={env,7};c.base.argv=&a;c.base.argc=1;c.base.cwd=cwd;c.base.cwd_length=strlen(cwd);
  c.env=&e;c.env_count=1;c.host_executable=(qaplet_string){host,4};c.launcher=(qaplet_string){launcher,8};
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK);
  CHECK(s.partial && s.limits.env_pairs==1024 && s.limits.env_bytes==1048576 && s.limits.path_bytes==32768);
  CHECK(s.limits.argv_items==256 && s.limits.argv_bytes==1048576 && s.argc==1 && s.env_count==1);
  CHECK(s.base_limits.engine_heap_bytes==67108864 && s.base_limits.engine_stack_bytes==1048576 && s.base_limits.native_storage_bytes==16777216);
  CHECK(s.base_limits.event_queue_slots==256 && s.base_limits.event_payload_bytes==1024 && s.base_limits.bridge_value_bytes==1048576 && s.base_limits.host_arguments==32);
  CHECK(s.native_limits.native_handles==256 && s.native_limits.reactor_registrations==256 && s.native_limits.helper_stack_bytes==1048576 && s.native_limits.worker_stack_bytes==1048576);
  memset(arg,'x',5);memset(env,'x',7);memset(host,'x',4);memset(launcher,'x',8);memset(cwd,'x',strlen(cwd));
  c.mode=QAPLET_MODE_LEGACY;c.limits.env_pairs=1;
  char bytes[4096];qaplet_result value=QAPLET_RESULT_INIT;
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_ARGV,0,&value,NULL)==QAPLET_BUFFER_TOO_SMALL && value.length==5);
  value.buffer=bytes;value.capacity=4;memset(bytes,'!',sizeof(bytes));
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_ARGV,0,&value,NULL)==QAPLET_BUFFER_TOO_SMALL && bytes[0]=='!');
  value.capacity=sizeof(bytes);
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_ARGV,0,&value,NULL)==QAPLET_OK && value.length==5 && !memcmp(bytes,"value",5));
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_ENV,0,&value,NULL)==QAPLET_OK && value.length==7 && !memcmp(bytes,"APP=one",7));
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_HOST_EXECUTABLE,0,&value,NULL)==QAPLET_OK && value.length==4 && !memcmp(bytes,"host",4));
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_LAUNCHER,0,&value,NULL)==QAPLET_OK && value.length==8 && !memcmp(bytes,"launcher",8));
  CHECK(qaplet_get_m3_string(r,QAPLET_M3_CWD,0,&value,NULL)==QAPLET_OK && value.length && bytes[0]!='x');
  CHECK(!finish(r));
  c=configuration();c.stdio[1]=QAPLET_NODE_STDIO_UNSET;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  c=configuration();c.flags=1;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  c=configuration();c.reserved[3]=1;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  c=configuration();c.limits.env_bytes=UINT64_MAX;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  c=configuration();c.env=&e;c.env_count=1;c.limits.env_bytes=2;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_RESOURCE_LIMIT && !r);
  c=configuration();c.abi_version++;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_ABI_MISMATCH && !r);
  c=configuration();c.base.limits.abi_version++;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_ABI_MISMATCH && !r);
  c=configuration();c.native.limits.struct_size--;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_ABI_MISMATCH && !r);
  struct {qaplet_m3_config c;uint64_t tail;} extended={QAPLET_M3_CONFIG_INIT,0};
  extended.c.stdio[0]=extended.c.stdio[1]=extended.c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;extended.c.struct_size=sizeof(extended);
  CHECK(qaplet_create_m3(&extended.c,&r,NULL)==QAPLET_OK && !finish(r));
  extended.tail=1;CHECK(qaplet_create_m3(&extended.c,&r,NULL)==QAPLET_ABI_MISMATCH && !r);
  c=configuration();c.base.limits.engine_heap_bytes=1;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_MEMORY_LIMIT && !r);
  c=configuration();CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && !finish(r));
  return 0;
}
typedef struct {qaplet_runtime *r;int passed;} foreign_state;
static void *foreign(void *opaque){
  foreign_state *f=opaque;qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;qaplet_result v=QAPLET_RESULT_INIT;
  f->passed=qaplet_eval(f->r,"1",1,&p,NULL)==QAPLET_WRONG_THREAD && qaplet_run(f->r,&d,NULL)==QAPLET_WRONG_THREAD &&
    qaplet_run_entry(f->r,"entry.mjs",9,&p,NULL)==QAPLET_WRONG_THREAD && qaplet_close(f->r,NULL)==QAPLET_WRONG_THREAD &&
    qaplet_get_m3_string(f->r,QAPLET_M3_CWD,0,&v,NULL)==QAPLET_WRONG_THREAD && qaplet_get_m3_snapshot(f->r,&s,NULL)==QAPLET_OK;
  return NULL;
}
static qaplet_code reentry(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  if(qaplet_eval(r,"1",1,&p,NULL)!=QAPLET_BUSY || qaplet_run(r,&d,NULL)!=QAPLET_BUSY ||
    qaplet_run_once(r,0,&d,NULL)!=QAPLET_BUSY || qaplet_pump(r,&p,NULL)!=QAPLET_BUSY ||
    qaplet_run_entry(r,"entry.mjs",9,&p,NULL)!=QAPLET_BUSY || qaplet_close(r,NULL)!=QAPLET_BUSY || qaplet_destroy(r,NULL)!=QAPLET_BUSY)return QAPLET_HOST_ERROR;
  ++*(unsigned *)opaque;return QAPLET_OK;
}
static char *sibling(const char *fixture,const char *name){
  char *path=malloc(strlen(fixture)+strlen(name)+1);if(!path)return NULL;strcpy(path,fixture);
  char *slash=strrchr(path,'/'),*back=strrchr(path,'\\');if(back && (!slash || back>slash))slash=back;
  strcpy(slash ? slash+1 : path,name);return path;
}
static int ownership(const char *fixture){
  char *path=sibling(fixture,"node-owner.mjs");CHECK(path);
  for(unsigned drive=0;drive<3;++drive){
    qaplet_m3_config c=configuration();c.base.limits.pump_jobs=1;qaplet_runtime *r=NULL;
    CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
    foreign_state f={r,0};pthread_t t;CHECK(!pthread_create(&t,NULL,foreign,&f) && !pthread_join(t,NULL) && f.passed);
    qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;unsigned calls=0;
    e.name="check";e.name_length=5;e.kind=QAPLET_HOST_FUNCTION;e.function=reentry;e.userdata=&calls;
    qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:node-owner";m.name_length=15;m.exports=&e;m.export_count=1;
    CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
    qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
    CHECK(qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_OK);
    for(unsigned i=0;i<100 && p.phase==QAPLET_PHASE_PENDING;++i){
      CHECK((drive==0 ? qaplet_pump(r,&p,NULL) : drive==1 ? qaplet_run_once(r,0,&d,NULL) : qaplet_run(r,&d,NULL))==QAPLET_OK);
      if(drive)p.phase=d.phase;
    }
    CHECK(calls==3 && p.phase==QAPLET_PHASE_DONE && !finish(r));
  }
  free(path);return 0;
}
static int active_budget(const char *fixture){
  char *path=sibling(fixture,"node-pending.mjs");CHECK(path);
  qaplet_m3_config c=configuration();c.base.limits.execution_timeout_ms=50;qaplet_runtime *r=NULL;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_OK && p.phase==QAPLET_PHASE_PENDING);
  struct timespec delay={0,100000000};nanosleep(&delay,NULL);
  CHECK(qaplet_pump(r,&p,NULL)==QAPLET_OK && p.phase==QAPLET_PHASE_PENDING);
  qaplet_keepalive token;CHECK(qaplet_keepalive_create(r,&token,NULL)==QAPLET_OK);
  CHECK(qaplet_run_once(r,100,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_WAIT_TIMEOUT);
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_OPEN && !s.termination_reason && !s.root_settled);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_run(r,&d,NULL)==QAPLET_EXECUTION_STOPPED);
  CHECK(!finish(r));free(path);return 0;
}
typedef struct {pthread_mutex_t mutex;pthread_cond_t condition;int entered,released,exited;} native_gate;
static qaplet_code held_work(qaplet_work_context *context,const void *input,size_t length,qaplet_work_output *output,void *opaque){
  (void)context;(void)input;(void)length;(void)output;native_gate *g=opaque;
  pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);
  while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);
  g->exited=1;pthread_mutex_unlock(&g->mutex);return QAPLET_OK;
}
static int physical_retirement(void){
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  native_gate g={PTHREAD_MUTEX_INITIALIZER,PTHREAD_COND_INITIALIZER,0,0,0};
  qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name="held";h.name_length=4;h.function=held_work;h.userdata=&g;h.input_bytes=1;h.output_bytes=1;
  qaplet_work_task task=QAPLET_WORK_TASK_INIT;CHECK(qaplet_register_work_handler(r,&h,NULL)==QAPLET_OK && qaplet_work_submit(r,"held",4,NULL,0,&task,NULL)==QAPLET_OK);
  pthread_mutex_lock(&g.mutex);while(!g.entered)pthread_cond_wait(&g.condition,&g.mutex);pthread_mutex_unlock(&g.mutex);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK && d.reason!=QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_CLOSED && s.native_state==QAPLET_NATIVE_CLEANING);
  qaplet_runtime *other=NULL;qaplet_config legacy=QAPLET_CONFIG_INIT;qaplet_progress p=QAPLET_PROGRESS_INIT;
  CHECK(qaplet_create(&legacy,&other,NULL)==QAPLET_OK && qaplet_eval(other,"6*7",3,&p,NULL)==QAPLET_OK);
  CHECK(qaplet_close(other,NULL)==QAPLET_OK && qaplet_destroy(other,NULL)==QAPLET_OK);
  pthread_mutex_lock(&g.mutex);g.released=1;pthread_cond_broadcast(&g.condition);pthread_mutex_unlock(&g.mutex);
  CHECK(qaplet_quiesce(r,2000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT && g.exited);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);
  CHECK(!pthread_cond_destroy(&g.condition) && !pthread_mutex_destroy(&g.mutex));return 0;
}
static int failed_start(const char *fixture){
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  const char *missing="missing-node-application-entry-03.mjs";
  CHECK(qaplet_run_entry(r,missing,strlen(missing),&p,NULL)==QAPLET_MODULE_RESOLVE);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.application==QAPLET_APP_FINISHED && s.application_reason==QAPLET_APP_REASON_EXCEPTION && s.lifecycle==QAPLET_OPEN && !s.termination_reason);
  CHECK(qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL)==QAPLET_BAD_STATE && !finish(r));
  return 0;
}
static int module_errors(const char *fixture){
  char *path=sibling(fixture,"node-limit.mjs");CHECK(path);
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;qaplet_progress p=QAPLET_PROGRESS_INIT;
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK && qaplet_run_entry(r,path,strlen(path),&p,NULL)==QAPLET_OK);
  CHECK(qaplet_run(r,&d,NULL)==QAPLET_OK && qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_OPEN && !s.termination_reason && s.root_settled);
  CHECK(!finish(r));free(path);return 0;
}
/* Executed separately with real Host routes supplied by the OS fixture. */
int sdk_m3_stdio(const char *mode){
  qaplet_m3_config c=configuration();qaplet_runtime *r=NULL;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;
  int flags[3];for(int i=0;i<3;++i)flags[i]=fcntl(i,F_GETFL);
  qaplet_code code=qaplet_create_m3(&c,&r,NULL);
  if(!strcmp(mode,"--m3-stdio-files"))CHECK(code==QAPLET_OK && r && !finish(r));
  else {CHECK(!strcmp(mode,"--m3-stdio-unsafe") && code==QAPLET_UNSUPPORTED && !r);}
  for(int i=0;i<3;++i)CHECK(fcntl(i,F_GETFL)==flags[i]);
  qaplet_config legacy=QAPLET_CONFIG_INIT;qaplet_progress p=QAPLET_PROGRESS_INIT;
  CHECK(qaplet_create(&legacy,&r,NULL)==QAPLET_OK && qaplet_eval(r,"6*7",3,&p,NULL)==QAPLET_OK);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_destroy(r,NULL)==QAPLET_OK);
  puts("M3 stdio: explicit safe mapping or rejection; unchanged Host flags and originals; rollback and fresh Runtime: pass");return 0;
}
int sdk_m3_runtime(const char *fixture) {
  CHECK(fixture);
  CHECK(!path_budget(fixture));
  CHECK(!copied_configuration());
  CHECK(!ownership(fixture));
  CHECK(!active_budget(fixture));
  CHECK(!physical_retirement());
  CHECK(!failed_start(fixture));
  CHECK(!module_errors(fixture));
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.base.limits.pump_jobs=1;
  qaplet_runtime *r=NULL;
  qaplet_progress p=QAPLET_PROGRESS_INIT;
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.mode==QAPLET_MODE_NODE && s.application==QAPLET_APP_NOT_STARTED);
  CHECK(qaplet_eval(r,"1",1,&p,NULL)==QAPLET_UNSUPPORTED);
  char message[2];qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=message;diagnostic.capacity=sizeof(message);
  CHECK(qaplet_eval(r,"1",1,&p,&diagnostic)==QAPLET_UNSUPPORTED && diagnostic.flags&QAPLET_DIAGNOSTIC_TRUNCATED && diagnostic.length>sizeof(message) && !message[1]);
  CHECK(qaplet_eval_with_base(r,"1",1,"file:///x.mjs",13,&p,NULL)==QAPLET_UNSUPPORTED);
  qaplet_execution_options bad=QAPLET_EXECUTION_OPTIONS_INIT;bad.abi_version++;
  CHECK(qaplet_eval_with_options(r,"1",1,&bad,&p,NULL)==QAPLET_ABI_MISMATCH);
  CHECK(qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL)==QAPLET_OK);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.application==QAPLET_APP_RUNNING);
  CHECK(qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL)==QAPLET_BAD_STATE);
  CHECK(qaplet_eval(r,"1",1,&p,NULL)==QAPLET_UNSUPPORTED);
  CHECK(qaplet_eval_with_options(r,"1",1,&bad,&p,NULL)==QAPLET_ABI_MISMATCH);
  CHECK(qaplet_run(r,&d,NULL)==QAPLET_OK);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.root_settled && s.lifecycle==QAPLET_OPEN);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(r,100,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_m3_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_CLOSED && s.native_state==QAPLET_NATIVE_QUIESCENT);
  CHECK(qaplet_eval(r,"1",1,&p,NULL)==QAPLET_BAD_STATE);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);
  puts("M3 explicit mode, one start, same-application drive, eval rejection and close: pass");
  return 0;
}
#ifdef SDK_STANDALONE
int main(int argc,char **argv){return argc==2 ? !strncmp(argv[1],"--m3-stdio-",11) ? sdk_m3_stdio(argv[1]) : sdk_m3_runtime(argv[1]) : 2;}
#endif
