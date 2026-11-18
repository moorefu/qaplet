/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_process.h"
#include "node_resources.h"
#include <errno.h>
#include <pwd.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/str/str.h"
#include "libc/nt/systeminfo.h"
#include "libc/nt/dll.h"
#include "libc/nt/runtime.h"
/* Pinned files.h has a duplicated SID tag; use its exact public thunk declaration. */
extern bool32 OpenProcessToken(int64_t,uint32_t,int64_t *);

#ifdef __x86_64__
static pthread_once_t comparison_once=PTHREAD_ONCE_INIT;
static int32_t (__msabi *compare_ordinal)(const char16_t *,int32_t,const char16_t *,int32_t,bool32);
static void comparison_init(void){
  /* Borrow the permanently loaded system module; no DLL reference is acquired. */
  intptr_t module=GetModuleHandleW(u"kernel32.dll");
  if(module)compare_ordinal=(void *)GetProcAddress(module,"CompareStringOrdinal");
}
#endif
static uint32_t point(const unsigned char **text){
  uint32_t p=*(*text)++;unsigned count=0;
  if(p>=0xf0){p&=7;count=3;}else if(p>=0xe0){p&=15;count=2;}else if(p>=0xc0){p&=31;count=1;}
  while(count--)p=(p<<6)|(*(*text)++&63);return p;
}
static int utf16_point(char16_t *out,uint32_t p){
  if(p<65536){out[0]=p;return 1;}p-=65536;out[0]=0xd800+(p>>10);out[1]=0xdc00+(p&1023);return 2;
}
static int key_equal(const char *first,const char *second){
  if(!IsWindows())return !strcmp(first,second);
#ifdef __x86_64__
  /* Windows ordinal case folding uses the OS uppercase table, independent of
   * locale and without normalization or multi-character expansions.
   * https://learn.microsoft.com/windows/win32/api/stringapiset/nf-stringapiset-comparestringordinal */
  const unsigned char *a=(const unsigned char *)first,*b=(const unsigned char *)second;
  while(*a && *b){
    char16_t x[2],y[2];int nx=utf16_point(x,point(&a)),ny=utf16_point(y,point(&b));
    if(compare_ordinal(x,nx,y,ny,1)!=2)return 0;
  }
  return !*a && !*b;
#else
  return 0;
#endif
}

