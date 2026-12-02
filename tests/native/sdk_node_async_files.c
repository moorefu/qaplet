/* SPDX-License-Identifier: MIT */
/* Public SDK consumer. FIFO fixtures are supplied by the native POSIX host. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/createfile.h"
#include "libc/nt/enum/accessmask.h"
#include "libc/nt/enum/creationdisposition.h"
#include "libc/nt/runtime.h"

#define CHECK(test) do { if (!(test)) { fprintf(stderr,"async file C line %d: %s\n",__LINE__,#test); return 1; } } while (0)

typedef struct {
  pthread_t owner;
  unsigned calls;
  int descriptor;
  int *writers;
  size_t writer_count;
} observation;

static qaplet_code observe(qaplet_runtime *runtime, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *opaque) {
  (void)runtime;
  (void)call;
  observation *state=opaque;
  if(!pthread_equal(state->owner,pthread_self()))return QAPLET_WRONG_THREAD;
  if(argc!=1 || argv[0].type!=QAPLET_VALUE_DOUBLE || argv[0].number<3) return QAPLET_HOST_ERROR;
  if(state->calls<state->writer_count){
    if(close(state->writers[state->calls]))return QAPLET_HOST_ERROR;
    state->writers[state->calls]=-1;
  }
  state->descriptor=(int)argv[0].number;
  ++state->calls;
  return QAPLET_OK;
}

static qaplet_code register_host(qaplet_runtime *runtime, observation *state, int foreign) {
  state->owner=pthread_self();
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

static int pipe_blocked(const char *operation){
  /* A running SDK slot can precede entry into the syscall. Wait until the
   * Linux kernel reports a blocked pipe read or write before cancellation. */
  DIR *tasks=opendir("/proc/self/task");
  if(!tasks)return 0;
  struct dirent *task;
  int blocked=0;
  while((task=readdir(tasks))!=NULL){
    if(task->d_name[0]=='.')continue;
    char path[96],name[64];
    int length=snprintf(path,sizeof(path),"/proc/self/task/%s/wchan",task->d_name);
    if(length<0 || (size_t)length>=sizeof(path))continue;
    int fd=open(path,O_RDONLY);
    if(fd<0)continue;
    ssize_t count=read(fd,name,sizeof(name)-1);
    close(fd);
    if(count<=0)continue;
    name[count]=0;
    if(strstr(name,operation)){blocked=1;break;}
  }
  closedir(tasks);
  return blocked;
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
  int blocked=0;
  for(unsigned i=0;i<1000;++i){
    CHECK(qaplet_pump(runtime,&progress,NULL)==QAPLET_OK);
    CHECK(qaplet_get_work_snapshot(runtime,&work,NULL)==QAPLET_OK);
    if(state.calls && work.running==1 && (blocked=pipe_blocked("pipe_read")))break;
    usleep(1000);
  }
  CHECK(progress.phase==QAPLET_PHASE_PENDING && state.calls==1 && work.running==1 && blocked);
  *retired_token=state.descriptor;
  qaplet_resource_snapshot held=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==1 && held.operation_data_bytes>=8);
  CHECK(qaplet_request_stop(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime,&snapshot,NULL)==QAPLET_OK && snapshot.lifecycle==QAPLET_CLOSED);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime,0,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_WAIT_TIMEOUT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_BUSY);
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==1 && held.operation_data_bytes>=8 && pipe_blocked("pipe_read"));
  printf("pipe_read closed wait_timeout busy: operations=%llu data=%llu\n",
         (unsigned long long)held.operations,(unsigned long long)held.operation_data_bytes);
  CHECK(write(guard,"x",1)==1);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK);
  CHECK(held.operations==0 && held.operation_data_bytes==0 && state.calls==1);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  CHECK(close(guard)==0 && unlink("held.fifo")==0);
  printf("pipe_read released=1 quiescent destroyed: operations=%llu data=%llu callbacks=%u\n",
         (unsigned long long)held.operations,(unsigned long long)held.operation_data_bytes,state.calls);
  puts("held read observed in Linux pipe_read and retired after write");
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

