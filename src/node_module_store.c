/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_module_store.h"
#include "node_process.h"
#include "node_os_error.h"
#include "node_resources.h"
#include "node_warnings.h"
#include "libc/dce.h"
#include "libc/str/str.h"
#include "libc/nt/dll.h"
#include "libc/nt/runtime.h"
#include "libc/nt/process.h"
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
/* Existing pinned scalar thunks avoid files.h's duplicate SID declaration. */
extern int64_t CreateFile(const char16_t *,uint32_t,uint32_t,void *,uint32_t,uint32_t,int64_t);

static void source_error_reset(void) {
  errno=0;
#ifdef __x86_64__
  if(IsWindows())SetLastError(0);
#endif
}
static qaplet_node_os_error source_error_snapshot(void) {
  qaplet_node_os_error error={errno ? errno : EIO,0};
#ifdef __x86_64__
  if(IsWindows())error.windows_error=GetLastError();
#endif
  return error;
}
static int qaplet_node_source_open(const char *path,qaplet_node_os_error *error) {
  source_error_reset();
  int fd=open(path,O_RDONLY|O_CLOEXEC|O_NONBLOCK);
  *error=fd<0 ? source_error_snapshot() : (qaplet_node_os_error){0};
  return fd;
}
static qaplet_source_error qaplet_source_stat(int fd,struct stat *status,int package) {
  source_error_reset();
  if(fstat(fd,status))return (qaplet_source_error){"fstat",source_error_snapshot()};
  if(package && !S_ISREG(status->st_mode))return (qaplet_source_error){"read",{EISDIR,0}};
  if(!S_ISREG(status->st_mode) || status->st_size<0)
    return (qaplet_source_error){"read",{S_ISDIR(status->st_mode) ? EISDIR : EIO,0}};
  return (qaplet_source_error){0};
}
static qaplet_source_error qaplet_source_read(qaplet_runtime *r,int fd,char *source,size_t length) {
  source_error_reset();
  FILE *file=fdopen(fd,"rb");
  if(!file) {
    qaplet_source_error error={"fdopen",source_error_snapshot()};
    qaplet_source_close(r,fd,NULL);
    return error;
  }
  source_error_reset();
  size_t actual=fread(source,1,length,file);
  qaplet_node_os_error read_error=source_error_snapshot();
  qaplet_source_error error={0};
  if(ferror(file))error=(qaplet_source_error){"read",read_error};
  else if(actual!=length)error=(qaplet_source_error){"read",{EIO,0}};
  else {
    source_error_reset();
    int extra=fgetc(file);
    read_error=source_error_snapshot();
    if(ferror(file))error=(qaplet_source_error){"read",read_error};
    else if(extra!=EOF)error=(qaplet_source_error){"read",{EIO,0}};
  }
  int close_error=qaplet_source_close(r,fd,file);
  if(error.operation)return error;
  if(close_error)return (qaplet_source_error){"close",{close_error,0}};
  source[length]=0;
  return error;
}
void qaplet_module_discard(qaplet_runtime *r,qaplet_module_input input) {
  if(input.fd>=0)qaplet_source_close(r,input.fd,NULL);
}

static qaplet_code open_input(int package,qaplet_runtime *r,const char *path,qaplet_module_input *input,
                               qaplet_source_error *error) {
  *input=(qaplet_module_input){.fd=-1};
  *error=(qaplet_source_error){0};
  struct stat st;
  if(r->module_provider) {
    if(qaplet_module_stat(r,path,&st))*error=(qaplet_source_error){"open",{ENOENT,0}};
    else if(!S_ISREG(st.st_mode))*error=(qaplet_source_error){"read",{EISDIR,0}};
  } else {
    qaplet_code code=qaplet_source_reserve(r);
    if(code)return code;
    qaplet_node_os_error cause;
    input->fd=qaplet_node_source_open(path,&cause);
    qaplet_source_open_complete(r,input->fd>=0);
    if(input->fd<0)*error=(qaplet_source_error){"open",cause};
    else *error=qaplet_source_stat(input->fd,&st,package);
  }
  if(error->operation) {
    qaplet_module_discard(r,*input);
    input->fd=-1;
  } else input->length=st.st_size;
  return QAPLET_OK;
}

qaplet_code qaplet_module_open(qaplet_runtime *r,const char *path,qaplet_module_input *input,
                               qaplet_source_error *error) {
  return open_input(0,r,path,input,error);
}

qaplet_source_error qaplet_module_read(qaplet_runtime *r,const char *path,qaplet_module_input input,char *source) {
  const qaplet_module_provider *p=r->module_provider;
  if(!p)return qaplet_source_read(r,input.fd,source,input.length);
  int error=p->read(p->data,path,source,input.length);
  if(error)return (qaplet_source_error){"read",{error,0}};
  source[input.length]=0;
  return (qaplet_source_error){0};
}

JSValue qaplet_node_module_os_error(qaplet_runtime *r,const char *path,const char *syscall,qaplet_node_os_error error) {
  const char *name;int number,normalized=error.error;
  /* Node 24.21.0 deps/uv/src/win/error.c. Source operations capture the
   * failed call's Win32 value before any later read or cleanup. */
  if(IsWindows())switch(error.windows_error) {
    case 5:case 1314:normalized=EPERM;break;
    case 32:case 33:case 231:normalized=EBUSY;break;
    case 2:case 3:case 15:case 123:case 161:case 267:normalized=ENOENT;break;
    case 8:case 14:normalized=ENOMEM;break;
    case 80:case 183:normalized=EEXIST;break;
    default:break;
  }
  qaplet_node_os_identity(normalized,0,&name,&number);
  JSContext *c=r->context;JSValue value=JS_NewError(c);
  JS_DefinePropertyValueStr(c,value,"message",JS_NewString(c,"Module file operation failed"),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,value,"code",JS_NewString(c,name),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,value,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,value,"syscall",JS_NewString(c,syscall),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,value,"path",qaplet_node_filename(r,path),JS_PROP_C_W_E);
  qaplet_record_node_file_error(r,error.error,error.windows_error,0);
  JS_FreeValue(c,r->module_exception);r->module_exception=JS_DupValue(c,value);r->module_exception_code=QAPLET_MODULE_LOAD;
  return JS_Throw(c,value);
}

