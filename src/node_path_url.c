/* SPDX-License-Identifier: MIT */
#include "node_path_url.h"
#include "node_path_source.h"
#include "node_process.h"
#include "node_resources.h"
#include "libc/dce.h"
#include <string.h>

static JSValue current_path(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);qaplet_process_context *view=NULL;
  qaplet_code code=qaplet_node_process_capture(r,&view);
  if(code)return code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : JS_ThrowInternalError(c,"Current path view unavailable");
  const char *path=view->cwd;
  if(argc && JS_IsString(argv[0])){
    size_t length;const char *key=JS_ToCStringLen(c,&length,argv[0]);
    if(!key){qaplet_node_process_capture_release(r,view);return JS_EXCEPTION;}
    path=NULL;
    if(length==3 && key[0]=='=' && key[2]==':'){
      unsigned drive=(unsigned)(key[1]>='a' && key[1]<='z' ? key[1]-'a' : key[1]-'A');
      if(drive<26)path=view->drive_cwd[drive];
    }
    JS_FreeCString(c,key);
  }
  JSValue result=path ? JS_NewString(c,path) : JS_UNDEFINED;
  qaplet_node_process_capture_release(r,view);return result;
}
static JSValue bounded(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;if(!argc || !JS_IsString(argv[0]))return JS_UNDEFINED;
  qaplet_runtime *r=JS_GetContextOpaque(c);size_t bytes;
  const char *text=JS_ToCStringLen(c,&bytes,argv[0]);if(!text)return JS_EXCEPTION;
  JS_FreeCString(c,text);return bytes>r->node.limits.path_bytes ? qaplet_node_limit_error(c) : JS_UNDEFINED;
}
qaplet_code qaplet_node_path_url_init(qaplet_runtime *r){
  JSContext *c=r->context;JSValue factory=JS_Eval(c,node_path_source,sizeof(node_path_source)-1,"node:path",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={JS_NewCFunction(c,current_path,"",1),JS_NewCFunction(c,bounded,"",1),JS_NewBool(c,IsWindows())};
  JSValue value=JS_EXCEPTION;
  if(!JS_IsException(args[0]) && !JS_IsException(args[1]))value=JS_Call(c,factory,JS_UNDEFINED,3,args);
  JS_FreeValue(c,factory);for(unsigned i=0;i<3;++i)JS_FreeValue(c,args[i]);
  if(JS_IsException(value))return QAPLET_MEMORY_LIMIT;r->node_path_value=value;return QAPLET_OK;
}
void qaplet_node_path_url_release(qaplet_runtime *r){JS_FreeValue(r->context,r->node_path_value);r->node_path_value=JS_UNDEFINED;}
JSValue qaplet_node_path_url_value(qaplet_runtime *r,const char *name){
  if(!strcmp(name,"node:path"))return JS_DupValue(r->context,r->node_path_value);
  return JS_GetPropertyStr(r->context,r->node_path_value,!strcmp(name,"node:path/posix") ? "posix" : "win32");
}
static const char *names[]={"basename","dirname","extname","format","parse","isAbsolute","join","normalize","relative","resolve","toNamespacedPath","sep","delimiter","posix","win32"};
static int initialize(JSContext *c,JSModuleDef *m,const char *name){
  JSValue object=qaplet_node_path_url_value(JS_GetContextOpaque(c),name);if(JS_IsException(object))return -1;
  for(size_t i=0;i<sizeof(names)/sizeof(*names);++i){JSValue value=JS_GetPropertyStr(c,object,names[i]);if(JS_IsException(value) || JS_SetModuleExport(c,m,names[i],value)<0){JS_FreeValue(c,object);return -1;}}
  return JS_SetModuleExport(c,m,"default",object);
}
static int init_path(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path");}
static int init_posix(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path/posix");}
static int init_win32(JSContext *c,JSModuleDef *m){return initialize(c,m,"node:path/win32");}
JSModuleDef *qaplet_node_path_url_load(qaplet_runtime *r,const char *name){
  JSModuleDef *m=JS_NewCModule(r->context,name,!strcmp(name,"node:path") ? init_path : !strcmp(name,"node:path/posix") ? init_posix : init_win32);
  if(!m || JS_AddModuleExport(r->context,m,"default")<0)return NULL;
  for(size_t i=0;i<sizeof(names)/sizeof(*names);++i)if(JS_AddModuleExport(r->context,m,names[i])<0)return NULL;
  return m;
}
