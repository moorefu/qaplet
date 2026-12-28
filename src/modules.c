/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "runtime_internal.h"
#ifdef QAPLET_INSTALLER
#include "installer.h"
#endif
#include "node_checkpoints.h"
#include "cjs.h"
#ifdef QAPLET_M4_TLS
#include "network.h"
#endif
#include "node_module_store.h"
#include "node_process.h"
#include "node_native_path.h"
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#include "libc/dce.h"

struct qaplet_module {
  char *url, *source;
  size_t source_length;
  JSValue compiled, failure;
  qaplet_code code;
  int main,cjs_main_esm,json,json_cjs_bridge,cjs_facade;
  enum { MODULE_FAILURE_NONE, MODULE_FAILURE_PARSE, MODULE_FAILURE_LOAD, MODULE_FAILURE_LINK, MODULE_FAILURE_EVAL } failure_stage;
  qaplet_module *next;
};
struct qaplet_module_alias {
  /* parent distinguishes fixed import-profile logical selections from URL aliases.
   * The two strings are separate fields, so legal punctuation cannot collide. */
  char *url, *parent;
  qaplet_module *module;
  qaplet_module_alias *next;
};
static int module_room(qaplet_runtime *,size_t);
static qaplet_module *node_file_error(qaplet_runtime *,qaplet_code,const char *,int);
static char *node_property_string(qaplet_runtime *,JSValueConst,const char *);

/* Registry/identity storage is SDK storage. Retained source bytes have their
 * separate cache ledger. Every retained engine value is an owned reference. */
void *qaplet_native_alloc_locked(qaplet_runtime *runtime, size_t size) {
  if (!size) return NULL; /* A zero-size request is not an allocation refusal. */
  void *value = NULL;
  if (size <= runtime->snapshot.limits.native_storage_bytes - runtime->snapshot.native_current_bytes)
    value = calloc(1, size);
  if (value) {
    runtime->snapshot.native_current_bytes += size;
    if (runtime->snapshot.native_current_bytes > runtime->snapshot.native_peak_bytes)
      runtime->snapshot.native_peak_bytes = runtime->snapshot.native_current_bytes;
  } else {
    qaplet_record_termination_locked(runtime, QAPLET_MEMORY_LIMIT);
  }
  return value;
}
void *qaplet_native_alloc(qaplet_runtime *runtime, size_t size) {
  if (!size) return NULL;
  pthread_mutex_lock(&runtime->mutex);
  void *value=qaplet_native_alloc_locked(runtime,size);
  pthread_mutex_unlock(&runtime->mutex);
  return value;
}

void qaplet_native_free(qaplet_runtime *runtime, void *value, size_t size) {
  if (!value) return;
  free(value);
  pthread_mutex_lock(&runtime->mutex);
  runtime->snapshot.native_current_bytes -= size;
  pthread_mutex_unlock(&runtime->mutex);
}


qaplet_code qaplet_source_reserve(qaplet_runtime *r) {
  if(!r->node_enabled)return QAPLET_OK;
  pthread_mutex_lock(&r->mutex);
  qaplet_code code=r->snapshot.termination_reason;
  if(!code && r->snapshot.lifecycle!=QAPLET_OPEN)code=QAPLET_BAD_STATE;
  if(!code && !qaplet_native_handles_room_locked(r,1))code=QAPLET_RESOURCE_LIMIT;
  if(!code)++r->native_reserved_handles;
  pthread_mutex_unlock(&r->mutex);
  return code;
}
void qaplet_source_open_complete(qaplet_runtime *r,int opened) {
  if(!r->node_enabled)return;
  pthread_mutex_lock(&r->mutex);
  --r->native_reserved_handles;
  if(opened){++r->native_handles;if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;}
  pthread_mutex_unlock(&r->mutex);
}

/* Consume the reader's one FILE/fd exactly once. A failed close leaves its
 * ownership uncertain: transfer the actual handle to the uncertainty ledger
 * and preserve the first cleanup failure instead of claiming quiescence. */
int qaplet_source_close(qaplet_runtime *r,int fd,FILE *file) {
  errno=0;
  int result=file ? fclose(file) : close(fd),error=result ? (errno ? errno : EIO) : 0;
  if(r->node_enabled) {
    pthread_mutex_lock(&r->mutex);--r->native_handles;
    if(error){++r->native_uncertain_handles;if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}}
    pthread_mutex_unlock(&r->mutex);
  }
  return error;
}


static char *native_string(qaplet_runtime *runtime, const char *value) {
  size_t size = strlen(value) + 1;
  if(runtime->node_enabled && runtime->execution_active && !module_room(runtime,size))return NULL;
  char *copy = qaplet_native_alloc(runtime, size);
  if (copy) memcpy(copy, value, size);
  return copy;
}

static JSValue module_throw(qaplet_runtime *runtime, qaplet_code code) {
  qaplet_code termination = qaplet_execution_check(runtime);
  if (termination) code = termination;
  if(runtime->node_enabled && (code==QAPLET_RESOURCE_LIMIT || code==QAPLET_MODULE_LIMIT || code==QAPLET_SOURCE_TOO_LARGE))
    JS_ThrowRangeError(runtime->context,"Qaplet resource limit");
  else JS_ThrowTypeError(runtime->context, "%s", code == QAPLET_MODULE_RESOLVE ? "Module resolution failed" :
      code == QAPLET_MODULE_LIMIT ? "Module count limit" : code == QAPLET_SOURCE_TOO_LARGE ?
      "Module source limit" : code == QAPLET_UNSUPPORTED ? "Unsupported module request" : "Module loading failed");
  JSValue error = JS_GetException(runtime->context);
  if(runtime->node_enabled && (code==QAPLET_RESOURCE_LIMIT || code==QAPLET_MODULE_LIMIT || code==QAPLET_SOURCE_TOO_LARGE || code==QAPLET_UNSUPPORTED))
    JS_DefinePropertyValueStr(runtime->context,error,"code",JS_NewString(runtime->context,code==QAPLET_UNSUPPORTED ? "ERR_QAPLET_UNSUPPORTED" : "ERR_QAPLET_LIMIT"),JS_PROP_C_W_E);
  JS_FreeValue(runtime->context, runtime->module_exception);
  runtime->module_exception = JS_DupValue(runtime->context, error);
  runtime->module_exception_code = code;
  return JS_Throw(runtime->context, error);
}

qaplet_code qaplet_module_exception_code(qaplet_runtime *runtime, JSValueConst error) {
  if (!JS_IsUndefined(runtime->module_exception) && JS_SameValue(runtime->context, runtime->module_exception, error))
    return runtime->module_exception_code;
  for (qaplet_module *entry = runtime->modules; entry; entry = entry->next)
    if (entry->code && JS_SameValue(runtime->context, entry->failure, error)) return entry->code;
  return QAPLET_JS_EXCEPTION;
}

static int hex(unsigned char value) {
  if (value >= '0' && value <= '9') return value - '0';
  if (value >= 'A' && value <= 'F') return value - 'A' + 10;
  if (value >= 'a' && value <= 'f') return value - 'a' + 10;
  return -1;
}

/* Only local absolute file URLs are accepted. Encoded separators/NUL and URL
 * components are rejected before handing the native path to the filesystem. */
static char *url_path(qaplet_runtime *runtime, const char *url) {
  if(runtime->node_enabled) {
    JSContext *c=runtime->context;JSValue object=qaplet_node_module_url(runtime,url,NULL,QAPLET_URL_RESOLVE);
    if(JS_IsException(object))return NULL;
    JSValue invalid=JS_GetPropertyStr(c,object,"invalid");int bad=JS_ToBool(c,invalid);JS_FreeValue(c,invalid);
    if(bad){JS_FreeValue(c,object);node_file_error(runtime,QAPLET_MODULE_RESOLVE,"ERR_INVALID_MODULE_SPECIFIER",1);return NULL;}
    char *copy=node_property_string(runtime,object,"path");JS_FreeValue(c,object);
    if(copy && IsWindows()) {
      if(isalpha((unsigned char)copy[0]) && copy[1]==':'){char drive=copy[0];copy[0]='/';copy[1]=toupper((unsigned char)drive);}
      for(char *p=copy;*p;++p)if(*p=='\\')*p='/';
    }
    return copy;
  }
  if (strncmp(url, "file:///", 8) || url[8] == '/' || (!runtime->node_enabled && (strchr(url, '?') || strchr(url, '#')))) return NULL;
  size_t length = runtime->node_enabled ? strcspn(url+7,"?#") : strlen(url + 7);
  if(runtime->node_enabled && !module_room(runtime,length+1))return NULL;
  char *path = qaplet_native_alloc(runtime, length + 1);
  if (!path) return NULL;
  size_t output = 0;
  for (size_t i = 7; i<length+7; ++i) {
    unsigned char value = url[i];
    if (value == '%') {
      int a = hex(url[i + 1]), b = url[i + 1] ? hex(url[i + 2]) : -1;
      if (a < 0 || b < 0) goto invalid;
      value = a * 16 + b;
      i += 2;
      if (!value || value == '/' || value == '\\') goto invalid;
    }
    if (value == '\\') goto invalid;
    path[output++] = value;
  }
  path[output] = 0;
  if (!qaplet_utf8_valid(path, output)) goto invalid;
  /* Cosmopolitan's native Windows drive syntax is /C/path. */
  if (IsWindows() && output >= 4 && path[0] == '/' && isalpha((unsigned char)path[1]) &&
      path[2] == ':' && path[3] == '/') {
    path[1] = toupper((unsigned char)path[1]);
    memmove(path + 2, path + 3, output - 2);
  }
  char *copy = native_string(runtime, path);
  qaplet_native_free(runtime, path, length + 1);
  return copy;
invalid:
  qaplet_native_free(runtime, path, length + 1);
  return NULL;
}
char *qaplet_node_url_path(qaplet_runtime *runtime,const char *url) {
  char *path=url_path(runtime,url);
  if(!path&&!qaplet_execution_check(runtime)) {
    JSValue error=JS_GetException(runtime->context);qaplet_code code=qaplet_module_exception_code(runtime,error);
    if(code==QAPLET_JS_EXCEPTION)code=QAPLET_MODULE_RESOLVE;
    JS_FreeValue(runtime->context,runtime->module_exception);runtime->module_exception=JS_DupValue(runtime->context,error);runtime->module_exception_code=code;JS_Throw(runtime->context,error);
  }
  return path;
}