static JSValue url_path_limit(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;(void)argc;(void)argv;
  return qaplet_node_limit_error(c);
}
qaplet_code qaplet_node_module_store_init(qaplet_runtime *r) {
  static const char factory_source[]=
    "(function(url,limit){const U=url.URL,f=url.fileURLToPath,p=url.pathToFileURL,"
    "a=Reflect.apply,d=Object.getOwnPropertyDescriptors(U.prototype),code=String.prototype.charCodeAt,"
    "slice=String.prototype.slice,lastSlash=String.prototype.lastIndexOf,"
    "create=Object.create,define=Object.defineProperty,keys=['href','protocol','hostname','pathname'];"
    "function annotate(error,href,base){if(error!==null&&(typeof error==='object'||typeof error==='function')){"
    "define(error,'input',{__proto__:null,value:href,writable:true,configurable:true,enumerable:true});"
    "define(error,'module',{__proto__:null,value:base,writable:true,configurable:true,enumerable:true});}throw error;}"
    "return function(input,base,mode){"
    "if(mode==='pathLimit')try{limit();}catch(error){annotate(error,a(slice,base,[0,a(lastSlash,base,['/'])+1])+input,base);}"
    "const checkObject=mode==='checkObject',fromPath=mode==='fromPath'||mode==='lookupPath',"
    "u=checkObject?input:fromPath?p(input):new U(input,base),"
    "href=a(d.href.get,u,[]),o=create(null);"
    "for(let i=0;i<4;i++){const k=keys[i];define(o,k,{__proto__:null,value:a(d[k].get,u,[])});}"
    "let invalid=false;for(let i=0;i<o.pathname.length;i++)if(o.pathname[i]==='%'){const x=a(code,o.pathname,[i+1])|32,y=a(code,o.pathname,[i+2])|32;if(x===50&&y===102||x===53&&y===99)invalid=true;}"
    "const suffix=a(d.search.get,u,[])+a(d.hash.get,u,[]);let path;"
    "if(o.protocol==='file:'&&!checkObject&&(!invalid||mode==='requireBase'||mode==='lookupPath'))try{path=f(o);}catch(error){annotate(error,href,base);}"
    "return {__proto__:null,href,protocol:o.protocol,invalid,path,suffix};};})";
  JSContext *c=r->context;JSValue factory=JS_Eval(c,factory_source,sizeof(factory_source)-1,"qaplet:module-url",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  JSValue args[]={r->node_url_value,JS_NewCFunction(c,url_path_limit,"",0)};
  r->node_module_url_service=JS_IsException(args[1])?JS_EXCEPTION:JS_Call(c,factory,JS_UNDEFINED,2,args);
  JS_FreeValue(c,args[1]);JS_FreeValue(c,factory);
  return JS_IsException(r->node_module_url_service) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
static JSValue call_url_service(qaplet_runtime *r,JSValue input,JSValue base,qaplet_module_url_mode mode) {
  static const char *const modes[]={
    [QAPLET_URL_RESOLVE]="resolve", [QAPLET_URL_FROM_PATH]="fromPath", [QAPLET_URL_CHECK_OBJECT]="checkObject",
    [QAPLET_URL_REQUIRE_BASE]="requireBase", [QAPLET_URL_LOOKUP_PATH]="lookupPath", [QAPLET_URL_PATH_LIMIT]="pathLimit"
  };
  JSContext *c=r->context;JSValue args[]={input,base,JS_NewString(c,modes[mode])};
  unsigned previous=r->node_module_url_active;r->node_module_url_active=1;
  JSValue result=JS_IsException(args[0])||JS_IsException(args[1])||JS_IsException(args[2])
    ? JS_EXCEPTION : JS_Call(c,r->node_module_url_service,JS_UNDEFINED,3,args);
  r->node_module_url_active=previous;
  for(unsigned i=0;i<3;++i)JS_FreeValue(c,args[i]);JS_RunGC(r->engine);return result;
}
JSValue qaplet_node_module_url(qaplet_runtime *r,const char *input,const char *base,qaplet_module_url_mode mode) {
  const qaplet_module_provider *p=r->module_provider;
  if(p)return p->url(p->data,r->context,input,base,mode);
  /* Retire the private URL parser's engine scratch around this closed
   * service; fixed jobs and package snapshots remain roots. */
  JS_RunGC(r->engine);
  JSContext *c=r->context;JSValue value=JS_NewString(c,input);
  JSValue parent=base?JS_NewString(c,base):JS_UNDEFINED;
  return call_url_service(r,value,parent,mode);
}

int qaplet_node_url_can_parse(qaplet_runtime *r,const char *text) {
  JS_RunGC(r->engine);JSContext *c=r->context;JSValue input=JS_NewString(c,text);
  unsigned previous=r->node_module_url_active;r->node_module_url_active=1;
  JSValue value=JS_IsException(input)?JS_EXCEPTION:JS_Call(c,r->node_url_can_parse_service,JS_UNDEFINED,1,&input);
  r->node_module_url_active=previous;JS_FreeValue(c,input);JS_RunGC(r->engine);
  if(JS_IsException(value))return -1;int result=JS_ToBool(c,value);JS_FreeValue(c,value);return result;
}

static JSValue module_url_object(qaplet_runtime *r,JSValueConst input) {
  JS_RunGC(r->engine);
  return call_url_service(r,JS_DupValue(r->context,input),JS_UNDEFINED,QAPLET_URL_CHECK_OBJECT);
}

static int check(qaplet_runtime *r) {
  if(!qaplet_execution_check(r))return 0;
  JS_ThrowInternalError(r->context,"Module operation terminated");return -1;
}
static int reject(qaplet_runtime *r,qaplet_code code,const char *error_code,int type) {
  JSContext *c=r->context;
  if(type)JS_ThrowTypeError(c,"Invalid module request");
  else if(code==QAPLET_RESOURCE_LIMIT)JS_ThrowRangeError(c,"Module resource limit");
  else {
    JSValue error=JS_NewError(c);
    if(!JS_IsException(error))JS_DefinePropertyValueStr(c,error,"message",JS_NewString(c,"Package configuration unavailable"),JS_PROP_C_W_E);
    JS_Throw(c,error);
  }
  JSValue error=JS_GetException(c);
  if(error_code)JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,error_code),JS_PROP_C_W_E);
  JS_FreeValue(c,r->module_exception);r->module_exception=JS_DupValue(c,error);r->module_exception_code=code;
  JS_Throw(c,error);return -1;
}
static int room(qaplet_runtime *r,size_t bytes) {
  pthread_mutex_lock(&r->mutex);
  int ok=bytes<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  pthread_mutex_unlock(&r->mutex);
  return ok ? 1 : (reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0),0);
}
void qaplet_node_native_path(char *path) {
  if(!IsWindows())return;
  for(char *p=path;*p;++p)if(*p=='\\')*p='/';
  if(isalpha((unsigned char)path[0])&&path[1]==':'){char drive=path[0];path[0]='/';path[1]=toupper((unsigned char)drive);}
}
char *qaplet_node_normalize_native_lookup(qaplet_runtime *r,const char *path) {
  if(check(r))return NULL;
  JSContext *c=r->context;
  JSValue normalized=qaplet_node_module_url(r,path,NULL,QAPLET_URL_LOOKUP_PATH);
  JSValue value=JS_IsException(normalized)?JS_EXCEPTION:JS_GetPropertyStr(c,normalized,"path");JS_FreeValue(c,normalized);
  size_t length=0;const char *text=JS_IsException(value)?NULL:JS_ToCStringLen(c,&length,value);JS_FreeValue(c,value);char *out=NULL;
  if(text){
    if(length>r->node.limits.path_bytes)reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);
    else if(room(r,length+1)){out=qaplet_native_alloc(r,length+1);if(out){memcpy(out,text,length+1);qaplet_node_native_path(out);}else JS_ThrowOutOfMemory(c);}
    JS_FreeCString(c,text);
  }
  return out;
}
char *qaplet_node_normalize_lookup(qaplet_runtime *r,const char *path) {
  if(check(r))return NULL;
  JSContext *c=r->context;JSValue display=qaplet_node_filename(r,path);
  const char *native=JS_IsException(display)?NULL:JS_ToCString(c,display);JS_FreeValue(c,display);
  char *out=native?qaplet_node_normalize_native_lookup(r,native):NULL;
  if(native)JS_FreeCString(c,native);
  return out;
}
/* createRequire owns a synthetic parent, not an execution job. Keep its
 * observable filename spelling while separately normalizing the private lookup
 * base. URL branding/conversion and all Native admission stay in this owner. */
