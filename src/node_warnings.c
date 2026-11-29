/* SPDX-License-Identifier: MIT */
#include "node_checkpoints.h"
#include "node_warnings.h"
#include "node_events.h"
#include "node_resources.h"
#include "io_internal.h"
#include <string.h>
double qaplet_node_warning_default_get(qaplet_runtime *r){return r->node_default_max_listeners;}
void qaplet_node_warning_default_set(qaplet_runtime *r,double value){r->node_default_max_listeners=value;}
typedef struct warning_record {
  struct warning_record *next;
  JSValue warning;
  qaplet_io_operation operation;
  size_t bytes;
  int active,event_pending,print_requested;
  unsigned char *text,*borrowed_text;
} warning_record;
int qaplet_node_warnings_pending(qaplet_runtime *r){return r->node_warnings!=NULL;}
int qaplet_node_warnings_ready(qaplet_runtime *r){
  for(warning_record *w=r->node_warnings;w;w=w->next)if(w->event_pending)return 1;return 0;
}
static qaplet_code submit_warning(qaplet_runtime *r,warning_record *w){
  qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;
  pthread_mutex_lock(&r->mutex);int attached=qaplet_io_standard_locked(r,2,&endpoint,NULL);pthread_mutex_unlock(&r->mutex);
  if(!attached)return QAPLET_BAD_STATE;
  r->bridge_active=1;qaplet_code code=qaplet_io_write_owned(r,&endpoint,w->text,w->bytes,w->print_requested,&w->operation);r->bridge_active=0;
  if(!code){w->borrowed_text=w->text;w->text=NULL;w->active=1;}return code;
}
static void release_queued_data(qaplet_runtime *r,size_t bytes){
  pthread_mutex_lock(&r->mutex);qaplet_operation_data_retire_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
}
static int room(qaplet_runtime *r,size_t bytes){
  pthread_mutex_lock(&r->mutex);int enough=bytes<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;pthread_mutex_unlock(&r->mutex);return enough;
}
/* A manual printer call can precede a previously queued warning event.
 * Its output belongs before that uncalled printer, even if the first warning
 * already pre-admitted IO. Copy before cancelling; IO retains its old payload
 * until physical retirement, while the new copy is separately charged. */
