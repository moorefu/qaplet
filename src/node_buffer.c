/* SPDX-License-Identifier: MIT */
#include "node_buffer.h"
#include "node_resources.h"
#include "node_buffer_js.h"
#include <string.h>

typedef struct {qaplet_runtime *runtime;size_t capacity;} backing_record;
/* One acceptance point covers the known metadata and backing capacity. The
 * existing native allocator latches only a real calloc refusal here: its known
 * quota was already checked while the same lock remained held. */
static qaplet_code acquire_record(qaplet_runtime *r,size_t capacity,backing_record **out){
  qaplet_code code=QAPLET_OK;*out=NULL;pthread_mutex_lock(&r->mutex);
  if(r->snapshot.termination_reason)code=r->snapshot.termination_reason;
  else if(sizeof(backing_record)>r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes)code=QAPLET_RESOURCE_LIMIT;
  else code=qaplet_node_backing_reserve_locked(r,capacity);
  if(!code){
    *out=qaplet_native_alloc_locked(r,sizeof(**out));
    if(!*out){qaplet_node_backing_retire_locked(r,capacity);code=QAPLET_MEMORY_LIMIT;}
    else **out=(backing_record){r,capacity};
  }
  pthread_mutex_unlock(&r->mutex);return code;
}
static JSValue record_error(JSContext *c,qaplet_code code){
  if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(c);
  if(code==QAPLET_MEMORY_LIMIT)return JS_ThrowOutOfMemory(c);
  return JS_ThrowInternalError(c,"Runtime execution has terminated");
}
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
    backing_record *record=NULL;code=acquire_record(r,info.capacity,&record);
    if(!code){
      if(JS_ObserveArrayBufferStorage(c,argv[0],changed,record)){
        changed(r->engine,record,0);return JS_EXCEPTION;
      }
    }else return record_error(c,code);
  }
  return code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : code ? unsupported(c) : JS_DupValue(c,argv[0]);
}
static JSValue allocate(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);uint64_t length;
  if(!admission(c,r))return JS_EXCEPTION;
  if(JS_ToIndex(c,&length,argv[0]))return JS_EXCEPTION;
  if(!admission(c,r))return JS_EXCEPTION;
  if((argc<2 || JS_ToBool(c,argv[1])) && length>r->node_resource_limits.buffer_bytes)return qaplet_node_limit_error(c);
  uint64_t storage=JS_ArrayBufferStorageAllocationSize(length);
  backing_record *record=NULL;qaplet_code code=acquire_record(r,storage,&record);
  if(code)return record_error(c,code);
  JSValue arg=JS_NewInt64(c,length);
  JSValue buffer=JS_CallConstructor(c,r->node_buffer_arraybuffer,1,&arg);JS_FreeValue(c,arg);
  if(JS_IsException(buffer)){changed(r->engine,record,0);return buffer;}
  JSArrayBufferStorageInfo info;
  if(JS_GetArrayBufferStorageInfo(c,buffer,&info) || info.capacity!=storage ||
     JS_ObserveArrayBufferStorage(c,buffer,changed,record)){
    /* This private construction has not published its storage. Free that
     * actual storage first, then withdraw the provisional responsibilities. */
    JS_FreeValue(c,buffer);changed(r->engine,record,0);
    if(!JS_HasException(c))JS_ThrowInternalError(c,"inconsistent backing construction");
    return JS_EXCEPTION;
  }
  return buffer;
}
static JSValue guard(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data){
  qaplet_runtime *r=JS_GetContextOpaque(c);uint64_t requested;size_t length;
  if(!admission(c,r))return JS_EXCEPTION;
  /* The captured getter performs the intrinsic ordinary-ArrayBuffer brand
   * check. Resize also rejects a fixed receiver before numeric coercion;
   * detached resizable buffers and transfers still coerce before detachment. */
  JSValue resizable=JS_Call(c,data[1],self,0,NULL);
  if(JS_IsException(resizable))return resizable;
  int fixed=!JS_ToBool(c,resizable);JS_FreeValue(c,resizable);
  if(!magic && fixed)return JS_ThrowTypeError(c,"ArrayBuffer is not resizable");
  /* Coercion may run arbitrary JS and change/detach the backing. Re-read it
   * only after conversion, then call the saved intrinsic with a primitive. */
  if(magic && (!argc || JS_IsUndefined(argv[0]))){
    if(!JS_GetArrayBuffer(c,&length,self))return JS_EXCEPTION;requested=length;
  }else if(JS_ToIndex(c,&requested,argc ? argv[0] : JS_UNDEFINED))return JS_EXCEPTION;
  if(!admission(c,r))return JS_EXCEPTION;
  if(JS_IsImmutableArrayBuffer(self)==1)return JS_ThrowTypeError(c,"ArrayBuffer is immutable");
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
/* Private scalar reinterpretation for borrowed float methods on indexed
 * objects. JavaScript retains conversion/validation/index access order; these
 * helpers own no backing, storage, resource or public SDK interface. */
_Static_assert(sizeof(float)==sizeof(uint32_t) && sizeof(double)==sizeof(uint64_t),"IEEE scalar storage sizes");
static JSValue number_bits(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;double value;int32_t width,upper;
  if(!admission(c,JS_GetContextOpaque(c)))return JS_EXCEPTION;
  if(JS_ToFloat64(c,&value,argv[0]) || JS_ToInt32(c,&width,argv[1]) || JS_ToInt32(c,&upper,argv[2]))return JS_EXCEPTION;
  if(width==4){float single=(float)value;uint32_t bits;memcpy(&bits,&single,sizeof(bits));return JS_NewUint32(c,bits);}
  uint64_t bits;memcpy(&bits,&value,sizeof(bits));return JS_NewUint32(c,upper ? bits>>32 : bits);
}
static JSValue bits_number(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;uint32_t low,high;int32_t width;
  if(!admission(c,JS_GetContextOpaque(c)))return JS_EXCEPTION;
  if(JS_ToUint32(c,&low,argv[0]) || JS_ToUint32(c,&high,argv[1]) || JS_ToInt32(c,&width,argv[2]))return JS_EXCEPTION;
  if(width==4){float value;memcpy(&value,&low,sizeof(value));return JS_NewFloat64(c,value);}
  uint64_t bits=((uint64_t)high<<32)|low;double value;memcpy(&value,&bits,sizeof(value));return JS_NewFloat64(c,value);
}
qaplet_code qaplet_node_buffer_init(qaplet_runtime *r){
  JSContext *c=r->context;JSValue global=JS_GetGlobalObject(c);
  r->node_buffer_exports=JS_UNDEFINED;r->node_buffer_arraybuffer=JS_GetPropertyStr(c,global,"ArrayBuffer");
  r->node_buffer_stream=JS_UNDEFINED;
  r->node_buffer_initialized=1;
  JSValue proto=JS_GetPropertyStr(c,r->node_buffer_arraybuffer,"prototype");
  const char *names[]={"resize","transfer","transferToFixedLength","transferToImmutable"};
  JSPropertyDescriptor descriptor={0,JS_UNDEFINED,JS_UNDEFINED,JS_UNDEFINED};
  JSAtom atom=JS_NewAtom(c,"resizable");
  int failed=!atom || JS_GetOwnProperty(c,&descriptor,proto,atom)!=1;
  JS_FreeAtom(c,atom);JS_FreeValue(c,descriptor.value);JS_FreeValue(c,descriptor.setter);
  for(size_t i=0;i<sizeof(names)/sizeof(names[0]) && !failed;++i){
    JSValue original=JS_GetPropertyStr(c,proto,names[i]);
    JSValue data[]={original,descriptor.getter};
    JSValue wrapped=JS_NewCFunctionData(c,guard,i ? 0 : 1,i!=0,2,data);JS_FreeValue(c,original);
    if(JS_IsException(wrapped) || JS_DefinePropertyValueStr(c,proto,names[i],wrapped,JS_PROP_WRITABLE|JS_PROP_CONFIGURABLE)<0)failed=1;
  }
  JS_FreeValue(c,descriptor.getter);JS_FreeValue(c,proto);JS_FreeValue(c,global);
  if(failed)return QAPLET_MEMORY_LIMIT;
  JSValue factory=JS_Eval(c,qaplet_node_buffer_js,sizeof(qaplet_node_buffer_js)-1,"<qaplet:node-buffer>",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={JS_NewCFunction(c,allocate,"allocate",1),JS_NewCFunction(c,adopt,"adopt",1),JS_NewInt64(c,r->node_resource_limits.buffer_bytes),
    JS_NewCFunction(c,number_bits,"numberBits",3),JS_NewCFunction(c,bits_number,"bitsNumber",3)};
  r->node_buffer_stream=JS_NewObjectProto(c,JS_NULL);
  JSValue arguments[]={args[0],args[1],args[2],args[3],args[4],r->node_buffer_stream};
  r->node_buffer_exports=JS_IsException(r->node_buffer_stream) ? JS_EXCEPTION :
    JS_Call(c,factory,JS_UNDEFINED,6,arguments);
  for(int i=0;i<5;++i)JS_FreeValue(c,args[i]);JS_FreeValue(c,factory);
  return JS_IsException(r->node_buffer_exports) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_buffer_dispose(qaplet_runtime *r){
  if(!r->node_buffer_initialized)return;
  JS_FreeValue(r->context,r->node_buffer_exports);JS_FreeValue(r->context,r->node_buffer_arraybuffer);
  JS_FreeValue(r->context,r->node_buffer_stream);
  r->node_buffer_initialized=0;
}
JSValue qaplet_node_buffer_exports(qaplet_runtime *r){return JS_DupValue(r->context,r->node_buffer_exports);}
static int initialize(JSContext *c,JSModuleDef *m){
  qaplet_runtime *r=JS_GetContextOpaque(c);
  if(qaplet_node_builtin_set_export(c,m,r->node_buffer_exports,"Buffer")<0)return -1;
  return qaplet_node_builtin_set_default(c,m,JS_DupValue(c,r->node_buffer_exports));
}
JSModuleDef *qaplet_node_buffer_load(qaplet_runtime *r,const char *name){
  JSModuleDef *m=JS_NewCModule(r->context,name,initialize);
  if(!m || JS_AddModuleExport(r->context,m,"Buffer")<0 || JS_AddModuleExport(r->context,m,"default")<0)return NULL;return m;
}