static int aborted_write(const char *path){
  int guard=open("write.fifo",O_RDWR|O_NONBLOCK);
  struct stat fixture;
  CHECK(guard>=0 && fstat(guard,&fixture)==0 && S_ISFIFO(fixture.st_mode));
  /* Linux UAPI F_GETPIPE_SZ/F_SETPIPE_SZ. A large-page kernel can otherwise
   * fit the whole write into the pipe, leaving no blocked worker to cancel. */
  int capacity=fcntl(guard,1032);
  if(capacity>65536)capacity=fcntl(guard,1031,65536);
  CHECK(capacity>0 && capacity<=65536);
  qaplet_m3_config config=settings();
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3(&config,&runtime,NULL)==QAPLET_OK);
  observation state={0};
  CHECK(register_host(runtime,&state,0)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime,path,strlen(path),&progress,NULL)==QAPLET_OK);
  char first;
  ssize_t count=-1;
  for(unsigned i=0;i<1000;++i){
    count=read(guard,&first,1);
    if(count==1)break;
    CHECK(count<0 && errno==EAGAIN);
    CHECK(qaplet_pump(runtime,&progress,NULL)==QAPLET_OK);
    usleep(1000);
  }
  CHECK(count==1 && first=='q');
  int blocked=0;
  for(unsigned i=0;i<1000;++i){
    if((blocked=pipe_blocked("pipe_write")))break;
    usleep(1000);
  }
  CHECK(blocked);
  CHECK(qaplet_post_event(runtime,1,0,NULL,0,NULL)==QAPLET_OK);
  for(unsigned i=0;i<1000 && !state.calls;++i){
    CHECK(qaplet_pump(runtime,&progress,NULL)==QAPLET_OK);
    if(!state.calls)usleep(1000);
  }
  CHECK(state.calls==1);
  qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;
  CHECK(qaplet_get_work_snapshot(runtime,&work,NULL)==QAPLET_OK && work.running==1 && work.operations==1);
  qaplet_resource_snapshot held=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK &&
        held.operations==1 && held.operation_data_bytes>=512*1024 && pipe_blocked("pipe_write"));
  printf("pipe_write aborted: operations=%llu data=%llu running=%llu callbacks=%u capacity=%d\n",
         (unsigned long long)held.operations,(unsigned long long)held.operation_data_bytes,
         (unsigned long long)work.running,state.calls,capacity);
  unsigned char chunk[4096];
  size_t transferred=1;
  int physical_exit=0, drained=0;
  for(unsigned i=0;i<1000;++i){
    count=read(guard,chunk,sizeof(chunk));
    if(count>0){
      for(ssize_t j=0;j<count;++j)CHECK(chunk[j]=='q');
      transferred+=(size_t)count;
      continue;
    }
    CHECK(count<0 && errno==EAGAIN);
    CHECK(qaplet_get_work_snapshot(runtime,&work,NULL)==QAPLET_OK);
    if(!work.running){
      if(physical_exit){drained=1;break;}
      physical_exit=1;
      continue; /* Check the real pipe again after the worker's last write. */
    }
    usleep(1000);
  }
  printf("aborted write left %zu FIFO bytes, worker running %llu\n",transferred,(unsigned long long)work.running);
  CHECK(drained && work.running==0 && transferred>1 && transferred>=(size_t)capacity && transferred<512*1024);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_run(runtime,&drive,NULL)==QAPLET_OK && state.calls==1);
  CHECK(qaplet_get_resource_snapshot(runtime,&held,NULL)==QAPLET_OK && held.operations==0 && held.operation_data_bytes==0);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  CHECK(close(guard)==0 && unlink("write.fifo")==0);
  printf("pipe_write drained quiescent destroyed: operations=%llu data=%llu callbacks=%u\n",
         (unsigned long long)held.operations,(unsigned long long)held.operation_data_bytes,state.calls);
  return 0;
}