static char *path_url(qaplet_runtime *runtime, const char *path) {
  if(runtime->node_enabled) {
    char *display=NULL;
    if(!runtime->module_provider) {
      qaplet_code code=qaplet_node_process_display_path(runtime,path,&display);
      if(code){module_throw(runtime,code);return NULL;}
    }
    JSContext *c=runtime->context;JSValue object=qaplet_node_module_url(runtime,display?display:path,NULL,QAPLET_URL_FROM_PATH);
    if(display)qaplet_native_free(runtime,display,strlen(display)+1);
    if(JS_IsException(object))return NULL;
    JSValue value=JS_GetPropertyStr(c,object,"href");JS_FreeValue(c,object);size_t length;
    const char *text=JS_IsException(value) ? NULL : JS_ToCStringLen(c,&length,value);char *copy=NULL;
    if(text && module_room(runtime,length+1))copy=native_string(runtime,text);
    if(text)JS_FreeCString(c,text);JS_FreeValue(c,value);return copy;
  }
  size_t length = strlen(path);
  /* On Windows, getcwd and realpath can omit libc's default drive. Encode
   * that drive in both request aliases and canonical identities. /zip/ is
   * Cosmopolitan's embedded filesystem, never redirect it to a disk. */
  int embedded = !strncmp(path, "/zip", 4) && (!path[4] || path[4] == '/');
  int implicit = node_implicit_drive(path) && !embedded;
  size_t overhead = implicit ? 11 : 10;
  if (length > (SIZE_MAX - overhead) / 3) return NULL;
  size_t capacity = length * 3 + overhead;
  if(runtime->node_enabled && !module_room(runtime,capacity))return NULL;
  char *url = qaplet_native_alloc(runtime, capacity);
  if (!url) return NULL;
  memcpy(url, "file://", 7);
  size_t output = 7;
  if (implicit) {
    url[output++] = '/';
    url[output++] = toupper((unsigned char)__getcosmosdrive());
    url[output++] = ':';
  }
  const char digits[] = "0123456789ABCDEF";
  for (size_t i = 0; i < length; ++i) {
    unsigned char value = path[i];
    if ((value < 128 && isalnum(value)) || value == '/' || value == '-' || value == '.' || value == '_' || value == '~')
      url[output++] = value;
    else {
      url[output++] = '%'; url[output++] = digits[value >> 4]; url[output++] = digits[value & 15];
    }
    if (IsWindows() && i == 1 && path[0] == '/' && isalpha(value) && path[2] == '/') {
      url[output - 1] = toupper(value);
      url[output++] = ':';
    }
  }
  url[output] = 0;
  char *copy = native_string(runtime, url);
  qaplet_native_free(runtime, url, capacity);
  return copy;
}

/* Preserve dot components for realpath: collapsing link/../ lexically would
 * change filesystem meaning. Successful request spellings are frozen aliases. */
static char *absolute_path(qaplet_runtime *runtime, const char *base, const char *name) {
  size_t base_length = strlen(base), name_length = strlen(name);
  if (base_length > SIZE_MAX - name_length - 2) return NULL;
  size_t capacity = base_length + name_length + 2;
  if(runtime->node_enabled && !module_room(runtime,capacity))return NULL;
  char *joined = qaplet_native_alloc(runtime, capacity);
  if (!joined) return NULL;
  if (name[0] == '/') memcpy(joined, name, name_length + 1);
  else snprintf(joined, capacity, "%s/%s", base, name);
  if (IsWindows())
    for (size_t i = 0; joined[i]; ++i) if (joined[i] == '\\') joined[i] = '/';
  char *copy = native_string(runtime, joined);
  qaplet_native_free(runtime, joined, capacity);
  return copy;
}

static int supported_path(const char *path) {
  const char *name = strrchr(path, '/');
  const char *dot = strrchr(name ? name + 1 : path, '.');
  if (!dot) return 1;
  return IsWindows() ? !strcasecmp(dot, ".js") || !strcasecmp(dot, ".mjs") :
      !strcmp(dot, ".js") || !strcmp(dot, ".mjs");
}

static qaplet_module *find_module(qaplet_runtime *runtime, const char *url) {
  for (qaplet_module *entry = runtime->modules; entry; entry = entry->next)
    if (!strcmp(entry->url, url)) return entry;
  return NULL;
}

