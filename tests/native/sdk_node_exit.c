/* SPDX-License-Identifier: MIT */
/* Sealed package consumer: public C header only. Continuation is observed as
 * retained pure-JS Uint8Array storage, never by rejecting a later Host mark. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include <errno.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"exit public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
#ifdef QAPLET_EXIT_ALLOCATOR_PROBE
static unsigned allocator_armed,allocator_refused;
void *__real_malloc(size_t);
void *__wrap_malloc(size_t size){
  if(allocator_armed && size>=1024*1024){allocator_armed=0;allocator_refused=1;return NULL;}
  return __real_malloc(size);
}
#endif
typedef struct {qaplet_runtime *other;const char *mode;uint64_t before;unsigned observed,hooks,busy,root_before,stop_joined;} state;
typedef struct {qaplet_runtime *runtime;qaplet_code result;} stop_request;
static void *stop_from_thread(void *opaque){stop_request *request=opaque;request->result=qaplet_request_stop(request->runtime,NULL);return NULL;}
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;state *s=opaque;if(!argc||argv[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
  if(argv[0].length==6&&!memcmp(argv[0].data,"before",6)){
    qaplet_snapshot snap=QAPLET_SNAPSHOT_INIT;if(qaplet_get_snapshot(r,&snap,NULL))return QAPLET_HOST_ERROR;
    qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;if(qaplet_get_m3_snapshot(r,&app,NULL))return QAPLET_HOST_ERROR;
    s->root_before=app.root_settled;s->before=snap.engine_current_bytes;++s->observed;
    if(!strcmp(s->mode,"stop"))return qaplet_request_stop(r,NULL);
    if(!strcmp(s->mode,"stop-thread")){stop_request request={r,QAPLET_HOST_ERROR};pthread_t thread;if(pthread_create(&thread,NULL,stop_from_thread,&request)||pthread_join(thread,NULL))return QAPLET_HOST_ERROR;s->stop_joined=1;return request.result;}
    if(!strcmp(s->mode,"host-deadline")){struct timespec delay={0,300000000};int slept;do{slept=nanosleep(&delay,&delay);}while(slept&&errno==EINTR);if(slept)return QAPLET_HOST_ERROR;}
#ifdef QAPLET_EXIT_ALLOCATOR_PROBE
    if(!strcmp(s->mode,"allocation"))allocator_armed=1;
#endif
  }else if(argv[0].length==4&&!memcmp(argv[0].data,"exit",4)){
    ++s->hooks;
    if(argc!=2||argv[1].type!=QAPLET_VALUE_DOUBLE||argv[1].number!=(!strcmp(s->mode,"signed")?-1:31))return QAPLET_HOST_ERROR;
    qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;if(qaplet_get_m3_snapshot(r,&app,NULL))return QAPLET_HOST_ERROR;
    s->root_before=app.root_settled;
    if(qaplet_close(r,NULL)==QAPLET_BUSY)++s->busy;
    qaplet_progress p=QAPLET_PROGRESS_INIT;
    if(qaplet_eval(r,"1",1,&p,NULL)!=QAPLET_BUSY)return QAPLET_HOST_ERROR;
    if(qaplet_eval(s->other,"globalThis.alive=(globalThis.alive||0)+1;alive",sizeof("globalThis.alive=(globalThis.alive||0)+1;alive")-1,&p,NULL))return QAPLET_HOST_ERROR;
  }else return QAPLET_HOST_ERROR;
  return QAPLET_OK;
}
static int register_host(qaplet_runtime *r,state *s){
  qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="observe";e.name_length=7;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:exit";m.name_length=9;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);return 0;
}
static int finish(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(r,2000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
typedef struct {pthread_mutex_t mutex;pthread_cond_t condition;unsigned entered,released,input_ok,executor_returned;} gate;
static qaplet_code held(qaplet_work_context *c,const void *input,size_t n,qaplet_work_output *o,void *opaque){
  (void)c;(void)o;gate *g=opaque;
  pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);
  while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);
  g->input_ok=n==1&&*(const unsigned char *)input==1;g->executor_returned=1;
  pthread_mutex_unlock(&g->mutex);return QAPLET_OK;
}
static int source_file(const char *path,const char *body,int module,const char *mode){
  FILE *f=fopen(path,"wb");CHECK(f);
  const char *prefix=module?"import {observe} from 'host:exit';\n":"import('host:exit').then(({observe})=>{\n";
  CHECK(fputs(prefix,f)>=0&&fputs("process.on('beforeExit',()=>{throw Error('beforeExit during explicit termination')});process.on('exit',code=>observe('exit',code));\n",f)>=0);
  if(!strcmp(mode,"stop")||!strcmp(mode,"stop-thread")||!strcmp(mode,"host-deadline")){
    CHECK(fputs("try{observe('before')}catch{globalThis.kept=new Uint8Array(3*1024*1024)}finally{globalThis.kept=new Uint8Array(3*1024*1024)}\n",f)>=0);
  }else CHECK(fputs("observe('before');\n",f)>=0);
  CHECK(fputs(body,f)>=0&&(module||fputs("\n});\n",f)>=0)&&!fclose(f));return 0;
}
int main(int argc,char **argv){
  CHECK(argc==3);state s={.mode=argv[1]};const char *mode=argv[1];char path[8192];
  int callback=!strcmp(mode,"event")||!strcmp(mode,"warning")||!strcmp(mode,"timer")||!strcmp(mode,"abort")||!strcmp(mode,"tick")||!strcmp(mode,"microtask");
  int module=callback||!strncmp(mode,"pending-",8)||!strcmp(mode,"tla")||!strcmp(mode,"dynamic")||!strcmp(mode,"esm")||!strcmp(mode,"close");snprintf(path,sizeof(path),"%s/entry.%s",argv[2],module?"mjs":"cjs");
  const char *allocate="globalThis.kept=new Uint8Array(3*1024*1024);";
  char body[4096];
  if(!strcmp(mode,"executor"))snprintf(body,sizeof(body),"new Promise(()=>process.exit(31));%s",allocate);
  else if(!strcmp(mode,"signed"))snprintf(body,sizeof(body),"process.exit(-1);%s",allocate);
  else if(!strcmp(mode,"then"))snprintf(body,sizeof(body),"Promise.resolve().then(()=>{(async()=>process.exit(31))();%s});",allocate);
  else if(!strcmp(mode,"await")||!strcmp(mode,"tla"))snprintf(body,sizeof(body),"%s(async()=>{await 0;(async()=>process.exit(31))();%s})();",!strcmp(mode,"tla")?"await ":"",allocate);
  else if(!strcmp(mode,"async-generator"))snprintf(body,sizeof(body),"(async function*(){process.exit(31)})().next();%s",allocate);
  else if(!strcmp(mode,"generator-await"))snprintf(body,sizeof(body),"(async function*(){await 0;(async()=>process.exit(31))();%s})().next();",allocate);
  else if(!strcmp(mode,"event"))snprintf(body,sizeof(body),"import{onEvent}from'qaplet:events';onEvent(()=>{(async()=>process.exit(31))();%s});",allocate);
  else if(!strcmp(mode,"timer"))snprintf(body,sizeof(body),"import{onEvent}from'qaplet:events';import{setImmediate}from'qaplet:timers';onEvent(()=>setImmediate(()=>{(async()=>process.exit(31))();%s}));",allocate);
  else if(!strcmp(mode,"abort"))snprintf(body,sizeof(body),"import{onEvent}from'qaplet:events';onEvent(()=>{globalThis.signal=AbortSignal.timeout(0);signal.addEventListener('abort',()=>{(async()=>process.exit(31))();%s})});",allocate);
  else if(!strcmp(mode,"warning"))snprintf(body,sizeof(body),"import{onEvent}from'qaplet:events';import{EventEmitter}from'node:events';process.removeAllListeners('warning');process.on('warning',()=>{(async()=>process.exit(31))();%s});const emitter=new EventEmitter();emitter.setMaxListeners(1);onEvent(()=>{emitter.on('x',()=>{});emitter.on('x',()=>{})});",allocate);
  else if(!strcmp(mode,"tick")||!strcmp(mode,"microtask"))snprintf(body,sizeof(body),"import{onEvent}from'qaplet:events';onEvent(()=>%s(()=>{(async()=>process.exit(31))();%s}));",!strcmp(mode,"tick")?"process.nextTick":"queueMicrotask",allocate);
  else if(!strncmp(mode,"pending-",8))snprintf(body,sizeof(body),"%s(()=>{(async()=>process.exit(31))();%s});await new Promise(()=>{});",!strcmp(mode,"pending-tick")?"process.nextTick":"queueMicrotask",allocate);
  else if(!strcmp(mode,"dynamic")){
    char child[8192];snprintf(child,sizeof(child),"%s/child.mjs",argv[2]);FILE *f=fopen(child,"wb");CHECK(f);
    CHECK(fputs("await 0;(async()=>process.exit(31))();globalThis.kept=new Uint8Array(3*1024*1024);\n",f)>=0&&!fclose(f));
    snprintf(body,sizeof(body),"await import('./child.mjs');%s",allocate);
  }
  else if(!strcmp(mode,"stop")||!strcmp(mode,"stop-thread")||!strcmp(mode,"host-deadline"))snprintf(body,sizeof(body),"try{process.exit(31)}catch{}finally{%s}%s",allocate,allocate);
  else if(!strcmp(mode,"allocation")||!strcmp(mode,"heap"))snprintf(body,sizeof(body),"try{globalThis.attempt=new Uint8Array(%u*1024*1024)}catch{}finally{%s}process.exit(31);",!strcmp(mode,"heap")?32:4,allocate);
  else if(!strcmp(mode,"close"))snprintf(body,sizeof(body),"await new Promise(()=>{});");
  else if(!strcmp(mode,"sync"))snprintf(body,sizeof(body),"try{process.exit(31)}catch{%s}finally{%s}%s",allocate,allocate,allocate);
  else snprintf(body,sizeof(body),"(async()=>process.exit(31))();%s",allocate);
  CHECK(!source_file(path,body,module,mode));
  qaplet_config other=QAPLET_CONFIG_INIT;qaplet_m2_config other_native=QAPLET_M2_CONFIG_INIT;CHECK(qaplet_create_m2(&other,&other_native,&s.other,NULL)==QAPLET_OK);
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(!strcmp(mode,"heap"))c.base.limits.engine_heap_bytes=12*1024*1024;
  if(!strcmp(mode,"host-deadline"))c.base.limits.execution_timeout_ms=200;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s));
  gate g={.mutex=PTHREAD_MUTEX_INITIALIZER,.condition=PTHREAD_COND_INITIALIZER};
  if(!strcmp(mode,"held")){
    qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name="held";h.name_length=4;h.function=held;h.userdata=&g;h.input_bytes=h.output_bytes=1;
    qaplet_work_task t=QAPLET_WORK_TASK_INIT;unsigned char input=1;
    CHECK(qaplet_register_work_handler(r,&h,NULL)==QAPLET_OK&&qaplet_work_submit(r,"held",4,&input,1,&t,NULL)==QAPLET_OK);
    pthread_mutex_lock(&g.mutex);while(!g.entered)pthread_cond_wait(&g.condition,&g.mutex);pthread_mutex_unlock(&g.mutex);
  }
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,path,strlen(path),&p,NULL);
  for(unsigned i=0;!code&&p.phase==QAPLET_PHASE_PENDING&&i<20;++i)code=qaplet_pump(r,&p,NULL);
  if(callback){
    qaplet_m3_snapshot settled=QAPLET_M3_SNAPSHOT_INIT;
    CHECK(!code&&qaplet_get_m3_snapshot(r,&settled,NULL)==QAPLET_OK&&settled.root_settled&&settled.application==QAPLET_APP_RUNNING);
    CHECK(qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_OK);
    /* AbortSignal.timeout(0) uses a real minimum 1ms unreferenced timer.
     * A finite Host keepalive lets the owner wait for it; terminal shutdown
     * retires the token before the ordinary close/quiescence checks below. */
    qaplet_keepalive keepalive;
    if(!strcmp(mode,"abort"))CHECK(qaplet_keepalive_create(r,&keepalive,NULL)==QAPLET_OK);
    for(unsigned i=0;!code&&i<20;++i){
      if(!strcmp(mode,"abort")){qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);}
      else code=qaplet_pump(r,&p,NULL);
      CHECK(qaplet_get_m3_snapshot(r,&settled,NULL)==QAPLET_OK);
      if(settled.application==QAPLET_APP_FINISHED)break;
    }
  }
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK&&s.observed==1);
  int stopping=!strcmp(mode,"stop")||!strcmp(mode,"stop-thread");
  int fatal=stopping||!strcmp(mode,"host-deadline")||!strcmp(mode,"heap")||!strcmp(mode,"allocation"),closing=!strcmp(mode,"close");
  if(fatal){
    qaplet_code expected=stopping?QAPLET_EXECUTION_STOPPED:!strcmp(mode,"host-deadline")?QAPLET_DEADLINE_EXCEEDED:QAPLET_MEMORY_LIMIT;
    CHECK(code==expected&&core.termination_reason==expected&&!s.hooks);
    CHECK(core.lifecycle==(stopping?QAPLET_STOPPED:QAPLET_FAILED));
    CHECK(app.application==QAPLET_APP_FINISHED&&app.application_reason==(stopping?QAPLET_APP_REASON_STOP:QAPLET_APP_REASON_CORE_FAILURE)&&!app.root_settled&&app.root_settled==s.root_before);
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK);qaplet_snapshot after=QAPLET_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(r,&after,NULL)==QAPLET_OK&&after.termination_reason==expected);
#ifdef QAPLET_EXIT_ALLOCATOR_PROBE
    if(!strcmp(mode,"allocation"))CHECK(allocator_refused==1);
