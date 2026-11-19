/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "cjs.h"
#include "node_module_store.h"
#include "node_os_error.h"
#include "libc/dce.h"
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

typedef struct cjs_record {
  qaplet_runtime *runtime;
  char *path, *source;
  size_t path_size, source_size;
  struct cjs_record *previous,*next;
} cjs_record;
typedef struct cjs_alias {struct cjs_alias *next;size_t size;char *request,*canonical;} cjs_alias;
struct qaplet_cjs_state {
  JSValue cache, main;
  JSClassID module_class;
  cjs_record *records;
  cjs_alias *aliases,*last_alias;
  uint64_t alias_count,alias_bytes;
};
static JSClassID module_class;
static pthread_once_t module_class_once=PTHREAD_ONCE_INIT;
static void initialize_class(void) { JS_NewClassID(&module_class); }
static void alias_snapshot(qaplet_runtime *r) {
  pthread_mutex_lock(&r->mutex);
  r->cjs_resolver_entries=r->cjs->alias_count;r->cjs_resolver_bytes=r->cjs->alias_bytes;
  if(r->cjs_resolver_entries>r->cjs_resolver_entries_peak)r->cjs_resolver_entries_peak=r->cjs_resolver_entries;
  if(r->cjs_resolver_bytes>r->cjs_resolver_bytes_peak)r->cjs_resolver_bytes_peak=r->cjs_resolver_bytes;
  qaplet_node_resolver_snapshot_locked(r);
  pthread_mutex_unlock(&r->mutex);
}

int qaplet_cjs_path(const char *path,size_t length) {
  return length>=4 && !memcmp(path+length-4,".cjs",4);
}
static JSValue failure(qaplet_runtime *r,qaplet_code code,const char *name,int type) {
  JSContext *c=r->context;
  if(type)JS_ThrowTypeError(c,"CommonJS request rejected");
  else if(code==QAPLET_RESOURCE_LIMIT || code==QAPLET_SOURCE_TOO_LARGE || code==QAPLET_MODULE_LIMIT)
    JS_ThrowRangeError(c,"Qaplet resource limit");
  else JS_ThrowInternalError(c,"CommonJS loading failed");
  JSValue e=JS_GetException(c);
  if(name)JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,name),JS_PROP_C_W_E);
  JS_FreeValue(c,r->module_exception);r->module_exception=JS_DupValue(c,e);r->module_exception_code=code;
  return JS_Throw(c,e);
}
static JSValue limit(qaplet_runtime *r,qaplet_code code) { return failure(r,code,"ERR_QAPLET_LIMIT",0); }
static int check(qaplet_runtime *r) {
  qaplet_code code=qaplet_execution_check(r);
  if(!code)return 0;
  failure(r,code,NULL,0);return -1;
}
static int native_room(qaplet_runtime *r,size_t amount) {
  pthread_mutex_lock(&r->mutex);
  int ok=amount<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  pthread_mutex_unlock(&r->mutex);
  if(!ok){
    JS_RunGC(r->engine);
    if(check(r))return 0;
    pthread_mutex_lock(&r->mutex);
    ok=amount<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
    pthread_mutex_unlock(&r->mutex);
  }
  if(!ok)limit(r,QAPLET_RESOURCE_LIMIT);
  return ok;
}
static void finalizer(JSRuntime *engine,JSValue value) {
  (void)engine;
  qaplet_runtime *r=JS_GetRuntimeOpaque(engine);
  if(!r || !r->cjs)return;
  cjs_record *record=JS_GetOpaque(value,r->cjs->module_class);if(!record)return;
  if(record->previous)record->previous->next=record->next;else r->cjs->records=record->next;
  if(record->next)record->next->previous=record->previous;
  free(record->source);
  pthread_mutex_lock(&r->mutex);
  r->snapshot.source_cache_bytes-=record->source_size;
  --r->snapshot.module_count;
  pthread_mutex_unlock(&r->mutex);
  qaplet_native_free(r,record->path,record->path_size);
  qaplet_native_free(r,record,sizeof(*record));
}
static int state(qaplet_runtime *r) {
  if(r->cjs)return 0;
  if(!native_room(r,sizeof(*r->cjs)))return -1;
  r->cjs=qaplet_native_alloc(r,sizeof(*r->cjs));
  if(!r->cjs){failure(r,QAPLET_MEMORY_LIMIT,NULL,0);return -1;}
  r->cjs->cache=r->cjs->main=JS_UNDEFINED;
  pthread_once(&module_class_once,initialize_class);
  r->cjs->module_class=module_class;
  JSClassDef definition={.class_name="Module",.finalizer=finalizer};
  if(JS_NewClass(r->engine,r->cjs->module_class,&definition)<0)return -1;
  r->cjs->cache=JS_NewObjectProto(r->context,JS_NULL);
  return JS_IsException(r->cjs->cache) ? -1 : 0;
}
void qaplet_cjs_release(qaplet_runtime *r) {
  if(!r->cjs)return;
  JS_FreeValue(r->context,r->cjs->main);r->cjs->main=JS_UNDEFINED;
  JS_FreeValue(r->context,r->cjs->cache);r->cjs->cache=JS_UNDEFINED;
  while(r->cjs->aliases){cjs_alias *alias=r->cjs->aliases;r->cjs->aliases=alias->next;qaplet_native_free(r,alias,alias->size);}
  r->cjs->last_alias=NULL;r->cjs->alias_count=r->cjs->alias_bytes=0;
  alias_snapshot(r);
}
void qaplet_cjs_dispose(qaplet_runtime *r) {
  qaplet_native_free(r,r->cjs,sizeof(*r->cjs));r->cjs=NULL;
}
/* Native metadata uses the host's filename spelling; physical paths retain
 * Cosmopolitan's /C/... spelling and are never passed to JS as Windows paths. */
