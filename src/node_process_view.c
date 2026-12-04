/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_process.h"
#include "node_resources.h"
#include <errno.h>
#include <ctype.h>
#include <limits.h>
#include <pwd.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include <sys/stat.h>
#include "libc/dce.h"
#include "libc/str/str.h"
#include "libc/nt/systeminfo.h"
#include "libc/nt/dll.h"
#include "libc/runtime/runtime.h"
/* Exact existing thunk declaration; pinned files.h duplicates a SID tag. */
extern uint32_t GetFullPathName(const char16_t *,uint32_t,char16_t *,char16_t **);
extern uint32_t GetFileAttributes(const char16_t *);
#include "libc/nt/runtime.h"
#include "libc/nt/shell32.h"
#include "libc/nt/enum/knownfolder.h"

#ifdef __x86_64__
typedef struct windows_version {uint32_t size,major,minor,build,platform;char16_t service_pack[128];} windows_version;
_Static_assert(sizeof(windows_version)==276,"Windows version ABI");
static pthread_once_t comparison_once=PTHREAD_ONCE_INIT;
static int32_t (__msabi *compare_ordinal)(const char16_t *,int32_t,const char16_t *,int32_t,bool32);
static bool32 (__msabi *volume_information)(const char16_t *,char16_t *,uint32_t,uint32_t *,uint32_t *,uint32_t *,char16_t *,uint32_t);
static int32_t (__msabi *get_version)(windows_version *);
static void comparison_init(void){
  /* Borrow the permanently loaded system module; no DLL reference is acquired. */
  intptr_t module=GetModuleHandleW(u"kernel32.dll");
  if(module){compare_ordinal=(void *)GetProcAddress(module,"CompareStringOrdinal");
    volume_information=(void *)GetProcAddress(module,"GetVolumeInformationW");}
  module=GetModuleHandleW(u"ntdll.dll");if(module)get_version=(void *)GetProcAddress(module,"RtlGetVersion");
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
static int key_compare(const char *first,const char *second){
  if(!IsWindows())return strcmp(first,second);
#ifdef __x86_64__
  /* Windows ordinal case folding uses the OS uppercase table, independent of
   * locale and without normalization or multi-character expansions.
   * https://learn.microsoft.com/windows/win32/api/stringapiset/nf-stringapiset-comparestringordinal */
  const unsigned char *a=(const unsigned char *)first,*b=(const unsigned char *)second;
  while(*a && *b){
    char16_t x[2],y[2];int nx=utf16_point(x,point(&a)),ny=utf16_point(y,point(&b));
    int compared=compare_ordinal(x,nx,y,ny,1);if(compared!=2)return compared==1 ? -1 : 1;
  }
  return *a ? 1 : *b ? -1 : 0;
#else
  return strcmp(first,second);
#endif
}
static int key_equal(const char *first,const char *second){return !key_compare(first,second);}

typedef struct environment_entry {
  struct environment_entry *next;
  size_t size,key_length,value_length;
  char text[]; /* key NUL value NUL; first spelling survives replacement; Windows uses OS ordinal key order. */
} environment_entry;
typedef struct process_view {
  environment_entry *env,*tail;
  size_t count,bytes;
  char *cwd,*drives[26],*executable;
} process_view;
static qaplet_code cwd_init(qaplet_runtime *);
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
    else {
      if(IsWindows()){
        environment_entry **position=&v->env;
        while(*position && key_compare((*position)->text,key)<0)position=&(*position)->next;
        entry->next=*position;*position=entry;if(!entry->next)v->tail=entry;
      }else{entry->next=NULL;if(v->tail)v->tail->next=entry;else v->env=entry;v->tail=entry;}
      ++v->count;
    }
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
  if(IsWindows()){pthread_once(&comparison_once,comparison_init);if(!compare_ordinal || !volume_information || !get_version)return QAPLET_UNSUPPORTED;}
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
  qaplet_code code=cwd_init(r);if(code)return code;
  const char *image=GetProgramExecutableName();if(!image)return QAPLET_MODULE_RESOLVE;
  code=qaplet_node_process_display_path(r,image,&v->executable);if(code)return code;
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
  if(v->cwd)qaplet_native_free(r,v->cwd,strlen(v->cwd)+1);
  if(v->executable)qaplet_native_free(r,v->executable,strlen(v->executable)+1);
  for(unsigned i=0;i<26;++i)if(v->drives[i])qaplet_native_free(r,v->drives[i],strlen(v->drives[i])+1);
  qaplet_native_free(r,v,sizeof(*v));r->node_process_state=NULL;
}
static int drive_letter(unsigned char c){return (c>='A' && c<='Z') || (c>='a' && c<='z');}
static unsigned char drive_upper(unsigned char c){return c>='a' && c<='z' ? c-'a'+'A' : c;}
qaplet_code qaplet_node_process_display_path(qaplet_runtime *r,const char *text,char **out){
  size_t n=strlen(text);int drive=IsWindows() && n>=2 && text[0]=='/' && drive_letter((unsigned char)text[1]) && (!text[2] || text[2]=='/');
  size_t size=n+1+(drive && n==2 ? 1 : 0);
  if(size-1>r->node.limits.path_bytes || !room(r,size))return QAPLET_RESOURCE_LIMIT;
  char *copy=qaplet_native_alloc(r,size);if(!copy)return QAPLET_MEMORY_LIMIT;
  if(drive){copy[0]=drive_upper((unsigned char)text[1]);copy[1]=':';if(n==2){copy[2]='\\';copy[3]=0;}else memcpy(copy+2,text+2,n-1);}
  else memcpy(copy,text,n+1);
  if(IsWindows())for(char *p=copy;*p;++p)if(*p=='/')*p='\\';
  *out=copy;return QAPLET_OK;
}
static int drive_index(const char *path){return drive_letter((unsigned char)path[0]) && path[1]==':' ? drive_upper((unsigned char)path[0])-'A' : -1;}
static void publish_cwd(qaplet_runtime *r,process_view *v){
  uint64_t drives=0;for(unsigned i=0;i<26;++i)drives+=v->drives[i]!=NULL;
  pthread_mutex_lock(&r->mutex);r->node_view_cwd_bytes=strlen(v->cwd);r->node_view_drive_paths=drives;pthread_mutex_unlock(&r->mutex);
}
static qaplet_code cwd_init(qaplet_runtime *r){
  process_view *v=r->node_process_state;qaplet_code code=qaplet_node_process_display_path(r,r->initial_cwd,&v->cwd);if(code)return code;
  if(IsWindows()){
    char16_t wide[32768];char path[98305];
    for(unsigned i=0;i<26;++i){
      char16_t request[]={(char16_t)('A'+i),':','.',0};uint32_t n=GetFullPathName(request,32768,wide,NULL);
      if(n && n<32768){tprecode16to8(path,sizeof(path),wide);code=qaplet_node_process_display_path(r,path,&v->drives[i]);if(code)return code;}
    }
    int current=drive_index(v->cwd);
    if(current>=0){
      char *copy=NULL;code=qaplet_node_process_display_path(r,v->cwd,&copy);if(code)return code;
      if(v->drives[current])qaplet_native_free(r,v->drives[current],strlen(v->drives[current])+1);v->drives[current]=copy;
    }
  }
  publish_cwd(r,v);return QAPLET_OK;
}
static JSValue cwd_error(JSContext *c,int error,const char *destination){
  qaplet_runtime *r=JS_GetContextOpaque(c);process_view *v=r->node_process_state;
  const char *name="UNKNOWN";int number=-error;
  switch(error){
    case ENOENT:name="ENOENT";if(IsWindows())number=-4058;break;
    case ENOTDIR:name="ENOTDIR";if(IsWindows())number=-4052;break;
    case EACCES:name="EACCES";if(IsWindows())number=-4092;break;
    case EPERM:name="EPERM";if(IsWindows())number=-4048;break;
    case EINVAL:name="EINVAL";if(IsWindows())number=-4071;break;
    case ENAMETOOLONG:
      name="ENAMETOOLONG";
      if(IsWindows())number=-4064;
      /* Node exposes libuv's native XNU errno for chdir. */
      else if(IsXnu())number=-63;
      break;
    case ELOOP:name="ELOOP";if(IsWindows())number=-4067;break;
    case EBUSY:name="EBUSY";if(IsWindows())number=-4082;break;
    case EIO:name="EIO";if(IsWindows())number=-4070;break;
  }
  if(error==ENOMEM){pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);return JS_ThrowOutOfMemory(c);}
  JSValue value=JS_NewError(c);if(JS_IsException(value))return value;
  const char *names[]={"message","code","syscall","path","dest"};const char *texts[]={"chdir failed",name,"chdir",v->cwd,destination};
  for(unsigned i=0;i<5;++i){JSValue text=JS_NewString(c,texts[i]);if(JS_IsException(text) || JS_DefinePropertyValueStr(c,value,names[i],text,JS_PROP_C_W_E)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}}
  if(JS_DefinePropertyValueStr(c,value,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}
  return JS_Throw(c,value);
}
/* The pinned POSIX realpath boundary changes Windows errors and rejects UNC. These read-only
 * Windows APIs operate on the already instance-anchored absolute path. They
 * acquire no handle and never alter Host cwd or hidden per-drive variables. */
