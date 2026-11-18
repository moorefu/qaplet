/* SPDX-License-Identifier: MIT */
/* Explicitly controlled native faults; product library remains unmodified. */
#define main ordinary_files_main
#include "host-node-files.c"
#undef main
#include <errno.h>
#include <time.h>
static int armed,step,replacement=-1,delayed,allocation_refused;
extern ssize_t __real_read(int,void *,size_t);
extern ssize_t __real_pread(int,void *,size_t,off_t);
extern ssize_t __real_write(int,const void *,size_t);
extern int __real_close(int);
extern void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t n,size_t size){if(armed==5){allocation_refused=1;errno=ENOMEM;return NULL;}return __real_calloc(n,size);}
static size_t read_count(size_t n){if(armed==3){armed=0;if(n>2)n=2;}if(armed==4){delayed=1;armed=0;struct timespec delay={0,200000000};nanosleep(&delay,NULL);}return n;}
ssize_t __wrap_read(int fd,void *p,size_t n){return __real_read(fd,p,read_count(n));}
ssize_t __wrap_pread(int fd,void *p,size_t n,off_t pos){return __real_pread(fd,p,read_count(n),pos);}
ssize_t __wrap_write(int fd,const void *p,size_t n){if(armed==1){if(!step++){if(n>2)n=2;return __real_write(fd,p,n);}armed=0;errno=ENOSPC;return -1;}return __real_write(fd,p,n);}
int __wrap_close(int fd){if(armed==2){armed=0;int r=__real_close(fd);if(r)return r;replacement=open("qaplet-fs-26-replacement.tmp",O_CREAT|O_RDWR,0600);errno=EIO;return -1;}return __real_close(fd);}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *unused){(void)r;(void)call;(void)unused;if(argc!=1||argv[0].type!=QAPLET_VALUE_DOUBLE)return QAPLET_HOST_ERROR;armed=argv[0].number;step=0;return QAPLET_OK;}
static int fault_host(qaplet_runtime *r){qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="arm";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=arm;qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:faults";m.name_length=11;m.exports=&e;m.export_count=1;return qaplet_register_host_module(r,&m,NULL);}
int main(int argc,char **argv){CHECK(argc==3);qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 if(!strcmp(argv[1],"deadline"))c.base.limits.execution_timeout_ms=100;
 if(!strcmp(argv[1],"heap"))c.base.limits.engine_heap_bytes=12*1024*1024;
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3(&c,&r,NULL));CHECK(!fault_host(r));observed o={0};CHECK(!register_host(r,&o,0));qaplet_progress p=QAPLET_PROGRESS_INIT;
 qaplet_code result=entry(r,argv[2],&p);armed=0;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&s,NULL));
 if(!strcmp(argv[1],"uncertain")){
  CHECK(!result&&p.phase==QAPLET_PHASE_DONE&&replacement>=0);CHECK(fcntl(replacement,F_GETFD)>=0);
  CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR&&d.reason!=QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_BUSY);CHECK(fcntl(replacement,F_GETFD)>=0);
  qaplet_m2_diagnostic info=QAPLET_M2_DIAGNOSTIC_INIT;CHECK(!qaplet_get_m2_diagnostic(r,&info,NULL)&&info.native_uncertain_handles==1&&info.cleanup_error_domain==QAPLET_ERROR_DOMAIN_ERRNO&&info.cleanup_error==EIO&&!info.primary_reason);
  CHECK(!__real_close(replacement));puts("controlled uncertain file ownership remains BUSY: pass");return 0;
 }
 if(!strcmp(argv[1],"deadline"))CHECK(delayed&&result==QAPLET_DEADLINE_EXCEEDED&&s.termination_reason==QAPLET_DEADLINE_EXCEEDED&&s.lifecycle==QAPLET_FAILED);
 else if(!strcmp(argv[1],"heap")||!strcmp(argv[1],"native-allocation"))CHECK(result==QAPLET_MEMORY_LIMIT&&s.termination_reason==QAPLET_MEMORY_LIMIT&&s.lifecycle==QAPLET_FAILED);
 else CHECK(!result&&p.phase==QAPLET_PHASE_DONE&&s.lifecycle==QAPLET_OPEN&&!s.termination_reason);
 if(!strcmp(argv[1],"heap"))CHECK(o.seen==1&&o.token>=3);
 if(!strcmp(argv[1],"native-allocation")){CHECK(allocation_refused);CHECK(access("qaplet-fs-26-native-allocation.tmp",F_OK)<0&&errno==ENOENT);CHECK(!qaplet_request_stop(r,NULL));qaplet_snapshot after=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&after,NULL)&&after.termination_reason==QAPLET_MEMORY_LIMIT);}
 CHECK(!finish(r));puts("controlled file failure and physical retirement: pass");return 0;
}
