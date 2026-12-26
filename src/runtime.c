/* SPDX-License-Identifier: MIT */
#include "runtime_internal.h"
#ifdef QAPLET_M4_TLS
#include "network.h"
#endif
#ifdef QAPLET_INSTALLER
#include "installer.h"
#endif
#include "node_abort.h"
#include "node_timers.h"
#include "cjs.h"
#include "node_resources.h"
#include "node_buffer.h"
#ifdef QAPLET_NODE_CRYPTO
#include "node_crypto.h"
#endif
#include "node_files.h"
#include "node_stream.h"
#include "node_readline.h"
#include "node_events.h"
#include "node_process.h"
#include "node_path_url.h"
#include "node_util.h"
#include "node_module_store.h"
#include "node_warnings.h"
#include "node_checkpoints.h"
#include <stddef.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

/* Own allocation headers keep accounting independent of libc usable-size APIs. */
union qaplet_allocation {
  struct { size_t size; qaplet_allocation *previous, *next; unsigned backing, shared_refs; } record;
  max_align_t alignment;
};
typedef qaplet_allocation allocation;

static void memory_failure(qaplet_runtime *runtime) {
  qaplet_record_termination_locked(runtime, QAPLET_MEMORY_LIMIT);
}

static void *runtime_malloc(qaplet_runtime *runtime, JSMallocState *state, size_t size) {
  if (!size) return NULL;
  pthread_mutex_lock(&runtime->mutex);
  uint64_t current = runtime->snapshot.engine_current_bytes;
  if (size > SIZE_MAX - sizeof(allocation) ||
      size + sizeof(allocation) > runtime->snapshot.limits.engine_heap_bytes - current) {
    memory_failure(runtime);
    pthread_mutex_unlock(&runtime->mutex);
    return NULL;
  }
  allocation *block = malloc(sizeof(*block) + size);
  if (!block) {
    memory_failure(runtime);
    pthread_mutex_unlock(&runtime->mutex);
    return NULL;
  }
  block->record.size = size;
  block->record.backing = block->record.shared_refs = 0;
  block->record.previous = NULL;
  block->record.next = runtime->engine_allocations;
  if (runtime->engine_allocations) runtime->engine_allocations->record.previous = block;
  runtime->engine_allocations = block;
  runtime->snapshot.engine_current_bytes += sizeof(*block) + size;
  if (runtime->snapshot.engine_current_bytes > runtime->snapshot.engine_peak_bytes)
    runtime->snapshot.engine_peak_bytes = runtime->snapshot.engine_current_bytes;
  if(state){state->malloc_count++;state->malloc_size += sizeof(*block) + size;}
  pthread_mutex_unlock(&runtime->mutex);
  return block + 1;
}

static void *engine_malloc(JSMallocState *state,size_t size){return runtime_malloc(state->opaque,state,size);}

static void runtime_free(qaplet_runtime *runtime,JSMallocState *state,void *pointer) {
  if (!pointer) return;
  allocation *block = (allocation *)pointer - 1;
  pthread_mutex_lock(&runtime->mutex);
  if (block->record.previous) block->record.previous->record.next = block->record.next;
  else runtime->engine_allocations = block->record.next;
  if (block->record.next) block->record.next->record.previous = block->record.previous;
  runtime->snapshot.engine_current_bytes -= sizeof(*block) + block->record.size;
  if(state){state->malloc_count--;state->malloc_size -= sizeof(*block) + block->record.size;}
  /* Physical storage retires before its backing capacity becomes available. */
  size_t backing = block->record.backing ? block->record.size : 0;
  free(block);
  runtime->node_resources.backing_current_bytes -= backing;
  pthread_mutex_unlock(&runtime->mutex);
}

static void engine_free(JSMallocState *state,void *pointer){runtime_free(state->opaque,state,pointer);}

static void *engine_realloc(JSMallocState *state, void *pointer, size_t size) {
  if (!pointer) return engine_malloc(state, size);
  if (!size) { engine_free(state, pointer); return NULL; }
  allocation *block = (allocation *)pointer - 1;
  if (size <= block->record.size) return pointer;
  qaplet_runtime *runtime = state->opaque;
  pthread_mutex_lock(&runtime->mutex);
  size_t growth = size - block->record.size;
  if (size > SIZE_MAX - sizeof(*block) ||
      growth > runtime->snapshot.limits.engine_heap_bytes - runtime->snapshot.engine_current_bytes) {
    memory_failure(runtime);
    pthread_mutex_unlock(&runtime->mutex);
    return NULL;
  }
  allocation *grown = realloc(block, sizeof(*block) + size);
  if (!grown) {
    memory_failure(runtime);
    pthread_mutex_unlock(&runtime->mutex);
    return NULL;
  }
  grown->record.size = size;
  if(grown->record.backing){
    runtime->node_resources.backing_current_bytes += growth;
    if(runtime->node_resources.backing_current_bytes > runtime->node_resources.backing_peak_bytes)
      runtime->node_resources.backing_peak_bytes=runtime->node_resources.backing_current_bytes;
  }
  if (grown->record.previous) grown->record.previous->record.next = grown;
  else runtime->engine_allocations = grown;
  if (grown->record.next) grown->record.next->record.previous = grown;
  runtime->snapshot.engine_current_bytes += growth;
  if (runtime->snapshot.engine_current_bytes > runtime->snapshot.engine_peak_bytes)
    runtime->snapshot.engine_peak_bytes = runtime->snapshot.engine_current_bytes;
  state->malloc_size += growth;
  pthread_mutex_unlock(&runtime->mutex);
  return grown + 1;
}

static size_t engine_usable_size(const void *pointer) {
  return pointer ? ((const allocation *)pointer - 1)->record.size : 0;
}

/* Exact adoption of Runtime-owned storage (currently shared buffer data).
 * Ordinary ArrayBuffer data uses inner engine arena suballocations and is
 * observed at that engine boundary instead; never infer it from a range. */