static int windows_directory_error(uint32_t error){
  switch(error){
    case 2:case 3:case 15:case 53:case 67:case 123:return ENOENT;
    case 5:return EACCES;case 8:case 14:return ENOMEM;case 32:return EBUSY;
    case 87:return EINVAL;case 206:return ENAMETOOLONG;case 267:return ENOTDIR;
    default:return EIO;
  }
}
static qaplet_code windows_path_resolve(qaplet_runtime *r,const char *path,char *canonical,size_t capacity,int *error){
  *error=0;size_t bytes=2*32768*sizeof(char16_t);
  if(strlen(path)>=32768){*error=ENAMETOOLONG;return QAPLET_OK;}
  if(!room(r,bytes))return QAPLET_RESOURCE_LIMIT;
  char16_t *input=qaplet_native_alloc(r,bytes);if(!input)return QAPLET_MEMORY_LIMIT;char16_t *output=input+32768;
  tprecode8to16(input,32768,path);uint32_t n=GetFullPathName(input,32768,output,NULL);
  if(!n)*error=windows_directory_error(GetLastError());
  else if(n>=32768)*error=ENAMETOOLONG;
  else{
    if(n>=8 && output[0]==92 && output[1]==92 && output[2]=='?' && output[3]==92 && output[4]=='U' && output[5]=='N' && output[6]=='C' && output[7]==92){
      memmove(output+2,output+8,(n-8+1)*sizeof(char16_t));output[0]=output[1]=92;n-=6;
    }else if(n>=6 && output[0]==92 && output[1]==92 && output[2]=='?' && output[3]==92 && output[5]==':'){
      memmove(output,output+4,(n-4+1)*sizeof(char16_t));n-=4;
    }
    int unc=output[0]==92 && output[1]==92;size_t prefix=unc ? 8 : 4,skip=unc ? 2 : 0;
#ifdef __x86_64__
    /* Attributes alone can report PATH_NOT_FOUND for a component longer than
     * the actual filesystem permits. Read that volume's finite maximum; do
     * not replace the real limit with a guessed MAX_PATH or fixed255. */
    size_t root=2;
    if(unc){while(root<n && output[root]!=92)++root;if(root<n)++root;while(root<n && output[root]!=92)++root;}
    if(root>32766){*error=ENAMETOOLONG;qaplet_native_free(r,input,bytes);return QAPLET_OK;}
    memcpy(input,output,root*sizeof(char16_t));input[root]=92;input[root+1]=0;
    uint32_t maximum=0;
    int queried=volume_information(input,NULL,0,NULL,&maximum,NULL,NULL,0);
    if(queried && maximum){
      for(size_t at=root;at<n;){while(at<n && output[at]==92)++at;size_t begin=at;while(at<n && output[at]!=92)++at;if(at-begin>maximum){*error=ENAMETOOLONG;break;}}
    }else if(!queried){uint32_t failure=GetLastError();if(failure==8 || failure==14)*error=ENOMEM;}
    if(*error){qaplet_native_free(r,input,bytes);return QAPLET_OK;}
#endif
    size_t physical=n+prefix-skip;
    if(physical+3>32768)*error=ENAMETOOLONG;
    else{
      static const char16_t extended[]={92,92,'?',92,'U','N','C',92};
      memcpy(input,extended,prefix*sizeof(char16_t));memcpy(input+prefix,output+skip,(n-skip+1)*sizeof(char16_t));
      uint32_t attributes=GetFileAttributes(input);
      if(attributes!=UINT32_MAX && (attributes&16) && (attributes&1024)){
        /* A reparse point's own attributes do not prove its target directory
         * exists. Extended spelling preserves this traversal through the link. */
        input[physical]=92;input[physical+1]='.';input[physical+2]=0;attributes=GetFileAttributes(input);
      }
      if(attributes==UINT32_MAX)*error=windows_directory_error(GetLastError());
      else if(!(attributes&16))*error=ENOTDIR;
      else{
        if(output[1]==':' && output[0]>='a' && output[0]<='z')output[0]-='a'-'A';
        tprecode16to8(canonical,capacity,output);size_t length=strlen(canonical);
        /* Node cwd omits a trailing separator except at an ordinary drive root. */
        if(length>3 && canonical[length-1]==92)canonical[length-1]=0;
      }
    }
  }
  qaplet_native_free(r,input,bytes);return QAPLET_OK;
}
static size_t root_length(const char *cwd){
  if(drive_index(cwd)>=0)return 2;
  if(cwd[0]=='\\' && cwd[1]=='\\'){
    const char *server=strchr(cwd+2,'\\');const char *share=server ? strchr(server+1,'\\') : NULL;
    return share ? (size_t)(share-cwd) : strlen(cwd);
  }
  return 0;
}
int qaplet_node_process_join(const qaplet_process_context *view,const char *cwd,const char *input,char *out,size_t capacity){
  const char *base=cwd;
  size_t prefix=strlen(cwd);
  char root[4]={0};
  if(IsWindows()){
    int drive=drive_index(input);
    int slash=input[0]=='/' || input[0]=='\\';
    if((slash && (input[1]=='/' || input[1]=='\\')) || (drive>=0 && (input[2]=='/' || input[2]=='\\')))prefix=0;
    else if(drive>=0){
      if(drive!=drive_index(cwd)){
        root[0]='A'+drive;root[1]=':';root[2]='\\';
        base=view->drive_cwd[drive] ? view->drive_cwd[drive] : root;
        prefix=strlen(base);
      }
      input+=2;
    }else if(slash)prefix=root_length(cwd);
  }else if(input[0]=='/')prefix=0;
  size_t n=strlen(input);
  int separator=prefix && n && input[0]!='/' && base[prefix-1]!='/' &&
    (!IsWindows() || (input[0]!='\\' && base[prefix-1]!='\\'));
  if(prefix>=capacity || n>=capacity-prefix || (separator && n==capacity-prefix-1))return 0;
  memcpy(out,base,prefix);
  if(separator)out[prefix++]=IsWindows() ? '\\' : '/';
  memcpy(out+prefix,input,n+1);
  return 1;
}
JSValue qaplet_node_process_cwd(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int change){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);process_view *v=r->node_process_state;
  if(!change)return JS_NewString(c,v->cwd);
  if(!argc || !JS_IsString(argv[0]))return typed_error(c,"ERR_INVALID_ARG_TYPE","The directory argument must be a string");
  size_t input_length=0;const char *input=JS_ToCStringLen(c,&input_length,argv[0]);if(!input)return JS_EXCEPTION;
  if(input_length>r->node.limits.path_bytes){JS_FreeCString(c,input);return qaplet_node_limit_error(c);}
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN){JS_FreeCString(c,input);return JS_ThrowInternalError(c,"inactive process view");}
  if(!*input){JSValue error=cwd_error(c,ENOENT,input);JS_FreeCString(c,input);return error;}
  const char *base=v->cwd,*tail=input;size_t prefix=strlen(base);char root[4]={0};int absolute=input[0]=='/';
  if(IsWindows()){
    int drive=drive_index(input);int slash=input[0]=='/' || input[0]=='\\';
    absolute=(slash && (input[1]=='/' || input[1]=='\\')) || (drive>=0 && (input[2]=='/' || input[2]=='\\'));
    if(!absolute && drive>=0){root[0]='A'+drive;root[1]=':';root[2]='\\';base=v->drives[drive] ? v->drives[drive] : root;prefix=strlen(base);tail=input+2;}
    else if(!absolute && slash){prefix=root_length(v->cwd);tail=input;}
  }
  if(absolute){base="";prefix=0;}
  size_t n=strlen(tail);int separator=prefix && *tail && tail[0]!='/' && tail[0]!='\\' && base[prefix-1]!='/' && base[prefix-1]!='\\';
  if(prefix>SIZE_MAX-n-2){JS_FreeCString(c,input);return qaplet_node_limit_error(c);}
  size_t joined_size=prefix+n+separator+1,canonical_size=IsWindows() ? 98305 : PATH_MAX;
  if(joined_size-1>r->node.limits.path_bytes){JS_FreeCString(c,input);return qaplet_node_limit_error(c);}
  if(joined_size>SIZE_MAX-canonical_size || !room(r,joined_size+canonical_size)){JS_FreeCString(c,input);return qaplet_node_limit_error(c);}
  char *joined=qaplet_native_alloc(r,joined_size),*canonical=NULL;JSValue result=JS_UNDEFINED;
  if(!joined){JS_FreeCString(c,input);return JS_EXCEPTION;}
  if(prefix)memcpy(joined,base,prefix);size_t cursor=prefix;if(separator)joined[cursor++]=IsWindows() ? '\\' : '/';memcpy(joined+cursor,tail,n+1);
  canonical=qaplet_native_alloc(r,canonical_size);
  if(!canonical){result=JS_EXCEPTION;goto end;}
  if(IsWindows()){
    int error=0;qaplet_code resolved=windows_path_resolve(r,joined,canonical,canonical_size,&error);
    if(resolved){result=resolved==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : JS_EXCEPTION;goto end;}
    if(error){result=cwd_error(c,error,input);goto end;}
  }else{
    if(!realpath(joined,canonical)){result=cwd_error(c,errno,input);goto end;}
    struct stat status;if(stat(canonical,&status)){result=cwd_error(c,errno,input);goto end;}
    if(!S_ISDIR(status.st_mode)){result=cwd_error(c,ENOTDIR,input);goto end;}
  }
  char *next=NULL,*drive_path=NULL;qaplet_code code=qaplet_node_process_display_path(r,canonical,&next);
  int drive=next && IsWindows() ? drive_index(next) : -1;
  if(!code && drive>=0)code=qaplet_node_process_display_path(r,next,&drive_path);
  if(code){if(next)qaplet_native_free(r,next,strlen(next)+1);result=code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : JS_EXCEPTION;goto end;}
  char *old=v->cwd;v->cwd=next;qaplet_native_free(r,old,strlen(old)+1);
  if(drive>=0){old=v->drives[drive];v->drives[drive]=drive_path;if(old)qaplet_native_free(r,old,strlen(old)+1);}
  publish_cwd(r,v);
