/* SPDX-License-Identifier: MIT */
/* Actual native thread lifetime gates, outside the product. */
#define _COSMO_SOURCE 1
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "libc/dce.h"
#include "libc/nt/console.h"
#include "libc/nt/runtime.h"
#include "libc/nt/process.h"
#include "libc/nt/events.h"
#include "libc/nt/errors.h"
#include "libc/nt/synchronization.h"
#include "libc/nt/struct/overlapped.h"
extern int64_t CreateFile(const char16_t *,uint32_t,uint32_t,void *,uint32_t,uint32_t,int64_t);
extern int64_t __real_CreateEvent(struct NtSecurityAttributes *,bool32,bool32,const char16_t *);
extern int __real_pthread_create(pthread_t *,const pthread_attr_t *,void *(*)(void *),void *);
extern int __real_pthread_tryjoin_np(pthread_t,void **);
extern uint32_t __real_WaitForSingleObject(int64_t,uint32_t);
extern uint32_t __real_WaitForMultipleObjects(uint32_t,const int64_t *,bool32,uint32_t);
extern bool32 __real_DuplicateHandle(int64_t,int64_t,int64_t,int64_t *,uint32_t,bool32,uint32_t);
extern bool32 __real_CloseHandle(int64_t);
extern bool32 __real_SetEvent(int64_t);
extern bool32 __real_WriteFile(int64_t,const void *,uint32_t,uint32_t *,struct NtOverlapped *);
extern void __real_free(void *);
typedef struct {void *(*entry)(void *);void *argument;unsigned number;} launch;
enum { RELEASE_RELAY=1, HOLD_RELAY, HOLD_READY, RELEASE_RELAY_LATE, SPACE_WRITERS, HOLD_WRITER_RETURN };
static unsigned sequence;
static int mode;
static int64_t gate,writer_gate,log_handle;
static _Atomic int64_t relay_handle;
static _Atomic int64_t first_writer_handle,latest_writer_handle,first_ready,first_completion,latest_completion;
static pthread_t first_thread,first_writer;
static _Atomic(void *) first_record;
static int relay_joined,first_writer_joined;
static __thread unsigned ordinal,writer_events;
static pthread_mutex_t log_mutex=PTHREAD_MUTEX_INITIALIZER;
static void record_value(const char *operation,unsigned value){
  if(log_handle<=0)return;
  int saved=errno;uint32_t error=GetLastError();
  char line[160];uint32_t written=0;
  int size=snprintf(line,sizeof(line),"{\"operation\":\"%s\",\"value\":%u}\n",operation,value);
  if(size>0 && size<sizeof(line)){
    pthread_mutex_lock(&log_mutex);
    __real_WriteFile(log_handle,line,size,&written,NULL);
    pthread_mutex_unlock(&log_mutex);
  }
  errno=saved;SetLastError(error);
}
static void record(const char *operation){record_value(operation,0);}
static void sleep_ms(unsigned milliseconds){
  struct timespec delay={milliseconds/1000,(milliseconds%1000)*1000000};
  while(nanosleep(&delay,&delay) && errno==EINTR){}
}
__attribute__((constructor)) static void setup(void){
  if(!IsWindows())return;const char *value=getenv("QAPLET_RELAY_RETIRE_FAULT");
  mode=value ? atoi(value) : 0;if(mode)gate=CreateEvent(NULL,1,0,NULL);
  if(mode)log_handle=CreateFile(u"relay-retirement.ndjson",0x40000000u,7,NULL,2,0x80,0);
  if(mode==HOLD_READY || mode==HOLD_WRITER_RETURN)writer_gate=CreateEvent(NULL,1,0,NULL);
}
static void *held_return(void *opaque){
  launch copy=*(launch *)opaque;free(opaque);ordinal=copy.number;
  if(mode>=HOLD_READY && ordinal>=2)record_value("writer-entered",ordinal);
  void *result=copy.entry(copy.argument);
  if(copy.number==1){record("relay-return-held");__real_WaitForSingleObject(gate,0xffffffff);record("relay-return-released");}
  else if(mode<=HOLD_RELAY){record("output-return-held");sleep_ms(100);record("output-return-released");}
  else if(mode==HOLD_WRITER_RETURN && ordinal==2){
    record("first-writer-return-held");__real_WaitForSingleObject(writer_gate,0xffffffff);
  }
  return result;
}
int __wrap_pthread_create(pthread_t *thread,const pthread_attr_t *attr,void *(*entry)(void *),void *argument){
  if(!mode)return __real_pthread_create(thread,attr,entry,argument);
  launch *owned=malloc(sizeof(*owned));if(!owned)return ENOMEM;
  unsigned n=__atomic_add_fetch(&sequence,1,__ATOMIC_SEQ_CST);*owned=(launch){entry,argument,n};
  if(mode>=HOLD_READY && n==2)atomic_store(&first_record,argument);
  int error=__real_pthread_create(thread,attr,held_return,owned);
  if(error)free(owned);
  else if(n==1)first_thread=*thread;
  else if(mode>=HOLD_READY && n==2)first_writer=*thread;
  return error;
}
int __wrap_pthread_tryjoin_np(pthread_t thread,void **result){
  int error=__real_pthread_tryjoin_np(thread,result);
  if(mode && !relay_joined && pthread_equal(thread,first_thread)){
    if(error==EBUSY){record("relay-join-busy");if(mode==RELEASE_RELAY)SetEvent(gate);}
    else if(!error){relay_joined=1;record("relay-joined");}
  }
  if(mode>=HOLD_READY && !first_writer_joined && !error && pthread_equal(thread,first_writer)){
    first_writer_joined=1;record("first-writer-joined");
  }
  return error;
}
bool32 __wrap_DuplicateHandle(int64_t process,int64_t source,int64_t target,int64_t *out,uint32_t access,bool32 inherit,uint32_t options){
  bool32 ok=__real_DuplicateHandle(process,source,target,out,access,inherit,options);
  if(ok && mode && ordinal==1 && source==-2){atomic_store(&relay_handle,*out);record("relay-native-handle");}
  if(ok && mode>=HOLD_READY && ordinal>=2 && source==-2){
    atomic_store(&latest_writer_handle,*out);
    if(ordinal==2)atomic_store(&first_writer_handle,*out);
    record_value("writer-native-handle",ordinal);
  }
  return ok;
}
uint32_t __wrap_WaitForSingleObject(int64_t handle,uint32_t timeout){
  if(mode && handle==atomic_load(&relay_handle)){
    record_value(timeout ? "relay-native-bounded-wait" : "relay-native-zero-check",timeout);
    if(mode==RELEASE_RELAY)SetEvent(gate);
  }
  if(mode==RELEASE_RELAY_LATE && !timeout && !ordinal &&
      (handle==atomic_load(&first_writer_handle) || handle==atomic_load(&first_completion))){
    /* Stabilize native cancellation and thread return after the first timeout. */
    record_value("first-writer-cleanup-wait-request",timeout);
    return __real_WaitForSingleObject(handle,500);
  }
  return __real_WaitForSingleObject(handle,timeout);
}
bool32 __wrap_CloseHandle(int64_t handle){
  bool32 ok=__real_CloseHandle(handle);
  if(ok && mode && handle==atomic_load(&relay_handle)){
    atomic_store(&relay_handle,0);record("relay-native-handle-closed");
  }
  if(ok && mode>=HOLD_READY){
    if(handle==atomic_load(&first_writer_handle)){atomic_store(&first_writer_handle,0);record("first-writer-native-handle-closed");}
    if(handle==atomic_load(&first_ready)){atomic_store(&first_ready,0);record("first-writer-ready-closed");}
    if(handle==atomic_load(&first_completion)){atomic_store(&first_completion,0);record("first-writer-completion-closed");}
  }
  return ok;
}
int64_t __wrap_CreateEvent(struct NtSecurityAttributes *attributes,bool32 manual,bool32 initial,const char16_t *name){
  int64_t event=__real_CreateEvent(attributes,manual,initial,name);
  if(event && mode>=HOLD_READY && sequence==1 && !ordinal && manual && !initial){
    if(!atomic_load(&first_ready))atomic_store(&first_ready,event);
    else if(!atomic_load(&first_completion))atomic_store(&first_completion,event);
  }
  return event;
}
void __wrap_free(void *pointer){
  void *expected=pointer;
  if(mode>=HOLD_READY && pointer && atomic_compare_exchange_strong(&first_record,&expected,NULL))
    record("first-writer-record-freed");
  __real_free(pointer);
}
bool32 __wrap_SetEvent(int64_t handle){
  if(mode>=HOLD_READY && ordinal>=2){
    if(!writer_events++){
      if(ordinal==2)atomic_store(&first_ready,handle);
      if(mode==HOLD_READY && ordinal==2){
        record("first-writer-ready-held");
        __real_WaitForSingleObject(writer_gate,0xffffffff);
      }
      if(mode==SPACE_WRITERS)sleep_ms(100);
    }else{
      if(ordinal==2)atomic_store(&first_completion,handle);
      atomic_store(&latest_completion,handle);
      record_value("writer-completion",ordinal);
    }
  }
  return __real_SetEvent(handle);
}
uint32_t __wrap_WaitForMultipleObjects(uint32_t count,const int64_t *handles,bool32 all,uint32_t timeout){
  static unsigned output_waits;
  unsigned wait=mode>=HOLD_READY && !ordinal && (count==2 || count==3) ? ++output_waits : 0;
  if(wait)record_value("writer-output-wait",timeout);
  uint32_t result=__real_WaitForMultipleObjects(count,handles,all,timeout);
  if(mode==RELEASE_RELAY_LATE && wait==2 && result==258){
    record("first-writer-delivery-timeout");
    SetEvent(gate);
    __real_WaitForSingleObject(atomic_load(&relay_handle),500);
  }
  if(mode==SPACE_WRITERS && wait && !result && handles[0]==atomic_load(&latest_completion))
    __real_WaitForSingleObject(atomic_load(&latest_writer_handle),500);
  return result;
}
bool32 __wrap_WriteFile(int64_t handle,const void *bytes,uint32_t size,uint32_t *written,struct NtOverlapped *operation){
  if(mode>=HOLD_READY && ordinal>=2){
    if(handle==GetStdHandle(-11))record_value("stdout-write-entered",size);
    else if(handle==GetStdHandle(-12))record_value("stderr-write-entered",size);
  }
  return __real_WriteFile(handle,bytes,size,written,operation);
}