qaplet_code qaplet_engine_backing(qaplet_runtime *r,void *data,size_t required,int adopt){
  qaplet_code code=QAPLET_UNSUPPORTED;
  pthread_mutex_lock(&r->mutex);
  for(allocation *a=r->engine_allocations;a;a=a->record.next)if((void *)(a+1)==data){
    if(!adopt && !a->record.backing){code=QAPLET_OK;break;}
    size_t amount=a->record.backing ? (required>a->record.size ? required-a->record.size : 0) : a->record.size;
    if(amount>r->node_resource_limits.backing_bytes-r->node_resources.backing_current_bytes)code=QAPLET_RESOURCE_LIMIT;
    else {
      code=QAPLET_OK;
      if(adopt && !a->record.backing){
        a->record.backing=1;r->node_resources.backing_current_bytes+=amount;
        if(r->node_resources.backing_current_bytes>r->node_resources.backing_peak_bytes)
          r->node_resources.backing_peak_bytes=r->node_resources.backing_current_bytes;
      }
    }
    break;
  }
  pthread_mutex_unlock(&r->mutex);return code;
}
static void *shared_allocate(void *opaque,size_t size){
  qaplet_runtime *r=opaque;void *p=runtime_malloc(r,NULL,size);
  if(p)((allocation *)p-1)->record.shared_refs=1;
  return p;
}
static void shared_duplicate(void *opaque,void *p){
  qaplet_runtime *r=opaque;pthread_mutex_lock(&r->mutex);
  ++((allocation *)p-1)->record.shared_refs;pthread_mutex_unlock(&r->mutex);
}
static void shared_free(void *opaque,void *p){
  if(!p)return;
  qaplet_runtime *r=opaque;pthread_mutex_lock(&r->mutex);
  unsigned remaining=--((allocation *)p-1)->record.shared_refs;pthread_mutex_unlock(&r->mutex);
  if(!remaining)runtime_free(r,NULL,p);
}

static void discard_unpublished_engine(qaplet_runtime *runtime) {
  /* No user JS, Host modules or external native resources exist during the
   * factory. An allocation refusal can leave a partial engine object graph
   * which is unsafe to traverse (including a freed Context GC header). Reclaim
   * its backing allocations directly. Published instances always use the
   * normal Context/Runtime finalization path in close. */
  allocation *block = runtime->engine_allocations;
  while (block) {
    allocation *next = block->record.next;
    free(block);
    block = next;
  }
  runtime->engine_allocations = NULL;
}

qaplet_code qaplet_owner(qaplet_runtime *runtime) {
  if (!runtime) return QAPLET_INVALID_ARGUMENT;
  if (!pthread_equal(runtime->owner, pthread_self())) return QAPLET_WRONG_THREAD;
  if (runtime->driver_active || runtime->snapshot.phase == QAPLET_PHASE_RUNNING) return QAPLET_BUSY;
  return QAPLET_OK;
}
qaplet_code qaplet_resource_owner(qaplet_runtime *runtime) {
  if (runtime && runtime->bridge_active && !qaplet_in_notify && pthread_equal(runtime->owner,pthread_self())) return QAPLET_OK;
  return qaplet_owner(runtime);
}

qaplet_lifecycle qaplet_get_lifecycle(qaplet_runtime *runtime) {
  pthread_mutex_lock(&runtime->mutex);
  qaplet_lifecycle lifecycle = runtime->snapshot.lifecycle;
  pthread_mutex_unlock(&runtime->mutex);
  return lifecycle;
}
qaplet_code qaplet_operation_data_reserve_locked(qaplet_runtime *r,size_t bytes) {
  if (bytes>r->m2_limits.operation_data_bytes-r->operation_data_current)
    return QAPLET_RESOURCE_LIMIT;
  r->operation_data_current+=bytes;
  if (r->operation_data_current>r->operation_data_peak) r->operation_data_peak=r->operation_data_current;
  return QAPLET_OK;
}
void qaplet_operation_data_retire_locked(qaplet_runtime *r,size_t bytes) {
  r->operation_data_current-=bytes;
}
qaplet_code qaplet_operation_reserve_locked(qaplet_runtime *r,size_t bytes) {
  if (r->operations_current>=r->m2_limits.operations)return QAPLET_RESOURCE_LIMIT;
  qaplet_code code=qaplet_operation_data_reserve_locked(r,bytes);if(code)return code;
  ++r->operations_current;
  if (r->operations_current>r->operations_peak) r->operations_peak=r->operations_current;
  return QAPLET_OK;
}
void qaplet_operation_retire_locked(qaplet_runtime *r,size_t bytes) {
  --r->operations_current; qaplet_operation_data_retire_locked(r,bytes);
}

qaplet_code qaplet_query_abi(qaplet_abi *output) {
  if (qaplet_in_notify) return QAPLET_BUSY;
  qaplet_code code = qaplet_check_structure(output, sizeof(*output));
  if (!code) output->capabilities = QAPLET_CAP_LIFECYCLE | QAPLET_CAP_SYNC_SCRIPT |
      QAPLET_CAP_SCALAR_RESULT | QAPLET_CAP_OWNER_THREAD | QAPLET_CAP_POD_SNAPSHOT |
      QAPLET_CAP_RESOURCE_BASE | QAPLET_CAP_COPIED_VALUES | QAPLET_CAP_PROMISE_JOBS |
      QAPLET_CAP_FILE_MODULES | QAPLET_CAP_EXECUTION_BUDGETS | QAPLET_CAP_MODULE_POLICY | QAPLET_CAP_HOST_MODULES |
      QAPLET_CAP_POD_EVENTS | QAPLET_CAP_RUNTIME_SNAPSHOT | QAPLET_CAP_M2_RUNTIME | QAPLET_CAP_M2_WAIT | QAPLET_CAP_M2_TIMERS | QAPLET_CAP_M2_WORK | QAPLET_CAP_HOST_NOTIFY | QAPLET_CAP_PROCESS | QAPLET_CAP_PROCESS_IO | QAPLET_CAP_STDIO | QAPLET_CAP_TTY | QAPLET_CAP_RESOURCE_LIMITS | QAPLET_CAP_COOPERATIVE_STOP;
  return code;
}