typedef struct environment_entry {
  struct environment_entry *next;
  size_t size,key_length,value_length;
  char text[]; /* key NUL value NUL; first spelling and insertion order survive replacement. */
} environment_entry;
typedef struct process_view {
  environment_entry *env,*tail;
  size_t count,bytes;
} process_view;
static pthread_once_t env_once=PTHREAD_ONCE_INIT;
static JSClassID env_class;
static void env_class_id(void){JS_NewClassID(&env_class);}
static int room(qaplet_runtime *r,size_t bytes){
  pthread_mutex_lock(&r->mutex);
  int result=bytes<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  pthread_mutex_unlock(&r->mutex);return result;
}
static environment_entry **find(process_view *v,const char *key){
  environment_entry **link=&v->env;
  while(*link && !key_equal((*link)->text,key))link=&(*link)->next;
  return link;
}
static const char *lookup(qaplet_runtime *r,const char *key){
  process_view *v=r->node_process_state;environment_entry *entry=*find(v,key);
  return entry ? entry->text+entry->key_length+1 : NULL;
}
static void publish(qaplet_runtime *r,process_view *v){
  pthread_mutex_lock(&r->mutex);r->node_view_env_pairs=v->count;r->node_view_env_bytes=v->bytes;pthread_mutex_unlock(&r->mutex);
}
static qaplet_code put(qaplet_runtime *r,const char *key,const char *value){
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_BAD_STATE;
  process_view *v=r->node_process_state;
  if(!*key || strchr(key,'='))return QAPLET_OK;
  environment_entry **link=find(v,key),*old=*link;
  size_t a=old ? old->key_length : strlen(key),b=strlen(value);
  size_t before=old ? old->key_length+old->value_length+2 : 0;
  uint64_t available=r->node.limits.env_bytes-(v->bytes-before);
  if((!old && v->count>=r->node.limits.env_pairs) || a>=available || b>=available-a-1 ||
     a>SIZE_MAX-b-2 || a+b+2>SIZE_MAX-sizeof(environment_entry))return QAPLET_RESOURCE_LIMIT;
  size_t size=sizeof(environment_entry)+a+b+2;
  environment_entry *entry=old;
  if(!old || size>old->size){
    if(!room(r,size))return QAPLET_RESOURCE_LIMIT;
    entry=qaplet_native_alloc(r,size);if(!entry)return QAPLET_MEMORY_LIMIT;
    entry->size=size;entry->key_length=a;
    memcpy(entry->text,old ? old->text : key,a+1);
    if(old){entry->next=old->next;*link=entry;if(v->tail==old)v->tail=entry;}
    else {if(v->tail)v->tail->next=entry;else v->env=entry;v->tail=entry;++v->count;}
  }
  memcpy(entry->text+a+1,value,b+1);entry->value_length=b;
  v->bytes=v->bytes-before+a+b+2;
  if(old && old!=entry)qaplet_native_free(r,old,old->size);
  publish(r,v);return QAPLET_OK;
}
static int erase(qaplet_runtime *r,const char *key){
  process_view *v=r->node_process_state;environment_entry **link=find(v,key),*entry=*link;
  if(entry){
    *link=entry->next;if(v->tail==entry){v->tail=v->env;while(v->tail && v->tail->next)v->tail=v->tail->next;}
    --v->count;v->bytes-=entry->key_length+entry->value_length+2;qaplet_native_free(r,entry,entry->size);publish(r,v);
  }
  return 1;
}
static JSValue typed_error(JSContext *c,const char *code,const char *message){
  JS_ThrowTypeError(c,"%s",message);JSValue error=JS_GetException(c);
  if(JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,code),JS_PROP_C_W_E)<0){JS_FreeValue(c,error);return JS_EXCEPTION;}
  return JS_Throw(c,error);
}
static const char *key_text(JSContext *c,JSAtom atom){
  JSValue key=JS_AtomToValue(c,atom);int symbol=JS_IsSymbol(key);JS_FreeValue(c,key);
  return symbol ? NULL : JS_AtomToCString(c,atom);
}
static int env_get(JSContext *c,JSPropertyDescriptor *desc,JSValueConst self,JSAtom atom){
  (void)self;const char *key=key_text(c,atom);if(!key)return JS_HasException(c) ? -1 : 0;
  const char *value=lookup(JS_GetContextOpaque(c),key);JS_FreeCString(c,key);if(!value)return 0;
  if(desc){desc->flags=JS_PROP_C_W_E;desc->getter=desc->setter=JS_UNDEFINED;desc->value=JS_NewString(c,value);if(JS_IsException(desc->value))return -1;}
  return 1;
}
static int env_keys(JSContext *c,JSPropertyEnum **out,uint32_t *count,JSValueConst self){
  (void)self;process_view *v=((qaplet_runtime *)JS_GetContextOpaque(c))->node_process_state;
  *out=NULL;*count=0;if(!v->count)return 0;
  JSPropertyEnum *keys=js_mallocz(c,v->count*sizeof(*keys));if(!keys)return -1;
  uint32_t n=0;for(environment_entry *entry=v->env;entry;entry=entry->next){
    keys[n].atom=JS_NewAtomLen(c,entry->text,entry->key_length);
    if(!keys[n].atom){for(uint32_t i=0;i<n;++i)JS_FreeAtom(c,keys[i].atom);js_free(c,keys);return -1;}
    keys[n++].is_enumerable=1;
  }
  *out=keys;*count=n;return 0;
}
static int env_set(JSContext *c,JSValueConst self,JSAtom atom,JSValueConst value,JSValueConst receiver,int flags){
  (void)self;(void)receiver;(void)flags;
  const char *key=key_text(c,atom);if(!key){if(!JS_HasException(c))JS_ThrowTypeError(c,"Environment keys must be strings");return -1;}
  const char *text=JS_ToCString(c,value);if(!text){JS_FreeCString(c,key);return -1;}
  qaplet_code code=put(JS_GetContextOpaque(c),key,text);JS_FreeCString(c,key);JS_FreeCString(c,text);
  if(code){if(code==QAPLET_RESOURCE_LIMIT)qaplet_node_limit_error(c);else JS_ThrowOutOfMemory(c);return -1;}return 1;
}
static int env_delete(JSContext *c,JSValueConst self,JSAtom atom){
  (void)self;const char *key=key_text(c,atom);if(!key)return JS_HasException(c) ? -1 : 1;
  int result=erase(JS_GetContextOpaque(c),key);JS_FreeCString(c,key);return result;
}
static int env_define(JSContext *c,JSValueConst self,JSAtom atom,JSValueConst value,JSValueConst getter,JSValueConst setter,int flags){
  (void)getter;(void)setter;
  if((flags&(JS_PROP_HAS_GET|JS_PROP_HAS_SET)) || (flags&JS_PROP_C_W_E)!=JS_PROP_C_W_E || !(flags&JS_PROP_HAS_VALUE)){
    typed_error(c,"ERR_INVALID_OBJECT_DEFINE_PROPERTY","Environment properties require a writable, enumerable, configurable value");return -1;
  }
  return env_set(c,self,atom,value,self,flags);
}
static int env_prevent_extensions(JSContext *c,JSValueConst self){(void)c;(void)self;return 0;}
static JSClassExoticMethods env_exotic={.get_own_property=env_get,.get_own_property_names=env_keys,.delete_property=env_delete,.define_own_property=env_define,.set_property=env_set,.prevent_extensions=env_prevent_extensions};
qaplet_code qaplet_node_process_view_init(qaplet_runtime *r){
#ifdef __x86_64__
  if(IsWindows()){pthread_once(&comparison_once,comparison_init);if(!compare_ordinal)return QAPLET_UNSUPPORTED;}
#endif
  if(!room(r,sizeof(process_view)))return QAPLET_RESOURCE_LIMIT;
  process_view *v=qaplet_native_alloc(r,sizeof(*v));if(!v)return QAPLET_MEMORY_LIMIT;r->node_process_state=v;
  for(size_t i=0;i<r->node.env_count;++i){
    const qaplet_string *input=&r->node_env[i];const char *separator=memchr(input->data,'=',input->length);size_t a=separator-input->data;
    /* Initial input is copied without temporarily modifying the immutable snapshot. */
    if(!room(r,input->length+2))return QAPLET_RESOURCE_LIMIT;
    char *text=qaplet_native_alloc(r,input->length+2);if(!text)return QAPLET_MEMORY_LIMIT;
    memcpy(text,input->data,input->length);text[a]=0;text[input->length]=0;
    qaplet_code code=put(r,text,text+a+1);qaplet_native_free(r,text,input->length+2);if(code)return code;
  }
  pthread_once(&env_once,env_class_id);
  JSClassDef definition={"process.env",.exotic=&env_exotic};
  if(JS_NewClass(r->engine,env_class,&definition)<0)return QAPLET_MEMORY_LIMIT;
  return QAPLET_OK;
}
JSValue qaplet_node_process_environment(qaplet_runtime *r){
  JSContext *c=r->context;JSValue object=JS_NewObject(c);if(JS_IsException(object))return object;
  JSValue prototype=JS_GetPrototype(c,object);JS_FreeValue(c,object);if(JS_IsException(prototype))return prototype;
  object=JS_NewObjectProtoClass(c,prototype,env_class);JS_FreeValue(c,prototype);return object;
}
void qaplet_node_process_view_dispose(qaplet_runtime *r){
  process_view *v=r->node_process_state;if(!v)return;
  environment_entry *entry=v->env;while(entry){environment_entry *next=entry->next;qaplet_native_free(r,entry,entry->size);entry=next;}
  qaplet_native_free(r,v,sizeof(*v));r->node_process_state=NULL;
}
static void profile_retire(qaplet_runtime *r,int64_t handle,int library){
  int ok=library ? FreeLibrary(handle) : CloseHandle(handle);int error=ok ? 0 : GetLastError();
  pthread_mutex_lock(&r->mutex);--r->native_handles;
  if(!ok){
    ++r->native_uncertain_handles;
    if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_WIN32;}
  }
  pthread_mutex_unlock(&r->mutex);
}
static JSValue home_fallback(JSContext *c,qaplet_runtime *r){
  size_t capacity=IsWindows() ? 98305 : r->node.limits.path_bytes+1;
  pthread_mutex_lock(&r->mutex);
  int fits=capacity<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes && (!IsWindows() || qaplet_native_handles_room_locked(r,2));
  if(fits && IsWindows()){r->native_handles+=2;if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;}
  pthread_mutex_unlock(&r->mutex);
  if(!fits)return qaplet_node_limit_error(c);
  char *buffer=qaplet_native_alloc(r,capacity);
  if(!buffer){if(IsWindows()){pthread_mutex_lock(&r->mutex);r->native_handles-=2;pthread_mutex_unlock(&r->mutex);}return JS_EXCEPTION;}
  JSValue result=JS_UNDEFINED;
  if(IsWindows()){
#ifdef __x86_64__
    /* Userenv is loaded only from the actual system directory. Unlike the
     * Shell Known Folder environment expansion, this query reads the token's
     * real profile even when the Host inherited a synthetic USERPROFILE.
     * https://learn.microsoft.com/windows/win32/api/userenv/nf-userenv-getuserprofiledirectoryw */
    char16_t system[32768],wide[32768];uint32_t n=GetSystemDirectory(system,32768);
    int64_t library=0,token=0;uint32_t error=0;int success=0;
    if(n && n<32768-12){
      const char16_t suffix[]=u"\\userenv.dll";memcpy(system+n,suffix,sizeof(suffix));
      library=LoadLibraryEx(system,0,0x800);if(!library)error=GetLastError();
    }else error=GetLastError();
    if(library){
      bool32 (__msabi *profile)(int64_t,char16_t *,uint32_t *)=(void *)GetProcAddress(library,"GetUserProfileDirectoryW");
      if(profile && OpenProcessToken(GetCurrentProcess(),8,&token)){
        uint32_t size=32768;success=profile(token,wide,&size);if(!success)error=GetLastError();
      }else error=GetLastError();
    }
    if(token)profile_retire(r,token,0);else {pthread_mutex_lock(&r->mutex);--r->native_handles;pthread_mutex_unlock(&r->mutex);}
    if(library)profile_retire(r,library,1);else {pthread_mutex_lock(&r->mutex);--r->native_handles;pthread_mutex_unlock(&r->mutex);}
    if(success){tprecode16to8(buffer,capacity,wide);result=strlen(buffer)>r->node.limits.path_bytes ? qaplet_node_limit_error(c) : JS_NewString(c,buffer);}
    else if(error==8 || error==14){pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);result=JS_ThrowOutOfMemory(c);}
    else result=JS_ThrowInternalError(c,"OS home directory lookup failed");
#else
    result=JS_ThrowInternalError(c,"OS home directory lookup unavailable");
#endif
  }else{
    struct passwd user,*found=NULL;int status=getpwuid_r(geteuid(),&user,buffer,capacity,&found);
    if(!status && found && found->pw_dir)result=JS_NewString(c,found->pw_dir);
    else result=JS_ThrowInternalError(c,"OS home directory lookup failed");
  }
  qaplet_native_free(r,buffer,capacity);return result;
}
JSValue qaplet_node_process_directory(JSContext *c,int home){
  qaplet_runtime *r=JS_GetContextOpaque(c);
  const char *value=lookup(r,home ? (IsWindows() ? "USERPROFILE" : "HOME") : IsWindows() ? "TEMP" : "TMPDIR");
  if(home)return value ? JS_NewString(c,value) : home_fallback(c,r);
  if(!value || !*value)value=lookup(r,"TMP");
  if(!IsWindows() && (!value || !*value))value=lookup(r,"TEMP");
  if(value && *value){size_t n=strlen(value);if(n>(IsWindows() ? 3u : 1u) && (value[n-1]=='/' || (IsWindows() && value[n-1]=='\\')))--n;return JS_NewStringLen(c,value,n);}
  if(!IsWindows())return JS_NewString(c,"/tmp");
  value=lookup(r,"SystemRoot");if(!value || !*value)value=lookup(r,"windir");
  char native[98305];
  if(!value || !*value){char16_t wide[32768];uint32_t n=GetWindowsDirectory(wide,32768);if(!n || n>=32768)return JS_ThrowInternalError(c,"OS temporary directory lookup failed");tprecode16to8(native,sizeof(native),wide);value=native;}
  size_t n=strlen(value);if(n>r->node.limits.path_bytes || r->node.limits.path_bytes-n<5)return qaplet_node_limit_error(c);
  if(!room(r,n+6))return qaplet_node_limit_error(c);char *path=qaplet_native_alloc(r,n+6);if(!path)return JS_EXCEPTION;
  memcpy(path,value,n);memcpy(path+n,"\\temp",6);JSValue result=JS_NewString(c,path);qaplet_native_free(r,path,n+6);return result;
}
