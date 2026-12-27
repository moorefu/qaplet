/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_path_url.h"
#include "node_path_source.h"
#include "node_url_source.h"
#include "node_process.h"
#include "node_resources.h"
#include "libc/dce.h"
#include <string.h>

static JSValue current_path(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);int selected=-1;
  if(argc && JS_IsString(argv[0])){
    size_t length;const char *key=JS_ToCStringLen(c,&length,argv[0]);
    if(!key)return JS_EXCEPTION;
    selected=-2;
    if(length==3 && key[0]=='=' && key[2]==':'){
      unsigned drive=(unsigned)(key[1]>='a' && key[1]<='z' ? key[1]-'a' : key[1]-'A');
      if(drive<26)selected=(int)drive;
    }
    JS_FreeCString(c,key);
  }
  return qaplet_node_process_path_value(r,selected);
}
static JSValue bounded(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;if(!argc || !JS_IsString(argv[0]))return JS_UNDEFINED;
  qaplet_runtime *r=JS_GetContextOpaque(c);size_t bytes;
  /* UTF-16 length is a lower bound for strict UTF-8 bytes. Reject giant inputs
   * before asking the engine for an encoded temporary; any remaining temporary
   * is bounded by three times the effective path cap and remains heap-accounted.
   * A primitive string's own length does not consult application prototypes. */
  JSValue length=JS_GetPropertyStr(c,argv[0],"length");uint32_t units=0;
  int failed=JS_IsException(length) || JS_ToUint32(c,&units,length);JS_FreeValue(c,length);
  if(failed)return JS_EXCEPTION;if(units>r->node.limits.path_bytes)return qaplet_node_limit_error(c);
  const char *text=JS_ToCStringLen(c,&bytes,argv[0]);if(!text)return JS_EXCEPTION;
  int valid=qaplet_utf8_valid(text,bytes);JS_FreeCString(c,text);
  if(bytes>r->node.limits.path_bytes)return qaplet_node_limit_error(c);
  if(!valid){JS_ThrowTypeError(c,"Path must contain strict UTF-8");JSValue error=JS_GetException(c);
    if(JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,"ERR_INVALID_ARG_VALUE"),JS_PROP_C_W_E)<0){JS_FreeValue(c,error);return JS_EXCEPTION;}return JS_Throw(c,error);}
  return JS_UNDEFINED;
}
static JSValue module_service(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(argc!=1||!JS_IsFunction(c,argv[0]))return JS_ThrowInternalError(c,"Invalid internal URL service");
  JS_FreeValue(c,r->node_url_can_parse_service);r->node_url_can_parse_service=JS_DupValue(c,argv[0]);return JS_UNDEFINED;
}
static JSValue use_module_scratch(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;(void)argc;(void)argv;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  return JS_NewBool(c,r->node_module_url_active);
}
qaplet_code qaplet_node_path_url_init(qaplet_runtime *r){
  JSContext *c=r->context;r->node_url_can_parse_service=JS_UNDEFINED;JSValue factory=JS_Eval(c,node_path_source,sizeof(node_path_source)-1,"node:path",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={JS_NewCFunction(c,current_path,"",1),JS_NewCFunction(c,bounded,"",1),JS_NewBool(c,IsWindows())};
  JSValue value=JS_EXCEPTION;
  if(!JS_IsException(args[0]) && !JS_IsException(args[1]))value=JS_Call(c,factory,JS_UNDEFINED,3,args);
  JS_FreeValue(c,factory);for(unsigned i=0;i<3;++i)JS_FreeValue(c,args[i]);
  if(JS_IsException(value))return QAPLET_MEMORY_LIMIT;r->node_path_value=value;
  factory=JS_Eval(c,node_url_source,sizeof(node_url_source)-1,"node:url",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue url_args[]={JS_DupValue(c,value),JS_NewCFunction(c,bounded,"",1),JS_NewBool(c,IsWindows()),
    JS_NewCFunction(c,module_service,"",1),JS_NewCFunction(c,use_module_scratch,"",0)};
  value=JS_EXCEPTION;
  if(!JS_IsException(url_args[1])&&!JS_IsException(url_args[3])&&!JS_IsException(url_args[4]))
    value=JS_Call(c,factory,JS_UNDEFINED,5,url_args);
  JS_FreeValue(c,factory);for(unsigned i=0;i<5;++i)JS_FreeValue(c,url_args[i]);
  if(JS_IsException(value))return QAPLET_MEMORY_LIMIT;r->node_url_value=value;
  JSValue global=JS_GetGlobalObject(c);
  const char *constructors[]={"URL","URLSearchParams"};int failed=0;
  for(unsigned i=0;i<2;++i){JSValue ctor=JS_GetPropertyStr(c,value,constructors[i]);if(JS_IsException(ctor) || JS_DefinePropertyValueStr(c,global,constructors[i],ctor,JS_PROP_CONFIGURABLE|JS_PROP_WRITABLE)<0){failed=1;break;}}
  JS_FreeValue(c,global);return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_path_url_release(qaplet_runtime *r){JS_FreeValue(r->context,r->node_url_can_parse_service);r->node_url_can_parse_service=JS_UNDEFINED;JS_FreeValue(r->context,r->node_path_value);r->node_path_value=JS_UNDEFINED;JS_FreeValue(r->context,r->node_url_value);r->node_url_value=JS_UNDEFINED;}
JSValue qaplet_node_path_url_value(qaplet_runtime *r,const char *name){
  if(!strcmp(name,"node:url"))return JS_DupValue(r->context,r->node_url_value);
  if(!strcmp(name,"node:path"))return JS_DupValue(r->context,r->node_path_value);
  return JS_GetPropertyStr(r->context,r->node_path_value,!strcmp(name,"node:path/posix") ? "posix" : "win32");
}
static const char *names[]={"basename","dirname","extname","format","parse","isAbsolute","join","normalize","relative","resolve","toNamespacedPath","sep","delimiter","posix","win32"};
static const char *url_names[]={"URL","URLSearchParams","fileURLToPath","pathToFileURL","parse","format"};
static int initialize(JSContext *c,JSModuleDef *m,const char *name){
  JSValue object=qaplet_node_path_url_value(JS_GetContextOpaque(c),name);if(JS_IsException(object))return -1;
  const char **exports=!strcmp(name,"node:url") ? url_names : names;size_t count=!strcmp(name,"node:url") ? sizeof(url_names)/sizeof(*url_names) : sizeof(names)/sizeof(*names);
  for(size_t i=0;i<count;++i)if(qaplet_node_builtin_set_export(c,m,object,exports[i])<0){JS_FreeValue(c,object);return -1;}
  return qaplet_node_builtin_set_default(c,m,object);
}
static int init_path(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path");}
static int init_posix(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path/posix");}
static int init_win32(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path/win32");}
static int init_url(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:url");}
JSModuleDef *qaplet_node_path_url_load(qaplet_runtime *r,const char *name){
  JSModuleDef *m=JS_NewCModule(r->context,name,!strcmp(name,"node:url") ? init_url : !strcmp(name,"node:path") ? init_path : !strcmp(name,"node:path/posix") ? init_posix : init_win32);
  if(!m || JS_AddModuleExport(r->context,m,"default")<0)return NULL;
  const char **exports=!strcmp(name,"node:url") ? url_names : names;size_t count=!strcmp(name,"node:url") ? sizeof(url_names)/sizeof(*url_names) : sizeof(names)/sizeof(*names);
  for(size_t i=0;i<count;++i)if(JS_AddModuleExport(r->context,m,exports[i])<0)return NULL;
  return m;
}