static int whole_fifo(const char *path){
  const char *names[]={"budget-fit.fifo","budget-overflow.fifo"};
  const char data[]="abcdefghijklmnopqrstuvwxy";
  int writers[2];
  for(size_t i=0;i<2;++i){
    struct stat fixture;
    writers[i]=open(names[i],O_RDWR|O_NONBLOCK);
    CHECK(writers[i]>=0 && fstat(writers[i],&fixture)==0 && S_ISFIFO(fixture.st_mode));
    CHECK(write(writers[i],data,24+i)==(ssize_t)(24+i));
  }
  qaplet_m3_config config=settings();
  config.native.limits.operation_data_bytes=24;
  config.native.limits.io_block_bytes=16;
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3(&config,&runtime,NULL)==QAPLET_OK);
  observation state={.writers=writers,.writer_count=2};
  CHECK(register_host(runtime,&state,0)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  qaplet_code result=qaplet_run_entry(runtime,path,strlen(path),&progress,NULL);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(!result)result=qaplet_run(runtime,&drive,NULL);
  qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime,&resources,NULL)==QAPLET_OK);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  for(size_t i=0;i<2;++i){
    if(writers[i]>=0)CHECK(close(writers[i])==0);
    CHECK(unlink(names[i])==0);
  }
  CHECK(result==QAPLET_OK && state.calls==2);
  CHECK(resources.operations==0 && resources.operation_data_bytes==0);
  puts("whole FIFO data fits available quota and overflow recovers: pass");
  return 0;
}

static int mixed_io(const char *path, bool posix_guard){
  /* On Darwin, use the POSIX reader/writer pairing. O_RDWR on a FIFO is unspecified. */
  int anchor=-1;
  if(posix_guard){
    anchor=open("mixed-close.fifo",O_RDONLY|O_NONBLOCK);
    CHECK(anchor>=0);
  }
  int writer=open("mixed-close.fifo",(posix_guard ? O_WRONLY : O_RDWR)|O_NONBLOCK);
  if(posix_guard)CHECK(close(anchor)==0);
  struct stat fixture;
  CHECK(writer>=0 && fstat(writer,&fixture)==0 && S_ISFIFO(fixture.st_mode));
  qaplet_m3_config config=settings();
  qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.file_descriptors=1;
  qaplet_runtime *runtime=NULL;
  CHECK(qaplet_create_m3_with_resources(&config,&limits,&runtime,NULL,NULL)==QAPLET_OK);
  observation state={.writers=&writer,.writer_count=1};
  CHECK(register_host(runtime,&state,0)==QAPLET_OK);
  qaplet_progress progress=QAPLET_PROGRESS_INIT;
  qaplet_code result=qaplet_run_entry(runtime,path,strlen(path),&progress,NULL);
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(!result)result=qaplet_run(runtime,&drive,NULL);
  /* Before Runtime close, a successful closeSync must have removed the last
   * reader. A real nonblocking FIFO writer then fails with ENXIO. */
  int probe=open("mixed-close.fifo",O_WRONLY|O_NONBLOCK);
  int physically_closed=probe<0 && errno==ENXIO;
  if(probe>=0)CHECK(close(probe)==0);
  if(writer>=0)CHECK(close(writer)==0);
  CHECK(qaplet_close(runtime,NULL)==QAPLET_OK);
  CHECK(qaplet_quiesce(runtime,1000,&drive,NULL)==QAPLET_OK && drive.reason==QAPLET_DRIVE_QUIESCENT);
  qaplet_resource_snapshot resources=QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime,&resources,NULL)==QAPLET_OK &&
        !resources.operations && !resources.operation_data_bytes);
  qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime,&native,NULL)==QAPLET_OK &&
        native.native_state==QAPLET_NATIVE_QUIESCENT && !native.native_handles);
  CHECK(qaplet_destroy(runtime,NULL)==QAPLET_OK);
  CHECK(unlink("mixed.txt")==0 && unlink("mixed-close.fifo")==0);
  CHECK(result==QAPLET_OK && state.calls==1 && physically_closed);
  puts("closeSync FIFO writer rejected with ENXIO before Runtime close");
  puts("mixed synchronous admission and physical close: pass");
  return 0;
}