static JSValue filename(JSContext *c,const char *path) {
  return qaplet_node_filename(JS_GetContextOpaque(c),path);
}
static const char *resolved(qaplet_runtime *r,const char *request) {
  uint64_t scanned=0;
  for(cjs_alias *a=r->cjs->aliases;a;a=a->next){if(!(scanned++&255) && check(r))return NULL;if(!strcmp(a->request,request))return a->canonical;}
  return NULL;
}
static int alias_held(qaplet_runtime *r,cjs_alias *alias) {
  uint64_t scanned=0;
  for(cjs_record *record=r->cjs->records;record;record=record->next){if(!(scanned++&255) && check(r))return -1;if(!strcmp(record->path,alias->canonical))return 1;}
  JSValue key=filename(r->context,alias->canonical);JSAtom atom=JS_ValueToAtom(r->context,key);JS_FreeValue(r->context,key);
  if(atom==JS_ATOM_NULL)return -1;
  JSPropertyDescriptor descriptor;
  int held=JS_GetOwnProperty(r->context,&descriptor,r->cjs->cache,atom);JS_FreeAtom(r->context,atom);
  if(held>0){JS_FreeValue(r->context,descriptor.value);JS_FreeValue(r->context,descriptor.getter);JS_FreeValue(r->context,descriptor.setter);}
  return held ? held : qaplet_node_esm_holds_path(r,alias->canonical);
}
/* Evict only a recomputable alias whose chosen module/cache object has retired.
 * Failed resolutions never enter this cache. Later package resolution extends
 * this owner rather than mutating the legacy frozen ESM aliases. */
static int remember(qaplet_runtime *r,const char *request,const char *canonical) {
  size_t request_size=strlen(request)+1,canonical_size=strlen(canonical)+1;
  if(request_size>SIZE_MAX-sizeof(cjs_alias)-canonical_size){limit(r,QAPLET_RESOURCE_LIMIT);return -1;}
  size_t bytes=sizeof(cjs_alias)+request_size+canonical_size;
  uint64_t count_limit=r->node_resource_limits.resolver_entries,byte_limit=r->node_resource_limits.resolver_bytes;
  if(bytes>byte_limit){limit(r,QAPLET_RESOURCE_LIMIT);return -1;}
  while(r->cjs->alias_count+r->node_module_alias_count>=count_limit || bytes>byte_limit-r->cjs->alias_bytes-r->node_module_alias_bytes){
    JS_RunGC(r->engine);
    if(check(r))return -1;
    cjs_alias *previous=NULL,*a=r->cjs->aliases;
    while(a){if(check(r))return -1;int held=alias_held(r,a);if(held<0)return -1;if(!held)break;previous=a;a=a->next;}
    if(!a){limit(r,QAPLET_RESOURCE_LIMIT);return -1;}
    if(previous)previous->next=a->next;else r->cjs->aliases=a->next;
    if(r->cjs->last_alias==a)r->cjs->last_alias=previous;
    --r->cjs->alias_count;r->cjs->alias_bytes-=a->size;qaplet_native_free(r,a,a->size);
    alias_snapshot(r);
  }
  if(!native_room(r,bytes))return -1;
  cjs_alias *a=qaplet_native_alloc(r,bytes);if(!a){failure(r,QAPLET_MEMORY_LIMIT,NULL,0);return -1;}
  a->size=bytes;a->request=(char *)(a+1);a->canonical=a->request+request_size;
  memcpy(a->request,request,request_size);memcpy(a->canonical,canonical,canonical_size);
  if(r->cjs->last_alias)r->cjs->last_alias->next=a;else r->cjs->aliases=a;r->cjs->last_alias=a;
  ++r->cjs->alias_count;r->cjs->alias_bytes+=bytes;alias_snapshot(r);return 0;
}
static JSValue missing(qaplet_runtime *r,JSValueConst parent) {
  JSContext *c=r->context;JSValue e=JS_NewError(c),stack=JS_NewArray(c),p=JS_DupValue(c,parent);
  JS_DefinePropertyValueStr(c,e,"message",JS_NewString(c,"Cannot find module"),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,"MODULE_NOT_FOUND"),JS_PROP_C_W_E);
  for(uint32_t i=0;!JS_IsNull(p) && !JS_IsUndefined(p) && i<r->snapshot.limits.module_count;++i){
    if(!(i&255) && check(r)){JS_FreeValue(c,p);JS_FreeValue(c,stack);JS_FreeValue(c,e);return JS_EXCEPTION;}
    JSValue name=JS_GetPropertyStr(c,p,"filename"),next=JS_GetPropertyStr(c,p,"parent");
    JS_FreeValue(c,p);p=next;
    if(JS_IsException(name) || JS_SetPropertyUint32(c,stack,i,name)<0)break;
  }
  JS_FreeValue(c,p);JS_DefinePropertyValueStr(c,e,"requireStack",stack,JS_PROP_C_W_E);
  JS_FreeValue(c,r->module_exception);r->module_exception=JS_DupValue(c,e);r->module_exception_code=QAPLET_MODULE_RESOLVE;
  return JS_Throw(c,e);
}
static int source_handle(qaplet_runtime *r) {
  qaplet_code code=qaplet_source_reserve(r);
  if(code){if(code==QAPLET_RESOURCE_LIMIT)limit(r,code);else failure(r,code,NULL,0);}
  return !code;
}