static int module_room(qaplet_runtime *r,size_t bytes) {
  pthread_mutex_lock(&r->mutex);int ok=bytes<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  pthread_mutex_unlock(&r->mutex);
  if(!ok)module_throw(r,QAPLET_RESOURCE_LIMIT);return ok;
}
static qaplet_module *node_file_error(qaplet_runtime *r,qaplet_code code,const char *name,int type) {
  JSValue error;
  if(type){JS_ThrowTypeError(r->context,"Invalid ESM request");error=JS_GetException(r->context);}
  else {error=JS_NewError(r->context);if(!JS_IsException(error))JS_DefinePropertyValueStr(r->context,error,"message",JS_NewString(r->context,"ESM request failed"),JS_PROP_C_W_E);}
  JS_DefinePropertyValueStr(r->context,error,"code",JS_NewString(r->context,name),JS_PROP_C_W_E);
  JS_FreeValue(r->context,r->module_exception);r->module_exception=JS_DupValue(r->context,error);r->module_exception_code=code;
  JS_Throw(r->context,error);return NULL;
}
static int node_import_attributes(qaplet_runtime *r,JSValueConst attributes,int json) {
  JSContext *context=r->context;
  int type_json=0;
  const char *error=NULL;
  if(!JS_IsUndefined(attributes)) {
    JSPropertyEnum *properties;
    uint32_t count;
    if(JS_GetOwnPropertyNames(context,&properties,&count,attributes,JS_GPN_STRING_MASK|JS_GPN_ENUM_ONLY)<0)return -1;
    JS_FreePropertyEnum(context,properties,count);
    if(count==1) {
      JSValue type=JS_GetPropertyStr(context,attributes,"type");
      if(JS_IsException(type))return -1;
      if(JS_IsString(type)) {
        size_t length;
        const char *name=JS_ToCStringLen(context,&length,type);
        if(name){type_json=length==4 && !memcmp(name,"json",4);JS_FreeCString(context,name);}
        else {JS_FreeValue(context,type);return -1;}
      }
      JS_FreeValue(context,type);
    }
    if(count && !type_json)error="ERR_IMPORT_ATTRIBUTE_UNSUPPORTED";
  }
  if(!error && json!=type_json)error=json ? "ERR_IMPORT_ATTRIBUTE_MISSING" : "ERR_IMPORT_ATTRIBUTE_TYPE_INCOMPATIBLE";
  if(!error)return 0;
  node_file_error(r,QAPLET_MODULE_LOAD,error,1);
  return -1;
}
static void node_error_url(qaplet_runtime *r,const char *url) {
  JSValue error=JS_GetException(r->context);
  JS_DefinePropertyValueStr(r->context,error,"url",JS_NewString(r->context,url),JS_PROP_C_W_E);
  JS_Throw(r->context,error);
}
static char *node_property_string(qaplet_runtime *r,JSValueConst object,const char *key) {
  JSValue value=JS_GetPropertyStr(r->context,object,key);size_t length;
  const char *text=JS_IsException(value) ? NULL : JS_ToCStringLen(r->context,&length,value);
  char *copy=NULL;
  if(text) {
    if(memchr(text,0,length) && !strcmp(key,"path")) {
      char *prefix=native_string(r,text);
      if(prefix) {
        if(IsWindows()){if(isalpha((unsigned char)prefix[0])&&prefix[1]==':'){char drive=prefix[0];prefix[0]='/';prefix[1]=toupper((unsigned char)drive);}for(char *p=prefix;*p;++p)if(*p=='\\')*p='/';}
        struct stat status;int exists=!qaplet_module_stat(r,prefix,&status),directory=exists&&S_ISDIR(status.st_mode);qaplet_native_free(r,prefix,strlen(prefix)+1);
        node_file_error(r,QAPLET_MODULE_RESOLVE,exists?(directory?"ERR_UNSUPPORTED_DIR_IMPORT":"ERR_INVALID_ARG_VALUE"):"ERR_MODULE_NOT_FOUND",exists&&!directory);
        if(!exists||directory){JSValue href=JS_GetPropertyStr(r->context,object,"href");const char *url=JS_ToCString(r->context,href);if(url){node_error_url(r,url);JS_FreeCString(r->context,url);}JS_FreeValue(r->context,href);}
      }
    }
    else if(memchr(text,0,length) || !qaplet_utf8_valid(text,length))node_file_error(r,QAPLET_MODULE_RESOLVE,"ERR_INVALID_MODULE_SPECIFIER",1);
    else if(module_room(r,length+1))copy=native_string(r,text);
  }
  if(text)JS_FreeCString(r->context,text);JS_FreeValue(r->context,value);return copy;
}
static size_t node_alias_bytes(const qaplet_module_alias *alias) {
  return sizeof(*alias)+strlen(alias->url)+1+(alias->parent?strlen(alias->parent)+1:0);
}
static void node_alias_free(qaplet_runtime *r,qaplet_module_alias *alias) {
  if(!alias)return;
  if(alias->url)qaplet_native_free(r,alias->url,strlen(alias->url)+1);
  if(alias->parent)qaplet_native_free(r,alias->parent,strlen(alias->parent)+1);
  qaplet_native_free(r,alias,sizeof(*alias));
}
static void node_alias_publish(qaplet_runtime *r,qaplet_module_alias *alias,qaplet_module *entry) {
  alias->module=entry;alias->next=r->module_aliases;r->module_aliases=alias;
  pthread_mutex_lock(&r->mutex);++r->node_module_alias_count;r->node_module_alias_bytes+=node_alias_bytes(alias);
  qaplet_node_resolver_snapshot_locked(r);pthread_mutex_unlock(&r->mutex);
}
static int node_package_specifier(qaplet_runtime *r,const char *name) {
  if(name[0]=='#')return 1;
  if(name[0]=='/'||!strncmp(name,"./",2)||!strncmp(name,"../",3))return 0;
  if(!strchr(name,':'))return 1;
  int url=qaplet_node_url_can_parse(r,name);
  return url<0?url:!url;
}
static int node_oversized_literal_component(qaplet_runtime *r,const char *name,const char *base) {
  if(!base || strncmp(base,"file:///",8) || strncmp(name,"./",2))return 0;
  const char *component=name+2;
  size_t length=strlen(component);
  /* Unreserved ASCII survives URL serialization and native decoding byte for
   * byte. A registered plain local file URL supplies the directory verbatim. */
  if(length<=2 || length<=r->node.limits.path_bytes || strpbrk(base,"%?#"))return 0;
  if(IsWindows() && (!isalpha((unsigned char)base[8]) || base[9]!=':' || base[10]!='/'))return 0;
  return strspn(component,"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")==length &&
      find_module(r,base)!=NULL;
}
static qaplet_module *resolve_node_file(qaplet_runtime *r,const char *base,const char *name,int root,JSValueConst attributes) {
  JSContext *c=r->context;JSValue normalized=JS_UNDEFINED;
  char *input=NULL,*request=NULL,*path=NULL,*suffix=NULL,*url=NULL;char *real=NULL;
  qaplet_module *entry=NULL;qaplet_module_alias *logical=NULL;size_t logical_bytes=0;
  if(root && strncmp(name,"file:",5)) {
    if(IsWindows() && isalpha((unsigned char)name[0]) && name[1]==':') {
      input=native_string(r,name);
      if(input){for(size_t i=0;input[i];++i)if(input[i]=='\\')input[i]='/';input[0]='/';input[1]=toupper((unsigned char)name[0]);}
    } else input=absolute_path(r,r->initial_cwd,name);
    if(input){char *absolute=path_url(r,input);qaplet_native_free(r,input,strlen(input)+1);input=absolute;}
    if(!input)goto done;
    normalized=qaplet_node_module_url(r,input,NULL,QAPLET_URL_RESOLVE);
  } else {
    int package=root?0:node_package_specifier(r,name);
    if(package<0)goto done;
    if(package) {
      uint64_t scanned=0;
      for(qaplet_module_alias *a=r->module_aliases;a;a=a->next){
        if(!(scanned++&255)&&qaplet_execution_check(r)){module_throw(r,qaplet_execution_check(r));goto done;}
        if(a->parent&&!strcmp(a->parent,base)&&!strcmp(a->url,name)){
          if(!node_import_attributes(r,attributes,a->module->json))entry=a->module;
          goto done;
        }
      }
      logical_bytes=sizeof(*logical)+strlen(base)+strlen(name)+2;
      if(!module_room(r,logical_bytes))goto done;
      logical=qaplet_native_alloc(r,sizeof(*logical));if(!logical)goto done;
      logical->parent=native_string(r,base);logical->url=native_string(r,name);
      if(!logical->parent||!logical->url)goto done;
      char *parent=qaplet_node_url_path(r,base);if(!parent)goto done;
      qaplet_package_lookup lookup=qaplet_node_package_resolve(r,name,parent,0);
      qaplet_native_free(r,parent,strlen(parent)+1);char *selected=lookup.path;if(!selected)goto done;
      if(!strncmp(selected,"node:",5)){
        qaplet_module *builtin=find_module(r,selected);qaplet_node_realpath_release(r,selected);
        if(!builtin){node_file_error(r,QAPLET_UNSUPPORTED,"ERR_QAPLET_UNSUPPORTED",1);goto done;}
        if(node_import_attributes(r,attributes,0))goto done;
        entry=builtin;goto remember;
      }
      input=qaplet_module_is_url(r,selected)?native_string(r,selected):path_url(r,selected);qaplet_node_realpath_release(r,selected);if(!input)goto done;
      normalized=qaplet_node_module_url(r,input,NULL,QAPLET_URL_RESOLVE);
    } else if(!root && node_oversized_literal_component(r,name,base)) {
      qaplet_code code=qaplet_execution_check(r);
      if(code){module_throw(r,code);goto done;}
      normalized=qaplet_node_module_url(r,name+2,base,QAPLET_URL_PATH_LIMIT);
    } else normalized=qaplet_node_module_url(r,name,base,QAPLET_URL_RESOLVE);
  }
  if(JS_IsException(normalized)) {
    JSValue error=JS_GetException(c);qaplet_code failure=qaplet_module_exception_code(r,error);if(failure==QAPLET_JS_EXCEPTION)failure=QAPLET_MODULE_RESOLVE;JS_FreeValue(c,r->module_exception);
    r->module_exception=JS_DupValue(c,error);r->module_exception_code=failure;JS_Throw(c,error);goto done;
  }
  JSValue protocol=JS_GetPropertyStr(c,normalized,"protocol");const char *scheme=JS_ToCString(c,protocol);
  int local=scheme && !strcmp(scheme,qaplet_module_scheme(r));if(scheme)JS_FreeCString(c,scheme);JS_FreeValue(c,protocol);
  if(!local){node_file_error(r,QAPLET_UNSUPPORTED,"ERR_UNSUPPORTED_ESM_URL_SCHEME",0);goto done;}
  JSValue invalid=JS_GetPropertyStr(c,normalized,"invalid");int invalid_path=JS_ToBool(c,invalid);JS_FreeValue(c,invalid);
  if(invalid_path){node_file_error(r,QAPLET_MODULE_RESOLVE,"ERR_INVALID_MODULE_SPECIFIER",1);goto done;}
  request=node_property_string(r,normalized,"href");path=node_property_string(r,normalized,"path");suffix=node_property_string(r,normalized,"suffix");
  if(!request || !path || !suffix)goto done;
  if(strlen(path)>r->node.limits.path_bytes){module_throw(r,QAPLET_RESOURCE_LIMIT);goto done;}
  if(IsWindows() && isalpha((unsigned char)path[0]) && path[1]==':') {
    char drive=path[0];path[0]='/';path[1]=toupper((unsigned char)drive);for(size_t i=2;path[i];++i)if(path[i]=='\\')path[i]='/';
  }
  uint64_t scanned=0;
  for(qaplet_module_alias *a=r->module_aliases;a;a=a->next){
    if(!(scanned++&255)&&qaplet_execution_check(r)){module_throw(r,qaplet_execution_check(r));goto done;}
    if(!a->parent&&!strcmp(a->url,request)){
      if(!root&&node_import_attributes(r,attributes,a->module->json))goto done;
      entry=a->module;goto remember;
    }
  }
  int real_error=0;qaplet_code canonical_code=qaplet_node_realpath(r,path,&real,&real_error);
  if(canonical_code)goto done;
  if(!real){node_file_error(r,QAPLET_MODULE_RESOLVE,"ERR_MODULE_NOT_FOUND",0);node_error_url(r,request);goto done;}
  if(strlen(real)>r->node.limits.path_bytes){module_throw(r,QAPLET_RESOURCE_LIMIT);goto done;}
  struct stat status;
  if(qaplet_module_stat(r,real,&status)){node_file_error(r,QAPLET_MODULE_RESOLVE,"ERR_MODULE_NOT_FOUND",0);node_error_url(r,request);goto done;}
  if(S_ISDIR(status.st_mode)){node_file_error(r,QAPLET_MODULE_RESOLVE,"ERR_UNSUPPORTED_DIR_IMPORT",0);node_error_url(r,request);goto done;}
  const char *extension=qaplet_node_file_extension(real);
  int json=extension && !strcmp(extension,".json");
  if(!json && qaplet_node_check_esm_extension(r,real))goto done;
  if(!root && node_import_attributes(r,attributes,json))goto done;
  char *canonical=path_url(r,real);if(!canonical)goto done;
  size_t canonical_length=strlen(canonical),suffix_length=strlen(suffix),bytes=canonical_length+suffix_length+1;
  if(!module_room(r,bytes)){qaplet_native_free(r,canonical,canonical_length+1);goto done;}
  url=qaplet_native_alloc(r,bytes);if(url){memcpy(url,canonical,canonical_length);memcpy(url+canonical_length,suffix,suffix_length+1);}
  qaplet_native_free(r,canonical,canonical_length+1);if(!url)goto done;
  entry=find_module(r,url);
  size_t alias_bytes=sizeof(qaplet_module_alias)+strlen(request)+1;
  if(1+(logical!=NULL)>r->node_resource_limits.resolver_entries-r->node_module_alias_count-r->cjs_resolver_entries ||
     alias_bytes+logical_bytes>r->node_resource_limits.resolver_bytes-r->node_module_alias_bytes-r->cjs_resolver_bytes ||
     !module_room(r,alias_bytes+(entry ? 0 : sizeof(*entry)))){module_throw(r,QAPLET_RESOURCE_LIMIT);entry=NULL;goto done;}
  if(!entry) {
    if(r->snapshot.module_count>=r->snapshot.limits.module_count){module_throw(r,QAPLET_MODULE_LIMIT);goto done;}
    entry=qaplet_native_alloc(r,sizeof(*entry));if(!entry)goto done;
    entry->url=url;url=NULL;entry->compiled=entry->failure=JS_UNDEFINED;entry->main=root;
    entry->json=json;entry->json_cjs_bridge=json && !suffix_length;
    entry->next=r->modules;r->modules=entry;pthread_mutex_lock(&r->mutex);++r->snapshot.module_count;pthread_mutex_unlock(&r->mutex);
  }
  qaplet_module_alias *alias=qaplet_native_alloc(r,sizeof(*alias));if(!alias){entry=NULL;goto done;}
  alias->url=request;request=NULL;node_alias_publish(r,alias,entry);
remember:
  if(logical){
    if(r->node_module_alias_count+r->cjs_resolver_entries>=r->node_resource_limits.resolver_entries ||
       logical_bytes>r->node_resource_limits.resolver_bytes-r->node_module_alias_bytes-r->cjs_resolver_bytes){module_throw(r,QAPLET_RESOURCE_LIMIT);entry=NULL;goto done;}
    node_alias_publish(r,logical,entry);logical=NULL;
  }
done:
  node_alias_free(r,logical);
  JS_FreeValue(c,normalized);qaplet_node_realpath_release(r,real);
  if(input)qaplet_native_free(r,input,strlen(input)+1);
  if(request)qaplet_native_free(r,request,strlen(request)+1);
  if(path)qaplet_native_free(r,path,strlen(path)+1);
  if(suffix)qaplet_native_free(r,suffix,strlen(suffix)+1);
  if(url)qaplet_native_free(r,url,strlen(url)+1);
  return entry;
}

