/* SPDX-License-Identifier: MIT */
/* Package-external consumer: delivered public qaplet.h/archive only. */
#include "qaplet.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"timer public C line %d\n",__LINE__);return 1;} } while(0)
typedef struct {unsigned calls;int bad,promise,phase,io;unsigned mask;uint64_t reserved,listeners;} observation;
static void forbidden(qaplet_runtime *r,const qaplet_timer *t,void *p){(void)r;(void)t;((observation *)p)->bad=1;}
static const struct {
  const char *tag;
  unsigned current, referenced, listeners;
} promise_observations[] = {
  {"rolled-back", 0, 0, 0}, {"pending", 1, 1, 1}, {"refused", 1, 1, 1},
  {"aborted", 0, 0, 0}, {"recovered", 1, 1, 1}, {"settled", 0, 0, 0},
  {"timeout-unref", 1, 0, 1}, {"immediate-unref", 1, 0, 1}, {"unref-settled", 0, 0, 0},
};
enum { PROMISE_OBSERVATION_COUNT = sizeof(promise_observations)/sizeof(*promise_observations) };
static qaplet_code observe_promise(qaplet_runtime *r,size_t n,const qaplet_value *a,observation *s){
  if(s->calls>=PROMISE_OBSERVATION_COUNT||n!=1||a[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
  const char *tag=promise_observations[s->calls].tag;
  if(a[0].length!=strlen(tag)||memcmp(a[0].data,tag,a[0].length))return QAPLET_HOST_ERROR;
  qaplet_timer_snapshot t=QAPLET_TIMER_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot listeners=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if(qaplet_get_timer_snapshot(r,&t,NULL)||t.current!=promise_observations[s->calls].current||
      t.referenced!=promise_observations[s->calls].referenced||
      qaplet_get_node_resource_snapshot(r,&listeners,NULL)||listeners.listeners_current!=s->listeners+promise_observations[s->calls].listeners||
      qaplet_get_snapshot(r,&core,NULL)||core.lifecycle!=QAPLET_OPEN||core.termination_reason)return QAPLET_HOST_ERROR;
  ++s->calls;return QAPLET_OK;
}
static qaplet_code observe_phase(qaplet_runtime *r,size_t n,const qaplet_value *a,observation *s){
  static const char *tags[]={"event1","event2","work","batch","nested","event1-immediate","event1-timeout","event2-immediate","event2-timeout","work-immediate","work-timeout","batch-timeout","done"};
  if(n!=1||a[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
  unsigned bit=0;for(unsigned i=0;i<13;++i)if(a[0].length==strlen(tags[i])&&!memcmp(a[0].data,tags[i],a[0].length)){bit=1u<<i;break;}
  if(!bit || (s->mask&bit))return QAPLET_HOST_ERROR;
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  if(qaplet_get_snapshot(r,&core,NULL)||core.lifecycle!=QAPLET_OPEN||core.termination_reason||
      qaplet_get_timer_snapshot(r,&timers,NULL)||timers.current>64||core.native_current_bytes<timers.reserved_bytes||
      qaplet_pump(r,&progress,NULL)!=QAPLET_BUSY)return QAPLET_HOST_ERROR;
  if(bit==4 || bit==4096){
    qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;
    if(qaplet_get_work_snapshot(r,&work,NULL)||work.operations!=(bit==4?1u:0u)||work.pending_handoffs!=(bit==4?1u:0u))return QAPLET_HOST_ERROR;
  }
  s->mask|=bit;++s->calls;return QAPLET_OK;
}
static qaplet_code observe_io(qaplet_runtime *r,size_t n,const qaplet_value *a,observation *s){
  static const char *tags[]={"queued","io","immediate","timeout"};
  if(s->calls>=4||n!=1||a[0].type!=QAPLET_VALUE_STRING||a[0].length!=strlen(tags[s->calls])||
      memcmp(a[0].data,tags[s->calls],a[0].length))return QAPLET_HOST_ERROR;
  qaplet_io_snapshot io=QAPLET_IO_SNAPSHOT_INIT;
  if(qaplet_get_io_snapshot(r,&io,NULL)||io.accepted!=1)return QAPLET_HOST_ERROR;
  if(s->calls==0?io.completed!=0||io.operations!=1:io.completed!=1||io.transferred_bytes!=65536)return QAPLET_HOST_ERROR;
  ++s->calls;return QAPLET_OK;
}
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){
  (void)call;observation *s=opaque;
  if(s->promise)return observe_promise(r,n,a,s);
  if(s->phase)return observe_phase(r,n,a,s);
  if(s->io)return observe_io(r,n,a,s);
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
static int promise_listener(const char *fixture){
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.base.limits.pump_jobs=1;c.native.limits.timers=2;
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.listeners_per_object=1;limits.listeners=2;
  CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK);
  qaplet_node_resource_snapshot baseline=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r,&baseline,NULL)==QAPLET_OK);
  observation s={.promise=1,.listeners=baseline.listeners_current};
  qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="observe";e.name_length=7;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:timers";m.name_length=11;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL);
  qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  unsigned i;for(i=0;i<512&&!code;++i){
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);
    CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK);
    if(s.calls==PROMISE_OBSERVATION_COUNT&&!timers.current&&drive.phase==QAPLET_PHASE_DONE)break;
  }
  CHECK(!code&&i<512&&s.calls==PROMISE_OBSERVATION_COUNT&&!s.bad&&!timers.current&&timers.peak==2);
  CHECK(qaplet_get_node_resource_snapshot(r,&baseline,NULL)==QAPLET_OK&&baseline.listeners_current==s.listeners);
  CHECK(!finish(r));return 0;
}
static int warning_instances(const char *fixture){
  qaplet_runtime *runtimes[2]={NULL,NULL};
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
  config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  for(unsigned i=0;i<2;++i){
    CHECK(qaplet_create_m3(&config,&runtimes[i],NULL)==QAPLET_OK);
    qaplet_progress progress=QAPLET_PROGRESS_INIT;
    CHECK(qaplet_run_entry(runtimes[i],fixture,strlen(fixture),&progress,NULL)==QAPLET_OK);
  }
  for(unsigned i=0;i<2;++i){
    qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
    qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
    unsigned j;
    for(j=0;j<512;++j){
      CHECK(qaplet_run_once(runtimes[i],10,&drive,NULL)==QAPLET_OK);
      CHECK(qaplet_get_timer_snapshot(runtimes[i],&timers,NULL)==QAPLET_OK);
      if(!timers.current&&drive.phase==QAPLET_PHASE_DONE)break;
    }
    CHECK(j<512&&qaplet_get_m3_snapshot(runtimes[i],&app,NULL)==QAPLET_OK&&
          app.root_settled&&app.application_reason==QAPLET_APP_REASON_NONE);
  }
  for(unsigned i=0;i<2;++i)CHECK(!finish(runtimes[i]));
  return 0;
}
static qaplet_code echo(qaplet_work_context *context,const void *data,size_t n,qaplet_work_output *output,void *opaque){
  (void)context;(void)opaque;
  if(n!=1||*(const unsigned char *)data!=17||output->capacity<1)return QAPLET_HOST_ERROR;
  *(unsigned char *)output->data=42;output->length=1;return QAPLET_OK;
}
static int phases(const char *fixture,unsigned quota){
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  c.base.limits.pump_jobs=quota;c.base.limits.pump_events=quota==1?1:32;
  c.base.limits.event_queue_slots=2;c.base.limits.event_payload_bytes=1;
  c.native.limits.timers=64;c.native.limits.worker_threads=1;c.native.limits.operations=1;
  c.native.limits.pump_io_bytes=quota==1?17:262144;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  observation s={.phase=1};qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;
  e.name="observe";e.name_length=7;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:timers";m.name_length=11;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_work_handler handler=QAPLET_WORK_HANDLER_INIT;handler.name="echo";handler.name_length=4;handler.function=echo;handler.input_bytes=handler.output_bytes=1;
  CHECK(qaplet_register_work_handler(r,&handler,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL);
  CHECK(!code&&qaplet_post_event(r,1,0,"A",1,NULL)==QAPLET_OK&&qaplet_post_event(r,2,0,"B",1,NULL)==QAPLET_OK&&qaplet_post_event(r,3,0,NULL,0,NULL)==QAPLET_QUEUE_FULL);
  unsigned i;qaplet_timer_snapshot timers=QAPLET_TIMER_SNAPSHOT_INIT;
  for(i=0;i<4096&&!code;++i){
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);
    CHECK(qaplet_get_timer_snapshot(r,&timers,NULL)==QAPLET_OK);
    if(s.mask==8191&&!timers.current&&drive.phase==QAPLET_PHASE_DONE)break;
  }
  qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(!code&&i<4096&&s.mask==8191&&s.calls==13&&!s.bad&&!timers.current);
  CHECK(qaplet_get_work_snapshot(r,&work,NULL)==QAPLET_OK&&!work.operations&&!work.pending_handoffs);
  CHECK(!finish(r));return 0;
}
static int io_phases(const char *fixture,unsigned quota){
  qaplet_runtime *r=NULL;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.stdio[1]=QAPLET_NODE_STDIO_ATTACH;
  c.base.limits.pump_jobs=quota;c.base.limits.pump_events=quota==1?1:32;
  c.native.limits.timers=2;c.native.limits.operations=1;
  c.native.limits.pump_io_bytes=quota==1?4096:262144;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  observation s={.io=1};qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;
  e.name="observe";e.name_length=7;e.kind=QAPLET_HOST_FUNCTION;e.function=observe;e.userdata=&s;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:timers";m.name_length=11;m.exports=&e;m.export_count=1;
  CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,fixture,strlen(fixture),&p,NULL);
  for(unsigned i=0;i<1024&&!code&&p.phase==QAPLET_PHASE_PENDING;++i){
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run_once(r,10,&drive,NULL);p.phase=drive.phase;
  }
  qaplet_io_snapshot io=QAPLET_IO_SNAPSHOT_INIT;
  CHECK(!code&&p.phase==QAPLET_PHASE_DONE&&s.calls==4&&qaplet_get_io_snapshot(r,&io,NULL)==QAPLET_OK);
  CHECK(io.accepted==1&&io.completed==1&&io.transferred_bytes==65536&&!io.pending_handoffs);
  CHECK(!finish(r)&&fcntl(1,F_GETFD)>=0);
  struct stat status;CHECK(!fstat(1,&status)&&status.st_size==65536&&!fseek(stdout,0,SEEK_END));
  return 0;
}
static int measure_limits(const qaplet_m3_config *config, qaplet_m2_snapshot *native,
                          qaplet_timer_snapshot *timers) {
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(config, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(runtime, native, NULL) == QAPLET_OK);
  CHECK(qaplet_get_timer_snapshot(runtime, timers, NULL) == QAPLET_OK);
  CHECK(!timers->current && timers->reserved_bytes &&
        native->native_current_bytes >= timers->reserved_bytes);
  return finish(runtime);
}
static int aggregate_limits(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.operation_data_bytes = config.native.limits.process_data_bytes = 8192;
  config.native.limits.io_block_bytes = 4096;
  qaplet_m2_snapshot small = QAPLET_M2_SNAPSHOT_INIT, large = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_timer_snapshot first = QAPLET_TIMER_SNAPSHOT_INIT, others = QAPLET_TIMER_SNAPSHOT_INIT;
  config.native.limits.timers = 1;
  CHECK(!measure_limits(&config, &small, &first));
  config.native.limits.timers = 1024;
  CHECK(!measure_limits(&config, &large, &others));
  CHECK(others.reserved_bytes > first.reserved_bytes &&
        large.native_current_bytes > small.native_peak_bytes && small.native_handles_peak > 1 &&
        large.m2_limits.timers == 1024);

  config.base.limits.native_storage_bytes = small.native_peak_bytes +
    (large.native_current_bytes - small.native_peak_bytes) / 2;
  config.native.limits.native_handles = small.native_handles_peak;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_RESOURCE_LIMIT && !runtime);
  config.native.limits.timers = 1;
  config.native.limits.native_handles = 1;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_RESOURCE_LIMIT && !runtime);
  config.native.limits.native_handles = small.native_handles_peak;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(runtime, &small, NULL) == QAPLET_OK &&
        small.native_current_bytes <= config.base.limits.native_storage_bytes &&
        small.native_handles <= config.native.limits.native_handles);
  observation observed = {0};
  qaplet_timer timer, refused = {17, 31, 42};
  const qaplet_timer unchanged = refused;
  CHECK(qaplet_timer_create(runtime, 60000, forbidden, &observed, &timer, NULL) == QAPLET_OK);
  CHECK(qaplet_timer_ref(runtime, &timer, 0, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_IDLE);
  CHECK(qaplet_get_timer_snapshot(runtime, &first, NULL) == QAPLET_OK && first.current == 1 && !first.referenced);
  CHECK(qaplet_immediate_create(runtime, forbidden, &observed, &refused, NULL) == QAPLET_RESOURCE_LIMIT &&
        !memcmp(&refused, &unchanged, sizeof(refused)));
  CHECK(qaplet_timer_ref(runtime, &timer, 1, NULL) == QAPLET_OK);
  CHECK(qaplet_get_timer_snapshot(runtime, &first, NULL) == QAPLET_OK && first.current == 1 && first.referenced == 1);
  CHECK(qaplet_timer_cancel(runtime, &timer, NULL) == QAPLET_OK);
  CHECK(qaplet_immediate_create(runtime, forbidden, &observed, &refused, NULL) == QAPLET_OK);
  CHECK(!finish(runtime) && !observed.bad);
  return 0;
}
int main(int argc,char **argv){
  if(argc==2&&!strcmp(argv[1],"limits")){
    int code=aggregate_limits();
    if(!code)puts("timer public C limits: pass");
    return code;
  }
  if(argc!=3)return 2;
  int code=!strcmp(argv[1],"unsafe-refresh")?unsafe_refresh(argv[2]):!strcmp(argv[1],"promise-listener")?promise_listener(argv[2]):!strcmp(argv[1],"warning-instances")?warning_instances(argv[2]):!strcmp(argv[1],"phase-small")?phases(argv[2],1):!strcmp(argv[1],"phase-roomy")?phases(argv[2],256):!strcmp(argv[1],"io-small")?io_phases(argv[2],1):!strcmp(argv[1],"io-roomy")?io_phases(argv[2],256):2;
  if(!code)printf("timer public C %s: pass\n",argv[1]);return code;
}
