/* SPDX-License-Identifier: MIT */
/* Public package C lifecycle consumer. No engine or Qaplet private headers. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <errno.h>
#include <unistd.h>
#include "libc/dce.h"
#define CHECK(x) do{if(!(x)){fprintf(stderr,"file C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {int token;unsigned seen;int stop;char cwd[4096];uint64_t handles[8],peaks[8],work[8];} observed;
static qaplet_code capture(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
 (void)call;observed *o=opaque;if(argc!=1||argv[0].type!=QAPLET_VALUE_DOUBLE)return QAPLET_HOST_ERROR;
 char current[4096];if(!getcwd(current,sizeof(current))||strcmp(current,o->cwd))return QAPLET_HOST_ERROR;
 if(qaplet_close(r,NULL)!=QAPLET_BUSY)return QAPLET_HOST_ERROR;
 qaplet_m3_snapshot state=QAPLET_M3_SNAPSHOT_INIT;if(o->seen>=8||qaplet_get_m3_snapshot(r,&state,NULL))return QAPLET_HOST_ERROR;
 qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;if(qaplet_get_m2_snapshot(r,&native,NULL))return QAPLET_HOST_ERROR;
 qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;if(qaplet_get_work_snapshot(r,&work,NULL))return QAPLET_HOST_ERROR;
 o->work[o->seen]=work.operations;
 o->peaks[o->seen]=native.native_handles_peak;o->handles[o->seen]=state.native_handles;o->token=argv[0].number;++o->seen;return o->stop?qaplet_request_stop(r,NULL):QAPLET_OK;
}
static qaplet_code native_error(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
 (void)argv;(void)opaque;if(argc)return QAPLET_HOST_ERROR;char bytes[4096];qaplet_result result=QAPLET_RESULT_INIT;result.buffer=bytes;result.capacity=sizeof(bytes);
 qaplet_code code=qaplet_get_instance_capabilities(r,&result,NULL);if(code)return code;
 qaplet_value value=QAPLET_VALUE_INIT;value.type=QAPLET_VALUE_STRING;value.data=bytes;value.length=result.length;return qaplet_host_set_result(r,call,&value,NULL);
}
static int register_host(qaplet_runtime *r,observed *o,int token){
 if(!getcwd(o->cwd,sizeof(o->cwd)))return QAPLET_HOST_ERROR;
 qaplet_host_export exports[5]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
 exports[0].name="capture";exports[0].name_length=7;exports[0].kind=QAPLET_HOST_FUNCTION;exports[0].function=capture;exports[0].userdata=o;
 exports[1].name="token";exports[1].name_length=5;exports[1].kind=QAPLET_HOST_CONSTANT;exports[1].value.type=QAPLET_VALUE_DOUBLE;exports[1].value.number=token;
 exports[2].name="nativeError";exports[2].name_length=11;exports[2].kind=QAPLET_HOST_FUNCTION;exports[2].function=native_error;
 exports[3].name="enoent";exports[3].name_length=6;exports[3].kind=QAPLET_HOST_CONSTANT;exports[3].value.type=QAPLET_VALUE_DOUBLE;exports[3].value.number=ENOENT;
 exports[4].name="eacces";exports[4].name_length=6;exports[4].kind=QAPLET_HOST_CONSTANT;exports[4].value.type=QAPLET_VALUE_DOUBLE;exports[4].value.number=EACCES;
 qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:files";m.name_length=10;m.exports=exports;m.export_count=5;
 return qaplet_register_host_module(r,&m,NULL);
}
static int finish(qaplet_runtime *r){qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_close(r,NULL)==QAPLET_OK);CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;}
static char *leaf(const char *path,const char *name){char *p=malloc(strlen(path)+64);if(!p)return NULL;strcpy(p,path);char *a=strrchr(p,'/'),*b=strrchr(p,'\\');if(b&&(!a||b>a))a=b;strcpy(a?a+1:p,name);return p;}
static qaplet_code entry_expecting(qaplet_runtime *r,const char *p,qaplet_progress *s,qaplet_code expected){
 char message[256]={0};qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;
 diagnostic.message=message;diagnostic.capacity=sizeof(message);
 qaplet_code c=qaplet_run_entry(r,p,strlen(p),s,&diagnostic);
 for(unsigned i=0;!c&&s->phase==QAPLET_PHASE_PENDING&&i<8;++i)c=qaplet_pump(r,s,&diagnostic);
 if(c && c!=expected)fprintf(stderr,"file entry %s: %u %s\n",p,c,message);
 return c;
}
static qaplet_code entry(qaplet_runtime *r,const char *p,qaplet_progress *s){
 return entry_expecting(r,p,s,QAPLET_EXECUTION_STOPPED);
}
static int isolation(const char *fixture){
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_runtime *a=NULL,*b=NULL;CHECK(qaplet_create_m3(&c,&a,NULL)==QAPLET_OK);CHECK(qaplet_create_m3(&c,&b,NULL)==QAPLET_OK);
 observed x={0},y={0};CHECK(!register_host(a,&x,0));qaplet_m3_snapshot before=QAPLET_M3_SNAPSHOT_INIT,held=QAPLET_M3_SNAPSHOT_INIT,stopped=QAPLET_M3_SNAPSHOT_INIT;
 CHECK(!qaplet_get_m3_snapshot(a,&before,NULL));qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(!entry(a,fixture,&p)&&p.phase==QAPLET_PHASE_PENDING&&x.seen==1&&x.token>=3);
 CHECK(!qaplet_get_m3_snapshot(a,&held,NULL)&&held.native_handles==before.native_handles+1);
 CHECK(!register_host(b,&y,x.token));char *other=leaf(fixture,"host-cross.mjs");CHECK(other);qaplet_progress q=QAPLET_PROGRESS_INIT;CHECK(!entry(b,other,&q)&&q.phase==QAPLET_PHASE_DONE&&y.seen==1&&y.token!=x.token);free(other);
 CHECK(qaplet_request_stop(a,NULL)==QAPLET_OK);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(a,&d,NULL)==QAPLET_EXECUTION_STOPPED);
 CHECK(!qaplet_get_m3_snapshot(a,&stopped,NULL)&&stopped.native_handles==0);
 CHECK(!finish(a)&&!finish(b));return 0;
}
static int limits(const char *fixture){
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_node_resource_limits l=QAPLET_NODE_RESOURCE_LIMITS_INIT;l.file_descriptors=2;l.whole_file_bytes=8;
 qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&l,&r,NULL,NULL)==QAPLET_OK);observed o={0};CHECK(!register_host(r,&o,0));
 char *path=leaf(fixture,"host-limits.mjs");CHECK(path);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_DONE&&o.seen==1);free(path);
 qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&s,NULL)&&s.lifecycle==QAPLET_OPEN&&!s.termination_reason);CHECK(!finish(r));return 0;
}
static int stop_conversion(const char *fixture){
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3(&c,&r,NULL));observed o={.stop=1};CHECK(!register_host(r,&o,0));
 char *path=leaf(fixture,"host-stop.mjs");CHECK(path);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(entry(r,path,&p)==QAPLET_EXECUTION_STOPPED&&o.seen==1);free(path);
 qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&s,NULL)&&s.termination_reason==QAPLET_EXECUTION_STOPPED);CHECK(!finish(r));return 0;
}
static int directory_limits(const char *path) {
 qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
 config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
 limits.file_descriptors=1;
 limits.directory_items=2;
 limits.directory_name_bytes=4;
 qaplet_runtime *runtime=NULL;
 CHECK(!qaplet_create_m3_with_resources(&config,&limits,&runtime,NULL,NULL));
 observed result={0};
 CHECK(!register_host(runtime,&result,0));
 qaplet_m3_snapshot initial=QAPLET_M3_SNAPSHOT_INIT;
 CHECK(!qaplet_get_m3_snapshot(runtime,&initial,NULL));
 qaplet_progress progress=QAPLET_PROGRESS_INIT;
 CHECK(!entry(runtime,path,&progress)&&progress.phase==QAPLET_PHASE_DONE&&result.seen==3);
 CHECK(result.handles[0]==initial.native_handles);
 CHECK(result.handles[1]==initial.native_handles+1);
 CHECK(result.handles[2]==initial.native_handles);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
 CHECK(!qaplet_get_snapshot(runtime,&core,NULL)&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason);
 return finish(runtime);
}
static int metadata_work(const char *path) {
 qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
 config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 config.native.limits.operations=1;
 qaplet_runtime *runtime=NULL;
 CHECK(!qaplet_create_m3(&config,&runtime,NULL));
 observed result={0};
 CHECK(!register_host(runtime,&result,0));
 qaplet_progress progress=QAPLET_PROGRESS_INIT;
 CHECK(!qaplet_run_entry(runtime,path,strlen(path),&progress,NULL));
 qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
 CHECK(!qaplet_run(runtime,&drive,NULL)&&result.seen==3);
 CHECK(result.work[0]==1&&result.work[1]==0&&result.work[2]==0);
 qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;
 CHECK(!qaplet_get_resource_snapshot(runtime,&resources,NULL));
 CHECK(!resources.operations&&!resources.operation_data_bytes);
 return finish(runtime);
}
static int traversal_limits(const char *path) {
 qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
 config.stdio[0]=config.stdio[1]=config.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
 limits.recursive_items=3;
 limits.recursive_depth=2;
 qaplet_runtime *runtime=NULL;
 CHECK(!qaplet_create_m3_with_resources(&config,&limits,&runtime,NULL,NULL));
 observed result={0};
 CHECK(!register_host(runtime,&result,0));
 qaplet_m3_snapshot initial=QAPLET_M3_SNAPSHOT_INIT;
 CHECK(!qaplet_get_m3_snapshot(runtime,&initial,NULL));
 qaplet_progress progress=QAPLET_PROGRESS_INIT;
 CHECK(!entry(runtime,path,&progress)&&progress.phase==QAPLET_PHASE_DONE&&result.seen==1);
 CHECK(result.handles[0]==initial.native_handles);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;
 CHECK(!qaplet_get_snapshot(runtime,&core,NULL)&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason);
 return finish(runtime);
}
static int native_limits(const char *fixture,int storage){
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_runtime *r=NULL;
 if(storage)c.native.limits.operation_data_bytes=c.native.limits.io_block_bytes=c.native.limits.process_data_bytes=1;
 if(storage){qaplet_snapshot baseline=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_create_m3(&c,&r,NULL));CHECK(!qaplet_get_snapshot(r,&baseline,NULL));CHECK(!finish(r));c.base.limits.native_storage_bytes=baseline.native_current_bytes+4096;}
 else c.native.limits.native_handles=3;
 CHECK(!qaplet_create_m3(&c,&r,NULL));observed o={0};CHECK(!register_host(r,&o,0));
 char *path=leaf(fixture,storage?"host-native-storage.mjs":"host-native-handles.mjs");CHECK(path);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_DONE&&o.seen==1);free(path);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&core,NULL)&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason);CHECK(!finish(r));return 0;
}
static int legacy_control(void){
 qaplet_config c=QAPLET_CONFIG_INIT;qaplet_runtime *r=NULL;CHECK(!qaplet_create(&c,&r,NULL));
 const char source[]="(()=>{const b=new ArrayBuffer(4),v=new DataView(b);b.transfer();if(v.byteLength!==0)throw new Error('legacy intrinsic changed');return 1;})()";
 qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(!qaplet_eval(r,source,sizeof(source)-1,&p,NULL)&&p.phase==QAPLET_PHASE_DONE);CHECK(!qaplet_close(r,NULL));CHECK(!qaplet_destroy(r,NULL));return 0;
}
static int windows_lifetime(const char *fixture){
 if(!IsWindows())return 0;
 qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3(&c,&r,NULL));observed o={0};CHECK(!register_host(r,&o,0));
 qaplet_m3_snapshot before=QAPLET_M3_SNAPSHOT_INIT,held=QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&before,NULL));
 char *path=leaf(fixture,"host-windows-open.mjs");CHECK(path);qaplet_progress p=QAPLET_PROGRESS_INIT;
 CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_PENDING&&o.seen==1);free(path);
 CHECK(!qaplet_get_m3_snapshot(r,&held,NULL)&&held.native_handles==before.native_handles+2);
 CHECK(!qaplet_request_stop(r,NULL));qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&d,NULL)==QAPLET_EXECUTION_STOPPED);
 CHECK(!finish(r));CHECK(access("windows-owned.tmp",F_OK)<0&&errno==ENOENT);
 for(int storage=0;storage<2;++storage){
  c=(qaplet_m3_config)QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  if(storage){
   c.native.limits.operation_data_bytes=c.native.limits.io_block_bytes=c.native.limits.process_data_bytes=1;
   CHECK(!qaplet_create_m3(&c,&r,NULL));qaplet_snapshot base=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&base,NULL));CHECK(!finish(r));c.base.limits.native_storage_bytes=base.native_current_bytes+8192;
  }else c.native.limits.native_handles=3;
  CHECK(!qaplet_create_m3(&c,&r,NULL));o=(observed){0};CHECK(!register_host(r,&o,0));path=leaf(fixture,storage?"host-windows-view.mjs":"host-windows-handles.mjs");CHECK(path);p=(qaplet_progress)QAPLET_PROGRESS_INIT;
  qaplet_m3_snapshot baseline=QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&baseline,NULL));
  CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_DONE&&o.seen==(storage?1:2));free(path);
  if(!storage)CHECK(o.handles[0]==baseline.native_handles+1&&o.handles[1]==baseline.native_handles);
  qaplet_snapshot state=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&state,NULL)&&state.lifecycle==QAPLET_OPEN&&!state.termination_reason);CHECK(!finish(r));
 }
 c=(qaplet_m3_config)QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;c.native.limits.native_handles=4;
 CHECK(!qaplet_create_m3(&c,&r,NULL));o=(observed){0};CHECK(!register_host(r,&o,0));qaplet_m3_snapshot baseline=QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&baseline,NULL));
 path=leaf(fixture,"host-windows-growth.mjs");CHECK(path);p=(qaplet_progress)QAPLET_PROGRESS_INIT;CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_DONE&&o.seen==4);free(path);
 CHECK(o.handles[0]==baseline.native_handles+2&&o.handles[1]==baseline.native_handles+1&&o.handles[2]==baseline.native_handles+2&&o.handles[3]==baseline.native_handles);
 qaplet_snapshot state=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&state,NULL)&&state.lifecycle==QAPLET_OPEN&&!state.termination_reason);CHECK(!finish(r));
 CHECK(!qaplet_create_m3(&c,&r,NULL));o=(observed){0};CHECK(!register_host(r,&o,0));baseline=(qaplet_m3_snapshot)QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&baseline,NULL));
 path=leaf(fixture,"host-windows-admission.mjs");CHECK(path);p=(qaplet_progress)QAPLET_PROGRESS_INIT;CHECK(!entry(r,path,&p)&&p.phase==QAPLET_PHASE_DONE&&o.seen==6);free(path);
 CHECK(o.handles[0]==baseline.native_handles+1&&o.handles[1]==baseline.native_handles&&o.handles[2]==baseline.native_handles+2&&o.handles[3]==baseline.native_handles&&o.handles[4]==baseline.native_handles+1&&o.handles[5]==baseline.native_handles);
 CHECK(o.peaks[0]==baseline.native_handles+1&&o.peaks[2]==baseline.native_handles+2);
 qaplet_m2_snapshot final=QAPLET_M2_SNAPSHOT_INIT;CHECK(!qaplet_get_m2_snapshot(r,&final,NULL)&&final.native_handles==baseline.native_handles&&final.native_handles_peak==baseline.native_handles+2);CHECK(!finish(r));
 return 0;
}
typedef struct {
 const char *mode;
 const char *fixture;
 int (*run)(const char *path);
} filesystem_case;

static const filesystem_case filesystem_cases[] = {
 {"directory-limits", "host-directory-limits.mjs", directory_limits},
 {"metadata-work", "host-metadata-work.mjs", metadata_work},
 {"traversal-limits", "host-traversal-limits.mjs", traversal_limits},
};

int main(int argc,char **argv){
 CHECK(argc==2||argc==3);
 if(argc==3){
  for(size_t i=0;i<sizeof(filesystem_cases)/sizeof(filesystem_cases[0]);++i){
   const filesystem_case *test=&filesystem_cases[i];
   if(strcmp(argv[1],test->mode))continue;
   CHECK(!test->run(argv[2]));
   printf("file public C %s: pass\n",test->mode);
   return 0;
  }
  fprintf(stderr,"unknown public filesystem case: %s\n",argv[1]);
  return 1;
 }
 CHECK(!legacy_control());
 CHECK(!isolation(argv[1]));
 CHECK(!limits(argv[1]));
 for(size_t i=0;i<sizeof(filesystem_cases)/sizeof(filesystem_cases[0]);++i){
  const filesystem_case *test=&filesystem_cases[i];
  char *path=leaf(argv[1],test->fixture);
  CHECK(path);
  int result=test->run(path);
  free(path);
  CHECK(!result);
 }
 CHECK(!stop_conversion(argv[1]));
 CHECK(!native_limits(argv[1],0));
 CHECK(!native_limits(argv[1],1));
 CHECK(!legacy_control());
 CHECK(!windows_lifetime(argv[1]));
 puts("logical file ownership and retirement: pass");
 return 0;
}
