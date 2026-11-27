/* SPDX-License-Identifier: MIT */
#include "node_timers.h"
#include "node_resources.h"
#include "node_warnings.h"
#include <string.h>
static JSClassID token_class;
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void classes(void){JS_NewClassID(&token_class);}
struct qaplet_node_timer_token {
  qaplet_timer timer;
  qaplet_runtime *runtime;
  qaplet_node_timer_token *previous, *next;
  JSValue payload;
  JSValue state;
};

/* The owner list does not root handles. The opaque object's GC edge keeps
 * retained Timeout payloads refreshable and permits unreachable cycles to die.
 * Application shutdown can clear those edges without invoking JavaScript. */
static void retire_payload(JSRuntime *engine, qaplet_node_timer_token *token) {
  if (JS_IsUndefined(token->payload)) return;
  if (token->previous) token->previous->next = token->next;
  else token->runtime->node_timer_payloads = token->next;
  if (token->next) token->next->previous = token->previous;
  JSValue payload = token->payload;
  token->payload = JS_UNDEFINED;
  JS_FreeValueRT(engine, payload);
}
static void mark(JSRuntime *engine, JSValueConst value, JS_MarkFunc *visit) {
  qaplet_node_timer_token *token = JS_GetOpaque(value, token_class);
  if (!token) return;
  JS_MarkValue(engine, token->payload, visit);
  JS_MarkValue(engine, token->state, visit);
}
static void finalize(JSRuntime *engine, JSValue value) {
  qaplet_node_timer_token *token = JS_GetOpaque(value, token_class);
  if (!token) return;
  retire_payload(engine, token);
  JS_FreeValueRT(engine, token->state);
  js_free_rt(engine, token);
}
void qaplet_node_timers_shutdown(qaplet_runtime *runtime) {
  while (runtime->node_timer_payloads)
    retire_payload(runtime->engine, runtime->node_timer_payloads);
}
static void unused(qaplet_runtime *r,const qaplet_timer *t,void *p){(void)r;(void)t;(void)p;}
static qaplet_code schedule(qaplet_runtime *r, qaplet_timer *timer, uint32_t delay,
                            uint32_t kind, JSValueConst function) {
  qaplet_code code = kind == 2 ? qaplet_immediate_create(r, unused, NULL, timer, NULL) :
    kind == 1 ? qaplet_interval_create(r, delay, unused, NULL, timer, NULL) :
    qaplet_timer_create(r, delay, unused, NULL, timer, NULL);
  if (!code) qaplet_timer_bind(r, timer, function);
  return code;
}
/* Private owner operations. No user JS runs while an accepted native token
 * or slot is being manipulated. */
enum timer_operation { CREATE, CANCEL, REFERENCE, REFRESH, WARNING, PAYLOAD, STATE };
static JSValue perform(JSContext *c,JSValueConst self,int argc,JSValueConst *v){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);int op=0;
  if(!argc||JS_ToInt32(c,&op,v[0]))return JS_EXCEPTION;
  if(op==STATE){
    qaplet_node_timer_token *token=argc>1?JS_GetOpaque(v[1],token_class):NULL;
    return token?JS_DupValue(c,token->state):JS_UNDEFINED;
  }
  if(qaplet_execution_check(r))return JS_ThrowInternalError(c,"Application terminated");
  if(op==WARNING){
    const char *name=JS_ToCString(c,v[1]),*message=JS_ToCString(c,v[2]);
    if(!name||!message){JS_FreeCString(c,name);JS_FreeCString(c,message);return JS_EXCEPTION;}
    qaplet_code code=qaplet_node_warning(r,v[3],name,message);JS_FreeCString(c,name);JS_FreeCString(c,message);
    return !code?JS_UNDEFINED:code==QAPLET_RESOURCE_LIMIT?qaplet_node_limit_error(c):JS_EXCEPTION;
  }
  int prior=r->timer_callback_active;r->timer_callback_active=1;qaplet_code code=QAPLET_OK;
  JSValue result=JS_UNDEFINED;
  if(op==CREATE){
    uint32_t delay,kind;if(argc<6||JS_ToUint32(c,&delay,v[1])||JS_ToUint32(c,&kind,v[2])||!JS_IsFunction(c,v[3])){r->timer_callback_active=prior;return JS_ThrowTypeError(c,"Invalid timer operation");}
    result=JS_NewObjectClass(c,token_class);
    qaplet_node_timer_token *token=JS_IsException(result)?NULL:js_mallocz(c,sizeof(*token));
    if(!token){JS_FreeValue(c,result);r->timer_callback_active=prior;return JS_EXCEPTION;}
    token->runtime=r;
    token->payload=JS_UNDEFINED;
    token->state=JS_UNDEFINED;
    JS_SetOpaque(result,token);
    code=schedule(r,&token->timer,delay,kind,v[3]);
    if(!code){
      token->payload=JS_DupValue(c,v[4]);
      token->state=JS_DupValue(c,v[5]);
      token->next=r->node_timer_payloads;
      if(token->next)token->next->previous=token;
      r->node_timer_payloads=token;
    }
  }else{
    qaplet_node_timer_token *token=argc>1?JS_GetOpaque(v[1],token_class):NULL;
    if(token){
      if(op==CANCEL){
        code=qaplet_timer_cancel(r,&token->timer,NULL);
        retire_payload(r->engine,token);
      }else if(op==REFERENCE)code=qaplet_timer_ref(r,&token->timer,JS_ToBool(c,v[2]),NULL);
      else if(op==REFRESH){
        uint32_t delay,kind;
        if(argc<6||JS_ToUint32(c,&delay,v[2])||JS_ToUint32(c,&kind,v[3])||!JS_IsFunction(c,v[4]))code=QAPLET_INVALID_ARGUMENT;
        else {
          code=qaplet_timer_refresh(r,&token->timer,delay);
          if(code==QAPLET_INVALID_HANDLE){
            code=schedule(r,&token->timer,delay,kind,v[4]);
            if(!code&&!JS_ToBool(c,v[5]))code=qaplet_timer_ref(r,&token->timer,0,NULL);
          }
        }
      }else if(op==PAYLOAD){
        result=JS_DupValue(c,token->payload);
        if(JS_ToBool(c,v[2]))retire_payload(r->engine,token);
      }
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
  JSClassDef def={"NodeTimerToken",.finalizer=finalize,.gc_mark=mark};if(JS_NewClass(r->engine,token_class,&def)<0)return QAPLET_MEMORY_LIMIT;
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
