/* SPDX-License-Identifier: MIT */
#include "runtime_internal.h"
#include "node_execution.h"

static JSValue performance_now(JSContext *context,JSValueConst self,int argc,JSValueConst *argv) {
  (void)argc;(void)argv;
  qaplet_runtime *runtime=JS_GetContextOpaque(context);uint64_t now;
  if(!JS_IsObject(self)||JS_GetClassID(self)!=runtime->node_performance_class){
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
qaplet_code qaplet_node_execution_init(qaplet_runtime *runtime) {
  JSContext *context=runtime->context;
  const JSClassDef definition={.class_name="Performance"};
  JS_NewClassID(&runtime->node_performance_class);
  if(JS_NewClass(runtime->engine,runtime->node_performance_class,&definition)<0)return QAPLET_MEMORY_LIMIT;
  JSValue prototype=JS_NewObject(context);
  if(JS_IsException(prototype))return QAPLET_MEMORY_LIMIT;
  if(JS_DefinePropertyValueStr(context,prototype,"now",JS_NewCFunction(context,performance_now,"now",0),JS_PROP_C_W_E)<0){JS_FreeValue(context,prototype);return QAPLET_MEMORY_LIMIT;}
  JS_SetClassProto(context,runtime->node_performance_class,prototype);
  JSValue performance=JS_NewObjectClass(context,runtime->node_performance_class),exports=JS_NewObject(context),global=JS_GetGlobalObject(context);
  int failed=JS_IsException(performance)||JS_IsException(exports)||JS_IsException(global);
  if(!failed)failed=JS_DefinePropertyValueStr(context,exports,"performance",JS_DupValue(context,performance),JS_PROP_C_W_E)<0;
  if(!failed)failed=JS_DefinePropertyValueStr(context,global,"performance",JS_DupValue(context,performance),JS_PROP_C_W_E)<0;
  JS_FreeValue(context,performance);JS_FreeValue(context,global);
  if(failed){JS_FreeValue(context,exports);return QAPLET_MEMORY_LIMIT;}
  runtime->node_performance_exports=exports;return QAPLET_OK;
}
void qaplet_node_execution_dispose(qaplet_runtime *runtime) {
  JS_FreeValue(runtime->context,runtime->node_performance_exports);runtime->node_performance_exports=JS_UNDEFINED;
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
