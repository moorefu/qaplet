/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "cjs.h"
#include "cjs_lexer_js.h"
#include "node_module_store.h"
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

typedef struct {char *bytes;size_t length;} cjs_source;
typedef struct cjs_preparse {
  struct cjs_preparse *next;
  const void *transaction;
  cjs_source source;
  JSValue names;
  size_t size;
  char path[];
} cjs_preparse;

typedef struct cjs_record {
  qaplet_runtime *runtime;
  char *path, *source;
  size_t path_size, source_size;
  JSValue names;
  struct cjs_record *previous,*next,*caller;
} cjs_record;
typedef struct cjs_alias {struct cjs_alias *next;size_t size;char *request,*canonical;int legacy_search;} cjs_alias;
struct qaplet_cjs_state {
  JSValue cache, main;
  JSClassID module_class;
  cjs_record *records,*executing;
  unsigned sync_requires;
  cjs_preparse *preparsed;
  cjs_alias *aliases,*last_alias;
  uint64_t alias_count,alias_bytes;
};
void qaplet_cjs_sync_scope(qaplet_runtime *r,int enter) {
  if(r->cjs) {
    if(enter)++r->cjs->sync_requires;
    else --r->cjs->sync_requires;
  }
}
int qaplet_cjs_sync_active(qaplet_runtime *r) {
  return r->cjs&&r->cjs->sync_requires&&r->cjs->executing;
}
int qaplet_cjs_executing(qaplet_runtime *r,const char *path) {
  for(cjs_record *record=r->cjs->executing;record;record=record->caller)
    if(!strcmp(record->path,path))return 1;
  return 0;
}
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

static int array_count(JSContext *context,JSValueConst array,uint32_t *count) {
  JSValue length=JS_GetPropertyStr(context,array,"length");
  int result=JS_IsException(length) ? -1 : JS_ToUint32(context,count,length);
  JS_FreeValue(context,length);
  return result;
}

static JSValue copy_static_names(qaplet_runtime *r,JSContext *scanner,JSValueConst scanned,const char *key) {
  JSContext *app=r->context;
  JSValue exports=JS_GetPropertyStr(scanner,scanned,key);
  if(JS_IsException(exports))return exports;
  uint32_t count=0;
  int valid=array_count(scanner,exports,&count)==0;
  JSValue names=valid ? JS_NewArray(app) : JS_EXCEPTION;
  if(!JS_IsException(names))for(uint32_t i=0;i<count;++i) {
    if((i&255)==0 && qaplet_execution_check(r))goto failed;
    JSValue name=JS_GetPropertyUint32(scanner,exports,i);
    if(!JS_IsString(name)){JS_FreeValue(scanner,name);goto failed;}
    /* String primitives are engine-owned. No object from the temporary realm
     * becomes reachable from the main Context. */
    if(JS_DefinePropertyValueUint32(app,names,i,name,JS_PROP_C_W_E)<0)goto failed;
  }
  JS_FreeValue(scanner,exports);
  return names;
failed:
  JS_FreeValue(scanner,exports);
  JS_FreeValue(app,names);
  return JS_EXCEPTION;
}

