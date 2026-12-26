/* SPDX-License-Identifier: MIT */
/* External public-header/archive consumer. Controlled calloc variant is labelled separately. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include "libc/dce.h"
#include "libc/str/str.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <unistd.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"process07 line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {qaplet_runtime *runtime;unsigned observed,unsafe;int stop_first,armed,injected,foreign_ok,ntstatus;unsigned notify_calls,notify_bad,stops;} observation;
#ifdef PROCESS_FAULT
static observation *fault;
void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t a,size_t b){
  /* Refuse every calloc in this named owner admission/checkpoint window.
   * No allocation ordinal, private record size or allocation count is used. */
  if(fault && fault->armed){fault->injected=1;return NULL;}
  return __real_calloc(a,b);
}
#endif
#if defined(PROCESS_NTSTATUS) && defined(__x86_64__)
static int32_t selected_status;
static int32_t __attribute__((ms_abi)) controlled_version(void *unused){(void)unused;return selected_status;}
extern void *__real_GetProcAddress(int64_t,const char *);
void *__wrap_GetProcAddress(int64_t module,const char *name){
  return !strcmp(name,"RtlGetVersion") ? (void *)controlled_version : __real_GetProcAddress(module,name);
}
#endif
static void *foreign_query(void *opaque){
  observation *o=opaque;qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;qaplet_result text=QAPLET_RESULT_INIT;
  char buffer[4096];qaplet_result capabilities=QAPLET_RESULT_INIT;capabilities.buffer=buffer;capabilities.capacity=sizeof(buffer);
  o->foreign_ok=qaplet_get_instance_capabilities(o->runtime,&capabilities,NULL)==QAPLET_OK &&
    qaplet_get_m3_snapshot(o->runtime,&s,NULL)==QAPLET_OK &&
    qaplet_get_m3_string(o->runtime,QAPLET_M3_CWD,0,&text,NULL)==QAPLET_WRONG_THREAD;
  return NULL;
}
static void notify(void *opaque){
  observation *o=opaque;qaplet_m3_snapshot pod=QAPLET_M3_SNAPSHOT_INIT;qaplet_result text=QAPLET_RESULT_INIT;
  if(qaplet_get_m3_snapshot(o->runtime,&pod,NULL)!=QAPLET_BUSY ||
     qaplet_get_m3_string(o->runtime,QAPLET_M3_CURRENT_CWD,0,&text,NULL)!=QAPLET_BUSY ||
     qaplet_get_instance_capabilities(o->runtime,&text,NULL)!=QAPLET_BUSY || qaplet_close(o->runtime,NULL)!=QAPLET_BUSY)++o->notify_bad;
  ++o->notify_calls;
}
static qaplet_code observe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;observation *o=opaque;
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_result text=QAPLET_RESULT_INIT;pthread_t thread;qaplet_m2_diagnostic native=QAPLET_M2_DIAGNOSTIC_INIT;
  if(qaplet_get_m2_diagnostic(r,&native,NULL) || native.primary_error_domain || native.primary_error ||
     qaplet_get_snapshot(r,&s,NULL) || s.lifecycle!=QAPLET_OPEN || s.termination_reason ||
     qaplet_get_m3_string(r,QAPLET_M3_CWD,0,&text,NULL)!=QAPLET_BUSY || qaplet_close(r,NULL)!=QAPLET_BUSY ||
     pthread_create(&thread,NULL,foreign_query,o) || pthread_join(thread,NULL) || !o->foreign_ok)return QAPLET_HOST_ERROR;
  ++o->observed;
  if(o->ntstatus){char buffer[4096];qaplet_result result=QAPLET_RESULT_INIT;result.buffer=buffer;result.capacity=sizeof(buffer);
    if(qaplet_get_instance_capabilities(r,&result,NULL))return QAPLET_HOST_ERROR;
    qaplet_value value=QAPLET_VALUE_INIT;value.type=QAPLET_VALUE_STRING;value.data=buffer;value.length=result.length;return qaplet_host_set_result(r,call,&value,NULL);}
  return QAPLET_OK;
}
static qaplet_code unsafe(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)r;(void)call;(void)argc;(void)argv;++((observation *)opaque)->unsafe;return QAPLET_OK;
}
static qaplet_code stop(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;++((observation *)opaque)->stops;return qaplet_request_stop(r,NULL);
}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
  (void)call;(void)argc;(void)argv;observation *o=opaque;
  if(o->stop_first)qaplet_request_stop(r,NULL);
