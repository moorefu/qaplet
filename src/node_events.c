/* SPDX-License-Identifier: MIT */
#include "node_events.h"
#include "node_resources.h"
#include "node_warnings.h"
#include "node_events_source.h"
#include <string.h>
#include <math.h>
typedef struct emitter {
  struct emitter *next,*previous;
  qaplet_runtime *runtime;
  JSValue state;
  uint64_t count;
} emitter;
static pthread_once_t once=PTHREAD_ONCE_INIT;
static JSClassID holder_class;
static void allocate_class(void){JS_NewClassID(&holder_class);}
static void retire_all(emitter *e){while(e->count){--e->count;qaplet_node_listener_retire(e->runtime);}}
static void holder_finalizer(JSRuntime *rt,JSValue value){
  emitter *e=JS_GetOpaque(value,holder_class);if(!e)return;
  if(e->previous)e->previous->next=e->next;else e->runtime->node_emitters=e->next;
  if(e->next)e->next->previous=e->previous;
  retire_all(e);JS_FreeValueRT(rt,e->state);js_free_rt(rt,e);
}
static void holder_mark(JSRuntime *rt,JSValueConst value,JS_MarkFunc *mark){
  emitter *e=JS_GetOpaque(value,holder_class);if(e)JS_MarkValue(rt,e->state,mark);
}
static JSValue make_holder(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if((argc!=1 && argc!=2) || !JS_IsObject(argv[0]))return JS_ThrowTypeError(c,"invalid emitter state");
  JSValue value;
  if(argc==2){
    JSValue prototype=JS_GetPrototype(c,argv[1]);if(JS_IsException(prototype))return prototype;
    value=JS_NewObjectProtoClass(c,prototype,holder_class);JS_FreeValue(c,prototype);
  }else value=JS_NewObjectClass(c,holder_class);
  if(JS_IsException(value))return value;
  emitter *e=js_mallocz(c,sizeof(*e));if(!e){JS_FreeValue(c,value);return JS_EXCEPTION;}
  e->runtime=r;e->state=JS_DupValue(c,argv[0]);e->next=r->node_emitters;
  if(e->next)e->next->previous=e;r->node_emitters=e;JS_SetOpaque(value,e);return value;
}
static JSValue holder_action(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int action){
  (void)self;emitter *e=argc ? JS_GetOpaque(argv[0],holder_class) : NULL;
  if(!e && !action)return JS_UNDEFINED;
  if(!e || JS_IsUndefined(e->state))return JS_ThrowTypeError(c,"inactive emitter");
  if(!action)return JS_DupValue(c,e->state);
  if(action==1){if(qaplet_node_listener_reserve(e->runtime,e->count))return qaplet_node_limit_error(c);++e->count;}
  else {if(!e->count)return JS_ThrowInternalError(c,"listener ownership");--e->count;qaplet_node_listener_retire(e->runtime);}
  return JS_UNDEFINED;
}
static JSValue emit_warning(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;if(argc!=3 || !JS_IsString(argv[1]) || !JS_IsString(argv[2]))return JS_ThrowTypeError(c,"invalid warning");
  const char *name=JS_ToCString(c,argv[1]);if(!name)return JS_EXCEPTION;
  const char *message=JS_ToCString(c,argv[2]);if(!message){JS_FreeCString(c,name);return JS_EXCEPTION;}
  qaplet_code code=qaplet_node_warning(JS_GetContextOpaque(c),argv[0],name,message);
  JS_FreeCString(c,name);JS_FreeCString(c,message);
  if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(c);
  if(code)return JS_ThrowInternalError(c,"warning admission failed");return JS_UNDEFINED;
}
static JSValue error_probe(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)c;(void)self;(void)argc;(void)argv;return JS_UNDEFINED;
}
static JSValue is_error(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data){
  (void)self;(void)magic;int result=argc ? JS_IsInstanceOf(c,argv[0],data[0]) : 0;
  return result<0 ? JS_EXCEPTION : JS_NewBool(c,result);
}
static JSValue make_error_test(JSContext *c){
  /* Node's error event uses instanceof Error, including objects inheriting
   * Error.prototype. Keep the intrinsic prototype independent of replacements
   * of the global Error constructor, without consulting user properties. */
  JSValue exemplar=JS_NewError(c);if(JS_IsException(exemplar))return exemplar;
  JSValue prototype=JS_GetPrototype(c,exemplar);JS_FreeValue(c,exemplar);if(JS_IsException(prototype))return prototype;
  JSValue probe=JS_NewCFunction(c,error_probe,"",0);
  if(JS_IsException(probe)){JS_FreeValue(c,prototype);return probe;}
  if(JS_DefinePropertyValueStr(c,probe,"prototype",prototype,0)<0){JS_FreeValue(c,probe);return JS_EXCEPTION;}
  JSValue result=JS_NewCFunctionData(c,is_error,1,0,1,&probe);JS_FreeValue(c,probe);return result;
}
static JSValue node_error(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;int32_t kind=0;
  if(argc!=3 || JS_ToInt32(c,&kind,argv[0]) || !JS_IsString(argv[2]))return JS_ThrowTypeError(c,"invalid error construction");
  JSValue value;
  if(kind){
    const char *message=JS_ToCString(c,argv[2]);if(!message)return JS_EXCEPTION;
    if(kind==1)JS_ThrowTypeError(c,"%s",message);else JS_ThrowRangeError(c,"%s",message);
    JS_FreeCString(c,message);value=JS_GetException(c);
  }else {value=JS_NewError(c);if(JS_IsException(value))return value;
    if(JS_DefinePropertyValueStr(c,value,"message",JS_DupValue(c,argv[2]),JS_PROP_CONFIGURABLE|JS_PROP_WRITABLE)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}}
  if(!JS_IsUndefined(argv[1]) && JS_DefinePropertyValueStr(c,value,"code",JS_DupValue(c,argv[1]),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}
  return value;
}
static JSValue default_limit(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(!argc)return JS_NewFloat64(c,qaplet_node_warning_default_get(r));
  double value=0;int kind=0;
  if(!JS_IsNumber(argv[0]))kind=1;
  else if(JS_ToFloat64(c,&value,argv[0]))return JS_EXCEPTION;
  else if(isnan(value) || value<0)kind=2;
  if(kind){
    JSValue args[]={JS_NewInt32(c,kind),JS_NewString(c,kind==1 ? "ERR_INVALID_ARG_TYPE" : "ERR_OUT_OF_RANGE"),JS_NewString(c,kind==1 ? "The maximum must be a number" : "The maximum is out of range")};
    if(JS_IsException(args[1]) || JS_IsException(args[2])){JS_FreeValue(c,args[1]);JS_FreeValue(c,args[2]);return JS_EXCEPTION;}
    JSValue error=node_error(c,JS_UNDEFINED,3,args);for(unsigned i=0;i<3;i++)JS_FreeValue(c,args[i]);return JS_IsException(error) ? error : JS_Throw(c,error);
  }
  qaplet_node_warning_default_set(r,value);return JS_UNDEFINED;
}
/* Process is an actual native EventEmitter holder. Its private state contains
 * only our own data properties; this does not consult public listener methods. */
int qaplet_node_events_has_listener(qaplet_runtime *r,JSValueConst object,const char *event,JSValueConst listener){
  emitter *e=JS_GetOpaque(object,holder_class);if(!e || JS_IsUndefined(e->state))return 0;
  JSContext *c=r->context;JSValue events=JS_GetPropertyStr(c,e->state,"events"),list=JS_GetPropertyStr(c,events,event);
  JS_FreeValue(c,events);if(JS_IsUndefined(list)){JS_FreeValue(c,list);return 0;}
  JSValue size=JS_GetPropertyStr(c,list,"length");uint32_t length=0;int found=0;
  if(JS_ToUint32(c,&length,size)<0)found=-1;JS_FreeValue(c,size);
  for(uint32_t i=0;i<length && !found;++i){JSValue value=JS_GetPropertyUint32(c,list,i);found=JS_StrictEq(c,value,listener);JS_FreeValue(c,value);}
  JS_FreeValue(c,list);return found;
}
int qaplet_node_signal_listening(qaplet_runtime *r,qaplet_signal signal){
  emitter *e=JS_GetOpaque(r->node_process_value,holder_class);
  if(!e || JS_IsUndefined(e->state))return 0;
  JSContext *c=r->context;
  /* state is an internal own data object and events has a null prototype.
   * The trusted emitter only stores nonempty lists. With interned atoms and
   * no descriptor output these native lookups cannot allocate or enter JS. */
  JSValue events=JS_GetProperty(c,e->state,r->node_events_atom);
  int listening=JS_GetOwnProperty(c,NULL,events,r->node_signal_atoms[signal==QAPLET_SIGNAL_SIGTERM]);
  JS_FreeValue(c,events);
  return listening;
}
void qaplet_node_events_shutdown(qaplet_runtime *r){
  /* Freeing a state can finalize other emitters. Find a live state
   * again after each release rather than traversing potentially retired links. */
  for(;;){emitter *e=r->node_emitters;while(e && JS_IsUndefined(e->state))e=e->next;if(!e)break;
    JSValue state=e->state;e->state=JS_UNDEFINED;retire_all(e);JS_FreeValue(r->context,state);}
}
qaplet_code qaplet_node_events_init(qaplet_runtime *r){
  JSContext *c=r->context;
  r->node_events_atom=JS_NewAtom(c,"events");
  r->node_signal_atoms[0]=JS_NewAtom(c,"SIGINT");
  r->node_signal_atoms[1]=JS_NewAtom(c,"SIGTERM");
  if(!r->node_events_atom || !r->node_signal_atoms[0] || !r->node_signal_atoms[1])return QAPLET_MEMORY_LIMIT;
  pthread_once(&once,allocate_class);
  if(!JS_IsRegisteredClass(r->engine,holder_class)){
    JSClassDef definition={"EventEmitterState",.finalizer=holder_finalizer,.gc_mark=holder_mark};
    if(JS_NewClass(r->engine,holder_class,&definition)<0)return QAPLET_MEMORY_LIMIT;
  }
  JSValue factory=JS_Eval(c,node_events_source,sizeof(node_events_source)-1,"node:events",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={JS_NewCFunction(c,make_holder,"",1),
    JS_NewCFunctionMagic(c,holder_action,"",1,JS_CFUNC_generic_magic,0),
    JS_NewCFunctionMagic(c,holder_action,"",1,JS_CFUNC_generic_magic,1),
    JS_NewCFunctionMagic(c,holder_action,"",1,JS_CFUNC_generic_magic,2),JS_NewCFunction(c,emit_warning,"",3),
    make_error_test(c),JS_NewCFunction(c,node_error,"",3),JS_NewCFunction(c,default_limit,"",0)};
  JSValue constructor=JS_UNDEFINED;
  for(unsigned i=0;i<8;++i)if(JS_IsException(args[i])){constructor=JS_EXCEPTION;goto end;}
  constructor=JS_Call(c,factory,JS_UNDEFINED,8,args);
end:
  JS_FreeValue(c,factory);for(unsigned i=0;i<8;++i)JS_FreeValue(c,args[i]);
  if(JS_IsException(constructor))return QAPLET_MEMORY_LIMIT;
  r->node_events_value=constructor;return QAPLET_OK;
}
JSValue qaplet_node_events_value(qaplet_runtime *r){
  return JS_GetPropertyStr(r->context,r->node_events_value,"EventEmitter");
}
JSValue qaplet_node_events_admission(qaplet_runtime *r){
  return JS_GetPropertyStr(r->context,r->node_events_value,"listenerAdmission");
}
void qaplet_node_events_release(qaplet_runtime *r){
  JS_FreeAtom(r->context,r->node_events_atom);
  for(unsigned i=0;i<2;++i)JS_FreeAtom(r->context,r->node_signal_atoms[i]);
  JS_FreeValue(r->context,r->node_events_value);r->node_events_value=JS_UNDEFINED;
}
static int initialize_events(JSContext *c,JSModuleDef *module){
  qaplet_runtime *r=JS_GetContextOpaque(c);JSValue constructor=qaplet_node_events_value(r);
  if(qaplet_node_builtin_set_export(c,module,constructor,"EventEmitter")<0){JS_FreeValue(c,constructor);return -1;}
  return qaplet_node_builtin_set_default(c,module,constructor);
}
JSModuleDef *qaplet_node_events_load(qaplet_runtime *r){
  JSModuleDef *module=JS_NewCModule(r->context,"node:events",initialize_events);
  if(!module || JS_AddModuleExport(r->context,module,"default")<0 || JS_AddModuleExport(r->context,module,"EventEmitter")<0)return NULL;
  return module;
}