static JSValue scan_names(qaplet_runtime *r,const char *source,size_t length,JSValue *reexports) {
  JSContext *app=r->context;
  *reexports=JS_UNDEFINED;
  if(check(r))return JS_EXCEPTION;
  JSValue input=qaplet_node_source_string(r,source,length);
  if(JS_IsException(input))return input;
  /* The temporary scanner shares the owner thread, allocator and termination
   * handlers. Its only input is text and the embedded program has no jobs. */
  JSContext *scanner=JS_NewContext(r->engine);
  if(!scanner) {
    JS_FreeValue(app,input);
    return check(r) ? JS_EXCEPTION : JS_ThrowOutOfMemory(app);
  }
  JSValue parser=JS_Eval(scanner,qaplet_cjs_lexer_js,sizeof(qaplet_cjs_lexer_js)-1,
                        "<qaplet:cjs-lexer>",JS_EVAL_TYPE_GLOBAL);
  JSValue names=JS_EXCEPTION;
  if(!JS_IsException(parser)) {
    JSValue scanned=JS_Call(scanner,parser,JS_UNDEFINED,1,&input);
    if(!JS_IsException(scanned)) {
      names=copy_static_names(r,scanner,scanned,"exports");
      if(!JS_IsException(names))*reexports=copy_static_names(r,scanner,scanned,"reexports");
    }
    else if(!qaplet_execution_check(r)) {
      /* The lexer can decline valid syntax. The CJS compiler still owns
       * source validity and evaluation diagnostics. */
      JS_FreeValue(scanner,JS_GetException(scanner));
      names=JS_NewArray(app);
      if(!JS_IsException(names))*reexports=JS_NewArray(app);
    }
    JS_FreeValue(scanner,scanned);
  }
  int failed=JS_IsException(names)||JS_IsException(*reexports);
  if(failed && JS_HasException(scanner))
    JS_FreeValue(scanner,JS_GetException(scanner));
  JS_FreeValue(scanner,parser);
  JS_FreeContext(scanner);
  JS_RunGC(r->engine);
  JS_FreeValue(app,input);
  if(check(r)||failed) {
    JS_FreeValue(app,names);
    JS_FreeValue(app,*reexports);
    *reexports=JS_UNDEFINED;
    return failed && !qaplet_execution_check(r) ? JS_ThrowInternalError(app,"CommonJS scanner failed") : JS_EXCEPTION;
  }
  return names;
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
static void mark(JSRuntime *engine,JSValueConst value,JS_MarkFunc *mark_value) {
  cjs_record *record=JS_GetOpaque(value,module_class);
  if(record)JS_MarkValue(engine,record->names,mark_value);
}
static void finalizer(JSRuntime *engine,JSValue value) {
  qaplet_runtime *r=JS_GetRuntimeOpaque(engine);
  if(!r || !r->cjs)return;
  cjs_record *record=JS_GetOpaque(value,r->cjs->module_class);if(!record)return;
  if(record->previous)record->previous->next=record->next;else r->cjs->records=record->next;
  if(record->next)record->next->previous=record->previous;
  JS_FreeValueRT(engine,record->names);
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
  JSClassDef definition={.class_name="Module",.finalizer=finalizer,.gc_mark=mark};
  if(JS_NewClass(r->engine,r->cjs->module_class,&definition)<0)return -1;
  r->cjs->cache=JS_NewObjectProto(r->context,JS_NULL);
  return JS_IsException(r->cjs->cache) ? -1 : 0;
}
static void drop_preparse(qaplet_runtime *,cjs_preparse **,int);
void qaplet_cjs_release(qaplet_runtime *r) {
  if(!r->cjs)return;
  JS_FreeValue(r->context,r->cjs->main);r->cjs->main=JS_UNDEFINED;
  JS_FreeValue(r->context,r->cjs->cache);r->cjs->cache=JS_UNDEFINED;
  while(r->cjs->preparsed)drop_preparse(r,&r->cjs->preparsed,1);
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
int qaplet_cjs_json_cached(qaplet_runtime *r,const char *path,JSValue *value) {
  if(!r->cjs)return 0;
  JSContext *c=r->context;
  JSValue key=filename(c,path);
  if(JS_IsException(key))return -1;
  JSAtom atom=JS_ValueToAtom(c,key);JS_FreeValue(c,key);
  if(atom==JS_ATOM_NULL)return -1;
  JSValue cached=JS_GetProperty(c,r->cjs->cache,atom);JS_FreeAtom(c,atom);
  if(JS_IsException(cached))return -1;
  if(JS_IsNull(cached) || JS_IsUndefined(cached)){JS_FreeValue(c,cached);return 0;}
  JSValue loaded=JS_GetPropertyStr(c,cached,"loaded");
  int found=JS_IsException(loaded) ? -1 : JS_ToBool(c,loaded);
  JS_FreeValue(c,loaded);
  if(found>0){*value=JS_GetPropertyStr(c,cached,"exports");if(JS_IsException(*value))found=-1;}
  JS_FreeValue(c,cached);
  return found;
}
int qaplet_cjs_json_publish(qaplet_runtime *r,const char *path,JSValueConst value) {
  if(state(r))return -1;
  JSContext *c=r->context;
  JSValue key=filename(c,path);
  if(JS_IsException(key))return -1;
  JSAtom atom=JS_ValueToAtom(c,key);JS_FreeValue(c,key);
  if(atom==JS_ATOM_NULL)return -1;
  JSValue module=JS_NewObject(c);
  int result=-1;
  if(!JS_IsException(module) &&
     JS_DefinePropertyValueStr(c,module,"exports",JS_DupValue(c,value),JS_PROP_C_W_E)>=0 &&
     JS_DefinePropertyValueStr(c,module,"loaded",JS_TRUE,JS_PROP_C_W_E)>=0)
    result=JS_SetProperty(c,r->cjs->cache,atom,JS_DupValue(c,module));
  JS_FreeValue(c,module);JS_FreeAtom(c,atom);
  return result<0 ? -1 : 0;
}
typedef struct cjs_lookup {struct cjs_lookup *next;size_t size;char *parent;} cjs_lookup;
static cjs_alias *find_alias(qaplet_runtime *r,const char *request) {
  uint64_t scanned=0;if(!r->cjs)return NULL;
  for(cjs_alias *a=r->cjs->aliases;a;a=a->next){if(!(scanned++&255)&&check(r))return NULL;if(!strcmp(a->request,request))return a;}return NULL;
}
static char *native_copy(qaplet_runtime *r,const char *value) {
  size_t n=strlen(value)+1;if(!native_room(r,n))return NULL;char *p=qaplet_native_alloc(r,n);if(!p){failure(r,QAPLET_MEMORY_LIMIT,NULL,0);return NULL;}memcpy(p,value,n);return p;
}
static size_t digits(size_t n){size_t x=1;while(n>=10){n/=10;++x;}return x;}
/* Length framing accepts legal path punctuation without key collisions. Import
 * and require conditions live in distinct owners; fixed require options add the
 * complete ordered lookup profile, never a selected-path-only cache key. */
static char *request_key(qaplet_runtime *r,const char *base,const char *name,cjs_lookup *paths,int options) {
  const char *slash=strrchr(base,'/');size_t b=slash?(slash==base?1:(size_t)(slash-base)):strlen(base),n=strlen(name),size=b+n+digits(b)+digits(n)+4;
  for(cjs_lookup *p=paths;p;p=p->next){size_t x=strlen(p->parent);if(x>SIZE_MAX-size-digits(x)-1){limit(r,QAPLET_RESOURCE_LIMIT);return NULL;}size+=x+digits(x)+1;}
  if(size>r->node_resource_limits.resolver_bytes||!native_room(r,size)){if(!JS_HasException(r->context))limit(r,QAPLET_RESOURCE_LIMIT);return NULL;}
  char *key=qaplet_native_alloc(r,size);if(!key){failure(r,QAPLET_MEMORY_LIMIT,NULL,0);return NULL;}
  char *at=key;*at++=options?'P':'R';at+=sprintf(at,"%zu:",b);memcpy(at,base,b);at+=b;at+=sprintf(at,"%zu:",n);memcpy(at,name,n);at+=n;
  for(cjs_lookup *p=paths;p;p=p->next){size_t x=strlen(p->parent);at+=sprintf(at,"%zu:",x);memcpy(at,p->parent,x);at+=x;}*at=0;return key;
}
static void lookup_free(qaplet_runtime *r,cjs_lookup *paths){while(paths){cjs_lookup *p=paths;paths=p->next;qaplet_native_free(r,p,p->size);}}
static cjs_lookup *lookup_path(qaplet_runtime *r,JSValueConst value) {
  JSContext *c=r->context;if(!JS_IsString(value)){failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_TYPE",1);return NULL;}
  size_t n;const char *text=JS_ToCStringLen(c,&n,value);if(!text)return NULL;
  if(memchr(text,0,n)){JS_FreeCString(c,text);failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);return NULL;}
  char *path=qaplet_node_normalize_native_lookup(r,text);JS_FreeCString(c,text);if(!path)return NULL;
  n=strlen(path);while(n>1&&path[n-1]=='/')--n;size_t slash=n&&path[n-1]!='/'?1:0;
  size_t size=sizeof(cjs_lookup)+n+slash+6;cjs_lookup *p=NULL;
  if(native_room(r,size)){p=qaplet_native_alloc(r,size);if(p){p->size=size;p->parent=(char *)(p+1);memcpy(p->parent,path,n);if(slash)p->parent[n]='/';memcpy(p->parent+n+slash,"_.cjs",6);}else failure(r,QAPLET_MEMORY_LIMIT,NULL,0);}
  qaplet_node_realpath_release(r,path);return p;
}
/* Every published CJS canonical choice is observable independently of mutable
 * execution/cache owners. Retain it, charged, until close. Failed/missing
 * resolutions never enter this store; no positive alias is proven recomputable. */
static int remember(qaplet_runtime *r,const char *request,const char *canonical,int legacy) {
  size_t request_size=strlen(request)+1,canonical_size=strlen(canonical)+1;
  if(request_size>SIZE_MAX-sizeof(cjs_alias)-canonical_size){limit(r,QAPLET_RESOURCE_LIMIT);return -1;}
  size_t bytes=sizeof(cjs_alias)+request_size+canonical_size;
  uint64_t count_limit=r->node_resource_limits.resolver_entries,byte_limit=r->node_resource_limits.resolver_bytes;
  if(bytes>byte_limit){limit(r,QAPLET_RESOURCE_LIMIT);return -1;}
  if(r->cjs->alias_count+r->node_module_alias_count>=count_limit || bytes>byte_limit-r->cjs->alias_bytes-r->node_module_alias_bytes){
    limit(r,QAPLET_RESOURCE_LIMIT);return -1;
  }
  if(!native_room(r,bytes))return -1;
  cjs_alias *a=qaplet_native_alloc(r,bytes);if(!a){failure(r,QAPLET_MEMORY_LIMIT,NULL,0);return -1;}
  a->size=bytes;a->legacy_search=legacy;a->request=(char *)(a+1);a->canonical=a->request+request_size;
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
static void source_retire(qaplet_runtime *r,char *source,size_t length) {
  free(source);pthread_mutex_lock(&r->mutex);r->snapshot.source_cache_bytes-=length;pthread_mutex_unlock(&r->mutex);
}

static void drop_preparse(qaplet_runtime *r,cjs_preparse **slot,int retire_module) {
  cjs_preparse *entry=*slot;
  *slot=entry->next;
  if(entry->source.bytes)source_retire(r,entry->source.bytes,entry->source.length);
  JS_FreeValue(r->context,entry->names);
  qaplet_native_free(r,entry,entry->size);
  if(retire_module) {
    pthread_mutex_lock(&r->mutex);
    --r->snapshot.module_count;
    pthread_mutex_unlock(&r->mutex);
  }
}

static cjs_preparse **preparse_slot(qaplet_runtime *r,const char *path) {
  cjs_preparse **slot=&r->cjs->preparsed;
  while(*slot&&strcmp((*slot)->path,path))slot=&(*slot)->next;
  return slot;
}

static int admit_cjs_module(qaplet_runtime *r) {
  if(r->snapshot.module_count>=r->snapshot.limits.module_count)JS_RunGC(r->engine);
  if(check(r))return -1;
  if(r->snapshot.module_count<r->snapshot.limits.module_count)return 0;
  limit(r,QAPLET_MODULE_LIMIT);
  return -1;
}

static int open_cjs_source(qaplet_runtime *r,const char *path,int json,size_t *length,qaplet_module_input *input) {
  qaplet_source_error error;
  qaplet_code code=qaplet_module_open(r,path,input,&error);
  if(code){if(code==QAPLET_RESOURCE_LIMIT)limit(r,code);else failure(r,code,NULL,0);}
  if(code)return -1;
  if(error.operation) {
    qaplet_node_module_os_error(r,path,error.operation,error.cause);
    return -1;
  }
  uint64_t size=input->length;
  if(json&&size>r->node_resource_limits.json_bytes) {
    qaplet_module_discard(r,*input);
    limit(r,QAPLET_RESOURCE_LIMIT);
    return -1;
  }
  if(size>r->snapshot.limits.source_cache_bytes-r->snapshot.source_cache_bytes)JS_RunGC(r->engine);
  if(check(r)){qaplet_module_discard(r,*input);return -1;}
  if(size>r->snapshot.limits.source_bytes||size>r->snapshot.limits.source_cache_bytes-r->snapshot.source_cache_bytes) {
    qaplet_module_discard(r,*input);
    limit(r,QAPLET_SOURCE_TOO_LARGE);
    return -1;
  }
  *length=size;
  return 0;
}

static char *read_cjs_source(qaplet_runtime *r,const char *path,qaplet_module_input input,size_t length) {
  pthread_mutex_lock(&r->mutex);r->snapshot.source_cache_bytes+=length;pthread_mutex_unlock(&r->mutex);
  char *source=malloc(length+1);
  if(!source) {
    source_retire(r,NULL,length);
    qaplet_module_discard(r,input);
    pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);
    failure(r,QAPLET_MEMORY_LIMIT,NULL,0);
    return NULL;
  }
  qaplet_source_error error=qaplet_module_read(r,path,input,source);
  int stopped=check(r);
  if(stopped||error.operation) {
    source_retire(r,source,length);
    if(!stopped)qaplet_node_module_os_error(r,path,error.operation,error.cause);
    return NULL;
  }
  source[length]=0;
  return source;
}

typedef struct cjs_preparse_frame {
  struct cjs_preparse_frame *parent;
  const char *path;
  cjs_preparse *staged;
  JSValue *names;
  JSValue holder,edges,seen;
  uint32_t edge,edge_count,name_count;
} cjs_preparse_frame;

/* Inspect the cache record without executing an accessor during ESM link. */
static JSValue cached_cjs_record(qaplet_runtime *r,const char *path) {
  JSContext *c=r->context;
  JSValue key=filename(c,path);
  JSAtom atom=JS_IsException(key) ? JS_ATOM_NULL : JS_ValueToAtom(c,key);
  JS_FreeValue(c,key);
  if(atom==JS_ATOM_NULL)return JS_EXCEPTION;
  JSPropertyDescriptor descriptor;
  int found=JS_GetOwnProperty(c,&descriptor,r->cjs->cache,atom);
  JS_FreeAtom(c,atom);
  if(found<=0)return found<0 ? JS_EXCEPTION : JS_UNDEFINED;
  JS_FreeValue(c,descriptor.getter);
  JS_FreeValue(c,descriptor.setter);
  return descriptor.value;
}

static cjs_preparse *stage_cjs_source(qaplet_runtime *r,const char *path,cjs_source *provided,const void *transaction) {
  size_t size=sizeof(cjs_preparse)+strlen(path)+1;
  if(admit_cjs_module(r)||!native_room(r,size))return NULL;
  cjs_preparse *staged=qaplet_native_alloc(r,size);
  if(!staged)return NULL;
  staged->size=size;
  staged->transaction=transaction;
  staged->names=JS_UNDEFINED;
  memcpy(staged->path,path,strlen(path)+1);
  if(provided&&provided->bytes) {
    staged->source=*provided;
    provided->bytes=NULL;
  } else {
    qaplet_module_input input;
    if(!open_cjs_source(r,path,0,&staged->source.length,&input))
      staged->source.bytes=read_cjs_source(r,path,input,staged->source.length);
    if(!staged->source.bytes){qaplet_native_free(r,staged,size);return NULL;}
  }
  staged->next=r->cjs->preparsed;
  r->cjs->preparsed=staged;
  pthread_mutex_lock(&r->mutex);++r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);
  return staged;
}

/* A reexport follows require's canonical format rules. Read a typeless target
 * once for syntax detection and pass those charged bytes to the CJS stage. */
static int reexport_format(qaplet_runtime *r,const char *path,cjs_source *source) {
  const char *extension=qaplet_node_file_extension(path);
  if((extension&&!strcmp(extension,".json"))||qaplet_node_deferred_extension(extension))return 0;
  qaplet_node_format format;
  if(qaplet_node_classify_require(r,path,&format))return -1;
  if(format!=QAPLET_NODE_DETECT)return format==QAPLET_NODE_CJS;
  qaplet_module_input input;
  if(open_cjs_source(r,path,0,&source->length,&input))return -1;
  source->bytes=read_cjs_source(r,path,input,source->length);
  if(!source->bytes)return -1;
  JSValue compiled;
  int selected=qaplet_node_select_format(r,path,source->bytes,source->length,QAPLET_NODE_SCAN_REQUIRE,&format,&compiled);
  JS_FreeValue(r->context,compiled);
  if(selected||format!=QAPLET_NODE_CJS) {
    source_retire(r,source->bytes,source->length);
    source->bytes=NULL;
  }
  return selected ? -1 : format==QAPLET_NODE_CJS;
}

static int collect_names(qaplet_runtime *r,cjs_preparse_frame *frame,JSValueConst names,int append) {
  JSContext *c=r->context;
  uint32_t length=0;
  if(array_count(c,names,&length)<0)return -1;
  for(uint32_t i=0;i<length;++i) {
    if((i&255)==0&&check(r))return -1;
    JSValue name=JS_GetPropertyUint32(c,names,i);
    JSAtom atom=JS_IsException(name) ? JS_ATOM_NULL : JS_ValueToAtom(c,name);
    int present=atom==JS_ATOM_NULL ? -1 : JS_HasProperty(c,frame->seen,atom);
    int result=present;
    if(present==0) {
      result=JS_DefinePropertyValue(c,frame->seen,atom,JS_TRUE,0);
      if(result>=0&&append)
        result=JS_DefinePropertyValueUint32(c,*frame->names,frame->name_count++,JS_DupValue(c,name),JS_PROP_C_W_E);
    }
    JS_FreeAtom(c,atom);
    JS_FreeValue(c,name);
    if(result<0)return -1;
  }
  return 0;
}

static void retire_preparse_frame(qaplet_runtime *r,cjs_preparse_frame *frame,int failed) {
  JSContext *c=r->context;
  if(failed) {
    if(frame->staged)drop_preparse(r,preparse_slot(r,frame->path),1);
    else {
      JS_FreeValue(c,*frame->names);
      *frame->names=JS_UNDEFINED;
    }
  }
  JS_FreeValue(c,frame->seen);
  JS_FreeValue(c,frame->edges);
  JS_FreeValue(c,frame->holder);
  qaplet_native_free(r,frame,sizeof(*frame));
}

static JSValue prepare_cjs_path(qaplet_runtime *r,const char *path,cjs_source *source,cjs_preparse_frame **top,const void *transaction) {
  JSContext *c=r->context;
  cjs_preparse *staged=*preparse_slot(r,path);
  if(staged)return JS_DupValue(c,staged->names);
  JSValue holder=cached_cjs_record(r,path);
  if(JS_IsException(holder))return holder;
  cjs_record *record=JS_GetOpaque(holder,r->cjs->module_class);
  if(record&&!JS_IsUndefined(record->names)) {
    JSValue names=JS_DupValue(c,record->names);
    JS_FreeValue(c,holder);
    return names;
  }
  if(!record) {
    cjs_source detected={0};
    if(!source) {
      int commonjs=reexport_format(r,path,&detected);
      if(commonjs<=0){JS_FreeValue(c,holder);return commonjs ? JS_EXCEPTION : JS_UNDEFINED;}
      source=&detected;
    }
    staged=stage_cjs_source(r,path,source,transaction);
    if(detected.bytes)source_retire(r,detected.bytes,detected.length);
    if(!staged){JS_FreeValue(c,holder);return JS_EXCEPTION;}
  }
  JSValue *published=record ? &record->names : &staged->names;
  JSValue edges=JS_UNDEFINED;
  *published=scan_names(r,record ? record->source : staged->source.bytes,
                          record ? record->source_size : staged->source.length,&edges);
  uint32_t count=0;
  if(JS_IsException(*published)||array_count(c,edges,&count)<0)goto failed;
  if(!count) {
    JS_FreeValue(c,edges);
    JSValue names=JS_DupValue(c,*published);
    JS_FreeValue(c,holder);
    return names;
  }
  if(!native_room(r,sizeof(cjs_preparse_frame)))goto failed;
  cjs_preparse_frame *frame=qaplet_native_alloc(r,sizeof(*frame));
  if(!frame)goto failed;
  frame->parent=*top;
  frame->path=record ? record->path : staged->path;
  frame->staged=staged;
  frame->holder=holder;
  frame->names=published;
  frame->edges=edges;
  frame->edge_count=count;
  frame->seen=JS_NewObjectProto(c,JS_NULL);
  if(JS_IsException(frame->seen)||array_count(c,*published,&frame->name_count)<0||
     collect_names(r,frame,*published,0)<0) {
    retire_preparse_frame(r,frame,1);
    return JS_EXCEPTION;
  }
  *top=frame;
  return JS_DupValue(c,*published);
failed:
  if(staged)drop_preparse(r,preparse_slot(r,path),1);
  else {
    JS_FreeValue(c,*published);
    *published=JS_UNDEFINED;
  }
  JS_FreeValue(c,edges);
  JS_FreeValue(c,holder);
  return JS_EXCEPTION;
}

static int reexport_path(qaplet_runtime *r,cjs_preparse_frame *frame,char **resolved) {
  JSContext *c=r->context;
  *resolved=NULL;
  JSValue value=JS_GetPropertyUint32(c,frame->edges,frame->edge++);
  size_t length;
  const char *name=JS_IsException(value) ? NULL : JS_ToCStringLen(c,&length,value);
  JS_FreeValue(c,value);
  if(!name)return -1;
  qaplet_package_lookup selected={.status=QAPLET_PACKAGE_MISSING};
  if(length>r->node.limits.path_bytes) {
    JS_FreeCString(c,name);
    limit(r,QAPLET_RESOURCE_LIMIT);
    return -1;
  }
  if(length&&!memchr(name,0,length))
    selected=qaplet_node_package_resolve(r,name,frame->path,1);
  JS_FreeCString(c,name);
  if(check(r)){qaplet_node_realpath_release(r,selected.path);return -1;}
  if(selected.status==QAPLET_PACKAGE_FAILED&&JS_HasException(c)) {
    JSValue failure=JS_GetException(c);
    qaplet_code code=qaplet_module_exception_code(r,failure);
    if(code==QAPLET_RESOURCE_LIMIT||code==QAPLET_MEMORY_LIMIT||code==QAPLET_MODULE_LIMIT||
       code==QAPLET_SOURCE_TOO_LARGE) {
      JS_Throw(c,failure);
      qaplet_node_realpath_release(r,selected.path);
      return -1;
    }
    JS_FreeValue(c,failure);
  }
  int error=0;
  qaplet_code code=QAPLET_OK;
  if(selected.path&&strncmp(selected.path,"node:",5))
    code=qaplet_node_realpath(r,selected.path,resolved,&error);
  qaplet_node_realpath_release(r,selected.path);
  if(code)return -1;
  return 0;
}

static void finish_preparse(qaplet_runtime *r,const void *transaction,int failed) {
  cjs_preparse **slot=&r->cjs->preparsed;
  while(*slot) {
    cjs_preparse *staged=*slot;
    if(staged->transaction==transaction) {
      if(failed){drop_preparse(r,slot,1);continue;}
      staged->transaction=NULL;
    }
    slot=&staged->next;
  }
}

JSValue qaplet_cjs_preparse(qaplet_runtime *r,const char *path,char *source,size_t length) {
  JSContext *c=r->context;
  cjs_source input={source,length};
  cjs_preparse_frame *top=NULL,*completed_records=NULL;
  JSValue names=state(r) ? JS_EXCEPTION : prepare_cjs_path(r,path,&input,&top,&input);
  if(input.bytes)source_retire(r,input.bytes,input.length);
  int failed=JS_IsException(names);
  /* Publish each module's direct names before following its edges. When an
   * edge reaches an ancestor, copy that ancestor's names at that point. */
  while(top&&!failed) {
    cjs_preparse_frame *frame=top;
    if(check(r)){failed=1;break;}
    if(frame->edge==frame->edge_count) {
      top=frame->parent;
      if(top)failed=collect_names(r,top,*frame->names,1)<0;
      if(frame->staged)retire_preparse_frame(r,frame,0);
      else {
        frame->parent=completed_records;
        completed_records=frame;
      }
    } else {
      char *target=NULL;
      failed=reexport_path(r,frame,&target)<0;
      if(!failed&&target) {
        JSValue child=prepare_cjs_path(r,target,NULL,&top,&input);
        failed=JS_IsException(child)||(!JS_IsUndefined(child)&&top==frame&&collect_names(r,frame,child,1)<0);
        JS_FreeValue(c,child);
      }
      qaplet_node_realpath_release(r,target);
    }
  }
  while(top) {
    cjs_preparse_frame *frame=top;
    top=frame->parent;
    retire_preparse_frame(r,frame,1);
  }
  while(completed_records) {
    cjs_preparse_frame *frame=completed_records;
    completed_records=frame->parent;
    retire_preparse_frame(r,frame,failed);
  }
  if(r->cjs)finish_preparse(r,&input,failed);
  if(!failed)return names;
  JS_FreeValue(c,names);
  return JS_EXCEPTION;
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

typedef enum { CJS_LOAD_REQUIRE, CJS_LOAD_MAIN, CJS_LOAD_IMPORT } cjs_load_kind;

typedef struct {
  cjs_load_kind kind;
  JSValueConst parent;
  const char *requested_path;
  const char *entry_url;
  const char *request_key;
  const cjs_alias *alias;
  int legacy_search;
  char *owned_canonical_path;
} cjs_file_request;

/* The request fields are borrowed except owned_canonical_path, which is
 * consumed on every return path. */
static JSValue load_file(qaplet_runtime *,const cjs_file_request *);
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
  const char *base=parent?parent->path:JS_ToCString(c,data[1]);if(!base)goto done;
  char *key=request_key(r,base,name,NULL,0),*path=NULL;int legacy=0;
  qaplet_package_status status=QAPLET_PACKAGE_FAILED;
  if(key){const cjs_alias *a=find_alias(r,key);
    if(a){legacy=a->legacy_search;path=native_copy(r,a->canonical);
      if(path){JSValue display=filename(c,path);JSAtom atom=JS_ValueToAtom(c,display);JS_FreeValue(c,display);
        JSValue cached=atom==JS_ATOM_NULL?JS_EXCEPTION:JS_GetProperty(c,r->cjs->cache,atom);JS_FreeAtom(c,atom);
        if(JS_IsException(cached))goto request_done;
        if(!JS_IsUndefined(cached)){result=add_child(c,data[0],cached)<0?JS_EXCEPTION:JS_GetPropertyStr(c,cached,"exports");JS_FreeValue(c,cached);goto request_done;}
        JS_FreeValue(c,cached);if(!legacy){qaplet_node_realpath_release(r,path);path=NULL;}
      }}
    if(!path&&!JS_HasException(c)){
      qaplet_package_lookup lookup=qaplet_node_package_resolve(r,name,base,1);
      path=lookup.path;legacy=lookup.legacy_search;status=lookup.status;
    }
    if(path){
      if(!strncmp(path,"node:",5)){int provided=0;const char *id=qaplet_node_builtin(path,strlen(path),&provided);result=provided?qaplet_node_builtin_value(r,id):failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);}
      else {
        cjs_file_request request={.kind=CJS_LOAD_REQUIRE,.parent=data[0],.request_key=key,
                                  .alias=a,.legacy_search=legacy};
        if(a&&a->legacy_search){request.owned_canonical_path=path;path=NULL;}
        else request.requested_path=path;
        result=load_file(r,&request);
      }
    }else if(status==QAPLET_PACKAGE_MISSING)result=missing(r,data[0]);
  }
 request_done:qaplet_node_realpath_release(r,key);qaplet_node_realpath_release(r,path);if(!parent)JS_FreeCString(c,base);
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
  if(!argc||!JS_IsString(argv[0]))return failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_TYPE",1);
  size_t length;const char *name=JS_ToCStringLen(c,&length,argv[0]);if(!name)return JS_EXCEPTION;
  JSValue result=JS_EXCEPTION;char *base=NULL,*key=NULL;cjs_lookup *paths=NULL,*last=NULL;int options=0;
  qaplet_package_lookup lookup={.status=QAPLET_PACKAGE_FAILED};
  if(length>r->node.limits.path_bytes){result=limit(r,QAPLET_RESOURCE_LIMIT);goto done;}
  if(!qaplet_utf8_valid(name,length)){result=failure(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);goto done;}
  base=require_base(r,data);if(!base)goto done;
  if(magic){result=qaplet_node_lookup_paths(r,name,base);goto done;}
  if(!length){result=failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);goto done;}
  if(memchr(name,0,length)){result=missing(r,data[0]);goto done;}
  int registered=0;const char *builtin=qaplet_node_builtin(name,length,&registered);
  if(builtin||!strncmp(name,"node:",5)){result=registered?JS_NewString(c,name):failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);goto done;}
  if(argc>1&&!JS_IsUndefined(argv[1])&&!JS_IsNull(argv[1])){
    JSValue conditions=JS_GetPropertyStr(c,argv[1],"conditions");if(JS_IsException(conditions))goto done;
    int custom=JS_ToBool(c,conditions);JS_FreeValue(c,conditions);if(custom){result=failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);goto done;}
    if(JS_IsObject(argv[1])&&!JS_IsFunction(c,argv[1])){
      JSValue list=JS_GetPropertyStr(c,argv[1],"paths");if(JS_IsException(list))goto done;
      if(!JS_IsUndefined(list)){
        options=1;if(!JS_IsArray(c,list)){JS_FreeValue(c,list);result=failure(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);goto done;}
        JSValue size=JS_GetPropertyStr(c,list,"length");uint32_t n=0;int bad=JS_IsException(size)||JS_ToUint32(c,&n,size);JS_FreeValue(c,size);
        for(uint32_t i=0;!bad&&i<n;++i){if(check(r)){bad=1;break;}JSValue item=JS_GetPropertyUint32(c,list,i);cjs_lookup *p=JS_IsException(item)?NULL:lookup_path(r,item);JS_FreeValue(c,item);if(!p){bad=1;break;}if(last)last->next=p;else paths=p;last=p;}
        JS_FreeValue(c,list);if(bad)goto done;
      }else JS_FreeValue(c,list);
    }
  }
  key=request_key(r,base,name,paths,options);if(!key)goto done;
  cjs_alias *alias=find_alias(r,key);
  if(JS_HasException(c))goto done;
  if(alias&&alias->legacy_search){result=filename(c,alias->canonical);goto done;}
  if(!options)lookup=qaplet_node_package_resolve(r,name,base,1);
  else {
    lookup=qaplet_node_package_local(r,name,base);
    if(lookup.status==QAPLET_PACKAGE_UNHANDLED){
      if(qaplet_node_cjs_request(name)==QAPLET_CJS_ABSOLUTE)lookup=qaplet_node_package_resolve(r,name,base,1);
      else {
        lookup.status=QAPLET_PACKAGE_MISSING;
        for(cjs_lookup *p=paths;p&&lookup.status==QAPLET_PACKAGE_MISSING;p=p->next)
          lookup=qaplet_node_package_search(r,name,p->parent);
      }
    }
  }
  if(lookup.path){char *canonical=NULL;int error=0;
    if(!strncmp(lookup.path,"node:",5))result=JS_NewString(c,lookup.path);
    else {if(!alias)alias=find_alias(r,key);if(JS_HasException(c))goto done;if(alias)result=filename(c,alias->canonical);
      else if(!qaplet_node_realpath(r,lookup.path,&canonical,&error)){if(canonical){if(!remember(r,key,canonical,lookup.legacy_search))result=filename(c,canonical);}else result=missing(r,data[0]);qaplet_node_realpath_release(r,canonical);}}
  }else if(lookup.status==QAPLET_PACKAGE_MISSING)result=missing(r,data[0]);
 done:lookup_free(r,paths);qaplet_node_realpath_release(r,key);qaplet_node_realpath_release(r,lookup.path);qaplet_node_realpath_release(r,base);JS_FreeCString(c,name);return result;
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
static JSValue module_directory(JSContext *c,JSValueConst display) {
  const char *name=JS_ToCString(c,display);
  if(!name)return JS_EXCEPTION;
  const char *slash=strrchr(name,'/'),*back=IsWindows()?strrchr(name,'\\'):NULL;
  if(back&&(!slash||back>slash))slash=back;
  size_t n=slash?(size_t)(slash-name):0;
  if(slash==name || (IsWindows()&&n==2&&name[1]==':'))++n;
  JSValue directory=JS_NewStringLen(c,name,n);
  JS_FreeCString(c,name);
  return directory;
}

