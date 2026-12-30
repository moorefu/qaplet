/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_checkpoints.h"
#include "node_child_process_source.h"
#include "node_events.h"
#include "node_resources.h"
#include "node_os_error.h"
#include "node_process.h"
#include "runtime_internal.h"
#include "js_io.h"
#include <limits.h>
#include <math.h>
#include <signal.h>
#include <string.h>
#include <strings.h>
extern int __mkntpath(const char *,char16_t *);
extern uint32_t GetFileAttributes(const char16_t *);

typedef struct js_process js_process;
struct js_process {
  js_process *next;
  qaplet_process token;
  unsigned refs;
  int exited, reaped, closed, checkpoint, node;
  qaplet_code code;
  qaplet_io_endpoint stdio[3];
  unsigned ended[3];
  JSValue exit_resolve, exit_reject, close_resolve, close_reject;
};
static JSClassID process_class;
static pthread_once_t classes_once=PTHREAD_ONCE_INIT;
static JSValue unsupported_child(JSContext *,const char *);
static JSValue spawn_failure(JSContext *,const qaplet_process_status *);
static void allocate_classes(void) {JS_NewClassID(&process_class);}
static JSValue operation_error(JSContext *c,qaplet_code code,uint32_t domain,int error) {
  JSValue v=JS_NewError(c);
  if(JS_IsException(v))return v;
  if(JS_DefinePropertyValueStr(c,v,"code",JS_NewInt32(c,code),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"errorDomain",JS_NewUint32(c,domain),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"error",JS_NewInt32(c,error),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,v,"message",JS_NewString(c,"Asynchronous operation failed"),JS_PROP_C_W_E)<0){JS_FreeValue(c,v);return JS_EXCEPTION;}
  return v;
}
static JSValue fail(JSContext *c,qaplet_code code) {
  if(JS_HasException(c))return JS_EXCEPTION;
  JSValue error=operation_error(c,code,0,0);
  return JS_IsException(error) ? error : JS_Throw(c,error);
}
static void settle(qaplet_runtime *r,JSValue function,JSValue value) {
  JSValue result=JS_IsException(value) ? JS_EXCEPTION : JS_Call(r->context,function,JS_UNDEFINED,1,&value);
  JS_FreeValue(r->context,value);
  if(JS_IsException(result)){
    JSValue exception=JS_GetException(r->context);
    qaplet_execution_capture_callback_exception(r,exception);
    JS_FreeValue(r->context,exception);
  }
  JS_FreeValue(r->context,result);
}
static int begin_delivery(qaplet_runtime *r) {
  qaplet_code code=QAPLET_OK;
  if(!r->execution_active){qaplet_execution_budget b;code=qaplet_execution_prepare(r,NULL,&b);if(!code)code=qaplet_execution_begin(r,&b);if(!code)r->module_execution=0;}
  if(code || qaplet_execution_dispatch(r))return 0;
  qaplet_node_checkpoint_delivery(r);return 1;
}
static void free_process_values(qaplet_runtime *r,js_process *p) {
  JS_FreeValue(r->context,p->exit_resolve);JS_FreeValue(r->context,p->exit_reject);
  JS_FreeValue(r->context,p->close_resolve);JS_FreeValue(r->context,p->close_reject);
  p->exit_resolve=p->exit_reject=p->close_resolve=p->close_reject=JS_UNDEFINED;
}
static void process_finalizer(JSRuntime *engine,JSValue value) {
  js_process *p=JS_GetOpaque(value,process_class);if(p && !--p->refs)js_free_rt(engine,p);
}
static JSValue process_method(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic) {
  (void)argc;(void)argv;qaplet_runtime *r=JS_GetContextOpaque(c);js_process *p=JS_GetOpaque(self,process_class);
  if(!p)return fail(c,QAPLET_INVALID_HANDLE);
  qaplet_code code=QAPLET_OK;
  if(magic==5){
    double ms;
    if(!p->node || argc!=1 || !JS_IsNumber(argv[0]) || JS_ToFloat64(c,&ms,argv[0]) ||
       !(ms>=1 && ms<=INT_MAX) || (int)ms!=ms)return fail(c,QAPLET_INVALID_ARGUMENT);
    code=qaplet_process_group_grace(r,&p->token,(int)ms);
    if(code==QAPLET_ALREADY_COMPLETED)return JS_FALSE;
    return code ? fail(c,code) : JS_TRUE;
  }
  if(magic==4){
    if(!p->node || argc!=1)return fail(c,QAPLET_INVALID_ARGUMENT);
    int32_t value;
    if(JS_ToInt32(c,&value,argv[0]))return JS_EXCEPTION;
    qaplet_process_status failure=QAPLET_PROCESS_STATUS_INIT;
    code=qaplet_process_signal(r,&p->token,value==9 ? SIGKILL : value==15 ? SIGTERM : 0,&failure);
    if(code==QAPLET_UNSUPPORTED)return unsupported_child(c,"Child signal is unavailable on this platform");
    if(code==QAPLET_ALREADY_COMPLETED)return JS_FALSE;
    if(code==QAPLET_PROCESS_ERROR){
      JSValue record=spawn_failure(c,&failure);
      if(JS_IsException(record))return record;
      JSValue error=JS_GetPropertyStr(c,record,"startupError");JS_FreeValue(c,record);
      if(JS_IsException(error))return error;
      if(JS_DefinePropertyValueStr(c,error,"syscall",JS_NewString(c,"kill"),JS_PROP_C_W_E)<0){JS_FreeValue(c,error);return JS_EXCEPTION;}
      return JS_Throw(c,error);
    }
    return code ? fail(c,code) : JS_TRUE;
  }
  if(!magic)code=p->exited ? (p->code==QAPLET_CANCELLED ? QAPLET_OK : QAPLET_ALREADY_COMPLETED) : qaplet_process_cancel(r,&p->token,NULL);
  else if(magic==3){qaplet_process_status status=QAPLET_PROCESS_STATUS_INIT;return JS_NewBool(c,!p->closed && !qaplet_get_process_status(r,&p->token,&status,NULL) && status.referenced);}
  else if(!p->closed){r->bridge_active=1;code=qaplet_process_set_ref(r,&p->token,magic==1,NULL);r->bridge_active=0;}
  return code ? fail(c,code) : JS_UNDEFINED;
}
static void process_closed(qaplet_runtime *r,js_process *p) {
  if(!p->closed && p->exited && p->reaped && p->ended[0] && p->ended[1] && p->ended[2]){p->closed=p->checkpoint=1;settle(r,p->close_resolve,JS_UNDEFINED);}
}
static void endpoint_closed(qaplet_runtime *r,const qaplet_io_endpoint *token) {
  for(js_process *p=r->js_processes;p;p=p->next)for(int i=0;i<3;++i)
    if(p->stdio[i].runtime_id==token->runtime_id && p->stdio[i].slot==token->slot && p->stdio[i].generation==token->generation){p->ended[i]=1;process_closed(r,p);}
}
static int deliver_process(qaplet_runtime *r,const qaplet_process *token) {
  js_process *p=r->js_processes;
  for(;p;p=p->next)if(p->token.slot==token->slot && p->token.generation==token->generation)break;
  if(!p)return 0;if(!begin_delivery(r))return -1;
  qaplet_process_status status=QAPLET_PROCESS_STATUS_INIT;
  qaplet_code code=qaplet_get_process_status(r,token,&status,NULL);if(code)return -1;
  p->exited=1;p->reaped=status.reaped;p->code=status.code;
  const char *sweep=NULL;
  int signal=p->node ? qaplet_process_node_signal(r,token,&sweep) : status.native_signal;
  JSValue value=status.code ? operation_error(r->context,status.code,status.error_domain,status.error) : JS_NewObject(r->context);
  if(!JS_IsException(value)){
    if(JS_DefinePropertyValueStr(r->context,value,"code",JS_NewInt32(r->context,status.code),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(r->context,value,"exited",JS_NewBool(r->context,status.exited),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(r->context,value,"reaped",JS_NewBool(r->context,status.reaped),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(r->context,value,"exitCode",JS_NewUint32(r->context,status.native_exit_code),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(r->context,value,"signal",JS_NewUint32(r->context,signal),JS_PROP_C_W_E)<0 ||
       (sweep && JS_DefinePropertyValueStr(r->context,value,"groupCleanup",JS_NewString(r->context,sweep),JS_PROP_C_W_E)<0) ||
       JS_DefinePropertyValueStr(r->context,value,"errorDomain",JS_NewUint32(r->context,status.error_domain),JS_PROP_C_W_E)<0 ||
       JS_DefinePropertyValueStr(r->context,value,"error",JS_NewInt32(r->context,status.error),JS_PROP_C_W_E)<0){JS_FreeValue(r->context,value);value=JS_EXCEPTION;}
  }
  settle(r,status.code ? p->exit_reject : p->exit_resolve,value);
  process_closed(r,p);
  return 1;
}
void qaplet_js_async_checkpoint(qaplet_runtime *r) {
  qaplet_process_js_checkpoint(r);
  js_process **at=(js_process **)&r->js_processes;
  while(*at){js_process *p=*at;if(!p->checkpoint){at=&p->next;continue;}
    r->bridge_active=1;qaplet_code code=qaplet_process_release(r,&p->token,NULL);r->bridge_active=0;
    if(code==QAPLET_BUSY){at=&p->next;continue;}
    *at=p->next;free_process_values(r,p);if(!--p->refs)js_free(r->context,p);
  }
}
void qaplet_js_async_shutdown(qaplet_runtime *r) {
  js_process *p=r->js_processes;r->js_processes=NULL;
  while(p){js_process *next=p->next;free_process_values(r,p);p->closed=1;if(!--p->refs)js_free(r->context,p);p=next;}
}
static qaplet_code string(qaplet_runtime *r,JSValueConst value,qaplet_string *out) {
  if(!JS_IsString(value))return QAPLET_INVALID_ARGUMENT;
  qaplet_code code=qaplet_js_string_size(r,value,&out->length);if(code)return code;
  out->data=JS_ToCStringLen(r->context,&out->length,value);return out->data ? QAPLET_OK : QAPLET_MEMORY_LIMIT;
}
static void free_strings(JSContext *c,qaplet_string *v,size_t n) {for(size_t i=0;i<n;++i)JS_FreeCString(c,v[i].data);js_free(c,v);}
static qaplet_code strings(qaplet_runtime *r,JSValueConst v,qaplet_string **out,size_t *count,uint64_t maximum) {
  JSContext *c=r->context;if(!JS_IsArray(c,v))return QAPLET_INVALID_ARGUMENT;
  JSValue length=JS_GetPropertyStr(c,v,"length");uint32_t n=0;
  if(JS_IsException(length) || JS_ToUint32(c,&n,length)){JS_FreeValue(c,length);return QAPLET_INVALID_ARGUMENT;}JS_FreeValue(c,length);
  if(n>maximum || n>r->m2_limits.process_data_bytes)return QAPLET_RESOURCE_LIMIT;
  qaplet_string *items=js_mallocz(c,(n ? n : 1)*sizeof(*items));if(!items)return QAPLET_MEMORY_LIMIT;
  qaplet_code code=QAPLET_OK;size_t i=0;
  for(;i<n;++i){JSValue item=JS_GetPropertyUint32(c,v,i);code=string(r,item,&items[i]);JS_FreeValue(c,item);if(code)break;}
  if(code){free_strings(c,items,i);return code;}*out=items;*count=n;return QAPLET_OK;
}
static qaplet_code environment(qaplet_runtime *r,JSValueConst v,qaplet_string **out,size_t *count) {
  JSContext *c=r->context;
  if(JS_IsArray(c,v))return strings(r,v,out,count,r->m2_limits.process_data_bytes);
  if(!JS_IsObject(v) || JS_IsNull(v))return QAPLET_INVALID_ARGUMENT;
  JSPropertyEnum *keys=NULL;uint32_t n=0;
  if(JS_GetOwnPropertyNames(c,&keys,&n,v,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY)<0)return QAPLET_JS_EXCEPTION;
  qaplet_code code=n>r->m2_limits.process_data_bytes ? QAPLET_RESOURCE_LIMIT : QAPLET_OK;
  qaplet_string *items=NULL;size_t used=0,total=0;
  if(!code){items=js_mallocz(c,(n ? n : 1)*sizeof(*items));if(!items)code=QAPLET_MEMORY_LIMIT;}
  for(uint32_t i=0;i<n && !code;++i){
    JSValue key=JS_AtomToValue(c,keys[i].atom),value=JS_GetProperty(c,v,keys[i].atom);size_t key_bytes=0,value_bytes=0;
    if(!JS_IsString(value))code=QAPLET_INVALID_ARGUMENT;
    if(!code)code=qaplet_js_string_size(r,key,&key_bytes);
    if(!code)code=qaplet_js_string_size(r,value,&value_bytes);
    if(!code && (key_bytes>r->m2_limits.process_data_bytes-total || value_bytes+2>r->m2_limits.process_data_bytes-total-key_bytes))code=QAPLET_RESOURCE_LIMIT;
    if(!code){total+=key_bytes+value_bytes+2;const char *key_text=JS_ToCStringLen(c,&key_bytes,key),*value_text=JS_ToCStringLen(c,&value_bytes,value);
      if(!key_text || !value_text)code=QAPLET_MEMORY_LIMIT;
      else if(!key_bytes || memchr(key_text,'=',key_bytes) || memchr(key_text,0,key_bytes))code=QAPLET_INVALID_ARGUMENT;
      if(!code){char *text=js_malloc(c,key_bytes+value_bytes+1);if(!text)code=QAPLET_MEMORY_LIMIT;
        else {memcpy(text,key_text,key_bytes);text[key_bytes]='=';memcpy(text+key_bytes+1,value_text,value_bytes);JSValue pair=JS_NewStringLen(c,text,key_bytes+value_bytes+1);js_free(c,text);
          if(JS_IsException(pair))code=QAPLET_MEMORY_LIMIT;else {items[used].data=JS_ToCStringLen(c,&items[used].length,pair);if(!items[used].data)code=QAPLET_MEMORY_LIMIT;}JS_FreeValue(c,pair);if(!code)++used;
        }
      }
      JS_FreeCString(c,key_text);JS_FreeCString(c,value_text);
    }
    JS_FreeValue(c,key);JS_FreeValue(c,value);
  }
  for(uint32_t i=0;i<n;++i)JS_FreeAtom(c,keys[i].atom);js_free(c,keys);
  if(code){free_strings(c,items,used);return code;}*out=items;*count=n;return QAPLET_OK;
}
static int promise_property(JSContext *c,JSValue object,const char *name,JSValue *resolve,JSValue *reject,int internal) {
  JSValue callbacks[2],promise=JS_NewPromiseCapability(c,callbacks);
  if(JS_IsException(promise))return -1;
  *resolve=callbacks[0];*reject=callbacks[1];
  if(internal && JS_DefinePropertyValueStr(c,promise,"constructor",JS_UNDEFINED,0)<0){JS_FreeValue(c,promise);return -1;}
  return JS_DefinePropertyValueStr(c,object,name,promise,JS_PROP_ENUMERABLE);
}
static JSValue spawn_failure(JSContext *c,const qaplet_process_status *status) {
  int error=status->error;
  if(status->error_domain==QAPLET_ERROR_DOMAIN_WIN32)switch(error){
    case 2:case 3:case 267:error=ENOENT;break;
    case 5:error=EACCES;break;
    case 8:case 14:error=ENOMEM;break;
    case 87:case 193:case 216:error=EINVAL;break;
    case 206:error=ENAMETOOLONG;break;
    default:error=EIO;break;
  }
  const char *name;int number;
  qaplet_node_os_identity(error,status->error_domain==QAPLET_ERROR_DOMAIN_WIN32 && status->error==5,&name,&number);
  JSValue value=JS_NewError(c),record=JS_NewObjectProto(c,JS_NULL);
  if(JS_IsException(value) || JS_IsException(record) ||
     JS_DefinePropertyValueStr(c,value,"code",JS_NewString(c,name),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,value,"message",JS_NewString(c,name),JS_PROP_C_W_E)<0){
    JS_FreeValue(c,value);JS_FreeValue(c,record);return JS_EXCEPTION;
  }
  if(JS_DefinePropertyValueStr(c,record,"startupError",value,0)<0){JS_FreeValue(c,record);return JS_EXCEPTION;}
  return record;
}
static JSValue unsupported_child(JSContext *c,const char *message) {
  JSValue error=JS_NewError(c);
  if(JS_IsException(error))return error;
  if(JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,"ERR_QAPLET_UNSUPPORTED"),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,error,"message",JS_NewString(c,message),JS_PROP_C_W_E)<0){JS_FreeValue(c,error);return JS_EXCEPTION;}
  return JS_Throw(c,error);
}
static JSValue start_process(qaplet_runtime *r,const qaplet_process_options *o,int node,const char *search) {
  JSContext *c=r->context;
  JSValue object=JS_NewObjectClass(c,process_class);
  if(JS_IsException(object))return object;
  js_process *p=js_mallocz(c,sizeof(*p));
  if(!p){JS_FreeValue(c,object);return JS_EXCEPTION;}
  p->refs=1;p->node=node;p->token=(qaplet_process)QAPLET_PROCESS_INIT;
  p->exit_resolve=p->exit_reject=p->close_resolve=p->close_reject=JS_UNDEFINED;
  JS_SetOpaque(object,p);
  qaplet_code code=QAPLET_OK;
  if(promise_property(c,object,"exited",&p->exit_resolve,&p->exit_reject,node)<0 ||
     promise_property(c,object,"closed",&p->close_resolve,&p->close_reject,node)<0)code=QAPLET_MEMORY_LIMIT;
  qaplet_process_status status=QAPLET_PROCESS_STATUS_INIT;
  if(!code){
    r->bridge_active=1;
    code=node ? qaplet_process_spawn_node(r,o,search,&p->token,&status) : qaplet_process_spawn(r,o,&p->token,&status,NULL);
    r->bridge_active=0;
  }
  if(code){
    free_process_values(r,p);JS_FreeValue(c,object);
    if(node && (code==QAPLET_RESOURCE_LIMIT || code==QAPLET_VALUE_TOO_LARGE))return qaplet_node_limit_error(c);
    if(node && code==QAPLET_UNSUPPORTED)return unsupported_child(c,"Child stdio route cannot be inherited safely");
    if(node && status.error_domain && code==QAPLET_PROCESS_ERROR)return spawn_failure(c,&status);
    if(status.error_domain){JSValue error=operation_error(c,code,status.error_domain,status.error);return JS_IsException(error) ? error : JS_Throw(c,error);}
    return fail(c,code);
  }
  ++p->refs;p->next=r->js_processes;r->js_processes=p;
  const char *names[]={"stdin","stdout","stderr"};
  for(int i=0;i<3;++i)p->ended[i]=o->stdio[i]!=QAPLET_PROCESS_PIPE;
  for(int i=0;i<3 && !code;++i)if(!p->ended[i]){
    p->stdio[i]=(qaplet_io_endpoint)QAPLET_IO_ENDPOINT_INIT;
    r->bridge_active=1;code=qaplet_process_get_stdio(r,&p->token,i,&p->stdio[i],NULL);r->bridge_active=0;
  }
  for(int i=0;i<3 && !code;++i){
    JSValue endpoint=p->ended[i] ? JS_NULL : node ? qaplet_js_io_node_endpoint(r,&p->stdio[i],i==0) : qaplet_js_io_endpoint(r,&p->stdio[i],i==0);
    if(JS_IsException(endpoint) || JS_DefinePropertyValueStr(c,object,names[i],endpoint,JS_PROP_ENUMERABLE)<0)code=QAPLET_MEMORY_LIMIT;
  }
  if(!code && node && JS_DefinePropertyValueStr(c,object,"pid",JS_NewInt64(c,qaplet_process_pid(r,&p->token)),0)<0)code=QAPLET_MEMORY_LIMIT;
  if(!code && node && JS_DefinePropertyValueStr(c,object,"startupError",JS_UNDEFINED,0)<0)code=QAPLET_MEMORY_LIMIT;
  if(!code && node && JS_DefinePropertyValueStr(c,object,"kill",JS_NewCFunctionMagic(c,process_method,"",1,JS_CFUNC_generic_magic,4),0)<0)code=QAPLET_MEMORY_LIMIT;
  if(!code && node && (o->flags&QAPLET_NODE_PROCESS_GROUP) &&
     JS_DefinePropertyValueStr(c,object,"groupGrace",JS_NewCFunctionMagic(c,process_method,"",1,JS_CFUNC_generic_magic,5),0)<0)code=QAPLET_MEMORY_LIMIT;
  if(!code)return object;
  qaplet_process_cancel(r,&p->token,NULL);
  JS_FreeValue(c,object);return fail(c,code);
}
static JSValue js_spawn(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(argc<1 || argc>2)return fail(c,QAPLET_INVALID_ARGUMENT);
  qaplet_process_options o=QAPLET_PROCESS_OPTIONS_INIT;
  qaplet_code code=string(r,argv[0],&o.path);qaplet_string *args=NULL,*env=NULL;
  if(!code && argc==2 && (!JS_IsObject(argv[1]) || JS_IsNull(argv[1])))code=QAPLET_INVALID_ARGUMENT;
  const char *names[]={"argv","env","cwd","stdio"};
  for(int i=0;i<4 && !code && argc==2;++i){JSValue v=JS_GetPropertyStr(c,argv[1],names[i]);
    if(JS_IsException(v))code=QAPLET_JS_EXCEPTION;
    else if(!JS_IsUndefined(v)){
      if(i==0){code=strings(r,v,&args,&o.argc,r->m2_limits.process_arguments);o.argv=args;}
      if(i==1){code=environment(r,v,&env,&o.env_count);o.env=env;o.flags|=QAPLET_PROCESS_REPLACE_ENV;}
      if(i==2)code=string(r,v,&o.cwd);
      if(i==3){
        if(!JS_IsArray(c,v))code=QAPLET_INVALID_ARGUMENT;
        else {JSValue size=JS_GetPropertyStr(c,v,"length");uint32_t n=0;if(JS_IsException(size) || JS_ToUint32(c,&n,size) || n!=3)code=QAPLET_INVALID_ARGUMENT;JS_FreeValue(c,size);}
        for(int j=0;j<3 && !code;++j){JSValue mode=JS_GetPropertyUint32(c,v,j);qaplet_string text={0};code=string(r,mode,&text);
          if(!code){if(text.length==4 && !memcmp(text.data,"pipe",4))o.stdio[j]=QAPLET_PROCESS_PIPE;else if(text.length==7 && !memcmp(text.data,"inherit",7))o.stdio[j]=QAPLET_PROCESS_INHERIT;else if(text.length==6 && !memcmp(text.data,"ignore",6))o.stdio[j]=QAPLET_PROCESS_IGNORE;else code=QAPLET_INVALID_ARGUMENT;}
          JS_FreeCString(c,text.data);JS_FreeValue(c,mode);
        }
      }
    }JS_FreeValue(c,v);
  }
  JSValue object=code ? fail(c,code) : start_process(r,&o,0,NULL);
  JS_FreeCString(c,o.path.data);JS_FreeCString(c,o.cwd.data);free_strings(c,args,o.argc);free_strings(c,env,o.env_count);
  return object;
}
static int initialize_process(JSContext *c,JSModuleDef *module) {return JS_SetModuleExport(c,module,"spawn",JS_NewCFunction(c,js_spawn,"spawn",2));}
static const JSCFunctionListEntry process_methods[]={JS_CFUNC_MAGIC_DEF("cancel",0,process_method,0),JS_CFUNC_MAGIC_DEF("ref",0,process_method,1),JS_CFUNC_MAGIC_DEF("unref",0,process_method,2),JS_CFUNC_MAGIC_DEF("hasRef",0,process_method,3)};
static int initialize_process_class(qaplet_runtime *r) {
  pthread_once(&classes_once,allocate_classes);JSClassDef definition={"QapletProcess",.finalizer=process_finalizer};
  if(JS_IsRegisteredClass(r->engine,process_class))return 0;
  if(JS_NewClass(r->engine,process_class,&definition)<0)return -1;
  JSValue prototype=JS_NewObject(r->context);if(JS_IsException(prototype))return -1;
  if(JS_SetPropertyFunctionList(r->context,prototype,process_methods,sizeof(process_methods)/sizeof(*process_methods))<0){JS_FreeValue(r->context,prototype);return -1;}
  JS_SetClassProto(r->context,process_class,prototype);r->process_js_deliver=deliver_process;
  r->io_js_closed=endpoint_closed;
  return 0;
}
JSModuleDef *qaplet_process_load(qaplet_runtime *r) {
  if(initialize_process_class(r)<0)return NULL;
  JSModuleDef *module=JS_NewCModule(r->context,"qaplet:process",initialize_process);
  if(module && JS_AddModuleExport(r->context,module,"spawn")<0)return NULL;return module;
}
static const char *search_path(const qaplet_string *env,size_t count) {
  for(size_t i=0;i<count;++i)
    if(env[i].length>=5 && !(IsWindows() ? strncasecmp(env[i].data,"PATH=",5) : memcmp(env[i].data,"PATH=",5)))
      return env[i].data+5;
  return NULL;
}
static int windows_executable(const char *path) {
  char16_t wide[PATH_MAX];
  if(__mkntpath(path,wide)<0)return 0;
  uint32_t value=GetFileAttributes(wide);
  return value!=UINT32_MAX && !(value&0x10);
}
static int windows_candidate(const qaplet_process_context *view,const char *cwd,const char *directory,size_t n,const char *name,int exact,char *path,size_t capacity){
  char relative[PATH_MAX];
  size_t file=strlen(name);
  if(file+5>=sizeof(relative) || n>=sizeof(relative)-file-5)return 0;
  memcpy(relative,directory,n);
  if(n && !strchr("/\\:",relative[n-1]))relative[n++]='\\';
  memcpy(relative+n,name,file+1);
  if(exact && qaplet_node_process_join(view,cwd,relative,path,capacity) && windows_executable(path))return 1;
  size_t ext=n+file;
  if(relative[ext-1]!='.')relative[ext++]='.';
  const char *extensions[]={"com","exe"};
  for(unsigned i=0;i<2;++i){
    memcpy(relative+ext,extensions[i],4);
    if(qaplet_node_process_join(view,cwd,relative,path,capacity) && windows_executable(path))return 1;
  }
  return 0;
}
static int windows_lookup(const qaplet_process_context *view,const char *cwd,const char *file,const char *search,char *path,size_t capacity){
  const char *name=file;
  for(const char *p=file;*p;++p)if(strchr("/\\:",*p))name=p+1;
  if(!*name || !strcmp(name,"."))return 0;
  const char *extension=strchr(name,'.');
  int exact=extension && extension[1];
  if(name!=file)return windows_candidate(view,cwd,file,name-file,name,1,path,capacity);
  if(windows_candidate(view,cwd,"",0,name,exact,path,capacity))return 1;
  for(const char *entry=search;entry && *entry;){
    const char *end=entry;
    if(*entry=='"' || *entry=='\''){
      end=strchr(entry+1,*entry);
      if(!end)end=entry+strlen(entry);
      ++entry;
    }
    end+=strcspn(end,";");
    size_t n=end-entry;
    if(n && (entry[n-1]=='"' || entry[n-1]=='\''))--n;
    if(n && windows_candidate(view,cwd,entry,n,name,exact,path,capacity))return 1;
    if(!*end)break;
    entry=end+1;
  }
  return 0;
}
static JSValue node_spawn(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;(void)argc;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  qaplet_process_options options=QAPLET_PROCESS_OPTIONS_INIT;
  qaplet_string *args=NULL,*env=NULL,file={0},directory={0};
  qaplet_process_context *view=NULL;
  qaplet_code code=string(r,argv[0],&file);
  if(!code && file.length>r->node.limits.path_bytes)code=QAPLET_RESOURCE_LIMIT;
  if(!code)code=strings(r,argv[1],&args,&options.argc,r->m2_limits.process_arguments);
  if(!code && !JS_IsNull(argv[2]) && !JS_IsUndefined(argv[2]))code=string(r,argv[2],&directory);
  if(!code && directory.length>r->node.limits.path_bytes)code=QAPLET_RESOURCE_LIMIT;
  if(!code && !JS_IsUndefined(argv[3]))code=environment(r,argv[3],&env,&options.env_count);
  for(int i=0;i<3 && !code;++i){
    JSValue mode=JS_GetPropertyUint32(c,argv[4],i);
    if(JS_IsException(mode) || JS_ToUint32(c,&options.stdio[i],mode))code=QAPLET_INVALID_ARGUMENT;
    JS_FreeValue(c,mode);
    if(options.stdio[i]==QAPLET_PROCESS_INHERIT && r->node.stdio[i]==QAPLET_NODE_STDIO_IGNORE)
      options.stdio[i]=QAPLET_PROCESS_IGNORE;
  }
  if(!code)code=qaplet_node_process_capture(r,&view);
  char cwd[PATH_MAX],resolved[PATH_MAX];
  size_t capacity=r->node.limits.path_bytes<sizeof(cwd) ? r->node.limits.path_bytes+1 : sizeof(cwd);
  if(!code && !qaplet_node_process_join(view,view->cwd,directory.data ? directory.data : "",cwd,capacity))code=QAPLET_RESOURCE_LIMIT;
  const char *search=NULL;
  qaplet_process_status failure=QAPLET_PROCESS_STATUS_INIT;
  options.argv=args;
  options.path=file;
  options.flags=QAPLET_PROCESS_REPLACE_ENV;
  if(argc==6 && JS_IsBool(argv[5]) && JS_ToBool(c,argv[5]))options.flags|=QAPLET_NODE_PROCESS_GROUP;
  if(!code){
    options.cwd=(qaplet_string){cwd,strlen(cwd)};
    if(env){options.env=env;}
    else {options.env=view->env;options.env_count=view->env_count;}
    search=search_path(options.env,options.env_count);
    if(IsWindows()){
      /* Executable resolution can fail before native submission. Check the
       * caller's input first; native admission checks the resolved path too. */
      code=qaplet_process_preflight_node(r,&options);
      if(!code){
        if(!search)search=search_path(view->env,view->env_count);
        if(windows_lookup(view,cwd,file.data,search,resolved,capacity))options.path=(qaplet_string){resolved,strlen(resolved)};
        else {code=QAPLET_PROCESS_ERROR;failure.error_domain=QAPLET_ERROR_DOMAIN_WIN32;failure.error=2;}
      }
    }else if(strchr(file.data,'/'))search=NULL;
    else if(!search)search="/usr/bin:/bin";
  }
  JSValue value;
  if(failure.error)value=spawn_failure(c,&failure);
  else if(code==QAPLET_RESOURCE_LIMIT || code==QAPLET_VALUE_TOO_LARGE)value=qaplet_node_limit_error(c);
  else value=code ? fail(c,code) : start_process(r,&options,1,search);
  qaplet_node_process_capture_release(r,view);
  JS_FreeCString(c,file.data);JS_FreeCString(c,directory.data);
  free_strings(c,args,options.argc);
  if(env)free_strings(c,env,options.env_count);
  return value;
}
#if defined(QAPLET_APP_MODES) && defined(__x86_64__)
void qaplet_desktop_window(qaplet_runtime *, const qaplet_process *);

static JSValue desktop_window(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  js_process *p = argc == 1 ? JS_GetOpaque(argv[0], process_class) : NULL;
  if (p && p->node && !p->closed && !p->exited)
    qaplet_desktop_window(JS_GetContextOpaque(c), &p->token);
  return JS_UNDEFINED;
}
#endif

static const char *const child_exports[]={"spawn","execFile","ChildProcess"};
qaplet_code qaplet_node_child_process_init(qaplet_runtime *r) {
  JSContext *c=r->context;
  if(initialize_process_class(r)<0)return QAPLET_MEMORY_LIMIT;
  JSValue factory=JS_Eval(c,node_child_process_source,sizeof(node_child_process_source)-1,"node:child_process",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue limits=JS_NewArray(c);
  if(JS_IsException(limits) ||
     JS_SetPropertyUint32(c,limits,0,JS_NewInt64(c,r->node_resource_limits.exec_stdout_bytes))<0 ||
     JS_SetPropertyUint32(c,limits,1,JS_NewInt64(c,r->node_resource_limits.exec_stderr_bytes))<0 ||
     JS_SetPropertyUint32(c,limits,2,JS_NewInt64(c,r->node_resource_limits.buffer_bytes))<0){
    JS_FreeValue(c,limits);JS_FreeValue(c,factory);return QAPLET_MEMORY_LIMIT;
  }
  JSValue args[]={qaplet_node_events_value(r),JS_DupValue(c,r->node_stream_stdio),
                  qaplet_node_internal_defer(c),JS_NewCFunction(c,node_spawn,"",6),
                  JS_NewBool(c,IsWindows()),JS_NewInt64(c,r->m2_limits.process_arguments-1),
                  JS_DupValue(c,r->node_abort_service),limits,JS_DupValue(c,r->node_buffer_stream),
#if defined(QAPLET_APP_MODES) && defined(__x86_64__)
                  IsWindows() ? JS_NewCFunction(c,desktop_window,"",1) : JS_UNDEFINED
#else
                  JS_UNDEFINED
#endif
  };
  _Static_assert(sizeof(args)/sizeof(*args) == QAPLET_CHILD_FACTORY_ARITY,
                 "child process service count");
  JSValue value=JS_EXCEPTION;
  const unsigned length=sizeof(args)/sizeof(*args);
  int failed=0;
  for(unsigned i=0;i<length;++i)failed|=JS_IsException(args[i]);
  if(!failed)value=JS_Call(c,factory,JS_UNDEFINED,length,args);
  for(unsigned i=0;i<length;++i)JS_FreeValue(c,args[i]);
  JS_FreeValue(c,factory);
  if(JS_IsException(value))return QAPLET_MEMORY_LIMIT;
  r->node_child_process_value=value;
  return QAPLET_OK;
}
JSValue qaplet_node_child_process_value(qaplet_runtime *r) {
  return JS_GetPropertyStr(r->context,r->node_child_process_value,"api");
}
static int initialize_node_child(JSContext *c,JSModuleDef *module) {
  JSValue value=qaplet_node_child_process_value(JS_GetContextOpaque(c));
  if(JS_IsException(value))return -1;
  for(unsigned i=0;i<sizeof(child_exports)/sizeof(*child_exports);++i)
    if(qaplet_node_builtin_set_export(c,module,value,child_exports[i])<0){JS_FreeValue(c,value);return -1;}
  return qaplet_node_builtin_set_default(c,module,value);
}
JSModuleDef *qaplet_node_child_process_load(qaplet_runtime *r) {
  JSModuleDef *module=JS_NewCModule(r->context,"node:child_process",initialize_node_child);
  if(!module || JS_AddModuleExport(r->context,module,"default")<0)return NULL;
  for(unsigned i=0;i<sizeof(child_exports)/sizeof(*child_exports);++i)
    if(JS_AddModuleExport(r->context,module,child_exports[i])<0)return NULL;
  return module;
}
