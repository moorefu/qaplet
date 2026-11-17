/* SPDX-License-Identifier: MIT */
/* Public header/archive seam. QUERY_EXIT_GATE labels an independent, controlled
 * pthread/TLS exit probe; no private SDK headers or HostNotify callback. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sched.h>
#include <time.h>
#include <unistd.h>
#ifdef QUERY_EXIT_GATE
#include <stdatomic.h>
static pthread_key_t exit_key;
static pthread_mutex_t gate_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t gate_condition=PTHREAD_COND_INITIALIZER;
static int entered,released;
static _Atomic int arm;
static struct {void *(*entry)(void *);void *argument;} start;
extern int __real_pthread_create(pthread_t *,const pthread_attr_t *,void *(*)(void *),void *);
static void destructor(void *unused){
  (void)unused;pthread_mutex_lock(&gate_mutex);entered=1;pthread_cond_broadcast(&gate_condition);
  while(!released)pthread_cond_wait(&gate_condition,&gate_mutex);
  pthread_mutex_unlock(&gate_mutex);
}
static void *trampoline(void *unused){(void)unused;pthread_setspecific(exit_key,(void *)1);return start.entry(start.argument);}
int __wrap_pthread_create(pthread_t *t,const pthread_attr_t *a,void *(*entry)(void *),void *argument){
  if(!atomic_exchange(&arm,0))return __real_pthread_create(t,a,entry,argument);
  start.entry=entry;start.argument=argument;return __real_pthread_create(t,a,trampoline,NULL);
}
#endif
/* Every failed observation reaches cleanup. In particular the exit gate is
 * released before quiesce and before userdata/TLS storage can be destroyed. */