static void source_retire(qaplet_runtime *r,char *source,size_t length) {
  free(source);pthread_mutex_lock(&r->mutex);r->snapshot.source_cache_bytes-=length;pthread_mutex_unlock(&r->mutex);
}
static void remove_child(JSContext *c,JSValueConst parent,JSValueConst module) {
  if(JS_IsNull(parent))return;
  JSValue children=JS_GetPropertyStr(c,parent,"children"),length=JS_GetPropertyStr(c,children,"length");
  uint32_t n=0;JS_ToUint32(c,&n,length);JS_FreeValue(c,length);
  for(uint32_t i=0;i<n;++i){if(!(i&255) && check(JS_GetContextOpaque(c)))break;
    JSValue child=JS_GetPropertyUint32(c,children,i);int same=JS_SameValue(c,child,module);JS_FreeValue(c,child);
    if(same){for(uint32_t j=i+1;j<n;++j){if(!(j&255) && check(JS_GetContextOpaque(c)))break;JS_SetPropertyUint32(c,children,j-1,JS_GetPropertyUint32(c,children,j));}
      JS_SetPropertyStr(c,children,"length",JS_NewUint32(c,n-1));break;}}
  JS_FreeValue(c,children);
}
static int add_child(JSContext *c,JSValueConst parent,JSValueConst module) {
  if(JS_IsNull(parent))return 0;
  JSValue children=JS_GetPropertyStr(c,parent,"children"),length=JS_GetPropertyStr(c,children,"length");uint32_t n=0;
  int code=JS_ToUint32(c,&n,length);JS_FreeValue(c,length);
  for(uint32_t i=0;!code && i<n;++i){if(!(i&255) && check(JS_GetContextOpaque(c))){code=-1;break;}JSValue child=JS_GetPropertyUint32(c,children,i);int same=JS_SameValue(c,child,module);JS_FreeValue(c,child);if(same){JS_FreeValue(c,children);return 0;}}
  if(!code)code=JS_SetPropertyUint32(c,children,n,JS_DupValue(c,module));JS_FreeValue(c,children);return code;
}
static JSValue load_file(qaplet_runtime *,const char *,JSValueConst,int,const char *);
static JSValue require_call(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data) {
  (void)self;(void)magic;qaplet_runtime *r=JS_GetContextOpaque(c);if(check(r))return JS_EXCEPTION;
  if(!argc || !JS_IsString(argv[0]))return failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_TYPE",1);
  size_t length;const char *name=JS_ToCStringLen(c,&length,argv[0]);if(!name)return JS_EXCEPTION;
  JSValue result=JS_EXCEPTION;
  if(!length){result=failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);goto done;}
  if(memchr(name,0,length)){result=missing(r,data[0]);goto done;}
  if(length>r->node.limits.path_bytes){result=limit(r,QAPLET_RESOURCE_LIMIT);goto done;}
  if(!qaplet_utf8_valid(name,length)){result=failure(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);goto done;}
  int registered=0;const char *builtin=qaplet_node_builtin(name,length,&registered);
  if(builtin || !strncmp(name,"node:",5)){
    if(strncmp(name,"node:",5)){
      JSValue cached=JS_GetPropertyStr(c,r->cjs->cache,name);
      if(JS_IsException(cached))goto done;
      if(!JS_IsUndefined(cached)){result=JS_GetPropertyStr(c,cached,"exports");JS_FreeValue(c,cached);goto done;}
      JS_FreeValue(c,cached);
    }
    result=registered ? qaplet_node_builtin_value(r,builtin) : failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);goto done;
  }
  cjs_record *parent=JS_GetOpaque(data[0],r->cjs->module_class);
  const char *base=parent ? parent->path : JS_ToCString(c,data[1]);
  if(!base)goto done;
  char *path=qaplet_node_package_resolve(r,name,base,1);
  if(!parent)JS_FreeCString(c,base);
  if(path){
    if(!strncmp(path,"node:",5)){int provided=0;const char *id=qaplet_node_builtin(path,strlen(path),&provided);result=provided?qaplet_node_builtin_value(r,id):failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);}
    else result=load_file(r,path,data[0],0,NULL);
    qaplet_node_realpath_release(r,path);
  }else if(r->node_package_not_found==1){JS_FreeValue(c,JS_GetException(c));result=missing(r,data[0]);}