qaplet_code qaplet_create(const qaplet_config *config, qaplet_runtime **output,
                         qaplet_diagnostic *diagnostic) {
  return qaplet_create_internal(config, NULL, output, diagnostic, NULL);
}

static qaplet_m3_limits node_limits(const qaplet_m3_limits *input) {
  qaplet_m3_limits l=*input;
  if(!l.env_pairs)l.env_pairs=1024;
  if(!l.env_bytes)l.env_bytes=1048576;
  if(!l.argv_items)l.argv_items=256;
  if(!l.argv_bytes)l.argv_bytes=1048576;
  if(!l.path_bytes)l.path_bytes=32768;
  return l;
}
static qaplet_code node_text(qaplet_string s,uint64_t limit) {
  if((!s.data && s.length) || s.length==SIZE_MAX)return QAPLET_INVALID_ARGUMENT;
  if(s.length>limit)return QAPLET_RESOURCE_LIMIT;
  if(s.length && memchr(s.data,0,s.length))return QAPLET_INVALID_ARGUMENT;
  return qaplet_utf8_valid(s.data,s.length) ? QAPLET_OK : QAPLET_INVALID_UTF8;
}
static qaplet_code create_internal_m3(const qaplet_config *,const qaplet_m2_config *,const qaplet_m3_config *,
                                     const qaplet_node_resource_limits *,qaplet_runtime **,qaplet_diagnostic *,qaplet_m2_diagnostic *,unsigned);