#ifdef PROCESS_FAULT
  fault=o;o->armed=1;return QAPLET_OK;
#else
  return QAPLET_UNSUPPORTED;
#endif
}
static int retire(qaplet_runtime *r){
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot listeners=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r,NULL)==QAPLET_OK && qaplet_close(r,NULL)==QAPLET_OK);
  CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK && s.lifecycle==QAPLET_CLOSED && !s.engine_current_bytes && !s.module_count && !s.source_cache_bytes);
  CHECK(qaplet_get_node_resource_snapshot(r,&listeners,NULL)==QAPLET_OK && !listeners.listeners_current);
  /* Native current context remains copyable after the engine release barrier. */
  qaplet_result cwd=QAPLET_RESULT_INIT;CHECK(qaplet_get_m3_string(r,QAPLET_M3_CURRENT_CWD,0,&cwd,NULL)==QAPLET_BUFFER_TOO_SMALL && cwd.length);
  CHECK(qaplet_quiesce(r,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(r,&resources,NULL)==QAPLET_OK && !resources.operations && !resources.operation_data_bytes && !resources.helper_threads);
  CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;
}
static int copied_at(qaplet_runtime *r,qaplet_m3_string_kind kind,size_t index,char *buffer,size_t capacity){
  qaplet_result out=QAPLET_RESULT_INIT;out.buffer=buffer;out.capacity=capacity-1;
  CHECK(qaplet_get_m3_string(r,kind,index,&out,NULL)==QAPLET_OK && out.length<capacity);buffer[out.length]=0;return 0;
}
static int copied(qaplet_runtime *r,qaplet_m3_string_kind kind,char *buffer,size_t capacity){return copied_at(r,kind,0,buffer,capacity);}
/* Compare Windows display paths with the OS, not the implicit-drive path
 * from getcwd(). Keep the SDK snapshot in libc spelling. */