char *qaplet_node_create_require_base(qaplet_runtime *r,JSValueConst input,JSValue *display) {
  JSContext *c=r->context;*display=JS_UNDEFINED;JSValue text=JS_UNDEFINED,name=JS_UNDEFINED,normalized=JS_UNDEFINED;
  char *result=NULL;const char *value=NULL;size_t length=0;int object=JS_IsObject(input),absolute=0,trailing=0;
  if(check(r))return NULL;
  if(JS_IsString(input))text=JS_DupValue(c,input);
  else if(object){JSValue branded=module_url_object(r,input);if(JS_IsException(branded))goto invalid;JS_FreeValue(c,branded);text=JS_ToString(c,input);}
  else goto invalid;
  if(JS_IsException(text))goto invalid;
  value=JS_ToCStringLen(c,&length,text);if(!value)goto done;
  absolute=qaplet_node_cjs_request(value)==QAPLET_CJS_ABSOLUTE;
  if(!object&&absolute){
    if(length>r->node.limits.path_bytes){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);goto done;}
    if(memchr(value,0,length)||!qaplet_utf8_valid(value,length))goto invalid;
    name=JS_DupValue(c,text);
  }else {
    normalized=qaplet_node_module_url(r,value,NULL,QAPLET_URL_REQUIRE_BASE);if(JS_IsException(normalized))goto invalid;
    JSValue protocol=JS_GetPropertyStr(c,normalized,"protocol");const char *scheme=JS_IsException(protocol)?NULL:JS_ToCString(c,protocol);JS_FreeValue(c,protocol);
    int file=scheme&&!strcmp(scheme,"file:");if(scheme)JS_FreeCString(c,scheme);if(!file)goto invalid;
    name=JS_GetPropertyStr(c,normalized,"path");if(!JS_IsString(name))goto invalid;
  }
  JS_FreeCString(c,value);value=NULL;JS_FreeValue(c,normalized);normalized=JS_UNDEFINED;
  value=JS_ToCStringLen(c,&length,name);if(!value)goto done;
  if(memchr(value,0,length)||!qaplet_utf8_valid(value,length))goto invalid;
  trailing=length&&(value[length-1]=='/'||(IsWindows()&&value[length-1]=='\\'));
  if(length>r->node.limits.path_bytes||((size_t)trailing*7)>r->node.limits.path_bytes-length){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);goto done;}
  if(trailing){char *proxy=js_malloc(c,length+8);if(!proxy)goto done;memcpy(proxy,value,length);memcpy(proxy+length,"noop.js",8);normalized=qaplet_node_module_url(r,proxy,NULL,QAPLET_URL_LOOKUP_PATH);js_free(c,proxy);}
  else normalized=qaplet_node_module_url(r,value,NULL,QAPLET_URL_LOOKUP_PATH);
  JS_FreeCString(c,value);value=NULL;if(JS_IsException(normalized))goto invalid;
  JSValue path=JS_GetPropertyStr(c,normalized,"path");if(!JS_IsString(path)){JS_FreeValue(c,path);goto invalid;}
  value=JS_ToCStringLen(c,&length,path);if(!value){JS_FreeValue(c,path);goto done;}
  if(length>r->node.limits.path_bytes){JS_FreeValue(c,path);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);goto done;}
  if(!room(r,length+1)){JS_FreeValue(c,path);goto done;}
  result=qaplet_native_alloc(r,length+1);if(!result){JS_FreeValue(c,path);JS_ThrowOutOfMemory(c);goto done;}
  memcpy(result,value,length+1);
  qaplet_node_native_path(result);
  *display=JS_DupValue(c,trailing?path:name);JS_FreeValue(c,path);goto done;
 invalid:
  if(!qaplet_execution_check(r)){
    if(JS_HasException(c)){JSValue error=JS_GetException(c);
      /* Only an error retained by its actual owner carries this quota kind.
       * URL validation errors are wrapped like Node; owned quota errors keep
       * their recoverable identity without reading application properties. */
      if(qaplet_module_exception_code(r,error)==QAPLET_RESOURCE_LIMIT){JS_Throw(c,error);goto done;}
      JS_FreeValue(c,error);
    }
    reject(r,QAPLET_INVALID_ARGUMENT,"ERR_INVALID_ARG_VALUE",1);
  }
 done:if(value)JS_FreeCString(c,value);JS_FreeValue(c,normalized);JS_FreeValue(c,name);JS_FreeValue(c,text);return result;
}
#ifdef __x86_64__
static pthread_once_t final_path_once=PTHREAD_ONCE_INIT;
static uint32_t (__msabi *final_path)(int64_t,char16_t *,uint32_t,uint32_t);
static void final_path_init(void) {
  intptr_t module=GetModuleHandleW(u"kernel32.dll");
  if(module)final_path=(void *)GetProcAddress(module,"GetFinalPathNameByHandleW");
}
static int windows_path_error(uint32_t error) {
  switch(error){case 2:case 3:case 15:case 53:case 67:case 123:return ENOENT;
    case 5:return EACCES;case 8:case 14:return ENOMEM;case 32:return EBUSY;
    case 87:return EINVAL;case 206:return ENAMETOOLONG;case 1921:return ELOOP;default:return EIO;}
}
#endif
qaplet_code qaplet_node_realpath(qaplet_runtime *r,const char *path,char **out,int *os_error) {
  *out=NULL;*os_error=0;
  if(!qaplet_utf8_valid(path,strlen(path))){reject(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);return QAPLET_INVALID_UTF8;}
  if(strlen(path)>r->node.limits.path_bytes){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return QAPLET_RESOURCE_LIMIT;}
  if(r->module_provider) {
    struct stat st;
    if(qaplet_module_stat(r,path,&st)){*os_error=ENOENT;return QAPLET_OK;}
    size_t size=strlen(path)+1;
    if(!room(r,size))return QAPLET_RESOURCE_LIMIT;
    *out=qaplet_native_alloc(r,size);
    if(!*out){JS_ThrowOutOfMemory(r->context);return QAPLET_MEMORY_LIMIT;}
    memcpy(*out,path,size);
    return QAPLET_OK;
  }
  /* The locked libc builds paths internally up to PATH_MAX and only allocates
   * its result for a NULL output. Own that buffer explicitly: an OS ENOMEM is
   * then an ordinary filesystem failure, never proof of allocator rejection. */
  pthread_mutex_lock(&r->mutex);
  int enough=PATH_MAX<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  pthread_mutex_unlock(&r->mutex);
  /* Match CJS native_room: unreachable records may be retired after the caller
   * removes module.children roots. GC runs only on the owner, without mutex. */
  if(!enough){JS_RunGC(r->engine);qaplet_code code=qaplet_execution_check(r);if(code){check(r);return code;}}
  if(!room(r,PATH_MAX))return QAPLET_RESOURCE_LIMIT;
  char *buffer=qaplet_native_alloc(r,PATH_MAX);
  if(!buffer){JS_ThrowOutOfMemory(r->context);return QAPLET_MEMORY_LIMIT;}
  *out=realpath(path,buffer);*os_error=*out ? 0 : errno;
  if(*out){size_t bytes=strlen(*out)+1;char *temporary=*out;*out=NULL;
    if(!room(r,bytes)){qaplet_native_free(r,temporary,PATH_MAX);return QAPLET_RESOURCE_LIMIT;}
    *out=qaplet_native_alloc(r,bytes);if(*out)memcpy(*out,temporary,bytes);qaplet_native_free(r,temporary,PATH_MAX);
    if(!*out){JS_ThrowOutOfMemory(r->context);return QAPLET_MEMORY_LIMIT;}return QAPLET_OK;}
  qaplet_native_free(r,buffer,PATH_MAX);
  if(*os_error==ENOMEM){qaplet_node_module_os_error(r,path,"realpath",(qaplet_node_os_error){*os_error,0});return QAPLET_MODULE_LOAD;}
#ifdef __x86_64__
  int unc=(path[0]=='/'&&path[1]=='/')||(path[0]=='\\'&&path[1]=='\\');
  if(IsWindows() && (*os_error==ENOLINK || unc)) {
    /* The selected libc refuses directory junctions and UNC here. Query the
     * actual target through a separately accounted metadata-only handle.
     * https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew */
    pthread_once(&final_path_once,final_path_init);
    if(!final_path)return QAPLET_OK;
    size_t units=r->node.limits.path_bytes<32760 ? (size_t)r->node.limits.path_bytes+8 : 32768;
    size_t bytes=units*(2*sizeof(char16_t)+3)+1;
    if(!room(r,bytes))return QAPLET_RESOURCE_LIMIT;
    char16_t *input=qaplet_native_alloc(r,bytes);if(!input){JS_ThrowOutOfMemory(r->context);return QAPLET_MEMORY_LIMIT;}
    char16_t *canonical=input+units;char *text=(char *)(canonical+units);
    char *display=NULL;qaplet_code code=qaplet_node_process_display_path(r,path,&display);
    if(code){qaplet_native_free(r,input,bytes);reject(r,code,code==QAPLET_RESOURCE_LIMIT?"ERR_QAPLET_LIMIT":NULL,0);return code;}
    size_t input_units=unc?8:4;const unsigned char *scan=(const unsigned char *)display+(unc?2:0);
    while(*scan){unsigned char lead=*scan;input_units+=lead>=0xf0?2:1;scan+=lead<0x80?1:lead<0xe0?2:lead<0xf0?3:4;}
    if(input_units>=units){qaplet_native_free(r,display,strlen(display)+1);qaplet_native_free(r,input,bytes);*os_error=ENAMETOOLONG;return QAPLET_OK;}
    /* Extended spelling keeps the normal user's actual long-path traversal. */
    input[0]=input[1]=92;input[2]='?';input[3]=92;
    if(unc){input[4]='U';input[5]='N';input[6]='C';input[7]=92;tprecode8to16(input+8,units-8,display+2);}
    else tprecode8to16(input+4,units-4,display);
    qaplet_native_free(r,display,strlen(display)+1);
    qaplet_code admission=qaplet_source_reserve(r);
    if(admission){qaplet_native_free(r,input,bytes);reject(r,admission,admission==QAPLET_RESOURCE_LIMIT?"ERR_QAPLET_LIMIT":NULL,0);return admission;}
    int64_t handle=CreateFile(input,0,7,NULL,3,0x02000000,0);
    uint32_t open_error=handle==-1?GetLastError():0;
    qaplet_source_open_complete(r,handle!=-1);
    if(handle==-1){*os_error=windows_path_error(open_error);qaplet_native_free(r,input,bytes);return QAPLET_OK;}
    uint32_t count=final_path(handle,canonical,(uint32_t)units,0),error=count ? 0 : GetLastError();
    int closed=CloseHandle(handle);uint32_t close_error=closed ? 0 : GetLastError();
    pthread_mutex_lock(&r->mutex);--r->native_handles;
    if(close_error){++r->native_uncertain_handles;if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=close_error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_WIN32;}}
    pthread_mutex_unlock(&r->mutex);
    if(close_error){qaplet_native_free(r,input,bytes);reject(r,QAPLET_IO_ERROR,"EIO",0);return QAPLET_IO_ERROR;}
    if(error){*os_error=windows_path_error(error);qaplet_native_free(r,input,bytes);return QAPLET_OK;}
    if(count>=units){qaplet_native_free(r,input,bytes);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return QAPLET_RESOURCE_LIMIT;}
    for(uint32_t i=0;i<count;++i)if(canonical[i]>=0xd800&&canonical[i]<=0xdfff) {
      if(canonical[i]>0xdbff || i+1==count || canonical[i+1]<0xdc00 || canonical[i+1]>0xdfff){qaplet_native_free(r,input,bytes);reject(r,QAPLET_INVALID_UTF8,"ERR_INVALID_ARG_VALUE",1);return QAPLET_INVALID_UTF8;}
      ++i;
    }
    tprecode16to8(text,units*3+1,canonical);
    if(!strncmp(text,"\\\\?\\UNC\\",8)){memmove(text+2,text+8,strlen(text+8)+1);text[0]=text[1]='\\';}
    else if(!strncmp(text,"\\\\?\\",4))memmove(text,text+4,strlen(text+4)+1);
    if(isalpha((unsigned char)text[0])&&text[1]==':'){char drive=text[0];text[0]='/';text[1]=toupper((unsigned char)drive);}
    for(char *p=text;*p;++p)if(*p=='\\')*p='/';
    if(strlen(text)>r->node.limits.path_bytes){qaplet_native_free(r,input,bytes);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return QAPLET_RESOURCE_LIMIT;}
    size_t result_size=strlen(text)+1;
    if(!room(r,result_size)){qaplet_native_free(r,input,bytes);return QAPLET_RESOURCE_LIMIT;}
    *out=qaplet_native_alloc(r,result_size);if(*out)memcpy(*out,text,result_size);qaplet_native_free(r,input,bytes);
    if(!*out){pthread_mutex_lock(&r->mutex);qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&r->mutex);JS_ThrowOutOfMemory(r->context);return QAPLET_MEMORY_LIMIT;}
    *os_error=0;
  }