static qaplet_code create_m3(const qaplet_m3_config *c,const qaplet_node_resource_limits *resources,qaplet_runtime **out,qaplet_diagnostic *d,qaplet_m2_diagnostic *detail,unsigned cli_stdio) {
  if(out)*out=NULL;
  qaplet_code code=qaplet_check_diagnostic(d);
  if(code)return code;
  code=qaplet_check_structure(c,sizeof(*c));
  if(!code)code=qaplet_check_structure(&c->limits,sizeof(c->limits));
  if(!code)code=qaplet_check_structure(&c->base,sizeof(c->base));
  if(!code)code=qaplet_check_structure(&c->base.limits,sizeof(c->base.limits));
  if(!code)code=qaplet_check_structure(&c->native,sizeof(c->native));
  if(!code)code=qaplet_check_structure(&c->native.limits,sizeof(c->native.limits));
  if(code)return qaplet_report(d,code);
  if(!out || c->flags || c->reserved[0] || c->reserved[1] || c->reserved[2] || c->reserved[3] ||
     c->mode!=QAPLET_MODE_NODE || (!c->env && c->env_count) || (!c->base.argv && c->base.argc))
    return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  for(unsigned i=0;i<3;++i)if(c->stdio[i]!=QAPLET_NODE_STDIO_ATTACH && c->stdio[i]!=QAPLET_NODE_STDIO_IGNORE)
    return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  if(c->base.limits.pump_jobs>256 || c->base.limits.pump_events>32 || c->native.limits.pump_io_bytes>256u*1024)
    return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  qaplet_m3_limits l=node_limits(&c->limits);
  if(l.env_pairs>INT_MAX || l.argv_items>INT_MAX || l.env_bytes>PTRDIFF_MAX ||
     l.argv_bytes>PTRDIFF_MAX || l.path_bytes>PTRDIFF_MAX ||
     l.env_pairs>SIZE_MAX/sizeof(qaplet_string) || l.argv_items>SIZE_MAX/sizeof(qaplet_string))
    return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  if(c->env_count>l.env_pairs || c->base.argc>l.argv_items)return qaplet_report(d,QAPLET_RESOURCE_LIMIT);
  uint64_t total=0;
  for(size_t i=0;i<c->env_count;++i){
    qaplet_string s=c->env[i];code=node_text(s,l.env_bytes);
    if(!code && (!s.length || s.data[0]=='=' || !memchr(s.data,'=',s.length)))code=QAPLET_INVALID_ARGUMENT;
    if(!code && (total>=l.env_bytes || s.length>l.env_bytes-total-1))code=QAPLET_RESOURCE_LIMIT;
    if(code)return qaplet_report(d,code);
    total+=s.length+1;
  }
  total=0;
  for(size_t i=0;i<c->base.argc;++i){
    qaplet_string s=c->base.argv[i];code=node_text(s,l.argv_bytes);
    if(!code && (total>=l.argv_bytes || s.length>l.argv_bytes-total-1))code=QAPLET_RESOURCE_LIMIT;
    if(code)return qaplet_report(d,code);
    total+=s.length+1;
  }
  code=node_text((qaplet_string){c->base.cwd,c->base.cwd_length},l.path_bytes);
  if(!code)code=node_text(c->host_executable,l.path_bytes);
  if(!code)code=node_text(c->launcher,l.path_bytes);
  if(code)return qaplet_report(d,code);
  qaplet_node_resource_limits normalized=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  code=qaplet_node_resources_configure(resources,&normalized);
  if(code)return qaplet_report(d,code);
  return create_internal_m3(&c->base,&c->native,c,&normalized,out,d,detail,cli_stdio);
}
qaplet_code qaplet_create_m3(const qaplet_m3_config *c,qaplet_runtime **out,qaplet_diagnostic *d){return create_m3(c,NULL,out,d,NULL,0);}
qaplet_code qaplet_create_m3_cli(const qaplet_m3_config *c,unsigned leased,qaplet_runtime **out,qaplet_diagnostic *d){
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
#ifdef QAPLET_INSTALLER
  /* One private slot and its payload root in addition to the archive tree. */
  limits.recursive_items = INSTALL_TREE_LIMIT + 2;
#endif
  return create_m3(c,&limits,out,d,NULL,QAPLET_NODE_CLI_STDIO|leased);
}
qaplet_code qaplet_create_m3_with_diagnostic(const qaplet_m3_config *c,qaplet_runtime **out,qaplet_m2_diagnostic *detail,qaplet_diagnostic *d){
  if(out)*out=NULL;qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  if(!detail)return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  return qaplet_create_m3_with_resources(c,NULL,out,detail,d);
}
qaplet_code qaplet_create_m3_with_resources(const qaplet_m3_config *c,const qaplet_node_resource_limits *resources,qaplet_runtime **out,qaplet_m2_diagnostic *detail,qaplet_diagnostic *d){
  if(out)*out=NULL;qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  if(!detail)return create_m3(c,resources,out,d,NULL,0);
  code=qaplet_check_structure(detail,sizeof(*detail));if(code)return qaplet_report(d,code);
  qaplet_m2_diagnostic value=QAPLET_M2_DIAGNOSTIC_INIT;value.native_state=QAPLET_NATIVE_QUIESCENT;
  code=create_m3(c,resources,out,d,&value,0);value.primary_reason=code;
  value.creation_rollback=!code ? QAPLET_ROLLBACK_NONE : out && *out ? QAPLET_ROLLBACK_INCOMPLETE : QAPLET_ROLLBACK_COMPLETE;
  if(!code)value.native_state=QAPLET_NATIVE_RUNNING;
  memcpy((char *)detail+8,(char *)&value+8,sizeof(value)-8);return code;
}
static qaplet_code node_copy(qaplet_runtime *r,qaplet_string input,qaplet_string *output) {
  char *copy=qaplet_native_alloc(r,input.length+1);
  if(!copy)return QAPLET_MEMORY_LIMIT;
  if(input.length)memcpy(copy,input.data,input.length);
  *output=(qaplet_string){copy,input.length};return QAPLET_OK;
}
qaplet_code qaplet_node_init(qaplet_runtime *r) {
  const qaplet_m3_config *c=r->node_factory;
  r->node=(qaplet_m3_snapshot)QAPLET_M3_SNAPSHOT_INIT;
  r->node.mode=QAPLET_MODE_NODE;r->node.partial=1;r->node.limits=node_limits(&c->limits);
  r->node.argc=c->base.argc;r->node.env_count=c->env_count;
  memcpy(r->node.stdio,c->stdio,sizeof(c->stdio));
  if(strlen(r->initial_cwd)>r->node.limits.path_bytes)return QAPLET_RESOURCE_LIMIT;
  qaplet_code code=node_copy(r,c->host_executable,&r->node_host);
  if(!code)code=node_copy(r,c->launcher,&r->node_launcher);
  if(!code && c->env_count){
    r->node_env=qaplet_native_alloc(r,c->env_count*sizeof(*r->node_env));
    if(!r->node_env)code=QAPLET_MEMORY_LIMIT;
    for(size_t i=0;i<c->env_count && !code;++i)code=node_copy(r,c->env[i],&r->node_env[i]);
  }
  /* Borrow only safe routes. No IO/helpers are started by mapping a route.
   * Terminals use the existing exclusive lease and preserve original modes. */
  qaplet_io_endpoint terminals[3];unsigned count=0;
  for(uint32_t stream=0;stream<3 && !code;++stream)if(c->stdio[stream]==QAPLET_NODE_STDIO_ATTACH){
    qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
    qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;
    code=qaplet_stdio_inspect(r,stream,&info,NULL);
    if(!code && (info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE)){
      qaplet_tty_options options=QAPLET_TTY_OPTIONS_INIT;
      qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;
      code=QAPLET_UNSUPPORTED;
      for(unsigned i=0;i<count && code==QAPLET_UNSUPPORTED;++i)
        code=qaplet_tty_join(r,&terminals[i],stream,&options,&endpoint,&status,NULL);
      if(code==QAPLET_UNSUPPORTED){code=qaplet_tty_acquire(r,stream,&options,&endpoint,&status,NULL);if(!code)terminals[count++]=endpoint;}
      if(code && status.error){r->primary_error=status.error;r->node_primary_error_domain=status.error_domain;}
    }else if(!code){
      code=qaplet_stdio_attach(r,stream,&endpoint,&info,NULL);
      if(code && info.error){r->primary_error=info.error;r->node_primary_error_domain=info.error_domain;}
    }
  }
  return code;
}
void qaplet_node_dispose(qaplet_runtime *r) {
  qaplet_node_process_view_dispose(r);
  if(r->node_env){
    for(size_t i=0;i<r->node.env_count;++i)qaplet_native_free(r,(void *)r->node_env[i].data,r->node_env[i].length+1);
    qaplet_native_free(r,r->node_env,r->node.env_count*sizeof(*r->node_env));r->node_env=NULL;
  }
  qaplet_native_free(r,(void *)r->node_host.data,r->node_host.length+1);r->node_host=(qaplet_string){0};
  qaplet_native_free(r,(void *)r->node_launcher.data,r->node_launcher.length+1);r->node_launcher=(qaplet_string){0};
}
qaplet_code qaplet_get_m3_snapshot(qaplet_runtime *r,qaplet_m3_snapshot *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->node_enabled)code=QAPLET_UNSUPPORTED;
  else{
    qaplet_m3_snapshot s=r->node;
    s.lifecycle=r->snapshot.lifecycle;s.phase=r->snapshot.phase;s.termination_reason=r->snapshot.termination_reason;
    s.cleanup_reason=r->cleanup_reason;s.native_state=r->native_state;
    s.base_limits=r->snapshot.limits;s.native_limits=r->m2_limits;
    s.native_current_bytes=r->snapshot.native_current_bytes;s.native_handles=r->native_handles;
    memcpy((char *)out+8,(char *)&s+8,sizeof(s)-8);
  }
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_get_m3_string(qaplet_runtime *r,qaplet_m3_string_kind kind,size_t index,qaplet_result *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=qaplet_check_structure(out,sizeof(*out));
  if(!code && (!out->buffer && out->capacity))code=QAPLET_INVALID_ARGUMENT;
  if(!code)code=qaplet_owner(r);
  if(!code && !r->node_enabled)code=QAPLET_UNSUPPORTED;
  if(code)return qaplet_report(d,code);
  if(kind==QAPLET_M3_CURRENT_ENV || kind==QAPLET_M3_CURRENT_CWD || kind==QAPLET_M3_CURRENT_DRIVE_CWD || kind==QAPLET_M3_ACTUAL_EXECUTABLE)
    return qaplet_report(d,qaplet_node_process_read(r,kind,index,out));
  qaplet_string s={0};
  if(kind==QAPLET_M3_ARGV && index<r->initial_argc)s=r->initial_argv[index];
  else if(kind==QAPLET_M3_ENV && index<r->node.env_count)s=r->node_env[index];
  else if(!index && kind==QAPLET_M3_CWD)s=(qaplet_string){r->initial_cwd,strlen(r->initial_cwd)};
  else if(!index && kind==QAPLET_M3_HOST_EXECUTABLE)s=r->node_host;
  else if(!index && kind==QAPLET_M3_LAUNCHER)s=r->node_launcher;
  else return qaplet_report(d,QAPLET_INVALID_ARGUMENT);
  out->type=QAPLET_VALUE_STRING;out->length=s.length;out->code=QAPLET_OK;
  if(out->capacity<s.length)return qaplet_report(d,QAPLET_BUFFER_TOO_SMALL);
  if(s.length)memcpy(out->buffer,s.data,s.length);
  return qaplet_report(d,QAPLET_OK);
}