static qaplet_module *resolve(qaplet_runtime *runtime, const char *base, const char *name, int root, JSValueConst attributes) {
  char *path = NULL, *directory = NULL;
  qaplet_code code = QAPLET_MODULE_RESOLVE;
  if(runtime->node_enabled && !root){
    int registered=0;const char *canonical=qaplet_node_builtin(name,strlen(name),&registered);
    if(canonical || !strncmp(name,"node:",5)){
      if(registered){qaplet_module *entry=find_module(runtime,canonical);if(entry)return node_import_attributes(runtime,attributes,0) ? NULL : entry;}
      module_throw(runtime,QAPLET_UNSUPPORTED);return NULL;
    }
  }
  /* Registered host and declared builtin names are not file URLs. */
  if (!root && (!strncmp(name, "host:", 5) || !strcmp(name, "qaplet:events") || !strcmp(name, "qaplet:runtime") ||
#ifdef QAPLET_INSTALLER
      (runtime->node_enabled && installer_index(name) >= 0) ||
#endif
#ifdef QAPLET_M4_TLS
      (runtime->node_enabled && !strcmp(name, "qaplet:desktop")) ||
#endif
      (runtime->m2_enabled && (!strcmp(name, "qaplet:timers") || !strcmp(name, "qaplet:work") || !strcmp(name,"qaplet:process") || !strcmp(name,"qaplet:stdio"))))) {
    qaplet_module *entry = find_module(runtime, name);
    if (entry) {
      if(runtime->node_enabled && !JS_IsUndefined(attributes)){module_throw(runtime,QAPLET_UNSUPPORTED);return NULL;}
      return entry;
    }
    module_throw(runtime, QAPLET_MODULE_RESOLVE);
    return NULL;
  }
  /* Refuse URL components and encoded separators before looking for native
   * files which may coincidentally have those literal spellings. */
  if(runtime->node_enabled)return resolve_node_file(runtime,base,name,root,attributes);
  if (strchr(name, '?') || strchr(name, '#')) { module_throw(runtime, code); return NULL; }
  for (size_t i = 0; name[i]; ++i) {
    if (name[i] == '%' && name[i + 1] && name[i + 2]) {
      int a = hex(name[i + 1]), b = hex(name[i + 2]);
      int decoded = a >= 0 && b >= 0 ? a * 16 + b : -1;
      if (decoded == 0 || decoded == '/' || decoded == '\\') {
        module_throw(runtime, code); return NULL;
      }
    }
  }
  if (!strncmp(name, "file:", 5)) path = url_path(runtime, name);
  else if (root) {
    if (IsWindows() && isalpha((unsigned char)name[0]) && name[1] == ':' && (name[2] == '/' || name[2] == '\\')) {
      char *native = native_string(runtime, name);
      if (native) {
        native[0] = '/'; native[1] = toupper((unsigned char)name[0]);
        path = absolute_path(runtime, runtime->initial_cwd, native);
        qaplet_native_free(runtime, native, strlen(name) + 1);
      }
    } else if (!strchr(name, ':') && strncmp(name, "//", 2) && strncmp(name, "\\\\", 2))
      path = absolute_path(runtime, runtime->initial_cwd, name);
    else if (strchr(name, ':') && strncmp(name, "//", 2) && strncmp(name, "\\\\", 2)) code = QAPLET_UNSUPPORTED;
  } else if (!strncmp(name, "./", 2) || !strncmp(name, "../", 3)) {
    directory = url_path(runtime, base);
    if (directory) {
      char *slash = strrchr(directory, '/');
      if (slash) *slash = 0;
      path = absolute_path(runtime, directory, name);
      if (slash) *slash = '/';
    }
  } else code = QAPLET_UNSUPPORTED;
  if (directory) qaplet_native_free(runtime, directory, strlen(directory) + 1);
  if (!path) { module_throw(runtime, code); return NULL; }
  if(runtime->node_enabled && strlen(path)>runtime->node.limits.path_bytes){code=QAPLET_RESOURCE_LIMIT;goto failed;}
  if (!supported_path(path)) { code = QAPLET_UNSUPPORTED; goto failed; }
  char *alias_url = path_url(runtime, path);
  if (!alias_url) goto failed;
  qaplet_module *canonical = find_module(runtime, alias_url);
  if (canonical) {
    qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1);
    qaplet_native_free(runtime, path, strlen(path) + 1);
    if (canonical->code && !root) { JS_Throw(runtime->context, JS_DupValue(runtime->context, canonical->failure)); return NULL; }
    return canonical;
  }
  for (qaplet_module_alias *alias = runtime->module_aliases; alias; alias = alias->next) {
    if (!alias->parent && !strcmp(alias->url, alias_url)) {
      qaplet_module *entry = alias->module;
      qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1);
      qaplet_native_free(runtime, path, strlen(path) + 1);
      if (entry->code && !root) { JS_Throw(runtime->context, JS_DupValue(runtime->context, entry->failure)); return NULL; }
      return entry;
    }
  }
  char *real = realpath(path, NULL);
  qaplet_native_free(runtime, path, strlen(path) + 1);
  path = NULL;
  if (!real) { qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1); goto failed; }
  if(runtime->node_enabled && strlen(real)>runtime->node.limits.path_bytes){
    free(real);qaplet_native_free(runtime,alias_url,strlen(alias_url)+1);code=QAPLET_RESOURCE_LIMIT;goto failed;
  }
  if (!supported_path(real)) {
    free(real); qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1);
    code = QAPLET_UNSUPPORTED; goto failed;
  }
  char *url = path_url(runtime, real);
  free(real);
  if (!url) { qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1); goto failed; }
  qaplet_module *entry = find_module(runtime, url);
  if (!entry) {
    if (runtime->snapshot.module_count >= runtime->snapshot.limits.module_count) {
      code = QAPLET_MODULE_LIMIT;
      qaplet_native_free(runtime, url, strlen(url) + 1);
      qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1);
      goto failed;
    }
    entry = qaplet_native_alloc(runtime, sizeof(*entry));
    if (!entry) { qaplet_native_free(runtime, url, strlen(url) + 1); qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1); goto failed; }
    entry->url = url;
    entry->compiled = entry->failure = JS_UNDEFINED;
    entry->main = root;
    entry->next = runtime->modules;
    runtime->modules = entry;
    pthread_mutex_lock(&runtime->mutex);
    ++runtime->snapshot.module_count;
    pthread_mutex_unlock(&runtime->mutex);
  } else qaplet_native_free(runtime, url, strlen(url) + 1);
  qaplet_module_alias *alias = qaplet_native_alloc(runtime, sizeof(*alias));
  if (!alias) { qaplet_native_free(runtime, alias_url, strlen(alias_url) + 1); goto failed; }
  alias->url = alias_url; alias->module = entry;
  alias->next = runtime->module_aliases; runtime->module_aliases = alias;
  if (entry->code && !root) { JS_Throw(runtime->context, JS_DupValue(runtime->context, entry->failure)); return NULL; }
  return entry;
failed:
  if (path) qaplet_native_free(runtime, path, strlen(path) + 1);
  module_throw(runtime, code);
  return NULL;
}

static void save_failure(qaplet_runtime *runtime, qaplet_module *entry, JSValueConst exception) {
  entry->code = qaplet_module_exception_code(runtime, exception);
  JS_FreeValue(runtime->context, entry->failure);
  entry->failure = JS_DupValue(runtime->context, exception);
}

static int snapshot_cjs_export(qaplet_runtime *runtime, JSModuleDef *module,
                               JSValueConst exports, JSAtom atom) {
  JSContext *context=runtime->context;
  JSValue object=JS_ToObject(context,exports);
  int own=JS_IsException(object) ? -1 : JS_GetOwnProperty(context,NULL,object,atom);
  JS_FreeValue(context,object);
  JSValue value=own>0 ? JS_GetProperty(context,exports,atom) : JS_UNDEFINED;
  if(own<0||qaplet_execution_check(runtime)){JS_FreeValue(context,value);return -1;}
  if(JS_IsException(value)) {
    JS_FreeValue(context,JS_GetException(context));
    value=JS_UNDEFINED;
  }
  return JS_SetModuleExportAtom(context,module,atom,value);
}

static int cjs_export_slots(qaplet_runtime *runtime, JSModuleDef *module,
                            JSValueConst names, JSValueConst *exports) {
  JSContext *context=runtime->context;
  JSValue length=JS_GetPropertyStr(context,names,"length");
  uint32_t count=0;
  int result=JS_IsException(length) ? -1 : JS_ToUint32(context,&count,length);
  JS_FreeValue(context,length);
  if(result<0||!count)return result;

  JSAtom default_name=JS_NewAtom(context,"default");
  if(default_name==JS_ATOM_NULL)return -1;
  JSAtom module_exports_name=JS_NewAtom(context,"module.exports");
  if(module_exports_name==JS_ATOM_NULL)result=-1;
  for(uint32_t i=0;result>=0&&i<count;++i) {
    if((i&255)==0&&qaplet_execution_check(runtime)) {
      result=-1;
      break;
    }
    JSValue name=JS_GetPropertyUint32(context,names,i);
    JSAtom atom=JS_IsException(name) ? JS_ATOM_NULL : JS_ValueToAtom(context,name);
    JS_FreeValue(context,name);
    if(atom==JS_ATOM_NULL) {
      result=-1;
      break;
    }
    if(atom!=default_name&&atom!=module_exports_name) {
      result=exports ? snapshot_cjs_export(runtime,module,*exports,atom) :
                       JS_AddModuleExportAtom(context,module,atom);
    }
    JS_FreeAtom(context,atom);
  }
  JS_FreeAtom(context,module_exports_name);
  JS_FreeAtom(context,default_name);
  return result;
}

static int initialize_cjs_facade(JSContext *context, JSModuleDef *module) {
  qaplet_runtime *runtime=JS_GetContextOpaque(context);
  JSAtom name=JS_GetModuleName(context,module);
  const char *url=JS_AtomToCString(context,name);
  JS_FreeAtom(context,name);
  if(!url)return -1;
  qaplet_module *entry=find_module(runtime,url);
  char *path=entry ? url_path(runtime,url) : NULL;
  JS_FreeCString(context,url);
  if(!path)return -1;
  JSValue exports=qaplet_cjs_import(runtime,path);
  if(JS_IsException(exports))return -1;
  JSValue names=JS_GetModulePrivateValue(context,module);
  int result=cjs_export_slots(runtime,module,names,&exports);
  JS_FreeValue(context,names);
  if(result>=0)result=JS_SetModuleExport(context,module,"default",JS_DupValue(context,exports));
  if(result>=0)result=JS_SetModuleExport(context,module,"module.exports",JS_DupValue(context,exports));
  JS_FreeValue(context,exports);
  if(result>=0)result=JS_SetModulePrivateValue(context,module,JS_UNDEFINED);
  return result;
}

static JSModuleDef *compile_cjs_facade(qaplet_runtime *runtime,qaplet_module *entry,const char *path) {
  JSContext *context=runtime->context;
  char *source=entry->source;
  size_t length=entry->source_length;
  entry->source=NULL;
  entry->source_length=0;
  JSValue names=qaplet_cjs_preparse(runtime,path,source,length);
  if(JS_IsException(names))return NULL;
  JSModuleDef *module=JS_NewCModule(context,entry->url,initialize_cjs_facade);
  if(!module||JS_AddModuleExport(context,module,"default")<0||
     JS_AddModuleExport(context,module,"module.exports")<0||
     cjs_export_slots(runtime,module,names,NULL)<0) {
    JS_FreeValue(context,names);
    return NULL;
  }
  JS_SetModulePrivateValue(context,module,names);
  return module;
}

static void retire_module_source(qaplet_runtime *runtime,qaplet_module *entry) {
  free(entry->source);entry->source=NULL;
  pthread_mutex_lock(&runtime->mutex);
  runtime->snapshot.source_cache_bytes-=entry->source_length;
  pthread_mutex_unlock(&runtime->mutex);
  entry->source_length=0;
}