#endif
  return QAPLET_OK;
}
void qaplet_node_realpath_release(qaplet_runtime *r,char *path) {
  if(path)qaplet_native_free(r,path,strlen(path)+1);
}
qaplet_code qaplet_get_node_module_snapshot(qaplet_runtime *r,qaplet_node_module_snapshot *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->node_enabled)code=QAPLET_UNSUPPORTED;
  else memcpy((char *)out+8,(char *)&r->node_module_snapshot+8,sizeof(*out)-8);
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
void qaplet_node_resolver_snapshot_locked(qaplet_runtime *r) {
  qaplet_node_module_snapshot *s=&r->node_module_snapshot;
  s->resolver_entries_current=r->node_module_alias_count+r->cjs_resolver_entries;
  s->resolver_current_bytes=r->node_module_alias_bytes+r->cjs_resolver_bytes;
  if(s->resolver_entries_current>s->resolver_entries_peak)s->resolver_entries_peak=s->resolver_entries_current;
  if(s->resolver_current_bytes>s->resolver_peak_bytes)s->resolver_peak_bytes=s->resolver_current_bytes;
}
JSValue qaplet_node_filename(qaplet_runtime *r,const char *path) {
  if(IsWindows() && path[0]=='/' && path[1]=='/') {
    size_t length=strlen(path);char *copy=js_malloc(r->context,length+1);if(!copy)return JS_EXCEPTION;
    for(size_t i=0;i<=length;++i)copy[i]=path[i]=='/' ? '\\' : path[i];
    JSValue value=JS_NewStringLen(r->context,copy,length);js_free(r->context,copy);return value;
  }
  if(IsWindows() && path[0]=='/' && isalpha((unsigned char)path[1]) && path[2]=='/') {
    size_t length=strlen(path);char *copy=js_malloc(r->context,length+1);if(!copy)return JS_EXCEPTION;
    copy[0]=toupper((unsigned char)path[1]);copy[1]=':';
    for(size_t i=2;i<=length;++i)copy[i]=path[i]=='/' ? '\\' : path[i];
    JSValue value=JS_NewStringLen(r->context,copy,length);js_free(r->context,copy);return value;
  }
  return JS_NewString(r->context,path);
}
/* Node's maximal-subpart replacement differs from the engine's generic string
 * constructor on malformed continuations. The bounded temporary contains only
 * valid UTF-8 and is charged to the engine heap, independently of raw source. */