enum { gate_output = 4096, mixed_data_limit = 8192, win32_sharing_violation = 32 };

typedef struct {
  pthread_mutex_t mutex;
  pthread_cond_t condition;
  bool entered, release, returned, cancelled, data_valid;
} worker_gate;

static qaplet_code held_executor(qaplet_work_context *context, const void *input, size_t size,
                                 qaplet_work_output *output, void *opaque) {
  worker_gate *gate = opaque;
  pthread_mutex_lock(&gate->mutex);
  gate->entered = true;
  pthread_cond_broadcast(&gate->condition);
  while (!gate->release) pthread_cond_wait(&gate->condition, &gate->mutex);
  gate->cancelled = qaplet_work_cancelled(context);
  gate->data_valid = size == 1 && *(const unsigned char *)input == 17 && output->capacity == gate_output;
  if (gate->data_valid) {
    memset(output->data, 42, output->capacity);
    output->length = output->capacity;
  }
  gate->returned = true;
  pthread_mutex_unlock(&gate->mutex);
  return gate->data_valid ? QAPLET_OK : QAPLET_HOST_ERROR;
}

static int exclusive_reopen(bool held) {
  int64_t handle = CreateFile(u"mixed.txt", kNtGenericRead, 0, NULL, kNtOpenExisting, 0, 0);
  if (held) {
    CHECK(handle == -1 && GetLastError() == win32_sharing_violation);
  } else {
    CHECK(handle != -1 && CloseHandle(handle));
  }
  return 0;
}

