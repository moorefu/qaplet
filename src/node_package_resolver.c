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
  r->node_package_not_found=!strcmp(code,"MODULE_NOT_FOUND");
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
  size_t x=strlen(a),y=strlen(b);if(x>r->node.limits.path_bytes || y>r->node.limits.path_bytes-x || x+y+1>r->node.limits.path_bytes){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
  char *p=alloc(r,x+y+2);if(!p)return NULL;memcpy(p,a,x);p[x]='/';memcpy(p+x+1,b,y+1);return p;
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
static int kind(qaplet_runtime *r,const char *path) {
  if(!active(r))return -1;struct stat st;if(stat(path,&st))return 0;
  return S_ISREG(st.st_mode)?1:S_ISDIR(st.st_mode)?2:0;
}
static char *file(qaplet_runtime *r,const char *path,int extensions) {
  int k=kind(r,path);if(k<0)return NULL;if(k==1)return copy(r,path);
  const char *ext[]={".js",".json",".node"};
  for(unsigned i=0;extensions&&i<3;++i){size_t x=strlen(path),y=strlen(ext[i]);
    if(x+y>r->node.limits.path_bytes){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}
    char *p=alloc(r,x+y+1);if(!p)return NULL;memcpy(p,path,x);memcpy(p+x,ext[i],y+1);
    k=kind(r,p);if(k==1)return p;drop(r,p);if(k<0)return NULL;}
  return NULL;
}
static char *index_file(qaplet_runtime *r,const char *path) {
  char *p=join(r,path,"index");if(!p)return NULL;char *out=file(r,p,1);drop(r,p);return out;
}
static char *legacy(qaplet_runtime *r,const char *dir,JSValueConst json) {
  JSContext *c=r->context;JSValue main=own(c,json,"main");char *result=NULL;
  if(JS_IsException(main))return NULL;
  if(JS_IsString(main)) {const char *s=JS_ToCString(c,main);if(!s){JS_FreeValue(c,main);return NULL;}
    if(*s){char *p=join(r,dir,s);if(p){result=file(r,p,1);if(!result&&active(r))result=index_file(r,p);drop(r,p);}}
    JS_FreeCString(c,s);}
  JS_FreeValue(c,main);if(!result&&active(r))result=index_file(r,dir);return result;
}
static char *search(qaplet_runtime *r,const char *path) {
  char *out=file(r,path,1);if(out||!active(r))return out;
  if(kind(r,path)!=2)return NULL;
  int present=0;JSValue json=config(r,path,&present);if(JS_IsException(json))return NULL;
  out=legacy(r,path,json);JS_FreeValue(r->context,json);return out;
}
static int relative(const char *s){return !strcmp(s,".")||!strcmp(s,"..")||!strncmp(s,"./",2)||!strncmp(s,"../",3);}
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
static int encoded_separator(const char *s){for(;*s;++s)if(*s=='%'&&s[1]&&s[2]&&((s[1]=='2'&&tolower((unsigned char)s[2])=='f')||(s[1]=='5'&&tolower((unsigned char)s[2])=='c')))return 1;return 0;}
static char *substitute(qaplet_runtime *r,const char *target,const char *match) {
  size_t length=0,m=strlen(match);for(const char *p=target;*p;++p){size_t n=*p=='*'?m:1;if(n>r->node.limits.path_bytes-length){fail(r,"ERR_QAPLET_LIMIT",0);return NULL;}length+=n;}
  char *out=alloc(r,length+1);if(!out)return NULL;char *at=out;
  for(const char *p=target;*p;++p)if(*p=='*'){memcpy(at,match,m);at+=m;}else *at++=*p;*at=0;return out;
}
static char *resolve(qaplet_runtime *,const char *,const char *,int,unsigned);
static int target(qaplet_runtime *r,const char *dir,JSValueConst value,const char *match,int imports,int require,unsigned depth,char **out) {
  if(!active(r))return -1;if(depth>64)return fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);
  JSContext *c=r->context;
  if(JS_IsNull(value)||JS_IsUndefined(value))return 0;
  if(JS_IsString(value)){
    const char *s=JS_ToCString(c,value);if(!s)return -1;
    char *expanded=substitute(r,s,match?match:"");JS_FreeCString(c,s);if(!expanded)return -1;
    int result=1;
    if(strncmp(expanded,"./",2)) {
      if(!imports||expanded[0]=='/'||relative(expanded)||!strncmp(expanded,"../",3)||!strncmp(expanded,"file:",5)) {fail(r,"ERR_INVALID_PACKAGE_TARGET",0);result=-2;}
      else {char *parent=join(r,dir,"package.json");if(parent){*out=resolve(r,expanded,parent,require,depth+1);drop(r,parent);}result=*out?1:-1;}
    } else if(segment_bad(expanded+2)||(match&&segment_bad(match))) {fail(r,"ERR_INVALID_PACKAGE_TARGET",0);result=-2;}
    else if(encoded_separator(expanded)){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);result=-1;}
    else {*out=join(r,dir,expanded+2);if(!*out)result=-1;}
    drop(r,expanded);return result;
  }
  if(JS_IsArray(c,value)) {
    JSValue length=own(c,value,"length");uint32_t n=0;int code=JS_ToUint32(c,&n,length);JS_FreeValue(c,length);if(code)return -1;
    JSValue last=JS_UNDEFINED;int result=0;
    for(uint32_t i=0;i<n;++i){if(!active(r)){result=-1;break;}
      JSValue branch=JS_GetPropertyUint32(c,value,i);if(JS_IsException(branch)){result=-1;break;}
      result=target(r,dir,branch,match,imports,require,depth+1,out);JS_FreeValue(c,branch);
      if(result==1||result==-1)break;
      JS_FreeValue(c,last);last=result==-2?JS_GetException(c):JS_UNDEFINED;
    }
    if(result==-2&&!JS_IsUndefined(last)){JS_Throw(c,last);return -2;}JS_FreeValue(c,last);return result==1||result==-1?result:0;
  }
  if(JS_IsObject(value)) {
    JSPropertyEnum *keys=NULL;uint32_t count=0;if(JS_GetOwnPropertyNames(c,&keys,&count,value,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY))return -1;
    int result=0;
    for(uint32_t i=0;i<count;++i){const char *key=JS_AtomToCString(c,keys[i].atom);if(!key){result=-1;break;}
      int numeric=*key!=0;for(const char *p=key;*p;++p)if(!isdigit((unsigned char)*p))numeric=0;
      JS_FreeCString(c,key);if(numeric){result=fail(r,"ERR_INVALID_PACKAGE_CONFIG",0);break;}}
    for(uint32_t i=0;!result&&i<count;++i){if(!active(r)){result=-1;break;}const char *key=JS_AtomToCString(c,keys[i].atom);if(!key){result=-1;break;}
      int selected=!strcmp(key,"default")||!strcmp(key,"node")||!strcmp(key,"module-sync")||!strcmp(key,require?"require":"import");
      JS_FreeCString(c,key);if(!selected)continue;
      JSValue branch=JS_GetProperty(c,value,keys[i].atom);if(JS_IsException(branch)){result=-1;break;}
      result=target(r,dir,branch,match,imports,require,depth+1,out);JS_FreeValue(c,branch);
    }
    for(uint32_t i=0;i<count;++i)JS_FreeAtom(c,keys[i].atom);js_free(c,keys);return result;
  }
  fail(r,"ERR_INVALID_PACKAGE_TARGET",0);return -2;
}
static int mapping(qaplet_runtime *r,const char *dir,JSValueConst value,const char *key,int imports,int require,unsigned depth,char **out) {
  JSContext *c=r->context;
  if(!imports&&(!JS_IsObject(value)||JS_IsArray(c,value)))return !strcmp(key,".")?target(r,dir,value,NULL,0,require,depth,out):0;
  if(!JS_IsObject(value)||JS_IsArray(c,value))return 0;
  JSPropertyEnum *keys=NULL;uint32_t count=0;if(JS_GetOwnPropertyNames(c,&keys,&count,value,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY))return -1;
  int dots=0,conditions=0,result=0;uint32_t selected=UINT32_MAX;size_t best_prefix=0,best_length=0;char *match=NULL;
  for(uint32_t i=0;i<count;++i){const char *s=JS_AtomToCString(c,keys[i].atom);if(!s){result=-1;break;}
    if(*s=='.')dots=1;else conditions=1;JS_FreeCString(c,s);}
  if(!result&&!imports&&dots&&conditions)result=fail(r,"ERR_INVALID_PACKAGE_CONFIG",0);
  if(!result&&!imports&&!dots){result=!strcmp(key,".")?target(r,dir,value,NULL,0,require,depth,out):0;goto done;}
  for(uint32_t i=0;!result&&i<count;++i){if(!active(r)){result=-1;break;}
    const char *s=JS_AtomToCString(c,keys[i].atom);if(!s){result=-1;break;}
    const char *star=strchr(s,'*');size_t n=strlen(s),k=strlen(key);
    if(!strcmp(s,key)&&!star){selected=i;drop(r,match);match=NULL;JS_FreeCString(c,s);break;}
    if(star&&!strchr(star+1,'*')){size_t prefix=(size_t)(star-s),tail=n-prefix-1;
      if(k>=prefix+tail&&!memcmp(s,key,prefix)&&!memcmp(star+1,key+k-tail,tail)&&(prefix>best_prefix||(prefix==best_prefix&&n>best_length))) {
        size_t m=k-prefix-tail;char *next=alloc(r,m+1);if(next){memcpy(next,key+prefix,m);next[m]=0;drop(r,match);match=next;selected=i;best_prefix=prefix;best_length=n;}else result=-1;
      }}JS_FreeCString(c,s);
  }
  if(!result&&selected!=UINT32_MAX){JSValue branch=JS_GetProperty(c,value,keys[selected].atom);result=JS_IsException(branch)?-1:target(r,dir,branch,match,imports,require,depth,out);JS_FreeValue(c,branch);}
 done:drop(r,match);for(uint32_t i=0;i<count;++i)JS_FreeAtom(c,keys[i].atom);js_free(c,keys);return result;
}
static JSValue scope(qaplet_runtime *r,const char *parent,char **dir) {
  char *p=directory(r,parent);if(!p)return JS_EXCEPTION;
  while(1){const char *last=strrchr(p,'/');if(last&&!strcmp(last+1,"node_modules"))break;
    int present=0;JSValue json=config(r,p,&present);if(JS_IsException(json)){drop(r,p);return json;}
    if(present){*dir=p;return json;}JS_FreeValue(r->context,json);
    if(!strcmp(p,"/"))break;char *next=directory(r,p);drop(r,p);p=next;if(!p)return JS_EXCEPTION;
  }drop(r,p);return JS_UNDEFINED;
}
static char *finish(qaplet_runtime *r,char *out,int require) {
  if(!out)return NULL;int k=kind(r,out);if(k==1||!strncmp(out,"node:",5))return out;
  drop(r,out);if(k<0)return NULL;fail(r,require?"MODULE_NOT_FOUND":k==2?"ERR_UNSUPPORTED_DIR_IMPORT":"ERR_MODULE_NOT_FOUND",0);return NULL;
}
static char *resolve(qaplet_runtime *r,const char *name,const char *parent,int require,unsigned depth) {
  if(!active(r))return NULL;if(depth>64){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);return NULL;}
  JSContext *c=r->context;int registered=0;const char *builtin=qaplet_node_builtin(name,strlen(name),&registered);
  if(builtin||!strncmp(name,"node:",5))return copy(r,builtin?builtin:name);
  if(require&&(relative(name)||name[0]=='/')){char *dir=directory(r,parent),*path=name[0]=='/'?copy(r,name):dir?join(r,dir,name):NULL;drop(r,dir);
    char *out=path?search(r,path):NULL;drop(r,path);if(!out&&active(r))fail(r,"MODULE_NOT_FOUND",0);return out;}
  char *scope_dir=NULL;JSValue json=scope(r,parent,&scope_dir);if(JS_IsException(json))return NULL;char *out=NULL;
  if(name[0]=='#') {
    if(!name[1]||name[1]=='/'){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}
    JSValue imports=own(c,json,"imports");int result=JS_IsException(imports)?-1:scope_dir?mapping(r,scope_dir,imports,name,1,require,depth+1,&out):0;JS_FreeValue(c,imports);
    if(!result)fail(r,"ERR_PACKAGE_IMPORT_NOT_DEFINED",1);if(result<0){drop(r,out);out=NULL;}else if(out)out=finish(r,out,require);goto done;
  }
  size_t package_length=strcspn(name,"/");if(name[0]=='@'){const char *first=strchr(name,'/');if(!first||!first[1]){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}const char *second=strchr(first+1,'/');package_length=second?(size_t)(second-name):strlen(name);}
  if(!package_length||name[0]=='.'||strchr(name,'\\')||strchr(name,':')||(!require&&strchr(name,'%'))){fail(r,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}
  char *package=alloc(r,package_length+1);if(!package)goto done;memcpy(package,name,package_length);package[package_length]=0;
  const char *sub=name+package_length;char *key=*sub?join(r,".",sub+1):copy(r,".");if(!key){drop(r,package);goto done;}
  JSValue own_name=own(c,json,"name"),exports=own(c,json,"exports");int self=0;
  if(JS_IsString(own_name)&&!JS_IsUndefined(exports)&&!JS_IsNull(exports)){const char *n=JS_ToCString(c,own_name);if(n){self=!strcmp(n,package);JS_FreeCString(c,n);}}
  JS_FreeValue(c,own_name);
  if(self){int result=mapping(r,scope_dir,exports,key,0,require,depth+1,&out);if(!result)fail(r,"ERR_PACKAGE_PATH_NOT_EXPORTED",0);if(result<0){drop(r,out);out=NULL;}if(out)out=finish(r,out,require);}
  JS_FreeValue(c,exports);
  if(!self){char *dir=directory(r,parent);
    while(dir){if(!active(r))break;const char *last=strrchr(dir,'/');char *modules=last&&!strcmp(last+1,"node_modules")?NULL:join(r,dir,"node_modules");char *candidate=modules?join(r,modules,package):NULL;drop(r,modules);
      if(candidate&&kind(r,candidate)==2){int present=0;JSValue pkg=config(r,candidate,&present);
        if(!JS_IsException(pkg)){JSValue exp=own(c,pkg,"exports");
          if(JS_IsException(exp)){}
          else if(!JS_IsUndefined(exp)&&!JS_IsNull(exp)){int result=mapping(r,candidate,exp,key,0,require,depth+1,&out);if(!result)fail(r,"ERR_PACKAGE_PATH_NOT_EXPORTED",0);if(result<0){drop(r,out);out=NULL;}if(out)out=finish(r,out,require);}
          else if(!*sub) {out=legacy(r,candidate,pkg);if(!out&&active(r))fail(r,require?"MODULE_NOT_FOUND":"ERR_MODULE_NOT_FOUND",0);}
          else {char *p=join(r,candidate,sub+1);if(p){out=require?search(r,p):finish(r,copy(r,p),0);drop(r,p);}if(!out&&require&&active(r))fail(r,"MODULE_NOT_FOUND",0);}
          JS_FreeValue(c,exp);JS_FreeValue(c,pkg);
        }drop(r,candidate);break;
      }drop(r,candidate);if(!strcmp(dir,"/")){fail(r,require?"MODULE_NOT_FOUND":"ERR_MODULE_NOT_FOUND",0);break;}
      char *next=directory(r,dir);drop(r,dir);dir=next;
    }drop(r,dir);
  }drop(r,key);drop(r,package);
 done:JS_FreeValue(c,json);drop(r,scope_dir);return out;
}
char *qaplet_node_package_resolve(qaplet_runtime *r,const char *name,const char *parent,int require) {r->node_package_not_found=0;return resolve(r,name,parent,require,0);}
JSValue qaplet_node_lookup_paths(qaplet_runtime *r,const char *name,const char *parent) {
  int registered=0;if(qaplet_node_builtin(name,strlen(name),&registered)||!strncmp(name,"node:",5))return JS_NULL;
  JSContext *c=r->context;JSValue result=JS_NewArray(c);if(JS_IsException(result))return result;
  char *dir=directory(r,parent);uint32_t index=0;
  if(relative(name)){if(dir)JS_SetPropertyUint32(c,result,index++,qaplet_node_filename(r,dir));drop(r,dir);return result;}
  while(dir){const char *last=strrchr(dir,'/');if(!last||strcmp(last+1,"node_modules")){char *p=join(r,dir,"node_modules");if(!p)goto failed;int code=JS_SetPropertyUint32(c,result,index++,qaplet_node_filename(r,p));drop(r,p);if(code<0)goto failed;}
    if(!strcmp(dir,"/"))break;char *next=directory(r,dir);drop(r,dir);dir=next;if(!dir)goto failed;
  }drop(r,dir);return result;
 failed:drop(r,dir);JS_FreeValue(c,result);return JS_EXCEPTION;
}