static int record_property(JSContext *c,JSValueConst module,const char *name,JSValue value) {
  if(JS_IsException(value))return -1;
  return JS_DefinePropertyValueStr(c,module,name,value,JS_PROP_C_W_E);
}

/* The ESM job owns the module and source. A new public record after cache
 * deletion keeps the original ESM value and its own parent/children links. */
static JSValue publish_esm_require(qaplet_runtime *r,JSValueConst parent,JSAtom key,
                                   const char *path,JSValue value) {
  if(JS_IsException(value))return value;
  JSContext *c=r->context;
  JSValue module=JS_NewObject(c);
  JSValue display=JS_IsException(module) ? JS_EXCEPTION : JS_AtomToString(c,key);
  if(JS_IsException(display) ||
     record_property(c,module,"id",JS_DupValue(c,display))<0 ||
     record_property(c,module,"filename",JS_DupValue(c,display))<0 ||
     record_property(c,module,"path",module_directory(c,display))<0 ||
     record_property(c,module,"paths",qaplet_node_lookup_paths(r,"",path))<0 ||
     record_property(c,module,"parent",JS_DupValue(c,parent))<0 ||
     record_property(c,module,"children",JS_NewArray(c))<0 ||
     record_property(c,module,"require",require_function(r,module,0,path))<0 ||
     record_property(c,module,"exports",JS_DupValue(c,value))<0 ||
     record_property(c,module,"loaded",JS_TRUE)<0 ||
     add_child(c,parent,module)<0) {
    JS_FreeValue(c,value);
    value=JS_EXCEPTION;
  } else if(JS_SetProperty(c,r->cjs->cache,key,JS_DupValue(c,module))<0) {
    JSValue error=JS_GetException(c);
    remove_child(c,parent,module);
    JS_FreeValue(c,value);
    value=JS_Throw(c,error);
  }
  JS_FreeValue(c,display);
  JS_FreeValue(c,module);
  return value;
}

