/* SPDX-License-Identifier: MIT */
/* External application: public SDK header/archive only. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"node events line %d: %s\n",__LINE__,#x);return 1;}} while(0)
typedef struct {unsigned checks,marks,collections;uint64_t baseline;int warning_handles;} observation;
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;observation *o=opaque;qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  qaplet_m2_snapshot limits=QAPLET_M2_SNAPSHOT_INIT;
  qaplet_resource_snapshot native=QAPLET_RESOURCE_SNAPSHOT_INIT;
  if(argc!=1 || argv[0].type!=QAPLET_VALUE_DOUBLE || qaplet_get_node_resource_snapshot(r,&s,NULL) ||
     qaplet_get_snapshot(r,&core,NULL) || core.lifecycle!=QAPLET_OPEN || core.termination_reason ||
     s.listeners_current!=o->baseline+(uint64_t)argv[0].number || s.listeners_current>s.listeners_peak ||
     qaplet_get_m2_snapshot(r,&limits,NULL) || qaplet_get_resource_snapshot(r,&native,NULL) ||
     native.operation_data_bytes>limits.m2_limits.operation_data_bytes ||
     native.operation_data_bytes_peak>limits.m2_limits.operation_data_bytes ||
     (o->warning_handles && !o->checks && limits.native_handles!=limits.m2_limits.native_handles))return QAPLET_HOST_ERROR;
  ++o->checks;return QAPLET_OK;
}
#ifdef EVENT_GC_PROBE
extern int qaplet_test_events_collect(void);
static qaplet_code collect(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  if(!qaplet_test_events_collect())return QAPLET_HOST_ERROR;
  ++((observation *)opaque)->collections;
  return observe(r,call,argc,argv,opaque);
}
#endif
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;(void)opaque;return qaplet_request_stop(r,NULL);
}
static qaplet_code mark(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)r;(void)call;(void)argc;(void)argv;++((observation *)opaque)->marks;return QAPLET_OK;
}
static int run_case(const char *mode,const char *file){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  int direct_close=!strcmp(mode,"--limits");
  if(direct_close){l.listeners_per_object=2;l.listeners=3+1; /* Three guest registrations plus the real process printer. */}
  int warning_native=!strcmp(mode,"--warning-native") || !strcmp(mode,"--warning-data");
  int warning_handles=!strcmp(mode,"--warning-handles"),warning_operation=!strcmp(mode,"--warning-operation"),warning_busy=!strcmp(mode,"--warning-busy");
  /* Windows needs one free slot to load the entry. The guest then holds a
   * real file in that slot before trying to start the warning helper. */
  if(warning_handles){c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;c.native.limits.native_handles=4;}
  if(warning_operation || warning_busy){c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;c.native.limits.operations=1;if(warning_operation)c.stdio[1]=QAPLET_NODE_STDIO_ATTACH;}
  if(warning_native){
    c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;c.base.limits.native_storage_bytes=32768;
    c.base.limits.event_queue_slots=1;c.base.limits.event_payload_bytes=1;
    c.native.limits.native_handles=8;c.native.limits.operations=1;
    c.native.limits.timers=1;c.native.limits.keepalive_tokens=1;
    c.native.limits.operation_data_bytes=4096;c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=4096;
    l.listeners_per_object=1024;
  }
  int failed=!strcmp(mode,"--failed"),stopped=!strcmp(mode,"--stop");
  int gc=!strcmp(mode,"--gc");
#ifdef EVENT_GC_PROBE
  if(!gc)return 2;
#else
  if(gc)return 2;
#endif
  /* Leave room for the built-ins before exhausting the engine heap cap. */
  if(failed)c.base.limits.engine_heap_bytes=12*1024*1024;
  qaplet_runtime *r=NULL;qaplet_code creation=qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL);
  if(creation)fprintf(stderr,"public factory code %d\n",creation);
  CHECK(creation==QAPLET_OK);
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  if(failed)CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.lifecycle==QAPLET_OPEN &&
    core.limits.engine_heap_bytes==c.base.limits.engine_heap_bytes && core.engine_current_bytes>0 &&
    core.engine_current_bytes<c.base.limits.engine_heap_bytes);
  qaplet_io_operation held=QAPLET_IO_OPERATION_INIT;
  if(warning_operation || warning_busy){
    qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
    CHECK(qaplet_stdio_get(r,warning_operation ? 1 : 2,&endpoint,&info,NULL)==QAPLET_OK);
    CHECK(qaplet_io_write(r,&endpoint,warning_operation ? "X" : "W",1,&held,NULL)==QAPLET_OK);
  }
  qaplet_node_resource_snapshot baseline=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r,&baseline,NULL)==QAPLET_OK && baseline.listeners_current==1);
  observation o={.baseline=baseline.listeners_current,.warning_handles=warning_handles};
  qaplet_host_export exports[]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT
#ifdef EVENT_GC_PROBE
    ,QAPLET_HOST_EXPORT_INIT