end:
  if(canonical)qaplet_native_free(r,canonical,canonical_size);qaplet_native_free(r,joined,joined_size);JS_FreeCString(c,input);return result;
}
qaplet_code qaplet_node_process_read(qaplet_runtime *r,qaplet_m3_string_kind kind,size_t index,qaplet_result *out){
  process_view *v=r->node_process_state;if(!v)return QAPLET_BAD_STATE;
  if(kind==QAPLET_M3_CURRENT_ENV){
    environment_entry *entry=v->env;for(size_t i=0;entry && i<index;++i)entry=entry->next;if(!entry)return QAPLET_INVALID_ARGUMENT;
    out->type=QAPLET_VALUE_STRING;out->length=entry->key_length+entry->value_length+1;out->code=QAPLET_OK;
    if(out->capacity<out->length)return QAPLET_BUFFER_TOO_SMALL;
    memcpy(out->buffer,entry->text,entry->key_length);((char *)out->buffer)[entry->key_length]='=';memcpy((char *)out->buffer+entry->key_length+1,entry->text+entry->key_length+1,entry->value_length);return QAPLET_OK;
  }
  const char *text=kind==QAPLET_M3_CURRENT_CWD && !index ? v->cwd : kind==QAPLET_M3_ACTUAL_EXECUTABLE && !index ? v->executable : kind==QAPLET_M3_CURRENT_DRIVE_CWD && index<26 ? v->drives[index] : NULL;
  if(!text)return QAPLET_INVALID_ARGUMENT;out->type=QAPLET_VALUE_STRING;out->length=strlen(text);out->code=QAPLET_OK;
  if(out->capacity<out->length)return QAPLET_BUFFER_TOO_SMALL;if(out->length)memcpy(out->buffer,text,out->length);return QAPLET_OK;
}
JSValue qaplet_node_process_executable_value(qaplet_runtime *r){process_view *v=r->node_process_state;return JS_NewString(r->context,v->executable);}
static JSValue home_fallback(JSContext *c,qaplet_runtime *r){
  /* Bound the OS-owned UTF-16 buffer before the Windows API allocates it. */
  size_t capacity=IsWindows() ? 98305 : r->node.limits.path_bytes+1;
  size_t external=IsWindows() ? 65536 : 0;
  if(capacity>SIZE_MAX-external || !room(r,capacity+external))return qaplet_node_limit_error(c);
  char *buffer=qaplet_native_alloc(r,capacity);if(!buffer)return JS_EXCEPTION;
  JSValue result=JS_UNDEFINED;
  if(IsWindows()){
    size_t reserved=external;
    pthread_mutex_lock(&r->mutex);r->snapshot.native_current_bytes+=reserved;if(r->snapshot.native_current_bytes>r->snapshot.native_peak_bytes)r->snapshot.native_peak_bytes=r->snapshot.native_current_bytes;pthread_mutex_unlock(&r->mutex);
    char16_t *wide=NULL;struct NtGuid profile=FOLDERID_Profile;int32_t status=SHGetKnownFolderPath(&profile,0,0,&wide);
    if(status>=0 && wide){tprecode16to8(buffer,capacity,wide);result=strlen(buffer)>r->node.limits.path_bytes ? qaplet_node_limit_error(c) : JS_NewString(c,buffer);}
    else if((uint32_t)status==0x8007000e){pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);result=JS_ThrowOutOfMemory(c);}
    else result=JS_ThrowInternalError(c,"OS home directory lookup failed");
    CoTaskMemFree(wide);pthread_mutex_lock(&r->mutex);r->snapshot.native_current_bytes-=reserved;pthread_mutex_unlock(&r->mutex);
  }else{
    struct passwd user,*found=NULL;int status=getpwuid_r(geteuid(),&user,buffer,capacity,&found);
    if(!status && found && found->pw_dir)result=JS_NewString(c,found->pw_dir);
    else result=JS_ThrowInternalError(c,"OS home directory lookup failed");
  }
  qaplet_native_free(r,buffer,capacity);return result;
}
static JSValue temporary_os_fallback(JSContext *c,qaplet_runtime *r){
  char native[98305];char16_t wide[32768];uint32_t n=GetWindowsDirectory(wide,32768);
  if(!n || n>=32768)return JS_ThrowInternalError(c,"OS temporary directory lookup failed");
  tprecode16to8(native,sizeof(native),wide);size_t length=strlen(native);
  if(length>r->node.limits.path_bytes || r->node.limits.path_bytes-length<5 || !room(r,length+6))return qaplet_node_limit_error(c);
  char *path=qaplet_native_alloc(r,length+6);if(!path)return JS_EXCEPTION;
  memcpy(path,native,length);memcpy(path+length,"\\temp",6);JSValue result=JS_NewString(c,path);qaplet_native_free(r,path,length+6);return result;
}
static JSValue empty_windows_home(JSContext *c,qaplet_runtime *r){
  /* Native branded Error creation uses the eager intrinsic prototype directly.
   * No mutable constructor, inherited setter or prototype traversal runs here. */
  JSValue error=JS_NewObjectProtoClass(c,r->node_os_error_proto,r->node_os_error_class),info=JS_NewObject(c);
  if(JS_IsException(error) || JS_IsException(info)){JS_FreeValue(c,error);JS_FreeValue(c,info);return JS_EXCEPTION;}
  const char *names[]={"name","message","code","syscall"};
  const char *values[]={"SystemError","A system error occurred: uv_os_homedir returned ENOENT","ERR_SYSTEM_ERROR","uv_os_homedir"};
  for(unsigned i=0;i<4;++i){JSValue text=JS_NewString(c,values[i]);if(JS_IsException(text) || JS_DefinePropertyValueStr(c,error,names[i],text,i==1 ? JS_PROP_CONFIGURABLE|JS_PROP_WRITABLE : JS_PROP_C_W_E)<0)goto failed;}
  const char *info_names[]={"code","message","syscall"},*info_values[]={"ENOENT","no such file or directory","uv_os_homedir"};
  for(unsigned i=0;i<3;++i){JSValue text=JS_NewString(c,info_values[i]);if(JS_IsException(text) || JS_DefinePropertyValueStr(c,info,info_names[i],text,JS_PROP_C_W_E)<0)goto failed;}
  if(JS_DefinePropertyValueStr(c,info,"errno",JS_NewInt32(c,-4058),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,error,"errno",JS_NewInt32(c,-4058),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,error,"info",JS_DupValue(c,info),JS_PROP_C_W_E)<0)goto failed;
  JS_FreeValue(c,info);return JS_Throw(c,error);
failed:JS_FreeValue(c,error);JS_FreeValue(c,info);return JS_EXCEPTION;
}
JSValue qaplet_node_process_directory(JSContext *c,int home){
  qaplet_runtime *r=JS_GetContextOpaque(c);
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return JS_ThrowInternalError(c,"inactive process view");
  if(home==2)return temporary_os_fallback(c,r);
  const char *value=lookup(r,home ? (IsWindows() ? "USERPROFILE" : "HOME") : IsWindows() ? "TEMP" : "TMPDIR");
  if(home && IsWindows() && value && !*value)return empty_windows_home(c,r);
  if(home)return value ? (strlen(value)>r->node.limits.path_bytes ? qaplet_node_limit_error(c) : JS_NewString(c,value)) : home_fallback(c,r);
  if(!value || !*value)value=lookup(r,"TMP");
  if(!IsWindows() && (!value || !*value))value=lookup(r,"TEMP");
  if(value && *value){size_t n=strlen(value);if(n>(IsWindows() ? 3u : 1u) && (value[n-1]=='/' || (IsWindows() && value[n-1]=='\\')))--n;return n>r->node.limits.path_bytes ? qaplet_node_limit_error(c) : JS_NewStringLen(c,value,n);}
  if(!IsWindows())return JS_NewString(c,"/tmp");
  value=lookup(r,"SystemRoot");if(!value || !*value)value=lookup(r,"windir");
  char native[98305];
  if(!value || !*value){char16_t wide[32768];uint32_t n=GetWindowsDirectory(wide,32768);if(!n || n>=32768)return JS_ThrowInternalError(c,"OS temporary directory lookup failed");tprecode16to8(native,sizeof(native),wide);value=native;}
  size_t n=strlen(value);if(n>r->node.limits.path_bytes || r->node.limits.path_bytes-n<5)return qaplet_node_limit_error(c);
  if(!room(r,n+6))return qaplet_node_limit_error(c);char *path=qaplet_native_alloc(r,n+6);if(!path)return JS_EXCEPTION;
  memcpy(path,value,n);memcpy(path+n,"\\temp",6);JSValue result=JS_NewString(c,path);qaplet_native_free(r,path,n+6);return result;
}