qaplet_code qaplet_create_internal(const qaplet_config *config, const qaplet_m2_config *m2,
                                  qaplet_runtime **output, qaplet_diagnostic *diagnostic,
                                  qaplet_m2_diagnostic *detail) {
  return create_internal_m3(config,m2,NULL,NULL,output,diagnostic,detail,0);
}
static qaplet_code create_internal_m3(const qaplet_config *config, const qaplet_m2_config *m2,
                                  const qaplet_m3_config *node,
                                  const qaplet_node_resource_limits *resources,
                                  qaplet_runtime **output, qaplet_diagnostic *diagnostic,
                                  qaplet_m2_diagnostic *detail,unsigned cli_stdio) {
  if (output) *output = NULL;
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(config, sizeof(*config));
  if (!code) code = qaplet_check_structure(&config->limits, sizeof(config->limits));
  if (code) return qaplet_report(diagnostic, code);
  if (!output || config->flags || config->reserved[0] || config->reserved[1] ||
      config->reserved[2] || config->reserved[3]) return qaplet_report(diagnostic, QAPLET_INVALID_ARGUMENT);
  code = qaplet_check_runtime_config(config);
  if (code) return qaplet_report(diagnostic, code);
  qaplet_limits limits = config->limits;
  if (!limits.engine_heap_bytes) limits.engine_heap_bytes = 64u * 1024 * 1024;
  if (!limits.engine_stack_bytes) limits.engine_stack_bytes = 1024u * 1024;
  if (!limits.native_storage_bytes) limits.native_storage_bytes = 16u * 1024 * 1024;
  if (!limits.source_bytes) limits.source_bytes = 4u * 1024 * 1024;
  if (!limits.module_count) limits.module_count = 256;
  if (limits.module_count < 2) return qaplet_report(diagnostic, QAPLET_INVALID_ARGUMENT);
  if (!limits.source_cache_bytes) limits.source_cache_bytes = 32u * 1024 * 1024;
  if (!limits.execution_timeout_ms) limits.execution_timeout_ms = 30000;
  if (!limits.execution_dispatches) limits.execution_dispatches = 100000;
  if (!limits.event_queue_slots) limits.event_queue_slots = 256;
  if (!limits.event_payload_bytes) limits.event_payload_bytes = 1024;
  if (!limits.bridge_value_bytes) limits.bridge_value_bytes = QAPLET_VALUE_BYTES_MAX;
  if (!limits.host_arguments) limits.host_arguments = QAPLET_HOST_ARGUMENTS_MAX;
  if (!limits.pump_jobs) limits.pump_jobs = 256;
  if (!limits.pump_events) limits.pump_events = 32;
  code = qaplet_events_check_limits(&limits);
  if (code) return qaplet_report(diagnostic, code);
  if (limits.execution_timeout_ms > UINT64_MAX / 1000000)
    return qaplet_report(diagnostic, QAPLET_INVALID_ARGUMENT);
  if (limits.engine_heap_bytes > SIZE_MAX || limits.engine_stack_bytes > PTRDIFF_MAX ||
      limits.native_storage_bytes > SIZE_MAX || limits.source_bytes >= SIZE_MAX ||
      limits.module_count > SIZE_MAX || limits.source_cache_bytes >= SIZE_MAX ||
      limits.bridge_value_bytes >= SIZE_MAX || limits.host_arguments > INT_MAX ||
      limits.host_arguments > SIZE_MAX / (sizeof(qaplet_result) + sizeof(qaplet_value) + sizeof(void *)))
    return qaplet_report(diagnostic, QAPLET_INVALID_ARGUMENT);
  qaplet_m2_limits m2_limits = QAPLET_M2_LIMITS_INIT;
  if (m2) {
    code = qaplet_m2_configure(m2, &limits, &m2_limits);
    if (code) return qaplet_report(diagnostic, code);
  }
  if (limits.native_storage_bytes < sizeof(qaplet_runtime))
    return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  qaplet_runtime *runtime = calloc(1, sizeof(*runtime));
  if (!runtime) return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  atomic_init(&runtime->published_core_reason,QAPLET_OK);
  runtime->owner = pthread_self();
  runtime->wake_fd[0] = runtime->wake_fd[1] = -1;
  runtime->m2_enabled = m2 != NULL;
  runtime->node_enabled = node != NULL;
  runtime->node_events_value = JS_UNDEFINED;
  runtime->node_process_value = runtime->node_os_value = runtime->node_warning_printer = runtime->node_os_error_proto = JS_UNDEFINED;
  runtime->node_exit_hooks = JS_UNDEFINED;
  runtime->node_path_value = JS_UNDEFINED;
  runtime->node_files_value = JS_UNDEFINED;
  runtime->node_timers_value = JS_UNDEFINED;
  runtime->node_abort_service = JS_UNDEFINED;
  runtime->node_stream_value = runtime->node_stream_service = JS_UNDEFINED;
  runtime->node_readline_value = JS_UNDEFINED;
  runtime->node_stream_stdio = runtime->node_child_process_value = JS_UNDEFINED;
  runtime->node_util_value = JS_UNDEFINED;
  runtime->node_url_value = JS_UNDEFINED;
  runtime->node_default_max_listeners = 10;
  runtime->node_factory = node;
  runtime->node_cli_stdio = cli_stdio;
  runtime->node_performance_exports=JS_UNDEFINED;
  if(resources)runtime->node_resource_limits=*resources;
  runtime->node_resources=(qaplet_node_resource_snapshot)QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  if(node){runtime->node=(qaplet_m3_snapshot)QAPLET_M3_SNAPSHOT_INIT;runtime->node.mode=QAPLET_MODE_NODE;runtime->node.partial=1;runtime->node.limits=node_limits(&node->limits);}
  runtime->m2_limits = m2_limits;
  runtime->native_state = QAPLET_NATIVE_RUNNING;
  int mutex_error = pthread_mutex_init(&runtime->mutex, NULL);
  if (mutex_error) {
    if (detail) {
      detail->primary_error_domain = QAPLET_ERROR_DOMAIN_ERRNO;
      detail->primary_error = mutex_error;
    }
    free(runtime);
    return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  }
  if (runtime->m2_enabled) {
    pthread_condattr_t attributes;
    int error = pthread_condattr_init(&attributes);
    if (!error) {
      error = pthread_condattr_setclock(&attributes, CLOCK_MONOTONIC);
      if (!error) error = pthread_cond_init(&runtime->native_condition, &attributes);
      pthread_condattr_destroy(&attributes);
    }
    if (error) {
      if (detail) {
        detail->primary_error_domain = QAPLET_ERROR_DOMAIN_ERRNO;
        detail->primary_error = error;
      }
      pthread_mutex_destroy(&runtime->mutex);
      free(runtime);
      return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
    }
  }
  runtime->snapshot = (qaplet_snapshot)QAPLET_SNAPSHOT_INIT;
  runtime->snapshot.limits = limits;
  runtime->snapshot.native_current_bytes = runtime->snapshot.native_peak_bytes = sizeof(*runtime);
  if(node){
    pthread_mutex_lock(&runtime->mutex);
    int valid=qaplet_clock_locked(runtime,&runtime->node_execution.created_ns);
    pthread_mutex_unlock(&runtime->mutex);
    if(!valid){
      if(detail){detail->primary_error_domain=detail->control_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;detail->primary_error=detail->control_error=runtime->control_error;}
      pthread_cond_destroy(&runtime->native_condition);pthread_mutex_destroy(&runtime->mutex);free(runtime);
      return qaplet_report(diagnostic,QAPLET_CONTROL_FAILURE);
    }
  }
  runtime->result = (qaplet_result)QAPLET_RESULT_INIT;
  const JSMallocFunctions allocator = {engine_malloc, engine_free, engine_realloc, engine_usable_size};
  runtime->engine = JS_NewRuntime2(&allocator, runtime);
  if (runtime->engine) {
    if(node){const JSSharedArrayBufferFunctions shared={shared_allocate,shared_free,shared_duplicate,runtime};JS_SetSharedArrayBufferFunctions(runtime->engine,&shared);}
    JS_SetRuntimeOpaque(runtime->engine,runtime);
    JS_SetMaxStackSize(runtime->engine, (size_t)limits.engine_stack_bytes);
    runtime->context = JS_NewContext(runtime->engine);
  }
  if (!runtime->context || runtime->snapshot.lifecycle == QAPLET_FAILED || qaplet_values_init(runtime)) {
    discard_unpublished_engine(runtime);
    if (runtime->m2_enabled) pthread_cond_destroy(&runtime->native_condition);
    pthread_mutex_destroy(&runtime->mutex);
    free(runtime);
    return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  }
  qaplet_execution_init(runtime);
  runtime->node_module_value=JS_UNDEFINED;
  runtime->event_handler = JS_UNDEFINED;
  JS_SetContextOpaque(runtime->context, runtime);
  code = qaplet_modules_init(runtime, config);
  if (!code) code = qaplet_events_init(runtime);
  if (!code) code = qaplet_loop_init(runtime);
  if (!code) code = qaplet_process_init(runtime);
  if (!code) code = qaplet_timers_init(runtime);
  if (!code && node) code = qaplet_node_events_init(runtime);
  if (!code && node && JS_AddIntrinsicErrorStackCapture(runtime->context) < 0)
    code = QAPLET_MEMORY_LIMIT;
  if (!code && node) code = qaplet_node_init(runtime);
  if (!code && node) code = qaplet_node_process_init(runtime);
  if (!code && node) code = qaplet_node_checkpoints_init(runtime);
  if (!code && node) code = qaplet_node_execution_init(runtime);
  if (!code && node) code = qaplet_node_abort_init(runtime);
  if (!code && node) code = qaplet_node_timers_init(runtime);
  if (!code && node) code = qaplet_node_buffer_init(runtime);
#ifdef QAPLET_NODE_CRYPTO
  if (!code && node) code = qaplet_node_crypto_init(runtime);
#endif
  if (!code && node) code = qaplet_node_stream_init(runtime);
  if (!code && node) code = qaplet_node_readline_init(runtime);
  if (!code && node) code = qaplet_node_child_process_init(runtime);
  if (!code && node) code = qaplet_node_util_init(runtime);
  if (!code && node) code = qaplet_node_path_url_init(runtime);
  if (!code && node) code = qaplet_node_module_store_init(runtime);
  if (!code && node) code = qaplet_node_files_init(runtime);
#ifdef QAPLET_INSTALLER
  if (!code && node) code = installer_init(runtime);
#endif
#ifdef QAPLET_M4_TLS
  if (!code && node) code = network_init(runtime);
#endif
  runtime->node_factory = NULL;
  if (!code) code = qaplet_execution_check(runtime);
  if (code) {
    if(node){
      /* Failed restoration cannot permit freeing physically retained state. */
      qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
      if(code==QAPLET_CONTROL_FAILURE && !runtime->primary_error)runtime->primary_error=runtime->control_error;
      qaplet_close(runtime,NULL);
      qaplet_quiesce(runtime,0,&drive,NULL);
      if(detail){
        qaplet_get_m2_diagnostic(runtime,detail,NULL);
        if(runtime->primary_error){detail->primary_error=runtime->primary_error;detail->primary_error_domain=runtime->node_primary_error_domain ? runtime->node_primary_error_domain : QAPLET_ERROR_DOMAIN_ERRNO;}
      }
      if(drive.reason==QAPLET_DRIVE_QUIESCENT)qaplet_destroy(runtime,NULL);
      else *output=runtime;
      return qaplet_report(diagnostic,code);
    }
    int primary_error = code == QAPLET_CONTROL_FAILURE ? runtime->control_error : 0;
    qaplet_loop_shutdown(runtime);
    qaplet_process_close(runtime);
    if (detail) {
      detail->primary_error_domain = primary_error ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE;
      detail->primary_error = primary_error;
      detail->control_error_domain = runtime->control_error ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE;
      detail->control_error = runtime->control_error;
      detail->cleanup_reason = runtime->cleanup_reason;
      detail->cleanup_error_domain = runtime->cleanup_error ? QAPLET_ERROR_DOMAIN_ERRNO : QAPLET_ERROR_DOMAIN_NONE;
      detail->cleanup_error = runtime->cleanup_error;
      detail->native_uncertain_handles = runtime->native_uncertain_handles;
      detail->native_state = runtime->native_state;
    }
    qaplet_events_dispose(runtime);
    qaplet_modules_dispose(runtime);
    qaplet_execution_dispose(runtime);
    qaplet_cjs_release(runtime);
    JS_FreeValue(runtime->context,runtime->node_module_value);
    runtime->node_module_value=JS_UNDEFINED;
#ifdef QAPLET_NODE_CRYPTO
    builtin_release(runtime->context, &runtime->node_crypto);
#endif
    qaplet_runtime_snapshot_dispose(runtime);
    qaplet_node_dispose(runtime);
    discard_unpublished_engine(runtime);
    qaplet_cjs_dispose(runtime);
    if (runtime->m2_enabled) pthread_cond_destroy(&runtime->native_condition);
    pthread_mutex_destroy(&runtime->mutex);
    free(runtime);
    return qaplet_report(diagnostic, code);
  }
  *output = runtime;
  return qaplet_report(diagnostic, QAPLET_OK);
}

