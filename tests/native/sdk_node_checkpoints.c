/* SPDX-License-Identifier: MIT */
/* External consumer: delivered public header/archive only. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sched.h>
#include <fcntl.h>
#include <sys/stat.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"checkpoint line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {pthread_mutex_t mutex;pthread_cond_t condition;int entered,released,exited,valid,cancelled;} gate;
typedef struct {char trace[4096];size_t used;unsigned marks,turns,reentries,work,work_ticks;uint64_t held_native;int bad;} observation;
static qaplet_code work(qaplet_work_context *c,const void *data,size_t n,qaplet_work_output *o,void *opaque){
 gate *g=opaque;if(g){pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);g->valid=n==1&&*(const unsigned char *)data==17&&o->capacity>=1;g->cancelled=qaplet_work_cancelled(c);g->exited=1;pthread_cond_broadcast(&g->condition);pthread_mutex_unlock(&g->mutex);if(!g->valid)return QAPLET_HOST_ERROR;}
 else if(n!=1||*(const unsigned char *)data!=17||o->capacity<1)return QAPLET_HOST_ERROR;
 *(unsigned char *)o->data=42;o->length=1;return QAPLET_OK;
}
static qaplet_code mark(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *args,void *opaque){
 (void)call;observation *s=opaque;if(argc!=1||args[0].type!=QAPLET_VALUE_STRING||args[0].length>64||s->used+args[0].length+2>=sizeof(s->trace))return QAPLET_HOST_ERROR;
 if(s->used)s->trace[s->used++]=',';memcpy(s->trace+s->used,args[0].data,args[0].length);s->used+=args[0].length;s->trace[s->used]=0;++s->marks;
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
 if(qaplet_get_snapshot(r,&core,NULL)||core.lifecycle!=QAPLET_OPEN||core.termination_reason||qaplet_pump(r,&p,NULL)!=QAPLET_BUSY||qaplet_run_once(r,0,&d,NULL)!=QAPLET_BUSY||qaplet_close(r,NULL)!=QAPLET_BUSY)s->bad=1;else ++s->reentries;
 if(args[0].length==4&&!memcmp(args[0].data,"work",4)){qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;if(qaplet_get_work_snapshot(r,&w,NULL)||w.pending_handoffs!=1||w.operations!=1)s->bad=1;++s->work;}
 if(args[0].length==10&&!memcmp(args[0].data,"work-tick",9)){qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;if(qaplet_get_work_snapshot(r,&w,NULL)||w.pending_handoffs!=1||w.operations!=1)s->bad=1;++s->work_ticks;}
 if(args[0].length==7&&!memcmp(args[0].data,"limited",7))s->held_native=core.native_current_bytes;
 return s->bad ? QAPLET_HOST_ERROR : QAPLET_OK;
}
static qaplet_code turn(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *args,void *opaque){
 (void)r;(void)call;(void)n;(void)args;observation *s=opaque;++s->turns;if(strcmp(s->trace,"root"))s->bad=1;return s->bad?QAPLET_HOST_ERROR:QAPLET_OK;
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *args,void *opaque){(void)call;(void)n;(void)args;(void)opaque;return qaplet_request_stop(r,NULL);}
static int register_host(qaplet_runtime *r,observation *s,gate *g,int native_work){
 qaplet_host_export e[3]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};const char *names[]={"mark","turn","stop"};qaplet_host_function functions[]={mark,turn,stop};
 for(unsigned i=0;i<3;++i){e[i].name=names[i];e[i].name_length=strlen(names[i]);e[i].kind=QAPLET_HOST_FUNCTION;e[i].function=functions[i];e[i].userdata=s;}
 qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:checkpoints";m.name_length=16;m.exports=e;m.export_count=3;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
 if(native_work){qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name=g?"held":"echo";h.name_length=4;h.function=work;h.userdata=g;h.input_bytes=h.output_bytes=1;CHECK(qaplet_register_work_handler(r,&h,NULL)==QAPLET_OK);}return 0;
}
static qaplet_m3_config config(unsigned quota){qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.base.limits.pump_jobs=quota;c.base.limits.pump_events=1;c.base.limits.event_queue_slots=2;c.base.limits.event_payload_bytes=1;c.native.limits.pump_io_bytes=17;return c;}
static int finish(qaplet_runtime *r){qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_close(r,NULL)==QAPLET_OK);CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&!s.engine_current_bytes);CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;}
static qaplet_code advance(qaplet_runtime *r,qaplet_progress *p,unsigned i){if(i%2)return qaplet_pump(r,p,NULL);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_code code=qaplet_run_once(r,0,&d,NULL);p->phase=d.phase;p->code=code;return code;}
static int quota_case(const char *file,unsigned quota){
 qaplet_runtime *r=NULL;qaplet_m3_config c=config(quota);observation s={0};CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,NULL,0));qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(qaplet_run_entry(r,file,strlen(file),&p,NULL)==QAPLET_OK&&p.phase==QAPLET_PHASE_PENDING);
 CHECK(qaplet_post_event(r,1,0,"A",1,NULL)==QAPLET_OK&&qaplet_post_event(r,2,0,"B",1,NULL)==QAPLET_OK&&qaplet_post_event(r,3,0,NULL,0,NULL)==QAPLET_QUEUE_FULL);
 qaplet_code code=QAPLET_OK;unsigned i;for(i=0;i<1024&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);
 const char *expected="root,host-return,job,microtask,job-job,tick,job-tick,tick2,tick-job,event1,event-tick1,event-job1,event-micro1,event2,event-tick2,event-job2,event-micro2,root-end";
 if(strcmp(s.trace,expected))fprintf(stderr,"trace: %s\n",s.trace);CHECK(!code&&i<1024&&p.phase==QAPLET_PHASE_DONE&&!strcmp(s.trace,expected)&&s.turns==1&&s.reentries==s.marks&&!s.bad);CHECK(!finish(r));return 0;
}
static int dispatch_case(const char *file,int exact,int overflow){
 qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.base.limits.execution_dispatches=exact?(overflow?2:3):19;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);unsigned i;for(i=0;i<1024&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);CHECK(i<1024&&code==((!exact||overflow)?QAPLET_DISPATCH_LIMIT:QAPLET_OK));qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&s.execution_dispatches==c.base.limits.execution_dispatches);
 if(!exact||overflow){CHECK(s.lifecycle==QAPLET_FAILED&&s.termination_reason==QAPLET_DISPATCH_LIMIT);CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK&&qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&s.termination_reason==QAPLET_DISPATCH_LIMIT);}CHECK(!finish(r));return 0;
}
static int delivery_case(const char *file){qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.base.limits.execution_dispatches=19;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);for(unsigned i=0;i<64&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;CHECK(!code&&p.phase==QAPLET_PHASE_DONE&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK&&app.root_settled&&qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_OK);for(unsigned i=0;i<128&&!code;++i)code=advance(r,&p,i);qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(code==QAPLET_DISPATCH_LIMIT&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.execution_dispatches==19&&core.lifecycle==QAPLET_FAILED&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK&&app.root_settled);CHECK(!finish(r));return 0;}
static int held_case(const char *file,int ordinary){
 gate g={PTHREAD_MUTEX_INITIALIZER,PTHREAD_COND_INITIALIZER,0,0,0,0,0};observation s={0};qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.native.limits.operations=1;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,&g,1));qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(qaplet_run_entry(r,file,strlen(file),&p,NULL)==QAPLET_OK);
 pthread_mutex_lock(&g.mutex);while(!g.entered)pthread_cond_wait(&g.condition,&g.mutex);pthread_mutex_unlock(&g.mutex);
 CHECK(qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_OK&&qaplet_post_event(r,2,0,NULL,0,NULL)==QAPLET_OK&&qaplet_post_event(r,3,0,NULL,0,NULL)==QAPLET_QUEUE_FULL);
 qaplet_code code=QAPLET_OK;for(unsigned i=0;i<64&&!code;++i)code=advance(r,&p,i);CHECK(code==(ordinary?QAPLET_JS_EXCEPTION:QAPLET_EXECUTION_STOPPED)&&!s.marks);qaplet_m3_snapshot application=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&application,NULL)==QAPLET_OK&&!application.root_settled&&(!ordinary||application.application_reason==QAPLET_APP_REASON_EXCEPTION));CHECK(qaplet_close(r,NULL)==QAPLET_OK&&!s.marks);qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_get_m2_snapshot(r,&native,NULL)==QAPLET_OK&&native.native_state==QAPLET_NATIVE_CLEANING&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&!core.engine_current_bytes&&core.termination_reason==(ordinary?QAPLET_OK:QAPLET_EXECUTION_STOPPED));
 CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK&&d.reason!=QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_BUSY);pthread_mutex_lock(&g.mutex);CHECK(!g.exited);g.released=1;pthread_cond_broadcast(&g.condition);pthread_mutex_unlock(&g.mutex);
 CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_OK);CHECK(g.exited&&g.valid&&g.cancelled&&!s.marks);pthread_cond_destroy(&g.condition);pthread_mutex_destroy(&g.mutex);return 0;
}
static int reuse_case(const char *file,int limited){
 observation s={0};qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.native.limits.operations=1;if(limited)c.base.limits.execution_dispatches=16;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,NULL,1));qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);uint64_t previous=0;unsigned completed=0;
 for(unsigned round=0;round<6&&!code;++round){CHECK(qaplet_post_event(r,round,0,NULL,0,NULL)==QAPLET_OK);unsigned before=s.work_ticks;for(unsigned i=0;i<10000&&!code;++i){code=advance(r,&p,i);qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;CHECK(qaplet_get_work_snapshot(r,&w,NULL)==QAPLET_OK);if(s.work_ticks>=before+2&&!w.operations&&!w.pending_handoffs){++completed;break;}sched_yield();if(i==9999)CHECK(0);}
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.execution_dispatches>previous&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK);previous=core.execution_dispatches;if(!code)CHECK(!app.root_settled&&p.phase==QAPLET_PHASE_PENDING);
 }
 CHECK(!s.bad&&s.work_ticks>0);CHECK(limited?code==QAPLET_DISPATCH_LIMIT&&completed<6:!code&&completed==6);CHECK(!finish(r));return 0;
}
static int native_case(const char *file){
 observation s={0};qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.base.limits.native_storage_bytes=131072;c.native.limits.timers=1;c.native.limits.keepalive_tokens=1;c.native.limits.operations=1;c.native.limits.native_handles=8;c.native.limits.operation_data_bytes=4096;c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=4096;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,NULL,0));qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);qaplet_snapshot held=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&held,NULL)==QAPLET_OK);s.held_native=held.native_current_bytes;for(unsigned i=0;i<10000&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(!code&&p.phase==QAPLET_PHASE_DONE&&!strcmp(s.trace,"quota-drained,recovered")&&!s.bad&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason&&core.native_current_bytes<s.held_native);CHECK(!finish(r));return 0;
}
static int io_case(const char *file){
 observation s={0};qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.stdio[1]=QAPLET_NODE_STDIO_ATTACH;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,NULL,0));qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);unsigned i;for(i=0;i<20000&&!code&&p.phase==QAPLET_PHASE_PENDING;++i){qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&d,NULL);p.phase=d.phase;}CHECK(!code&&i>2&&i<20000&&p.phase==QAPLET_PHASE_DONE&&!strcmp(s.trace,"io,io-job,io-tick")&&!s.bad);qaplet_io_snapshot io=QAPLET_IO_SNAPSHOT_INIT;CHECK(qaplet_get_io_snapshot(r,&io,NULL)==QAPLET_OK&&io.transferred_bytes==65536&&!io.pending_handoffs);CHECK(!finish(r)&&fcntl(1,F_GETFD)>=0);
 /* Native Win32 writes and Host CRT FILE maintain separate cursor views.
  * Verify the actual full file and surviving Host handle, then explicitly
  * synchronize Host stdio before its own final status write. */
 struct stat status;CHECK(!fstat(1,&status)&&status.st_size==65536&&!fseek(stdout,0,SEEK_END));return 0;
}
static int exception_case(const char *file,int rejection){
 observation s={0};qaplet_m3_config c=config(1);qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!register_host(r,&s,NULL,0));qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);if(!rejection)CHECK(qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_OK);for(unsigned i=0;i<128&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK);
 CHECK(rejection ? !code&&!strcmp(s.trace,"handled,tail")&&!s.bad : code==QAPLET_JS_EXCEPTION&&!s.marks&&!app.root_settled&&app.application==QAPLET_APP_FINISHED&&app.application_reason==QAPLET_APP_REASON_EXCEPTION);
 if(!rejection)CHECK(qaplet_pump(r,&p,NULL)==QAPLET_BAD_STATE&&!s.marks&&qaplet_post_event(r,2,0,NULL,0,NULL)==QAPLET_BAD_STATE);
 qaplet_runtime *other=NULL;qaplet_config old=QAPLET_CONFIG_INIT;CHECK(qaplet_create(&old,&other,NULL)==QAPLET_OK&&qaplet_eval(other,"6*7",3,&p,NULL)==QAPLET_OK);qaplet_result value=QAPLET_RESULT_INIT;CHECK(qaplet_get_result(other,&value,NULL)==QAPLET_OK&&value.type==QAPLET_VALUE_DOUBLE&&value.number==42&&qaplet_close(other,NULL)==QAPLET_OK&&qaplet_destroy(other,NULL)==QAPLET_OK);CHECK(!finish(r));return 0;
}
static int cjs_root_case(const char *file,int rejected){qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,NULL);for(unsigned i=0;i<128&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=advance(r,&p,i);CHECK(code==(rejected?QAPLET_JS_EXCEPTION:QAPLET_OK)&&p.phase==QAPLET_PHASE_DONE);qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK&&app.root_settled&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason);if(rejected)CHECK(app.application==QAPLET_APP_FINISHED&&app.application_reason==QAPLET_APP_REASON_EXCEPTION);else CHECK(qaplet_run_once(r,0,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_IDLE);CHECK(!finish(r));return 0;}
static int limits_case(void){qaplet_runtime *r=NULL;qaplet_m3_config c=config(1);c.base.limits.pump_jobs=257;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT&&!r);c=config(1);c.base.limits.pump_events=33;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT&&!r);c=config(1);c.native.limits.pump_io_bytes=262145;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_INVALID_ARGUMENT&&!r);qaplet_config old=QAPLET_CONFIG_INIT;old.limits.pump_jobs=257;CHECK(qaplet_create(&old,&r,NULL)==QAPLET_OK&&qaplet_close(r,NULL)==QAPLET_OK&&qaplet_destroy(r,NULL)==QAPLET_OK);return 0;}
int main(int argc,char **argv){if(argc!=3)return 2;int code=!strcmp(argv[1],"quota-small")?quota_case(argv[2],1):!strcmp(argv[1],"quota-roomy")?quota_case(argv[2],256):!strcmp(argv[1],"infinite")?dispatch_case(argv[2],0,0):!strcmp(argv[1],"exact")?dispatch_case(argv[2],1,0):!strcmp(argv[1],"over-limit")?dispatch_case(argv[2],1,1):!strcmp(argv[1],"delivery-ledger")?delivery_case(argv[2]):!strcmp(argv[1],"held-stop")?held_case(argv[2],0):!strcmp(argv[1],"held-exception")?held_case(argv[2],1):!strcmp(argv[1],"reuse")?reuse_case(argv[2],0):!strcmp(argv[1],"cross-ledger")?reuse_case(argv[2],1):!strcmp(argv[1],"native-queue")?native_case(argv[2]):!strcmp(argv[1],"logical-io")?io_case(argv[2]):!strcmp(argv[1],"uncaught-tick")||!strcmp(argv[1],"uncaught-microtask")?exception_case(argv[2],0):!strcmp(argv[1],"handled-rejection")?exception_case(argv[2],1):!strcmp(argv[1],"cjs-promise-export")||!strcmp(argv[1],"cjs-handled-export")?cjs_root_case(argv[2],0):!strcmp(argv[1],"cjs-rejected-export")?cjs_root_case(argv[2],1):!strcmp(argv[1],"limits")?limits_case():2;if(!code)puts("checkpoint public C: pass");return code;}