static int native_cwd(char *out,size_t capacity){
  if(!IsWindows())return getcwd(out,capacity)!=NULL;
  extern uint32_t GetCurrentDirectory(uint32_t,char16_t *);
  char16_t wide[32769];
  uint32_t n=GetCurrentDirectory(32769,wide);
  if(!n || n>=32769 || 3*n>=capacity)return 0;
  tprecode16to8(out,capacity,wide);
  return 1;
}
int main(int argc,char **argv){
  if(argc==4 && !strcmp(argv[1],"--snapshot-child")){
    char actual[32769],expected[32769];const char *value=getenv("QAPLET_07_INITIAL");
    if(!value || strcmp(value,argv[3]) || !getcwd(actual,sizeof(actual)) ||
       !realpath(argv[2],expected))return 41;
    if(!strcmp(actual,expected))return 0;
    /* An implicit /Users/... cwd may denote the same directory as /C/Users/...
     * Compare the full drive and suffix against the OS path. */
    char display[3*32769];
    if(!IsWindows() || !native_cwd(display,sizeof(display)) ||
       display[1]!=':' || display[2]!='\\')return 41;
    for(char *p=display+2;*p;++p)if(*p=='\\')*p='/';
    return expected[0]=='/' && expected[1]==display[0] &&
           !strcmp(actual,display+2) && !strcmp(actual,expected+2) ? 0 : 41;
  }
  CHECK(argc==3 || argc==4);const char *mode=argv[1],*fixture=argv[2];observation o={0};
  int ntstatus_memory=!strcmp(mode,"--ntstatus-memory");o.ntstatus=ntstatus_memory || !strcmp(mode,"--ntstatus");
#if defined(PROCESS_NTSTATUS) && defined(__x86_64__)
  selected_status=(int32_t)(ntstatus_memory ? 0xc0000017u : 0xc000000du);
#endif
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  int tmpdir_lower=!strcmp(mode,"--tmpdir-lower");
  if(tmpdir_lower)c.limits.path_bytes=512;
  int warning_copy=!strcmp(mode,"--warning-copy-limit");
  if(warning_copy){c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;c.native.limits.operations=1;c.native.limits.operation_data_bytes=c.native.limits.io_block_bytes=128;}
  if(!strcmp(mode,"--limits")){c.limits.env_pairs=2;c.limits.env_bytes=16;}
  if(!strcmp(mode,"--native")){
    c.base.limits.native_storage_bytes=32768;c.base.limits.event_queue_slots=1;c.base.limits.event_payload_bytes=1;
    c.native.limits.native_handles=8;c.native.limits.operations=1;c.native.limits.timers=1;c.native.limits.keepalive_tokens=1;
    c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=c.native.limits.io_block_bytes=4096;
  }
  qaplet_string initial_env={"QAPLET_07_INITIAL=kept",22},initial_argv[]={{"explicit SDK identity",21},{"application argument",20}};
  int isolation=!strcmp(mode,"--isolation"),snapshot=!strcmp(mode,"--snapshot");char host_cwd[32769],initial_cwd[32769],current_cwd[32769],after_cwd[32769],first_changed_cwd[32769];
  const char *host_env=getenv("QAPLET_07_INSTANCE_ONLY");char *host_env_copy=host_env ? strdup(host_env) : NULL;
  if(isolation || snapshot){
    CHECK(getcwd(host_cwd,sizeof(host_cwd))!=NULL);c.env=&initial_env;c.env_count=1;c.base.argv=initial_argv;c.base.argc=2;
    c.host_executable=(qaplet_string){"descriptive-host-only",21};
  }
  o.stop_first=!strcmp(mode,"--stop-first");
  qaplet_node_resource_limits listener_limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  int one_listener=!strcmp(mode,"--listener-one");if(one_listener)listener_limits.listeners=1;
  CHECK(qaplet_create_m3_with_resources(&c,&listener_limits,&o.runtime,NULL,NULL)==QAPLET_OK);
  qaplet_node_resource_snapshot baseline=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(o.runtime,&baseline,NULL)==QAPLET_OK && baseline.listeners_current==1);
  if(tmpdir_lower){
    qaplet_m3_snapshot limits=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(o.runtime,&limits,NULL)==QAPLET_OK);
    CHECK(limits.limits.path_bytes==512 && limits.limits.env_bytes==1048576);
  }
  if(!strcmp(mode,"--default-budgets")){
    qaplet_m3_snapshot defaults=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_m3_snapshot(o.runtime,&defaults,NULL)==QAPLET_OK);
    CHECK(defaults.limits.env_pairs==1024 && defaults.limits.env_bytes==1048576 && defaults.limits.path_bytes==32768 && defaults.base_limits.native_storage_bytes==16777216);
  }
  if(isolation){CHECK(!copied(o.runtime,QAPLET_M3_CWD,initial_cwd,sizeof(initial_cwd)));CHECK(!copied(o.runtime,QAPLET_M3_CURRENT_CWD,current_cwd,sizeof(current_cwd)));}
  char display[3*32769];
  if(isolation){
    CHECK(native_cwd(display,sizeof(display)));
    CHECK(!strcmp(host_cwd,initial_cwd) && !strcmp(display,current_cwd));
  }
  qaplet_host_export exports[10];for(unsigned i=0;i<10;++i)exports[i]=(qaplet_host_export)QAPLET_HOST_EXPORT_INIT;
  const char *names[]={"observe","arm","unsafe"};qaplet_host_function functions[]={observe,arm,unsafe};
  for(unsigned i=0;i<3;++i){exports[i].name=names[i];exports[i].name_length=strlen(names[i]);exports[i].kind=QAPLET_HOST_FUNCTION;exports[i].function=functions[i];exports[i].userdata=&o;}
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:process07";module.name_length=14;module.exports=exports;module.export_count=9;
  const char *constants[]={argv[0],argc==4 ? argv[3] : ""};
  for(unsigned i=0;i<2;++i){exports[i+3].name=i ? "launcher" : "self";exports[i+3].name_length=i ? 8 : 4;exports[i+3].kind=QAPLET_HOST_CONSTANT;
    exports[i+3].value.type=QAPLET_VALUE_STRING;exports[i+3].value.data=constants[i];exports[i+3].value.length=strlen(constants[i]);}
  exports[5].name="role";exports[5].name_length=4;exports[5].kind=QAPLET_HOST_CONSTANT;exports[5].value.type=QAPLET_VALUE_DOUBLE;exports[5].value.number=0;
  exports[6].name="nativeStatus";exports[6].name_length=12;exports[6].kind=QAPLET_HOST_CONSTANT;exports[6].value.type=QAPLET_VALUE_DOUBLE;exports[6].value.number=ntstatus_memory ? -1073741801.0 : -1073741811.0;
  exports[7].name="stop";exports[7].name_length=4;exports[7].kind=QAPLET_HOST_FUNCTION;exports[7].function=stop;exports[7].userdata=&o;
  exports[8].name="pathBytes";exports[8].name_length=9;exports[8].kind=QAPLET_HOST_CONSTANT;exports[8].value.type=QAPLET_VALUE_DOUBLE;exports[8].value.number=tmpdir_lower ? 512 : 32768;
  if(isolation){
    exports[9].name="nativeCwd";exports[9].name_length=9;exports[9].kind=QAPLET_HOST_CONSTANT;
    exports[9].value.type=QAPLET_VALUE_STRING;exports[9].value.data=display;exports[9].value.length=strlen(display);
    module.export_count=10;
  }
  CHECK(qaplet_register_host_module(o.runtime,&module,NULL)==QAPLET_OK);
  if(!strcmp(mode,"--notify")){
    qaplet_host_notify hook=QAPLET_HOST_NOTIFY_INIT;hook.function=notify;hook.userdata=&o;
    CHECK(qaplet_set_host_notify(o.runtime,&hook,NULL)==QAPLET_OK);
  }
  char bytes[16];memset(bytes,'!',sizeof(bytes));qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=bytes;diagnostic.capacity=sizeof(bytes);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(o.runtime,fixture,strlen(fixture),&progress,&diagnostic);
  if(warning_copy && !code){
    qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;unsigned i;
    for(i=0;i<4096;++i){code=qaplet_run_once(o.runtime,10,&drive,&diagnostic);if(code)break;
      CHECK(qaplet_get_resource_snapshot(o.runtime,&resources,NULL)==QAPLET_OK && resources.operation_data_bytes_peak<=128);
      if(drive.reason==QAPLET_DRIVE_UNSETTLED_ENTRY && !resources.operations && !resources.operation_data_bytes && !resources.helper_threads)break;}
    CHECK(!code && i<4096 && qaplet_post_event(o.runtime,0,0,NULL,0,NULL)==QAPLET_OK);
    code=qaplet_run(o.runtime,&drive,&diagnostic);
  }
  else if(snapshot && !code){qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;code=qaplet_run(o.runtime,&drive,&diagnostic);}
  else for(unsigned i=0;!code && progress.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(o.runtime,&progress,&diagnostic);
  qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK);
  if(!strcmp(mode,"--stop-coercion")){
    CHECK(code==QAPLET_EXECUTION_STOPPED && s.lifecycle==QAPLET_STOPPED && s.termination_reason==code && o.stops==1 && !o.injected);
    CHECK(!copied(o.runtime,QAPLET_M3_CURRENT_ENV,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,"BEFORE_COERCION=kept"));
    qaplet_result absent=QAPLET_RESULT_INIT;CHECK(qaplet_get_m3_string(o.runtime,QAPLET_M3_CURRENT_ENV,1,&absent,NULL)==QAPLET_INVALID_ARGUMENT);
    CHECK(qaplet_get_m3_string(o.runtime,QAPLET_M3_ENV,0,&absent,NULL)==QAPLET_INVALID_ARGUMENT);
    CHECK(qaplet_request_stop(o.runtime,NULL)==QAPLET_OK && qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK && s.termination_reason==code);
  }
  else if(!strcmp(mode,"--fault") || o.stop_first){
    CHECK(code==(o.stop_first ? QAPLET_EXECUTION_STOPPED : QAPLET_MEMORY_LIMIT));
    CHECK(s.termination_reason==code && s.lifecycle==(o.stop_first ? QAPLET_STOPPED : QAPLET_FAILED) && o.injected);
    o.armed=0;CHECK(qaplet_request_stop(o.runtime,NULL)==QAPLET_OK && qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK && s.termination_reason==code);
  }else if(!strcmp(mode,"--safe-error")){
    CHECK(code==QAPLET_JS_EXCEPTION && o.observed==1 && !o.unsafe && s.lifecycle==QAPLET_OPEN && !s.termination_reason);
    CHECK(bytes[diagnostic.length<sizeof(bytes) ? diagnostic.length : sizeof(bytes)-1]==0);
  }else CHECK(code==QAPLET_OK && o.observed==1 && !s.termination_reason && s.lifecycle==QAPLET_OPEN);
