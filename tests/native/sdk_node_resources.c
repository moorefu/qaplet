/* SPDX-License-Identifier: MIT */
/* Compile using only the supplied public SDK include directory/archive. */
#include "qaplet.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"node resources line %d: %s\n",__LINE__,#x);return 1;} } while(0)
static qaplet_m3_config config(void){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;
  c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;
}
static int finish(qaplet_runtime *r){
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
typedef struct {qaplet_runtime *r;int ok;} foreign;
typedef struct {qaplet_runtime *r;unsigned calls,failures;} notify_probe;
static void notify(void *opaque){
  notify_probe *p=opaque;++p->calls;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT,before=l;
  qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT,saved=s;
  qaplet_diagnostic d=QAPLET_DIAGNOSTIC_INIT,old=d;d.code=QAPLET_HOST_ERROR;old=d;
  if(qaplet_get_node_resource_limits(p->r,&l,&d)!=QAPLET_BUSY || memcmp(&l,&before,sizeof(l)) ||
     memcmp(&d,&old,sizeof(d)) || qaplet_get_node_resource_snapshot(p->r,&s,&d)!=QAPLET_BUSY ||
     memcmp(&s,&saved,sizeof(s)) || memcmp(&d,&old,sizeof(d)))++p->failures;
}
static void *query(void *opaque){
  foreign *f=opaque;f->ok=1;
  for(unsigned i=0;i<100;++i){
    qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
    qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
    if(qaplet_get_node_resource_limits(f->r,&l,NULL) || qaplet_get_node_resource_snapshot(f->r,&s,NULL) ||
       l.listeners_per_object!=256 || l.listeners!=4096 || s.listeners_current || s.backing_current_bytes)f->ok=0;
  }
  return NULL;
}
static int defaults(void){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_get_node_resource_limits(r,&l,NULL)==QAPLET_OK);
  notify_probe probe={r,0,0};qaplet_host_notify hook=QAPLET_HOST_NOTIFY_INIT;
  hook.function=notify;hook.userdata=&probe;
  CHECK(qaplet_set_host_notify(r,&hook,NULL)==QAPLET_OK && qaplet_wake(r,NULL)==QAPLET_OK && probe.calls && !probe.failures);
  hook.function=NULL;hook.userdata=NULL;CHECK(qaplet_set_host_notify(r,&hook,NULL)==QAPLET_OK);
  CHECK(l.buffer_bytes==8388608 && l.backing_bytes==16777216 && l.stream_objects==128 &&
    l.stream_side_bytes==1048576 && l.stream_side_items==256 && l.stream_queued_bytes==8388608 &&
    l.stream_queued_items==4096 && l.file_descriptors==64 && l.whole_file_bytes==8388608 &&
    l.json_bytes==1048576 && l.directory_items==4096 && l.directory_name_bytes==1048576 &&
    l.recursive_depth==64 && l.recursive_items==4096 && l.package_json_bytes==262144 &&
    l.package_scopes==256 && l.package_metadata_bytes==2097152 && l.resolver_entries==1024 &&
    l.resolver_bytes==1048576 && l.listeners_per_object==256 && l.listeners==4096 &&
    l.readline_line_bytes==65536 && l.readline_paste_bytes==262144 && l.readline_history_items==30 &&
    l.readline_history_bytes==262144 && l.readline_escape_bytes==4096 && l.text_bytes==1048576 &&
    l.exec_stdout_bytes==1048576 && l.exec_stderr_bytes==1048576);
  foreign f={r,0};pthread_t t;
  CHECK(!pthread_create(&t,NULL,query,&f) && !pthread_join(t,NULL) && f.ok);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(!pthread_create(&t,NULL,query,&f) && !pthread_join(t,NULL) && f.ok);
  CHECK(!finish(r));
  qaplet_m2_diagnostic detail=QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&c,&r,&detail,NULL)==QAPLET_OK && !finish(r));
  CHECK(qaplet_create_m3_with_resources(&c,NULL,&r,&detail,NULL)==QAPLET_OK && !finish(r));
  c.base.limits.engine_heap_bytes=1;
  CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_MEMORY_LIMIT && !r);
  CHECK(qaplet_create_m3_with_resources(&c,NULL,&r,NULL,NULL)==QAPLET_MEMORY_LIMIT && !r);
  return 0;
}
static int configuration(void){
  qaplet_m3_config c=config();qaplet_runtime *r=NULL;
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  l.listeners_per_object=7;l.listeners=3;l.backing_bytes=1;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_OK);
  l.listeners=99;l.backing_bytes=99;
  qaplet_node_resource_limits got=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_OK && got.listeners_per_object==7 &&
        got.listeners==3 && got.backing_bytes==1 && got.buffer_bytes==8388608);
  qaplet_node_resource_snapshot s=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(r,&s,NULL)==QAPLET_OK && !s.listeners_current &&
    !s.listeners_peak && !s.backing_current_bytes && !s.backing_peak_bytes);
  struct {qaplet_node_resource_limits v;uint64_t tail;} extended={QAPLET_NODE_RESOURCE_LIMITS_INIT,0};
  extended.v.struct_size=sizeof(extended);
  CHECK(qaplet_get_node_resource_limits(r,&extended.v,NULL)==QAPLET_OK && !extended.tail);
  extended.tail=1;
  qaplet_node_resource_limits before=extended.v;
  CHECK(qaplet_get_node_resource_limits(r,&extended.v,NULL)==QAPLET_ABI_MISMATCH &&
    !memcmp(&before,&extended.v,sizeof(before)) && extended.tail==1);
  got.struct_size--;before=got;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_ABI_MISMATCH && !memcmp(&got,&before,sizeof(got)));
  s.abi_version++;qaplet_node_resource_snapshot saved=s;
  CHECK(qaplet_get_node_resource_snapshot(r,&s,NULL)==QAPLET_ABI_MISMATCH && !memcmp(&s,&saved,sizeof(s)));
  CHECK(!finish(r));
  l=(qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;l.listeners=UINT64_MAX;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  l.listeners=0;l.backing_bytes=UINT64_MAX;
  CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_INVALID_ARGUMENT && !r);
  extended.tail=0;
  CHECK(qaplet_create_m3_with_resources(&c,&extended.v,&r,NULL,NULL)==QAPLET_OK && !finish(r));
  extended.tail=1;
  CHECK(qaplet_create_m3_with_resources(&c,&extended.v,&r,NULL,NULL)==QAPLET_ABI_MISMATCH && !r);
  qaplet_config legacy=QAPLET_CONFIG_INIT;
  CHECK(qaplet_create(&legacy,&r,NULL)==QAPLET_OK);
  got=(qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;before=got;
  CHECK(qaplet_get_node_resource_limits(r,&got,NULL)==QAPLET_UNSUPPORTED && !memcmp(&got,&before,sizeof(got)));
  CHECK(!finish(r));return 0;
}
int main(void){
  CHECK(!defaults() && !configuration());
  puts("Node resource public C: immutable independent limits; intersecting caps; old factory low heap; ABI; foreign OPEN/CLOSED copies; retired cleanly: pass");return 0;
}
