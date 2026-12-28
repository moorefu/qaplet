/* SPDX-License-Identifier: MIT */
#include "node_resources.h"
#include <limits.h>
#include <stddef.h>
#include <string.h>
qaplet_code qaplet_node_resources_configure(const qaplet_node_resource_limits *input,qaplet_node_resource_limits *out){
  qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  if(input){qaplet_code code=qaplet_check_structure(input,sizeof(*input));if(code)return code;l=*input;}
#define CAP(field,value,max) do { if(!l.field)l.field=(value);if(l.field>(uint64_t)(max))return QAPLET_INVALID_ARGUMENT; } while(0)
#define BYTES(field,value) CAP(field,value,PTRDIFF_MAX)
  /* Counts must fit JS collection indexes and pointer-sized record storage. */
#define COUNT(field,value) CAP(field,value,(SIZE_MAX/sizeof(void *)<INT_MAX ? SIZE_MAX/sizeof(void *) : INT_MAX))
  BYTES(buffer_bytes,8388608);BYTES(backing_bytes,16777216);
  COUNT(stream_objects,128);BYTES(stream_side_bytes,1048576);COUNT(stream_side_items,256);
  BYTES(stream_queued_bytes,8388608);COUNT(stream_queued_items,4096);
  COUNT(file_descriptors,64);BYTES(whole_file_bytes,8388608);BYTES(json_bytes,1048576);
  COUNT(directory_items,4096);BYTES(directory_name_bytes,1048576);COUNT(recursive_depth,64);COUNT(recursive_items,4096);
  BYTES(package_json_bytes,262144);COUNT(package_scopes,256);BYTES(package_metadata_bytes,2097152);
  COUNT(resolver_entries,1024);BYTES(resolver_bytes,1048576);
  COUNT(listeners_per_object,256);COUNT(listeners,4096);
  BYTES(readline_line_bytes,65536);BYTES(readline_paste_bytes,262144);COUNT(readline_history_items,30);
  BYTES(readline_history_bytes,262144);BYTES(readline_escape_bytes,4096);BYTES(text_bytes,1048576);
  BYTES(exec_stdout_bytes,1048576);BYTES(exec_stderr_bytes,1048576);
#undef COUNT
#undef BYTES
#undef CAP
  l.struct_size=sizeof(l);*out=l;return QAPLET_OK;
}
qaplet_code qaplet_get_node_resource_limits(qaplet_runtime *r,qaplet_node_resource_limits *out,qaplet_diagnostic *d){
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->node_enabled)code=QAPLET_UNSUPPORTED;
  else memcpy((char *)out+8,(char *)&r->node_resource_limits+8,sizeof(*out)-8);
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_get_node_resource_snapshot(qaplet_runtime *r,qaplet_node_resource_snapshot *out,qaplet_diagnostic *d){
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  const size_t original_size=offsetof(qaplet_node_resource_snapshot,stream_objects_current);
  const size_t known=out && out->struct_size==original_size ? original_size : sizeof(*out);
  code=qaplet_check_structure(out,known);if(!code && !r)code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->node_enabled)code=QAPLET_UNSUPPORTED;
  else memcpy((char *)out+8,(char *)&r->node_resources+8,known-8);
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_node_listener_reserve(qaplet_runtime *r,uint64_t current){
  if (current >= r->node_resource_limits.listeners_per_object) return QAPLET_RESOURCE_LIMIT;
  pthread_mutex_lock(&r->mutex);
  if (r->node_resources.listeners_current >= r->node_resource_limits.listeners) {
    /* Owner thread only. Unreachable listener cycles still own quota until
       their finalizers retire it. Those finalizers take the runtime mutex. */
    pthread_mutex_unlock(&r->mutex);
    JS_RunGC(r->engine);
    pthread_mutex_lock(&r->mutex);
  }
  if (r->node_resources.listeners_current >= r->node_resource_limits.listeners) {
    pthread_mutex_unlock(&r->mutex);
    return QAPLET_RESOURCE_LIMIT;
  }
  ++r->node_resources.listeners_current;
  if (r->node_resources.listeners_current > r->node_resources.listeners_peak)
    r->node_resources.listeners_peak = r->node_resources.listeners_current;
  pthread_mutex_unlock(&r->mutex);
  return QAPLET_OK;
}
void qaplet_node_listener_retire(qaplet_runtime *r){
  pthread_mutex_lock(&r->mutex);--r->node_resources.listeners_current;pthread_mutex_unlock(&r->mutex);
}
qaplet_code qaplet_node_backing_reserve_locked(qaplet_runtime *r,uint64_t bytes){
  qaplet_code code=QAPLET_OK;
  if(bytes>r->node_resource_limits.backing_bytes-r->node_resources.backing_current_bytes)code=QAPLET_RESOURCE_LIMIT;
  else {r->node_resources.backing_current_bytes+=bytes;if(r->node_resources.backing_current_bytes>r->node_resources.backing_peak_bytes)r->node_resources.backing_peak_bytes=r->node_resources.backing_current_bytes;}
  return code;
}
void qaplet_node_backing_retire_locked(qaplet_runtime *r,uint64_t bytes){
  r->node_resources.backing_current_bytes-=bytes;
}
qaplet_code qaplet_node_backing_reserve(qaplet_runtime *r,uint64_t bytes){
  pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_node_backing_reserve_locked(r,bytes);pthread_mutex_unlock(&r->mutex);return code;
}
void qaplet_node_backing_retire(qaplet_runtime *r,uint64_t bytes){
  pthread_mutex_lock(&r->mutex);qaplet_node_backing_retire_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
}
JSValue qaplet_node_limit_error(JSContext *ctx){
  JS_ThrowRangeError(ctx,"Node resource limit exceeded");JSValue e=JS_GetException(ctx);
  if(JS_IsObject(e) && JS_DefinePropertyValueStr(ctx,e,"code",JS_NewString(ctx,"ERR_QAPLET_LIMIT"),JS_PROP_C_W_E)<0){JS_FreeValue(ctx,e);return JS_EXCEPTION;}
  qaplet_runtime *r=JS_GetContextOpaque(ctx);
  if(r && r->node_module_url_active){JS_FreeValue(ctx,r->module_exception);r->module_exception=JS_DupValue(ctx,e);r->module_exception_code=QAPLET_RESOURCE_LIMIT;}
  return JS_Throw(ctx,e);
}