static int initialize_json_module(JSContext *context,JSModuleDef *module) {
  JSValue value=JS_GetModulePrivateValue(context,module);
  JS_SetModulePrivateValue(context,module,JS_UNDEFINED);
  return JS_SetModuleExport(context,module,"default",value);
}

static int compile_module(qaplet_runtime *runtime, qaplet_module *entry) {
  JSContext *context=runtime->context;
  char *source_path=NULL;
  JSValue json_value=JS_UNDEFINED;
  int json_cached=0;
  if(runtime->node_enabled && entry->code && entry->failure_stage<=MODULE_FAILURE_LOAD) {
    entry->code=QAPLET_OK;JS_FreeValue(runtime->context,entry->failure);entry->failure=JS_UNDEFINED;
  }
  if (entry->code) { JS_Throw(runtime->context, JS_DupValue(runtime->context, entry->failure)); return -1; }
  if (!JS_IsUndefined(entry->compiled)) return 0;
  if (!strncmp(entry->url, "host:", 5) || (!strncmp(entry->url, "qaplet:", 7) &&
      strncmp(entry->url, "qaplet://", 9)) || (runtime->node_enabled && !strncmp(entry->url,"node:",5))) {
    JSModuleDef *module =
#ifdef QAPLET_INSTALLER
        runtime->node_enabled && installer_index(entry->url) >= 0 ? installer_load(runtime, entry->url) :
#endif
#ifdef QAPLET_M4_TLS
        !strcmp(entry->url, "qaplet:desktop") ? network_load(runtime, entry->url) :
#endif
        !strncmp(entry->url,"node:",5) ? qaplet_node_builtin_load(runtime,entry->url) : !strcmp(entry->url, "qaplet:events") ?
        qaplet_events_load(runtime) : !strcmp(entry->url, "qaplet:runtime") ?
        qaplet_runtime_load(runtime) : !strcmp(entry->url, "qaplet:timers") ?
        qaplet_timers_load(runtime) : !strcmp(entry->url, "qaplet:work") ?
        qaplet_work_load(runtime) : !strcmp(entry->url,"qaplet:process") ? qaplet_process_load(runtime) : !strcmp(entry->url,"qaplet:stdio") ? qaplet_stdio_load(runtime) : qaplet_host_load(runtime, entry->url);
    if (!module) goto failure;
    entry->compiled = JS_DupValue(runtime->context, JS_MKPTR(JS_TAG_MODULE, module));
    return 0;
  }
  if(entry->json) {
    source_path=url_path(runtime,entry->url);
    if(!source_path)goto failure;
    if(entry->json_cjs_bridge){json_cached=qaplet_cjs_json_cached(runtime,source_path,&json_value);if(json_cached<0)goto failure;}
  }
  if(!entry->source && !json_cached) {
    if(!source_path)source_path=url_path(runtime,entry->url);
    if(!source_path){module_throw(runtime,QAPLET_MODULE_LOAD);goto failure;}
    qaplet_module_input input;
    qaplet_source_error read_error;
    qaplet_code admission=qaplet_module_open(runtime,source_path,&input,&read_error);
    if(admission){module_throw(runtime,admission);goto failure;}
    if(read_error.operation) {
      if(runtime->node_enabled)qaplet_node_module_os_error(runtime,source_path,read_error.operation,read_error.cause);
      else module_throw(runtime,QAPLET_MODULE_LOAD);
      goto failure;
    }
    uint64_t length=input.length;
    if(entry->json && length>runtime->node_resource_limits.json_bytes) {
      qaplet_module_discard(runtime,input);module_throw(runtime,QAPLET_RESOURCE_LIMIT);goto failure;
    }
    if(length>runtime->snapshot.limits.source_bytes || length>runtime->snapshot.limits.source_cache_bytes-runtime->snapshot.source_cache_bytes) {
      qaplet_module_discard(runtime,input);module_throw(runtime,QAPLET_SOURCE_TOO_LARGE);goto failure;
    }
    pthread_mutex_lock(&runtime->mutex);runtime->snapshot.source_cache_bytes+=length;pthread_mutex_unlock(&runtime->mutex);
    char *source=malloc((size_t)length+1);
    if(!source){qaplet_module_discard(runtime,input);pthread_mutex_lock(&runtime->mutex);runtime->snapshot.source_cache_bytes-=length;qaplet_record_termination_locked(runtime,QAPLET_MEMORY_LIMIT);pthread_mutex_unlock(&runtime->mutex);module_throw(runtime,QAPLET_MEMORY_LIMIT);goto failure;}
    entry->source=source;entry->source_length=length;
    read_error=qaplet_module_read(runtime,source_path,input,source);
    qaplet_code stopped=qaplet_execution_check(runtime);
    if(stopped || read_error.operation) {
      if(stopped)module_throw(runtime,stopped);
      else if(runtime->node_enabled)qaplet_node_module_os_error(runtime,source_path,read_error.operation,read_error.cause);
      else module_throw(runtime,QAPLET_MODULE_LOAD);
      goto failure;
    }
    if(!entry->json){qaplet_native_free(runtime,source_path,strlen(source_path)+1);source_path=NULL;}
  }
  if(entry->json) {
    if(!json_cached) {
      entry->failure_stage=MODULE_FAILURE_PARSE;
      json_value=qaplet_node_json_parse(runtime,entry->source,entry->source_length,source_path,1);
      retire_module_source(runtime,entry);
      if(JS_IsException(json_value))goto failure;
    }
    qaplet_code stopped=qaplet_execution_check(runtime);
    if(stopped){module_throw(runtime,stopped);goto failure;}
    if(!json_cached && entry->json_cjs_bridge && qaplet_cjs_json_publish(runtime,source_path,json_value))goto failure;
    JSModuleDef *module=JS_NewCModule(context,entry->url,initialize_json_module);
    if(!module || JS_AddModuleExport(context,module,"default")<0)goto failure;
    JS_SetModulePrivateValue(context,module,json_value);
    entry->compiled=JS_DupValue(context,JS_MKPTR(JS_TAG_MODULE,module));
    entry->failure_stage=MODULE_FAILURE_LINK;
    qaplet_native_free(runtime,source_path,strlen(source_path)+1);
    return 0;
  }
  const char *source=entry->source;size_t length=entry->source_length;
  JSValue value;
  if(runtime->node_enabled) {
    char *path=url_path(runtime,entry->url);qaplet_node_format format;JSValue function=JS_UNDEFINED;
    if(!path){module_throw(runtime,QAPLET_MODULE_LOAD);goto failure;}
    int selected=qaplet_node_check_esm_extension(runtime,path);
    if(!selected) {
      if(entry->cjs_main_esm)format=QAPLET_NODE_ESM;
      else selected=qaplet_node_select_format(runtime,path,source,length,QAPLET_NODE_IMPORT,&format,&function);
    }
    JS_FreeValue(runtime->context,function);
    if(!selected&&format==QAPLET_NODE_CJS) {
      JSModuleDef *module=compile_cjs_facade(runtime,entry,path);
      qaplet_native_free(runtime,path,strlen(path)+1);
      if(!module)goto failure;
      entry->cjs_facade=1;
      entry->compiled=JS_DupValue(runtime->context,JS_MKPTR(JS_TAG_MODULE,module));
      entry->failure_stage=MODULE_FAILURE_LINK;
      return 0;
    }
    qaplet_native_free(runtime,path,strlen(path)+1);
    if(selected)goto failure;
    if(format!=QAPLET_NODE_ESM){module_throw(runtime,QAPLET_UNSUPPORTED);goto failure;}
    JSValue text=qaplet_node_source_string(runtime,source,length);size_t decoded_length=0;
    const char *decoded=JS_IsException(text) ? NULL : JS_ToCStringLen(runtime->context,&decoded_length,text);
    if(!decoded){JS_FreeValue(runtime->context,text);goto failure;}
    size_t offset=decoded_length>=3 && !memcmp(decoded,"\xef\xbb\xbf",3) ? 3 : 0;
    entry->failure_stage=MODULE_FAILURE_PARSE;
    JSCompileOutcome outcome=JS_CheckModuleSyntax(runtime->context,decoded+offset,decoded_length-offset,entry->url);
    if(outcome==JS_COMPILE_OK) {
      entry->failure_stage=MODULE_FAILURE_LOAD;
      value=JS_Eval(runtime->context,decoded+offset,decoded_length-offset,entry->url,JS_EVAL_TYPE_MODULE|JS_EVAL_FLAG_COMPILE_ONLY);
    } else value=JS_EXCEPTION;
    JS_FreeCString(runtime->context,decoded);JS_FreeValue(runtime->context,text);
  } else {
    if(!qaplet_utf8_valid(source,length)){module_throw(runtime,QAPLET_INVALID_UTF8);goto failure;}
    value=JS_Eval(runtime->context,source,length,entry->url,JS_EVAL_TYPE_MODULE|JS_EVAL_FLAG_COMPILE_ONLY);
  }
  if(JS_IsException(value))goto failure;
  entry->compiled=value;entry->failure_stage=MODULE_FAILURE_LINK;
  JSValue meta=JS_GetImportMeta(runtime->context,JS_VALUE_GET_PTR(value));
  if(JS_IsException(meta))goto failure;
  int result=JS_DefinePropertyValueStr(runtime->context,meta,"url",JS_NewString(runtime->context,entry->url),JS_PROP_C_W_E);
  if(result>=0)result=JS_DefinePropertyValueStr(runtime->context,meta,"main",JS_NewBool(runtime->context,entry->main),JS_PROP_C_W_E);
  if(result>=0 && runtime->node_enabled) {
    char *path=url_path(runtime,entry->url);
    result=path ? JS_DefinePropertyValueStr(runtime->context,meta,"filename",qaplet_node_filename(runtime,path),JS_PROP_C_W_E) : -1;
    if(path) {
      char *slash=strrchr(path,'/');size_t directory=slash ? (size_t)(slash-path) : 0;
      if(slash && (!directory || (IsWindows() && directory==2 && path[0]=='/' && isalpha((unsigned char)path[1]))))++directory;
      char saved=path[directory];path[directory]=0;
      if(result>=0)result=JS_DefinePropertyValueStr(runtime->context,meta,"dirname",qaplet_node_filename(runtime,path),JS_PROP_C_W_E);
      path[directory]=saved;
      qaplet_native_free(runtime,path,strlen(path)+1);
    }
  }
  JS_FreeValue(runtime->context,meta);if(result<0)goto failure;
  return 0;
failure:;
  if(source_path)qaplet_native_free(runtime,source_path,strlen(source_path)+1);
  JS_FreeValue(context,json_value);
  JSValue exception=JS_GetException(runtime->context);
  save_failure(runtime,entry,exception);
  if(runtime->node_enabled && entry->failure_stage<=MODULE_FAILURE_LOAD)retire_module_source(runtime,entry);
  JS_Throw(runtime->context,exception);return -1;
}