qaplet_code qaplet_eval(qaplet_runtime *runtime, const char *source, size_t length,
                       qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  return qaplet_eval_filename(runtime, source, length, "<eval>", NULL, NULL, progress, diagnostic);
}

qaplet_code qaplet_eval_with_options(qaplet_runtime *runtime, const char *source, size_t length,
                                    const qaplet_execution_options *options,
                                    qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  return qaplet_eval_filename(runtime, source, length, "<eval>", options, NULL, progress, diagnostic);
}

qaplet_code qaplet_eval_filename(qaplet_runtime *runtime, const char *source, size_t length,
                               const char *filename, const qaplet_execution_options *options,
                               const qaplet_execution_budget *prepared,
                               qaplet_progress *progress, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(progress, sizeof(*progress));
  if (!code) code = qaplet_check_execution_options(NULL, options);
  if (!code && !source && length) code = QAPLET_INVALID_ARGUMENT;
  if (!code) code = qaplet_owner(runtime);
  if (!code && qaplet_get_lifecycle(runtime) != QAPLET_OPEN) code = QAPLET_BAD_STATE;
  if (!code && !runtime->node_enabled && runtime->snapshot.phase == QAPLET_PHASE_PENDING) code = QAPLET_BUSY;
  if (!code) code = qaplet_check_execution_options(runtime, options);
  if (!code && length > runtime->snapshot.limits.source_bytes) code = QAPLET_SOURCE_TOO_LARGE;
  if (!code && !qaplet_utf8_valid(source, length)) code = QAPLET_INVALID_UTF8;
  if (!code && runtime->node_enabled) code = QAPLET_UNSUPPORTED;
  qaplet_execution_budget budget;
  if (!code && !prepared) {
    code = qaplet_execution_prepare(runtime, options, &budget);
    prepared = &budget;
  }
  if (code) return qaplet_report(diagnostic, code);
  /* A source copy is native SDK storage, separate from the engine allocator. */
  char *copy = qaplet_native_alloc(runtime, length + 1);
  if (!copy) return qaplet_report(diagnostic, QAPLET_MEMORY_LIMIT);
  code = qaplet_execution_begin(runtime, prepared);
  if (code) {
    qaplet_native_free(runtime, copy, length + 1);
    return qaplet_report(diagnostic, code);
  }
  runtime->module_execution = 0;
  if (length) memcpy(copy, source, length);
  copy[length] = 0;
  JSValue value = JS_Eval(runtime->context, copy, length, filename, JS_EVAL_TYPE_GLOBAL);
  code = qaplet_execution_check(runtime);
  if (JS_IsException(value)) {
    JSValue exception = JS_GetException(runtime->context);
    if (!code) qaplet_capture_exception(runtime, exception);
    if (!code) code = qaplet_module_exception_code(runtime, exception);
    JS_FreeValue(runtime->context, exception);
  } else if (!code && (int)JS_PromiseState(runtime->context, value) >= 0) {
    runtime->entry_promise = JS_DupValue(runtime->context, value);
  } else if (!code) code = qaplet_store_scalar(runtime, value);
  JS_FreeValue(runtime->context, value);
  qaplet_native_free(runtime, copy, length + 1);
  pthread_mutex_lock(&runtime->mutex);
  runtime->execution_code = code;
  pthread_mutex_unlock(&runtime->mutex);
  code = qaplet_execution_checkpoint(runtime, progress, 1);
  return qaplet_report_result(runtime, diagnostic, code);
}

