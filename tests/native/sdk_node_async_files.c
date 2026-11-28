/* SPDX-License-Identifier: MIT */
/* Public SDK consumer. The FIFO is a real OS fixture on an Ubuntu filesystem. */
#include "qaplet.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr,"async file C line %d: %s\n",__LINE__,#test); return 1; } } while (0)

typedef struct { unsigned calls; int descriptor; } observation;

static qaplet_code observe(qaplet_runtime *runtime, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *opaque) {
  (void)runtime;
  (void)call;
  observation *state=opaque;
  if(argc!=1 || argv[0].type!=QAPLET_VALUE_DOUBLE || argv[0].number<3) return QAPLET_HOST_ERROR;
  state->descriptor=(int)argv[0].number;
  ++state->calls;
  return QAPLET_OK;
}

static qaplet_code register_host(qaplet_runtime *runtime, observation *state, int foreign) {
  qaplet_host_export exports[]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};
  exports[0].name="observe";
  exports[0].name_length=7;
  exports[0].kind=QAPLET_HOST_FUNCTION;
  exports[0].function=observe;
  exports[0].userdata=state;
  exports[1].name="foreign";
  exports[1].name_length=7;
  exports[1].kind=QAPLET_HOST_CONSTANT;
  exports[1].value.type=QAPLET_VALUE_DOUBLE;
  exports[1].value.number=foreign;
  qaplet_host_module module=QAPLET_HOST_MODULE_INIT;
  module.name="host:async-files";
  module.name_length=strlen(module.name);
  module.exports=exports;
  module.export_count=2;
  return qaplet_register_host_module(runtime,&module,NULL);
}

static qaplet_m3_config settings(void) {
  qaplet_m3_config config=QAPLET_M3_CONFIG_INIT;
  for(size_t i=0;i<3;++i)config.stdio[i]=QAPLET_NODE_STDIO_IGNORE;
  return config;
}

static int held_read(const char *path, int *retired_token) {
  /* Keeping a writer open makes the worker block in the actual read call. */
  int guard=open("held.fifo",O_RDWR|O_NONBLOCK);
  struct stat fixture;
  CHECK(guard>=0 && fstat(guard,&fixture)==0 && S_ISFIFO(fixture.st_mode));
  qaplet_m3_config config=settings();
  config.native.limits.operations=1;
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3(&config,&runtime,NULL)==QAPLET_OK);
  observation state={0};
  CHECK(register_host(runtime,&state,0)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime,path,strlen(path),&progress,NULL)==QAPLET_OK);
  qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;
  for(unsigned i=0;i<1000;++i){
    CHECK(qaplet_pump(runtime,&progress,NULL)==QAPLET_OK);
    CHECK(qaplet_get_work_snapshot(runtime,&work,NULL)==QAPLET_OK);
    if(state.calls && work.running==1)break;
    usleep(1000);
  }
  CHECK(progress.phase==QAPLET_PHASE_PENDING && state.calls==1 && work.running==1);
  *retired_token=state.descriptor;
  qaplet_resource_snapshot held=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==1 && held.operation_data_bytes>=8);
  CHECK(qaplet_request_stop(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime,0,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_BUSY);
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==1 && held.operation_data_bytes>=8);
  CHECK(write(guard,"x",1)==1);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==0 && held.operation_data_bytes==0 && state.calls==1);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  CHECK(close(guard)==0 && unlink("held.fifo")==0);
  return 0;
}

static int admission(const char *path, int foreign) {
  int fixture=open("guarded.txt",O_WRONLY|O_CREAT|O_EXCL,0600);
  CHECK(fixture>=0 && write(fixture,"abc",3)==3 && close(fixture)==0);
  qaplet_m3_config config=settings();
  config.native.limits.operations=1;
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.file_descriptors=1;
  limits.whole_file_bytes=8;
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3_with_resources(&config,&limits,&runtime,NULL,NULL)==QAPLET_OK);
  observation state={0};
  CHECK(register_host(runtime,&state,foreign)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime,path,strlen(path),&progress,NULL)==QAPLET_OK);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run(runtime,&drive,NULL)==QAPLET_OK);
  CHECK(state.calls==1 && state.descriptor!=foreign);
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime,&snapshot,NULL)==QAPLET_OK && snapshot.termination_reason==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  CHECK(unlink("guarded.txt")==0);
  return 0;
}

int main(int argc,char **argv){
  CHECK(argc==3);
  int foreign=0;
  CHECK(held_read(argv[1],&foreign)==0);
  CHECK(admission(argv[2],foreign)==0);
  puts("async file physical retirement and quota recovery: pass");
  return 0;
}
