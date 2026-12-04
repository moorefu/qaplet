/* SPDX-License-Identifier: MIT */
/* Controlled libc close failure: retained FILEs model genuinely unretired fds.
 * All observations use the public SDK. Unknown ownership is never reset. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"CJS close fault line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static FILE *held[128];static unsigned remaining,retained;static int quota_rejected;
int __real_fclose(FILE *);
int __wrap_fclose(FILE *file){if(remaining && retained<128){--remaining;held[retained++]=file;errno=EINTR;return EOF;}return __real_fclose(file);}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){(void)r;(void)call;(void)argc;(void)argv;remaining=*(unsigned *)opaque;return QAPLET_OK;}
static qaplet_code report(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){(void)r;(void)call;(void)opaque;if(argc!=1 || argv[0].type!=QAPLET_VALUE_BOOL)return QAPLET_HOST_ERROR;quota_rejected=argv[0].boolean;return QAPLET_OK;}
int main(int argc,char **argv){
  CHECK(argc==2);qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.native.limits.native_handles=64;
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
  qaplet_m2_snapshot base=QAPLET_M2_SNAPSHOT_INIT;CHECK(qaplet_get_m2_snapshot(r,&base,NULL)==QAPLET_OK && base.native_handles<64);
  unsigned failures=(unsigned)(64-base.native_handles);CHECK(failures<128);
  qaplet_host_export e[3]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  e[0].name="arm";e[0].name_length=3;e[0].kind=QAPLET_HOST_FUNCTION;e[0].function=arm;e[0].userdata=&failures;
  e[1].name="report";e[1].name_length=6;e[1].kind=QAPLET_HOST_FUNCTION;e[1].function=report;
  e[2].name="count";e[2].name_length=5;e[2].kind=QAPLET_HOST_CONSTANT;e[2].value.type=QAPLET_VALUE_DOUBLE;e[2].value.number=failures;
  qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:cjs-close";m.name_length=14;m.exports=e;m.export_count=3;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
  qaplet_keepalive token;CHECK(qaplet_keepalive_create(r,&token,NULL)==QAPLET_OK);
  qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&p,NULL);
  for(unsigned i=0;!code && p.phase==QAPLET_PHASE_PENDING && i<100;++i)code=qaplet_pump(r,&p,NULL);
  CHECK(code==QAPLET_OK && !remaining && retained==failures && quota_rejected);
  qaplet_m2_snapshot s=QAPLET_M2_SNAPSHOT_INIT;CHECK(qaplet_get_m2_snapshot(r,&s,NULL)==QAPLET_OK && s.native_uncertain_handles==failures && s.native_handles+s.native_uncertain_handles==64);
  qaplet_m2_diagnostic diagnostic=QAPLET_M2_DIAGNOSTIC_INIT;CHECK(qaplet_get_m2_diagnostic(r,&diagnostic,NULL)==QAPLET_OK && diagnostic.cleanup_error_domain==QAPLET_ERROR_DOMAIN_ERRNO && diagnostic.cleanup_error==EINTR);
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.lifecycle==QAPLET_OPEN && !core.termination_reason);
  qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
  CHECK(qaplet_stdio_attach(r,0,&endpoint,&info,NULL)==QAPLET_RESOURCE_LIMIT && info.supported);
  qaplet_process_options options=QAPLET_PROCESS_OPTIONS_INIT;options.path=(qaplet_string){argv[1],strlen(argv[1])};
  qaplet_string argument={argv[1],strlen(argv[1])};options.argv=&argument;options.argc=1;options.stdio[0]=options.stdio[1]=options.stdio[2]=QAPLET_PROCESS_IGNORE;
  qaplet_process process=QAPLET_PROCESS_INIT;qaplet_process_status status=QAPLET_PROCESS_STATUS_INIT;
  CHECK(qaplet_process_spawn(r,&options,&process,&status,NULL)==QAPLET_RESOURCE_LIMIT);
  CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR && qaplet_close(r,NULL)==QAPLET_IO_ERROR);
  CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK && core.lifecycle==QAPLET_CLOSED && !core.module_count && !core.source_cache_bytes && !core.engine_current_bytes);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR && d.code==QAPLET_IO_ERROR && d.reason!=QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
  for(unsigned i=0;i<retained;++i)CHECK(!__real_fclose(held[i]));
  /* The harness knows the artificial FILEs retired; the SDK cannot infer that
   * external fact. Its Runtime and unknown-ownership record remain retained. */
  CHECK(qaplet_get_m2_snapshot(r,&s,NULL)==QAPLET_OK && s.native_uncertain_handles==failures && qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR && d.code==QAPLET_IO_ERROR && d.reason!=QAPLET_DRIVE_QUIESCENT && qaplet_destroy(r,NULL)==QAPLET_BUSY);
  qaplet_runtime *fresh=NULL;CHECK(qaplet_create_m3(&c,&fresh,NULL)==QAPLET_OK && qaplet_close(fresh,NULL)==QAPLET_OK && qaplet_destroy(fresh,NULL)==QAPLET_OK);
  puts("M3 CJS controlled close: uncertain source/stdio/process quota charged; CLOSED ownership retained and destroy BUSY: pass");return 0;
}