#ifdef PROCESS_FAULT
  fault=NULL;
#endif
  if(!strcmp(mode,"--notify"))
    CHECK(qaplet_wake(o.runtime,NULL)==QAPLET_OK && o.notify_calls && !o.notify_bad);
  if(tmpdir_lower){
    CHECK(qaplet_request_stop(o.runtime,NULL)==QAPLET_OK && qaplet_get_snapshot(o.runtime,&s,NULL)==QAPLET_OK);
    CHECK(s.lifecycle==QAPLET_STOP_REQUESTED && s.termination_reason==QAPLET_EXECUTION_STOPPED);
  }
  qaplet_runtime *first=o.runtime;
  if(isolation){
    CHECK(!copied(first,QAPLET_M3_ENV,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,"QAPLET_07_INITIAL=kept"));
    CHECK(!copied(first,QAPLET_M3_CURRENT_ENV,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,"QAPLET_07_INITIAL=changed-0"));
    CHECK(!copied(first,QAPLET_M3_ARGV,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,"explicit SDK identity"));
    CHECK(!copied(first,QAPLET_M3_CWD,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,initial_cwd));
    CHECK(!copied(first,QAPLET_M3_CURRENT_CWD,after_cwd,sizeof(after_cwd)) && strcmp(after_cwd,current_cwd));
    strcpy(first_changed_cwd,after_cwd);
    CHECK(getcwd(after_cwd,sizeof(after_cwd)) && !strcmp(host_cwd,after_cwd));
    host_env=getenv("QAPLET_07_INSTANCE_ONLY");CHECK(host_env_copy ? host_env && !strcmp(host_env_copy,host_env) : !host_env);
    observation second={0};CHECK(qaplet_create_m3(&c,&second.runtime,NULL)==QAPLET_OK);
    for(unsigned i=0;i<3;++i)exports[i].userdata=&second;exports[7].userdata=&second;exports[5].value.number=1;
    CHECK(qaplet_register_host_module(second.runtime,&module,NULL)==QAPLET_OK);progress=(qaplet_progress)QAPLET_PROGRESS_INIT;
    code=qaplet_run_entry(second.runtime,fixture,strlen(fixture),&progress,&diagnostic);
    for(unsigned i=0;!code && progress.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(second.runtime,&progress,&diagnostic);
    CHECK(code==QAPLET_OK && progress.phase==QAPLET_PHASE_DONE && second.observed==1);
    CHECK(!retire(second.runtime));
    CHECK(!copied(first,QAPLET_M3_CURRENT_CWD,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,first_changed_cwd));
    if(current_cwd[1]==':')CHECK(!copied_at(first,QAPLET_M3_CURRENT_DRIVE_CWD,(unsigned)(current_cwd[0]-'A'),after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,first_changed_cwd));
    CHECK(!copied(first,QAPLET_M3_CURRENT_ENV,after_cwd,sizeof(after_cwd)) && !strcmp(after_cwd,"QAPLET_07_INITIAL=changed-0"));
  }
  CHECK(!retire(first));
  CHECK(qaplet_create_m3(&c,&o.runtime,NULL)==QAPLET_OK && !retire(o.runtime));free(host_env_copy);
  puts("process07 public budgets, owner/POD, first cause, safe diagnostics and quiescent destruction: pass");return 0;
}