#endif
  };
  const char *names[]={"check","stop","mark"};qaplet_host_function functions[]={observe,stop,mark};
  for(unsigned i=0;i<3;++i){exports[i].name=names[i];exports[i].name_length=strlen(names[i]);exports[i].kind=QAPLET_HOST_FUNCTION;exports[i].function=functions[i];exports[i].userdata=&o;}
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:ee";module.name_length=7;module.exports=exports;module.export_count=sizeof(exports)/sizeof(exports[0]);
  exports[3].name="baseline";exports[3].name_length=8;exports[3].kind=QAPLET_HOST_CONSTANT;exports[3].value.type=QAPLET_VALUE_DOUBLE;exports[3].value.number=o.baseline;
  exports[4].name="holdNativeHandle";exports[4].name_length=16;exports[4].kind=QAPLET_HOST_CONSTANT;exports[4].value.type=QAPLET_VALUE_BOOL;exports[4].value.boolean=warning_handles;
#ifdef EVENT_GC_PROBE
  exports[5].name="collect";exports[5].name_length=7;exports[5].kind=QAPLET_HOST_FUNCTION;exports[5].function=collect;exports[5].userdata=&o;
#endif
  CHECK(qaplet_register_host_module(r,&module,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;
  qaplet_diagnostic detail=QAPLET_DIAGNOSTIC_INIT;char message[1024];detail.message=message;detail.capacity=sizeof(message);
  qaplet_code expected=failed ? QAPLET_MEMORY_LIMIT : stopped ? QAPLET_EXECUTION_STOPPED : QAPLET_OK;
  qaplet_code code=qaplet_run_entry(r,file,strlen(file),&p,&detail);
  while(!code && p.phase==QAPLET_PHASE_PENDING && !warning_native && !direct_close)code=qaplet_pump(r,&p,&detail);
  if(code!=expected)fprintf(stderr,"public entry code %d expected %d: %s\n",code,expected,message);
  CHECK(code==expected);
  CHECK(o.checks && !o.marks);
  if(gc)CHECK(o.collections==4);
  qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK);
  if(failed || stopped){
    CHECK(core.lifecycle==(failed ? QAPLET_FAILED : QAPLET_STOPPED) && core.termination_reason==expected);
    CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK && qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK &&
      core.termination_reason==expected);
  }else if(direct_close){
    CHECK(core.lifecycle==QAPLET_OPEN && !core.termination_reason && p.phase==QAPLET_PHASE_PENDING);
  }else{
    CHECK(core.lifecycle==QAPLET_OPEN && !core.termination_reason);
    qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
    if(warning_busy){
      qaplet_io_status status=QAPLET_IO_STATUS_INIT;unsigned i;
      for(i=0;i<4096;++i){CHECK(qaplet_run_once(r,10,&d,NULL)==QAPLET_OK && qaplet_get_io_status(r,&held,&status,NULL)==QAPLET_OK);if(status.state!=QAPLET_IO_PENDING)break;}
      CHECK(i<4096 && qaplet_io_release(r,&held,NULL)==QAPLET_OK);
    }
    if(warning_native){
      unsigned i;for(i=0;i<4096;++i){CHECK(qaplet_run_once(r,10,&d,NULL)==QAPLET_OK);if(d.reason==QAPLET_DRIVE_UNSETTLED_ENTRY)break;}CHECK(i<4096);
      CHECK(qaplet_post_event(r,0,0,NULL,0,NULL)==QAPLET_OK);
      for(i=0;i<4096;++i){CHECK(qaplet_run_once(r,10,&d,NULL)==QAPLET_OK);if(d.reason==QAPLET_DRIVE_IDLE)break;}CHECK(i<4096 && o.checks==(!strcmp(mode,"--warning-data") ? 3 : 2));
    }
    CHECK(qaplet_run(r,&d,&detail)==QAPLET_OK);
    qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
    CHECK(qaplet_get_m3_snapshot(r,&app,NULL)==QAPLET_OK && app.application==QAPLET_APP_FINISHED &&
      app.application_reason==QAPLET_APP_REASON_NATURAL && app.root_settled && !app.exit_code);
  }
  CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK && resources.listeners_peak>=2);
  CHECK(resources.listeners_current==(direct_close ? baseline.listeners_current+2 : 0));
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && !o.marks);
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && !core.engine_current_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK && !resources.listeners_current);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  qaplet_resource_snapshot native=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(r,&native,NULL)==QAPLET_OK && !native.operations &&
    !native.operation_data_bytes && !native.helper_threads);
  qaplet_m2_snapshot retired=QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(r,&retired,NULL)==QAPLET_OK && !retired.native_handles && !retired.native_uncertain_handles);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);
  if(gc)puts("EventEmitter controlled engine GC: reachable cycles, recovered listener quota, quiescent destruction: pass");
  else printf("EventEmitter public C %s: listener quota, first cause, no cleanup callbacks, quiescent destruction: pass\n",mode);
  return 0;
}
int main(int argc,char **argv){return argc==3 ? run_case(argv[1],argv[2]) : 2;}