#endif
  }else if(closing)CHECK(!code&&!s.hooks&&p.phase==QAPLET_PHASE_PENDING&&app.application==QAPLET_APP_RUNNING&&!s.root_before&&!app.root_settled);
  else CHECK(code==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason&&app.application==QAPLET_APP_FINISHED&&app.application_reason==QAPLET_APP_REASON_EXIT&&app.exit_code==(!strcmp(mode,"signed")?-1:31)&&app.root_settled==(unsigned)callback&&app.root_settled==s.root_before&&s.hooks==1&&s.busy==1);
  if(!strcmp(mode,"stop-thread"))CHECK(s.stop_joined);
  if(!strncmp(mode,"pending-",8))CHECK(!s.root_before&&!app.root_settled);
  if(!closing){
    qaplet_progress denied=QAPLET_PROGRESS_INIT;
    CHECK(qaplet_run_entry(r,path,strlen(path),&denied,NULL)==QAPLET_BAD_STATE);
    CHECK(qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_BAD_STATE);
    if(!fatal)CHECK(qaplet_pump(r,&denied,NULL)==QAPLET_BAD_STATE);
  }
  /* A 3 MiB global backing is an observable pure-JS effect. The threshold is
   * storage capacity, not an engine object layout or allocation count. */
  int64_t delta=(int64_t)core.engine_current_bytes-(int64_t)s.before;
  if(delta>=1024*1024)fprintf(stderr,"pure-JS retained storage: before=%llu after=%llu delta=%lld\n",(unsigned long long)s.before,(unsigned long long)core.engine_current_bytes,(long long)delta);
  CHECK(delta<1024*1024);
  if(!strcmp(mode,"held")){
    qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;
    CHECK(qaplet_get_work_snapshot(r,&w,NULL)==QAPLET_OK&&w.operations==1&&w.running==1&&w.data_bytes>0);
    CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_WAIT_TIMEOUT&&qaplet_destroy(r,NULL)==QAPLET_BUSY);
    qaplet_snapshot closed=QAPLET_SNAPSHOT_INIT;qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(r,&closed,NULL)==QAPLET_OK&&closed.lifecycle==QAPLET_CLOSED&&!closed.engine_current_bytes);
    CHECK(qaplet_get_work_snapshot(r,&w,NULL)==QAPLET_OK&&w.running==1&&w.operations==1&&w.data_bytes>0);
    CHECK(qaplet_get_m2_snapshot(r,&native,NULL)==QAPLET_OK&&native.native_state==QAPLET_NATIVE_CLEANING&&!g.executor_returned);
    CHECK(qaplet_quiesce(r,5,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_WAIT_TIMEOUT);
    pthread_mutex_lock(&g.mutex);g.released=1;pthread_cond_broadcast(&g.condition);pthread_mutex_unlock(&g.mutex);
  }
  CHECK(!finish(r));
  CHECK(s.hooks==(unsigned)(!fatal&&!closing));
  if(!strcmp(mode,"held"))CHECK(g.input_ok&&g.executor_returned);
  qaplet_progress survived=QAPLET_PROGRESS_INIT;
  const char *expression="globalThis.alive=(globalThis.alive||0)+1;alive";
  CHECK(qaplet_eval(s.other,expression,strlen(expression),&survived,NULL)==QAPLET_OK);
  qaplet_result result=QAPLET_RESULT_INIT;CHECK(qaplet_get_result(s.other,&result,NULL)==QAPLET_OK&&result.type==QAPLET_VALUE_DOUBLE&&result.number==(fatal||closing?1:2));
  CHECK(!finish(s.other)&&!pthread_cond_destroy(&g.condition)&&!pthread_mutex_destroy(&g.mutex));
  unsigned refused=0;
#ifdef QAPLET_EXIT_ALLOCATOR_PROBE
  refused=allocator_refused;
#endif
  printf("{\"mode\":\"%s\",\"engine_bytes_after_drive_minus_pre_exit\":%lld,\"exit_hooks\":%u,\"core_reason\":%u,\"application_reason_before_close\":%u,\"application_exit_code\":%d,\"root_before_terminal\":%u,\"root_after_terminal\":%u,\"external_stop_joined\":%s,\"actual_allocator_null\":%s,\"host_and_second_runtime_alive\":true,\"native_quiescent_after_actual_release\":true}\n",mode,(long long)delta,s.hooks,core.termination_reason,app.application_reason,app.exit_code,s.root_before,app.root_settled,s.stop_joined?"true":"false",refused?"true":"false");
  return 0;
}
