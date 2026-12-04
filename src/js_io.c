/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_checkpoints.h"
#include "js_io.h"
#include "io_internal.h"
#include "node_os_error.h"
#include "node_resources.h"
#include <math.h>

typedef struct js_endpoint js_endpoint;
typedef struct js_io_task js_io_task;
struct js_endpoint {
  js_endpoint *next;
  qaplet_io_endpoint token;
  unsigned refs;
  int writing, closed, checkpoint, control, referenced,terminal,node_standard;
  JSValue resolve, reject, resize_callback;
};
struct js_io_task {
  js_io_task *next;
  qaplet_io_operation token;
  js_endpoint *endpoint;
  unsigned refs;
  int terminal, checkpoint, waiting_read;
  size_t read_size;
  qaplet_io_operation previous_read;
  uint32_t error_domain;
  int error;
  qaplet_code code;
  JSValue resolve, reject;
};
static JSClassID endpoint_class,task_class;
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void allocate_classes(void){JS_NewClassID(&endpoint_class);JS_NewClassID(&task_class);}
static JSValue error_value(JSContext *c,qaplet_code code,uint32_t domain,int error,size_t bytes) {
  JSValue v=JS_NewError(c);if(JS_IsException(v))return v;
  if(JS_DefinePropertyValueStr(c,v,"code",JS_NewInt32(c,code),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"errorDomain",JS_NewUint32(c,domain),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"error",JS_NewInt32(c,error),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"bytesWritten",JS_NewFloat64(c,bytes),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"message",JS_NewString(c,"IO operation failed"),JS_PROP_C_W_E)<0){JS_FreeValue(c,v);return JS_EXCEPTION;}
  return v;
}
static JSValue fail(JSContext *c,qaplet_code code){if(JS_HasException(c))return JS_EXCEPTION;JSValue v=error_value(c,code,0,0,0);return JS_IsException(v) ? v : JS_Throw(c,v);}
static JSValue node_error_value(JSContext *c,qaplet_code code,uint32_t domain,int error,int writing) {
  if(code==QAPLET_RESOURCE_LIMIT){qaplet_node_limit_error(c);return JS_GetException(c);}
  const char *name="ERR_STREAM_DESTROYED";
  int number=0;
  if(code==QAPLET_IO_ERROR){
    int normalized=error;
    if(domain==QAPLET_ERROR_DOMAIN_WIN32)switch(error){
      case 6: normalized=EBADF;break;
      case 109: case 232: case 233: normalized=EPIPE;break;
      case 87: normalized=EINVAL;break;
      case 112: normalized=ENOSPC;break;
      default: normalized=EIO;break;
    }
    qaplet_node_os_identity(normalized,domain==QAPLET_ERROR_DOMAIN_WIN32 && error==5,&name,&number);
  }else if(code==QAPLET_INVALID_UTF8)name="ERR_INVALID_ARG_VALUE";
  else if(code==QAPLET_CANCELLED)name="ABORT_ERR";
  JSValue value=JS_NewError(c);
  if(JS_IsException(value))return value;
  if(JS_DefinePropertyValueStr(c,value,"code",JS_NewString(c,name),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"message",JS_NewString(c,"Standard stream operation failed"),JS_PROP_C_W_E)<0 ||
     (code==QAPLET_IO_ERROR && (JS_DefinePropertyValueStr(c,value,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E)<0 ||
      JS_DefinePropertyValueStr(c,value,"syscall",JS_NewString(c,writing ? "write" : "read"),JS_PROP_C_W_E)<0))){
    JS_FreeValue(c,value);return JS_EXCEPTION;
  }
  return value;
}
static JSValue node_terminal_error(JSContext *c,qaplet_code code,const qaplet_tty_status *status,const char *operation) {
  JSValue error=node_error_value(c,code,status->error_domain,status->error,0);
  if(JS_IsException(error))return error;
  if(status->error && (JS_SetPropertyStr(c,error,"syscall",JS_NewString(c,operation))<0 ||
      JS_DefinePropertyValueStr(c,error,"error",JS_NewInt32(c,status->error),JS_PROP_C_W_E)<0 ||
      JS_DefinePropertyValueStr(c,error,"errorDomain",JS_NewUint32(c,status->error_domain),JS_PROP_C_W_E)<0)){
    JS_FreeValue(c,error);
    return JS_EXCEPTION;
  }
  return error;
}
static JSValue copied_bytes(JSContext *c,const unsigned char *data,size_t length) {
  JSValue backing=JS_NewArrayBufferCopy(c,data,length),args[]={backing,JS_UNDEFINED,JS_UNDEFINED};
  JSValue bytes=JS_IsException(backing) ? JS_EXCEPTION : JS_NewTypedArray(c,3,args,JS_TYPED_ARRAY_UINT8);JS_FreeValue(c,backing);return bytes;
}
static void settle(qaplet_runtime *r,JSValue function,JSValue value) {
  JSValue result=JS_IsException(value) ? JS_EXCEPTION : JS_Call(r->context,function,JS_UNDEFINED,1,&value);JS_FreeValue(r->context,value);
  if(JS_IsException(result)){JSValue exception=JS_GetException(r->context);qaplet_execution_capture_callback_exception(r,exception);JS_FreeValue(r->context,exception);}JS_FreeValue(r->context,result);
}
static void release_endpoint(JSContext *c,js_endpoint *e){if(!--e->refs)js_free(c,e);}
static void endpoint_finalizer(JSRuntime *engine,JSValue value){js_endpoint *e=JS_GetOpaque(value,endpoint_class);if(e && !--e->refs)js_free_rt(engine,e);}
static void task_finalizer(JSRuntime *engine,JSValue value){js_io_task *t=JS_GetOpaque(value,task_class);if(t && !--t->refs)js_free_rt(engine,t);}
static int promise_property(JSContext *c,JSValue object,const char *name,JSValue *resolve,JSValue *reject,int internal){
  JSValue callbacks[2],promise=JS_NewPromiseCapability(c,callbacks);
  if(JS_IsException(promise))return -1;
  *resolve=callbacks[0];*reject=callbacks[1];
  /* These promises are consumed by the stdio adapter's saved intrinsic.
   * Suppress guest constructor/species lookup during native admission. */
  if(internal && JS_DefinePropertyValueStr(c,promise,"constructor",JS_UNDEFINED,0)<0){JS_FreeValue(c,promise);return -1;}
  return JS_DefinePropertyValueStr(c,object,name,promise,JS_PROP_ENUMERABLE);
}
static int endpoint_physical_pending(qaplet_runtime *r,js_endpoint *e,const qaplet_io_endpoint_status *status) {
  if(status->ended && e->terminal && e->node_standard)
    return qaplet_io_node_terminal_pending(r,&e->token);
  return status->physical_pending;
}
static void refresh_closed(qaplet_runtime *r,js_endpoint *e) {
  if(e->closed)return;qaplet_io_endpoint_status status=QAPLET_IO_ENDPOINT_STATUS_INIT;
  unsigned delivered=0;
  for(js_io_task *t=r->js_io_tasks;t;t=t->next)if(t->endpoint==e && t->terminal && t->checkpoint)++delivered;
  /* Delivered tasks retain their native handoff until the surrounding jobs
   * checkpoint. finish() invoked by one of those jobs can settle closure in
   * that same execution, without creating user work during reclamation. */
  if(qaplet_get_io_endpoint_status(r,&e->token,&status,NULL) || !status.ended ||
     endpoint_physical_pending(r,e,&status) || status.pending_handoffs>delivered)return;
  e->closed=1;e->checkpoint=1;settle(r,e->resolve,JS_UNDEFINED);
  if(r->io_js_closed)r->io_js_closed(r,&e->token);
}
/* One preallocated control record per wrapped endpoint. Native C close never
 * calls JS. Owner observation only copies public POD; delivery uses the normal
 * completion category and retains its reference until the full jobs boundary. */
