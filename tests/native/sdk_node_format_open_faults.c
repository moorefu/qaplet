/* SPDX-License-Identifier: MIT */
/* Controlled OS open refusal: public POD snapshots distinguish reserved
 * capacity from an actual fd/HANDLE. No private product headers or counters. */
#include "qaplet.h"
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <sys/stat.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"format open fault %d: %s\n",__LINE__,#x);return 1;}}while(0)
static qaplet_runtime *runtime;
static qaplet_m2_snapshot before=QAPLET_M2_SNAPSHOT_INIT;
static const char *target;
static int armed,denied,bad,reported;
static int canonical,windows_error;
static void observe_refusal(void) {
  qaplet_m2_snapshot current=QAPLET_M2_SNAPSHOT_INIT;
  denied=1;armed=0;
  if(qaplet_get_m2_snapshot(runtime,&current,NULL)!=QAPLET_OK||
     current.native_handles!=before.native_handles||
     current.native_handles_peak!=before.native_handles_peak)bad=1;
}
char *__real_realpath(const char *,char *);
char *__wrap_realpath(const char *path,char *resolved) {
  if(armed&&canonical&&strstr(path,target)){errno=ENOLINK;return NULL;}
  return __real_realpath(path,resolved);
}
#ifdef __x86_64__
extern int64_t GetModuleHandleW(const uint16_t *);
extern void *GetProcAddress(int64_t,const char *);
static void (__attribute__((ms_abi)) *set_last_error)(uint32_t);
#endif
int64_t __real_CreateFile(const uint16_t *,uint32_t,uint32_t,void *,uint32_t,uint32_t,int64_t);
int64_t __wrap_CreateFile(const uint16_t *path,uint32_t access,uint32_t share,void *security,uint32_t creation,uint32_t flags,int64_t template) {
#ifdef __x86_64__
  if(armed&&canonical) {
    size_t length=0;while(path[length])++length;
    size_t n=strlen(target);int match=length>=n;
    for(size_t i=0;match&&i<n;++i)match=path[length-n+i]==(unsigned char)target[i];
    if(match){observe_refusal();set_last_error(5);return -1;}
  }
#endif
  return __real_CreateFile(path,access,share,security,creation,flags,template);
}
int __real_open(const char *,int,...);
int __wrap_open(const char *path,int flags,...) {
  if(armed&&!canonical&&strstr(path,target)) {
    observe_refusal();
#ifdef __x86_64__
    if(windows_error)set_last_error(windows_error);
#endif
    errno=windows_error==8 ? ENOMEM : EACCES;return -1;
  }
  if(flags&O_CREAT){va_list args;va_start(args,flags);int mode=va_arg(args,int);va_end(args);return __real_open(path,flags,mode);}
  return __real_open(path,flags);
}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data) {
  (void)call;(void)argc;(void)argv;(void)data;
  if(qaplet_get_m2_snapshot(r,&before,NULL)!=QAPLET_OK)return QAPLET_HOST_ERROR;
  armed=1;return QAPLET_OK;
}
static qaplet_code report(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data) {
  (void)call;(void)argc;(void)argv;(void)data;qaplet_m2_snapshot current=QAPLET_M2_SNAPSHOT_INIT;
  if(qaplet_get_m2_snapshot(r,&current,NULL)!=QAPLET_OK||current.native_handles!=before.native_handles||
     current.native_handles_peak!=before.native_handles_peak)bad=1;
  if(!canonical){
    char bytes[4096]={0},expected[100];qaplet_result result=QAPLET_RESULT_INIT;result.buffer=bytes;result.capacity=sizeof(bytes)-1;
    const int shim_error=windows_error==8 ? ENOMEM : EACCES;
    snprintf(expected,sizeof(expected),"\"last_native_error\":{\"domain\":\"errno\",\"value\":%d}",shim_error);
    if(qaplet_get_instance_capabilities(r,&result,NULL)!=QAPLET_OK||!strstr(bytes,expected))bad=1;
    snprintf(expected,sizeof(expected),"\"last_raw_native_error\":{\"domain\":\"%s\",\"value\":%d}",
             windows_error ? "win32" : "errno",windows_error ? windows_error : shim_error);
    if(!strstr(bytes,expected))bad=1;
  }
  ++reported;return QAPLET_OK;
}
int main(int argc,char **argv) {
  CHECK(argc==3);windows_error=!strcmp(argv[1],"windows-denied")?5:!strcmp(argv[1],"windows-sharing")?32:!strcmp(argv[1],"windows-memory")?8:0;canonical=!strcmp(argv[1],"canonical");target=canonical?"open-canonical-target.mjs":!strcmp(argv[1],"package")?"open-package/package.json":"open-target";
#ifdef __x86_64__
  if(canonical||windows_error){int64_t module=GetModuleHandleW((const uint16_t *)u"kernel32.dll");CHECK(module);set_last_error=(void *)GetProcAddress(module,"SetLastError");CHECK(set_last_error);}
#endif
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  CHECK(qaplet_create_m3(&c,&runtime,NULL)==QAPLET_OK);
  qaplet_host_export exports[2]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  exports[0].name="arm";exports[0].name_length=3;exports[0].kind=QAPLET_HOST_FUNCTION;exports[0].function=arm;
  exports[1].name="report";exports[1].name_length=6;exports[1].kind=QAPLET_HOST_FUNCTION;exports[1].function=report;
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:format-open";module.name_length=16;module.exports=exports;module.export_count=2;
  CHECK(qaplet_register_host_module(runtime,&module,NULL)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(runtime,argv[2],strlen(argv[2]),&progress,NULL);
  for(unsigned i=0;!code&&progress.phase==QAPLET_PHASE_PENDING&&i<128;++i)code=qaplet_pump(runtime,&progress,NULL);
  CHECK(code==QAPLET_OK&&progress.phase==QAPLET_PHASE_DONE&&denied&&reported==1&&!bad);
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(runtime,&core,NULL)==QAPLET_OK&&core.termination_reason==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK&&drive.reason==QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(runtime,NULL)==QAPLET_OK);
  puts("format controlled open refusal preserves actual handle metrics: pass");return 0;
}