done:JS_FreeCString(c,name);return result;
}
static char *require_base(qaplet_runtime *r,JSValue *data) {
  cjs_record *parent=JS_GetOpaque(data[0],r->cjs->module_class);
  if(parent){size_t n=strlen(parent->path)+1;if(!native_room(r,n))return NULL;char *p=qaplet_native_alloc(r,n);if(p)memcpy(p,parent->path,n);return p;}
  size_t n;const char *text=JS_ToCStringLen(r->context,&n,data[1]);if(!text)return NULL;
  char *p=NULL;if(native_room(r,n+1)){p=qaplet_native_alloc(r,n+1);if(p)memcpy(p,text,n+1);}JS_FreeCString(r->context,text);return p;
}
static JSValue resolve_call(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int magic,JSValue *data) {
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);if(check(r))return JS_EXCEPTION;
  r->node_package_not_found=0;
  if(!argc||!JS_IsString(argv[0]))return failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_TYPE",1);
  size_t length;const char *name=JS_ToCStringLen(c,&length,argv[0]);if(!name)return JS_EXCEPTION;
  JSValue result=JS_EXCEPTION;char *base=NULL,*path=NULL;
  if(length>r->node.limits.path_bytes){result=limit(r,QAPLET_RESOURCE_LIMIT);goto done;}
  if(!qaplet_utf8_valid(name,length)){result=failure(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);goto done;}
  base=require_base(r,data);if(!base)goto done;
  if(magic){result=qaplet_node_lookup_paths(r,name,base);goto done;}
  if(!length){result=failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);goto done;}
  if(memchr(name,0,length)){result=missing(r,data[0]);goto done;}
  if(length>r->node.limits.path_bytes){result=limit(r,QAPLET_RESOURCE_LIMIT);goto done;}
  if(!qaplet_utf8_valid(name,length)){result=failure(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);goto done;}
  int registered=0;const char *builtin=qaplet_node_builtin(name,length,&registered);
  if(builtin||!strncmp(name,"node:",5)){result=registered?JS_NewString(c,name):failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);goto done;}
  JSValue paths=argc>1&&!JS_IsUndefined(argv[1])&&!JS_IsNull(argv[1])?JS_GetPropertyStr(c,argv[1],"paths"):JS_UNDEFINED;
  if(JS_IsException(paths))goto done;
  if(!JS_IsUndefined(paths)){
    if(!JS_IsArray(c,paths)){JS_FreeValue(c,paths);result=failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);goto done;}
    JSValue size=JS_GetPropertyStr(c,paths,"length");if(JS_IsException(size)){JS_FreeValue(c,paths);goto done;}uint32_t n=0;int invalid=JS_ToUint32(c,&n,size);JS_FreeValue(c,size);
    if(invalid){JS_FreeValue(c,paths);goto done;}
    for(uint32_t i=0;i<n&&!path;++i){if(check(r))break;JSValue item=JS_GetPropertyUint32(c,paths,i);
      if(JS_IsException(item))break;
      if(!JS_IsString(item)){JS_FreeValue(c,item);failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_TYPE",1);break;}
      const char *p=JS_ToCString(c,item);JS_FreeValue(c,item);if(!p)break;
      JSValue normalized=qaplet_node_module_url(r,p,NULL,1);JS_FreeCString(c,p);
      JSValue value=JS_IsException(normalized)?JS_EXCEPTION:JS_GetPropertyStr(c,normalized,"path");JS_FreeValue(c,normalized);
      const char *native=JS_IsException(value)?NULL:JS_ToCString(c,value);JS_FreeValue(c,value);if(!native)break;
      size_t amount=strlen(native)+11;char *parent=NULL;
      if(native_room(r,amount)){parent=qaplet_native_alloc(r,amount);if(parent)snprintf(parent,amount,"%s/_.cjs",native);}JS_FreeCString(c,native);if(!parent)break;
      if(IsWindows()){for(char *q=parent;*q;++q)if(*q=='\\')*q='/';if(parent[1]==':'){char drive=parent[0];parent[0]='/';parent[1]=toupper((unsigned char)drive);}}
      path=qaplet_node_package_resolve(r,name,parent,1);qaplet_native_free(r,parent,amount);
      if(!path&&JS_HasException(c)){
        /* Only the selected public MODULE_NOT_FOUND branch may continue paths.
         * Resolver errors are owned, never arbitrary user error properties. */
        if(r->node_package_not_found!=1)break;
        JSValue e=JS_GetException(c);JS_FreeValue(c,e);r->node_package_not_found=0;
      }
    }
    JS_FreeValue(c,paths);
    if(!path&&!JS_HasException(c))result=missing(r,data[0]);
  }else {JS_FreeValue(c,paths);path=qaplet_node_package_resolve(r,name,base,1);}
  if(path){char *canonical=NULL;int error=0;
    if(!strncmp(path,"node:",5))result=JS_NewString(c,path);
    else {
      const char *old=resolved(r,path);
      if(old)result=filename(c,old);
      else if(!qaplet_node_realpath(r,path,&canonical,&error)){
        if(canonical){if(!remember(r,path,canonical))result=filename(c,canonical);}
        else result=missing(r,data[0]);qaplet_node_realpath_release(r,canonical);
      }
    }
  }else if(r->node_package_not_found==1&&JS_HasException(c)){JS_FreeValue(c,JS_GetException(c));result=missing(r,data[0]);}
 done:qaplet_node_realpath_release(r,path);qaplet_node_realpath_release(r,base);JS_FreeCString(c,name);return result;
}
static JSValue require_function(qaplet_runtime *r,JSValueConst module,int decorated,const char *base) {
  JSContext *c=r->context;JSValue data[2]={module,JS_UNDEFINED};
  if(base){data[1]=JS_NewString(c,base);if(JS_IsException(data[1]))return JS_EXCEPTION;}
  JSValue value=JS_NewCFunctionData(c,require_call,1,0,2,data);
  if(!JS_IsException(value)&&JS_DefinePropertyValueStr(c,value,"name",JS_NewString(c,"require"),JS_PROP_CONFIGURABLE)<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}
  if(!JS_IsException(value)&&decorated){
    JSValue resolver=JS_NewCFunctionData(c,resolve_call,2,0,2,data),paths=JS_NewCFunctionData(c,resolve_call,1,1,2,data);
    if(!JS_IsException(resolver)&&JS_DefinePropertyValueStr(c,resolver,"name",JS_NewString(c,"resolve"),JS_PROP_CONFIGURABLE)<0){JS_FreeValue(c,resolver);resolver=JS_EXCEPTION;}
    if(!JS_IsException(paths)&&JS_DefinePropertyValueStr(c,paths,"name",JS_NewString(c,"paths"),JS_PROP_CONFIGURABLE)<0){JS_FreeValue(c,paths);paths=JS_EXCEPTION;}
    if(JS_IsException(resolver)||JS_IsException(paths)){JS_FreeValue(c,resolver);JS_FreeValue(c,paths);JS_FreeValue(c,value);value=JS_EXCEPTION;}
    else if(JS_SetPropertyStr(c,resolver,"paths",paths)<0){JS_FreeValue(c,resolver);JS_FreeValue(c,value);value=JS_EXCEPTION;}
    else if(JS_SetPropertyStr(c,value,"resolve",resolver)<0||
      JS_SetPropertyStr(c,value,"cache",JS_DupValue(c,r->cjs->cache))<0||JS_SetPropertyStr(c,value,"main",JS_DupValue(c,r->cjs->main))<0){JS_FreeValue(c,value);value=JS_EXCEPTION;}
  }
  JS_FreeValue(c,data[1]);return value;
}
JSValue qaplet_cjs_create_require(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);if(check(r))return JS_EXCEPTION;
  JSValue display=JS_UNDEFINED;char *base=qaplet_node_create_require_base(r,argc?argv[0]:JS_UNDEFINED,&display);if(!base)return JS_EXCEPTION;
  if(state(r)){JS_FreeValue(c,display);qaplet_node_realpath_release(r,base);return JS_EXCEPTION;}
  JSValue parent=JS_NewObjectProto(c,JS_NULL),result=JS_EXCEPTION;
  if(!JS_IsException(parent)){
    const char *name=JS_ToCString(c,display);JSValue directory=JS_UNDEFINED;
    if(!name){JS_FreeValue(c,parent);JS_FreeValue(c,display);qaplet_node_realpath_release(r,base);return JS_EXCEPTION;}
    if(name){const char *slash=strrchr(name,'/'),*back=IsWindows()?strrchr(name,'\\'):NULL;if(back&&(!slash||back>slash))slash=back;
      size_t n=slash?(size_t)(slash-name):0;if(slash==name)++n;if(IsWindows()&&n==2&&name[1]==':')++n;
      directory=JS_NewStringLen(c,name,n);JS_FreeCString(c,name);}
    JSValue values[]={JS_DupValue(c,display),JS_DupValue(c,display),directory,JS_UNDEFINED,JS_NewArray(c),JS_FALSE,qaplet_node_lookup_paths(r,"",base)};
    const char *keys[]={"filename","id","path","parent","children","loaded","paths"};int bad=0;
    for(unsigned i=0;i<7;++i){if(bad||JS_IsException(values[i])){bad=1;JS_FreeValue(c,values[i]);}else if(JS_SetPropertyStr(c,parent,keys[i],values[i])<0)bad=1;}
    if(!bad)result=require_function(r,parent,1,base);
  }
  JS_FreeValue(c,parent);JS_FreeValue(c,display);qaplet_node_realpath_release(r,base);return result;
}
static JSValue load_file(qaplet_runtime *r,const char *request,JSValueConst parent,int main,const char *entry_url) {
  JSContext *c=r->context;if(check(r))return JS_EXCEPTION;
  const char *alias=resolved(r,request);
  if(check(r))return JS_EXCEPTION;
  char *canonical=NULL;int canonical_error=0;
  if(alias){size_t bytes=strlen(alias)+1;if(!native_room(r,bytes))return JS_EXCEPTION;canonical=qaplet_native_alloc(r,bytes);if(canonical)memcpy(canonical,alias,bytes);}
  else {qaplet_code code=qaplet_node_realpath(r,request,&canonical,&canonical_error);if(code)return JS_EXCEPTION;errno=canonical_error;}
  if(!canonical){
    if(alias){pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);return failure(r,QAPLET_MEMORY_LIMIT,NULL,0);}
    return missing(r,parent);
  }
  /* Exact-file require uses the canonical target and Node's unregistered
   * extension fallback. Recognized deferred formats must not execute as JS. */
  const char *extension=qaplet_node_file_extension(canonical);
  if(qaplet_node_deferred_extension(extension)) {
    qaplet_node_realpath_release(r,canonical);return failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);
  }
  size_t path_size=strlen(canonical)+1;
  if(path_size-1>r->node.limits.path_bytes){qaplet_node_realpath_release(r,canonical);return limit(r,QAPLET_RESOURCE_LIMIT);}
  if(main && path_size>=5 && !strcmp(canonical+path_size-5,".mjs")) {
    JSValue value=qaplet_node_esm_entry(r,entry_url?entry_url:canonical,NULL,0,0);qaplet_node_realpath_release(r,canonical);return value;
  }
  if(!main && !alias && remember(r,request,canonical)){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}
  JSValue key=filename(c,canonical);JSAtom atom=JS_ValueToAtom(c,key);JS_FreeValue(c,key);
  if(atom==JS_ATOM_NULL){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}
  JSValue cached=JS_GetProperty(c,r->cjs->cache,atom);
  if(JS_IsException(cached)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return cached;}
  if(!JS_IsUndefined(cached)){
    JSValue result=add_child(c,parent,cached)<0 ? JS_EXCEPTION : JS_GetPropertyStr(c,cached,"exports");
    JS_FreeValue(c,cached);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return result;
  }
  JS_FreeValue(c,cached);
  if(r->snapshot.module_count>=r->snapshot.limits.module_count)JS_RunGC(r->engine);
  if(check(r)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  if(r->snapshot.module_count>=r->snapshot.limits.module_count){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return limit(r,QAPLET_MODULE_LIMIT);}
  if(!native_room(r,sizeof(cjs_record)+path_size)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  if(!source_handle(r)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  qaplet_node_os_error open_error;int fd=qaplet_node_source_open(canonical,&open_error);struct stat st;
  qaplet_source_open_complete(r,fd>=0);
  if(fd<0){JSValue result=qaplet_node_module_os_error(r,canonical,"open",open_error);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return result;}
  int stat_error=fstat(fd,&st) ? errno : !S_ISREG(st.st_mode) || st.st_size<0 ? EISDIR : 0;
  if(stat_error){qaplet_source_close(r,fd,NULL);JSValue result=qaplet_node_module_os_error(r,canonical,"open",(qaplet_node_os_error){stat_error,0});qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return result;}
  uint64_t length=st.st_size;
  if(length>r->snapshot.limits.source_cache_bytes-r->snapshot.source_cache_bytes)JS_RunGC(r->engine);
  if(check(r)){qaplet_source_close(r,fd,NULL);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  if(length>r->snapshot.limits.source_bytes || length>r->snapshot.limits.source_cache_bytes-r->snapshot.source_cache_bytes){qaplet_source_close(r,fd,NULL);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return limit(r,QAPLET_SOURCE_TOO_LARGE);}
  if(!native_room(r,sizeof(cjs_record)+path_size)){qaplet_source_close(r,fd,NULL);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  cjs_record *record=qaplet_native_alloc(r,sizeof(*record));
  char *path=record ? qaplet_native_alloc(r,path_size) : NULL;
  if(!record || !path){qaplet_source_close(r,fd,NULL);qaplet_native_free(r,record,sizeof(*record));qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return failure(r,QAPLET_MEMORY_LIMIT,NULL,0);}
  memcpy(path,canonical,path_size);qaplet_node_realpath_release(r,canonical);
  /* The buffer is reserved before allocation/read, including foreign POD
   * observations during synchronous native input. Finalization takes over the
   * same reservation only after the Module object owns this record. */
  pthread_mutex_lock(&r->mutex);r->snapshot.source_cache_bytes+=length;pthread_mutex_unlock(&r->mutex);
  char *source=malloc((size_t)length+1);
  if(!source){source_retire(r,NULL,length);qaplet_source_close(r,fd,NULL);qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);return failure(r,QAPLET_MEMORY_LIMIT,NULL,0);}
  FILE *file=fdopen(fd,"rb");size_t actual=0;int extra=0,bad=0;
  if(file){actual=fread(source,1,length,file);extra=fgetc(file);bad=ferror(file);bad=qaplet_source_close(r,fd,file) || bad;}else qaplet_source_close(r,fd,NULL);
  if(!file || actual!=length || extra!=EOF || bad){source_retire(r,source,length);JSValue result=qaplet_node_module_os_error(r,path,"open",(qaplet_node_os_error){EIO,0});qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);return result;}
  source[length]=0;record->runtime=r;record->path=path;record->path_size=path_size;record->source=source;record->source_size=length;
  qaplet_node_format format;JSValue function=JS_UNDEFINED;
  int selection=qaplet_node_select_format(r,path,source,length,main?QAPLET_NODE_MAIN:QAPLET_NODE_REQUIRE,&format,&function);
  if(selection && selection!=QAPLET_NODE_CJS_SYNTAX_WARNING) {
    source_retire(r,source,length);qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);return JS_EXCEPTION;
  }
  if(format==QAPLET_NODE_ESM || format==QAPLET_NODE_CJS_MAIN_ESM) {
    JSValue value;
    if(main)value=qaplet_node_esm_entry(r,entry_url?entry_url:path,source,length,format==QAPLET_NODE_CJS_MAIN_ESM);
    else {source_retire(r,source,length);value=failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);}
    qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);return value;
  }
  JSValue compile_error=selection==QAPLET_NODE_CJS_SYNTAX_WARNING?JS_GetException(c):JS_UNDEFINED;
  if(main && !alias && remember(r,request,path)) {
    JS_FreeValue(c,compile_error);JS_FreeValue(c,function);source_retire(r,source,length);qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);return JS_EXCEPTION;
  }
  JSValue module=JS_NewObjectClass(c,r->cjs->module_class);
  if(JS_IsException(module)){JS_FreeValue(c,compile_error);JS_FreeValue(c,function);source_retire(r,source,length);qaplet_native_free(r,path,path_size);qaplet_native_free(r,record,sizeof(*record));JS_FreeAtom(c,atom);return module;}
  JS_SetOpaque(module,record);pthread_mutex_lock(&r->mutex);++r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);
  record->next=r->cjs->records;if(record->next)record->next->previous=record;r->cjs->records=record;
  if(main){JS_FreeValue(c,r->cjs->main);r->cjs->main=JS_DupValue(c,module);}
  char *slash=strrchr(path,'/');size_t directory=slash ? (size_t)(slash-path) : 0;
  /* Root directories retain their separator: '/' and native '/D/' are not
   * the empty path or a drive-relative '/D' spelling. */
  if(slash && (!directory || (IsWindows() && directory==2 && path[0]=='/' && isalpha((unsigned char)path[1]))))++directory;
  char saved=path[directory];path[directory]=0;JSValue dirname=filename(c,path);path[directory]=saved;
  JSValue exports=JS_NewObject(c),require=require_function(r,module,1,NULL),wrapper=function,result=JS_EXCEPTION;
  if(JS_IsException(exports) || JS_IsException(require) || JS_IsException(dirname))goto failed;
  if(JS_SetPropertyStr(c,module,"id",main ? JS_NewString(c,".") : filename(c,path))<0 ||
    JS_SetPropertyStr(c,module,"filename",filename(c,path))<0 || JS_SetPropertyStr(c,module,"path",JS_DupValue(c,dirname))<0 ||
    JS_SetPropertyStr(c,module,"exports",JS_DupValue(c,exports))<0 || JS_SetPropertyStr(c,module,"loaded",JS_FALSE)<0 ||
    JS_SetPropertyStr(c,module,"parent",JS_DupValue(c,parent))<0 || JS_SetPropertyStr(c,module,"children",JS_NewArray(c))<0 ||
    JS_SetPropertyStr(c,module,"require",require_function(r,module,0,NULL))<0 ||
    JS_SetProperty(c,r->cjs->cache,atom,JS_DupValue(c,module))<0 || add_child(c,parent,module)<0)goto failed;
  if(selection==QAPLET_NODE_CJS_SYNTAX_WARNING){if(!qaplet_node_cjs_syntax_warning(r)){JS_Throw(c,compile_error);compile_error=JS_UNDEFINED;}goto failed;}
  if(JS_IsException(wrapper) || check(r))goto failed;
  JSValue args[5]={exports,require,module,filename(c,path),dirname};
  result=JS_IsException(args[3]) ? JS_EXCEPTION : JS_Call(c,wrapper,exports,5,args);JS_FreeValue(c,args[3]);
  if(JS_IsException(result) || check(r)){JS_FreeValue(c,result);result=JS_EXCEPTION;goto failed;}
  JS_FreeValue(c,result);result=JS_UNDEFINED;
  if(JS_SetPropertyStr(c,module,"loaded",JS_TRUE)<0)goto failed;
  result=JS_GetPropertyStr(c,module,"exports");goto finished;