JSValue qaplet_node_esm_entry(qaplet_runtime *runtime,const char *path,char *source,size_t length,int cjs_main_esm) {
  qaplet_module *entry=resolve(runtime,NULL,path,1,JS_UNDEFINED);
  if(!entry || entry->source) {
    free(source);pthread_mutex_lock(&runtime->mutex);runtime->snapshot.source_cache_bytes-=length;pthread_mutex_unlock(&runtime->mutex);
    if(!entry)return JS_EXCEPTION;
  } else {entry->source=source;entry->source_length=length;}
  entry->cjs_main_esm=cjs_main_esm;
  runtime->active_module=entry;
  if(compile_module(runtime,entry))return JS_EXCEPTION;
  qaplet_node_checkpoint_root(runtime,QAPLET_NODE_ESM_ROOT);
  return JS_EvalFunction(runtime->context,JS_DupValue(runtime->context,entry->compiled));
}

static JSValue require_esm_exports(JSContext *context, JSModuleDef *module) {
  JSValue namespace = JS_GetModuleNamespace(context, module);
  if(JS_IsException(namespace))return namespace;
  JSAtom name = JS_NewAtom(context, "module.exports");
  if(name == JS_ATOM_NULL) {
    JS_FreeValue(context, namespace);
    return JS_EXCEPTION;
  }
  int has_override = JS_HasProperty(context, namespace, name);
  JSValue value = has_override > 0 ? JS_GetProperty(context, namespace, name) : JS_EXCEPTION;
  JS_FreeAtom(context, name);
  JS_FreeValue(context, namespace);
  if(has_override == 0)return JS_GetModuleRequireNamespace(context, module);
  return value;
}

static JSValue require_esm_error(JSContext *c,const char *code) {
  JSValue error=JS_NewError(c);
  if(JS_IsException(error))return error;
  if(JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,code),JS_PROP_C_W_E)<0) {
    JS_FreeValue(c,error);return JS_EXCEPTION;
  }
  return JS_Throw(c,error);
}

/* A nested require shares ESM identity and source ownership, but never changes
 * the application's root checkpoint or drains the surrounding job queue. */
static JSValue require_esm_module(qaplet_runtime *runtime,qaplet_module *entry) {
  JSContext *c=runtime->context;
  qaplet_cjs_sync_scope(runtime,1);
  JSModuleSyncOutcome outcome=JS_MODULE_SYNC_EXCEPTION;
  JSValue value=compile_module(runtime,entry)||qaplet_execution_check(runtime) ? JS_EXCEPTION :
      JS_EvalModuleSync(c,entry->compiled,&outcome);
  qaplet_cjs_sync_scope(runtime,0);
  if(qaplet_execution_check(runtime)){JS_FreeValue(c,value);return JS_EXCEPTION;}
  if(outcome==JS_MODULE_SYNC_ASYNC || outcome==JS_MODULE_SYNC_CYCLE) {
    JS_FreeValue(c,value);
    return require_esm_error(c,outcome==JS_MODULE_SYNC_ASYNC ? "ERR_REQUIRE_ASYNC_MODULE" : "ERR_REQUIRE_CYCLE_MODULE");
  }
  if(!JS_IsException(value)) {
    JS_FreeValue(c,value);
    value=require_esm_exports(c,JS_VALUE_GET_PTR(entry->compiled));
    if(qaplet_execution_check(runtime)){JS_FreeValue(c,value);return JS_EXCEPTION;}
  }
  return value;
}

int qaplet_node_esm_require_cached(qaplet_runtime *runtime,const char *path,JSValue *value) {
  char *url=path_url(runtime,path);
  if(!url)return -1;
  qaplet_module *entry=find_module(runtime,url);
  qaplet_native_free(runtime,url,strlen(url)+1);
  if(!entry||entry->cjs_facade||JS_IsUndefined(entry->compiled))return 0;
  *value=require_esm_module(runtime,entry);
  return 1;
}

JSValue qaplet_node_esm_require(qaplet_runtime *runtime,const char *path,char *source,size_t length) {
  char *url=path_url(runtime,path);
  qaplet_module *entry=url ? resolve(runtime,NULL,url,0,JS_UNDEFINED) : NULL;
  if(url)qaplet_native_free(runtime,url,strlen(url)+1);
  if(!entry || entry->source) {
    free(source);pthread_mutex_lock(&runtime->mutex);runtime->snapshot.source_cache_bytes-=length;pthread_mutex_unlock(&runtime->mutex);
    if(!entry)return JS_EXCEPTION;
  } else {entry->source=source;entry->source_length=length;}
  return require_esm_module(runtime,entry);
}

static char *normalize_module_node(JSContext *context, const char *base, const char *name, JSValueConst attributes, void *opaque) {
  qaplet_runtime *runtime = opaque;
  char *cjs_base=NULL;
  if(runtime->node_enabled && base && base[0]=='/')cjs_base=path_url(runtime,base);
  qaplet_module *entry = resolve(runtime, cjs_base ? cjs_base : base, name, 0, attributes);
  if(cjs_base)qaplet_native_free(runtime,cjs_base,strlen(cjs_base)+1);
  if(entry&&qaplet_cjs_sync_active(runtime)&&qaplet_module_is_url(runtime,entry->url)) {
    char *path=url_path(runtime,entry->url);
    if(!path)return NULL;
    int cycle=qaplet_cjs_executing(runtime,path);
    qaplet_native_free(runtime,path,strlen(path)+1);
    if(cycle) {
      require_esm_error(context,"ERR_REQUIRE_CYCLE_MODULE");
      return NULL;
    }
  }
  return entry ? js_strdup(context, entry->url) : NULL;
}

static char *normalize_module(JSContext *context, const char *base, const char *name, void *opaque) {
  return normalize_module_node(context,base,name,JS_UNDEFINED,opaque);
}

static JSModuleDef *load_module(JSContext *context, const char *name, void *opaque, JSValueConst attributes) {
  (void)context; (void)attributes;
  qaplet_runtime *runtime = opaque;
  qaplet_module *entry = find_module(runtime, name);
  if (!entry || compile_module(runtime, entry)) return NULL;
  return JS_VALUE_GET_PTR(entry->compiled);
}

static int check_attributes(JSContext *context, void *opaque, JSValueConst attributes) {
  (void)context; (void)attributes;
  qaplet_runtime *runtime=opaque;
  if(runtime->node_enabled)return 0;
  module_throw(runtime, QAPLET_UNSUPPORTED);
  return -1;
}

static int builtin_set_export(JSContext *context, JSModuleDef *module, JSValueConst object,
                              JSAtom atom, const char *name) {
  int present = JS_GetOwnProperty(context, NULL, object, atom);
  if (present < 0) return -1;
  JSValue value = present ? JS_GetProperty(context, object, atom) : JS_UNDEFINED;
  if (JS_IsException(value)) return -1;
  if (qaplet_execution_check(JS_GetContextOpaque(context))) {
    JS_FreeValue(context, value);
    return -1;
  }
  return JS_SetModuleExport(context, module, name, value);
}

int qaplet_node_builtin_set_export(JSContext *context, JSModuleDef *module,
                                   JSValueConst object, const char *name) {
  JSAtom atom = JS_NewAtom(context, name);
  if (atom == JS_ATOM_NULL) return -1;
  int result = builtin_set_export(context, module, object, atom, name);
  JS_FreeAtom(context, atom);
  return result;
}

int qaplet_node_builtin_set_default(JSContext *context, JSModuleDef *module, JSValue object) {
  if (JS_SetModuleExport(context, module, "default", JS_DupValue(context, object)) < 0) {
    JS_FreeValue(context, object);
    return -1;
  }
  return JS_SetModulePrivateValue(context, module, object);
}

static int sync_builtin_exports(JSContext *context, JSModuleDef *module) {
  JSValue object = JS_GetModulePrivateValue(context, module);
  /* The provider stores its canonical object after its export slots have been initialized. */
  if (JS_IsUndefined(object)) return 0;
  JSValue namespace = JS_GetModuleNamespace(context, module);
  JSPropertyEnum *keys = NULL;
  uint32_t count = 0;
  int result = JS_IsException(namespace) ? -1 :
      JS_GetOwnPropertyNames(context, &keys, &count, namespace, JS_GPN_STRING_MASK);
  /* The namespace contains the declared names even when a provider property is deleted. */
  for (uint32_t i = 0; result >= 0 && i < count; ++i) {
    const char *name = JS_AtomToCString(context, keys[i].atom);
    if (!name) {
      result = -1;
      break;
    }
    if (strcmp(name, "default"))
      result = builtin_set_export(context, module, object, keys[i].atom, name);
    JS_FreeCString(context, name);
  }
  JS_FreePropertyEnum(context, keys, count);
  JS_FreeValue(context, namespace);
  JS_FreeValue(context, object);
  return result;
}

JSValue qaplet_node_sync_builtin_exports(JSContext *context, JSValueConst self,
                                        int argc, JSValueConst *argv) {
  (void)self; (void)argc; (void)argv;
  qaplet_runtime *runtime = JS_GetContextOpaque(context);
  for (qaplet_module *entry = runtime->modules; entry; entry = entry->next) {
    if (qaplet_execution_check(runtime)) return JS_EXCEPTION;
    if (strncmp(entry->url, "node:", 5) || JS_IsUndefined(entry->compiled)) continue;
    int registered;
    qaplet_node_builtin(entry->url + 5, strlen(entry->url + 5), &registered);
    if (registered && sync_builtin_exports(context, JS_VALUE_GET_PTR(entry->compiled)) < 0)
      return JS_EXCEPTION;
  }
  return JS_UNDEFINED;
}

qaplet_code qaplet_check_runtime_config(const qaplet_config *config) {
  if ((!config->argv && config->argc) || config->argc > UINT32_MAX ||
      config->argc > SIZE_MAX / sizeof(qaplet_string) || (!config->cwd && config->cwd_length))
    return QAPLET_INVALID_ARGUMENT;
  for (size_t i = 0; i < config->argc; ++i) {
    const qaplet_string *argument = &config->argv[i];
    if (!argument->data && argument->length) return QAPLET_INVALID_ARGUMENT;
    uint64_t byte_limit = config->limits.bridge_value_bytes ? config->limits.bridge_value_bytes : QAPLET_VALUE_BYTES_MAX;
    if (argument->length > byte_limit) return QAPLET_VALUE_TOO_LARGE;
    if (!qaplet_utf8_valid(argument->data, argument->length)) return QAPLET_INVALID_UTF8;
  }
  if (config->cwd) {
    if (!config->cwd_length || config->cwd_length > QAPLET_VALUE_BYTES_MAX)
      return QAPLET_INVALID_ARGUMENT;
    if (memchr(config->cwd, 0, config->cwd_length) || (config->cwd_length > 1 &&
        config->cwd[0] == '/' && config->cwd[1] == '/'))
      return QAPLET_INVALID_ARGUMENT;
    if (!qaplet_utf8_valid(config->cwd, config->cwd_length)) return QAPLET_INVALID_UTF8;
    if (config->cwd[0] != '/' && !(IsWindows() && config->cwd_length >= 3 &&
        isalpha((unsigned char)config->cwd[0]) && config->cwd[1] == ':' &&
        (config->cwd[2] == '/' || config->cwd[2] == '\\'))) return QAPLET_INVALID_ARGUMENT;
  }
  return QAPLET_OK;
}

