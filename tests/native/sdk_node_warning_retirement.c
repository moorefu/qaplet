/* SPDX-License-Identifier: MIT */
/* Separately labelled controlled TLS/helper exit probe. Public SDK only. */
#include "qaplet.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
static pthread_key_t exit_key;
static pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
static int entered,released;
static _Atomic int armed;
static struct {void *(*entry)(void *);void *argument;} start;
extern int __real_pthread_create(pthread_t *,const pthread_attr_t *,void *(*)(void *),void *);
static void destructor(void *unused){
  (void)unused;pthread_mutex_lock(&mutex);entered=1;pthread_cond_broadcast(&condition);
  while(!released)pthread_cond_wait(&condition,&mutex);pthread_mutex_unlock(&mutex);
}
static void *trampoline(void *unused){(void)unused;pthread_setspecific(exit_key,(void *)1);return start.entry(start.argument);}
int __wrap_pthread_create(pthread_t *thread,const pthread_attr_t *attributes,void *(*entry)(void *),void *argument){
  if(!atomic_exchange(&armed,0))return __real_pthread_create(thread,attributes,entry,argument);
  start.entry=entry;start.argument=argument;return __real_pthread_create(thread,attributes,trampoline,NULL);
}
#define REQUIRE(x) do {if(!(x)){fprintf(stderr,"warning retirement line %d: %s\n",__LINE__,#x);failed=1;goto cleanup;}} while(0)
int main(int argc,char **argv){
  if(argc!=2 && argc!=3)return 2;
  int queued_copy=argc==3 && !strcmp(argv[2],"--queued-copy");uint64_t queued_data=0;
  int failed=0,closed=0;qaplet_runtime *r=NULL;
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=QAPLET_NODE_STDIO_IGNORE;c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;
  if(queued_copy){c.native.limits.operations=1;c.native.limits.helper_threads=1;}
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot listeners=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  REQUIRE(!pthread_key_create(&exit_key,destructor));
  REQUIRE(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  atomic_store(&armed,1);
  REQUIRE(qaplet_run_entry(r,argv[1],strlen(argv[1]),&p,NULL)==QAPLET_OK);
  REQUIRE(qaplet_run_once(r,0,&d,NULL)==QAPLET_OK);
  pthread_mutex_lock(&mutex);while(!entered)pthread_cond_wait(&condition,&mutex);pthread_mutex_unlock(&mutex);
  REQUIRE(qaplet_get_resource_snapshot(r,&resources,NULL)==QAPLET_OK && resources.helper_threads==1 && resources.operation_data_bytes>0);
  queued_data=resources.operation_data_bytes;
  REQUIRE(qaplet_close(r,NULL)==QAPLET_OK);closed=1;
  REQUIRE(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && !core.engine_current_bytes);
  REQUIRE(qaplet_get_node_resource_snapshot(r,&listeners,NULL)==QAPLET_OK && !listeners.listeners_current);
  REQUIRE(qaplet_get_resource_snapshot(r,&resources,NULL)==QAPLET_OK && resources.operations && resources.operation_data_bytes && resources.helper_threads==1);
  if(queued_copy)REQUIRE(resources.operation_data_bytes<queued_data);
  REQUIRE(qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK && d.reason==QAPLET_DRIVE_WAIT_TIMEOUT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
cleanup:
  pthread_mutex_lock(&mutex);released=1;pthread_cond_broadcast(&condition);pthread_mutex_unlock(&mutex);
  if(r){
    if(!closed && qaplet_close(r,NULL)!=QAPLET_OK)failed=1;
    if(qaplet_quiesce(r,5000,&d,NULL)!=QAPLET_OK || d.reason!=QAPLET_DRIVE_QUIESCENT){fprintf(stderr,"warning helper ownership remains retained\n");return 2;}
    if(qaplet_get_resource_snapshot(r,&resources,NULL)!=QAPLET_OK || resources.operations || resources.operation_data_bytes || resources.helper_threads || qaplet_destroy(r,NULL)!=QAPLET_OK)failed=1;
  }
  pthread_key_delete(exit_key);
  if(!failed)puts("controlled warning helper exit: CLOSED releases listeners and JS; owned payload and operation retained until actual TLS exit/join; quiescent destruction: pass");
  return failed;
}
