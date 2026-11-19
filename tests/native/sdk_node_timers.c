/* SPDX-License-Identifier: MIT */
/* Package-external consumer: delivered public qaplet.h/archive only. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"timer public C line %d\n",__LINE__);return 1;} } while(0)
typedef struct {unsigned calls;int bad;uint64_t reserved;} observation;
static void forbidden(qaplet_runtime *r,const qaplet_timer *t,void *p){(void)r;(void)t;((observation *)p)->bad=1;}
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){
  (void)call;observation *s=opaque;
  static const char *tags[]={"entered","cancelled","limited","returned","recovered","cleared"};
  static const unsigned current[]={1,1,1,0,1,0},referenced[]={1,0,0,0,1,0};
  if(s->calls>=6||n!=1||a[0].type!=QAPLET_VALUE_STRING||a[0].length!=strlen(tags[s->calls])||memcmp(a[0].data,tags[s->calls],a[0].length))return QAPLET_HOST_ERROR;
  qaplet_timer_snapshot t=QAPLET_TIMER_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(qaplet_get_timer_snapshot(r,&t,NULL)||t.current!=current[s->calls]||t.referenced!=referenced[s->calls]||t.peak!=1||t.reserved_bytes!=s->reserved||
      qaplet_get_snapshot(r,&core,NULL)||core.lifecycle!=QAPLET_OPEN||core.termination_reason||core.native_current_bytes<t.reserved_bytes||
      qaplet_pump(r,&p,NULL)!=QAPLET_BUSY||qaplet_run_once(r,0,&drive,NULL)!=QAPLET_BUSY||qaplet_close(r,NULL)!=QAPLET_BUSY)return QAPLET_HOST_ERROR;
  if(s->calls==2){
    qaplet_timer token={7,8,9},before=token;
    if(qaplet_immediate_create(r,forbidden,s,&token,NULL)!=QAPLET_RESOURCE_LIMIT||memcmp(&token,&before,sizeof(token)))return QAPLET_HOST_ERROR;
  }
  ++s->calls;return QAPLET_OK;
}
static int finish(qaplet_runtime *r){
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&!core.engine_current_bytes);
  CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK&&!timers.current&&!timers.reserved_bytes);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK&&drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int unsafe_refresh(const char *fixture){
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.base.limits.pump_jobs=1;c.native.limits.timers=1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  observation s={0};qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK&&!timers.current&&timers.reserved_bytes);
  s.reserved=timers.reserved_bytes;
  qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="observe";e.name_length=7;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:timers";m.name_length=11;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL);
  unsigned i;for(i=0;i<512&&!code;++i){
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);
    CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK);
    if(s.calls==6&&!timers.current&&drive.phase==QAPLET_PHASE_DONE)break;
  }
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  CHECK(!code&&i<512&&s.calls==6&&!s.bad&&!timers.current&&timers.peak==1);
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason);
  CHECK(!finish(r));return 0;
}
int main(int argc,char **argv){
  if(argc!=3||strcmp(argv[1],"unsafe-refresh"))return 2;
  int code=unsafe_refresh(argv[2]);if(!code)puts("timer public C unsafe retirement: pass");return code;
}
