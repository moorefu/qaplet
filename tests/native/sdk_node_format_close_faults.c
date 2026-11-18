/* SPDX-License-Identifier: MIT */
/* Controlled unretired FILE ownership, separately from ordinary OS behavior. */
#include "qaplet.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"format close fault %d\n",__LINE__);return 1;}}while(0)
static FILE *held[128];static unsigned retained,skip;static int armed,package,reported;
static int canonical_mode;static int64_t held_native[128];static unsigned native_retained;
#ifdef __x86_64__
extern int64_t GetModuleHandleW(const uint16_t *);
extern void *GetProcAddress(int64_t,const char *);
static uint32_t (__attribute__((ms_abi)) *final_path)(int64_t,uint16_t *,uint32_t,uint32_t);
static void (__attribute__((ms_abi)) *set_last_error)(uint32_t);
#endif
extern int32_t __real_CloseHandle(int64_t);
int32_t __wrap_CloseHandle(int64_t handle) {
#ifdef __x86_64__
  if(canonical_mode&&armed&&final_path&&native_retained<128) {
    uint16_t path[4096];uint32_t n=final_path(handle,path,4096,0);
    const char needle[]="fault-target.mjs";size_t length=sizeof(needle)-1;
    int target=n>=length&&n<4096;
    for(size_t i=0;target&&i<length;++i)target=path[n-length+i]==(unsigned char)needle[i];
    if(target){armed=0;held_native[native_retained++]=handle;set_last_error(5);return 0;}
  }
#endif
  return __real_CloseHandle(handle);
}
int __real_fclose(FILE *);
int __wrap_fclose(FILE *file){if(armed&&!canonical_mode){if(skip)--skip;else{armed=0;held[retained++]=file;errno=EINTR;return EOF;}}return __real_fclose(file);}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){(void)r;(void)call;(void)argc;(void)argv;(void)data;armed=1;skip=package?1:0;return QAPLET_OK;}
static qaplet_code report(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){(void)r;(void)call;(void)data;if(argc!=1||argv[0].type!=QAPLET_VALUE_BOOL)return QAPLET_HOST_ERROR;reported=argv[0].boolean;return QAPLET_OK;}
int main(int argc,char **argv){
 CHECK(argc==3);package=!strcmp(argv[1],"package");canonical_mode=!strcmp(argv[1],"canonical");
#ifdef __x86_64__
 if(canonical_mode){int64_t module=GetModuleHandleW((const uint16_t *)u"kernel32.dll");CHECK(module);final_path=(void *)GetProcAddress(module,"GetFinalPathNameByHandleW");set_last_error=(void *)GetProcAddress(module,"SetLastError");CHECK(final_path&&set_last_error);}
#endif
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.native.limits.native_handles=32;
 qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_m2_snapshot base=QAPLET_M2_SNAPSHOT_INIT;CHECK(qaplet_get_m2_snapshot(r,&base,NULL)==QAPLET_OK&&base.native_handles<32);
 qaplet_host_export e[3]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};e[0].name="arm";e[0].name_length=3;e[0].kind=QAPLET_HOST_FUNCTION;e[0].function=arm;e[1].name="report";e[1].name_length=6;e[1].kind=QAPLET_HOST_FUNCTION;e[1].function=report;e[2].name="count";e[2].name_length=5;e[2].kind=QAPLET_HOST_CONSTANT;e[2].value.type=QAPLET_VALUE_DOUBLE;e[2].value.number=32-base.native_handles;
 qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:format-close";m.name_length=17;m.exports=e;m.export_count=3;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
 qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[2],strlen(argv[2]),&p,NULL);for(unsigned i=0;!code&&p.phase==QAPLET_PHASE_PENDING&&i<256;++i)code=qaplet_pump(r,&p,NULL);
 armed=0;unsigned total=retained+native_retained;CHECK(code==QAPLET_OK&&reported&&total==32-base.native_handles);
 qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;CHECK(qaplet_get_m2_snapshot(r,&native,NULL)==QAPLET_OK&&native.native_uncertain_handles==total&&native.native_handles+native.native_uncertain_handles==32);
 qaplet_m2_diagnostic diagnostic=QAPLET_M2_DIAGNOSTIC_INIT;CHECK(qaplet_get_m2_diagnostic(r,&diagnostic,NULL)==QAPLET_OK&&diagnostic.cleanup_error_domain==(canonical_mode?QAPLET_ERROR_DOMAIN_WIN32:QAPLET_ERROR_DOMAIN_ERRNO)&&diagnostic.cleanup_error==(canonical_mode?5:EINTR));
 CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR);qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot metadata=QAPLET_NODE_MODULE_SNAPSHOT_INIT;
 CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_CLOSED&&!core.source_cache_bytes&&!core.module_count&&!core.engine_current_bytes);
 CHECK(qaplet_get_node_module_snapshot(r,&metadata,NULL)==QAPLET_OK&&!metadata.package_scopes_current&&!metadata.package_metadata_current_bytes);
 qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR&&d.reason!=QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_BUSY);
 for(unsigned i=0;i<retained;++i)CHECK(!__real_fclose(held[i]));
 for(unsigned i=0;i<native_retained;++i)CHECK(__real_CloseHandle(held_native[i]));
 CHECK(qaplet_get_m2_snapshot(r,&native,NULL)==QAPLET_OK&&native.native_uncertain_handles==total&&qaplet_destroy(r,NULL)==QAPLET_BUSY);
 qaplet_runtime *fresh=NULL;CHECK(qaplet_create_m3(&c,&fresh,NULL)==QAPLET_OK&&qaplet_close(fresh,NULL)==QAPLET_OK&&qaplet_destroy(fresh,NULL)==QAPLET_OK);
 puts("format controlled close ownership retained: pass");return 0;
}
