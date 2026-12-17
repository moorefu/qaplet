/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_module_store.h"
#include "libc/dce.h"
#include <ctype.h>
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
/* Package selection has no execution cache. Immutable raw configuration belongs
 * to the shared store. Transient parsed JSON is engine-accounted and never
 * escapes; every native path is ledger-owned. CJS/ESM owners retain identities. */
static int fail(qaplet_runtime *r,const char *code,int type) {
  JSContext *c=r->context;
  if(type)JS_ThrowTypeError(c,"Invalid package request");
  else if(!strcmp(code,"ERR_QAPLET_LIMIT"))JS_ThrowRangeError(c,"Package resolution limit");
  else {JSValue e=JS_NewError(c);JS_Throw(c,e);}
  JSValue e=JS_GetException(c);JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,code),JS_PROP_C_W_E);
  JS_FreeValue(c,r->module_exception);r->module_exception=JS_DupValue(c,e);
  r->module_exception_code=!strcmp(code,"ERR_QAPLET_LIMIT")?QAPLET_RESOURCE_LIMIT:QAPLET_MODULE_RESOLVE;
  JS_Throw(c,e);return -1;
}
static int active(qaplet_runtime *r) {
  if(JS_HasException(r->context))return 0;
  qaplet_code code=qaplet_execution_check(r);if(!code)return 1;
  JS_ThrowInternalError(r->context,"Package operation terminated");return 0;
}
static void *alloc(qaplet_runtime *r,size_t size) {
  if(!active(r))return NULL;
  pthread_mutex_lock(&r->mutex);int room=size<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;pthread_mutex_unlock(&r->mutex);
  if(!room){JS_RunGC(r->engine);if(!active(r))return NULL;
    pthread_mutex_lock(&r->mutex);room=size<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;pthread_mutex_unlock(&r->mutex);}
  if(!room){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
  void *p=qaplet_native_alloc(r,size);if(!p)JS_ThrowOutOfMemory(r->context);return p;
}
static void drop(qaplet_runtime *r,char *p){if(p)qaplet_native_free(r,p,strlen(p)+1);}
static char *copy(qaplet_runtime *r,const char *p){size_t n=strlen(p)+1;char *out=alloc(r,n);if(out)memcpy(out,p,n);return out;}
static char *join(qaplet_runtime *r,const char *a,const char *b) {
  size_t x=strlen(a),y=strlen(b),slash=x&&a[x-1]!='/'?1:0;
  if(x>r->node.limits.path_bytes||y>r->node.limits.path_bytes-x||slash>r->node.limits.path_bytes-x-y){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
  char *p=alloc(r,x+y+slash+1);if(!p)return NULL;memcpy(p,a,x);if(slash)p[x]='/';memcpy(p+x+slash,b,y+1);return p;
}
static int root_path(const char *p) {
  if(!strcmp(p,"/"))return 1;if(!IsWindows())return 0;
  if(p[0]=='/'&&isalpha((unsigned char)p[1])&&(!p[2]||(p[2]=='/'&&!p[3])))return 1;
  if(p[0]=='/'&&p[1]=='/'){const char *server=strchr(p+2,'/');if(server&&server[1]){const char *share=strchr(server+1,'/');return !share||!share[1];}}
  return 0;
}
static char *directory(qaplet_runtime *r,const char *filename) {
  char *out=copy(r,filename);if(!out)return NULL;char *slash=strrchr(out,'/');
  if(!slash){drop(r,out);return copy(r,"/");}
  /* Truncate by replacing the allocation, keeping actual allocation sizes. */
  size_t n=slash==out?1:(size_t)(slash-out);char *p=alloc(r,n+1);if(p){memcpy(p,out,n);p[n]=0;}drop(r,out);return p;
}
static JSValue own(JSContext *c,JSValueConst object,const char *name) {
  if(!JS_IsObject(object))return JS_UNDEFINED;
  JSAtom atom=JS_NewAtom(c,name);if(atom==JS_ATOM_NULL)return JS_EXCEPTION;
  JSPropertyDescriptor d;int found=JS_GetOwnProperty(c,&d,object,atom);JS_FreeAtom(c,atom);
  if(found<0)return JS_EXCEPTION;if(!found)return JS_UNDEFINED;
  JS_FreeValue(c,d.getter);JS_FreeValue(c,d.setter);return d.value;
}
static JSValue config(qaplet_runtime *r,const char *dir,int *present) {
  char *path=join(r,dir,"package.json");if(!path)return JS_EXCEPTION;
  const qaplet_package_snapshot *p=qaplet_node_package_read(r,path);drop(r,path);if(!p)return JS_EXCEPTION;
  *present=p->present;if(!p->present)return JS_UNDEFINED;
  size_t offset=p->source_length>=3&&!memcmp(p->source,"\xef\xbb\xbf",3)?3:0;
  JSValue text=qaplet_node_source_string(r,p->source+offset,p->source_length-offset);size_t length=0;
  const char *body=JS_IsException(text)?NULL:JS_ToCStringLen(r->context,&length,text);
  JSValue value=body?JS_ParseJSON(r->context,body,length,p->path):JS_EXCEPTION;
  if(body)JS_FreeCString(r->context,body);JS_FreeValue(r->context,text);return value;
}
/* Path and condition names cross a NUL-terminated boundary. Check decoded
 * fields only, leaving unrelated JSON strings and escaped literals intact. */
static const char *package_text(qaplet_runtime *r,JSValueConst value) {
  size_t length;
  const char *text=JS_ToCStringLen(r->context,&length,value);
  if(r->module_provider && text && memchr(text,0,length)){
    JS_FreeCString(r->context,text);
    fail(r,"ERR_INVALID_PACKAGE_CONFIG",0);
    return NULL;
  }
  return text;
}
static const char *package_key(qaplet_runtime *r,JSAtom key) {
  if(!r->module_provider)return JS_AtomToCString(r->context,key);
  JSValue value=JS_AtomToString(r->context,key);
  const char *text=JS_IsException(value)?NULL:package_text(r,value);
  JS_FreeValue(r->context,value);
  return text;
}
static int kind(qaplet_runtime *r,const char *path) {
  if(!active(r))return -1;struct stat st;if(qaplet_module_stat(r,path,&st))return 0;
  return S_ISREG(st.st_mode)?1:S_ISDIR(st.st_mode)?2:0;
}
static char *file_extensions(qaplet_runtime *r,const char *path) {
  const char *ext[]={".js",".json",".node"};
  for(unsigned i=0;i<3;++i){size_t x=strlen(path),y=strlen(ext[i]);
    if(x+y>r->node.limits.path_bytes){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
    char *p=alloc(r,x+y+1);if(!p)return NULL;memcpy(p,path,x);memcpy(p+x,ext[i],y+1);
    int k=kind(r,p);if(k==1)return p;drop(r,p);if(k<0)return NULL;}
  return NULL;
}
static char *file(qaplet_runtime *r,const char *path) {
  int k=kind(r,path);if(k<0)return NULL;if(k==1)return copy(r,path);
  return file_extensions(r,path);
}
static char *index_file(qaplet_runtime *r,const char *path) {
  char *p=join(r,path,"index");if(!p)return NULL;char *out=file_extensions(r,p);drop(r,p);return out;
}
/* A named CommonJS main with neither a target nor a fallback index is a
 * package error. The caller may continue only after a plain legacy miss. */
static void invalid_main(qaplet_runtime *r,const char *dir,const char *request) {
  char *path=join(r,dir,"package.json");if(!path)return;
  JSContext *c=r->context;
  fail(r,"MODULE_NOT_FOUND",0);
  JSValue error=JS_GetException(c);
  JS_DefinePropertyValueStr(c,error,"path",qaplet_node_filename(r,path),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,error,"requestPath",JS_NewString(c,request),JS_PROP_C_W_E);
  JS_Throw(c,error);drop(r,path);
}
static char *legacy(qaplet_runtime *r,const char *dir,JSValueConst json,const char *request) {
  JSContext *c=r->context;JSValue main=own(c,json,"main");char *result=NULL,*requested=NULL;int has_main=0,root_fallback=0;
  if(JS_IsException(main))return NULL;
  if(JS_IsString(main)) {const char *s=package_text(r,main);if(!s){JS_FreeValue(c,main);return NULL;}
    if(*s){has_main=1;char *joined=join(r,dir,s);requested=joined?qaplet_node_normalize_lookup(r,joined):NULL;drop(r,joined);if(requested){result=file(r,requested);if(!result&&active(r))result=index_file(r,requested);}}
    JS_FreeCString(c,s);}
  JS_FreeValue(c,main);if(!result&&active(r)){root_fallback=1;result=index_file(r,dir);}
  if(!result&&request&&has_main&&active(r))invalid_main(r,dir,request);
  if(result){unsigned flag=0;const char *code=NULL;
    if(request&&has_main&&root_fallback){flag=1;code="DEP0128";}
    if(!request){const char *ext=qaplet_node_file_extension(result);int esm=ext&&!strcmp(ext,".mjs");
      JSValue type=own(c,json,"type");const char *value=JS_IsString(type)?package_text(r,type):NULL;
      if(ext&&!strcmp(ext,".js")&&value&&!strcmp(value,"module"))esm=1;
      if(value)JS_FreeCString(c,value);JS_FreeValue(c,type);
      if(esm&&(!has_main||!requested||strcmp(result,requested))){flag=2;code="DEP0151";}}
    if(flag){char *path=join(r,dir,"package.json");if(!path||qaplet_node_package_warning(r,path,flag,code)){drop(r,result);result=NULL;}drop(r,path);}}
  drop(r,requested);return result;
}
static int directory_request(const char *request) {
  const char *slash=strrchr(request,'/');
  const char *last=slash?slash+1:request;
  return (slash&&!*last)||!strcmp(last,".")||!strcmp(last,"..");
}
static char *search_normalized(qaplet_runtime *r,const char *path,const char *request,int directory_only) {
  char *out=directory_only?NULL:file(r,path);if(out||!active(r))return out;
  if(kind(r,path)!=2)return NULL;
  int present=0;JSValue json=config(r,path,&present);if(JS_IsException(json))return NULL;
  out=legacy(r,path,json,request);JS_FreeValue(r->context,json);return out;
}
static char *search(qaplet_runtime *r,const char *path,const char *request,int directory_only) {
  char *normalized=qaplet_node_normalize_lookup(r,path);if(!normalized)return NULL;
  size_t length=strlen(normalized);
  /* File URL conversion preserves a final Windows separator. CommonJS allows
   * extension lookup when the original request ends in a backslash. */
  if(!directory_only&&IsWindows()&&length&&normalized[length-1]=='/'&&!root_path(normalized))
    normalized[length-1]=0;
  char *out=search_normalized(r,normalized,request,directory_only);
  qaplet_native_free(r,normalized,length+1);return out;
}
static int request_separator(char ch){return ch=='/'||(IsWindows()&&ch=='\\');}
qaplet_cjs_request_kind qaplet_node_cjs_request(const char *name) {
  if(request_separator(name[0])||(IsWindows()&&isalpha((unsigned char)name[0])&&
     name[1]==':'&&request_separator(name[2])))return QAPLET_CJS_ABSOLUTE;
  /* Two leading dots use the parent lookup even for a literal filename. */
  if(name[0]=='.'&&(!name[1]||name[1]=='.'||request_separator(name[1])))return QAPLET_CJS_RELATIVE;
  return QAPLET_CJS_BARE;
}
/* All target validation happens before filesystem finalization. A valid missing
 * target stops array selection; only invalid targets and unmatched/null branches
 * can fall through. This is deliberately distinct from extension search. */
static int segment_bad(const char *s) {
  while(*s){while(*s=='/'||*s=='\\')++s;const char *end=s;while(*end&&*end!='/'&&*end!='\\')++end;
    char decoded[13];size_t n=0;
    for(const char *p=s;p<end&&n<sizeof(decoded);++p){unsigned x=(unsigned char)*p;
      if(x=='%'&&p+2<end&&isxdigit((unsigned char)p[1])&&isxdigit((unsigned char)p[2])){unsigned a=isdigit((unsigned char)p[1])?p[1]-'0':tolower((unsigned char)p[1])-'a'+10,b=isdigit((unsigned char)p[2])?p[2]-'0':tolower((unsigned char)p[2])-'a'+10;x=a*16+b;p+=2;}
      decoded[n++]=(char)tolower(x);}
    if((n==1&&decoded[0]=='.')||(n==2&&decoded[0]=='.'&&decoded[1]=='.')||(n==12&&!memcmp(decoded,"node_modules",12)))return 1;
    s=end;}
  return 0;
}
static int encoded_path_separator(const char *s){
  for(;*s&&*s!='?'&&*s!='#';++s)
    if(*s=='%'&&s[1]&&s[2]&&((s[1]=='2'&&tolower((unsigned char)s[2])=='f')||
                             (s[1]=='5'&&tolower((unsigned char)s[2])=='c')))return 1;
  return 0;
}
static char *substitute(qaplet_runtime *r,const char *target,const char *match) {
  if(!match){
    if(strlen(target)>r->node.limits.path_bytes){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
    return copy(r,target);
  }
  size_t length=0,m=strlen(match);for(const char *p=target;*p;++p){size_t n=*p=='*'?m:1;if(n>r->node.limits.path_bytes-length){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}length+=n;}
  char *out=alloc(r,length+1);if(!out)return NULL;char *at=out;
  for(const char *p=target;*p;++p)if(*p=='*'){memcpy(at,match,m);at+=m;}else *at++=*p;*at=0;return out;
}
static char *target_url(qaplet_runtime *r,const char *dir,const char *value,int require) {
  JSContext *c=r->context;char *parent=join(r,dir,"package.json");if(!parent)return NULL;
  JSValue display=qaplet_node_filename(r,parent);const char *native=JS_IsException(display)?NULL:JS_ToCString(c,display);JS_FreeValue(c,display);
  JSValue base=native?qaplet_node_module_url(r,native,NULL,QAPLET_URL_FROM_PATH):JS_EXCEPTION;if(native)JS_FreeCString(c,native);drop(r,parent);
  JSValue href=JS_IsException(base)?JS_EXCEPTION:JS_GetPropertyStr(c,base,"href");JS_FreeValue(c,base);
  const char *text=JS_IsException(href)?NULL:JS_ToCString(c,href);JS_FreeValue(c,href);if(!text)return NULL;
  JSValue url=qaplet_node_module_url(r,value,text,QAPLET_URL_RESOLVE);JS_FreeCString(c,text);if(JS_IsException(url))return NULL;
  JSValue result=JS_GetPropertyStr(c,url,require?"path":"href");JS_FreeValue(c,url);
  const char *p=JS_IsException(result)?NULL:JS_ToCString(c,result);JS_FreeValue(c,result);char *out=p?copy(r,p):NULL;if(p)JS_FreeCString(c,p);
  if(out&&require)qaplet_node_native_path(out);
  return out;
}
typedef struct target_frame {
  struct target_frame *previous;
  JSValue value,last;
  JSPropertyEnum *keys;
  uint32_t count,index;
  int array;
} target_frame;
static void frame_free(qaplet_runtime *r,target_frame *f) {
  JSContext *c=r->context;for(uint32_t i=0;f->keys&&i<f->count;++i)JS_FreeAtom(c,f->keys[i].atom);
  js_free(c,f->keys);JS_FreeValue(c,f->value);JS_FreeValue(c,f->last);qaplet_native_free(r,f,sizeof(*f));
}
static int next_condition(qaplet_runtime *r,target_frame *f,int require,JSValue *value) {
  JSContext *c=r->context;
  while(f->index<f->count){if(!active(r))return -1;JSAtom atom=f->keys[f->index++].atom;
    const char *key=package_key(r,atom);if(!key)return -1;
    int selected=!strcmp(key,"default")||!strcmp(key,"node")||!strcmp(key,"module-sync")||!strcmp(key,require?"require":"import");
    JS_FreeCString(c,key);if(selected){*value=JS_GetProperty(c,f->value,atom);return JS_IsException(*value)?-1:1;}}
  return 0;
}
typedef enum {
  TARGET_UNMATCHED, TARGET_ERROR, TARGET_INVALID,
  TARGET_RESOLVED, TARGET_REDIRECT, TARGET_NULL
} target_result;
static int target_failed(target_result result){return result==TARGET_ERROR||result==TARGET_INVALID;}
/* Iterative target traversal keeps input nesting off the owner C stack. Native
 * frames and engine-owned JSON/keys are charged to their actual owners. Arrays
 * distinguish null from unmatched when retaining an earlier invalid target. */
static target_result target(qaplet_runtime *r,const char *dir,JSValueConst initial,const char *match,int imports,int require,char **out) {
  JSContext *c=r->context;target_frame *frames=NULL;JSValue value=JS_DupValue(c,initial);target_result result=TARGET_UNMATCHED;int enter=1;
  for(;;){
    if(enter){enter=0;
      if(!active(r))result=TARGET_ERROR;
      else if(JS_IsNull(value))result=TARGET_NULL;
      else if(JS_IsUndefined(value))result=TARGET_UNMATCHED;
      else if(JS_IsString(value)){
        const char *text=package_text(r,value);char *expanded=text?substitute(r,text,match):NULL;if(text)JS_FreeCString(c,text);
        if(!expanded)result=TARGET_ERROR;
        else if(strncmp(expanded,"./",2)){
          int url=imports?qaplet_node_url_can_parse(r,expanded):0;
          if(url<0)result=TARGET_ERROR;
          else if(!imports||expanded[0]=='/'||!strncmp(expanded,"../",3)||url){fail(r,"ERR_INVALID_PACKAGE_TARGET",0);result=TARGET_INVALID;}
          else {*out=expanded;expanded=NULL;result=TARGET_REDIRECT;}
        }else if(segment_bad(expanded+2)||(match&&segment_bad(match))){fail(r,"ERR_INVALID_PACKAGE_TARGET",0);result=TARGET_INVALID;}
        else if(encoded_path_separator(expanded)){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);result=TARGET_ERROR;}
        else {*out=target_url(r,dir,expanded,require);result=*out?TARGET_RESOLVED:TARGET_ERROR;}
        drop(r,expanded);
      }else if(JS_IsObject(value)){
        target_frame *f=alloc(r,sizeof(*f));if(!f)result=TARGET_ERROR;
        else {f->value=JS_DupValue(c,value);f->last=JS_UNDEFINED;f->array=JS_IsArray(c,value);f->previous=frames;
          if(f->array){JSValue length=own(c,value,"length");int bad=JS_ToUint32(c,&f->count,length);JS_FreeValue(c,length);
            if(bad)result=TARGET_ERROR;else if(f->count){JS_FreeValue(c,value);value=JS_GetPropertyUint32(c,f->value,f->index++);if(JS_IsException(value))result=TARGET_ERROR;else {frames=f;enter=1;continue;}}else result=TARGET_NULL;
          }else if(JS_GetOwnPropertyNames(c,&f->keys,&f->count,value,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY))result=TARGET_ERROR;
          else {result=TARGET_UNMATCHED;for(uint32_t i=0;i<f->count;++i){if(!active(r)){result=TARGET_ERROR;break;}const char *key=package_key(r,f->keys[i].atom);if(!key){result=TARGET_ERROR;break;}
              int numeric=*key!=0&&!(key[0]=='0'&&key[1]);uint64_t n=0;for(const char *q=key;*q;++q){if(!isdigit((unsigned char)*q)||n>4294967294ULL/10){numeric=0;break;}n=n*10+(*q-'0');}if(n>4294967294ULL)numeric=0;JS_FreeCString(c,key);if(numeric){fail(r,"ERR_INVALID_PACKAGE_CONFIG",0);result=TARGET_ERROR;break;}}
            if(result==TARGET_UNMATCHED){JSValue next=JS_UNDEFINED;int found=next_condition(r,f,require,&next);if(found>0){JS_FreeValue(c,value);value=next;frames=f;enter=1;continue;}result=found<0?TARGET_ERROR:TARGET_UNMATCHED;}
          }frame_free(r,f);
        }
      }else {fail(r,"ERR_INVALID_PACKAGE_TARGET",0);result=TARGET_INVALID;}
      JS_FreeValue(c,value);value=JS_UNDEFINED;
    }
    if(!frames)return result;
    target_frame *f=frames;
    if(f->array&&(result==TARGET_UNMATCHED||result==TARGET_NULL||result==TARGET_INVALID)){
      if(result==TARGET_INVALID){JS_FreeValue(c,f->last);f->last=JS_GetException(c);}
      else if(result==TARGET_NULL){JS_FreeValue(c,f->last);f->last=JS_UNDEFINED;}
      if(f->index<f->count){value=JS_GetPropertyUint32(c,f->value,f->index++);if(!JS_IsException(value)){enter=1;continue;}result=TARGET_ERROR;}
      else if(!JS_IsUndefined(f->last)){JS_Throw(c,f->last);f->last=JS_UNDEFINED;result=TARGET_INVALID;}else result=TARGET_NULL;
    }else if(!f->array&&result==TARGET_UNMATCHED){int found=next_condition(r,f,require,&value);if(found>0){enter=1;continue;}result=found<0?TARGET_ERROR:TARGET_UNMATCHED;}
    frames=f->previous;frame_free(r,f);
  }
}
static target_result mapping(qaplet_runtime *r,const char *dir,JSValueConst value,const char *key,int imports,int require,char **out) {
  JSContext *c=r->context;
  if(!imports&&(!JS_IsObject(value)||JS_IsArray(c,value)))return !strcmp(key,".")?target(r,dir,value,NULL,0,require,out):TARGET_UNMATCHED;
  if(!JS_IsObject(value)||JS_IsArray(c,value))return TARGET_UNMATCHED;
  JSPropertyEnum *keys=NULL;uint32_t count=0;if(JS_GetOwnPropertyNames(c,&keys,&count,value,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY))return TARGET_ERROR;
  int dots=0,conditions=0;target_result result=TARGET_UNMATCHED;uint32_t selected=UINT32_MAX;size_t best_prefix=0,best_length=0;char *match=NULL;
  for(uint32_t i=0;!imports&&i<count;++i){if(!active(r)){result=TARGET_ERROR;break;}
    const char *s=package_key(r,keys[i].atom);if(!s){result=TARGET_ERROR;break;}
    if(*s=='.')dots=1;else conditions=1;JS_FreeCString(c,s);}
  if(result==TARGET_UNMATCHED&&!imports&&dots&&conditions){fail(r,"ERR_INVALID_PACKAGE_CONFIG",0);result=TARGET_ERROR;}
  if(result==TARGET_UNMATCHED&&!imports&&!dots){result=!strcmp(key,".")?target(r,dir,value,NULL,0,require,out):TARGET_UNMATCHED;goto done;}
  for(uint32_t i=0;result==TARGET_UNMATCHED&&i<count;++i){if(!active(r)){result=TARGET_ERROR;break;}
    const char *s=package_key(r,keys[i].atom);if(!s){result=TARGET_ERROR;break;}
    const char *star=strchr(s,'*');size_t n=strlen(s),k=strlen(key);
    if(!strcmp(s,key)&&!star){selected=i;drop(r,match);match=NULL;JS_FreeCString(c,s);break;}
    if(star&&!strchr(star+1,'*')){size_t prefix=(size_t)(star-s),tail=n-prefix-1;
      if(k>=n&&!memcmp(s,key,prefix)&&!memcmp(star+1,key+k-tail,tail)&&(prefix>best_prefix||(prefix==best_prefix&&n>best_length))) {
        size_t m=k-prefix-tail;char *next=alloc(r,m+1);if(next){memcpy(next,key+prefix,m);next[m]=0;drop(r,match);match=next;selected=i;best_prefix=prefix;best_length=n;}else result=TARGET_ERROR;
      }}JS_FreeCString(c,s);
  }
  if(result==TARGET_UNMATCHED&&selected!=UINT32_MAX){JSValue branch=JS_GetProperty(c,value,keys[selected].atom);result=JS_IsException(branch)?TARGET_ERROR:target(r,dir,branch,match,imports,require,out);JS_FreeValue(c,branch);}
 done:drop(r,match);for(uint32_t i=0;i<count;++i)JS_FreeAtom(c,keys[i].atom);js_free(c,keys);return result;
}
static JSValue scope(qaplet_runtime *r,const char *parent,char **dir) {
  char *p=directory(r,parent);if(!p)return JS_EXCEPTION;
  while(1){const char *last=strrchr(p,'/');if(last&&!strcmp(last+1,"node_modules"))break;
    int present=0;JSValue json=config(r,p,&present);if(JS_IsException(json)){drop(r,p);return json;}
    if(present){*dir=p;return json;}JS_FreeValue(r->context,json);
    if(root_path(p))break;char *next=directory(r,p);drop(r,p);p=next;if(!p)return JS_EXCEPTION;
  }drop(r,p);return JS_UNDEFINED;
}
static JSValue origin_filename(qaplet_runtime *r,const char *origin,int namespaced) {
  JSContext *c=r->context;JSValue display=qaplet_node_filename(r,origin);if(!IsWindows()||!namespaced||JS_IsException(display))return display;
  const char *p=JS_ToCString(c,display);JS_FreeValue(c,display);if(!p)return JS_EXCEPTION;size_t n=strlen(p);int unc=n>1&&p[0]=='\\'&&p[1]=='\\';
  char *text=js_malloc(c,n+9);if(!text){JS_FreeCString(c,p);return JS_EXCEPTION;}
  if(unc){memcpy(text,"\\\\?\\UNC\\",8);memcpy(text+8,p+2,n-1);}else {memcpy(text,"\\\\?\\",4);memcpy(text+4,p,n+1);}
  JS_FreeCString(c,p);JSValue value=JS_NewString(c,text);js_free(c,text);return value;
}
static char *finish(qaplet_runtime *r,char *out,int require,const char *origin,int namespaced) {
  if(!out)return NULL;if(!strncmp(out,"node:",5)){if(!require)return out;drop(r,out);fail(r,"ERR_INVALID_URL_SCHEME",1);return NULL;}
  char *path=qaplet_module_is_url(r,out)?qaplet_node_url_path(r,out):copy(r,out);
  if(!path){drop(r,out);return NULL;}int k=kind(r,path);drop(r,path);if(k==1)return out;
  if(k>=0){fail(r,require?"MODULE_NOT_FOUND":k==2?"ERR_UNSUPPORTED_DIR_IMPORT":"ERR_MODULE_NOT_FOUND",0);
    if(require){JSValue e=JS_GetException(r->context);if(origin)JS_DefinePropertyValueStr(r->context,e,"path",origin_filename(r,origin,namespaced),JS_PROP_C_W_E);JS_Throw(r->context,e);}
    else {JSValue e=JS_GetException(r->context),url;
      if(qaplet_module_is_url(r,out))url=JS_NewString(r->context,out);
      else {JSValue display=qaplet_node_filename(r,out);const char *native=JS_IsException(display)?NULL:JS_ToCString(r->context,display);JS_FreeValue(r->context,display);JSValue u=native?qaplet_node_module_url(r,native,NULL,QAPLET_URL_FROM_PATH):JS_EXCEPTION;if(native)JS_FreeCString(r->context,native);url=JS_IsException(u)?JS_UNDEFINED:JS_GetPropertyStr(r->context,u,"href");JS_FreeValue(r->context,u);}
      JS_DefinePropertyValueStr(r->context,e,"url",url,JS_PROP_C_W_E);JS_Throw(r->context,e);}}
  drop(r,out);return NULL;
}
static char *resolve_exports(qaplet_runtime *r,const char *dir,JSValueConst exports,const char *key,int require,int external,int namespaced) {
  char *out=NULL;
  target_result result=mapping(r,dir,exports,key,0,require,&out);
  if(result==TARGET_UNMATCHED||result==TARGET_NULL)fail(r,"ERR_PACKAGE_PATH_NOT_EXPORTED",0);
  if(target_failed(result)){drop(r,out);return NULL;}
  return external?out:finish(r,out,require,dir,namespaced);
}
static char *resolve_once(qaplet_runtime *r,const char *name,const char *parent,int require,int external,int local_only,int skip_local,int directory_only,qaplet_package_lookup *lookup,char **redirect_parent) {
  if(!active(r))return NULL;
  if(external&&name[0]=='#'){fail(r,require?"MODULE_NOT_FOUND":"ERR_MODULE_NOT_FOUND",0);return NULL;}
  JSContext *c=r->context;int registered=0;const char *builtin=qaplet_node_builtin(name,strlen(name),&registered);
  if(builtin||!strncmp(name,"node:",5))return copy(r,builtin?builtin:name);
  char *scope_dir=NULL;JSValue json=skip_local?JS_UNDEFINED:scope(r,parent,&scope_dir);if(JS_IsException(json))return NULL;char *out=NULL;
  qaplet_cjs_request_kind request_kind=qaplet_node_cjs_request(name);
  if(require&&!external&&request_kind!=QAPLET_CJS_BARE){
    if(local_only){lookup->status=QAPLET_PACKAGE_UNHANDLED;goto done;}lookup->legacy_search=1;
    char *dir=request_kind==QAPLET_CJS_RELATIVE?directory(r,parent):NULL;
    char *path=dir?join(r,dir,name):request_kind==QAPLET_CJS_ABSOLUTE?copy(r,name):NULL;
    drop(r,dir);
    out=path?search(r,path,name,directory_only):NULL;drop(r,path);if(!out&&active(r))lookup->status=QAPLET_PACKAGE_MISSING;goto done;
  }
  if(name[0]=='#'&&!external&&!skip_local) {
    if(!name[1]||name[1]=='/'){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}
    JSValue imports=own(c,json,"imports");target_result result=JS_IsException(imports)?TARGET_ERROR:scope_dir?mapping(r,scope_dir,imports,name,1,require,&out):TARGET_UNMATCHED;JS_FreeValue(c,imports);
    if(result==TARGET_UNMATCHED||result==TARGET_NULL)fail(r,"ERR_PACKAGE_IMPORT_NOT_DEFINED",1);if(target_failed(result)){drop(r,out);out=NULL;}else if(result==TARGET_REDIRECT){*redirect_parent=join(r,scope_dir,"package.json");if(!*redirect_parent){drop(r,out);out=NULL;}}else if(out){char *origin=join(r,scope_dir,"package.json");if(origin)out=finish(r,out,require,origin,1);else {drop(r,out);out=NULL;}drop(r,origin);}goto done;
  }
  size_t package_length=strcspn(name,"/");if(name[0]=='@'){const char *first=strchr(name,'/');if(!first||!first[1]){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}const char *second=strchr(first+1,'/');package_length=second?(size_t)(second-name):strlen(name);}
  int commonjs_search=require&&!external;
  size_t validation_length=commonjs_search?strlen(name):package_length;
  if(!package_length||name[0]=='.'||memchr(name,'\\',validation_length)||memchr(name,':',validation_length)||(!commonjs_search&&memchr(name,'%',package_length))){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}
  char *package=alloc(r,package_length+1);if(!package)goto done;memcpy(package,name,package_length);package[package_length]=0;
  const char *sub=name+package_length;char *key=*sub?join(r,".",sub+1):copy(r,".");if(!key){drop(r,package);goto done;}
  JSValue own_name=own(c,json,"name"),exports=own(c,json,"exports");int self=0;
  if(JS_IsString(own_name)&&!JS_IsUndefined(exports)&&!JS_IsNull(exports)){const char *n=package_text(r,own_name);if(n){self=!strcmp(n,package);JS_FreeCString(c,n);}}
  JS_FreeValue(c,own_name);
  if(self)out=resolve_exports(r,scope_dir,exports,key,require,external,1);
  JS_FreeValue(c,exports);
  if(!self&&local_only&&active(r))lookup->status=QAPLET_PACKAGE_UNHANDLED;
  if(!self&&!local_only){char *dir=directory(r,parent);
    while(dir){
      if(!active(r))break;
      const char *last=strrchr(dir,'/');
      char *modules=last&&!strcmp(last+1,"node_modules")?NULL:join(r,dir,"node_modules");
      char *candidate=modules?join(r,modules,package):NULL;drop(r,modules);
      int decisive=0;
      if(candidate){
        int candidate_kind=kind(r,candidate),present=0;
        JSValue pkg=candidate_kind==2?config(r,candidate,&present):JS_UNDEFINED;
        JSValue exp=JS_IsException(pkg)?JS_EXCEPTION:own(c,pkg,"exports");
        if(!JS_IsUndefined(exp)&&!JS_IsNull(exp)){
          decisive=1;
          if(!JS_IsException(exp))out=resolve_exports(r,candidate,exp,key,require,external,0);
        }else if(commonjs_search&&active(r)){
          if(*sub){
            char *path=join(r,candidate,sub+1);
            if(path)out=search(r,path,name,directory_only);
            drop(r,path);
          }else{
            out=file(r,candidate);
            if(!out&&candidate_kind==2&&active(r))out=legacy(r,candidate,pkg,name);
          }
          if(out)lookup->legacy_search=1;
        }else if(candidate_kind==2&&active(r)){
          decisive=1;
          if(*sub){
            char *path=target_url(r,candidate,key,require);
            if(path)out=external?path:finish(r,path,0,NULL,0);
          }else{
            out=legacy(r,candidate,pkg,NULL);
            if(!out&&active(r))fail(r,require?"MODULE_NOT_FOUND":"ERR_MODULE_NOT_FOUND",0);
          }
        }
        JS_FreeValue(c,exp);JS_FreeValue(c,pkg);drop(r,candidate);
      }
      if(out||decisive||!active(r))break;
      if(root_path(dir)){
        if(commonjs_search)lookup->status=QAPLET_PACKAGE_MISSING;
        else fail(r,require?"MODULE_NOT_FOUND":"ERR_MODULE_NOT_FOUND",0);
        break;
      }
      char *next=directory(r,dir);drop(r,dir);dir=next;
    }drop(r,dir);
  }drop(r,key);drop(r,package);
 done:JS_FreeValue(c,json);drop(r,scope_dir);return out;
}
typedef struct redirect_frame {struct redirect_frame *next;size_t size;char *name,*parent;} redirect_frame;
static qaplet_package_lookup resolve_request(qaplet_runtime *r,const char *name,const char *parent,int require,int local_only,int skip_local) {
  qaplet_package_lookup lookup={.status=QAPLET_PACKAGE_FAILED};
  redirect_frame *seen=NULL;char *request=NULL,*base=copy(r,parent),*out=NULL,*origin=NULL;int external=0;
  qaplet_cjs_request_kind request_kind=qaplet_node_cjs_request(name);
  /* Absolute Windows conversion and lexical normalization can erase the final
   * slash or dot segment before the file-versus-directory decision. */
  int directory_only=require&&directory_request(name);
  if(require&&IsWindows()&&request_kind==QAPLET_CJS_ABSOLUTE){
    JSContext *c=r->context;JSValue url=qaplet_node_module_url(r,name,NULL,QAPLET_URL_FROM_PATH),href=JS_IsException(url)?JS_EXCEPTION:JS_GetPropertyStr(c,url,"href");JS_FreeValue(c,url);
    const char *text=JS_IsException(href)?NULL:JS_ToCString(c,href);JS_FreeValue(c,href);if(text){request=qaplet_node_url_path(r,text);JS_FreeCString(c,text);}
  }else {request=copy(r,name);if(require&&IsWindows()&&request&&request_kind==QAPLET_CJS_RELATIVE)for(char *p=request;*p;++p)if(*p=='\\')*p='/';}
  while(request&&base){
    int cycle=0;for(redirect_frame *f=seen;f;f=f->next){if(!active(r)){cycle=-1;break;}if(!strcmp(f->name,request)&&!strcmp(f->parent,base)){cycle=1;break;}}
    if(cycle){if(cycle>0)JS_ThrowRangeError(r->context,"Package imports cycle");break;}
    size_t x=strlen(request)+1,y=strlen(base)+1,size=sizeof(redirect_frame)+x+y;redirect_frame *f=alloc(r,size);if(!f)break;
    f->size=size;f->name=(char *)(f+1);f->parent=f->name+x;memcpy(f->name,request,x);memcpy(f->parent,base,y);f->next=seen;seen=f;
    char *next_parent=NULL;out=resolve_once(r,request,base,require,external,local_only&&!external,skip_local&&!external,directory_only,&lookup,&next_parent);
    if(!next_parent){if(external&&out)out=finish(r,out,require,origin,1);break;}
    if(!origin)origin=copy(r,next_parent);external=1;lookup.legacy_search=0;drop(r,request);drop(r,base);request=out;out=NULL;base=next_parent;
  }
  drop(r,request);drop(r,base);drop(r,origin);while(seen){redirect_frame *f=seen;seen=f->next;qaplet_native_free(r,f,f->size);}
  if(out){
    if(active(r)){lookup.status=QAPLET_PACKAGE_FOUND;lookup.path=out;}
    else drop(r,out);
  }
  return lookup;
}
qaplet_package_lookup qaplet_node_package_resolve(qaplet_runtime *r,const char *name,const char *parent,int require){return resolve_request(r,name,parent,require,0,0);}
qaplet_package_lookup qaplet_node_package_local(qaplet_runtime *r,const char *name,const char *parent){return resolve_request(r,name,parent,1,1,0);}
qaplet_package_lookup qaplet_node_package_search(qaplet_runtime *r,const char *name,const char *parent){return resolve_request(r,name,parent,1,0,1);}
static int append_lookup_path(qaplet_runtime *r,JSValueConst result,uint32_t index,const char *path) {
  JSValue value=qaplet_node_filename(r,path);
  if(JS_IsException(value))return -1;
  return JS_DefinePropertyValueUint32(r->context,result,index,value,JS_PROP_C_W_E);
}
JSValue qaplet_node_lookup_paths(qaplet_runtime *r,const char *name,const char *parent) {
  int registered=0;if(qaplet_node_builtin(name,strlen(name),&registered)||!strncmp(name,"node:",5))return JS_NULL;
  JSContext *c=r->context;JSValue result=JS_NewArray(c);if(JS_IsException(result))return result;
  char *dir=directory(r,parent);uint32_t index=0;
  if(!dir)goto failed;
  if(qaplet_node_cjs_request(name)==QAPLET_CJS_RELATIVE){
    if(append_lookup_path(r,result,0,dir)<0)goto failed;
    drop(r,dir);return result;
  }
  while(dir){const char *last=strrchr(dir,'/');if(!last||strcmp(last+1,"node_modules")){char *p=join(r,dir,"node_modules");if(!p)goto failed;int code=append_lookup_path(r,result,index++,p);drop(r,p);if(code<0)goto failed;}
    if(root_path(dir))break;char *next=directory(r,dir);drop(r,dir);dir=next;if(!dir)goto failed;
  }drop(r,dir);return result;
 failed:drop(r,dir);JS_FreeValue(c,result);return JS_EXCEPTION;
}