JSValue qaplet_node_source_string(qaplet_runtime *r,const char *source,size_t length) {
  if(length>(SIZE_MAX-1)/3)return JS_ThrowOutOfMemory(r->context);
  unsigned char *decoded=js_malloc(r->context,length*3+1);if(!decoded)return JS_EXCEPTION;
  size_t at=0,out=0,checked=0;
  while(at<length) {
    if(at-checked>=4096){checked=at;if(check(r)){js_free(r->context,decoded);return JS_EXCEPTION;}}
    unsigned char lead=(unsigned char)source[at];size_t take=1;unsigned need=0,low=0x80,high=0xbf;
    if(lead<0x80){decoded[out++]=lead;++at;continue;}
    if(lead>=0xc2 && lead<=0xdf)need=1;
    else if(lead>=0xe0 && lead<=0xef){need=2;if(lead==0xe0)low=0xa0;if(lead==0xed)high=0x9f;}
    else if(lead>=0xf0 && lead<=0xf4){need=3;if(lead==0xf0)low=0x90;if(lead==0xf4)high=0x8f;}
    int valid=need!=0;
    for(unsigned i=0;i<need;++i) {
      if(at+take>=length){valid=0;break;}
      unsigned char next=(unsigned char)source[at+take];
      if(next<(i ? 0x80 : low) || next>(i ? 0xbf : high)){valid=0;break;}
      ++take;
    }
    if(valid){memcpy(decoded+out,source+at,take);out+=take;}
    else {decoded[out++]=0xef;decoded[out++]=0xbf;decoded[out++]=0xbd;}
    at+=take;
  }
  decoded[out]=0;JSValue value=JS_NewStringLen(r->context,(char *)decoded,out);js_free(r->context,decoded);return value;
}