JSValue qaplet_cjs_create_require(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);if(check(r))return JS_EXCEPTION;
  JSValue display=JS_UNDEFINED;char *base=qaplet_node_create_require_base(r,argc?argv[0]:JS_UNDEFINED,&display);if(!base)return JS_EXCEPTION;
  if(state(r)){JS_FreeValue(c,display);qaplet_node_realpath_release(r,base);return JS_EXCEPTION;}
  JSValue parent=JS_NewObjectProto(c,JS_NULL),result=JS_EXCEPTION;
  JSValue directory=JS_UNDEFINED,children=JS_UNDEFINED,paths=JS_UNDEFINED;
  if(JS_IsException(parent))goto done;
  directory=module_directory(c,display);if(JS_IsException(directory))goto done;
  children=JS_NewArray(c);if(JS_IsException(children))goto done;
  paths=qaplet_node_lookup_paths(r,"",base);if(JS_IsException(paths))goto done;
  if(JS_SetPropertyStr(c,parent,"filename",JS_DupValue(c,display))<0||
     JS_SetPropertyStr(c,parent,"id",JS_DupValue(c,display))<0||
     JS_SetPropertyStr(c,parent,"path",JS_DupValue(c,directory))<0||
     JS_SetPropertyStr(c,parent,"parent",JS_UNDEFINED)<0||
     JS_SetPropertyStr(c,parent,"children",JS_DupValue(c,children))<0||
     JS_SetPropertyStr(c,parent,"loaded",JS_FALSE)<0||
     JS_SetPropertyStr(c,parent,"paths",JS_DupValue(c,paths))<0)goto done;
  result=require_function(r,parent,1,base);
 done:
  JS_FreeValue(c,paths);JS_FreeValue(c,children);JS_FreeValue(c,directory);
  JS_FreeValue(c,parent);JS_FreeValue(c,display);qaplet_node_realpath_release(r,base);return result;
}
static void retire_unpublished_record(qaplet_runtime *r,cjs_record *record,int counted) {
  if(record->source)source_retire(r,record->source,record->source_size);
  JS_FreeValue(r->context,record->names);
  qaplet_native_free(r,record->path,record->path_size);
  qaplet_native_free(r,record,sizeof(*record));
  if(counted) {
    pthread_mutex_lock(&r->mutex);--r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);
  }
}