void qaplet_runtime_snapshot_dispose(qaplet_runtime *runtime) {
  for (size_t i = 0; i < runtime->initial_argc; ++i)
    qaplet_native_free(runtime, (void *)runtime->initial_argv[i].data, runtime->initial_argv[i].length + 1);
  qaplet_native_free(runtime, runtime->initial_argv, runtime->initial_argc * sizeof(qaplet_string));
  if (runtime->initial_cwd) qaplet_native_free(runtime, runtime->initial_cwd, strlen(runtime->initial_cwd) + 1);
  runtime->initial_cwd = NULL; runtime->initial_argv = NULL; runtime->initial_argc = 0;
}

qaplet_code qaplet_modules_init(qaplet_runtime *runtime, const qaplet_config *config) {
  runtime->node_module_url_service=JS_UNDEFINED;
  if(runtime->node_enabled)JS_SetNodeModulePolicy(runtime->context,1);
  runtime->module_exception = JS_UNDEFINED;
  char *requested = NULL;
  if (config->cwd) {
    requested = qaplet_native_alloc(runtime, config->cwd_length + 1);
    if (!requested) return QAPLET_MEMORY_LIMIT;
    memcpy(requested, config->cwd, config->cwd_length);
    requested[config->cwd_length] = 0;
  }
  char *cwd = requested ? realpath(requested, NULL) : getcwd(NULL, 0);
  qaplet_native_free(runtime, requested, config->cwd_length + 1);
  if (!cwd) return QAPLET_MODULE_RESOLVE;
  struct stat status;
  if (!qaplet_utf8_valid(cwd, strlen(cwd))) { free(cwd); return QAPLET_INVALID_UTF8; }
  if (stat(cwd, &status) || !S_ISDIR(status.st_mode)) { free(cwd); return QAPLET_MODULE_RESOLVE; }
  runtime->initial_cwd = native_string(runtime, cwd);
  free(cwd);
  if (!runtime->initial_cwd) return QAPLET_MEMORY_LIMIT;
  if (config->argc) {
    runtime->initial_argv = qaplet_native_alloc(runtime, config->argc * sizeof(qaplet_string));
    if (!runtime->initial_argv) return QAPLET_MEMORY_LIMIT;
    runtime->initial_argc = config->argc;
    for (size_t i = 0; i < config->argc; ++i) {
      size_t length = config->argv[i].length;
      char *copy = qaplet_native_alloc(runtime, length + 1);
      if (!copy) return QAPLET_MEMORY_LIMIT;
      if (length) memcpy(copy, config->argv[i].data, length);
      runtime->initial_argv[i] = (qaplet_string){copy, length};
    }
  }
  JS_SetModuleLoaderFunc2(runtime->engine, normalize_module, load_module, check_attributes, runtime);
  if(runtime->node_enabled)JS_SetModuleNormalizeFunc2(runtime->engine,normalize_module_node);
  qaplet_code code = qaplet_modules_register_host(runtime, "qaplet:events");
  if (!code) code = qaplet_modules_register_host(runtime, "qaplet:runtime");
  if (!code && runtime->m2_enabled) code=qaplet_modules_register_host(runtime, "qaplet:timers");
  if (!code && runtime->m2_enabled) code=qaplet_modules_register_host(runtime,"qaplet:work");
  if (!code && runtime->m2_enabled) code=qaplet_modules_register_host(runtime,"qaplet:stdio");
  if(!code && runtime->m2_enabled)code=qaplet_modules_register_host(runtime,"qaplet:process");
  if(!code && runtime->node_enabled)code=qaplet_node_register_builtins(runtime);
#ifdef QAPLET_M4_TLS
  if (!code && runtime->node_enabled) code = qaplet_modules_register_host(runtime, "qaplet:desktop");
#endif
#ifdef QAPLET_INSTALLER
  if (!code && runtime->node_enabled) code = installer_register(runtime);
#endif
  return code;
}

#ifdef QAPLET_NET_SOCKET
#include "net_socket.h"
#endif

/* Copy one ABI 1 snapshot before allocating the result in the JS heap.
 * These are runtime counters, not process RSS or virtual memory. */
static JSValue resource_usage(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self; (void)argc; (void)argv;
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  if (qaplet_get_snapshot(JS_GetContextOpaque(c), &snapshot, NULL))
    return JS_ThrowInternalError(c, "Runtime snapshot unavailable");
#ifdef QAPLET_NET_SOCKET
  qaplet_net_usage network = qaplet_net_measure(JS_GetContextOpaque(c));
#endif
  const struct { const char *key; uint64_t value; } fields[] = {
#ifdef QAPLET_NET_SOCKET
    {"networkSockets", network.sockets}, {"tlsSockets", network.tls},
    {"socketQueuedBytes", network.queued},
#endif
    {"engineBytes", snapshot.engine_current_bytes}, {"enginePeakBytes", snapshot.engine_peak_bytes},
    {"nativeBytes", snapshot.native_current_bytes}, {"nativePeakBytes", snapshot.native_peak_bytes},
    {"modules", snapshot.module_count}, {"sourceCacheBytes", snapshot.source_cache_bytes},
    {"queueDepth", snapshot.queue_depth}, {"queuePeak", snapshot.queue_peak}
  };
  JSValue result = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(result)) return result;
  for (size_t i = 0; i < sizeof(fields) / sizeof(*fields); ++i) {
    JSValue count = JS_NewBigUint64(c, fields[i].value);
    if (JS_IsException(count) ||
        JS_DefinePropertyValueStr(c, result, fields[i].key, count, JS_PROP_ENUMERABLE) < 0)
      goto failed;
  }
  if (JS_PreventExtensions(c, result) >= 0) return result;
failed:
  JS_FreeValue(c, result);
  return JS_EXCEPTION;
}

static int initialize_runtime(JSContext *context, JSModuleDef *module) {
  qaplet_runtime *runtime = JS_GetContextOpaque(context);
  JSValue argv = JS_NewArray(context);
  if (JS_IsException(argv)) return -1;
  for (size_t i = 0; i < runtime->initial_argc; ++i) {
    JSValue string = JS_NewStringLen(context, runtime->initial_argv[i].data, runtime->initial_argv[i].length);
    if (JS_IsException(string) || JS_DefinePropertyValueUint32(context, argv, i, string, JS_PROP_ENUMERABLE) < 0) {
      JS_FreeValue(context, argv); return -1;
    }
  }
  if (JS_DefinePropertyValueStr(context, argv, "length", JS_NewUint32(context, runtime->initial_argc), 0) < 0 ||
      JS_PreventExtensions(context, argv) < 0) { JS_FreeValue(context, argv); return -1; }
  if (JS_SetModuleExport(context, module, "argv", argv) < 0) return -1;
  JSValue usage = JS_NewCFunction(context, resource_usage, "resourceUsage", 0);
  if (JS_IsException(usage) || JS_SetModuleExport(context, module, "resourceUsage", usage) < 0) return -1;
  return JS_SetModuleExport(context, module, "cwd", JS_NewString(context, runtime->initial_cwd));
}

JSModuleDef *qaplet_runtime_load(qaplet_runtime *runtime) {
  JSModuleDef *module = JS_NewCModule(runtime->context, "qaplet:runtime", initialize_runtime);
  if (module && (JS_AddModuleExport(runtime->context, module, "argv") < 0 ||
                 JS_AddModuleExport(runtime->context, module, "resourceUsage") < 0 ||
                 JS_AddModuleExport(runtime->context, module, "cwd") < 0)) return NULL;
  return module;
}

qaplet_code qaplet_modules_register_host(qaplet_runtime *runtime, const char *name) {
  if (find_module(runtime, name)) return QAPLET_INVALID_ARGUMENT;
  if (runtime->snapshot.module_count >= runtime->snapshot.limits.module_count) return QAPLET_MODULE_LIMIT;
  qaplet_module *entry = qaplet_native_alloc(runtime, sizeof(*entry));
  if (!entry) return QAPLET_MEMORY_LIMIT;
  entry->url = native_string(runtime, name);
  if (!entry->url) { qaplet_native_free(runtime, entry, sizeof(*entry)); return QAPLET_MEMORY_LIMIT; }
  entry->compiled = entry->failure = JS_UNDEFINED;
  entry->next = runtime->modules;
  runtime->modules = entry;
  pthread_mutex_lock(&runtime->mutex);
  ++runtime->snapshot.module_count;
  pthread_mutex_unlock(&runtime->mutex);
  return QAPLET_OK;
}

void qaplet_modules_dispose(qaplet_runtime *runtime) {
  qaplet_node_package_release(runtime);
  JS_FreeValue(runtime->context, runtime->module_exception);
  runtime->module_exception = JS_UNDEFINED;
  while (runtime->modules) {
    qaplet_module *entry = runtime->modules;
    runtime->modules = entry->next;
    JS_FreeValue(runtime->context, entry->compiled);
    JS_FreeValue(runtime->context, entry->failure);
    free(entry->source);
    pthread_mutex_lock(&runtime->mutex);
    --runtime->snapshot.module_count;
    runtime->snapshot.source_cache_bytes-=entry->source_length;
    pthread_mutex_unlock(&runtime->mutex);
    qaplet_native_free(runtime, entry->url, strlen(entry->url) + 1);
    qaplet_native_free(runtime, entry, sizeof(*entry));
  }
  while (runtime->module_aliases) {
    qaplet_module_alias *alias = runtime->module_aliases;
    runtime->module_aliases = alias->next;
    node_alias_free(runtime,alias);
  }
  pthread_mutex_lock(&runtime->mutex);runtime->node_module_alias_count=runtime->node_module_alias_bytes=0;qaplet_node_resolver_snapshot_locked(runtime);pthread_mutex_unlock(&runtime->mutex);
  /* The immutable factory cwd snapshot belongs to the handle, like the limits.
   * Keep it in the CLOSED native baseline and release it with destroy. */
}