failed:{
  result=JS_EXCEPTION;
  JSValue error=JS_GetException(c);
  /* Node removes the current filename even if its body replaced that slot. */
  JS_DeleteProperty(c,r->cjs->cache,atom,0);remove_child(c,parent,module);
  JS_Throw(c,error);
}
finished:JS_FreeValue(c,compile_error);JS_FreeValue(c,wrapper);JS_FreeValue(c,exports);JS_FreeValue(c,require);JS_FreeValue(c,dirname);JS_FreeValue(c,module);JS_FreeAtom(c,atom);return result;
}
JSValue qaplet_cjs_entry(qaplet_runtime *r,const char *path,size_t length) {
  if(state(r))return JS_EXCEPTION;
  size_t cwd=strlen(r->initial_cwd),size=cwd+length+2;
  if(size<length || !native_room(r,size))return JS_EXCEPTION;
  char *copy=qaplet_native_alloc(r,size);if(!copy)return failure(r,QAPLET_MEMORY_LIMIT,NULL,0);
  if((length>=5&&!memcmp(path,"file:",5)) || path[0]=='/' || (IsWindows() && length>2 && path[1]==':')){memcpy(copy,path,length);copy[length]=0;}
  else snprintf(copy,size,"%s/%.*s",r->initial_cwd,(int)length,path);
  if(length>=5 && !memcmp(path,"file:",5)) {
    char *native=qaplet_node_url_path(r,copy);
    JSValue value=native?load_file(r,native,JS_NULL,1,copy):JS_EXCEPTION;
    if(native)qaplet_native_free(r,native,strlen(native)+1);qaplet_native_free(r,copy,size);return value;
  }
  if(IsWindows()){
    for(size_t i=0;copy[i];++i)if(copy[i]=='\\')copy[i]='/';
    if(isalpha((unsigned char)copy[0]) && copy[1]==':'){char drive=copy[0];copy[0]='/';copy[1]=toupper((unsigned char)drive);}
  }
  JSValue value=load_file(r,copy,JS_NULL,1,NULL);qaplet_native_free(r,copy,size);return value;
}
