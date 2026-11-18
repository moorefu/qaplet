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
enum file_fault {
 FAULT_PARTIAL_WRITE=1,
 FAULT_UNCERTAIN_CLOSE=2,
 FAULT_SHORT_READ=3,
 FAULT_READ_DELAY=4,
 FAULT_CALLOC_REFUSAL=5,
 FAULT_UNCERTAIN_HANDLE_CLOSE=6,
 FAULT_UNCERTAIN_VIEW_UNMAP=7,
 FAULT_SECTION_CREATION_FAILURE=8,
 FAULT_MAPPED_COPY_FAILURE=9,
 FAULT_OBSERVE_SEQUENTIAL=10,
 FAULT_OBSERVE_RANDOM=11,
 FAULT_OBSERVE_TEMPORARY=12,
 FAULT_OBSERVE_MAPPED_WRITE_ACCESS=13,
 FAULT_MAPPED_COPY_DELAY=14,
 FAULT_MAPPED_FLUSH_FAILURE=16,
 FAULT_UNCERTAIN_STAGING_CLOSE=17,
 FAULT_REOPEN_FAILURE=18,
 FAULT_REOPEN_UNSUPPORTED=19
};
static int armed,step,replacement=-1,delayed,allocation_refused;
extern ssize_t __real_read(int,void *,size_t);
extern ssize_t __real_pread(int,void *,size_t,off_t);
extern ssize_t __real_write(int,const void *,size_t);
extern int __real_close(int);
extern void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t n,size_t size){if(armed==FAULT_CALLOC_REFUSAL){allocation_refused=1;errno=ENOMEM;return NULL;}return __real_calloc(n,size);}
static size_t read_count(size_t n){if(armed==FAULT_SHORT_READ){armed=0;if(n>2)n=2;}if(armed==FAULT_READ_DELAY){delayed=1;armed=0;struct timespec delay={0,200000000};nanosleep(&delay,NULL);}return n;}
ssize_t __wrap_read(int fd,void *p,size_t n){return __real_read(fd,p,read_count(n));}
ssize_t __wrap_pread(int fd,void *p,size_t n,off_t pos){return __real_pread(fd,p,read_count(n),pos);}
ssize_t __wrap_write(int fd,const void *p,size_t n){if(armed==FAULT_PARTIAL_WRITE){if(!step++){if(n>2)n=2;return __real_write(fd,p,n);}armed=0;errno=ENOSPC;return -1;}return __real_write(fd,p,n);}
int __wrap_close(int fd){if(armed==FAULT_UNCERTAIN_CLOSE){armed=0;int r=__real_close(fd);if(r)return r;replacement=open("qaplet-fs-26-replacement.tmp",O_CREAT|O_RDWR,0600);errno=EIO;return -1;}return __real_close(fd);}
/* Separately labelled actual-NT boundary probes. No Qaplet private header,
 * runtime field, allocation ordinal, or native descriptor value is asserted. */
