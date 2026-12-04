/* SPDX-License-Identifier: MIT */
/* Ordinary outside-source application: public header/archive and real JS only. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#include <pthread.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"Node Abort public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {pthread_t owner;unsigned calls,holds,stops,unexpected;unsigned release_at;uint64_t baseline;qaplet_timer held;} observation;
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque) {
  (void)call;observation *o=opaque;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  if(!pthread_equal(o->owner,pthread_self()) || (argc!=1 && argc!=2) || argv[0].type!=QAPLET_VALUE_DOUBLE ||
     qaplet_get_node_resource_snapshot(r,&resources,NULL)!=QAPLET_OK || qaplet_get_snapshot(r,&core,NULL)!=QAPLET_OK ||
     resources.listeners_current!=o->baseline+(uint64_t)argv[0].number || core.lifecycle!=QAPLET_OPEN || core.termination_reason){
    fprintf(stderr,"Node Abort observation: listeners=%llu expected=%g lifecycle=%u reason=%u\n",(unsigned long long)resources.listeners_current,argc ? argv[0].number : -1,core.lifecycle,core.termination_reason);return QAPLET_HOST_ERROR;
  }
  if(argc==2){qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;if(argv[1].type!=QAPLET_VALUE_DOUBLE || qaplet_get_timer_snapshot(r,&timers,NULL)!=QAPLET_OK || timers.current!=(uint64_t)argv[1].number || timers.referenced!=1)return QAPLET_HOST_ERROR;}
  ++o->calls;
  if(o->release_at && o->calls==o->release_at){if(qaplet_timer_cancel(r,&o->held,NULL)!=QAPLET_OK)return QAPLET_HOST_ERROR;++o->holds;}
  return QAPLET_OK;
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;observation *o=opaque;if(!pthread_equal(o->owner,pthread_self()))return QAPLET_HOST_ERROR;++o->stops;return qaplet_request_stop(r,NULL);
}
static qaplet_code unexpected(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)r;(void)call;(void)argc;(void)argv;++((observation *)opaque)->unexpected;return QAPLET_HOST_ERROR;
}
static void hold(qaplet_runtime *r,const qaplet_timer *timer,void *opaque){(void)r;(void)timer;observation *o=opaque;if(pthread_equal(o->owner,pthread_self()))++o->holds;}
static int finish(qaplet_runtime *r) {
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK && !resources.listeners_current && !resources.backing_current_bytes);
  CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK && !timers.current);
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && !core.engine_current_bytes && !core.module_count);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int drive_to_natural_finish(qaplet_runtime *r, qaplet_diagnostic *diagnostic) {
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code=qaplet_run(r,&drive,diagnostic);
  if(code)fprintf(stderr,"Node Abort drive code=%u %s\n",code,diagnostic->message);
  CHECK(code==QAPLET_OK);
  qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK && app.application==QAPLET_APP_FINISHED &&
        app.application_reason==QAPLET_APP_REASON_NATURAL && app.root_settled && app.exit_code==0);
  qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK && !timers.current);
  return 0;
}
int main(int argc,char **argv) {
  CHECK(argc==2 || argc==3);const char *mode=argc==3 ? argv[2] : "budget";
  int timeout=!strcmp(mode,"timeout"),signal=!strcmp(mode,"signal"),mixed=!strcmp(mode,"mixed"),closing=!strcmp(mode,"close"),stopping=!strcmp(mode,"stop"),failed=!strcmp(mode,"failed"),retention=!strcmp(mode,"retention"),defaults=!strcmp(mode,"defaults"),exception=!strcmp(mode,"exception");
  CHECK(timeout || signal || mixed || closing || stopping || failed || retention || defaults || exception || !strcmp(mode,"budget"));
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(timeout)config.native.limits.timers=2;
  if(retention)config.native.limits.timers=8;
  /* Current eager providers already require more than the old 4MiB fixture:
   * public accepted12/current factory A/B proves that refusal is pre-JS. Keep
   * a finite 12MiB profile, then force the actual engine refusal in JS. This
   * is a probe input, not a universal minimum heap or a larger product limit. */
  if(failed)config.base.limits.engine_heap_bytes=12582912;
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;limits.listeners_per_object=retention ? 8 : 2;limits.listeners=(retention ? 16 : 3)+1; /* Existing guest allowance plus the process printer. */
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&config,&limits,&r,NULL,NULL)==QAPLET_OK);
  qaplet_node_resource_snapshot baseline=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;CHECK(qaplet_get_node_resource_snapshot(r,&baseline,NULL)==QAPLET_OK && baseline.listeners_current==1);
  qaplet_runtime *second=NULL;if(defaults)CHECK(qaplet_create_m3_with_resources(&config,&limits,&second,NULL,NULL)==QAPLET_OK);
  observation second_observed={.owner=pthread_self(),.baseline=baseline.listeners_current,.held=QAPLET_TIMER_INIT};
  observation observed={.owner=pthread_self(),.baseline=baseline.listeners_current,.release_at=timeout ? 4 : retention ? 1 : 0,.held=QAPLET_TIMER_INIT};
  qaplet_host_export functions[4]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  const char *names[]={"check","stop","unexpected"};qaplet_host_function callbacks[]={observe,stop,unexpected};
  for(unsigned i=0;i<3;i++){functions[i].name=names[i];functions[i].name_length=strlen(names[i]);functions[i].kind=QAPLET_HOST_FUNCTION;functions[i].function=callbacks[i];functions[i].userdata=&observed;}
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:abort";module.name_length=10;module.exports=functions;module.export_count=4;
  functions[3].name="role";functions[3].name_length=4;functions[3].kind=QAPLET_HOST_CONSTANT;functions[3].value.type=QAPLET_VALUE_DOUBLE;functions[3].value.number=0;
  CHECK(qaplet_register_host_module(r,&module,NULL)==QAPLET_OK);
  if(defaults){for(unsigned i=0;i<3;i++)functions[i].userdata=&second_observed;functions[3].value.number=1;CHECK(qaplet_register_host_module(second,&module,NULL)==QAPLET_OK);}
  if(timeout || retention)CHECK(qaplet_timer_create(r,60000,hold,&observed,&observed.held,NULL)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;char message[1024];diagnostic.message=message;diagnostic.capacity=sizeof(message);
  qaplet_code expected=failed ? QAPLET_MEMORY_LIMIT : stopping ? QAPLET_EXECUTION_STOPPED : QAPLET_OK;
  qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&progress,&diagnostic);
  if(code!=expected)fprintf(stderr,"Node Abort entry code=%u expected=%u %s\n",code,expected,message);
  CHECK(code==expected);
  if(stopping || failed){
    qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
    CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.lifecycle==(stopping ? QAPLET_STOPPED : QAPLET_FAILED) && core.termination_reason==expected);
    CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK && !resources.listeners_current && qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK && !timers.current);
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.termination_reason==expected);
  }else if(exception){qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(progress.phase==QAPLET_PHASE_PENDING && qaplet_run(r,&d,&diagnostic)==QAPLET_JS_EXCEPTION);qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.lifecycle==QAPLET_OPEN && !core.termination_reason && qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK && app.application==QAPLET_APP_FINISHED && app.application_reason==QAPLET_APP_REASON_EXCEPTION);}
  else if(closing){CHECK(progress.phase==QAPLET_PHASE_PENDING);}
  else{CHECK(!drive_to_natural_finish(r,&diagnostic));}
  unsigned calls=exception ? 2 : timeout || defaults ? 4 : signal ? 11 : mixed ? 5 : closing || stopping || failed || retention ? 1 : 7;
  CHECK(observed.calls==calls && observed.holds==((timeout || retention) ? 1u : 0u) && observed.stops==(stopping ? 1u : 0u) && !observed.unexpected);
  qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK);
  /* In-flight registrations are observed by the fixtures. A completed Node
   * application retires them before the Host closes and destroys the Runtime. */
  if(!closing)CHECK(!resources.listeners_current);
  if(signal || defaults || exception)CHECK(resources.listeners_peak>=baseline.listeners_current+2 && resources.listeners_peak<=baseline.listeners_current+3);
  else if(!closing && !stopping && !failed && !retention && !defaults && !exception)CHECK(resources.listeners_peak==baseline.listeners_current+3);
  if(defaults){
    qaplet_progress p=QAPLET_PROGRESS_INIT;
    code=qaplet_run_entry(second,argv[1],strlen(argv[1]),&p,&diagnostic);if(code)fprintf(stderr,"Node Abort second entry code=%u %s\n",code,message);CHECK(code==QAPLET_OK);
    CHECK(!drive_to_natural_finish(second,&diagnostic) && second_observed.calls==1 && !second_observed.unexpected);
    CHECK(qaplet_get_node_resource_snapshot(second,&resources,NULL)==QAPLET_OK && !resources.listeners_current);
    CHECK(!finish(second));
  }
  CHECK(!finish(r));puts("Node Abort public resources: per-object/shared limits, intrinsic errors, owner delivery and retired cleanup: pass");return 0;
}