static qaplet_code defer_uncalled_printer(qaplet_runtime *r){
  warning_record *w=r->node_warnings;while(w && (!w->active || w->print_requested))w=w->next;
  if(!w)return QAPLET_OK;
  if(!room(r,w->bytes))return QAPLET_RESOURCE_LIMIT;
  pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_data_reserve_locked(r,w->bytes);pthread_mutex_unlock(&r->mutex);
  if(code)return code;
  unsigned char *copy=qaplet_native_alloc(r,w->bytes);
  if(!copy){release_queued_data(r,w->bytes);return QAPLET_MEMORY_LIMIT;}
  memcpy(copy,w->borrowed_text,w->bytes);
  r->bridge_active=1;code=qaplet_io_cancel(r,&w->operation,NULL);
  if(!code)code=qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;
  if(code){qaplet_native_free(r,copy,w->bytes);release_queued_data(r,w->bytes);return code;}
  w->active=0;w->operation=(qaplet_io_operation)QAPLET_IO_OPERATION_INIT;w->text=w->borrowed_text=copy;return QAPLET_OK;
}
static qaplet_code queue_text(qaplet_runtime *r,JSValueConst warning,const unsigned char *text,size_t bytes,int event){
  if(bytes>r->node_resource_limits.text_bytes || bytes>r->m2_limits.io_block_bytes || bytes>r->m2_limits.operation_data_bytes || bytes>SIZE_MAX-sizeof(warning_record))return QAPLET_RESOURCE_LIMIT;
  int printer=event ? qaplet_node_events_has_listener(r,r->node_process_value,"warning",r->node_warning_printer) : 1;
  if(printer<0)return QAPLET_JS_EXCEPTION;
  int output=printer && r->node.stdio[2]!=QAPLET_NODE_STDIO_IGNORE;
  if(!event && !output)return QAPLET_OK;
  if(!room(r,sizeof(warning_record)+bytes))return QAPLET_RESOURCE_LIMIT;
  pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_data_reserve_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
  if(code)return code;
  if(output){code=qaplet_io_prepare_owned_write(r,sizeof(warning_record)+bytes);if(code){release_queued_data(r,bytes);return code;}}
  warning_record *w=qaplet_native_alloc(r,sizeof(*w));
  if(!w){release_queued_data(r,bytes);return QAPLET_MEMORY_LIMIT;}
  memset(w,0,sizeof(*w));w->warning=JS_DupValue(r->context,warning);w->bytes=bytes;w->event_pending=event;w->print_requested=!event;
  w->operation=(qaplet_io_operation)QAPLET_IO_OPERATION_INIT;
  w->text=qaplet_native_alloc(r,bytes);
  if(!w->text){JS_FreeValue(r->context,w->warning);qaplet_native_free(r,w,sizeof(*w));release_queued_data(r,bytes);return QAPLET_MEMORY_LIMIT;}
  memcpy(w->text,text,bytes);w->borrowed_text=w->text;
  if(output && !r->node_warnings){
    /* Reserve the first write before accepting the guest listener. A deferred
     * warning can issue only after its default printer actually runs. */
    code=submit_warning(r,w);
    if(code && code!=QAPLET_BUSY){JS_FreeValue(r->context,w->warning);qaplet_native_free(r,w->text,bytes);qaplet_native_free(r,w,sizeof(*w));release_queued_data(r,bytes);return code;}
  }
  if(!event){
    code=defer_uncalled_printer(r);
    if(code){JS_FreeValue(r->context,w->warning);qaplet_native_free(r,w->text,bytes);qaplet_native_free(r,w,sizeof(*w));release_queued_data(r,bytes);return code;}
    /* Printed records preserve actual printer call order. Undelivered events
     * stay FIFO in the remaining suffix; none is delivered by a manual call. */
    warning_record *before=NULL,*after=r->node_warnings;
    while(after && after->print_requested){before=after;after=after->next;}
    w->next=after;if(before)before->next=w;else r->node_warnings=w;
    if(!after)r->node_warnings_tail=w;
  }else{
    warning_record *tail=r->node_warnings_tail;if(tail)tail->next=w;else r->node_warnings=w;r->node_warnings_tail=w;
  }
  return QAPLET_OK;
}
static qaplet_code queue_warning(qaplet_runtime *r,JSValueConst warning,const char *name,const char *message,int event){
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_BAD_STATE;
  size_t a=strlen(name),b=strlen(message);uint64_t cap=r->node_resource_limits.text_bytes;
  if(a>cap || b>cap-a || cap-a-b<3 || a>SIZE_MAX-b-3)return QAPLET_RESOURCE_LIMIT;
  size_t bytes=a+b+3;if(!room(r,bytes))return QAPLET_RESOURCE_LIMIT;
  unsigned char *text=qaplet_native_alloc(r,bytes);if(!text)return QAPLET_MEMORY_LIMIT;
  memcpy(text,name,a);memcpy(text+a,": ",2);memcpy(text+a+2,message,b);text[bytes-1]='\n';
  qaplet_code code=queue_text(r,warning,text,bytes,event);qaplet_native_free(r,text,bytes);return code;
}
qaplet_code qaplet_node_warning(qaplet_runtime *r,JSValueConst warning,const char *name,const char *message){
  if(!r->node_enabled || qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_BAD_STATE;
  /* IGNORE suppresses physical stderr only. Warning events still have bounded
   * metadata, text and operation-data ownership until owner delivery. */
  return queue_warning(r,warning,name,message,1);
}
static JSValue own_text(JSContext *c,JSValueConst value,const char *name){
  JSAtom atom=JS_NewAtom(c,name);if(!atom)return JS_EXCEPTION;
  JSPropertyDescriptor d;int found=JS_GetOwnProperty(c,&d,value,atom);JS_FreeAtom(c,atom);
  if(found<0)return JS_EXCEPTION;if(!found)return JS_UNDEFINED;
  JSValue result=!(d.flags&JS_PROP_GETSET) && JS_IsString(d.value) ? JS_DupValue(c,d.value) : JS_UNDEFINED;
  JS_FreeValue(c,d.value);JS_FreeValue(c,d.getter);JS_FreeValue(c,d.setter);return result;
}
static JSValue print_warning(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);if(!argc || !JS_IsError(c,argv[0]))return JS_UNDEFINED;
  warning_record *current=r->node_warning_delivery;qaplet_code code=QAPLET_OK;
  if(current && JS_StrictEq(c,current->warning,argv[0])){
    if(!current->print_requested){
      if(current->active)code=qaplet_io_start_owned_write(r,&current->operation);
      if(!code)current->print_requested=1;
    }else code=queue_text(r,JS_UNDEFINED,current->borrowed_text,current->bytes,0);
  }else{
    /* Manual calls to the real default listener accept branded Errors only.
     * Never invoke a getter, Proxy trap or user toString for diagnostics. */
    JSValue name=own_text(c,argv[0],"name"),message=own_text(c,argv[0],"message");
    if(JS_IsException(name) || JS_IsException(message)){JS_FreeValue(c,name);JS_FreeValue(c,message);return JS_EXCEPTION;}
    const char *a=JS_IsUndefined(name) ? "Error" : JS_ToCString(c,name),*b=JS_IsUndefined(message) ? "" : JS_ToCString(c,message);
    if(a && b)code=queue_warning(r,JS_UNDEFINED,a,b,0);
    if(!JS_IsUndefined(name) && a)JS_FreeCString(c,a);if(!JS_IsUndefined(message) && b)JS_FreeCString(c,b);
    JS_FreeValue(c,name);JS_FreeValue(c,message);if(!a || !b)return JS_EXCEPTION;
  }
  if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(c);
  if(code)return JS_ThrowInternalError(c,"warning output admission failed");return JS_UNDEFINED;
}
qaplet_code qaplet_node_warnings_init(qaplet_runtime *r){
  JSContext *c=r->context;r->node_warning_printer=JS_NewCFunction(c,print_warning,"onWarning",1);
  if(JS_IsException(r->node_warning_printer)){r->node_warning_printer=JS_UNDEFINED;return QAPLET_MEMORY_LIMIT;}
  JSValue on=JS_GetPropertyStr(c,r->node_process_value,"on"),args[]={JS_NewString(c,"warning"),r->node_warning_printer};
  JSValue result=JS_IsException(on) || JS_IsException(args[0]) ? JS_EXCEPTION : JS_Call(c,on,r->node_process_value,2,args);
  JS_FreeValue(c,on);JS_FreeValue(c,args[0]);int failed=JS_IsException(result);JS_FreeValue(c,result);return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
static qaplet_code deliver_record(qaplet_runtime *r,warning_record *w,unsigned *claimed,int sync){
  qaplet_code code=qaplet_execution_dispatch(r);if(code)return code;
  if(!sync)qaplet_node_checkpoint_delivery(r);
  *claimed=1;w->event_pending=0;warning_record *previous=r->node_warning_delivery;r->node_warning_delivery=w;
  JSContext *c=r->context;JSValue emit=JS_GetPropertyStr(c,r->node_process_value,"emit"),args[]={JS_NewString(c,"warning"),w->warning};
  JSValue result=JS_IsException(emit) || JS_IsException(args[0]) ? JS_EXCEPTION : JS_Call(c,emit,r->node_process_value,2,args);
  JS_FreeValue(c,emit);JS_FreeValue(c,args[0]);r->node_warning_delivery=previous;
  if(JS_IsException(result)){
    JSValue error=JS_GetException(c);
    if(!sync)qaplet_execution_capture_callback_exception(r,error);
    code=qaplet_execution_check(r);
    if(!code && !r->node_exit_requested)
      code=sync ? qaplet_module_exception_code(r,error) : r->execution_code;
    if(sync)JS_Throw(c,error);else JS_FreeValue(c,error);
  }
  JS_FreeValue(c,result);JS_FreeValue(c,w->warning);w->warning=JS_UNDEFINED;
  if(r->node.stdio[2]==QAPLET_NODE_STDIO_IGNORE)w->print_requested=0;
  if(w->active && !w->print_requested){
    r->bridge_active=1;qaplet_io_cancel(r,&w->operation,NULL);qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;w->active=0;
  }
  return code;
}
qaplet_code qaplet_node_warnings_deliver(qaplet_runtime *r,unsigned *claimed,uint64_t *io_budget){
  *claimed=0;warning_record *w=r->node_warnings;while(w && !w->event_pending)w=w->next;if(!w)return QAPLET_OK;
  qaplet_code code=deliver_record(r,w,claimed,0);
  /* The printer can enable a write after this slice's general I/O pump.
   * Issue that write before returning progress to a finite owner drive. */
  if(!code && io_budget && *io_budget && !r->node_exit_requested && w->active && w->print_requested){
    code=qaplet_execution_check(r);
    if(!code)qaplet_io_pump_owned_write(r,&w->operation,io_budget);
  }
  return code;
}
static void retire_record(qaplet_runtime *r,warning_record *w){
  JS_FreeValue(r->context,w->warning);
  if(w->text){qaplet_native_free(r,w->text,w->bytes);release_queued_data(r,w->bytes);}
  qaplet_native_free(r,w,sizeof(*w));
}
static void retire_delivered(qaplet_runtime *r,warning_record *w){
  if(!w->event_pending&&!w->active&&!w->print_requested){
    warning_record *previous=NULL,*at=r->node_warnings;while(at&&at!=w){previous=at;at=at->next;}
    if(previous)previous->next=w->next;else r->node_warnings=w->next;
    if(r->node_warnings_tail==w)r->node_warnings_tail=previous;retire_record(r,w);
  }
}
qaplet_code qaplet_node_warning_sync(qaplet_runtime *r,JSValueConst warning,const char *name,const char *message){
  qaplet_code code=qaplet_node_warning(r,warning,name,message);if(code)return code;
  warning_record *w=r->node_warnings_tail;unsigned claimed=0;code=deliver_record(r,w,&claimed,1);retire_delivered(r,w);
  return code;
}
qaplet_code qaplet_node_format_warning_deliver(qaplet_runtime *r){
  warning_record *w=r->node_warnings_tail;unsigned claimed=0;qaplet_code code=deliver_record(r,w,&claimed,0);retire_delivered(r,w);
  if(code){r->execution_code=code;r->node_format_warning_failed=1;}return code;
}
static void pop_warning(qaplet_runtime *r,warning_record *w){
  r->node_warnings=w->next;if(!w->next)r->node_warnings_tail=NULL;retire_record(r,w);
}
qaplet_code qaplet_node_warnings_checkpoint(qaplet_runtime *r){
  if(!r->context || r->node_exit_requested || qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_OK;
  warning_record *w=r->node_warnings;
  while(w){
    if(w->event_pending)return QAPLET_OK;
    if(w->active){
      qaplet_io_status status=QAPLET_IO_STATUS_INIT;qaplet_code code=qaplet_get_io_status(r,&w->operation,&status,NULL);if(code)return code;
      if(status.state==QAPLET_IO_PENDING)return QAPLET_OK;
      r->bridge_active=1;code=qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;if(code)return code;
      qaplet_code result=status.code;pop_warning(r,w);if(result)return result;
    }else if(!w->print_requested)pop_warning(r,w);
    else{
      qaplet_code code=submit_warning(r,w);if(code==QAPLET_BUSY || code==QAPLET_RESOURCE_LIMIT)return QAPLET_OK;
      if(code)return code;return QAPLET_OK;
    }
    w=r->node_warnings;
  }
  return QAPLET_OK;
}
void qaplet_node_warnings_shutdown(qaplet_runtime *r){
  warning_record *w=r->node_warnings;
  while(w){if(w->active){r->bridge_active=1;qaplet_io_cancel(r,&w->operation,NULL);qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;}pop_warning(r,w);w=r->node_warnings;}
}
void qaplet_node_warnings_finish(qaplet_runtime *r){
  for(warning_record *w=r->node_warnings;w;w=w->next){
    if(!w->print_requested){
      if(w->active){r->bridge_active=1;qaplet_io_cancel(r,&w->operation,NULL);qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;w->active=0;}
      continue;
    }
    qaplet_code code=w->active ? QAPLET_OK : submit_warning(r,w);
    if(!code)code=qaplet_io_finish_owned_write(r,&w->operation);
    if(code){
      /* The application exception remains primary. A physical print failure
       * during its teardown retains the existing cleanup diagnostic channel. */
      if(code==QAPLET_IO_ERROR){
        qaplet_io_status status=QAPLET_IO_STATUS_INIT;
        if(!qaplet_get_io_status(r,&w->operation,&status,NULL)){
          pthread_mutex_lock(&r->mutex);
          if(!r->cleanup_reason){r->cleanup_reason=code;r->cleanup_error=status.error;r->process_cleanup_error_domain=status.error_domain;}
          pthread_mutex_unlock(&r->mutex);
        }
      }
      return;
    }
    r->bridge_active=1;code=qaplet_io_release(r,&w->operation,NULL);r->bridge_active=0;
    if(code)return;w->active=w->print_requested=0;
  }
}
