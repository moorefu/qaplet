/* SPDX-License-Identifier: MIT */
/* Ordinary outside-source application: public header/archive and real JS only. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#include <pthread.h>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"Node Abort public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {pthread_t owner;unsigned calls,holds;int timeout;qaplet_timer held;} observation;
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque) {
  (void)call;observation *o=opaque;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  if(!pthread_equal(o->owner,pthread_self()) || (argc!=1 && argc!=2) || argv[0].type!=QAPLET_VALUE_DOUBLE ||
     qaplet_get_node_resource_snapshot(r,&resources,NULL)!=QAPLET_OK || qaplet_get_snapshot(r,&core,NULL)!=QAPLET_OK ||
     resources.listeners_current!=(uint64_t)argv[0].number || core.lifecycle!=QAPLET_OPEN || core.termination_reason){
    fprintf(stderr,"Node Abort observation: listeners=%llu expected=%g lifecycle=%u reason=%u\n",(unsigned long long)resources.listeners_current,argc ? argv[0].number : -1,core.lifecycle,core.termination_reason);return QAPLET_HOST_ERROR;
  }
  if(argc==2){qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;if(argv[1].type!=QAPLET_VALUE_DOUBLE || qaplet_get_timer_snapshot(r,&timers,NULL)!=QAPLET_OK || timers.current!=(uint64_t)argv[1].number || timers.referenced!=1)return QAPLET_HOST_ERROR;}
  ++o->calls;
  if(o->timeout && o->calls==4){if(qaplet_timer_cancel(r,&o->held,NULL)!=QAPLET_OK)return QAPLET_HOST_ERROR;++o->holds;}
  return QAPLET_OK;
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
int main(int argc,char **argv) {
  CHECK(argc==2 || (argc==3 && !strcmp(argv[2],"timeout")));int timeout=argc==3;
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(timeout)config.native.limits.timers=2;
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;limits.listeners_per_object=2;limits.listeners=3;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&config,&limits,&r,NULL,NULL)==QAPLET_OK);
  observation observed={.owner=pthread_self(),.timeout=timeout,.held=QAPLET_TIMER_INIT};qaplet_host_export function=QAPLET_HOST_EXPORT_INIT;
  function.name="check";function.name_length=5;function.kind=QAPLET_HOST_FUNCTION;function.function=observe;function.userdata=&observed;
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:abort";module.name_length=10;module.exports=&function;module.export_count=1;
  CHECK(qaplet_register_host_module(r,&module,NULL)==QAPLET_OK);
  if(timeout)CHECK(qaplet_timer_create(r,60000,hold,&observed,&observed.held,NULL)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;char message[1024];diagnostic.message=message;diagnostic.capacity=sizeof(message);
  qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&progress,&diagnostic);
  if(code)fprintf(stderr,"Node Abort entry code=%u %s\n",code,message);
  CHECK(code==QAPLET_OK);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&drive,NULL)==QAPLET_OK && observed.calls==(timeout ? 4u : 7u) && observed.holds==(timeout ? 1u : 0u));
  qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;CHECK(qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK && resources.listeners_peak==3 && !resources.listeners_current);
  CHECK(!finish(r));puts("Node Abort public resources: per-object/shared limits, intrinsic errors, owner delivery and retired cleanup: pass");return 0;
}