qaplet_code qaplet_node_process_capture(qaplet_runtime *r,qaplet_process_context **out){
  if(!r || !out)return QAPLET_INVALID_ARGUMENT;*out=NULL;
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return QAPLET_BAD_STATE;
  process_view *v=r->node_process_state;if(!v)return QAPLET_BAD_STATE;
  size_t bytes=sizeof(qaplet_process_context)+v->count*sizeof(qaplet_string),strings=strlen(v->cwd)+1;
  for(unsigned i=0;i<26;++i)if(v->drives[i])strings+=strlen(v->drives[i])+1;
  if(v->bytes>SIZE_MAX-strings || bytes>SIZE_MAX-strings-v->bytes)return QAPLET_RESOURCE_LIMIT;
  bytes+=strings+v->bytes;if(!room(r,bytes))return QAPLET_RESOURCE_LIMIT;
  qaplet_process_context *copy=qaplet_native_alloc(r,bytes);if(!copy)return QAPLET_MEMORY_LIMIT;
  memset(copy,0,sizeof(*copy));copy->allocation_bytes=bytes;copy->env_count=v->count;
  copy->env=(qaplet_string *)(copy+1);char *at=(char *)(copy->env+v->count);size_t length=strlen(v->cwd)+1;
  copy->cwd=at;memcpy(at,v->cwd,length);at+=length;
  for(unsigned i=0;i<26;++i)if(v->drives[i]){length=strlen(v->drives[i])+1;copy->drive_cwd[i]=at;memcpy(at,v->drives[i],length);at+=length;}
  size_t i=0;for(environment_entry *e=v->env;e;e=e->next,++i){
    length=e->key_length+e->value_length+1;copy->env[i]=(qaplet_string){at,length};
    memcpy(at,e->text,e->key_length);at[e->key_length]='=';memcpy(at+e->key_length+1,e->text+e->key_length+1,e->value_length+1);at+=length+1;
  }
  *out=copy;return QAPLET_OK;
}
void qaplet_node_process_capture_release(qaplet_runtime *r,qaplet_process_context *copy){if(copy)qaplet_native_free(r,copy,copy->allocation_bytes);}
JSValue qaplet_node_process_public_environment(qaplet_runtime *r){return JS_GetPropertyStr(r->context,r->node_process_value,"env");}
JSValue qaplet_node_process_path_value(qaplet_runtime *r,int drive){
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return JS_ThrowInternalError(r->context,"inactive process view");
  process_view *view=r->node_process_state;
  const char *value=drive==-1 ? view->cwd : drive>=0 && drive<26 ? view->drives[drive] : NULL;
  return value ? JS_NewString(r->context,value) : JS_UNDEFINED;
}

