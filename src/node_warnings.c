/* SPDX-License-Identifier: MIT */
#include "node_warnings.h"
#include "io_internal.h"
#include <string.h>
double qaplet_node_warning_default_get(qaplet_runtime *r){return r->node_default_max_listeners;}
void qaplet_node_warning_default_set(qaplet_runtime *r,double value){r->node_default_max_listeners=value;}

typedef struct warning_record {
  struct warning_record *next;
  JSValue warning;
  qaplet_io_operation operation;
  size_t bytes;
  int active;
  unsigned char *text;
} warning_record;
int qaplet_node_warnings_pending(qaplet_runtime *r){return r->node_warnings!=NULL;}
static qaplet_code submit_warning(qaplet_runtime *r,warning_record *w){
  qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;
  pthread_mutex_lock(&r->mutex);int attached=qaplet_io_standard_locked(r,2,&endpoint,NULL);pthread_mutex_unlock(&r->mutex);
  if(!attached)return QAPLET_BAD_STATE;
  r->bridge_active=1;qaplet_code code=qaplet_io_write_owned(r,&endpoint,w->text,w->bytes,&w->operation);r->bridge_active=0;
  if(!code){w->text=NULL;w->active=1;}
  return code;
}
static void release_queued_data(qaplet_runtime *r,size_t bytes){
  pthread_mutex_lock(&r->mutex);qaplet_operation_data_retire_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
}
qaplet_code qaplet_node_warning(qaplet_runtime *r,JSValueConst warning,const char *name,const char *message){
  if(!r->node_enabled || qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_BAD_STATE;
  /* IGNORE is an explicit route, including for warnings. No Host stderr access. */
  if(r->node.stdio[2]==QAPLET_NODE_STDIO_IGNORE)return QAPLET_OK;
  size_t a=strlen(name),b=strlen(message);
  uint64_t cap=r->node_resource_limits.text_bytes;
  if(a>cap || b>cap-a || cap-a-b<3 || a>SIZE_MAX-b-3)return QAPLET_RESOURCE_LIMIT;
  size_t bytes=a+b+3;
  if(bytes>r->m2_limits.io_block_bytes || bytes>r->m2_limits.operation_data_bytes ||
     bytes>SIZE_MAX-sizeof(warning_record))return QAPLET_RESOURCE_LIMIT;
  pthread_mutex_lock(&r->mutex);qaplet_code prepared=qaplet_operation_data_reserve_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
  if(prepared)return prepared;
  prepared=qaplet_io_prepare_owned_write(r,sizeof(warning_record)+bytes);
  if(prepared){release_queued_data(r,bytes);return prepared;}
  /* Queue metadata and copied bytes are actual native-storage allocations.
   * They reserve no new hidden memory pool and do not enlarge the total cap. */
  warning_record *w=qaplet_native_alloc(r,sizeof(*w));
  if(!w){release_queued_data(r,bytes);return QAPLET_MEMORY_LIMIT;}
  unsigned char *text=qaplet_native_alloc(r,bytes);
  if(!text){qaplet_native_free(r,w,sizeof(*w));release_queued_data(r,bytes);return QAPLET_MEMORY_LIMIT;}
  memset(w,0,sizeof(*w));w->warning=JS_DupValue(r->context,warning);w->bytes=bytes;
  w->text=text;
  w->operation=(qaplet_io_operation)QAPLET_IO_OPERATION_INIT;
  memcpy(w->text,name,a);memcpy(w->text+a,": ",2);memcpy(w->text+a+2,message,b);w->text[bytes-1]='\n';
  if(!r->node_warnings){
    /* The first write must pass the same real helper/handle/shared-operation
     * admission as public IO. A helper can reserve here, but physical IO waits
     * for the owner pump, after the listener registration returns. BUSY alone
     * may queue behind an already accepted write on this very endpoint. */
    qaplet_code code=submit_warning(r,w);
    if(code && code!=QAPLET_BUSY){
      JS_FreeValue(r->context,w->warning);qaplet_native_free(r,w->text,w->bytes);qaplet_native_free(r,w,sizeof(*w));release_queued_data(r,bytes);return code;
    }
  }
  warning_record *tail=r->node_warnings_tail;if(tail)tail->next=w;else r->node_warnings=w;r->node_warnings_tail=w;
  return QAPLET_OK;
}
static void pop_warning(qaplet_runtime *r,warning_record *w){
  r->node_warnings=w->next;if(!w->next)r->node_warnings_tail=NULL;
  JS_FreeValue(r->context,w->warning);
  if(w->text){qaplet_native_free(r,w->text,w->bytes);release_queued_data(r,w->bytes);}
  qaplet_native_free(r,w,sizeof(*w));
}
qaplet_code qaplet_node_warnings_checkpoint(qaplet_runtime *r){
  if(!r->context || qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_OK;
  warning_record *w=r->node_warnings;
  while(w){
    if(w->active){
      qaplet_io_status status=QAPLET_IO_STATUS_INIT;
      qaplet_code code=qaplet_get_io_status(r,&w->operation,&status,NULL);
      if(code)return code;
      if(status.state==QAPLET_IO_PENDING)return QAPLET_OK;
      r->bridge_active=1;code=qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;
      if(code)return code;
      qaplet_code result=status.code;pop_warning(r,w);if(result)return result;
    }else{
      qaplet_code code=submit_warning(r,w);
      if(code==QAPLET_BUSY || code==QAPLET_RESOURCE_LIMIT)return QAPLET_OK;
      if(code)return code;return QAPLET_OK;
    }
    w=r->node_warnings;
  }
  return QAPLET_OK;
}
void qaplet_node_warnings_shutdown(qaplet_runtime *r){
  warning_record *w=r->node_warnings;
  while(w){
    if(w->active){r->bridge_active=1;qaplet_io_cancel(r,&w->operation,NULL);qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;}
    pop_warning(r,w);w=r->node_warnings;
  }
}