static JSValue load_file(qaplet_runtime *r,const cjs_file_request *request) {
  const char *requested_path=request->requested_path;
  const char *resolution=request->request_key ? request->request_key : requested_path;
  const char *entry_url=request->entry_url;
  const cjs_alias *alias=request->alias;
  char *canonical=request->owned_canonical_path;
  JSValueConst parent=request->parent;
  int main=request->kind==CJS_LOAD_MAIN,from_import=request->kind==CJS_LOAD_IMPORT;
  JSContext *c=r->context;if(check(r)){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}
  if(!alias && !from_import){alias=find_alias(r,resolution);if(JS_HasException(c)){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}}
  if(!canonical){
    if(alias){canonical=native_copy(r,alias->canonical);if(!canonical)return JS_EXCEPTION;}
    else {int canonical_error=0;if(qaplet_node_realpath(r,requested_path,&canonical,&canonical_error))return JS_EXCEPTION;errno=canonical_error;}
  }
  if(!canonical)return missing(r,parent);
  /* Exact-file require uses the canonical target and Node's unregistered
   * extension fallback. Recognized deferred formats must not execute as JS. */
  const char *extension=qaplet_node_file_extension(canonical);
  int json=extension && !strcmp(extension,".json");
  if(qaplet_node_deferred_extension(extension)) {
    qaplet_node_realpath_release(r,canonical);return failure(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);
  }
  size_t path_size=strlen(canonical)+1;
  if(path_size-1>r->node.limits.path_bytes){qaplet_node_realpath_release(r,canonical);return limit(r,QAPLET_RESOURCE_LIMIT);}
  int esm=path_size>=5 && !strcmp(canonical+path_size-5,".mjs");
  if(main && esm) {
    JSValue value=qaplet_node_esm_entry(r,entry_url?entry_url:canonical,NULL,0,0);qaplet_node_realpath_release(r,canonical);return value;
  }
  if(!main && !alias && !from_import && remember(r,resolution,canonical,request->legacy_search)){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}
  JSValue key=filename(c,canonical);JSAtom atom=JS_ValueToAtom(c,key);JS_FreeValue(c,key);
  if(atom==JS_ATOM_NULL){qaplet_node_realpath_release(r,canonical);return JS_EXCEPTION;}
  JSValue cached=JS_GetProperty(c,r->cjs->cache,atom);
  if(JS_IsException(cached)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return cached;}
  if(!JS_IsUndefined(cached)){
    JSValue result=add_child(c,parent,cached)<0 ? JS_EXCEPTION : JS_GetPropertyStr(c,cached,"exports");
    if(from_import) {
      cjs_preparse **slot=preparse_slot(r,canonical);
      if(*slot)drop_preparse(r,slot,1);
    }
    JS_FreeValue(c,cached);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return result;
  }
  JS_FreeValue(c,cached);
  if(!main && esm) {
    JSValue value=qaplet_node_esm_require(r,canonical,NULL,0);
    value=publish_esm_require(r,parent,atom,canonical,value);
    qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return value;
  }
  if(!main&&!from_import&&!json&&(!extension||strcmp(extension,".cjs"))) {
    JSValue value;
    int existing=qaplet_node_esm_require_cached(r,canonical,&value);
    if(existing) {
      if(existing>0)value=publish_esm_require(r,parent,atom,canonical,value);
      qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);
      return existing<0 ? JS_EXCEPTION : value;
    }
  }
  cjs_preparse **staged_slot=preparse_slot(r,canonical);
  cjs_preparse *staged=*staged_slot;
  int counted=staged!=NULL;
  if(!counted&&admit_cjs_module(r)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  if(!native_room(r,sizeof(cjs_record)+path_size)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  qaplet_module_input input={.fd=-1};
  size_t length=staged ? staged->source.length : 0;
  if(!staged) {
    if(open_cjs_source(r,canonical,json,&length,&input)){qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
    if(!native_room(r,sizeof(cjs_record)+path_size)){qaplet_module_discard(r,input);qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  }
  cjs_record *record=qaplet_native_alloc(r,sizeof(*record));
  char *path=record ? qaplet_native_alloc(r,path_size) : NULL;
  if(!record || !path){qaplet_module_discard(r,input);qaplet_native_free(r,record,sizeof(*record));qaplet_node_realpath_release(r,canonical);JS_FreeAtom(c,atom);return failure(r,QAPLET_MEMORY_LIMIT,NULL,0);}
  memcpy(path,canonical,path_size);qaplet_node_realpath_release(r,canonical);
  record->path=path;
  record->path_size=path_size;
  record->source_size=length;
  record->names=JS_UNDEFINED;
  if(staged) {
    /* Move the source, name set and module reservation into the execution record. */
    record->source=staged->source.bytes;
    record->names=staged->names;
    staged->source.bytes=NULL;
    staged->names=JS_UNDEFINED;
    drop_preparse(r,staged_slot,0);
  } else {
    record->source=read_cjs_source(r,path,input,length);
    if(!record->source){retire_unpublished_record(r,record,0);JS_FreeAtom(c,atom);return JS_EXCEPTION;}
  }
  char *source=record->source;
  record->runtime=r;
  qaplet_node_format format=QAPLET_NODE_CJS;JSValue function=JS_UNDEFINED;
  int selection=json ? 0 : qaplet_node_select_format(r,path,source,length,main?QAPLET_NODE_MAIN:QAPLET_NODE_REQUIRE,&format,&function);
  if(selection && selection!=QAPLET_NODE_CJS_SYNTAX_WARNING) {
    retire_unpublished_record(r,record,counted);JS_FreeAtom(c,atom);return JS_EXCEPTION;
  }
  if(format==QAPLET_NODE_ESM || format==QAPLET_NODE_CJS_MAIN_ESM) {
    JSValue value;
    record->source=NULL;
    if(counted){pthread_mutex_lock(&r->mutex);--r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);}
    if(main)value=qaplet_node_esm_entry(r,entry_url?entry_url:path,source,length,format==QAPLET_NODE_CJS_MAIN_ESM);
    else value=publish_esm_require(r,parent,atom,path,qaplet_node_esm_require(r,path,source,length));
    retire_unpublished_record(r,record,0);JS_FreeAtom(c,atom);return value;
  }
  JSValue compile_error=selection==QAPLET_NODE_CJS_SYNTAX_WARNING?JS_GetException(c):JS_UNDEFINED;
  if(main && !alias && remember(r,requested_path,path,1)) {
    JS_FreeValue(c,compile_error);JS_FreeValue(c,function);retire_unpublished_record(r,record,counted);JS_FreeAtom(c,atom);return JS_EXCEPTION;
  }
  JSValue module=JS_NewObjectClass(c,r->cjs->module_class);
  if(JS_IsException(module)){JS_FreeValue(c,compile_error);JS_FreeValue(c,function);retire_unpublished_record(r,record,counted);JS_FreeAtom(c,atom);return module;}
  JS_SetOpaque(module,record);
  if(!counted){pthread_mutex_lock(&r->mutex);++r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);}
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
  if(json){
    JSValue value=qaplet_node_json_parse(r,source,length,path,0);
    source_retire(r,source,length);record->source=NULL;record->source_size=0;
    if(JS_IsException(value))goto failed;
    if(check(r)){JS_FreeValue(c,value);goto failed;}
    if(JS_SetPropertyStr(c,module,"exports",value)<0)goto failed;
  }else{
    JSValue args[5]={exports,require,module,filename(c,path),dirname};
    record->caller=r->cjs->executing;
    r->cjs->executing=record;
    result=JS_IsException(args[3]) ? JS_EXCEPTION : JS_Call(c,wrapper,exports,5,args);
    r->cjs->executing=record->caller;
    record->caller=NULL;
    JS_FreeValue(c,args[3]);
    if(JS_IsException(result) || check(r)){JS_FreeValue(c,result);result=JS_EXCEPTION;goto failed;}
    JS_FreeValue(c,result);result=JS_UNDEFINED;
  }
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
JSValue qaplet_cjs_import(qaplet_runtime *r,char *path) {
  if(state(r)){qaplet_node_realpath_release(r,path);return JS_EXCEPTION;}
  return load_file(r,&(cjs_file_request){.kind=CJS_LOAD_IMPORT,.parent=JS_NULL,.owned_canonical_path=path});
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
    JSValue value=native ? load_file(r,&(cjs_file_request){.kind=CJS_LOAD_MAIN,.parent=JS_NULL,
                                                         .requested_path=native,.entry_url=copy}) : JS_EXCEPTION;
    if(native)qaplet_native_free(r,native,strlen(native)+1);qaplet_native_free(r,copy,size);return value;
  }
  if(IsWindows()){
    for(size_t i=0;copy[i];++i)if(copy[i]=='\\')copy[i]='/';
    if(isalpha((unsigned char)copy[0]) && copy[1]==':'){char drive=copy[0];copy[0]='/';copy[1]=toupper((unsigned char)drive);}
  }
  JSValue value=load_file(r,&(cjs_file_request){.kind=CJS_LOAD_MAIN,.parent=JS_NULL,.requested_path=copy});
  qaplet_native_free(r,copy,size);return value;
}
