/* SPDX-License-Identifier: MIT */
#include "node_buffer.h"
#include "node_resources.h"
#include "node_buffer_js.h"
#include <string.h>

typedef struct {qaplet_runtime *runtime;size_t capacity;} backing_record;
static int admission(JSContext *c,qaplet_runtime *r){
  if(!qaplet_execution_check(r))return 1;
  JS_ThrowInternalError(c,"Runtime execution has terminated");return 0;
}
static void changed(JSRuntime *engine,void *opaque,size_t capacity){
  (void)engine;backing_record *record=opaque;qaplet_runtime *r=record->runtime;
  pthread_mutex_lock(&r->mutex);
  r->node_resources.backing_current_bytes-=record->capacity;
  r->node_resources.backing_current_bytes+=capacity;
  if(r->node_resources.backing_current_bytes>r->node_resources.backing_peak_bytes)
    r->node_resources.backing_peak_bytes=r->node_resources.backing_current_bytes;
  record->capacity=capacity;pthread_mutex_unlock(&r->mutex);
  if(!capacity)qaplet_native_free(r,record,sizeof(*record));
}

static JSValue unsupported(JSContext *c){
  JS_ThrowTypeError(c,"Backing storage is not owned by this Runtime");JSValue e=JS_GetException(c);
  if(JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,"ERR_QAPLET_UNSUPPORTED"),JS_PROP_C_W_E)<0){JS_FreeValue(c,e);return JS_EXCEPTION;}
  return JS_Throw(c,e);
}
static JSValue adopt(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;qaplet_runtime *r=JS_GetContextOpaque(c);size_t length;
  if(!admission(c,r))return JS_EXCEPTION;
  void *data=JS_GetArrayBuffer(c,&length,argv[0]);if(!data)return JS_EXCEPTION;
  qaplet_code code=qaplet_engine_backing(r,data,0,1);
  if(code==QAPLET_UNSUPPORTED){
    JSArrayBufferStorageInfo info;
    if(JS_GetArrayBufferStorageInfo(c,argv[0],&info)){
      JS_FreeValue(c,JS_GetException(c));return unsupported(c);
    }
    if(info.observer)return info.observer==changed ? JS_DupValue(c,argv[0]) : unsupported(c);
    code=qaplet_node_backing_reserve(r,info.capacity);
    if(!code){
      backing_record *record=qaplet_native_alloc(r,sizeof(*record));
      if(!record){qaplet_node_backing_retire(r,info.capacity);return JS_ThrowOutOfMemory(c);}
      *record=(backing_record){r,info.capacity};
      if(JS_ObserveArrayBufferStorage(c,argv[0],changed,record)){
        qaplet_native_free(r,record,sizeof(*record));qaplet_node_backing_retire(r,info.capacity);return JS_EXCEPTION;
      }
    }
  }
  return code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : code ? unsupported(c) : JS_DupValue(c,argv[0]);
}
static JSValue allocate(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;qaplet_runtime *r=JS_GetContextOpaque(c);uint64_t length;
  if(!admission(c,r))return JS_EXCEPTION;
  if(JS_ToIndex(c,&length,argv[0]))return JS_EXCEPTION;
  if(!admission(c,r))return JS_EXCEPTION;
  if(length>r->node_resource_limits.buffer_bytes)return qaplet_node_limit_error(c);
  uint64_t storage=JS_ArrayBufferStorageAllocationSize(length);
  pthread_mutex_lock(&r->mutex);
  int over=storage>r->node_resource_limits.backing_bytes-r->node_resources.backing_current_bytes;
  pthread_mutex_unlock(&r->mutex);
  if(over)return qaplet_node_limit_error(c);
  JSValue arg=JS_NewInt64(c,length);
  JSValue buffer=JS_CallConstructor(c,r->node_buffer_arraybuffer,1,&arg);JS_FreeValue(c,arg);
  if(JS_IsException(buffer))return buffer;
  JSValue result=adopt(c,JS_UNDEFINED,1,&buffer);JS_FreeValue(c,buffer);return result;
}
static JSValue guard(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data){
  qaplet_runtime *r=JS_GetContextOpaque(c);uint64_t requested;size_t length;
  if(!admission(c,r))return JS_EXCEPTION;
  /* Coercion may run arbitrary JS and change/detach the backing. Re-read it
   * only after conversion, then call the saved intrinsic with a primitive. */
  if(magic && (!argc || JS_IsUndefined(argv[0]))){
    if(!JS_GetArrayBuffer(c,&length,self))return JS_EXCEPTION;requested=length;
  }else if(JS_ToIndex(c,&requested,argc ? argv[0] : JS_UNDEFINED))return JS_EXCEPTION;
  if(!admission(c,r))return JS_EXCEPTION;
  void *pointer=JS_GetArrayBuffer(c,&length,self);if(!pointer)return JS_EXCEPTION;
  qaplet_code code=qaplet_engine_backing(r,pointer,requested ? requested : 1,0);
  if(code==QAPLET_UNSUPPORTED){
    JSArrayBufferStorageInfo info;
    if(!JS_GetArrayBufferStorageInfo(c,self,&info)){
      if(info.observer==changed){
        size_t capacity=JS_ArrayBufferStorageAllocationSize(requested);
        pthread_mutex_lock(&r->mutex);
        if(capacity>info.capacity && capacity-info.capacity>r->node_resource_limits.backing_bytes-r->node_resources.backing_current_bytes)
          code=QAPLET_RESOURCE_LIMIT;
        pthread_mutex_unlock(&r->mutex);
      }
    }else JS_FreeValue(c,JS_GetException(c));
  }
  if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(c);
  JSValue arg=JS_NewInt64(c,requested);JSValue result=JS_Call(c,data[0],self,1,&arg);JS_FreeValue(c,arg);return result;
}
qaplet_code qaplet_node_buffer_init(qaplet_runtime *r){
  JSContext *c=r->context;JSValue global=JS_GetGlobalObject(c);
  r->node_buffer_exports=JS_UNDEFINED;r->node_buffer_arraybuffer=JS_GetPropertyStr(c,global,"ArrayBuffer");
  r->node_buffer_initialized=1;
  JSValue proto=JS_GetPropertyStr(c,r->node_buffer_arraybuffer,"prototype");
  const char *names[]={"resize","transfer","transferToFixedLength"};
  int failed=0;
  for(int i=0;i<3 && !failed;++i){
    JSValue original=JS_GetPropertyStr(c,proto,names[i]);
    JSValue wrapped=JS_NewCFunctionData(c,guard,1,i!=0,1,&original);JS_FreeValue(c,original);
    if(JS_IsException(wrapped) || JS_DefinePropertyValueStr(c,proto,names[i],wrapped,JS_PROP_WRITABLE|JS_PROP_CONFIGURABLE)<0)failed=1;
  }
  JS_FreeValue(c,proto);JS_FreeValue(c,global);
  if(failed)return QAPLET_MEMORY_LIMIT;
  JSValue factory=JS_Eval(c,qaplet_node_buffer_js,sizeof(qaplet_node_buffer_js)-1,"<qaplet:node-buffer>",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={JS_NewCFunction(c,allocate,"allocate",1),JS_NewCFunction(c,adopt,"adopt",1),JS_NewInt64(c,r->node_resource_limits.buffer_bytes)};
  r->node_buffer_exports=JS_Call(c,factory,JS_UNDEFINED,3,args);
  for(int i=0;i<3;++i)JS_FreeValue(c,args[i]);JS_FreeValue(c,factory);
  return JS_IsException(r->node_buffer_exports) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_buffer_dispose(qaplet_runtime *r){
  if(!r->node_buffer_initialized)return;
  JS_FreeValue(r->context,r->node_buffer_exports);JS_FreeValue(r->context,r->node_buffer_arraybuffer);
  r->node_buffer_initialized=0;
}
JSValue qaplet_node_buffer_exports(qaplet_runtime *r){return JS_DupValue(r->context,r->node_buffer_exports);}
static int initialize(JSContext *c,JSModuleDef *m){
  qaplet_runtime *r=JS_GetContextOpaque(c);JSValue value=JS_GetPropertyStr(c,r->node_buffer_exports,"Buffer");
  if(JS_SetModuleExport(c,m,"Buffer",value)<0)return -1;
  return JS_SetModuleExport(c,m,"default",JS_DupValue(c,r->node_buffer_exports));
}
JSModuleDef *qaplet_node_buffer_load(qaplet_runtime *r,const char *name){
  JSModuleDef *m=JS_NewCModule(r->context,name,initialize);
  if(!m || JS_AddModuleExport(r->context,m,"Buffer")<0 || JS_AddModuleExport(r->context,m,"default")<0)return NULL;return m;
}