#define REQUIRE(x) do{if(!(x)){fprintf(stderr,"query retirement line %d: %s\n",__LINE__,#x);failed=1;goto cleanup;}}while(0)
static int observe(qaplet_runtime *r,int attached,int retained){
  char bytes[4096];qaplet_result result=QAPLET_RESULT_INIT;result.buffer=bytes;result.capacity=sizeof(bytes)-1;
  if(qaplet_get_instance_capabilities(r,&result,NULL)!=QAPLET_OK)return 0;
  bytes[result.length]=0;char *stream=strstr(bytes,"\"stream\":1,");if(!stream)return 0;
  char *end=strchr(stream,'}');if(!end)return 0;*end=0;
  /* The legacy spelling permits red to demonstrate the wrong value rather
   * than failing only because the honest retained-resource name is new. */
  const char *helper=strstr(stream,"\"helper_retained\":");
  if(!helper)helper=strstr(stream,"\"helper_active\":");
  int ok=strstr(stream,attached ? "\"attached\":true" : "\"attached\":false") && helper;
  if(ok)ok=!strncmp(strchr(helper,':')+1,retained ? "true" : "false",retained ? 4 : 5);
  if(ok && retained && strstr(stream,"\"helper_retained\":"))ok=strstr(stream,"\"retained_backend\":\"posix-fd\"") || strstr(stream,"\"retained_backend\":\"win-handle\"");
  if(ok && !attached)ok=strstr(stream,"\"backend\":\"none\"")!=NULL;
  fprintf(stderr,"observed stream: %s}\n",stream);return ok;
}
int main(void){
  int failed=0,saved=-1,closed=0;FILE *file=NULL;qaplet_runtime *r=NULL;
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;config.stdio[0]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;config.stdio[1]=QAPLET_NODE_STDIO_ATTACH;
  qaplet_io_endpoint ep=QAPLET_IO_ENDPOINT_INIT;qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
  qaplet_io_operation op=QAPLET_IO_OPERATION_INIT;qaplet_io_status status=QAPLET_IO_STATUS_INIT;
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  file=tmpfile();REQUIRE(file);saved=dup(1);REQUIRE(saved>=0 && dup2(fileno(file),1)==1);
#ifdef QUERY_EXIT_GATE
  REQUIRE(!pthread_key_create(&exit_key,destructor));
#endif
  REQUIRE(qaplet_create_m3(&config,&r,NULL)==QAPLET_OK);
  REQUIRE(qaplet_stdio_get(r,1,&ep,&info,NULL)==QAPLET_OK);
#ifdef QUERY_EXIT_GATE
  atomic_store(&arm,1);
#endif
  REQUIRE(qaplet_io_write(r,&ep,"X",1,&op,NULL)==QAPLET_OK);
#ifdef QUERY_EXIT_GATE
  qaplet_progress progress=QAPLET_PROGRESS_INIT;REQUIRE(qaplet_pump(r,&progress,NULL)==QAPLET_OK);
  pthread_mutex_lock(&gate_mutex);while(!entered)pthread_cond_wait(&gate_condition,&gate_mutex);pthread_mutex_unlock(&gate_mutex);
  REQUIRE(qaplet_get_io_status(r,&op,&status,NULL)==QAPLET_OK && status.state==QAPLET_IO_SUCCEEDED && !status.physical_pending && status.helper_active);
#else
  /* No issue/collection occurs: logical cancellation is deterministic while
   * the helper remains an unjoined native resource, even if it already returns. */
  REQUIRE(qaplet_io_cancel(r,&op,NULL)==QAPLET_OK);
  REQUIRE(qaplet_get_io_status(r,&op,&status,NULL)==QAPLET_OK && status.state==QAPLET_IO_CANCELLED && status.helper_active);
#endif
  REQUIRE(observe(r,1,1));
#ifdef QUERY_EXIT_GATE
  REQUIRE(qaplet_pump(r,&progress,NULL)==QAPLET_OK);
  REQUIRE(qaplet_io_release(r,&op,NULL)==QAPLET_OK);
  REQUIRE(qaplet_stdio_detach(r,1,NULL)==QAPLET_OK);
  REQUIRE(observe(r,0,1));
  qaplet_io_endpoint replacement=QAPLET_IO_ENDPOINT_INIT;
  REQUIRE(qaplet_stdio_attach(r,1,&replacement,&info,NULL)==QAPLET_OK);
  REQUIRE(replacement.slot==ep.slot && replacement.generation!=ep.generation);
  REQUIRE(observe(r,1,1));
  REQUIRE(qaplet_close(r,NULL)==QAPLET_OK);closed=1;
  REQUIRE(observe(r,0,1));
  REQUIRE(qaplet_quiesce(r,0,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_WAIT_TIMEOUT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
#endif
cleanup:
#ifdef QUERY_EXIT_GATE
  pthread_mutex_lock(&gate_mutex);released=1;pthread_cond_broadcast(&gate_condition);pthread_mutex_unlock(&gate_mutex);
#endif
  if(r){
    if(!closed && qaplet_close(r,NULL)!=QAPLET_OK)failed=1;
    if(qaplet_quiesce(r,5000,&drive,NULL)!=QAPLET_OK || drive.reason!=QAPLET_DRIVE_QUIESCENT){fprintf(stderr,"native cleanup incomplete; retaining Runtime and probe storage\n");return 2;}
    if(!observe(r,0,0) || qaplet_destroy(r,NULL)!=QAPLET_OK)failed=1;
  }
#ifdef QUERY_EXIT_GATE
  pthread_key_delete(exit_key);
#endif
  if(saved>=0){if(dup2(saved,1)!=1 || close(saved))failed=1;}if(file && fclose(file))failed=1;
  if(!failed)puts(
#ifdef QUERY_EXIT_GATE
    "controlled capability helper exit: completed IO and CLOSED retain backend/helper through real TLS exit; gate released; physical join retires resources: pass"
#else
    "public capability cancellation: logical cancellation retains unjoined standard-stream helper; close and physical join retire resources: pass"
#endif
  );return failed;
}