static JSValue version_error(qaplet_runtime *r,int32_t status){
  JSContext *c=r->context;JSValue error=JS_NewObjectProtoClass(c,r->node_os_error_proto,r->node_os_error_class),info=JS_NewObject(c);
  if(JS_IsException(error) || JS_IsException(info)){JS_FreeValue(c,error);JS_FreeValue(c,info);return JS_EXCEPTION;}
  const char *names[]={"name","message","code"},*values[]={"SystemError","OS identity unavailable","ERR_SYSTEM_ERROR"};
  for(unsigned i=0;i<3;++i){JSValue text=JS_NewString(c,values[i]);if(JS_IsException(text) || JS_DefinePropertyValueStr(c,error,names[i],text,JS_PROP_C_W_E)<0)goto failed;}
  const char *info_names[]={"nativeErrorDomain","syscall"},*info_values[]={"ntstatus","RtlGetVersion"};
  for(unsigned i=0;i<2;++i){JSValue text=JS_NewString(c,info_values[i]);if(JS_IsException(text) || JS_DefinePropertyValueStr(c,info,info_names[i],text,JS_PROP_C_W_E)<0)goto failed;}
  if(JS_DefinePropertyValueStr(c,info,"nativeError",JS_NewInt32(c,status),JS_PROP_C_W_E)<0 ||
     JS_DefinePropertyValueStr(c,error,"info",JS_DupValue(c,info),JS_PROP_C_W_E)<0)goto failed;
  JS_FreeValue(c,info);return JS_Throw(c,error);
failed:JS_FreeValue(c,error);JS_FreeValue(c,info);return JS_EXCEPTION;
}
JSValue qaplet_node_process_os_release(qaplet_runtime *r){
#ifdef __x86_64__
  if(!get_version || qaplet_get_lifecycle(r)!=QAPLET_OPEN)return JS_ThrowInternalError(r->context,"OS identity unavailable");
  windows_version version={.size=sizeof(version)};int32_t status=get_version(&version);
  pthread_mutex_lock(&r->mutex);r->node_os_release_queried=1;r->node_os_release_status=status;pthread_mutex_unlock(&r->mutex);
  /* This API writes caller-owned stack storage. Even STATUS_NO_MEMORY is an
   * ordinary provider error, not an observed engine/SDK allocator refusal. */
  if(status<0)return version_error(r,status);
  char text[64];snprintf(text,sizeof(text),"%u.%u.%u",version.major,version.minor,version.build);return JS_NewString(r->context,text);
#else
  return JS_ThrowInternalError(r->context,"OS identity unavailable");
#endif
}
