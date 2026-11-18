/* SPDX-License-Identifier: MIT */
/* Explicitly controlled native faults; product library remains unmodified. */
#define main ordinary_files_main
#include "host-node-files.c"
#undef main
#include <errno.h>
#include <time.h>
#include "libc/nt/runtime.h"
#include "libc/nt/process.h"
#include "libc/nt/memory.h"
#include "libc/nt/nt/file.h"
#include "libc/nt/struct/filemodeinformation.h"
#include "libc/nt/struct/byhandlefileinformation.h"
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
/* Separately labelled actual-NT boundary probes. No Qaplet private header,
 * runtime field, allocation ordinal, or native descriptor value is asserted. */
static int native_fault,os_observations;static qaplet_runtime *active_test_runtime;static int64_t held_section;static void *held_view;
extern int __real_CloseHandle(int64_t);
extern int __real_UnmapViewOfFile(const void *);
extern int64_t __real_CreateFileMapping(int64_t,const void *,uint32_t,uint32_t,uint32_t,const char16_t *);
extern int64_t __real_CreateFile(const char16_t *,uint32_t,uint32_t,const void *,int,uint32_t,int64_t);
extern int GetFileInformationByHandle(int64_t,struct NtByHandleFileInformation *);
extern int GetHandleInformation(int64_t,uint32_t *);
int __wrap_CloseHandle(int64_t h){if(armed==6){armed=0;native_fault=1;held_section=h;SetLastError(5);return 0;}return __real_CloseHandle(h);}
int __wrap_UnmapViewOfFile(const void *p){if(armed==7){armed=0;native_fault=1;held_view=(void *)p;SetLastError(5);return 0;}return __real_UnmapViewOfFile(p);}
extern int __real_FlushViewOfFile(const void *,size_t);
int __wrap_FlushViewOfFile(const void *p,size_t n){if(armed==16){armed=0;native_fault=1;SetLastError(5);return 0;}return __real_FlushViewOfFile(p,n);}
extern int __real_NtReadVirtualMemory(int64_t,const void *,void *,size_t,size_t *);
int __wrap_NtReadVirtualMemory(int64_t process,const void *from,void *to,size_t length,size_t *copied){
 if(armed==14){armed=0;delayed=qaplet_close(active_test_runtime,NULL)==QAPLET_BUSY;struct timespec delay={0,200000000};nanosleep(&delay,NULL);}
 if(armed==9){armed=0;native_fault=1;*copied=0;return (int)0xc0000005u;}
 return __real_NtReadVirtualMemory(process,from,to,length,copied);
}
int64_t __wrap_CreateFileMapping(int64_t h,const void *security,uint32_t protect,uint32_t high,uint32_t low,const char16_t *name){
 if(armed==8){armed=0;native_fault=1;SetLastError(8);return 0;}
 return __real_CreateFileMapping(h,security,protect,high,low,name);
}
int64_t __wrap_CreateFile(const char16_t *p,uint32_t access,uint32_t share,const void *security,int disposition,uint32_t flags,int64_t template){
 int64_t h=__real_CreateFile(p,access,share,security,disposition,flags,template);
 if(armed>=10&&armed<=13){
  int probe=armed;armed=0;struct NtFileModeInformation mode={0};struct NtIoStatusBlock status;struct NtByHandleFileInformation info;
  int ok=h!=-1&&!NtQueryInformationFile(h,&status,&mode,sizeof(mode),16)&&GetFileInformationByHandle(h,&info);
  if(probe==10)ok=ok&&(mode.Mode&4)&&(info.dwFileAttributes&256);
  /* FileModeInformation does not expose RANDOM or DELETE_ON_CLOSE.
   * Retain accepted NT call inputs alongside the available real readback. */
  if(probe==11)ok=ok&&(flags&0x10000000u)&&!(mode.Mode&4);
  if(probe==12)ok=ok&&(flags&0x04000000u)&&(info.dwFileAttributes&256);
  if(probe==13){uint32_t granted=0;ok=ok&&!NtQueryInformationFile(h,&status,&granted,sizeof(granted),8)&&(granted&1)&&(granted&2);}
  printf("NT hint/access probe %d mode=%u attributes=%u flags=%u result=%d\n",probe,mode.Mode,info.dwFileAttributes,flags,ok);
  if(ok)os_observations|=1<<(probe-10);
 }
 return h;
}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *unused){(void)r;(void)call;(void)unused;if(argc!=1||argv[0].type!=QAPLET_VALUE_DOUBLE)return QAPLET_HOST_ERROR;armed=argv[0].number;step=0;return QAPLET_OK;}
static int fault_host(qaplet_runtime *r){qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="arm";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=arm;qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:faults";m.name_length=11;m.exports=&e;m.export_count=1;return qaplet_register_host_module(r,&m,NULL);}
int main(int argc,char **argv){CHECK(argc==3);qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 if(!strcmp(argv[1],"deadline")||!strcmp(argv[1],"windows-deadline"))c.base.limits.execution_timeout_ms=100;
 if(!strcmp(argv[1],"heap"))c.base.limits.engine_heap_bytes=12*1024*1024;
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3(&c,&r,NULL));CHECK(!fault_host(r));observed o={0};CHECK(!register_host(r,&o,0));qaplet_progress p=QAPLET_PROGRESS_INIT;active_test_runtime=r;
 qaplet_code result=entry(r,argv[2],&p);armed=0;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&s,NULL));
 if(!strcmp(argv[1],"windows-deadline")){CHECK(IsWindows()&&delayed&&result==QAPLET_DEADLINE_EXCEEDED&&s.lifecycle==QAPLET_FAILED&&s.termination_reason==QAPLET_DEADLINE_EXCEEDED);CHECK(!finish(r));puts("mapped native owner remains BUSY until return; deadline and retirement: pass");return 0;}
 if(!strncmp(argv[1],"windows-",8)){
  CHECK(IsWindows()&&!result&&p.phase==QAPLET_PHASE_DONE&&s.lifecycle==QAPLET_OPEN&&!s.termination_reason);
  if(!strcmp(argv[1],"windows-os")){CHECK(os_observations==15);CHECK(!finish(r));puts("actual Windows access/hint readback and native retirement: pass");return 0;}
  CHECK(native_fault);
  if(!strcmp(argv[1],"windows-map-failure")||!strcmp(argv[1],"windows-copy-failure")||!strcmp(argv[1],"windows-flush")){CHECK(!finish(r));puts("controlled Windows native failure and resource retirement: pass");return 0;}
  CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR&&d.reason!=QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_BUSY);
  qaplet_m2_diagnostic info=QAPLET_M2_DIAGNOSTIC_INIT;CHECK(!qaplet_get_m2_diagnostic(r,&info,NULL)&&info.native_uncertain_handles==(held_view?0:1)&&info.cleanup_error_domain==QAPLET_ERROR_DOMAIN_ERRNO&&!info.primary_reason);
  if(held_section){uint32_t flags;CHECK(GetHandleInformation(held_section,&flags));CHECK(__real_CloseHandle(held_section));}
  if(held_view){struct NtMemoryBasicInformation memory;CHECK(VirtualQuery(held_view,&memory,sizeof(memory))&&memory.State==4096);CHECK(__real_UnmapViewOfFile(held_view));}
  CHECK(qaplet_destroy(r,NULL)==QAPLET_BUSY);puts("controlled Windows uncertainty retains actual native responsibility and BUSY: pass");return 0;
 }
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