JSValue qaplet_node_json_parse(qaplet_runtime *r,const char *source,size_t length,const char *path,int esm) {
  size_t offset=length>=3 && !memcmp(source,"\xef\xbb\xbf",3) ? 3 : 0;
  /* The ESM translator strips a BOM after its UTF-8 decode strips the first. */
  if(esm && offset && length>=6 && !memcmp(source+3,"\xef\xbb\xbf",3))offset=6;
  JSContext *c=r->context;
  JSValue text=qaplet_node_source_string(r,source+offset,length-offset);
  if(JS_IsException(text))return JS_EXCEPTION;
  size_t decoded_length;
  const char *decoded=JS_ToCStringLen(c,&decoded_length,text);
  JS_FreeValue(c,text);
  if(!decoded)return JS_EXCEPTION;
  JSValue json=JS_ParseJSON(c,decoded,decoded_length,path);
  JS_FreeCString(c,decoded);
  return json;
}

static qaplet_package_snapshot *package_read(qaplet_runtime *r,const char *path) {
  if(check(r))return NULL;
  if(strlen(path)>r->node.limits.path_bytes){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;}
  uint64_t scanned=0;
  for(qaplet_package_snapshot *p=r->node_packages;p;p=p->next){if(!(scanned++&255)&&check(r))return NULL;if(!strcmp(path,p->path))return p;}
  size_t key_size=strlen(path)+1,base=sizeof(qaplet_package_snapshot)+key_size;
  if(r->node_package_count>=r->node_resource_limits.package_scopes ||
     base>r->node_resource_limits.package_metadata_bytes-r->node_package_bytes || !room(r,base)) {
    reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  }
  qaplet_module_input input;
  qaplet_source_error failure;
  qaplet_code admission=open_input(1,r,path,&input,&failure);
  if(admission){reject(r,admission,admission==QAPLET_RESOURCE_LIMIT?"ERR_QAPLET_LIMIT":NULL,0);return NULL;}
  qaplet_node_os_error open_error=failure.cause;
  int error=open_error.error,present=!failure.operation;
  if(input.length>r->node_resource_limits.package_json_bytes || input.length>SIZE_MAX-base-1) {
    qaplet_module_discard(r,input);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  }
  size_t length=input.length;
  if(error && error!=ENOENT && error!=ENOTDIR && error!=EISDIR) {
    qaplet_record_node_file_error(r,error,open_error.windows_error,0);
    reject(r,QAPLET_MODULE_LOAD,"ERR_INVALID_PACKAGE_CONFIG",0);return NULL;
  }
  size_t bytes=base+(present ? length+1 : 0);
  if(bytes>r->node_resource_limits.package_metadata_bytes-r->node_package_bytes || !room(r,bytes)) {
    qaplet_module_discard(r,input);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  }
  qaplet_package_snapshot *p=qaplet_native_alloc(r,bytes);
  if(!p){qaplet_module_discard(r,input);reject(r,QAPLET_MEMORY_LIMIT,NULL,0);return NULL;}
  p->storage_size=bytes;p->path=(char *)(p+1);memcpy((char *)p->path,path,key_size);
  p->format=QAPLET_NODE_DETECT;p->present=present;p->source_length=length;
  if(present) {
    p->source=p->path+key_size;
    if(qaplet_module_read(r,path,input,(char *)p->source).operation){
      qaplet_native_free(r,p,bytes);reject(r,QAPLET_MODULE_LOAD,"EIO",0);return NULL;
    }
    /* Node removes exactly one initial UTF-8 BOM from package JSON.
     * Retain the original length/storage for both raw-byte quotas. */
    size_t offset=length>=3 && !memcmp(p->source,"\xef\xbb\xbf",3) ? 3 : 0;
    JSContext *c=r->context;JSValue text=qaplet_node_source_string(r,p->source+offset,length-offset);
    size_t decoded_length=0;const char *decoded=JS_IsException(text) ? NULL : JS_ToCStringLen(c,&decoded_length,text);
    JSValue json=decoded ? JS_ParseJSON(c,decoded,decoded_length,path) : JS_EXCEPTION;
    if(decoded)JS_FreeCString(c,decoded);JS_FreeValue(c,text);
    if(JS_IsException(json)) {
      JSValue original=JS_GetException(c);JS_FreeValue(c,original);qaplet_native_free(r,p,bytes);
      if(check(r))return NULL;reject(r,QAPLET_MODULE_LOAD,"ERR_INVALID_PACKAGE_CONFIG",0);return NULL;
    }
    JSValue type=JS_UNDEFINED;
    if(JS_IsObject(json)) {
      JSAtom key=JS_NewAtom(c,"type");JSPropertyDescriptor descriptor;
      int found=key==JS_ATOM_NULL ? -1 : JS_GetOwnProperty(c,&descriptor,json,key);
      JS_FreeAtom(c,key);
      if(found<0){JS_FreeValue(c,json);qaplet_native_free(r,p,bytes);return NULL;}
      if(found){type=descriptor.value;JS_FreeValue(c,descriptor.getter);JS_FreeValue(c,descriptor.setter);}
    }
    if(JS_IsString(type)) {
      size_t n;const char *value=JS_ToCStringLen(c,&n,type);
      if(value){if(n==6 && !memcmp(value,"module",6))p->format=QAPLET_NODE_ESM;
        else if(n==8 && !memcmp(value,"commonjs",8))p->format=QAPLET_NODE_CJS;JS_FreeCString(c,value);}
    }
    JS_FreeValue(c,type);JS_FreeValue(c,json);
    if(check(r)){qaplet_native_free(r,p,bytes);return NULL;}
  }
  p->next=r->node_packages;r->node_packages=p;
  pthread_mutex_lock(&r->mutex);++r->node_package_count;r->node_package_bytes+=bytes;
  r->node_module_snapshot.package_scopes_current=r->node_package_count;
  r->node_module_snapshot.package_metadata_current_bytes=r->node_package_bytes;
  if(r->node_package_count>r->node_module_snapshot.package_scopes_peak)r->node_module_snapshot.package_scopes_peak=r->node_package_count;
  if(r->node_package_bytes>r->node_module_snapshot.package_metadata_peak_bytes)r->node_module_snapshot.package_metadata_peak_bytes=r->node_package_bytes;
  pthread_mutex_unlock(&r->mutex);return p;
}
const qaplet_package_snapshot *qaplet_node_package_read(qaplet_runtime *r,const char *path){return package_read(r,path);}
int qaplet_node_package_warning(qaplet_runtime *r,const char *path,unsigned flag,const char *code) {
  qaplet_package_snapshot *p=package_read(r,path);if(!p)return -1;if(p->resolver_warnings&flag)return 0;
  JSContext *c=r->context;JSValue warning=JS_NewError(c);if(JS_IsException(warning))return -1;
  const char *text="Legacy package main resolution is deprecated";
  if(JS_DefinePropertyValueStr(c,warning,"name",JS_NewString(c,"DeprecationWarning"),JS_PROP_C_W_E)<0||
     JS_DefinePropertyValueStr(c,warning,"message",JS_NewString(c,text),JS_PROP_C_W_E)<0||
     JS_DefinePropertyValueStr(c,warning,"code",JS_NewString(c,code),JS_PROP_C_W_E)<0){JS_FreeValue(c,warning);return -1;}
  char prefix[64];snprintf(prefix,sizeof(prefix),"[%s] DeprecationWarning",code);
  qaplet_code result=qaplet_node_warning(r,warning,prefix,text);JS_FreeValue(c,warning);
  if(!result){p->resolver_warnings|=flag;return check(r);}
  if(result==QAPLET_JS_EXCEPTION)return -1;
  return reject(r,result,result==QAPLET_RESOURCE_LIMIT?"ERR_QAPLET_LIMIT":NULL,0);
}
void qaplet_node_package_release(qaplet_runtime *r) {
  JS_FreeValue(r->context,r->node_module_url_service);r->node_module_url_service=JS_UNDEFINED;
  while(r->node_packages){qaplet_package_snapshot *p=r->node_packages;r->node_packages=p->next;qaplet_native_free(r,p,p->storage_size);}
  pthread_mutex_lock(&r->mutex);r->node_package_count=r->node_package_bytes=0;
  r->node_module_snapshot.package_scopes_current=r->node_module_snapshot.package_metadata_current_bytes=0;
  pthread_mutex_unlock(&r->mutex);
}
static int package_format(qaplet_runtime *r,const char *path,qaplet_node_format *format,qaplet_package_snapshot **scope) {
  size_t capacity=strlen(path)+15;
  if(!room(r,capacity))return -1;
  char *config=qaplet_native_alloc(r,capacity);if(!config)return -1;
  strcpy(config,path);char *slash=strrchr(config,'/');
  *format=QAPLET_NODE_DETECT;
  *scope=NULL;
  while(slash) {
    if(check(r)){qaplet_native_free(r,config,capacity);return -1;}
    size_t directory=(size_t)(slash-config);
    /* node_modules terminates package-scope ascent. */
    const char *last=slash;while(last>config && last[-1]!='/')--last;
    if((size_t)(slash-last)==12 && !memcmp(last,"node_modules",12))break;
    strcpy(slash+1,"package.json");
    qaplet_package_snapshot *p=package_read(r,config);
    if(!p){qaplet_native_free(r,config,capacity);return -1;}
    if(p->present){*format=p->format;*scope=p;break;}
    config[directory]=0;slash=strrchr(config,'/');
  }
  qaplet_native_free(r,config,capacity);return 0;
}
static int format_warning(qaplet_runtime *r,int sync,qaplet_package_snapshot *scope){
  const char *message=sync?"Failed to load ES module in CommonJS format":"Reparsing file as ES module because module syntax was detected";
  JSContext *c=r->context;JSValue warning=JS_NewError(c);if(JS_IsException(warning))return -1;
  if(JS_DefinePropertyValueStr(c,warning,"name",JS_NewString(c,"Warning"),JS_PROP_C_W_E)<0||
     JS_DefinePropertyValueStr(c,warning,"message",JS_NewString(c,message),JS_PROP_CONFIGURABLE|JS_PROP_WRITABLE)<0||
     (!sync&&JS_DefinePropertyValueStr(c,warning,"code",JS_NewString(c,"MODULE_TYPELESS_PACKAGE_JSON"),JS_PROP_C_W_E)<0)){JS_FreeValue(c,warning);return -1;}
  qaplet_code code=sync?qaplet_node_warning_sync(r,warning,"Warning",message):qaplet_node_warning(r,warning,"[MODULE_TYPELESS_PACKAGE_JSON] Warning",message);
  if(!sync&&!code){scope->typeless_warning=1;code=qaplet_node_format_warning_deliver(r);}
  JS_FreeValue(c,warning);if(!code)return check(r);if(code==QAPLET_JS_EXCEPTION)return -1;
  return reject(r,code,code==QAPLET_RESOURCE_LIMIT?"ERR_QAPLET_LIMIT":NULL,0);
}
int qaplet_node_cjs_syntax_warning(qaplet_runtime *r){return format_warning(r,1,NULL);}
const char *qaplet_node_file_extension(const char *path) {
  const char *base=strrchr(path,'/');base=base ? base+1 : path;
  const char *extension=strrchr(base,'.');
  return extension==base ? NULL : extension;
}
int qaplet_node_deferred_extension(const char *extension) {
  static const char *const deferred[]={".node",".wasm",".ts",".mts",".cts"};
  for(size_t i=0;extension && i<sizeof(deferred)/sizeof(*deferred);++i)if(!strcmp(extension,deferred[i]))return 1;
  return 0;
}
int qaplet_node_check_esm_extension(qaplet_runtime *r,const char *path) {
  const char *extension=qaplet_node_file_extension(path);
  if(!extension || !strcmp(extension,".js") || !strcmp(extension,".mjs") || !strcmp(extension,".cjs"))return 0;
  if(qaplet_node_deferred_extension(extension))return reject(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);
  return reject(r,QAPLET_MODULE_LOAD,"ERR_UNKNOWN_FILE_EXTENSION",1);
}
static int classify_file(qaplet_runtime *r,const char *path,qaplet_node_request request,
                         qaplet_node_format *format,qaplet_package_snapshot **scope) {
  const char *base=strrchr(path,'/');base=base ? base+1 : path;
  /* ESM observes extensionless dotfiles; the CJS .js handler separately
   * recognizes its .mjs/.cjs/.js filename suffixes, including leading dots. */
  const char *extension=request==QAPLET_NODE_IMPORT ? qaplet_node_file_extension(path) : strrchr(base,'.');
  if(extension && !strcmp(extension,".mjs")){*format=QAPLET_NODE_ESM;return 0;}
  if(extension && !strcmp(extension,".cjs"))*format=QAPLET_NODE_CJS;
  /* Node's require fallback for extensionless and unregistered suffixes
   * detects source syntax independently of package type. Main selection still
   * uses package scope; ESM loading checks its canonical target extension. */
  else if(request==QAPLET_NODE_REQUIRE && (!extension || strcmp(extension,".js")))*format=QAPLET_NODE_DETECT;
  else {
    if(package_format(r,path,format,scope))return -1;
    if(request==QAPLET_NODE_MAIN && (!extension || strcmp(extension,".js")) && *format!=QAPLET_NODE_ESM){*format=QAPLET_NODE_DETECT;*scope=NULL;}
  }
  return 0;
}
int qaplet_node_classify_require(qaplet_runtime *r,const char *path,qaplet_node_format *format) {
  qaplet_package_snapshot *scope=NULL;
  return classify_file(r,path,QAPLET_NODE_REQUIRE,format,&scope);
}
int qaplet_node_select_format(qaplet_runtime *r,const char *path,const char *source,size_t length,qaplet_node_request request,qaplet_node_format *format,JSValue *compiled) {
  JSContext *c=r->context;*compiled=JS_UNDEFINED;
  qaplet_package_snapshot *scope=NULL;
  int scanning=request==QAPLET_NODE_SCAN_REQUIRE;
  if(scanning)request=QAPLET_NODE_REQUIRE;
  if(classify_file(r,path,request,format,&scope))return -1;
  if(*format==QAPLET_NODE_ESM)return 0;
  size_t offset=length>=3 && !memcmp(source,"\xef\xbb\xbf",3) ? 3 : 0;
  /* CJS strips a shebang only at the original start; BOM+shebang is invalid. */
  if(length>=2 && source[0]=='#' && source[1]=='!')while(offset<length && source[offset]!='\n' && source[offset]!='\r')++offset;
  JSValue text=qaplet_node_source_string(r,source+offset,length-offset);
  size_t size;const char *body=JS_IsException(text) ? NULL : JS_ToCStringLen(c,&size,text);
  if(!body){JS_FreeValue(c,text);return -1;}
  const char *const arguments[]={"exports","require","module","__filename","__dirname"};
  JSCompileOutcome outcome;
  *compiled=JS_CompileFunctionBody(c,body,size,path,5,arguments,&outcome);
  JS_FreeCString(c,body);JS_FreeValue(c,text);
  if(!JS_IsException(*compiled)){*format=QAPLET_NODE_CJS;return check(r);}
  if(outcome!=JS_COMPILE_SYNTAX_ERROR || check(r))return -1;
  int declared_cjs=*format==QAPLET_NODE_CJS;
  JSValue cjs_error=JS_GetException(c);
  text=qaplet_node_source_string(r,source,length);body=JS_IsException(text) ? NULL : JS_ToCStringLen(c,&size,text);
  if(!body){JS_FreeValue(c,text);JS_FreeValue(c,cjs_error);return -1;}
  /* A typeless file with BOM followed by shebang fails Node's detection pass;
   * explicit .mjs decoding removes BOM before the ordinary ESM compiler. */
  outcome=JS_CheckModuleSyntax(c,body,size,path);
  JS_FreeCString(c,body);JS_FreeValue(c,text);
  if(outcome==JS_COMPILE_OK){
    *compiled=JS_UNDEFINED;
    if(declared_cjs){JS_Throw(c,cjs_error);return QAPLET_NODE_CJS_SYNTAX_WARNING;}
    JS_FreeValue(c,cjs_error);*format=request==QAPLET_NODE_MAIN ? QAPLET_NODE_CJS_MAIN_ESM : QAPLET_NODE_ESM;
    if(!scanning&&scope&&!scope->typeless_warning&&!strstr(path,"/node_modules/")){if(format_warning(r,0,scope))return -1;}
    return check(r);
  }
  if(scanning&&outcome==JS_COMPILE_SYNTAX_ERROR&&!check(r)) {
    JS_FreeValue(c,JS_GetException(c));JS_FreeValue(c,cjs_error);
    *compiled=JS_UNDEFINED;*format=QAPLET_NODE_CJS;
    return 0;
  }
  if(outcome==JS_COMPILE_SYNTAX_ERROR && !check(r)){JS_FreeValue(c,JS_GetException(c));JS_Throw(c,cjs_error);}
  else JS_FreeValue(c,cjs_error);
  return -1;
}