static void control_counts(qaplet_runtime *r) {
  uint64_t ready=0,refs=0,handoffs=0;
  for(js_endpoint *e=r->js_io_endpoints;e;e=e->next){
    if(e->control==1 && !e->closed)++ready;
    if(e->control && e->referenced)++refs;
    if(e->control)++handoffs;
  }
  for(js_io_task *t=r->js_io_tasks;t;t=t->next)if(t->waiting_read){
    if(t->waiting_read==2)++ready;
    if(t->endpoint->referenced)++refs;
    ++handoffs;
  }
  pthread_mutex_lock(&r->mutex);r->io_js_control_ready=ready;r->io_js_control_refs=refs;r->io_js_control_handoffs=handoffs;pthread_mutex_unlock(&r->mutex);
}
void qaplet_js_io_poll(qaplet_runtime *r) {
  for(js_endpoint *e=r->js_io_endpoints;e;e=e->next){
    if(e->closed)continue;
    qaplet_io_endpoint_status status=QAPLET_IO_ENDPOINT_STATUS_INIT;
    if(qaplet_get_io_endpoint_status(r,&e->token,&status,NULL)){e->control=0;continue;}
    e->referenced=status.referenced;
    int pending=endpoint_physical_pending(r,e,&status);
    e->control=status.ended ? (!pending && !status.pending_handoffs ? 1 : (e->terminal || e->node_standard) ? 3 : 0) : 0;
  }
  /* Read demand can wait for the prior checkpoint or a completed Windows
   * child reader to release its native helper capacity. */
  for(js_io_task *t=r->js_io_tasks;t;t=t->next)if(t->waiting_read==1){
    qaplet_io_status previous=QAPLET_IO_STATUS_INIT;
    if(t->previous_read.generation && !qaplet_get_io_status(r,&t->previous_read,&previous,NULL))continue;
    if(t->endpoint->closed)t->code=QAPLET_CANCELLED;
    else {
      int retry;
      r->bridge_active=1;
      t->code=qaplet_io_read_node(r,&t->endpoint->token,t->read_size,&t->token,&retry);
      r->bridge_active=0;
      if(retry)continue;
    }
    if(t->code==QAPLET_IO_ERROR){
      qaplet_io_snapshot status=QAPLET_IO_SNAPSHOT_INIT;
      if(!qaplet_get_io_snapshot(r,&status,NULL)){t->error_domain=status.start_error_domain;t->error=status.start_error;}
    }
    t->waiting_read=t->code ? 2 : 0;
  }
  control_counts(r);
}
static int deliver_control(qaplet_runtime *r) {
  js_endpoint *e=r->js_io_endpoints;for(;e;e=e->next)if(e->control==1 && !e->closed)break;
  js_io_task *read=r->js_io_tasks;for(;read;read=read->next)if(read->waiting_read==2)break;
  if(!e && !read)return 0;
  qaplet_code code=QAPLET_OK;
  if(!r->execution_active){qaplet_execution_budget budget;code=qaplet_execution_prepare(r,NULL,&budget);if(!code)code=qaplet_execution_begin(r,&budget);if(!code)r->module_execution=0;}
  if(code || qaplet_execution_dispatch(r))return -1;
  qaplet_node_checkpoint_delivery(r);
  if(read){
    read->waiting_read=3;read->terminal=read->checkpoint=1;
    settle(r,read->reject,node_error_value(r->context,read->code,read->error_domain,read->error,0));
  }else {e->control=2;refresh_closed(r,e);}
  control_counts(r);return 1;
}
static JSValue tty_value(JSContext *c,const qaplet_tty_status *s) {
  JSValue value=JS_NewObject(c);if(JS_IsException(value))return value;
  if(JS_DefinePropertyValueStr(c,value,"columns",JS_NewUint32(c,s->columns),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"rows",JS_NewUint32(c,s->rows),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"revision",JS_NewFloat64(c,s->revision),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"active",JS_NewBool(c,s->active),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"restored",JS_NewBool(c,s->restored),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}
  return value;
}
static int deliver_resize(qaplet_runtime *r,const qaplet_io_endpoint *token,const qaplet_tty_status *status,int node) {
  js_endpoint *e=r->js_io_endpoints;
  for(;e;e=e->next)
    if(e->token.slot==token->slot && e->token.generation==token->generation &&
       e->node_standard==node && !JS_IsUndefined(e->resize_callback))break;
  if(!e)return 0;
  qaplet_code code=QAPLET_OK;
  if(!r->execution_active){qaplet_execution_budget budget;code=qaplet_execution_prepare(r,NULL,&budget);if(!code)code=qaplet_execution_begin(r,&budget);if(!code)r->module_execution=0;}
  if(code || qaplet_execution_dispatch(r))return -1;
  qaplet_node_checkpoint_delivery(r);
  JSValue function=JS_DupValue(r->context,e->resize_callback);
  JSValue value;
  if(!status->error)value=tty_value(r->context,status);
  else if(node)value=node_terminal_error(r->context,QAPLET_IO_ERROR,status,"getWindowSize");
  else value=error_value(r->context,QAPLET_IO_ERROR,status->error_domain,status->error,0);
  settle(r,function,value);
  JS_FreeValue(r->context,function);return 1;
}
static JSValue endpoint_observe_resize(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  js_endpoint *e=JS_GetOpaque(self,endpoint_class);
  if(!e || !e->node_standard || !e->terminal || !e->writing)return fail(c,QAPLET_INVALID_HANDLE);
  if(argc!=1 || !JS_IsFunction(c,argv[0]))return fail(c,QAPLET_INVALID_ARGUMENT);
  qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;
  qaplet_code code=qaplet_io_node_observe_resize(JS_GetContextOpaque(c),&e->token,&status);
  if(code)return fail(c,code);
  JS_FreeValue(c,e->resize_callback);
  e->resize_callback=JS_DupValue(c,argv[0]);
  return status.error ? JS_UNDEFINED : tty_value(c,&status);
}
static JSValue endpoint_raw(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  js_endpoint *e=JS_GetOpaque(self,endpoint_class);
  if(!e || !e->node_standard || !e->terminal || e->writing)return fail(c,QAPLET_INVALID_HANDLE);
  int raw=0;
  qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;
  qaplet_code code=qaplet_io_node_raw(JS_GetContextOpaque(c),&e->token,argc ? JS_ToBool(c,argv[0]) : -1,&raw,&status);
  if(!code)return argc ? JS_UNDEFINED : JS_NewBool(c,raw);
  JSValue error=node_terminal_error(c,code,&status,"setRawMode");
  return JS_IsException(error) ? error : JS_Throw(c,error);
}
static JSValue endpoint_terminal(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int action) {
  qaplet_runtime *r=JS_GetContextOpaque(c);js_endpoint *e=JS_GetOpaque(self,endpoint_class);if(!e)return fail(c,QAPLET_INVALID_HANDLE);
  if(action==4)return qaplet_js_terminal_acquire(c,&e->token,argc,argv);
  if((action==1 && (argc!=1 || !JS_IsFunction(c,argv[0]))) || (action!=1 && argc))return fail(c,QAPLET_INVALID_ARGUMENT);
  qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;r->bridge_active=1;
  qaplet_code code=action==0 ? qaplet_tty_get_size(r,&e->token,&status,NULL) : action==3 ? qaplet_tty_release(r,&e->token,&status,NULL) : qaplet_tty_watch_resize(r,&e->token,action==1,NULL);
  r->bridge_active=0;
  if(action==3 && (!code || code==QAPLET_BUSY))return JS_GetPropertyStr(c,self,"closed");
  if(code){JSValue error=error_value(c,code,status.error_domain,status.error,0);return JS_IsException(error) ? error : JS_Throw(c,error);}
  if(action){JS_FreeValue(c,e->resize_callback);e->resize_callback=action==1 ? JS_DupValue(c,argv[0]) : JS_UNDEFINED;return JS_UNDEFINED;}
  return tty_value(c,&status);
}
static int endpoint_retained(qaplet_runtime *r,const qaplet_io_endpoint *token) {
  /* Owner-only C metadata query. A wrapper remains here through its complete
   * close/jobs handoff, including when its JS object was garbage collected. */
  for(js_endpoint *e=r->js_io_endpoints;e;e=e->next)
    if(e->token.runtime_id==token->runtime_id && e->token.slot==token->slot && e->token.generation==token->generation)return 1;
  return 0;
}
static JSValue task_cancel(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)argc;(void)argv;js_io_task *t=JS_GetOpaque(self,task_class);if(!t)return fail(c,QAPLET_INVALID_HANDLE);
  qaplet_runtime *r=JS_GetContextOpaque(c);qaplet_code code=t->terminal ? (t->code==QAPLET_CANCELLED ? QAPLET_OK : QAPLET_ALREADY_COMPLETED) : qaplet_io_cancel(r,&t->token,NULL);
  return code ? fail(c,code) : JS_UNDEFINED;
}
static qaplet_code input_bytes(qaplet_runtime *r,JSValueConst value,JSValue *buffer,unsigned char **bytes,size_t *length,size_t maximum) {
  JSContext *c=r->context;if(!JS_IsObject(value) || JS_GetClassID(value)!=r->uint8_array_class)return QAPLET_VALUE_TYPE_UNSUPPORTED;
  size_t offset,ignored,element,backing;*buffer=JS_GetTypedArrayBuffer(c,value,&offset,&ignored,&element);
  if(JS_IsException(*buffer)){JS_FreeValue(c,JS_GetException(c));*buffer=JS_UNDEFINED;return QAPLET_VALUE_TYPE_UNSUPPORTED;}
  if(JS_GetClassID(*buffer)!=r->array_buffer_class)return QAPLET_VALUE_TYPE_UNSUPPORTED;
  JSValue size=JS_Call(c,r->typed_array_byte_length,value,0,NULL);double count=0;
  if(JS_IsException(size) || JS_ToFloat64(c,&count,size)){JS_FreeValue(c,size);return QAPLET_MEMORY_LIMIT;}JS_FreeValue(c,size);
  if(count>maximum)return QAPLET_VALUE_TOO_LARGE;
  *bytes=JS_GetArrayBuffer(c,&backing,*buffer);*length=(size_t)count;
  if(offset>backing || *length>backing-offset || (!*bytes && *length))return QAPLET_VALUE_TYPE_UNSUPPORTED;
  if(*length)*bytes+=offset;return QAPLET_OK;
}
static JSValue task_start(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)argc;(void)argv;
  js_io_task *t=JS_GetOpaque(self,task_class);
  qaplet_runtime *r=JS_GetContextOpaque(c);
  if(!t)return fail(c,QAPLET_INVALID_HANDLE);
  if(t->terminal)return JS_UNDEFINED;
  qaplet_code code=qaplet_io_start_standard_write(r,&t->token);
  return code ? fail(c,code) : JS_UNDEFINED;
}
static JSValue endpoint_operation(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int mode) {
  int writing=mode!=0,prepared=mode==2;
  qaplet_runtime *r=JS_GetContextOpaque(c);js_endpoint *e=JS_GetOpaque(self,endpoint_class);
  if(!e || (prepared && !e->node_standard))return fail(c,QAPLET_INVALID_HANDLE);
  if(argc!=1)return fail(c,QAPLET_INVALID_ARGUMENT);
  qaplet_code code=e->closed || e->writing!=writing ? QAPLET_BAD_STATE : QAPLET_OK;
  size_t length=0;unsigned char *bytes=NULL;JSValue buffer=JS_UNDEFINED;
  if(!code && writing)code=input_bytes(r,argv[0],&buffer,&bytes,&length,prepared ? r->node_resource_limits.stream_side_bytes : r->m2_limits.io_block_bytes);
  else if(!code){double n=0;if(!JS_IsNumber(argv[0]) || JS_ToFloat64(c,&n,argv[0]) || !isfinite(n) || n<1 || floor(n)!=n)code=QAPLET_INVALID_ARGUMENT;else if(n>r->m2_limits.io_block_bytes)code=QAPLET_VALUE_TOO_LARGE;else length=(size_t)n;}
  JSValue object=JS_UNDEFINED;js_io_task *t=NULL;
  if(!code){object=JS_NewObjectClass(c,task_class);if(JS_IsException(object))code=QAPLET_MEMORY_LIMIT;}
  if(!code){t=js_mallocz(c,sizeof(*t));if(!t)code=QAPLET_MEMORY_LIMIT;else {t->refs=1;t->resolve=t->reject=JS_UNDEFINED;t->token=(qaplet_io_operation)QAPLET_IO_OPERATION_INIT;JS_SetOpaque(object,t);if(promise_property(c,object,"promise",&t->resolve,&t->reject,e->node_standard)<0)code=QAPLET_MEMORY_LIMIT;}}
  if(!code && prepared && JS_DefinePropertyValueStr(c,object,"start",JS_NewCFunction(c,task_start,"",0),0)<0)code=QAPLET_MEMORY_LIMIT;
  if(!code && e->node_standard && !writing){
    for(js_io_task *previous=r->js_io_tasks;previous;previous=previous->next){
      if(previous->endpoint!=e)continue;
      if(previous->waiting_read && !previous->terminal){code=QAPLET_BUSY;break;}
      if(previous->checkpoint && previous->token.generation){
        t->waiting_read=1;t->previous_read=previous->token;t->read_size=length;break;
      }
    }
  }
  if(!code && !t->waiting_read){
    r->bridge_active=1;
    if(prepared)code=qaplet_io_prepare_standard_write(r,&e->token,bytes,length,&t->token);
    else if(writing)code=qaplet_io_write(r,&e->token,bytes,length,&t->token,NULL);
    else if(e->node_standard){
      int retry;
      code=qaplet_io_read_node(r,&e->token,length,&t->token,&retry);
      if(retry){t->waiting_read=1;t->read_size=length;code=QAPLET_OK;}
    }else code=qaplet_io_read(r,&e->token,length,&t->token,NULL);
    r->bridge_active=0;
  }
  JS_FreeValue(c,buffer);
  if(code){if(t){JS_FreeValue(c,t->resolve);JS_FreeValue(c,t->reject);}JS_FreeValue(c,object);
    if(e->node_standard && !JS_HasException(c)){
      if(code==QAPLET_RESOURCE_LIMIT || code==QAPLET_VALUE_TOO_LARGE)return qaplet_node_limit_error(c);
      qaplet_io_snapshot status=QAPLET_IO_SNAPSHOT_INIT;
      if(code==QAPLET_IO_ERROR)qaplet_get_io_snapshot(r,&status,NULL);
      JSValue error=node_error_value(c,code,status.start_error_domain,status.start_error,writing);
      return JS_IsException(error) ? error : JS_Throw(c,error);
    }
    if(code==QAPLET_IO_ERROR){qaplet_io_snapshot status=QAPLET_IO_SNAPSHOT_INIT;
      if(!qaplet_get_io_snapshot(r,&status,NULL)){JSValue error=error_value(c,code,status.start_error_domain,status.start_error,0);return JS_IsException(error) ? error : JS_Throw(c,error);}}
    return fail(c,code);}
  t->endpoint=e;++e->refs;++t->refs;t->next=r->js_io_tasks;r->js_io_tasks=t;return object;
}
static JSValue endpoint_control(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic) {
  (void)argc;(void)argv;qaplet_runtime *r=JS_GetContextOpaque(c);js_endpoint *e=JS_GetOpaque(self,endpoint_class);if(!e)return fail(c,QAPLET_INVALID_HANDLE);
  if(magic==4){qaplet_io_endpoint_status status=QAPLET_IO_ENDPOINT_STATUS_INIT;return JS_NewBool(c,!e->closed && !qaplet_get_io_endpoint_status(r,&e->token,&status,NULL) && status.referenced);}
  if(magic==1 && !e->writing)return fail(c,QAPLET_BAD_STATE);
  if(e->closed)return JS_UNDEFINED;
  r->bridge_active=1;qaplet_code code=magic==0 ? qaplet_io_close(r,&e->token,NULL) : magic==1 ? qaplet_io_finish(r,&e->token,NULL) : qaplet_io_set_ref(r,&e->token,magic==2,NULL);r->bridge_active=0;
  if(!code)refresh_closed(r,e);return code ? fail(c,code) : JS_UNDEFINED;
}
static int deliver_io(qaplet_runtime *r,const qaplet_io_operation *token) {
  js_io_task *t=r->js_io_tasks;for(;t;t=t->next)if(t->token.slot==token->slot && t->token.generation==token->generation)break;if(!t)return 0;
  qaplet_code code=QAPLET_OK;if(!r->execution_active){qaplet_execution_budget b;code=qaplet_execution_prepare(r,NULL,&b);if(!code)code=qaplet_execution_begin(r,&b);if(!code)r->module_execution=0;}
  if(code || qaplet_execution_dispatch(r))return -1;
  qaplet_node_checkpoint_delivery(r);
  qaplet_io_status status=QAPLET_IO_STATUS_INIT;if(qaplet_get_io_status(r,token,&status,NULL))return -1;
  JSContext *c=r->context;unsigned char *data=NULL;
  if(!t->endpoint->writing && status.length){data=js_malloc(c,status.length);if(!data){settle(r,t->reject,JS_EXCEPTION);t->terminal=t->checkpoint=1;t->code=QAPLET_MEMORY_LIMIT;return 1;}}
  qaplet_io_result result=QAPLET_IO_RESULT_INIT;result.buffer=data;result.capacity=t->endpoint->writing ? 0 : status.length;
  r->bridge_active=1;code=qaplet_io_copy_result(r,token,&result,NULL);r->bridge_active=0;
  JSValue value;
  if(code || result.code){
    value=t->endpoint->node_standard ? node_error_value(c,code ? code : result.code,result.error_domain,result.error,t->endpoint->writing) : error_value(c,code ? code : result.code,result.error_domain,result.error,result.length);
    if(!t->endpoint->node_standard && !t->endpoint->writing && !JS_IsException(value)){JSValue bytes=copied_bytes(c,data,code ? 0 : result.length);
      if(JS_IsException(bytes) || JS_DefinePropertyValueStr(c,value,"bytes",bytes,JS_PROP_C_W_E)<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}}
  }
  else {
    value=t->endpoint->node_standard ? JS_NewObjectProto(c,JS_NULL) : JS_NewObject(c);
    if(!JS_IsException(value) && t->endpoint->writing){if(JS_DefinePropertyValueStr(c,value,"bytesWritten",JS_NewFloat64(c,result.length),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}}
    else if(!JS_IsException(value)){
      JSValue bytes=copied_bytes(c,data,result.length);
      if(JS_IsException(bytes) || JS_DefinePropertyValueStr(c,value,"bytes",bytes,JS_PROP_C_W_E)<0 || JS_DefinePropertyValueStr(c,value,"eof",JS_NewBool(c,result.eof),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}
    }
  }
  qaplet_tty_write_status text=QAPLET_TTY_WRITE_STATUS_INIT;
  if(!JS_IsException(value) && qaplet_get_tty_write_status(r,token,&text,NULL)==QAPLET_OK){
    if(JS_DefinePropertyValueStr(c,value,"nativeUtf16Units",JS_NewFloat64(c,text.native_utf16_units),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(c,value,"partialScalar",JS_NewBool(c,text.partial_scalar),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}
  }
  js_free(c,data);t->terminal=t->checkpoint=1;t->code=code ? code : result.code;
  settle(r,t->code ? t->reject : t->resolve,value);refresh_closed(r,t->endpoint);return 1;
}
void qaplet_js_io_checkpoint(qaplet_runtime *r) {
  qaplet_io_js_checkpoint(r);
  js_io_task **at=(js_io_task **)&r->js_io_tasks;
  while(*at){js_io_task *t=*at;if(!t->checkpoint){at=&t->next;continue;}*at=t->next;
    if(t->token.generation){r->bridge_active=1;qaplet_io_release(r,&t->token,NULL);r->bridge_active=0;}
    JS_FreeValue(r->context,t->resolve);JS_FreeValue(r->context,t->reject);release_endpoint(r->context,t->endpoint);if(!--t->refs)js_free(r->context,t);
  }
  js_endpoint **ep=(js_endpoint **)&r->js_io_endpoints;
  while(*ep){js_endpoint *e=*ep;if(!e->checkpoint){ep=&e->next;continue;}*ep=e->next;JS_FreeValue(r->context,e->resolve);JS_FreeValue(r->context,e->reject);JS_FreeValue(r->context,e->resize_callback);e->resize_callback=JS_UNDEFINED;release_endpoint(r->context,e);}
  control_counts(r);
}
void qaplet_js_io_shutdown(qaplet_runtime *r) {
  js_io_task *t=r->js_io_tasks;r->js_io_tasks=NULL;
  while(t){js_io_task *next=t->next;JS_FreeValue(r->context,t->resolve);JS_FreeValue(r->context,t->reject);t->terminal=1;t->code=QAPLET_CANCELLED;release_endpoint(r->context,t->endpoint);if(!--t->refs)js_free(r->context,t);t=next;}
  js_endpoint *e=r->js_io_endpoints;r->js_io_endpoints=NULL;
  while(e){js_endpoint *next=e->next;JS_FreeValue(r->context,e->resolve);JS_FreeValue(r->context,e->reject);JS_FreeValue(r->context,e->resize_callback);e->resize_callback=JS_UNDEFINED;e->closed=1;release_endpoint(r->context,e);e=next;}
  pthread_mutex_lock(&r->mutex);r->io_js_control_ready=r->io_js_control_refs=r->io_js_control_handoffs=0;pthread_mutex_unlock(&r->mutex);
}
static const JSCFunctionListEntry endpoint_methods[]={JS_CFUNC_MAGIC_DEF("read",1,endpoint_operation,0),JS_CFUNC_MAGIC_DEF("write",1,endpoint_operation,1),JS_CFUNC_MAGIC_DEF("close",0,endpoint_control,0),JS_CFUNC_MAGIC_DEF("finish",0,endpoint_control,1),JS_CFUNC_MAGIC_DEF("ref",0,endpoint_control,2),JS_CFUNC_MAGIC_DEF("unref",0,endpoint_control,3),JS_CFUNC_MAGIC_DEF("hasRef",0,endpoint_control,4),JS_CFUNC_MAGIC_DEF("getSize",0,endpoint_terminal,0),JS_CFUNC_MAGIC_DEF("watchResize",1,endpoint_terminal,1),JS_CFUNC_MAGIC_DEF("unwatchResize",0,endpoint_terminal,2),JS_CFUNC_MAGIC_DEF("releaseTerminal",0,endpoint_terminal,3),JS_CFUNC_MAGIC_DEF("joinTerminal",2,endpoint_terminal,4)};
static JSValue new_endpoint(qaplet_runtime *r,const qaplet_io_endpoint *token,int writing,int node_standard) {
  JSContext *c=r->context;pthread_once(&once,allocate_classes);
  if(!JS_IsRegisteredClass(r->engine,endpoint_class)){
    JSClassDef e={"QapletByteEndpoint",.finalizer=endpoint_finalizer},t={"QapletIOTask",.finalizer=task_finalizer};
    if(JS_NewClass(r->engine,endpoint_class,&e)<0 || JS_NewClass(r->engine,task_class,&t)<0)return JS_EXCEPTION;
    JSValue prototype=JS_NewObject(c);if(JS_IsException(prototype))return prototype;
    if(JS_SetPropertyFunctionList(c,prototype,endpoint_methods,sizeof(endpoint_methods)/sizeof(*endpoint_methods))<0){JS_FreeValue(c,prototype);return JS_EXCEPTION;}JS_SetClassProto(c,endpoint_class,prototype);
    prototype=JS_NewObject(c);if(JS_IsException(prototype))return prototype;
    if(JS_SetPropertyStr(c,prototype,"cancel",JS_NewCFunction(c,task_cancel,"cancel",0))<0){JS_FreeValue(c,prototype);return JS_EXCEPTION;}JS_SetClassProto(c,task_class,prototype);
  }
  JSValue object=JS_NewObjectClass(c,endpoint_class);if(JS_IsException(object))return object;
  js_endpoint *e=js_mallocz(c,sizeof(*e));if(!e){JS_FreeValue(c,object);return JS_EXCEPTION;}
  e->token=*token;e->writing=writing;e->node_standard=node_standard;e->refs=1;e->resolve=e->reject=e->resize_callback=JS_UNDEFINED;JS_SetOpaque(object,e);
  qaplet_tty_status terminal=QAPLET_TTY_STATUS_INIT;e->terminal=qaplet_get_tty_status(r,token,&terminal,NULL)==QAPLET_OK;
  if(promise_property(c,object,"closed",&e->resolve,&e->reject,node_standard)<0){JS_FreeValue(c,e->resolve);JS_FreeValue(c,e->reject);JS_FreeValue(c,object);return JS_EXCEPTION;}
  if(node_standard && writing && JS_DefinePropertyValueStr(c,object,"prepare",JS_NewCFunctionMagic(c,endpoint_operation,"",1,JS_CFUNC_generic_magic,2),0)<0){
    JS_FreeValue(c,e->resolve);JS_FreeValue(c,e->reject);JS_FreeValue(c,object);return JS_EXCEPTION;
  }
  if(node_standard && e->terminal && !writing &&
     JS_DefinePropertyValueStr(c,object,"raw",JS_NewCFunction(c,endpoint_raw,"",1),0)<0){
    JS_FreeValue(c,e->resolve);JS_FreeValue(c,e->reject);JS_FreeValue(c,object);return JS_EXCEPTION;
  }
  if(node_standard && e->terminal && writing &&
     JS_DefinePropertyValueStr(c,object,"observeResize",JS_NewCFunction(c,endpoint_observe_resize,"",1),0)<0){
    JS_FreeValue(c,e->resolve);JS_FreeValue(c,e->reject);JS_FreeValue(c,object);return JS_EXCEPTION;
  }
  ++e->refs;e->next=r->js_io_endpoints;r->js_io_endpoints=e;r->io_js_deliver=deliver_io;r->io_js_control_deliver=deliver_control;r->io_js_endpoint_retained=endpoint_retained;r->tty_js_deliver=deliver_resize;return object;
}
JSValue qaplet_js_io_endpoint(qaplet_runtime *r,const qaplet_io_endpoint *token,int writing){return new_endpoint(r,token,writing,0);}
JSValue qaplet_js_io_node_endpoint(qaplet_runtime *r,const qaplet_io_endpoint *token,int writing){return new_endpoint(r,token,writing,1);}
