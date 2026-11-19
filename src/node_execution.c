/* SPDX-License-Identifier: MIT */
#include "runtime_internal.h"
#include "node_execution.h"

static JSValue performance_now(JSContext *context,JSValueConst self,int argc,JSValueConst *argv) {
  (void)argc;(void)argv;
  qaplet_runtime *runtime=JS_GetContextOpaque(context);uint64_t now;
  /* Match the Oracle's own-symbol receiver check. GetOwnProperty observes
   * Proxy descriptor traps, never the brand's value/getter; preserve throws. */
  int branded=JS_IsObject(self)&&!JS_IsFunction(context,self) ? JS_GetOwnProperty(context,NULL,self,runtime->node_performance_brand) : 0;
  if(branded<0)return JS_EXCEPTION;
  if(!branded){
    JS_ThrowTypeError(context,"performance.now requires a Performance receiver");JSValue error=JS_GetException(context);
    if(JS_DefinePropertyValueStr(context,error,"code",JS_NewString(context,"ERR_INVALID_THIS"),JS_PROP_C_W_E)<0){JS_FreeValue(context,error);return JS_EXCEPTION;}
    return JS_Throw(context,error);
  }
  pthread_mutex_lock(&runtime->mutex);
  int valid=qaplet_clock_locked(runtime,&now);
  pthread_mutex_unlock(&runtime->mutex);
  if(!valid)return JS_ThrowInternalError(context,"performance clock unavailable");
  return JS_NewFloat64(context,(double)(now-runtime->node_execution.created_ns)/1000000.0);
}
static JSValue global_performance_get(JSContext *context,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data) {
  (void)self;(void)argc;(void)argv;(void)magic;return JS_GetPropertyUint32(context,data[0],0);
}
static JSValue global_performance_set(JSContext *context,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data) {
  (void)self;(void)magic;
  return JS_SetPropertyUint32(context,data[0],0,JS_DupValue(context,argc ? argv[0] : JS_UNDEFINED))<0 ? JS_EXCEPTION : JS_UNDEFINED;
}
static int install_global_performance(JSContext *context,JSValueConst global,JSValueConst performance) {
  /* Engine-owned closure data can retire when the global accessor and all
   * saved accessor functions become unreachable; no extra Runtime value root. */
  JSValue box=JS_NewObjectProto(context,JS_NULL);
  if(JS_IsException(box))return -1;
  if(JS_DefinePropertyValueUint32(context,box,0,JS_DupValue(context,performance),JS_PROP_C_W_E)<0){JS_FreeValue(context,box);return -1;}
  JSValue get=JS_NewCFunctionData(context,global_performance_get,0,0,1,&box),set=JS_NewCFunctionData(context,global_performance_set,1,0,1,&box);JS_FreeValue(context,box);
  JSAtom atom=JS_NewAtom(context,"performance");int result=-1;
  if(JS_IsException(get)||JS_IsException(set)||!atom)goto failed;
  if(JS_DefinePropertyValueStr(context,get,"name",JS_NewString(context,"get performance"),JS_PROP_CONFIGURABLE)<0 ||
     JS_DefinePropertyValueStr(context,set,"name",JS_NewString(context,"set performance"),JS_PROP_CONFIGURABLE)<0)goto failed;
  result=JS_DefinePropertyGetSet(context,global,atom,get,set,JS_PROP_CONFIGURABLE|JS_PROP_ENUMERABLE);
  JS_FreeAtom(context,atom);return result;
failed:
  JS_FreeValue(context,get);JS_FreeValue(context,set);JS_FreeAtom(context,atom);return -1;
}
qaplet_code qaplet_node_execution_init(qaplet_runtime *runtime) {
  JSContext *context=runtime->context;
  JSValue brand=JS_NewSymbol(context,"performance",0);
  if(JS_IsException(brand))return QAPLET_MEMORY_LIMIT;
  runtime->node_performance_brand=JS_ValueToAtom(context,brand);JS_FreeValue(context,brand);
  if(!runtime->node_performance_brand)return QAPLET_MEMORY_LIMIT;
  JSValue prototype=JS_NewObject(context),exports=JS_NewObject(context),global=JS_GetGlobalObject(context);
  JSValue symbol=JS_GetPropertyStr(context,global,"Symbol"),tag=JS_GetPropertyStr(context,symbol,"toStringTag");JS_FreeValue(context,symbol);
  JSAtom tag_atom=JS_IsException(tag) ? JS_ATOM_NULL : JS_ValueToAtom(context,tag);JS_FreeValue(context,tag);
  int failed=!tag_atom||JS_IsException(prototype)||JS_IsException(exports)||JS_IsException(global);
  if(!failed)failed=JS_DefinePropertyValueStr(context,prototype,"now",JS_NewCFunction(context,performance_now,"now",0),JS_PROP_C_W_E)<0;
  if(!failed)failed=JS_DefinePropertyValue(context,prototype,tag_atom,JS_NewString(context,"Performance"),JS_PROP_CONFIGURABLE)<0;
  JS_FreeAtom(context,tag_atom);
  JSValue performance=failed ? JS_UNDEFINED : JS_NewObjectProto(context,prototype);JS_FreeValue(context,prototype);
  if(!failed)failed=JS_IsException(performance)||JS_DefinePropertyValue(context,performance,runtime->node_performance_brand,JS_TRUE,JS_PROP_C_W_E)<0;
  if(!failed)failed=JS_DefinePropertyValueStr(context,exports,"performance",JS_DupValue(context,performance),JS_PROP_C_W_E)<0;
  if(!failed)failed=install_global_performance(context,global,performance)<0;
  JS_FreeValue(context,performance);JS_FreeValue(context,global);
  if(failed){JS_FreeValue(context,exports);return QAPLET_MEMORY_LIMIT;}
  runtime->node_performance_exports=exports;return QAPLET_OK;
}
void qaplet_node_execution_dispose(qaplet_runtime *runtime) {
  JS_FreeValue(runtime->context,runtime->node_performance_exports);runtime->node_performance_exports=JS_UNDEFINED;
  JS_FreeAtom(runtime->context,runtime->node_performance_brand);runtime->node_performance_brand=JS_ATOM_NULL;
}
JSValue qaplet_node_performance_value(qaplet_runtime *runtime) {return JS_DupValue(runtime->context,runtime->node_performance_exports);}
static int initialize_performance(JSContext *context,JSModuleDef *module) {
  qaplet_runtime *runtime=JS_GetContextOpaque(context);JSValue object=qaplet_node_performance_value(runtime);
  JSValue performance=JS_GetPropertyStr(context,object,"performance");
  if(JS_IsException(performance)||JS_SetModuleExport(context,module,"performance",performance)<0){JS_FreeValue(context,object);return -1;}
  return JS_SetModuleExport(context,module,"default",object);
}
JSModuleDef *qaplet_node_performance_load(qaplet_runtime *runtime,const char *name) {
  JSModuleDef *module=JS_NewCModule(runtime->context,name,initialize_performance);
  if(!module || JS_AddModuleExport(runtime->context,module,"default")<0 || JS_AddModuleExport(runtime->context,module,"performance")<0)return NULL;
  return module;
}
