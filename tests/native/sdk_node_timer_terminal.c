/* SPDX-License-Identifier: MIT */
/* Independent pure C probe: only supplied public header/archive; no GC API. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"timer terminal C line %d\n",__LINE__);return 2;}}while(0)
#define MIB UINT64_C(1048576)
typedef struct {unsigned fired,before,stop;uint64_t engine,backing,timers,referenced;unsigned root;} observation;
static qaplet_code mark(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){
  (void)call;observation *s=opaque;if(n!=1||a[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
  if(a[0].length==5&&!memcmp(a[0].data,"fired",5)){++s->fired;return QAPLET_OK;}
  if(a[0].length!=6||memcmp(a[0].data,"before",6)||s->before++)return QAPLET_HOST_ERROR;
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  if(qaplet_get_snapshot(r,&core,NULL)||qaplet_get_node_resource_snapshot(r,&resources,NULL)||qaplet_get_m3_snapshot(r,&app,NULL)||qaplet_get_timer_snapshot(r,&timers,NULL))return QAPLET_HOST_ERROR;
  s->engine=core.engine_current_bytes;s->backing=resources.backing_current_bytes;s->root=app.root_settled;s->timers=timers.current;s->referenced=timers.referenced;return QAPLET_OK;
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){
  (void)call;(void)n;(void)a;++((observation *)opaque)->stop;return qaplet_request_stop(r,NULL);
}
int main(int argc,char **argv){
  CHECK(argc==3);const char *mode=argv[1];int stopping=!strcmp(mode,"active-stop")||!strcmp(mode,"owned-stop"),owned=!strcmp(mode,"owned-exit")||!strcmp(mode,"owned-stop"),immediate=!strcmp(mode,"immediate-exit"),closing=!strcmp(mode,"fired-close");
  CHECK(stopping||owned||immediate||closing||!strcmp(mode,"fired-exit"));
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.native.limits.timers=4;c.base.limits.pump_jobs=1;c.base.limits.engine_heap_bytes=32*MIB;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);observation s={0};
  qaplet_host_export e[3]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  e[0].name="mark";e[0].name_length=4;e[0].kind=QAPLET_HOST_FUNCTION;e[0].function=mark;e[0].userdata=&s;
  e[1].name="stop";e[1].name_length=4;e[1].kind=QAPLET_HOST_FUNCTION;e[1].function=stop;e[1].userdata=&s;
  e[2].name="mode";e[2].name_length=4;e[2].kind=QAPLET_HOST_CONSTANT;e[2].value.type=QAPLET_VALUE_STRING;e[2].value.data=mode;e[2].value.length=strlen(mode);
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:timer-terminal";m.name_length=19;m.exports=e;m.export_count=3;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[2],strlen(argv[2]),&p,NULL);
  qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
  unsigned i;for(i=0;i<512&&!code;++i){
    CHECK(qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK);
    if((stopping||immediate)&&app.application==QAPLET_APP_FINISHED)break;
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);
    CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK);
    if(stopping||immediate){if(app.application==QAPLET_APP_FINISHED)break;}
    else if(s.fired==2&&!timers.current)break;
  }
  CHECK(i<512&&s.fired==(unsigned)((stopping||immediate)?1:2));
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK);
  if(!stopping&&!immediate){
    CHECK(!code&&resources.backing_current_bytes==(3u+(owned?2u:0u))*MIB);
    if(closing){s.engine=core.engine_current_bytes;s.backing=resources.backing_current_bytes;s.root=app.root_settled;}
    else{
      CHECK(qaplet_post_event(r,1,0,NULL,0,NULL)==QAPLET_OK);
      for(i=0;i<512&&!code;++i){qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);CHECK(qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK);if(app.application==QAPLET_APP_FINISHED)break;}
      CHECK(i<512);
    }
  }
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK&&qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK&&qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK);
  int guard=closing?code==QAPLET_OK&&app.application==QAPLET_APP_RUNNING:stopping?code==QAPLET_EXECUTION_STOPPED&&core.lifecycle==QAPLET_STOPPED&&core.termination_reason==QAPLET_EXECUTION_STOPPED&&app.application_reason==QAPLET_APP_REASON_STOP&&s.stop==1:code==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason&&app.application==QAPLET_APP_FINISHED&&app.application_reason==QAPLET_APP_REASON_EXIT&&app.exit_code==23;
  int64_t delta=(int64_t)core.engine_current_bytes-(int64_t)s.engine;
  uint64_t expected=(owned?2u:0u)*MIB,after=resources.backing_current_bytes;
  int drive_retired=!closing&&after==expected;
  int retained_for_close=closing&&after==3*MIB;
  int pure=delta<(int64_t)MIB,root_unchanged=app.root_settled==s.root;
  CHECK(!timers.current&&!timers.referenced);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_close(r,NULL)==QAPLET_OK);
  qaplet_snapshot closed=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot released=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  qaplet_timer_snapshot closed_timers=QAPLET_TIMER_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&closed,NULL)==QAPLET_OK&&closed.lifecycle==QAPLET_CLOSED&&!closed.engine_current_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r,&released,NULL)==QAPLET_OK&&!released.backing_current_bytes);
  CHECK(qaplet_get_timer_snapshot(r,&closed_timers,NULL)==QAPLET_OK&&!closed_timers.current&&!closed_timers.referenced&&!closed_timers.reserved_bytes);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK&&drive.reason==QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_OK);
  qaplet_runtime *other=NULL;qaplet_config legacy=QAPLET_CONFIG_INIT;qaplet_progress alive=QAPLET_PROGRESS_INIT;qaplet_result value=QAPLET_RESULT_INIT;
  CHECK(qaplet_create(&legacy,&other,NULL)==QAPLET_OK&&qaplet_eval(other,"6*7",3,&alive,NULL)==QAPLET_OK&&qaplet_get_result(other,&value,NULL)==QAPLET_OK&&value.type==QAPLET_VALUE_DOUBLE&&value.number==42&&qaplet_close(other,NULL)==QAPLET_OK&&qaplet_destroy(other,NULL)==QAPLET_OK);
  int passed=guard&&(closing?retained_for_close:drive_retired&&pure)&&root_unchanged;
  printf("{\"mode\":\"%s\",\"pass\":%s,\"strong_guard\":%s,\"sdk_payload_retired\":%s,\"sdk_payload_retired_after_drive\":%s,\"sdk_payload_retired_at_close\":%s,"
         "\"before_backing\":%llu,\"backing_after_drive_before_close\":%llu,\"expected_user_owned_backing\":%llu,\"engine_delta\":%lld,\"pure_js_no_continuation\":%s,"
         "\"before_timer_current\":%llu,\"before_timer_referenced\":%llu,\"after_timer_current\":%llu,\"core_reason\":%u,\"app_reason\":%u,\"root_unchanged\":%s,"
         "\"closed_engine_zero\":true,\"closed_backing_zero\":true,\"closed_timers_zero\":true,\"quiescent\":true,\"second_runtime_alive\":true}\n",
         mode,passed?"true":"false",guard?"true":"false",drive_retired||retained_for_close?"true":"false",drive_retired?"true":"false",closing?(retained_for_close?"true":"false"):"null",
         (unsigned long long)s.backing,(unsigned long long)after,(unsigned long long)expected,(long long)delta,closing?"null":pure?"true":"false",
         (unsigned long long)s.timers,(unsigned long long)s.referenced,(unsigned long long)timers.current,core.termination_reason,app.application_reason,root_unchanged?"true":"false");
  return passed?0:1;
}
