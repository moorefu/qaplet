/* SPDX-License-Identifier: MIT */
#include "node_timers.h"
#include "node_resources.h"
#include "node_warnings.h"
#include <string.h>
static JSClassID token_class;
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void classes(void){JS_NewClassID(&token_class);}
static void finalize(JSRuntime *e,JSValue v){js_free_rt(e,JS_GetOpaque(v,token_class));}
static void unused(qaplet_runtime *r,const qaplet_timer *t,void *p){(void)r;(void)t;(void)p;}
/* Concrete owner operations: create(delay,kind,callback), cancel(token),
 * ref(token,bool), refresh(token,delay), warning(name,message). No user JS
 * runs while an accepted native token or slot is being manipulated. */
static JSValue perform(JSContext *c,JSValueConst self,int argc,JSValueConst *v){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);int op=0;
  if(!argc||JS_ToInt32(c,&op,v[0]))return JS_EXCEPTION;
  if(qaplet_execution_check(r))return JS_ThrowInternalError(c,"Application terminated");
  if(op==4){
    const char *name=JS_ToCString(c,v[1]),*message=JS_ToCString(c,v[2]);
    if(!name||!message){JS_FreeCString(c,name);JS_FreeCString(c,message);return JS_EXCEPTION;}
    qaplet_code code=qaplet_node_warning(r,v[3],name,message);JS_FreeCString(c,name);JS_FreeCString(c,message);
    return !code?JS_UNDEFINED:code==QAPLET_RESOURCE_LIMIT?qaplet_node_limit_error(c):JS_EXCEPTION;
  }
  int prior=r->timer_callback_active;r->timer_callback_active=1;qaplet_code code=QAPLET_OK;
  JSValue result=JS_UNDEFINED;
  if(op==0){
    uint32_t delay,kind;if(argc<4||JS_ToUint32(c,&delay,v[1])||JS_ToUint32(c,&kind,v[2])||!JS_IsFunction(c,v[3])){r->timer_callback_active=prior;return JS_ThrowTypeError(c,"Invalid timer operation");}
    result=JS_NewObjectClass(c,token_class);
    qaplet_timer *token=JS_IsException(result)?NULL:js_mallocz(c,sizeof(*token));
    if(!token){JS_FreeValue(c,result);r->timer_callback_active=prior;return JS_EXCEPTION;}
    JS_SetOpaque(result,token);
    code=kind==2?qaplet_immediate_create(r,unused,NULL,token,NULL):kind==1?qaplet_interval_create(r,delay,unused,NULL,token,NULL):qaplet_timer_create(r,delay,unused,NULL,token,NULL);
    if(!code)qaplet_timer_bind(r,token,v[3]);
  }else{
    qaplet_timer *token=argc>1?JS_GetOpaque(v[1],token_class):NULL;
    if(token){
      if(op==1)code=qaplet_timer_cancel(r,token,NULL);
      else if(op==2)code=qaplet_timer_ref(r,token,JS_ToBool(c,v[2]),NULL);
      else if(op==3){uint32_t delay;if(JS_ToUint32(c,&delay,v[2]))code=QAPLET_INVALID_ARGUMENT;else code=qaplet_timer_refresh(r,token,delay);result=JS_NewBool(c,!code);}
      if(code==QAPLET_INVALID_HANDLE)code=QAPLET_OK;
    }
  }
  r->timer_callback_active=prior;
  if(!code)return result;
  JS_FreeValue(c,result);
  return code==QAPLET_RESOURCE_LIMIT?qaplet_node_limit_error(c):code==QAPLET_MEMORY_LIMIT?JS_ThrowOutOfMemory(c):JS_ThrowInternalError(c,"Timer operation failed");
}
qaplet_code qaplet_node_timers_init(qaplet_runtime *r){
  JSContext *c=r->context;pthread_once(&once,classes);
  JSClassDef def={"NodeTimerToken",.finalizer=finalize};if(JS_NewClass(r->engine,token_class,&def)<0)return QAPLET_MEMORY_LIMIT;
  static const char source[]=
#include "node_timers_source.h"
  ;
  JSValue factory=JS_Eval(c,source,sizeof(source)-1,"<qaplet:node-timers>",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue native=JS_NewCFunction(c,perform,"",4);
  JSValue args[]={native,r->node_abort_service};
  r->node_timers_value=JS_IsException(native)?JS_EXCEPTION:JS_Call(c,factory,JS_UNDEFINED,2,args);
  JS_FreeValue(c,native);JS_FreeValue(c,factory);return JS_IsException(r->node_timers_value)?QAPLET_MEMORY_LIMIT:QAPLET_OK;
}
void qaplet_node_timers_release(qaplet_runtime *r){JS_FreeValue(r->context,r->node_timers_value);r->node_timers_value=JS_UNDEFINED;}
JSValue qaplet_node_timers_value(qaplet_runtime *r,const char *name){
  return JS_GetPropertyStr(r->context,r->node_timers_value,!strcmp(name,"node:timers/promises")?"promises":"timers");
}
static const char *names[]={"setTimeout","clearTimeout","setInterval","clearInterval","setImmediate","clearImmediate"};
static int initialize(JSContext *c,JSModuleDef *m){qaplet_runtime *r=JS_GetContextOpaque(c);JSValue o=qaplet_node_timers_value(r,"node:timers");for(unsigned i=0;i<6;++i)if(JS_SetModuleExport(c,m,names[i],JS_GetPropertyStr(c,o,names[i]))<0){JS_FreeValue(c,o);return -1;}return JS_SetModuleExport(c,m,"default",o);}
static int initialize_promises(JSContext *c,JSModuleDef *m){qaplet_runtime *r=JS_GetContextOpaque(c);JSValue o=qaplet_node_timers_value(r,"node:timers/promises");
  const char *exports[]={"setTimeout","setImmediate"};for(unsigned i=0;i<2;++i)if(JS_SetModuleExport(c,m,exports[i],JS_GetPropertyStr(c,o,exports[i]))<0){JS_FreeValue(c,o);return -1;}return JS_SetModuleExport(c,m,"default",o);
}
JSModuleDef *qaplet_node_timers_load(qaplet_runtime *r,const char *name){
  if(!strcmp(name,"node:timers/promises")){JSModuleDef *m=JS_NewCModule(r->context,name,initialize_promises);if(!m||JS_AddModuleExport(r->context,m,"default")<0||JS_AddModuleExport(r->context,m,"setTimeout")<0||JS_AddModuleExport(r->context,m,"setImmediate")<0)return NULL;return m;}
  JSModuleDef *m=JS_NewCModule(r->context,name,initialize);if(!m||JS_AddModuleExport(r->context,m,"default")<0)return NULL;for(unsigned i=0;i<6;++i)if(JS_AddModuleExport(r->context,m,names[i])<0)return NULL;return m;}
