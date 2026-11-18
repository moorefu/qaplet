/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_module_store.h"
#include "libc/dce.h"
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

qaplet_code qaplet_node_module_store_init(qaplet_runtime *r) {
  static const char factory_source[]=
    "(function(url){const U=url.URL,f=url.fileURLToPath,p=url.pathToFileURL,"
    "a=Reflect.apply,d=Object.getOwnPropertyDescriptors(U.prototype),code=String.prototype.charCodeAt,"
    "create=Object.create,define=Object.defineProperty,idx=String.prototype.indexOf,slice=String.prototype.slice,keys=['href','protocol','hostname','pathname'];"
    "return function(input,base,native){const u=native?p(input):new U(input,base),"
    "href=a(d.href.get,u,[]),o=create(null);"
    "for(let i=0;i<4;i++){const k=keys[i];define(o,k,{__proto__:null,value:a(d[k].get,u,[])});}"
    "let invalid=false;for(let i=0;i<o.pathname.length;i++)if(o.pathname[i]==='%'){const x=a(code,o.pathname,[i+1])|32,y=a(code,o.pathname,[i+2])|32;if(x===50&&y===102||x===53&&y===99)invalid=true;}"
    "const suffix=a(d.search.get,u,[])+a(d.hash.get,u,[]);"
    "return {__proto__:null,href,protocol:o.protocol,invalid,path:o.protocol==='file:'&&!invalid?f(o):undefined,suffix};};})";
  JSContext *c=r->context;JSValue factory=JS_Eval(c,factory_source,sizeof(factory_source)-1,"qaplet:module-url",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  r->node_module_url_service=JS_Call(c,factory,JS_UNDEFINED,1,&r->node_url_value);JS_FreeValue(c,factory);
  return JS_IsException(r->node_module_url_service) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
JSValue qaplet_node_module_url(qaplet_runtime *r,const char *input,const char *base,int native) {
  JSContext *c=r->context;JSValue args[]={JS_NewString(c,input),base ? JS_NewString(c,base) : JS_UNDEFINED,JS_NewBool(c,native)};
  JSValue result=JS_IsException(args[0]) || JS_IsException(args[1]) ? JS_EXCEPTION : JS_Call(c,r->node_module_url_service,JS_UNDEFINED,3,args);
  for(unsigned i=0;i<3;++i)JS_FreeValue(c,args[i]);return result;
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
static int close_file(qaplet_runtime *r,int fd,FILE *file) {
  int result=file ? fclose(file) : close(fd),error=result ? errno : 0;
  pthread_mutex_lock(&r->mutex);--r->native_handles;
  if(error){++r->native_uncertain_handles;if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}}
  pthread_mutex_unlock(&r->mutex);return error;
}
const qaplet_package_snapshot *qaplet_node_package_read(qaplet_runtime *r,const char *path) {
  if(check(r))return NULL;
  if(strlen(path)>r->node.limits.path_bytes){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;}
  for(qaplet_package_snapshot *p=r->node_packages;p;p=p->next)if(!strcmp(path,p->path))return p;
  size_t key_size=strlen(path)+1,base=sizeof(qaplet_package_snapshot)+key_size;
  if(r->node_package_count>=r->node_resource_limits.package_scopes ||
     base>r->node_resource_limits.package_metadata_bytes-r->node_package_bytes || !room(r,base)) {
    reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  }
  pthread_mutex_lock(&r->mutex);int handles=qaplet_native_handles_room_locked(r,1);
  if(handles){++r->native_handles;if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;}
  pthread_mutex_unlock(&r->mutex);
  if(!handles){reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;}
  int fd=open(path,O_RDONLY|O_CLOEXEC|O_NONBLOCK),error=fd<0 ? errno : 0,present=fd>=0;
  struct stat st;size_t length=0;
  if(fd<0){pthread_mutex_lock(&r->mutex);--r->native_handles;pthread_mutex_unlock(&r->mutex);}
  else if(fstat(fd,&st)){error=errno;close_file(r,fd,NULL);fd=-1;}
  else if(!S_ISREG(st.st_mode)){error=EISDIR;close_file(r,fd,NULL);fd=-1;present=0;}
  else if(st.st_size<0 || (uint64_t)st.st_size>r->node_resource_limits.package_json_bytes ||
          (uint64_t)st.st_size>SIZE_MAX-base-1) {
    close_file(r,fd,NULL);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  } else length=(size_t)st.st_size;
  if(error && error!=ENOENT && error!=ENOTDIR && error!=EISDIR) {
    reject(r,QAPLET_MODULE_LOAD,error==EACCES ? "EACCES" : "EIO",0);return NULL;
  }
  if(!present)length=0;
  size_t bytes=base+(present ? length+1 : 0);
  if(bytes>r->node_resource_limits.package_metadata_bytes-r->node_package_bytes || !room(r,bytes)) {
    if(fd>=0)close_file(r,fd,NULL);reject(r,QAPLET_RESOURCE_LIMIT,"ERR_QAPLET_LIMIT",0);return NULL;
  }
  qaplet_package_snapshot *p=qaplet_native_alloc(r,bytes);
  if(!p){if(fd>=0)close_file(r,fd,NULL);reject(r,QAPLET_MEMORY_LIMIT,NULL,0);return NULL;}
  p->storage_size=bytes;p->path=(char *)(p+1);memcpy((char *)p->path,path,key_size);
  p->format=QAPLET_NODE_DETECT;p->present=present;p->source_length=length;
  if(present) {
    p->source=p->path+key_size;
    FILE *file=fdopen(fd,"rb");size_t actual=0;int extra=0,bad=0;
    if(file){actual=fread((char *)p->source,1,length,file);extra=fgetc(file);bad=ferror(file);bad=close_file(r,fd,file) || bad;}
    else close_file(r,fd,NULL);
    if(!file || actual!=length || extra!=EOF || bad){qaplet_native_free(r,p,bytes);reject(r,QAPLET_MODULE_LOAD,"EIO",0);return NULL;}
    JSContext *c=r->context;JSValue text=qaplet_node_source_string(r,p->source,length);
    size_t decoded_length=0;const char *decoded=JS_IsException(text) ? NULL : JS_ToCStringLen(c,&decoded_length,text);
    JSValue json=decoded ? JS_ParseJSON(c,decoded,decoded_length,path) : JS_EXCEPTION;
    if(decoded)JS_FreeCString(c,decoded);JS_FreeValue(c,text);
    if(JS_IsException(json)) {
      JSValue original=JS_GetException(c);JS_FreeValue(c,original);qaplet_native_free(r,p,bytes);
      if(check(r))return NULL;reject(r,QAPLET_MODULE_LOAD,"ERR_INVALID_PACKAGE_CONFIG",0);return NULL;
    }
    JSValue type=JS_IsObject(json) ? JS_GetPropertyStr(c,json,"type") : JS_UNDEFINED;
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
void qaplet_node_package_release(qaplet_runtime *r) {
  JS_FreeValue(r->context,r->node_module_url_service);r->node_module_url_service=JS_UNDEFINED;
  while(r->node_packages){qaplet_package_snapshot *p=r->node_packages;r->node_packages=p->next;qaplet_native_free(r,p,p->storage_size);}
  pthread_mutex_lock(&r->mutex);r->node_package_count=r->node_package_bytes=0;
  r->node_module_snapshot.package_scopes_current=r->node_module_snapshot.package_metadata_current_bytes=0;
  pthread_mutex_unlock(&r->mutex);
}
static int package_format(qaplet_runtime *r,const char *path,qaplet_node_format *format) {
  size_t capacity=strlen(path)+15;
  if(!room(r,capacity))return -1;
  char *config=qaplet_native_alloc(r,capacity);if(!config)return -1;
  strcpy(config,path);char *slash=strrchr(config,'/');
  *format=QAPLET_NODE_DETECT;
  while(slash) {
    if(check(r)){qaplet_native_free(r,config,capacity);return -1;}
    size_t directory=(size_t)(slash-config);
    /* node_modules terminates package-scope ascent. */
    const char *last=slash;while(last>config && last[-1]!='/')--last;
    if((size_t)(slash-last)==12 && !memcmp(last,"node_modules",12))break;
    strcpy(slash+1,"package.json");
    const qaplet_package_snapshot *p=qaplet_node_package_read(r,config);
    if(!p){qaplet_native_free(r,config,capacity);return -1;}
    if(p->present){*format=p->format;break;}
    config[directory]=0;slash=strrchr(config,'/');
  }
  qaplet_native_free(r,config,capacity);return 0;
}
int qaplet_node_select_format(qaplet_runtime *r,const char *path,const char *source,size_t length,qaplet_node_format *format,JSValue *compiled) {
  JSContext *c=r->context;*compiled=JS_UNDEFINED;
  const char *base=strrchr(path,'/'),*extension=strrchr(base ? base+1 : path,'.');
  if(extension && !strcmp(extension,".mjs")){*format=QAPLET_NODE_ESM;return 0;}
  if(extension && !strcmp(extension,".cjs"))*format=QAPLET_NODE_CJS;
  else if(package_format(r,path,format))return -1;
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
  if(*format==QAPLET_NODE_CJS || outcome!=JS_COMPILE_SYNTAX_ERROR || check(r))return -1;
  JSValue cjs_error=JS_GetException(c);
  text=qaplet_node_source_string(r,source,length);body=JS_IsException(text) ? NULL : JS_ToCStringLen(c,&size,text);
  if(!body){JS_FreeValue(c,text);JS_FreeValue(c,cjs_error);return -1;}
  /* A typeless file with BOM followed by shebang fails Node's detection pass;
   * explicit .mjs decoding removes BOM before the ordinary ESM compiler. */
  outcome=JS_CheckModuleSyntax(c,body,size,path);
  JS_FreeCString(c,body);JS_FreeValue(c,text);
  if(outcome==JS_COMPILE_OK){JS_FreeValue(c,cjs_error);*compiled=JS_UNDEFINED;*format=QAPLET_NODE_ESM;return check(r);}
  if(outcome==JS_COMPILE_SYNTAX_ERROR && !check(r)){JS_FreeValue(c,JS_GetException(c));JS_Throw(c,cjs_error);}
  else JS_FreeValue(c,cjs_error);
  return -1;
}