qaplet_code qaplet_get_snapshot(qaplet_runtime *runtime, qaplet_snapshot *output,
                               qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(output, sizeof(*output));
  if (!code && !runtime) code = QAPLET_INVALID_ARGUMENT;
  if (!code) {
    pthread_mutex_lock(&runtime->mutex);
    memcpy((char *)output + 8, (char *)&runtime->snapshot + 8, sizeof(*output) - 8);
    pthread_mutex_unlock(&runtime->mutex);
  }
  return qaplet_report(diagnostic, code);
}

qaplet_code qaplet_close(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_owner(runtime);
  if (code) return qaplet_report(diagnostic, code);
  qaplet_driver_set(runtime, 1);
  if (qaplet_get_lifecycle(runtime) != QAPLET_CLOSED) {
#ifdef QAPLET_M4_TLS
    network_release(runtime);
#endif
#ifdef QAPLET_INSTALLER
    installer_release(runtime);
#endif
    qaplet_node_files_release(runtime);
    qaplet_node_timers_release(runtime);
    qaplet_work_close(runtime);
    qaplet_node_warnings_shutdown(runtime);
    qaplet_loop_shutdown(runtime);
    qaplet_process_close(runtime);
    qaplet_events_dispose(runtime);
    qaplet_execution_dispose(runtime);
    qaplet_cjs_release(runtime);
    JS_FreeValue(runtime->context,runtime->node_module_value);
    runtime->node_module_value=JS_UNDEFINED;
#ifdef QAPLET_NODE_CRYPTO
    builtin_release(runtime->context, &runtime->node_crypto);
#endif
    qaplet_modules_dispose(runtime);
    qaplet_values_dispose(runtime);
    qaplet_node_readline_release(runtime);
    JS_FreeValue(runtime->context,runtime->node_child_process_value);
    runtime->node_child_process_value=JS_UNDEFINED;
    qaplet_node_util_release(runtime);
    qaplet_node_stream_release(runtime);
    qaplet_node_buffer_dispose(runtime);
    qaplet_node_events_shutdown(runtime);
    qaplet_node_process_release(runtime);
    qaplet_node_execution_dispose(runtime);
    qaplet_node_path_url_release(runtime);
    qaplet_node_events_release(runtime);
    qaplet_node_abort_release(runtime);
    JS_FreeContext(runtime->context);
    JS_FreeRuntime(runtime->engine);
    qaplet_node_abort_dispose(runtime);
    qaplet_cjs_dispose(runtime);
    /* Function descriptors/code/userdata remain reachable through engine close. */
    qaplet_host_dispose(runtime);
    runtime->context = NULL;
    runtime->engine = NULL;
    runtime->has_result = 0;
    pthread_mutex_lock(&runtime->mutex);
    if(runtime->node_enabled && runtime->node.application==QAPLET_APP_RUNNING){
      runtime->node.application=QAPLET_APP_FINISHED;
      runtime->node.application_reason=runtime->snapshot.termination_reason==QAPLET_EXECUTION_STOPPED ? QAPLET_APP_REASON_STOP :
        runtime->snapshot.termination_reason ? QAPLET_APP_REASON_CORE_FAILURE : QAPLET_APP_REASON_CLOSED;
    }
    runtime->snapshot.lifecycle = QAPLET_CLOSED;
    runtime->snapshot.phase = QAPLET_PHASE_IDLE;
    runtime->native_state = runtime->native_retained || runtime->notify_inflight || runtime->native_handles || runtime->native_uncertain_handles ? QAPLET_NATIVE_CLEANING : QAPLET_NATIVE_QUIESCENT;
    pthread_mutex_unlock(&runtime->mutex);
  }
  code = runtime->m2_enabled ? runtime->cleanup_reason : QAPLET_OK;
  qaplet_driver_set(runtime, 0);
  return qaplet_report(diagnostic, code);
}

qaplet_code qaplet_destroy(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_owner(runtime);
  if (!code) {
    pthread_mutex_lock(&runtime->mutex);
    if (runtime->snapshot.lifecycle != QAPLET_CLOSED) code = QAPLET_BAD_STATE;
    else if (runtime->m2_enabled && runtime->native_state != QAPLET_NATIVE_QUIESCENT) code = QAPLET_BUSY;
    pthread_mutex_unlock(&runtime->mutex);
  }
  if (!code) {
    qaplet_driver_set(runtime, 1);
#ifdef QAPLET_M4_TLS
    /* Only a quiescent runtime can release paths used by child processes.
     * No JS, timer or worker survives to perform this last cleanup. */
    code = qaplet_node_retire_directories(runtime);
    if (code) {
      qaplet_driver_set(runtime, 0);
      return qaplet_report(diagnostic, code);
    }
#endif
    qaplet_runtime_snapshot_dispose(runtime);
    qaplet_node_dispose(runtime);
    if (runtime->m2_enabled) pthread_cond_destroy(&runtime->native_condition);
    pthread_mutex_destroy(&runtime->mutex);
    free(runtime);
  }
  return qaplet_report(diagnostic, code);
}