static int mixed_windows(const char *path, bool close_pending) {
  worker_gate gate = {.mutex=PTHREAD_MUTEX_INITIALIZER, .condition=PTHREAD_COND_INITIALIZER};
  qaplet_m3_config config = settings();
  config.native.limits.worker_threads = 1;
  config.native.limits.operations = 4;
  config.native.limits.operation_data_bytes = mixed_data_limit;
  config.native.limits.io_block_bytes = mixed_data_limit;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.file_descriptors = 1;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);
  observation state = {0};
  CHECK(register_host(runtime, &state, 0) == QAPLET_OK);
  qaplet_work_handler handler = QAPLET_WORK_HANDLER_INIT;
  handler.name = "gate";
  handler.name_length = 4;
  handler.function = held_executor;
  handler.userdata = &gate;
  handler.input_bytes = 1;
  handler.output_bytes = gate_output;
  CHECK(qaplet_register_work_handler(runtime, &handler, NULL) == QAPLET_OK);
  qaplet_work_task task = QAPLET_WORK_TASK_INIT;
  unsigned char input = 17;
  CHECK(qaplet_work_submit(runtime, "gate", 4, &input, 1, &task, NULL) == QAPLET_OK);
  input = 0;

  struct timespec deadline;
  CHECK(clock_gettime(CLOCK_REALTIME, &deadline) == 0);
  deadline.tv_sec += 5;
  CHECK(pthread_mutex_lock(&gate.mutex) == 0);
  while (!gate.entered) CHECK(pthread_cond_timedwait(&gate.condition, &gate.mutex, &deadline) == 0);
  CHECK(pthread_mutex_unlock(&gate.mutex) == 0);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  CHECK(qaplet_run_entry(runtime, path, strlen(path), &progress, NULL) == QAPLET_OK);
  qaplet_work_snapshot work = QAPLET_WORK_SNAPSHOT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(progress.phase == QAPLET_PHASE_PENDING && state.calls == 1);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK && work.running == 1 && work.queued == 2);
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK &&
        resources.operations == 3 && resources.operation_data_bytes >= gate_output + 3 &&
        resources.operation_data_bytes <= mixed_data_limit);
  qaplet_work_task rejected = QAPLET_WORK_TASK_INIT;
  input = 17;
  CHECK(qaplet_work_submit(runtime, "gate", 4, &input, 1, &rejected, NULL) == QAPLET_RESOURCE_LIMIT);
  CHECK(!rejected.runtime_id && !rejected.slot && !rejected.generation);
  CHECK(!exclusive_reopen(true));
  printf("controlled host executor %s: running=%llu queued=%llu operations=%llu data=%llu sharing=32 limit=refused\n",
         close_pending ? "pending-close" : "complete", (unsigned long long)work.running,
         (unsigned long long)work.queued, (unsigned long long)resources.operations,
         (unsigned long long)resources.operation_data_bytes);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (close_pending) {
    CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY);
    CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK && work.running == 1 && !work.queued);
    CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK &&
          resources.operations >= 1 && resources.operations <= 3 && resources.operation_data_bytes >= gate_output + 1 &&
          resources.operation_data_bytes <= mixed_data_limit && state.calls == 1);
    printf("closed wait_timeout busy: running=%llu operations=%llu data=%llu owner=%u\n",
           (unsigned long long)work.running, (unsigned long long)resources.operations,
           (unsigned long long)resources.operation_data_bytes, state.calls);
  }

  CHECK(pthread_mutex_lock(&gate.mutex) == 0);
  CHECK(!gate.returned);
  gate.release = true;
  CHECK(pthread_cond_signal(&gate.condition) == 0);
  CHECK(pthread_mutex_unlock(&gate.mutex) == 0);
  if (!close_pending) {
    int stale = state.descriptor;
    CHECK(qaplet_run(runtime, &drive, NULL) == QAPLET_OK && state.calls == 2 && state.descriptor != stale);
    CHECK(qaplet_work_release(runtime, &task, NULL) == QAPLET_OK);
    CHECK(!exclusive_reopen(false));
    puts("regular file exclusive reopen before Runtime close; read then close; fd budget recovered");
    CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  }

  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_work_snapshot(runtime, &work, NULL) == QAPLET_OK &&
        !work.running && !work.worker_threads && !work.worker_stack_bytes);
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK &&
        !resources.operations && !resources.operation_data_bytes);
  qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime,&native,NULL)==QAPLET_OK &&
        native.native_state==QAPLET_NATIVE_QUIESCENT && !native.native_handles);
  CHECK(gate.returned && gate.data_valid && gate.cancelled == close_pending);
  CHECK(state.calls == (close_pending ? 1u : 2u) && !exclusive_reopen(false));
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(pthread_cond_destroy(&gate.condition) == 0 && pthread_mutex_destroy(&gate.mutex) == 0);
  printf("quiescent destroyed: operations=0 data=0 handles=0 workers=0 owner=%u cancelled=%d\n",
         state.calls, gate.cancelled);
  return 0;
}

int main(int argc,char **argv){
  CHECK(argc==3 || argc==4);
  if(argc==3 && !strcmp(argv[1],"whole-fifo"))return whole_fifo(argv[2]);
  if(argc==3 && !strcmp(argv[1],"mixed"))return mixed_io(argv[2],false);
  if(argc==3 && !strcmp(argv[1],"mixed-posix"))return mixed_io(argv[2],true);
  if(argc==3 && !strcmp(argv[1],"mixed-windows")){
    CHECK(IsWindows() && !mixed_windows(argv[2],false) && !mixed_windows(argv[2],true));
    return 0;
  }
  int foreign=0;
  CHECK(held_read(argv[1],&foreign)==0);
  CHECK(admission(argv[2],foreign)==0);
  if(argc==4)CHECK(aborted_write(argv[3])==0);
  puts("async file physical retirement and quota recovery: pass");
  return 0;
}
