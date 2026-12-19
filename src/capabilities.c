/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "io_internal.h"
#ifdef QAPLET_M4_TLS
#include "network.h"
#endif
#include "cjs.h"
#include "node_buffer.h"
#ifdef QAPLET_NODE_CRYPTO
#include "node_crypto.h"
#endif
#include "node_files.h"
#include "node_stream.h"
#include "node_readline.h"
#include "node_timers.h"
#include "capabilities_generated.h"
#include "node_events.h"
#include "node_process.h"
#include "node_path_url.h"
#include "node_util.h"
#include "libc/dce.h"
#include <stdio.h>
#include <string.h>

static qaplet_code output_check(qaplet_result *out) {
  qaplet_code code=qaplet_check_structure(out,sizeof(*out));
  if(!code && !out->buffer && out->capacity)code=QAPLET_INVALID_ARGUMENT;
  return code;
}
static qaplet_code copy_json(qaplet_result *out,const char *bytes,size_t length,qaplet_diagnostic *d) {
  void *buffer=out->buffer;size_t capacity=out->capacity;
  qaplet_result value=QAPLET_RESULT_INIT;
  value.type=QAPLET_VALUE_STRING;value.buffer=buffer;value.capacity=capacity;value.length=length;
  memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);
  qaplet_code code=capacity<length ? QAPLET_BUFFER_TOO_SMALL : QAPLET_OK;
  if(!code && length)memcpy(buffer,bytes,length);
  return qaplet_report(d,code);
}
qaplet_code qaplet_get_capabilities(qaplet_result *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=output_check(out);if(code)return qaplet_report(d,code);
  return copy_json(out,qaplet_capabilities_json,sizeof(qaplet_capabilities_json)-1,d);
}
qaplet_code qaplet_get_instance_capabilities(qaplet_runtime *r,qaplet_result *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=output_check(out);if(code)return qaplet_report(d,code);
  if(!r)return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  /* All data is copied under the acceptance mutex. No JS, OS probing, owner
   * operation, allocation or new resource is performed, even through CLOSED. */
  char bytes[4096];size_t used=0;
  pthread_mutex_lock(&r->mutex);
  int count=snprintf(bytes,sizeof(bytes),"{\"schema\":\"qaplet.instance-capabilities.v1\",\"matrix_sha256\":\"%s\",\"mode\":\"%s\",\"lifecycle\":%u,\"native_state\":%u,\"termination_reason\":%u,\"cleanup_reason\":%u,\"native_handles\":%llu,\"native_current_bytes\":%llu,\"signal_injection\":[%s],\"stdio\":[",
      QAPLET_MATRIX_SHA256,r->node_enabled ? "node" : "legacy",r->snapshot.lifecycle,r->native_state,r->snapshot.termination_reason,r->cleanup_reason,
      (unsigned long long)r->native_handles,(unsigned long long)r->snapshot.native_current_bytes,
      r->node_enabled && r->snapshot.lifecycle==QAPLET_OPEN && !r->loop_closed && r->event_accepting ? "\"SIGINT\",\"SIGTERM\"" : "");
  if(count<0 || (size_t)count>=sizeof(bytes))code=QAPLET_CONTROL_FAILURE;else used=count;
  for(unsigned stream=0;stream<3 && !code;++stream){
    qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;int physical=0,helper=0;
    const char *retained_backend=NULL;
    const char *backend=qaplet_io_standard_backend_locked(r,stream,&info,&physical,&helper,&retained_backend);
    uint32_t choice=r->node_enabled ? r->node.stdio[stream] : QAPLET_NODE_STDIO_UNSET;
    const char *tty_class=r->node_enabled && backend &&
      (info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE) ?
      (stream ? "\"WriteStream\"" : "\"ReadStream\"") : "null";
    count=snprintf(bytes+used,sizeof(bytes)-used,"%s{\"stream\":%u,\"configured\":\"%s\",\"attached\":%s,\"kind\":%u,\"route_supported\":%s,\"backend\":\"%s\",\"retained_backend\":\"%s\",\"physical_operation\":%s,\"helper_retained\":%s,\"node_stream_api\":%s,\"node_tty_class\":%s}",
        stream ? "," : "",stream,choice==QAPLET_NODE_STDIO_ATTACH ? "attach" : choice==QAPLET_NODE_STDIO_IGNORE ? "ignore" : "unset",
        backend ? "true" : "false",info.kind,info.supported ? "true" : "false",backend ? backend : "none",retained_backend ? retained_backend : "none",physical ? "true" : "false",helper ? "true" : "false",
        r->node_enabled && r->snapshot.lifecycle==QAPLET_OPEN ? "true" : "false",tty_class);
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  if(!code){
    count=snprintf(bytes+used,sizeof(bytes)-used,"] ,\"cjs_exact_file_resolver\":{\"entries_limit\":%llu,\"bytes_limit\":%llu,\"current_entries\":%llu,\"peak_entries\":%llu,\"current_bytes\":%llu,\"peak_bytes\":%llu}}",
      (unsigned long long)r->node_resource_limits.resolver_entries,(unsigned long long)r->node_resource_limits.resolver_bytes,
      (unsigned long long)r->cjs_resolver_entries,(unsigned long long)r->cjs_resolver_entries_peak,
      (unsigned long long)r->cjs_resolver_bytes,(unsigned long long)r->cjs_resolver_bytes_peak);
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  if(!code && r->node_enabled){
    /* Replace the final object brace, retaining the existing resolver object. */
    --used;count=snprintf(bytes+used,sizeof(bytes)-used,",\"process_view\":{\"native_env_pairs\":%llu,\"native_env_bytes\":%llu,\"env_pairs_limit\":%llu,\"env_bytes_limit\":%llu,\"path_bytes_limit\":%llu,\"cwd_bytes\":%llu,\"drive_paths\":%llu,\"public_env_replacement_changes_native_backing\":false,\"last_os_release_query\":{\"observed\":%s,\"domain\":\"%s\",\"status\":%d,\"failed\":%s}}}",
      (unsigned long long)r->node_view_env_pairs,(unsigned long long)r->node_view_env_bytes,
      (unsigned long long)r->node.limits.env_pairs,(unsigned long long)r->node.limits.env_bytes,(unsigned long long)r->node.limits.path_bytes,
      (unsigned long long)r->node_view_cwd_bytes,(unsigned long long)r->node_view_drive_paths,
      r->node_os_release_queried ? "true" : "false",r->node_os_release_queried ? "ntstatus" : "none",r->node_os_release_status,r->node_os_release_queried && r->node_os_release_status<0 ? "true" : "false");
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  if(!code && r->node_enabled){
    --used;count=snprintf(bytes+used,sizeof(bytes)-used,",\"module_store\":{\"package_json_bytes_limit\":%llu,\"package_scopes_limit\":%llu,\"package_metadata_bytes_limit\":%llu,\"package_scopes_current\":%llu,\"package_scopes_peak\":%llu,\"package_metadata_current_bytes\":%llu,\"package_metadata_peak_bytes\":%llu,\"resolver_entries_limit\":%llu,\"resolver_bytes_limit\":%llu,\"resolver_entries_current\":%llu,\"resolver_entries_peak\":%llu,\"resolver_current_bytes\":%llu,\"resolver_peak_bytes\":%llu}}",
      (unsigned long long)r->node_resource_limits.package_json_bytes,(unsigned long long)r->node_resource_limits.package_scopes,(unsigned long long)r->node_resource_limits.package_metadata_bytes,
      (unsigned long long)r->node_module_snapshot.package_scopes_current,(unsigned long long)r->node_module_snapshot.package_scopes_peak,
      (unsigned long long)r->node_module_snapshot.package_metadata_current_bytes,(unsigned long long)r->node_module_snapshot.package_metadata_peak_bytes,
      (unsigned long long)r->node_resource_limits.resolver_entries,(unsigned long long)r->node_resource_limits.resolver_bytes,
      (unsigned long long)r->node_module_snapshot.resolver_entries_current,(unsigned long long)r->node_module_snapshot.resolver_entries_peak,
      (unsigned long long)r->node_module_snapshot.resolver_current_bytes,(unsigned long long)r->node_module_snapshot.resolver_peak_bytes);
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  if(!code && r->node_enabled){
    const char *domain="none";long long raw=0;
    if(r->node_os_file_ntstatus){domain="ntstatus";raw=r->node_os_file_ntstatus;}
    else if(r->node_os_file_windows_error){domain="win32";raw=r->node_os_file_windows_error;}
    else if(r->node_os_file_error){domain="errno";raw=r->node_os_file_error;}
    --used;count=snprintf(bytes+used,sizeof(bytes)-used,",\"synchronous_files\":{\"managed_current\":%llu,\"managed_peak\":%llu,\"managed_limit\":%llu,\"whole_file_bytes_limit\":%llu,\"owner_blocking\":true,\"last_native_error\":{\"domain\":\"%s\",\"value\":%d},\"last_raw_native_error\":{\"domain\":\"%s\",\"value\":%lld}}}",
      (unsigned long long)r->node_files_current,(unsigned long long)r->node_files_peak,
      (unsigned long long)r->node_resource_limits.file_descriptors,(unsigned long long)r->node_resource_limits.whole_file_bytes,
      r->node_os_file_error ? "errno" : "none",r->node_os_file_error,domain,raw);
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  if(!code && r->node_enabled){
    --used;count=snprintf(bytes+used,sizeof(bytes)-used,",\"exec_file\":{\"stdout_bytes_limit\":%llu,\"stderr_bytes_limit\":%llu,\"default_kill_signal\":\"%s\"}}",
      (unsigned long long)r->node_resource_limits.exec_stdout_bytes,(unsigned long long)r->node_resource_limits.exec_stderr_bytes,
      IsWindows() ? "SIGKILL" : "SIGTERM");
    if(count<0 || (size_t)count>=sizeof(bytes)-used)code=QAPLET_CONTROL_FAILURE;else used+=count;
  }
  pthread_mutex_unlock(&r->mutex);
  return code ? qaplet_report(d,code) : copy_json(out,bytes,used,d);
}

/* Exact full identities; prefix-only modules never reserve a bare alias.
 * The returned descriptor is immutable supply data, independent of an
 * instance's module limits or successful lazy engine initialization. */
const char *qaplet_node_builtin(const char *name,size_t length,int *registered) {
  *registered=0;
  for(size_t i=0;i<QAPLET_BUILTIN_COUNT;++i){
    const qaplet_builtin_identity *b=&qaplet_builtin_identities[i];
    const char *alias=b->bare ? b->id+5 : NULL;
    if((strlen(b->id)==length && !memcmp(b->id,name,length)) ||
       (alias && strlen(alias)==length && !memcmp(alias,name,length))){
      *registered=b->registered;return b->id;
    }
  }
  return NULL;
}
qaplet_code qaplet_node_register_builtins(qaplet_runtime *r) {
  for(size_t i=0;i<QAPLET_BUILTIN_COUNT;++i)if(qaplet_builtin_identities[i].registered){
    qaplet_code code=qaplet_modules_register_host(r,qaplet_builtin_identities[i].id);if(code)return code;
  }
  return QAPLET_OK;
}
static JSValue is_builtin(JSContext *context,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;
  if(!argc || !JS_IsString(argv[0]))return JS_FALSE;
  size_t length;const char *name=JS_ToCStringLen(context,&length,argv[0]);if(!name)return JS_EXCEPTION;
  int registered=0;qaplet_node_builtin(name,length,&registered);JS_FreeCString(context,name);
  return JS_NewBool(context,registered);
}
static JSValue builtin_modules(JSContext *context) {
  JSValue array=JS_NewArray(context);if(JS_IsException(array))return array;
  uint32_t count=0;
  for(size_t i=0;i<QAPLET_BUILTIN_COUNT;++i){
    const qaplet_builtin_identity *b=&qaplet_builtin_identities[i];if(!b->registered)continue;
    JSValue name=JS_NewString(context,b->bare ? b->id+5 : b->id);
    if(JS_IsException(name) || JS_DefinePropertyValueUint32(context,array,count++,name,JS_PROP_ENUMERABLE)<0)goto failed;
  }
  if(JS_DefinePropertyValueStr(context,array,"length",JS_NewUint32(context,count),0)<0 || JS_PreventExtensions(context,array)<0)goto failed;
  return array;
failed:JS_FreeValue(context,array);return JS_EXCEPTION;
}
JSValue qaplet_node_builtin_value(qaplet_runtime *r,const char *name) {
#ifdef QAPLET_M4_TLS
  if (network_builtin(name)) return network_value(r, name);
#endif
#ifdef QAPLET_NODE_CRYPTO
  if (!strcmp(name, "node:crypto")) return qaplet_node_crypto_value(r);
#endif
  if(!strcmp(name,"node:util"))return qaplet_node_util_value(r);
  if(!strcmp(name,"node:timers") || !strcmp(name,"node:timers/promises"))return qaplet_node_timers_value(r,name);
  if(!strcmp(name,"node:perf_hooks"))return qaplet_node_performance_value(r);
  if(!strcmp(name,"node:fs") || !strcmp(name,"node:fs/promises"))return qaplet_node_files_value(r,name);
  if(!strcmp(name,"node:stream") || !strcmp(name,"node:stream/promises") || !strcmp(name,"node:tty"))return qaplet_node_stream_value(r,name);
  if(!strcmp(name,"node:readline") || !strcmp(name,"node:readline/promises"))return qaplet_node_readline_value(r,name);
  if(!strcmp(name,"node:child_process"))return qaplet_node_child_process_value(r);
  if(!strncmp(name,"node:path",9) || !strcmp(name,"node:url"))return qaplet_node_path_url_value(r,name);
  if(!strcmp(name,"node:buffer"))return qaplet_node_buffer_exports(r);
  JSContext *context=r->context;
  if(!strcmp(name,"node:process"))return qaplet_node_process_value(r);
  if(!strcmp(name,"node:os"))return qaplet_node_os_value(r);
  if(!strcmp(name,"node:events"))return qaplet_node_events_value(r);
  if(strcmp(name,"node:module"))return JS_EXCEPTION;
  if(!JS_IsUndefined(r->node_module_value))return JS_DupValue(context,r->node_module_value);
  JSValue object=JS_NewObject(context);if(JS_IsException(object))return object;
  for(size_t i=0;i<QAPLET_MODULE_EXPORT_COUNT;++i){
    const qaplet_builtin_export *e=&qaplet_module_exports[i];
    JSValue value;
    switch(e->kind){
      case QAPLET_BUILTIN_MODULES:value=builtin_modules(context);break;
      case QAPLET_IS_BUILTIN:value=JS_NewCFunction(context,is_builtin,e->name,1);break;
      case QAPLET_CREATE_REQUIRE:value=JS_NewCFunction(context,qaplet_cjs_create_require,e->name,1);break;
      case QAPLET_SYNC_BUILTIN_ESM_EXPORTS:
        value=JS_NewCFunction(context,qaplet_node_sync_builtin_exports,e->name,0);break;
      default:value=JS_ThrowInternalError(context,"Unknown node:module export kind");break;
    }
    if(JS_IsException(value) || JS_SetPropertyStr(context,object,e->name,value)<0){JS_FreeValue(context,object);return JS_EXCEPTION;}
  }
  r->node_module_value=JS_DupValue(context,object);return object;
}
static int initialize_module(JSContext *context,JSModuleDef *module) {
  qaplet_runtime *r=JS_GetContextOpaque(context);JSValue object=qaplet_node_builtin_value(r,"node:module");
  if(JS_IsException(object))return -1;
  for(size_t i=0;i<QAPLET_MODULE_EXPORT_COUNT;++i){
    if(qaplet_node_builtin_set_export(context,module,object,qaplet_module_exports[i].name)<0){JS_FreeValue(context,object);return -1;}
  }
  return JS_SetModulePrivateValue(context,module,object);
}
JSModuleDef *qaplet_node_builtin_load(qaplet_runtime *r,const char *name) {
#ifdef QAPLET_M4_TLS
  if (network_builtin(name)) return network_load(r, name);
#endif
#ifdef QAPLET_NODE_CRYPTO
  if (!strcmp(name, "node:crypto")) return qaplet_node_crypto_load(r, name);
#endif
  if(!strcmp(name,"node:util"))return qaplet_node_util_load(r);
  if(!strcmp(name,"node:timers") || !strcmp(name,"node:timers/promises"))return qaplet_node_timers_load(r,name);
  if(!strcmp(name,"node:perf_hooks"))return qaplet_node_performance_load(r,name);
  if(!strcmp(name,"node:fs") || !strcmp(name,"node:fs/promises"))return qaplet_node_files_load(r,name);
  if(!strcmp(name,"node:stream") || !strcmp(name,"node:stream/promises") || !strcmp(name,"node:tty"))return qaplet_node_stream_load(r,name);
  if(!strcmp(name,"node:readline") || !strcmp(name,"node:readline/promises"))return qaplet_node_readline_load(r,name);
  if(!strcmp(name,"node:child_process"))return qaplet_node_child_process_load(r);
  if(!strncmp(name,"node:path",9) || !strcmp(name,"node:url"))return qaplet_node_path_url_load(r,name);
  if(!strcmp(name,"node:process") || !strcmp(name,"node:os"))return qaplet_node_process_load(r,name);
  if(!strcmp(name,"node:buffer"))return qaplet_node_buffer_load(r,name);
  if(!strcmp(name,"node:events"))return qaplet_node_events_load(r);
  if(strcmp(name,"node:module"))return NULL;
  JSModuleDef *module=JS_NewCModule(r->context,name,initialize_module);if(!module)return NULL;
  for(size_t i=0;i<QAPLET_MODULE_EXPORT_COUNT;++i)
    if(JS_AddModuleExport(r->context,module,qaplet_module_exports[i].name)<0)return NULL;
  return module;
}