static int native_fault,os_observations;static qaplet_runtime *active_test_runtime;static int64_t held_section,staging_handle;static void *held_view;
extern int __real_CloseHandle(int64_t);
extern int __real_UnmapViewOfFile(const void *);
extern int64_t __real_CreateFileMapping(int64_t,const void *,uint32_t,uint32_t,uint32_t,const char16_t *);
extern int64_t __real_CreateFile(const char16_t *,uint32_t,uint32_t,const void *,int,uint32_t,int64_t);
extern int GetFileInformationByHandle(int64_t,struct NtByHandleFileInformation *);
extern int GetHandleInformation(int64_t,uint32_t *);
int __wrap_CloseHandle(int64_t h){if(armed==FAULT_UNCERTAIN_HANDLE_CLOSE || (armed==FAULT_UNCERTAIN_STAGING_CLOSE && h==staging_handle)){armed=0;native_fault=1;held_section=h;SetLastError(5);return 0;}return __real_CloseHandle(h);}
int __wrap_UnmapViewOfFile(const void *p){if(armed==FAULT_UNCERTAIN_VIEW_UNMAP){armed=0;native_fault=1;held_view=(void *)p;SetLastError(5);return 0;}return __real_UnmapViewOfFile(p);}
extern int __real_FlushViewOfFile(const void *,size_t);
int __wrap_FlushViewOfFile(const void *p,size_t n){if(armed==FAULT_MAPPED_FLUSH_FAILURE){armed=0;native_fault=1;SetLastError(5);return 0;}return __real_FlushViewOfFile(p,n);}
extern int __real_NtReadVirtualMemory(int64_t,const void *,void *,size_t,size_t *);
int __wrap_NtReadVirtualMemory(int64_t process,const void *from,void *to,size_t length,size_t *copied){
 if(armed==FAULT_MAPPED_COPY_DELAY){armed=0;delayed=qaplet_close(active_test_runtime,NULL)==QAPLET_BUSY;struct timespec delay={0,200000000};nanosleep(&delay,NULL);}
 if(armed==FAULT_MAPPED_COPY_FAILURE){armed=0;native_fault=1;*copied=0;return (int)0xc0000005u;}
 return __real_NtReadVirtualMemory(process,from,to,length,copied);
}
int64_t __wrap_CreateFileMapping(int64_t h,const void *security,uint32_t protect,uint32_t high,uint32_t low,const char16_t *name){
 if(armed==FAULT_SECTION_CREATION_FAILURE){armed=0;native_fault=1;SetLastError(8);return 0;}
 return __real_CreateFileMapping(h,security,protect,high,low,name);
}
static void observe_handle(int64_t h,uint32_t flags){
 int probe=armed;armed=0;struct NtFileModeInformation mode={0};struct NtIoStatusBlock status;struct NtByHandleFileInformation info;
 int ok=h!=-1&&!NtQueryInformationFile(h,&status,&mode,sizeof(mode),16)&&GetFileInformationByHandle(h,&info);
 if(probe==FAULT_OBSERVE_SEQUENTIAL)ok=ok&&(mode.Mode&4)&&(info.dwFileAttributes&256);
 /* FileModeInformation omits RANDOM and DELETE_ON_CLOSE. Preserve accepted
  * native inputs alongside actual readback; TEMPORARY observes the reopen. */
 if(probe==FAULT_OBSERVE_RANDOM)ok=ok&&(flags&0x10000000u)&&!(mode.Mode&4);
 if(probe==FAULT_OBSERVE_TEMPORARY)ok=ok&&(flags&0x04000000u)&&(info.dwFileAttributes&256);
 if(probe==FAULT_OBSERVE_MAPPED_WRITE_ACCESS){uint32_t granted=0;ok=ok&&!NtQueryInformationFile(h,&status,&granted,sizeof(granted),8)&&(granted&1)&&(granted&2);}
 printf("NT hint/access probe %d mode=%u attributes=%u flags=%u result=%d\n",probe,mode.Mode,info.dwFileAttributes,flags,ok);
 if(ok)os_observations|=1<<(probe-FAULT_OBSERVE_SEQUENTIAL);
}
int64_t __wrap_CreateFile(const char16_t *p,uint32_t access,uint32_t share,const void *security,int disposition,uint32_t flags,int64_t template){
 int64_t h=__real_CreateFile(p,access,share,security,disposition,flags,template);
 if(armed>=FAULT_OBSERVE_SEQUENTIAL&&armed<=FAULT_OBSERVE_MAPPED_WRITE_ACCESS&&armed!=FAULT_OBSERVE_TEMPORARY)observe_handle(h,flags);
 return h;
}
extern int64_t __real_ReOpenFile(int64_t,uint32_t,uint32_t,uint32_t);
int64_t __wrap_ReOpenFile(int64_t h,uint32_t access,uint32_t share,uint32_t flags){
 if(armed==FAULT_REOPEN_FAILURE || armed==FAULT_REOPEN_UNSUPPORTED){int unsupported=armed==FAULT_REOPEN_UNSUPPORTED;armed=0;native_fault=1;SetLastError(unsupported?120:5);return -1;}
 int64_t reopened=__real_ReOpenFile(h,access,share,flags);
 if(armed==FAULT_UNCERTAIN_STAGING_CLOSE&&reopened!=-1)staging_handle=h;
 if(armed==FAULT_OBSERVE_TEMPORARY)observe_handle(reopened,flags);
 return reopened;
}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *unused){(void)r;(void)call;(void)unused;if(argc!=1||argv[0].type!=QAPLET_VALUE_DOUBLE)return QAPLET_HOST_ERROR;armed=argv[0].number;step=0;return QAPLET_OK;}
static int fault_host(qaplet_runtime *r){
 struct {const char *name;int value;} constants[]={
 {"PARTIAL_WRITE",FAULT_PARTIAL_WRITE},
 {"UNCERTAIN_CLOSE",FAULT_UNCERTAIN_CLOSE},
 {"SHORT_READ",FAULT_SHORT_READ},
 {"READ_DELAY",FAULT_READ_DELAY},
 {"CALLOC_REFUSAL",FAULT_CALLOC_REFUSAL},
 {"UNCERTAIN_HANDLE_CLOSE",FAULT_UNCERTAIN_HANDLE_CLOSE},
 {"UNCERTAIN_VIEW_UNMAP",FAULT_UNCERTAIN_VIEW_UNMAP},
 {"SECTION_CREATION_FAILURE",FAULT_SECTION_CREATION_FAILURE},
 {"MAPPED_COPY_FAILURE",FAULT_MAPPED_COPY_FAILURE},
 {"OBSERVE_SEQUENTIAL",FAULT_OBSERVE_SEQUENTIAL},
 {"OBSERVE_RANDOM",FAULT_OBSERVE_RANDOM},
 {"OBSERVE_TEMPORARY",FAULT_OBSERVE_TEMPORARY},
 {"OBSERVE_MAPPED_WRITE_ACCESS",FAULT_OBSERVE_MAPPED_WRITE_ACCESS},
 {"MAPPED_COPY_DELAY",FAULT_MAPPED_COPY_DELAY},
 {"MAPPED_FLUSH_FAILURE",FAULT_MAPPED_FLUSH_FAILURE},
 {"UNCERTAIN_STAGING_CLOSE",FAULT_UNCERTAIN_STAGING_CLOSE},
 {"REOPEN_FAILURE",FAULT_REOPEN_FAILURE},
 {"REOPEN_UNSUPPORTED",FAULT_REOPEN_UNSUPPORTED}
 };
 qaplet_host_export exports[1+sizeof(constants)/sizeof(*constants)];
 for(size_t i=0;i<sizeof(exports)/sizeof(*exports);++i)exports[i]=(qaplet_host_export)QAPLET_HOST_EXPORT_INIT;
 exports[0].name="arm";exports[0].name_length=3;exports[0].kind=QAPLET_HOST_FUNCTION;exports[0].function=arm;
 for(size_t i=0;i<sizeof(constants)/sizeof(*constants);++i){qaplet_host_export *e=&exports[i+1];e->name=constants[i].name;e->name_length=strlen(e->name);e->kind=QAPLET_HOST_CONSTANT;e->value.type=QAPLET_VALUE_DOUBLE;e->value.number=constants[i].value;}
 qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:faults";m.name_length=11;m.exports=exports;m.export_count=sizeof(exports)/sizeof(*exports);return qaplet_register_host_module(r,&m,NULL);
}
int main(int argc,char **argv){CHECK(argc==3);qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 if(!strcmp(argv[1],"deadline")||!strcmp(argv[1],"windows-deadline"))c.base.limits.execution_timeout_ms=100;
 if(!strcmp(argv[1],"heap"))c.base.limits.engine_heap_bytes=12*1024*1024;
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3(&c,&r,NULL));CHECK(!fault_host(r));observed o={0};CHECK(!register_host(r,&o,0));qaplet_progress p=QAPLET_PROGRESS_INIT;active_test_runtime=r;
 qaplet_m3_snapshot before=QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&before,NULL));
 qaplet_code result=entry(r,argv[2],&p);armed=0;qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&s,NULL));
 if(!strcmp(argv[1],"windows-deadline")){CHECK(IsWindows()&&delayed&&result==QAPLET_DEADLINE_EXCEEDED&&s.lifecycle==QAPLET_FAILED&&s.termination_reason==QAPLET_DEADLINE_EXCEEDED);CHECK(!finish(r));puts("mapped native owner remains BUSY until return; deadline and retirement: pass");return 0;}
 if(!strncmp(argv[1],"windows-",8)){
  CHECK(IsWindows()&&!result&&p.phase==QAPLET_PHASE_DONE&&s.lifecycle==QAPLET_OPEN&&!s.termination_reason);
  if(!strcmp(argv[1],"windows-os")){CHECK(os_observations==15);CHECK(!finish(r));puts("actual Windows access/hint readback and native retirement: pass");return 0;}
  CHECK(native_fault);
  if(!strcmp(argv[1],"windows-reopen-failure")||!strcmp(argv[1],"windows-reopen-unsupported")||!strcmp(argv[1],"windows-staging-close")){qaplet_m3_snapshot after=QAPLET_M3_SNAPSHOT_INIT;CHECK(!qaplet_get_m3_snapshot(r,&after,NULL)&&after.native_handles==before.native_handles);}
  if(!strcmp(argv[1],"windows-map-failure")||!strcmp(argv[1],"windows-copy-failure")||!strcmp(argv[1],"windows-flush")||!strcmp(argv[1],"windows-reopen-failure")||!strcmp(argv[1],"windows-reopen-unsupported")){CHECK(!finish(r));puts("controlled Windows native failure and resource retirement: pass");return 0;}
  CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,0,&d,NULL)==QAPLET_IO_ERROR&&d.reason!=QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_BUSY);
  qaplet_m2_diagnostic info=QAPLET_M2_DIAGNOSTIC_INIT;CHECK(!qaplet_get_m2_diagnostic(r,&info,NULL)&&info.native_uncertain_handles==(held_view?0:1)&&info.cleanup_error_domain==QAPLET_ERROR_DOMAIN_ERRNO&&!info.primary_reason);
  if(!strcmp(argv[1],"windows-staging-close")){char data[4];uint32_t got=0;CHECK(held_section&&ReadFile(held_section,data,4,&got,NULL)&&got==4&&!memcmp(data,"seed",4));}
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
