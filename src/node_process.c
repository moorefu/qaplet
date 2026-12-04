/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_process.h"
#include "node_events.h"
#include "node_warnings.h"
#include "node_resources.h"
#include "node_process_source.h"
#include "version_generated.h"
#include <string.h>
#include <unistd.h>
#include <sys/utsname.h>
#include "libc/dce.h"

static const char *platform(void){return IsWindows() ? "win32" : IsXnu() ? "darwin" : IsFreebsd() ? "freebsd" : IsOpenbsd() ? "openbsd" : IsNetbsd() ? "netbsd" : "linux";}
static const char *architecture(void){
#ifdef __aarch64__
  return "arm64";
#else
  return "x64";
#endif
}
static JSValue os_fact(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int kind){
  (void)self;(void)argc;(void)argv;
  if(kind>=5)return qaplet_node_process_directory(c,kind==5);
  if(kind==0)return JS_NewString(c,platform());
  if(kind==1)return JS_NewString(c,architecture());
  if(kind==4){const unsigned short probe=1;return JS_NewString(c,*(const unsigned char *)&probe ? "LE" : "BE");}
  if(kind==3 && IsWindows())return qaplet_node_process_os_release(JS_GetContextOpaque(c));
  struct utsname facts;
  if(uname(&facts))return JS_ThrowInternalError(c,"OS identity unavailable");
  return JS_NewString(c,kind==2 ? (IsWindows() ? "Windows_NT" : facts.sysname) : facts.release);
}
static int property(JSContext *c,JSValueConst object,const char *name,JSValue value){return JS_IsException(value) ? -1 : JS_DefinePropertyValueStr(c,object,name,value,JS_PROP_C_W_E);}
static int readonly_property(JSContext *c,JSValueConst object,const char *name,JSValue value){return JS_IsException(value) ? -1 : JS_DefinePropertyValueStr(c,object,name,value,JS_PROP_CONFIGURABLE|JS_PROP_ENUMERABLE);}
static JSValue temporary_fallback(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;(void)argv;return qaplet_node_process_directory(c,2);
}
static JSValue bounded_path(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;if(!argc)return JS_UNDEFINED;
  if(JS_IsString(argv[0])){
    size_t bytes=0;const char *text=JS_ToCStringLen(c,&bytes,argv[0]);if(!text)return JS_EXCEPTION;JS_FreeCString(c,text);
    qaplet_runtime *r=JS_GetContextOpaque(c);if(bytes>r->node.limits.path_bytes)return qaplet_node_limit_error(c);
  }
  return JS_DupValue(c,argv[0]);
}
static JSValue exit_control(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int terminate){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);int32_t code=0;
  if(argc && !JS_IsUndefined(argv[0]) && JS_ToInt32(c,&code,argv[0]))return JS_EXCEPTION;
  if(qaplet_execution_check(r))return JS_Terminate(c,JS_TERMINATION_CORE);
  pthread_mutex_lock(&r->mutex);
  /* Stop and accepted application exit share this publication boundary. A
   * producer may publish stop after the clock check and before this lock. */
  if(r->snapshot.termination_reason){pthread_mutex_unlock(&r->mutex);return JS_Terminate(c,JS_TERMINATION_CORE);}
  r->node.exit_code=code;
  if(!terminate && argc>1 && JS_ToBool(c,argv[1]))r->node_failure_exit_code_set=1;
  if(terminate){
    r->node_exit_requested=1;r->event_accepting=0;
    r->node.application=QAPLET_APP_FINISHED;
    r->node.application_reason=r->node_natural_reason ? r->node_natural_reason : QAPLET_APP_REASON_EXIT;
  }
  pthread_mutex_unlock(&r->mutex);
  return terminate ? JS_Terminate(c,JS_TERMINATION_APPLICATION) : JS_UNDEFINED;
}
static int install_exit(qaplet_runtime *r){
  JSContext *c=r->context;JSValue factory=JS_Eval(c,node_exit_source,sizeof(node_exit_source)-1,"node:process",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return -1;
  JSValue args[]={r->node_process_value,
    JS_NewCFunctionMagic(c,exit_control,"",1,JS_CFUNC_generic_magic,0),
    JS_NewCFunctionMagic(c,exit_control,"",1,JS_CFUNC_generic_magic,1)};
  JSValue result=JS_IsException(args[1])||JS_IsException(args[2]) ? JS_EXCEPTION : JS_Call(c,factory,JS_UNDEFINED,3,args);
  JS_FreeValue(c,args[1]);JS_FreeValue(c,args[2]);JS_FreeValue(c,factory);
  if(JS_IsException(result))return -1;
  r->node_exit_hooks=result;
  return 0;
}
static JSValue call_process_hook(qaplet_runtime *r, const char *name,
                                 int argc, JSValueConst *argv){
  JSContext *c=r->context;
  JSValue hook=JS_GetPropertyStr(c,r->node_exit_hooks,name);
  if(JS_IsException(hook))return hook;
  JSValue result=JS_Call(c,hook,JS_UNDEFINED,argc,argv);
  JS_FreeValue(c,hook);
  return result;
}
JSValue qaplet_node_process_exit_hook(qaplet_runtime *r, qaplet_application_reason reason){
  if(!reason)return call_process_hook(r,"beforeExit",0,NULL);
  JSValue unsettled=JS_NewBool(r->context,reason==QAPLET_APP_REASON_UNSETTLED_ENTRY);
  return call_process_hook(r,"finalExit",1,&unsettled);
}
JSValue qaplet_node_process_signal(qaplet_runtime *r, const char *name, int number){
  JSValue args[]={JS_NewString(r->context,name),JS_NewInt32(r->context,number)};
  if(JS_IsException(args[0]))return JS_EXCEPTION;
  JSValue result=call_process_hook(r,"signal",2,args);
  JS_FreeValue(r->context,args[0]);
  return result;
}
JSValue qaplet_node_process_uncaught(qaplet_runtime *r, JSValueConst error, int from_promise){
  JSValueConst args[]={error,JS_NewBool(r->context,from_promise)};
  return call_process_hook(r,"uncaughtException",2,args);
}
JSValue qaplet_node_process_rejection(qaplet_runtime *r, JSValueConst promise,
                                      JSValueConst reason, uint64_t sequence, int late){
  if(late){
    JSValueConst args[]={promise,JS_NewFloat64(r->context,(double)sequence)};
    return call_process_hook(r,"rejectionHandled",2,args);
  }
  JSValueConst args[]={reason,promise};
  return call_process_hook(r,"unhandledRejection",2,args);
}
JSValue qaplet_node_process_wrap_rejection(qaplet_runtime *r, JSValueConst reason){
  return call_process_hook(r,"wrapRejection",1,&reason);
}
static JSValue windows_tmpdir(qaplet_runtime *r){
  JSContext *c=r->context;JSValue factory=JS_Eval(c,node_process_source,sizeof(node_process_source)-1,"node:os",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return factory;
  JSValue args[]={JS_DupValue(c,r->node_process_value),JS_NewCFunction(c,temporary_fallback,"",0),JS_NewCFunction(c,bounded_path,"",1)};
  JSValue result=JS_EXCEPTION;
  if(!JS_IsException(args[1]) && !JS_IsException(args[2]))result=JS_Call(c,factory,JS_UNDEFINED,3,args);
  for(unsigned i=0;i<3;++i)JS_FreeValue(c,args[i]);JS_FreeValue(c,factory);
  if(JS_IsException(result))return result;
  JSValue method=JS_GetPropertyUint32(c,result,0);r->node_os_error_proto=JS_GetPropertyUint32(c,result,1);JS_FreeValue(c,result);
  if(JS_IsException(r->node_os_error_proto)){r->node_os_error_proto=JS_UNDEFINED;JS_FreeValue(c,method);return JS_EXCEPTION;}
  JSValue exemplar=JS_NewError(c);
  if(JS_IsException(exemplar)){JS_FreeValue(c,method);return JS_EXCEPTION;}
  r->node_os_error_class=JS_GetClassID(exemplar);JS_FreeValue(c,exemplar);return method;
}
qaplet_code qaplet_node_process_init(qaplet_runtime *r){
  qaplet_code code=qaplet_node_process_view_init(r);if(code)return code;
  JSContext *c=r->context;JSValue ctor=qaplet_node_events_value(r);
  r->node_process_value=JS_CallConstructor(c,ctor,0,NULL);JS_FreeValue(c,ctor);
  if(JS_IsException(r->node_process_value)){r->node_process_value=JS_UNDEFINED;return QAPLET_MEMORY_LIMIT;}
  if((code=qaplet_node_warnings_init(r)))return code;
  if(install_exit(r))return QAPLET_MEMORY_LIMIT;
  JSValue process=r->node_process_value,versions=JS_NewObject(c),release=JS_NewObject(c);
  if(JS_IsException(versions) || JS_IsException(release))goto failed;
  if(property(c,versions,"qaplet",JS_NewString(c,QAPLET_RUNTIME_VERSION))<0 ||
     property(c,versions,"quickjs",JS_NewString(c,QAPLET_ENGINE_COMMIT))<0 ||
     property(c,release,"name",JS_NewString(c,"qaplet"))<0)goto failed;
  if(property(c,process,"env",qaplet_node_process_environment(r))<0)goto failed;
  if(readonly_property(c,process,"versions",JS_DupValue(c,versions))<0 || readonly_property(c,process,"release",JS_DupValue(c,release))<0 ||
     readonly_property(c,process,"version",JS_NewString(c,"v" QAPLET_RUNTIME_VERSION))<0 ||
     readonly_property(c,process,"pid",JS_NewInt64(c,getpid()))<0 || readonly_property(c,process,"platform",JS_NewString(c,platform()))<0 ||
     readonly_property(c,process,"arch",JS_NewString(c,architecture()))<0)goto failed;
  JS_FreeValue(c,versions);JS_FreeValue(c,release);
  JSValue arguments=JS_NewArray(c);if(JS_IsException(arguments))return QAPLET_MEMORY_LIMIT;
  for(size_t i=0;i<r->initial_argc;++i){
    JSValue value=JS_NewStringLen(c,r->initial_argv[i].data,r->initial_argv[i].length);
    if(JS_IsException(value) || JS_DefinePropertyValueUint32(c,arguments,i,value,JS_PROP_C_W_E)<0){JS_FreeValue(c,arguments);return QAPLET_MEMORY_LIMIT;}
  }
  if(property(c,process,"argv",arguments)<0 || property(c,process,"execPath",qaplet_node_process_executable_value(r))<0)return QAPLET_MEMORY_LIMIT;
  if(property(c,process,"cwd",JS_NewCFunctionMagic(c,qaplet_node_process_cwd,"cwd",0,JS_CFUNC_generic_magic,0))<0 ||
     property(c,process,"chdir",JS_NewCFunctionMagic(c,qaplet_node_process_cwd,"chdir",1,JS_CFUNC_generic_magic,1))<0)return QAPLET_MEMORY_LIMIT;
  r->node_os_value=JS_NewObject(c);if(JS_IsException(r->node_os_value)){r->node_os_value=JS_UNDEFINED;return QAPLET_MEMORY_LIMIT;}
  const char *names[]={"platform","arch","type","release","endianness","homedir","tmpdir"};
  for(unsigned i=0;i<7;++i)if(property(c,r->node_os_value,names[i],i==6 && IsWindows() ? windows_tmpdir(r) : JS_NewCFunctionMagic(c,os_fact,names[i],0,JS_CFUNC_generic_magic,i))<0)return QAPLET_MEMORY_LIMIT;
  if(readonly_property(c,r->node_os_value,"EOL",JS_NewString(c,IsWindows() ? "\r\n" : "\n"))<0)return QAPLET_MEMORY_LIMIT;
  JSValue global=JS_GetGlobalObject(c);
  int result=property(c,global,"process",JS_DupValue(c,process));JS_FreeValue(c,global);
  return result<0 ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
failed:
  JS_FreeValue(c,versions);JS_FreeValue(c,release);return QAPLET_MEMORY_LIMIT;
}
void qaplet_node_process_release(qaplet_runtime *r){
  JS_FreeValue(r->context,r->node_exit_hooks);r->node_exit_hooks=JS_UNDEFINED;
  JS_FreeValue(r->context,r->node_os_error_proto);r->node_os_error_proto=JS_UNDEFINED;
  JS_FreeValue(r->context,r->node_warning_printer);r->node_warning_printer=JS_UNDEFINED;
  JS_FreeValue(r->context,r->node_process_value);r->node_process_value=JS_UNDEFINED;
  JS_FreeValue(r->context,r->node_os_value);r->node_os_value=JS_UNDEFINED;
}
JSValue qaplet_node_process_value(qaplet_runtime *r){return JS_DupValue(r->context,r->node_process_value);}
JSValue qaplet_node_os_value(qaplet_runtime *r){return JS_DupValue(r->context,r->node_os_value);}
static const char *process_exports[]={"pid","platform","arch","version","versions","release","env","cwd","chdir","argv","execPath","nextTick","exit","exitCode","stdin","stdout","stderr"};
static const char *os_exports[]={"platform","arch","type","release","endianness","EOL","homedir","tmpdir"};
static int initialize(JSContext *c,JSModuleDef *module,int os){
  qaplet_runtime *r=JS_GetContextOpaque(c);JSValue object=os ? qaplet_node_os_value(r) : qaplet_node_process_value(r);
  const char **names=os ? os_exports : process_exports;size_t count=os ? sizeof(os_exports)/sizeof(*os_exports) : sizeof(process_exports)/sizeof(*process_exports);
  for(size_t i=0;i<count;++i)if(qaplet_node_builtin_set_export(c,module,object,names[i])<0){JS_FreeValue(c,object);return -1;}
  return qaplet_node_builtin_set_default(c,module,object);
}
static int initialize_process(JSContext *c,JSModuleDef *m){return initialize(c,m,0);}
static int initialize_os(JSContext *c,JSModuleDef *m){return initialize(c,m,1);}
JSModuleDef *qaplet_node_process_load(qaplet_runtime *r,const char *name){
  int os=!strcmp(name,"node:os");JSModuleDef *module=JS_NewCModule(r->context,name,os ? initialize_os : initialize_process);if(!module)return NULL;
  const char **names=os ? os_exports : process_exports;size_t count=os ? sizeof(os_exports)/sizeof(*os_exports) : sizeof(process_exports)/sizeof(*process_exports);
  if(JS_AddModuleExport(r->context,module,"default")<0)return NULL;
  for(size_t i=0;i<count;++i)if(JS_AddModuleExport(r->context,module,names[i])<0)return NULL;
  return module;
}