void qaplet_modules_complete(qaplet_runtime *runtime) {
  if (runtime->active_module && !JS_IsUndefined(runtime->entry_promise) &&
      JS_PromiseState(runtime->context, runtime->entry_promise) == JS_PROMISE_REJECTED) {
    JSValue error = JS_PromiseResult(runtime->context, runtime->entry_promise);
    save_failure(runtime, runtime->active_module, error);
    JS_FreeValue(runtime->context, error);
  }
  runtime->active_module = NULL;
}

qaplet_code qaplet_run_entry(qaplet_runtime *runtime, const char *path, size_t length,
                            qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  return qaplet_run_entry_with_options(runtime, path, length, NULL, progress, diagnostic);
}

static qaplet_code entry_failure(qaplet_runtime *r,qaplet_code code,qaplet_diagnostic *d){
  if(r->node_enabled){
    qaplet_code first=qaplet_execution_check(r);if(first)code=first;
    pthread_mutex_lock(&r->mutex);
    r->node.application=QAPLET_APP_FINISHED;
    r->node.application_reason=code==QAPLET_EXECUTION_STOPPED ? QAPLET_APP_REASON_STOP :
      r->snapshot.termination_reason ? QAPLET_APP_REASON_CORE_FAILURE : QAPLET_APP_REASON_EXCEPTION;
    r->node.root_settled=!r->snapshot.termination_reason;
    if(!r->snapshot.termination_reason)r->node.exit_code=1;
    r->event_accepting=0;r->execution_active=0;
    r->snapshot.phase=QAPLET_PHASE_DONE;r->execution_code=code;r->result.code=code;r->has_result=1;
    pthread_mutex_unlock(&r->mutex);
    qaplet_application_shutdown(r);
    qaplet_driver_set(r,0);
  }
  return qaplet_report(d,code);
}

qaplet_code qaplet_run_entry_with_options(qaplet_runtime *runtime, const char *path, size_t length,
                                          const qaplet_execution_options *options,
                                          qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(progress, sizeof(*progress));
  if (!code) code = qaplet_check_execution_options(NULL, options);
  if (!code && (!path || !length || length == SIZE_MAX || memchr(path, 0, length))) code = QAPLET_INVALID_ARGUMENT;
  if (!code && !qaplet_utf8_valid(path, length)) code = QAPLET_INVALID_UTF8;
  if (!code) code = qaplet_owner(runtime);
  if (!code && qaplet_get_lifecycle(runtime) != QAPLET_OPEN) code = QAPLET_BAD_STATE;
  if (!code && runtime->node_enabled && runtime->node.application!=QAPLET_APP_NOT_STARTED) code=QAPLET_BAD_STATE;
  if (!code && runtime->node_enabled && !(length>=5&&!memcmp(path,"file:",5)) && length>runtime->node.limits.path_bytes)code=QAPLET_RESOURCE_LIMIT;
  if (!code && runtime->snapshot.phase == QAPLET_PHASE_PENDING) code = QAPLET_BUSY;
  if (!code) code = qaplet_check_execution_options(runtime, options);
  qaplet_execution_budget budget;
  if (!code) code = qaplet_execution_prepare(runtime, options, &budget);
  if (code) return qaplet_report(diagnostic, code);
  if(runtime->node_enabled){
    /* Syntactic/limit preflight is complete. Resolving and loading this file
     * now belongs to the one accepted application, including its failures. */
    pthread_mutex_lock(&runtime->mutex);
    runtime->node_execution.application_started_ns = budget.started_ns;
    runtime->node.application = QAPLET_APP_RUNNING;
    pthread_mutex_unlock(&runtime->mutex);
    qaplet_driver_set(runtime,1);
    code=qaplet_execution_begin(runtime,&budget);
    if(code)return entry_failure(runtime,code,diagnostic);
  }
  if(runtime->node_enabled){
    runtime->module_execution=1;
    runtime->active_module=NULL;
    qaplet_node_checkpoint_root(runtime,QAPLET_NODE_CJS_ROOT);
    JSValue value=qaplet_cjs_entry(runtime,path,length);
    code=qaplet_execution_check(runtime);
    if(JS_IsException(value)){
      JSValue error=JS_GetException(runtime->context);
      if(!code && !runtime->node_exit_requested){
        qaplet_execution_uncaught(runtime,error,qaplet_node_checkpoint_entry_origin(runtime)==QAPLET_NODE_ESM_ROOT);
        code=runtime->execution_code;
      }
      JS_FreeValue(runtime->context,error);
    }
    /* CJS exports may themselves be arbitrary Promises. Only the actual ESM
     * entry evaluation Promise represents a root/TLA execution ledger. */
    if(!code && !JS_IsException(value) && qaplet_node_checkpoint_entry_origin(runtime)==QAPLET_NODE_ESM_ROOT && (int)JS_PromiseState(runtime->context,value)>=0)
      runtime->entry_promise=JS_DupValue(runtime->context,value);
    JS_FreeValue(runtime->context,value);
    runtime->execution_code=code;
    code=qaplet_execution_checkpoint(runtime,progress,1);
    qaplet_driver_set(runtime,0);
    return qaplet_report_result(runtime,diagnostic,code);
  }
  if(runtime->node_enabled && !module_room(runtime,length+1))return entry_failure(runtime,QAPLET_RESOURCE_LIMIT,diagnostic);
  char *copy = qaplet_native_alloc(runtime, length + 1);
  if (!copy) return entry_failure(runtime,QAPLET_MEMORY_LIMIT,diagnostic);
  memcpy(copy, path, length);
  qaplet_module *entry = resolve(runtime, NULL, copy, 1, JS_UNDEFINED);
  qaplet_native_free(runtime, copy, length + 1);
  if (!entry) {
    JSValue error = JS_GetException(runtime->context);
    code = qaplet_module_exception_code(runtime, error);
    JS_FreeValue(runtime->context, error);
    return entry_failure(runtime,code,diagnostic);
  }
  /* The legacy root source preflight preserves the previous execution result.
   * Node has already accepted its one application identity at this boundary. */
  if (!entry->code && !entry->source) {
    char *native = url_path(runtime, entry->url);
    struct stat status;
    if (native && !stat(native, &status) && S_ISREG(status.st_mode) && status.st_size >= 0 &&
        ((uint64_t)status.st_size > runtime->snapshot.limits.source_bytes ||
         (uint64_t)status.st_size > runtime->snapshot.limits.source_cache_bytes - runtime->snapshot.source_cache_bytes)) {
      module_throw(runtime, QAPLET_SOURCE_TOO_LARGE);
      JSValue error = JS_GetException(runtime->context);
      save_failure(runtime, entry, error);
      JS_FreeValue(runtime->context, error);
      qaplet_native_free(runtime, native, strlen(native) + 1);
      return entry_failure(runtime,QAPLET_SOURCE_TOO_LARGE,diagnostic);
    }
    if (native) qaplet_native_free(runtime, native, strlen(native) + 1);
  }
  code = runtime->node_enabled ? qaplet_execution_check(runtime) : qaplet_execution_begin(runtime, &budget);
  if (code) return entry_failure(runtime,code,diagnostic);
  runtime->module_execution = 1;
  runtime->active_module = entry;
  JSValue value = JS_UNDEFINED;
  if (compile_module(runtime, entry)) value = JS_EXCEPTION;
  else if (!(code = qaplet_execution_check(runtime)))
    value = JS_EvalFunction(runtime->context, JS_DupValue(runtime->context, entry->compiled));
  qaplet_code termination = qaplet_execution_check(runtime);
  if (termination) code = termination;
  if (JS_IsException(value)) {
    JSValue error = JS_GetException(runtime->context);
    if (!code) {
      save_failure(runtime, entry, error);
      qaplet_capture_exception(runtime, error);
      code = entry->code;
    }
    JS_FreeValue(runtime->context, error);
  } else if (!code && (int)JS_PromiseState(runtime->context, value) >= 0)
    runtime->entry_promise = JS_DupValue(runtime->context, value);
  JS_FreeValue(runtime->context, value);
  runtime->execution_code = code;
  code = qaplet_execution_checkpoint(runtime, progress, 1);
  if (runtime->node_enabled) qaplet_driver_set(runtime,0);
  return qaplet_report_result(runtime, diagnostic, code);
}

qaplet_code qaplet_eval_with_base(qaplet_runtime *runtime, const char *source, size_t length,
                                 const char *base, size_t base_length,
                                 qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  return qaplet_eval_with_base_and_options(runtime, source, length, base, base_length, NULL, progress, diagnostic);
}

qaplet_code qaplet_eval_with_base_and_options(qaplet_runtime *runtime, const char *source, size_t length,
                                             const char *base, size_t base_length,
                                             const qaplet_execution_options *options,
                                             qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(progress, sizeof(*progress));
  if (!code) code = qaplet_check_execution_options(NULL, options);
  if (!code && (!base || !base_length || base_length == SIZE_MAX || memchr(base, 0, base_length))) code = QAPLET_INVALID_ARGUMENT;
  if (!code && (!source && length)) code = QAPLET_INVALID_ARGUMENT;
  if (!code && (!qaplet_utf8_valid(base, base_length) || !qaplet_utf8_valid(source, length))) code = QAPLET_INVALID_UTF8;
  if (!code) code = qaplet_owner(runtime);
  if (!code && qaplet_get_lifecycle(runtime) != QAPLET_OPEN) code = QAPLET_BAD_STATE;
  if (!code && !runtime->node_enabled && runtime->snapshot.phase == QAPLET_PHASE_PENDING) code = QAPLET_BUSY;
  if (!code) code = qaplet_check_execution_options(runtime, options);
  if (!code && length > runtime->snapshot.limits.source_bytes) code = QAPLET_SOURCE_TOO_LARGE;
  if (!code && runtime->node_enabled) code = QAPLET_UNSUPPORTED;
  qaplet_execution_budget budget;
  if (!code) code = qaplet_execution_prepare(runtime, options, &budget);
  if (code) return qaplet_report(diagnostic, code);
  char *copy = qaplet_native_alloc(runtime, base_length + 1);
  if (!copy) return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  memcpy(copy, base, base_length);
  char *path = url_path(runtime, copy);
  qaplet_native_free(runtime, copy, base_length + 1);
  if (!path) {
    code = qaplet_execution_check(runtime);
    return qaplet_report(diagnostic, code ? code : QAPLET_MODULE_RESOLVE);
  }
  char *absolute = absolute_path(runtime, "/", path);
  qaplet_native_free(runtime, path, strlen(path) + 1);
  char *url = absolute ? path_url(runtime, absolute) : NULL;
  if (absolute) qaplet_native_free(runtime, absolute, strlen(absolute) + 1);
  if (!url) return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  code = qaplet_eval_filename(runtime, source, length, url, options, &budget, progress, diagnostic);
  qaplet_native_free(runtime, url, strlen(url) + 1);
  return code;
}
