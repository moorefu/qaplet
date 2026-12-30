/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#ifdef QAPLET_PORTABLE
#include "qjb_app.h"
#ifdef QAPLET_BUILDER
#include "qjb_build.h"
#include "qjb_template.h"
#endif
#endif
#include "version_generated.h"
/* Product-private drive boundary; this is not an Embed SDK API. It uses run's
 * automatic liveness rules and returns before the first independent delivery
 * can replace the completed entry result that the CLI must copy. */
qaplet_code qaplet_drive_entry(qaplet_runtime *, qaplet_drive_result *, qaplet_diagnostic *);
/* The CLI authorizes synchronous Windows pipes and identifies temporary POSIX flags. */
qaplet_code qaplet_create_m3_cli(const qaplet_m3_config *,unsigned,qaplet_runtime **,qaplet_diagnostic *);
/* Product-private strict input validation, shared with the SDK path boundary. */
int qaplet_utf8_valid(const char *,size_t);
#include <inttypes.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>
#include <sys/stat.h>
#include "libc/dce.h"
#include "pipe_write.h"
#include "node_native_path.h"
#include "libc/nt/console.h"
#include "libc/nt/events.h"
#include "libc/nt/dll.h"
#include "libc/nt/errors.h"
#include "libc/nt/ipc.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"
#include "libc/nt/synchronization.h"
#include "libc/nt/nt/file.h"
#include "libc/nt/struct/filemodeinformation.h"
#include "libc/str/str.h"
#include "libc/runtime/runtime.h"
#include "libc/nt/memory.h"
#if defined(__x86_64__) && defined(QAPLET_CLI_CONSOLE_BOOTSTRAP)
#include "cli_console.h"
#endif
extern uint32_t GetFileType(int64_t);
extern bool32 GetOverlappedResult(int64_t,struct NtOverlapped *,uint32_t *,bool32);
extern bool32 CancelIoEx(int64_t,struct NtOverlapped *);
extern bool32 DuplicateHandle(int64_t,int64_t,int64_t,int64_t *,uint32_t,bool32,uint32_t);

/* Node mode takes raw Windows environment strings. Cosmopolitan's environ
 * deliberately translates path-like values for POSIX consumers; using it here
 * would change application data such as USERPROFILE and arbitrary path values.
 * The returned single allocation is Host input, copied by the M3 factory. */
static qaplet_code node_environment(qaplet_string **output,size_t *count){
  extern char **environ;*output=NULL;*count=0;
  const size_t pair_limit=1024,byte_limit=1048576;
  size_t pairs=0,bytes=0;
  /* Refuse known oversize inherited input before the OS snapshot allocation. */
  for(size_t index=0;environ[index];++index){
    if(IsWindows() && environ[index][0]=='=')continue;
    if(pairs==pair_limit)return QAPLET_RESOURCE_LIMIT;
    size_t n=strnlen(environ[index],byte_limit+1);
    if(n>=byte_limit || n+1>byte_limit-bytes)return QAPLET_RESOURCE_LIMIT;
    bytes+=n+1;++pairs;
  }
  if(!IsWindows()){
    qaplet_string *env=pairs ? calloc(pairs,sizeof(*env)) : NULL;
    if(pairs && !env)return QAPLET_MEMORY_LIMIT;
    for(size_t i=0;i<pairs;++i)env[i]=(qaplet_string){environ[i],strlen(environ[i])};
    *output=env;*count=pairs;return QAPLET_OK;
  }
  char16_t *wide=GetEnvironmentStrings();if(!wide)return QAPLET_IO_ERROR;
  qaplet_code code=QAPLET_OK;pairs=bytes=0;size_t scanned=0;
  const size_t scan_limit=byte_limit+26*32768;
  for(const char16_t *row=wide;*row && !code;){
    size_t n=0;
    while(row[n]){if(++scanned>scan_limit){code=QAPLET_RESOURCE_LIMIT;break;}++n;}
    if(code)break;
    if(row[0]!='='){
      if(pairs==pair_limit){code=QAPLET_RESOURCE_LIMIT;break;}
      size_t encoded=0;
      for(size_t i=0;i<n;++i){uint32_t p=row[i];if(p>=0xd800 && p<=0xdbff && i+1<n && row[i+1]>=0xdc00 && row[i+1]<=0xdfff){p=0x10000+((p-0xd800)<<10)+(row[++i]-0xdc00);}encoded+=p<128 ? 1 : p<2048 ? 2 : p<65536 ? 3 : 4;}
      if(encoded>=byte_limit || encoded+1>byte_limit-bytes){code=QAPLET_RESOURCE_LIMIT;break;}
      bytes+=encoded+1;++pairs;
    }
    row+=n+1;
  }
  qaplet_string *env=NULL;
  if(!code){env=calloc(1,pairs*sizeof(*env)+bytes);if(!env && (pairs || bytes))code=QAPLET_MEMORY_LIMIT;}
  if(!code && pairs){
    char *cursor=(char *)(env+pairs);size_t i=0;
    for(const char16_t *row=wide;*row;){
      size_t n=0;while(row[n])++n;
      if(row[0]!='='){
        tprecode16to8(cursor,bytes-(size_t)(cursor-(char *)(env+pairs)),row);
        size_t length=strlen(cursor);env[i++]=(qaplet_string){cursor,length};cursor+=length+1;
      }
      row+=n+1;
    }
  }
  if(!FreeEnvironmentStrings(wide) && !code)code=QAPLET_IO_ERROR;
  if(code){free(env);return code;}*output=env;*count=pairs;return QAPLET_OK;
}
static char *node_launch_path(const char *native){
  size_t size=node_display_size(native);if(size-1>32768)return NULL;
  char *path=malloc(size);if(path)node_display_copy(path,native);return path;
}
static char *node_entry_path(const char *input,qaplet_code *code){
  char *native=realpath(input,NULL),*path=NULL;int error=errno;
  if(native){if(node_display_size(native)-1>32768)*code=QAPLET_RESOURCE_LIMIT;else{path=node_launch_path(native);if(!path)*code=QAPLET_MEMORY_LIMIT;}free(native);return path;}
  if(error==ENOMEM){*code=QAPLET_MEMORY_LIMIT;return NULL;}
#ifdef __x86_64__
  if(IsWindows()&&error==ENOLINK){
    /* The selected libc refuses junction traversal. argv needs an absolute
     * launcher spelling; the Runtime performs actual target canonicalization
     * under its native storage/handle quotas. This bootstrap creates no handle. */
    size_t length=strlen(input);
    if(node_display_size(input)-1>32768){*code=QAPLET_RESOURCE_LIMIT;return NULL;}
    if(!qaplet_utf8_valid(input,length)){*code=QAPLET_INVALID_UTF8;return NULL;}
    char *display=node_launch_path(input);if(!display){*code=QAPLET_MEMORY_LIMIT;return NULL;}
    intptr_t module=GetModuleHandleW(u"kernel32.dll");
    uint32_t (__msabi *absolute)(const char16_t *,uint32_t,char16_t *,char16_t **)=module?(void *)GetProcAddress(module,"GetFullPathNameW"):NULL;
    if(!absolute){free(display);*code=QAPLET_UNSUPPORTED;return NULL;}
    const size_t units=32769,bytes=units*(2*sizeof(char16_t)+3)+1;
    char16_t *wide=malloc(bytes);if(!wide){free(display);*code=QAPLET_MEMORY_LIMIT;return NULL;}
    char16_t *result=wide+units;char *utf8=(char *)(result+units);
    tprecode8to16(wide,units,display);free(display);
    uint32_t count=absolute(wide,(uint32_t)units,result,NULL);
    if(!count)*code=QAPLET_MODULE_RESOLVE;
    else if(count>=units)*code=QAPLET_RESOURCE_LIMIT;
    else {
      for(uint32_t i=0;!*code&&i<count;++i)if(result[i]>=0xd800&&result[i]<=0xdfff){
        if(result[i]>0xdbff||i+1==count||result[i+1]<0xdc00||result[i+1]>0xdfff)*code=QAPLET_INVALID_UTF8;
        else ++i;
      }
      if(!*code){tprecode16to8(utf8,units*3+1,result);size_t n=strlen(utf8);
        if(n>32768)*code=QAPLET_RESOURCE_LIMIT;
        else {path=malloc(n+1);if(path)memcpy(path,utf8,n+1);else *code=QAPLET_MEMORY_LIMIT;}}
    }
    free(wide);return path;
  }
#endif
  *code=QAPLET_MODULE_RESOLVE;return NULL;
}
static qaplet_code node_application_arguments(int argc,char **argv,size_t first,qaplet_string *out,char **storage){
  *storage=NULL;if(first>=(size_t)argc)return QAPLET_OK;
  if(!IsWindows()){for(size_t i=first;i<(size_t)argc;++i)out[i-first]=(qaplet_string){argv[i],strlen(argv[i])};return QAPLET_OK;}
#ifdef __x86_64__
  /* shell32 is a permanent PE import for SHGetKnownFolderPath. Borrow it;
   * CommandLineToArgvW preserves literal user data before POSIX path rewriting. */
  intptr_t shell=GetModuleHandleW(u"shell32.dll");
  char16_t **(__msabi *parse)(const char16_t *,int *)=shell ? (void *)GetProcAddress(shell,"CommandLineToArgvW") : NULL;
  if(!parse)return QAPLET_UNSUPPORTED;
  int count=0;char16_t **wide=parse(GetCommandLine(),&count);if(!wide)return QAPLET_MEMORY_LIMIT;
  qaplet_code code=count==argc ? QAPLET_OK : QAPLET_INVALID_ARGUMENT;size_t bytes=0;
  for(size_t i=first;!code && i<(size_t)count;++i){
    size_t n=0;while(wide[i][n])++n;
    if(n>32767 || n*3+1>1048576-bytes){code=QAPLET_RESOURCE_LIMIT;break;}
    bytes+=n*3+1;
  }
  char *block=!code ? calloc(1,bytes) : NULL;if(!code && !block)code=QAPLET_MEMORY_LIMIT;
  if(!code){char *cursor=block;for(size_t i=first;i<(size_t)count;++i){tprecode16to8(cursor,bytes-(size_t)(cursor-block),wide[i]);size_t n=strlen(cursor);out[i-first]=(qaplet_string){cursor,n};cursor+=n+1;}}
  if(LocalFree(wide) && !code)code=QAPLET_IO_ERROR;
  if(code){free(block);return code;}*storage=block;return QAPLET_OK;
#else
  return QAPLET_UNSUPPORTED;
#endif
}

/* Process-owned interrupt facilities deliberately survive until process exit.
 * Removing a handler cannot join an entry which already copied its fd/HANDLE.
 * Keeping these two descriptors / two events and static state prevents reuse
 * by a late entry, including after Runtime destruction and during final output.
 * Neither asynchronous entry ever reads the Runtime pointer. */
static int interrupt_pipe[2]={-1,-1};
static int64_t interrupt_event,relay_event;
static unsigned interrupted,relay_shutdown,interrupt_error;
static unsigned node_interrupts,node_signal_pending;
/* A sealed mask belongs to final Host output. A late signal cancels its
 * backpressure wait without changing the selected application result. */
enum { NODE_SIGNAL_OUTPUT = 4 };
static qaplet_signal application_signal;
static pthread_t relay_thread;
static int64_t relay_native_handle;
static pthread_mutex_t relay_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t relay_condition;
static int relay_started,relay_done;
static qaplet_runtime *relay_runtime;
/* The relay route is published later than Runtime ownership of stdio. */
static int runtime_may_own_stdio,early_relay_retained;
static uint64_t cleanup_remaining_ns=5000000000ull;
static int cleanup_clock_failed;
_Static_assert(__atomic_always_lock_free(4,0),"interrupt publication is lock free");

static int clock_ns(uint64_t *value){
  struct timespec now;
  if(clock_gettime(CLOCK_MONOTONIC,&now) || now.tv_sec<0 ||
      (uint64_t)now.tv_sec>(UINT64_MAX-(uint64_t)now.tv_nsec)/1000000000)return 0;
  *value=(uint64_t)now.tv_sec*1000000000+now.tv_nsec;return 1;
}
static uint64_t begin_native_wait(void){uint64_t now=0;if(!clock_ns(&now))cleanup_clock_failed=1;return now;}
static void end_native_wait(uint64_t before,uint64_t observed){
  uint64_t now;
  if(!clock_ns(&now) || now<observed){cleanup_clock_failed=1;cleanup_remaining_ns=0;return;}
  uint64_t used=now-before;cleanup_remaining_ns=used>=cleanup_remaining_ns ? 0 : cleanup_remaining_ns-used;
}
static uint64_t remaining_ms(void){return cleanup_clock_failed ? 0 : cleanup_remaining_ns/1000000;}
static void unix_interrupt(int number){
  int saved=errno;unsigned char hint=1;
  if(__atomic_load_n(&node_interrupts,__ATOMIC_SEQ_CST)){
    unsigned signal=number==SIGINT ? QAPLET_SIGNAL_SIGINT : QAPLET_SIGNAL_SIGTERM;
    __atomic_fetch_or(&node_signal_pending,signal,__ATOMIC_SEQ_CST);
  }else __atomic_store_n(&interrupted,1,__ATOMIC_SEQ_CST);
  /* The write side is permanently nonblocking. Full means a wake is already
   * queued. EINTR is retried without allocation, logging or any SDK operation. */
  ssize_t n;do{n=write(interrupt_pipe[1],&hint,1);}while(n<0 && errno==EINTR);
  if(n<0 && errno!=EAGAIN && errno!=EWOULDBLOCK)__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);
  errno=saved;
}
#if defined(__x86_64__)
typedef bool32 (__msabi *ctrl_entry)(uint32_t);
static bool32 (__msabi *raw_set_event)(int64_t);
static bool32 (__msabi *raw_set_ctrl)(ctrl_entry,bool32);
static bool32 (__msabi *cancel_synchronous)(int64_t);
static bool32 (__msabi *compare_object_handles)(int64_t,int64_t);
/* Foreign OS threads have no Cosmopolitan TLS. Only inline lock-free atomics
 * and pre-resolved raw Win32 MS-ABI calls are allowed on this path. */
static bool32 __msabi __attribute__((no_instrument_function,no_stack_protector)) windows_interrupt(uint32_t control){
  if(control!=0)return 0;
  bool32 output_woken=1;
  if(__atomic_load_n(&node_interrupts,__ATOMIC_SEQ_CST)){
    unsigned state=__atomic_fetch_or(&node_signal_pending,QAPLET_SIGNAL_SIGINT,__ATOMIC_SEQ_CST);
    if(state&NODE_SIGNAL_OUTPUT)output_woken=raw_set_event(interrupt_event);
  }else{
    __atomic_store_n(&interrupted,1,__ATOMIC_SEQ_CST);
    output_woken=raw_set_event(interrupt_event);
  }
  bool32 relay_woken=raw_set_event(relay_event);
  if(!output_woken || !relay_woken)
    __atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);
  return 1;
}
#endif
static void route_node_signals(qaplet_runtime *runtime){
  if(!runtime)return;
  unsigned pending=__atomic_load_n(&node_signal_pending,__ATOMIC_SEQ_CST);
  do{
    if(!pending || (pending&NODE_SIGNAL_OUTPUT))return;
  }while(!__atomic_compare_exchange_n(&node_signal_pending,&pending,0,0,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST));
  for(unsigned signal=QAPLET_SIGNAL_SIGINT;signal<=QAPLET_SIGNAL_SIGTERM;signal*=2){
    if(!(pending&signal))continue;
    qaplet_code code=qaplet_post_signal(runtime,signal,NULL);
    if(code && code!=QAPLET_BAD_STATE)__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);
  }
}
static void *interrupt_relay(void *unused){
  (void)unused;
  if(IsWindows()){
    int64_t native=0;
    if(!DuplicateHandle(-1,-2,-1,&native,0,0,2)){
      __atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);goto done;
    }
    __atomic_store_n(&relay_native_handle,native,__ATOMIC_SEQ_CST);
  }
  for(;;){
    if(IsWindows()){
      if(WaitForSingleObject(relay_event,0xffffffff)!=0){__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);break;}
    }else{
      unsigned char hints[128];ssize_t n;
      do{n=read(interrupt_pipe[0],hints,sizeof(hints));}while(n<0 && errno==EINTR);
      if(n<=0){__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);break;}
    }
    if(__atomic_load_n(&relay_shutdown,__ATOMIC_SEQ_CST))break;
    qaplet_runtime *runtime=__atomic_load_n(&relay_runtime,__ATOMIC_SEQ_CST);
    if(__atomic_load_n(&node_interrupts,__ATOMIC_SEQ_CST))route_node_signals(runtime);
    else if(runtime && __atomic_load_n(&interrupted,__ATOMIC_SEQ_CST) && qaplet_request_stop(runtime,NULL))
      __atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);
  }
done:
  pthread_mutex_lock(&relay_mutex);relay_done=1;
  pthread_cond_broadcast(&relay_condition);pthread_mutex_unlock(&relay_mutex);return NULL;
}
static int open_interrupt_pipe(void){
  int fds[2],error;
  if(pipe2(fds,O_CLOEXEC))return 0;
  /* A closed inherited route must stay vacant for stdio attachment and output. */
  for(int i=0;i<2;++i)if(fds[i]<=STDERR_FILENO){
    int original=fds[i],copy=fcntl(original,F_DUPFD_CLOEXEC,STDERR_FILENO+1);
    if(copy<0)goto failed;
    fds[i]=copy;
    if(close(original))goto failed;
  }
  if(fcntl(fds[1],F_SETFL,O_NONBLOCK)<0)goto failed;
  interrupt_pipe[0]=fds[0];interrupt_pipe[1]=fds[1];return 1;
failed:
  error=errno;
  close(fds[0]);close(fds[1]);
  errno=error;
  return 0;
}
static int install_interrupts(void){
  pthread_condattr_t attr;
  if(pthread_condattr_init(&attr))return 0;
  int error=pthread_condattr_setclock(&attr,CLOCK_MONOTONIC);
  if(!error)error=pthread_cond_init(&relay_condition,&attr);
  pthread_condattr_destroy(&attr);if(error)return 0;
  if(IsWindows()){
#if defined(__x86_64__)
    int64_t kernel=LoadLibraryA("kernel32.dll");if(!kernel)return 0;
    raw_set_event=(__typeof__(raw_set_event))GetProcAddress(kernel,"SetEvent");
    raw_set_ctrl=(__typeof__(raw_set_ctrl))GetProcAddress(kernel,"SetConsoleCtrlHandler");
    cancel_synchronous=(__typeof__(cancel_synchronous))GetProcAddress(kernel,"CancelSynchronousIo");
    intptr_t base=GetModuleHandleW(u"KernelBase.dll");
    if(base)compare_object_handles=(__typeof__(compare_object_handles))GetProcAddress(base,"CompareObjectHandles");
    interrupt_event=CreateEvent(NULL,1,0,NULL);relay_event=CreateEvent(NULL,0,0,NULL);
    if(!raw_set_event || !raw_set_ctrl || !cancel_synchronous || !interrupt_event || !relay_event)return 0;
    /* Register only after every asynchronous target is fully initialized. */
    if(!raw_set_ctrl(windows_interrupt,1))return 0;
#else
    return 0;
#endif
  }else{
    if(!open_interrupt_pipe())return 0;
    struct sigaction action={0};action.sa_handler=unix_interrupt;
    struct sigaction previous_int;
    sigemptyset(&action.sa_mask);sigaddset(&action.sa_mask,SIGINT);sigaddset(&action.sa_mask,SIGTERM);
    if(sigaction(SIGINT,&action,&previous_int))return 0;
    if(sigaction(SIGTERM,&action,NULL)){
      sigaction(SIGINT,&previous_int,NULL);return 0;
    }
  }
  pthread_attr_t thread_attr;
  if(pthread_attr_init(&thread_attr))return 0;
  error=pthread_attr_setstacksize(&thread_attr,1048576);
  if(!error)error=pthread_create(&relay_thread,&thread_attr,interrupt_relay,NULL);
  pthread_attr_destroy(&thread_attr);if(error)return 0;
  relay_started=1;return 1;
}
static void stop_relay(void){
  if(__atomic_load_n(&node_interrupts,__ATOMIC_SEQ_CST))
    __atomic_fetch_or(&node_signal_pending,NODE_SIGNAL_OUTPUT,__ATOMIC_SEQ_CST);
  if(!relay_started)return;
  __atomic_store_n(&relay_shutdown,1,__ATOMIC_SEQ_CST);
  if(IsWindows()){if(!SetEvent(relay_event))__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);}
  else{unsigned char hint=0;ssize_t n;do{n=write(interrupt_pipe[1],&hint,1);}while(n<0 && errno==EINTR);
    if(n<0 && errno!=EAGAIN && errno!=EWOULDBLOCK)__atomic_store_n(&interrupt_error,1,__ATOMIC_SEQ_CST);}
}
static int close_relay_handle(void){
  if(!IsWindows())return 1;
  int64_t native=__atomic_load_n(&relay_native_handle,__ATOMIC_SEQ_CST);
  if(native && !CloseHandle(native))return 0;
  __atomic_store_n(&relay_native_handle,0,__ATOMIC_SEQ_CST);return 1;
}
static int retire_relay(void){
  if(!relay_started)return close_relay_handle();
  uint64_t before=begin_native_wait(),deadline_ns;
  if(cleanup_clock_failed || UINT64_MAX-before<cleanup_remaining_ns)return 0;
  deadline_ns=before+cleanup_remaining_ns;
  struct timespec deadline={deadline_ns/1000000000,deadline_ns%1000000000};
  pthread_mutex_lock(&relay_mutex);
  int error=0,joined=0;
  uint64_t retry_ns=1000000,observed=before;
  for(;;){
    struct timespec until=deadline;
    int retry=0;
    if(relay_done){
      if(IsWindows()){
        /* The function's notification precedes pthread/TLS retirement. Wait
         * on the real thread, within the same monotonic cleanup deadline. */
        int64_t native=__atomic_load_n(&relay_native_handle,__ATOMIC_SEQ_CST);
        uint64_t current=0;
        if(!native)break;
        if(!clock_ns(&current) || current<before){cleanup_clock_failed=1;break;}
        observed=current;
        uint32_t timeout=current<deadline_ns ? (deadline_ns-current)/1000000 : 0;
        pthread_mutex_unlock(&relay_mutex);
        uint32_t waited=WaitForSingleObject(native,timeout);
        error=waited==0 ? pthread_tryjoin_np(relay_thread,NULL) : ETIMEDOUT;
        pthread_mutex_lock(&relay_mutex);joined=!error;break;
      }
      error=pthread_tryjoin_np(relay_thread,NULL);if(!error){joined=1;break;}if(error!=EBUSY)break;
      /* The relay has sent its last notification, but pthread/TLS teardown
       * can still be running. Recheck only after EBUSY, backing off within
       * the original cleanup deadline. Only a real join releases ownership. */
      uint64_t now;
      if(!clock_ns(&now) || now<observed){cleanup_clock_failed=1;break;}
      observed=now;
      if(now>=deadline_ns)break;
      if(retry_ns<deadline_ns-now){
        uint64_t next=now+retry_ns;
        until=(struct timespec){next/1000000000,next%1000000000};
        retry_ns*=2;retry=1;
      }
    }
    if(!cleanup_remaining_ns)break;
    error=pthread_cond_timedwait(&relay_condition,&relay_mutex,&until);
    if(error==ETIMEDOUT && retry)continue;
    if(error){if(error==ETIMEDOUT && relay_done)joined=!pthread_tryjoin_np(relay_thread,NULL);break;}
  }
  pthread_mutex_unlock(&relay_mutex);end_native_wait(before,observed);
  if(joined){
    relay_started=0;__atomic_store_n(&relay_runtime,NULL,__ATOMIC_SEQ_CST);
  }
  return joined && close_relay_handle();
}

typedef struct host_output_record {
  struct NtOverlapped operation;
  struct host_output_record *next;
  int64_t handle,ready,thread_handle;
  pthread_t thread;
  uint64_t egress_deadline;
  uint32_t size,written,error;
  unsigned cancel_requested;
  int unresolved_io;
  char data[65536];
} host_output_record;
static host_output_record *retained_output;
static int host_output_incomplete;
static int interrupt_reported;

static int output_cancelled(void){
  unsigned pending=__atomic_load_n(&node_signal_pending,__ATOMIC_SEQ_CST);
  return (pending&NODE_SIGNAL_OUTPUT) && (pending&(QAPLET_SIGNAL_SIGINT|QAPLET_SIGNAL_SIGTERM));
}

static int output_interrupted(void){
  return output_cancelled() || __atomic_load_n(&interrupted,__ATOMIC_SEQ_CST);
}
static uint64_t egress_remaining_ns(uint64_t deadline){
  uint64_t now;
  return clock_ns(&now) && now<deadline ? deadline-now : 0;
}
static uint32_t output_wait(int64_t event,uint64_t egress_deadline){
  if(egress_deadline){
    /* Every chunk shares the logical output deadline. Use the independent
     * manual-reset interrupt event while the relay may still own its event. */
    if(output_interrupted())return 1;
    uint32_t timeout=egress_remaining_ns(egress_deadline)/1000000;
    int64_t events[]={event,interrupt_event};
    return WaitForMultipleObjects(2,events,0,timeout);
  }
  if(!interrupt_event)return WaitForSingleObject(event,0xffffffff);
  int64_t events[]={event,interrupt_event,relay_event};
  for(;;){
    if(output_interrupted())return 1;
    uint32_t result=WaitForMultipleObjects(relay_started ? 2 : 3,events,0,0xffffffff);
    if(result!=1 && result!=2)return result;
    /* Either independent native hint can wake final output. The auto-reset
     * relay event can also contain its earlier ordinary shutdown hint. */
  }
}
static uint32_t output_cleanup_wait(int64_t event){
  uint64_t before=begin_native_wait();uint32_t result=WaitForSingleObject(event,(uint32_t)remaining_ms());
  end_native_wait(before,before);return result;
}
static void retain_output(host_output_record *owned,int unresolved_io){
  owned->unresolved_io=unresolved_io;
  owned->next=retained_output;retained_output=owned;host_output_incomplete=1;
}
static int route_has_unresolved_output(int64_t handle){
  for(host_output_record *owned=retained_output;owned;owned=owned->next){
    if(!owned->unresolved_io)continue;
    if(owned->handle==handle)return 1;
#if defined(__x86_64__)
    /* Duplicate inherited HANDLEs can share a file object. Treat every
     * comparison error other than a confirmed distinct object as unsafe. */
    if(!compare_object_handles)return 1;
    SetLastError(0);
    if(compare_object_handles(owned->handle,handle) || GetLastError()!=kNtErrorNotSameObject)return 1;
#else
    return 1;
#endif
  }
  return 0;
}
static int windows_asynchronous(int64_t handle,int *asynchronous){
  struct NtIoStatusBlock status={0};struct NtFileModeInformation mode={0};
  if(NtQueryInformationFile(handle,&status,&mode,sizeof(mode),kNtFileModeInformation)<0)return 0;
  *asynchronous=!(mode.Mode&0x30);return 1;
}
static int writer_cancelled(const host_output_record *owned){
  return __atomic_load_n(&owned->cancel_requested,__ATOMIC_SEQ_CST) ||
         (owned->egress_deadline && (output_interrupted() || !egress_remaining_ns(owned->egress_deadline)));
}
static void *synchronous_output(void *context){
  host_output_record *owned=context;int64_t native=0;
  if(!DuplicateHandle(-1,-2,-1,&native,0,0,2))owned->error=GetLastError();
  __atomic_store_n(&owned->thread_handle,native,__ATOMIC_SEQ_CST);
  SetEvent(owned->ready);
  if(writer_cancelled(owned))owned->error=1;
  if(!owned->error && owned->egress_deadline){
    /* A synchronous handle query can wait behind I/O on the same file
     * object. Keep the query on the cancelable writer as well. */
    int asynchronous;
    if(!windows_asynchronous(owned->handle,&asynchronous) || asynchronous)owned->error=1;
  }
  /* Cancellation can race a native call after its final admission check.
   * The owner retains everything unless I/O and thread exit are proved. */
  if(writer_cancelled(owned))owned->error=1;
  if(!owned->error && !WriteFile(owned->handle,owned->data,owned->size,&owned->written,NULL))owned->error=GetLastError();
  SetEvent(owned->operation.hEvent);return NULL;
}
static qaplet_code write_output(unsigned,const char *,size_t);
static void report_error(const char *);
static int gui_application(void);

#if defined(QAPLET_APP_MODES) && defined(QAPLET_PORTABLE_APP) && defined(__x86_64__)
/* Resolve the optional timed dialog from the system DLL only. The shell may
 * have launched us with no console or writable working directory. Never
 * include command-line, environment or exception data in a desktop prompt. */
static void gui_failure(void) {
  int64_t module = GetModuleHandleW(u"user32.dll");
  int (__msabi *show)(int64_t, const char16_t *, const char16_t *,
                      unsigned, unsigned short, unsigned) =
      module ? (void *)GetProcAddress(module, "MessageBoxTimeoutW") : NULL;
  if (show) show(0, u"The application could not start or finish.\n"
                    u"Check the browser installation and the application log. "
                    u"Run the CLI build for details.",
                 u"Qaplet application error", 0x10, 0, 8000);
}
#endif

static int finish(int status) {
  /* The supplied Cosmopolitan exit path encodes POSIX wait status on PE.
   * CLI status is a raw OS contract. Complete SDK cleanup and stdio first. */
  stop_relay();
  if(!retire_relay()){
    if(!runtime_may_own_stdio)early_relay_retained=1;
    report_error(relay_started ? "qaplet: native cleanup incomplete (interrupt relay retained)\n" :
                                "qaplet: native cleanup incomplete (interrupt relay handle retained)\n");
    status=1;
  }else if(early_relay_retained){
    report_error("qaplet: native cleanup incomplete at first check (interrupt relay later retired)\n");
    status=1;
  }
  if(__atomic_load_n(&interrupted,__ATOMIC_SEQ_CST)){
    if(!interrupt_reported)report_error("qaplet: EXECUTION_STOPPED (OS interrupt)\n");status=1;
  }
  if(host_output_incomplete){
    report_error("qaplet: Host output native cleanup incomplete; storage retained until process exit\n");
    if(!status)status=1;
  }
  fflush(NULL);
  if (IsWindows()) {
#if defined(__x86_64__) && defined(QAPLET_CLI_CONSOLE_BOOTSTRAP)
    if (!restore_console_bootstrap()) {
      report_error("qaplet: standard stream restoration incomplete (Windows Console bootstrap)\n");
      if (!status || application_signal) status = 1;
    }
#endif
    if(application_signal==QAPLET_SIGNAL_SIGINT && status==130)ExitProcess(0xc000013a);
#if defined(QAPLET_APP_MODES) && defined(QAPLET_PORTABLE_APP) && defined(__x86_64__)
    if (status && gui_application()) gui_failure();
#endif
    ExitProcess(status);
  }
  if(application_signal && (status==130 || status==143)){
    /* Keep every competing disposition installed through process exit. A
     * second delivery of the selected signal has the same native outcome. */
    int signum=application_signal==QAPLET_SIGNAL_SIGINT ? SIGINT : SIGTERM;
    struct sigaction action={0};action.sa_handler=SIG_DFL;sigemptyset(&action.sa_mask);
    sigset_t unblocked;sigemptyset(&unblocked);sigaddset(&unblocked,signum);
    if(!sigaction(signum,&action,NULL) && !pthread_sigmask(SIG_UNBLOCK,&unblocked,NULL))raise(signum);
    report_error("qaplet: default signal exit failed\n");return 1;
  }
  return status;
}

static int invalid_arguments(void) {
  report_error("qaplet: INVALID_ARGUMENT\n");
  return finish(2);
}

static int parse_budget(const char *text, uint64_t *output) {
  if (!*text) return 0;
  uint64_t value=0;
  for (;*text;++text) {
    if (*text<'0' || *text>'9' || value>(UINT64_MAX-(unsigned)(*text-'0'))/10) return 0;
    value=value*10+(unsigned)(*text-'0');
  }
  *output=value;
  return 1;
}

typedef struct {
  int changed[3], flags[3];
  qaplet_io_endpoint pipes[3];
} cli_stdio;

static qaplet_code prepare_node_stdio(cli_stdio *host,unsigned *leased) {
  if(IsWindows())return QAPLET_OK;
  for(int stream=0;stream<3;++stream){
    struct stat status;
    if(fstat(stream,&status))return QAPLET_IO_ERROR;
    if(S_ISFIFO(status.st_mode)){
      int flags=fcntl(stream,F_GETFL);
      if(flags<0)return QAPLET_IO_ERROR;
      if(!(flags&O_NONBLOCK)){
        host->flags[stream]=flags;
        *leased|=1u<<stream;
      }
    }
  }
  /* Observe all incoming flags before changing any: two redirections can
   * share the same open file description and see each other's updates. */
  for(int stream=0;stream<3;++stream)if(*leased&(1u<<stream)){
    int flags=fcntl(stream,F_GETFL);
    if(flags<0)return QAPLET_IO_ERROR;
    if(flags&O_NONBLOCK)continue;
    if(fcntl(stream,F_SETFL,flags|O_NONBLOCK))return QAPLET_IO_ERROR;
    host->changed[stream]=1;
  }
  return QAPLET_OK;
}

/* The CLI is the Host of these inherited routes. It authorizes temporary
 * O_NONBLOCK on POSIX pipes, including the shared open file description; no
 * other participant may change flags or perform concurrent IO during this
 * ownership interval. The SDK itself continues to be a non-mutating borrower.
 * Unsupported/invalid routes remain absent from the first JS stdio snapshot.
 * In particular a synchronous Windows pipe is never treated as overlapped. */
static qaplet_code connect_stdio(qaplet_runtime *runtime,cli_stdio *host,qaplet_diagnostic *diagnostic) {
  qaplet_io_endpoint terminals[3];unsigned count=0;
  for(uint32_t stream=0;stream<3;++stream){
    qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
    qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;
    qaplet_code code=qaplet_stdio_inspect(runtime,stream,&info,diagnostic);
    if(code)return code;
    if(info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE){
      qaplet_tty_options options=QAPLET_TTY_OPTIONS_INIT;
      qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;
      /* Join only the actual selected route. An unrelated terminal gets its
       * own explicit lease; no alternate device is opened. Zero flags preserve
       * terminal modes. JS may release this group, await closed, then acquire
       * raw/VT facades; exports are deliberately the first-import snapshot. */
      code=QAPLET_UNSUPPORTED;
      for(unsigned i=0;i<count && code==QAPLET_UNSUPPORTED;++i)
        code=qaplet_tty_join(runtime,&terminals[i],stream,&options,&endpoint,&status,diagnostic);
      if(code==QAPLET_UNSUPPORTED){
        code=qaplet_tty_acquire(runtime,stream,&options,&endpoint,&status,diagnostic);
        if(!code)terminals[count++]=endpoint;
      }
      if(code==QAPLET_UNSUPPORTED)continue;
      if(code)return code;
    }else{
      if(!IsWindows() && info.kind==QAPLET_STDIO_PIPE && !info.supported){
        int flags=fcntl(stream,F_GETFL);
        if(flags<0)return QAPLET_IO_ERROR;
        host->flags[stream]=flags;
        if(fcntl(stream,F_SETFL,flags|O_NONBLOCK)<0)return QAPLET_IO_ERROR;
        host->changed[stream]=1;info.supported=1;
      }
      if(!info.supported)continue;
      code=qaplet_stdio_attach(runtime,stream,&endpoint,&info,diagnostic);
      if(code)return code;
      host->pipes[stream]=endpoint;
    }
  }
  return QAPLET_OK;
}

static qaplet_code restore_stdio(qaplet_runtime *runtime,cli_stdio *host,int quiescent) {
  qaplet_code result=QAPLET_OK;
  for(int stream=2;stream>=0;--stream)if(host->changed[stream]){
    int retired=quiescent || !host->pipes[stream].generation;
    if(!retired){
      qaplet_io_endpoint_status status=QAPLET_IO_ENDPOINT_STATUS_INIT;
      qaplet_code code=qaplet_get_io_endpoint_status(runtime,&host->pipes[stream],&status,NULL);
      retired=code==QAPLET_INVALID_HANDLE || (!code && status.ended && !status.physical_pending);
    }
    /* An unrelated retained file/helper must not prevent restoring an already
     * retired pipe. Conversely a live operation keeps its flags until exit. */
    if(!retired || fcntl(stream,F_SETFL,host->flags[stream])<0)result=QAPLET_IO_ERROR;
    else host->changed[stream]=0;
  }
  return result;
}

static qaplet_code render_result(const qaplet_result *result,char **out,size_t *length) {
  size_t capacity=result->type==QAPLET_VALUE_BYTES ? result->length*2+3 :
                  result->type==QAPLET_VALUE_STRING ? result->length+1 : 128;
  char *text=malloc(capacity);if(!text)return QAPLET_MEMORY_LIMIT;size_t n=0;
  switch (result->type) {
    case QAPLET_VALUE_UNDEFINED: n=sprintf(text,"undefined");break;
    case QAPLET_VALUE_NULL: n=sprintf(text,"null");break;
    case QAPLET_VALUE_BOOL: n=sprintf(text,"%s",result->boolean ? "true" : "false");break;
    case QAPLET_VALUE_DOUBLE:
      if (isnan(result->number)) n=sprintf(text,"NaN");
      else if (isinf(result->number)) n=sprintf(text,"%s",signbit(result->number) ? "-Infinity" : "Infinity");
      else n=sprintf(text,"%.17g",result->number);
      break;
    case QAPLET_VALUE_INT64: n=sprintf(text,"%" PRId64,result->signed_integer);break;
    case QAPLET_VALUE_UINT64: n=sprintf(text,"%" PRIu64,result->unsigned_integer);break;
    case QAPLET_VALUE_STRING:
      n=result->length;if(n)memcpy(text,result->buffer,n);
      break;
    case QAPLET_VALUE_BYTES:
      text[n++]='0';text[n++]='x';
      for(size_t i=0;i<result->length;++i){unsigned byte=((unsigned char *)result->buffer)[i];text[n++]="0123456789abcdef"[byte>>4];text[n++]="0123456789abcdef"[byte&15];}
      break;
  }
  text[n++]='\n';*out=text;*length=n;return QAPLET_OK;
}

/* A one-shot Host write after native retirement, not another loop/SDK backend.
 * Win32 CRT offsets can be cached separately from the shared HANDLE position
 * advanced by managed IO. Use the actual selected route for final output too.
 * Console gets explicit UTF-16, independent of the console output code page;
 * its UTF-8 text boundary is the same strict scalar subset as the SDK adapter. */
static qaplet_code write_output(unsigned stream,const char *data,size_t size) {
  /* With no Runtime, retire the ordinary relay before the owner consumes
   * final-output wake hints. */
  if(relay_started && !runtime_may_own_stdio && !early_relay_retained){
    stop_relay();
    if(!retire_relay())early_relay_retained=1;
  }
  if(output_cancelled())return QAPLET_EXECUTION_STOPPED;
  if(IsWindows()){
    /* Later routes can alias a still-pending synchronous pipe. Even querying
     * that alias on the owner can block until the earlier I/O completes. */
    int64_t handle=GetStdHandle(-10-(int)stream);uint32_t mode=0;
    if(!handle || handle==-1 || route_has_unresolved_output(handle))return QAPLET_IO_ERROR;
    int console=GetConsoleMode(handle,&mode);
    int asynchronous=0;uint32_t type=0;
    uint64_t egress_deadline=0;
    if(!console){
      type=GetFileType(handle);if(!type)return QAPLET_IO_ERROR;
      if(type==3 && (relay_started || early_relay_retained)){
        /* The early verdict remains binding after any late relay join. An
         * SDK factory can own native stdio before publishing to the relay. */
        uint64_t now,window=250000000;
        if(runtime_may_own_stdio || !clock_ns(&now) || now>UINT64_MAX-window)return QAPLET_IO_ERROR;
        egress_deadline=now+window;
      }else if(type==1 || type==3){
        if(!windows_asynchronous(handle,&asynchronous))return QAPLET_IO_ERROR;
        if(type==1 && asynchronous)return QAPLET_UNSUPPORTED; /* no async-file expansion */
        if(type==3 && asynchronous){uint32_t flags=0,quota=0;
          if(!GetNamedPipeInfo(handle,&flags,&quota,NULL,NULL) || (flags&4) || !quota)return QAPLET_UNSUPPORTED;
        }
      }
    }
    while(size){
      if(output_cancelled())return QAPLET_EXECUTION_STOPPED;
      if(egress_deadline && !egress_remaining_ns(egress_deadline))return QAPLET_IO_ERROR;
      uint32_t written=0;
      if(!console){
        uint32_t chunk=size>65536 ? 65536 : size;
        if(asynchronous){
          /* One bounded Host-owned operation after SDK retirement. Both the
           * unique OVERLAPPED/event and its copied bytes survive a pending IRP.
           * A failed completion query is not proof of physical retirement. */
          host_output_record *owned=malloc(sizeof(*owned));if(!owned)return QAPLET_MEMORY_LIMIT;
          owned->operation=(struct NtOverlapped){0};owned->handle=handle;memcpy(owned->data,data,chunk);
          owned->operation.hEvent=CreateEvent(NULL,1,0,NULL);
          if(!owned->operation.hEvent){free(owned);return QAPLET_IO_ERROR;}
          int accepted=WriteFile(handle,owned->data,chunk,NULL,&owned->operation);
          uint32_t error=accepted ? 0 : GetLastError();
          int stopped=0,terminal=1;
          if(accepted || error==997){
            uint32_t waited=output_wait(owned->operation.hEvent,0);
            if(waited==1){stopped=1;CancelIoEx(handle,&owned->operation);waited=output_cleanup_wait(owned->operation.hEvent);}
            if(waited!=0)terminal=0;
            else if(!GetOverlappedResult(handle,&owned->operation,&written,0) && GetLastError()!=995)terminal=0;
          }
          if(!terminal){
            retain_output(owned,1);return QAPLET_IO_ERROR;
          }
          if(!CloseHandle(owned->operation.hEvent)){
            retain_output(owned,0);return QAPLET_IO_ERROR;
          }
          free(owned);
          if(stopped)return QAPLET_EXECUTION_STOPPED;
          if(!accepted && error!=997)return QAPLET_IO_ERROR;
        }else if(stream==2 && type==1){
          /* A bounded diagnostic to an actual synchronous regular file has no
           * retained IRP/Host thread. Do not require another helper retirement
           * after the shared cleanup wait budget is already exhausted. Like
           * any native syscall this is not a whole-function hard deadline. */
          if(!WriteFile(handle,data,chunk,&written,NULL))return QAPLET_IO_ERROR;
        }else if(interrupt_event){
          /* Synchronous inherited pipes are still unsupported by the SDK.
           * Final Host output runs on an owned helper: CancelSynchronousIo can
           * race the syscall's acceptance, so only actual thread retirement
           * permits freeing its copied bytes/stack; timeout retains all of it. */
          host_output_record *owned=calloc(1,sizeof(*owned));if(!owned)return QAPLET_MEMORY_LIMIT;
          owned->handle=handle;owned->size=chunk;memcpy(owned->data,data,chunk);
          owned->egress_deadline=egress_deadline;
          owned->ready=CreateEvent(NULL,1,0,NULL);owned->operation.hEvent=CreateEvent(NULL,1,0,NULL);
          if(!owned->ready || !owned->operation.hEvent){retain_output(owned,0);return QAPLET_IO_ERROR;}
          pthread_attr_t attr;int error=pthread_attr_init(&attr);
          if(!error){
            error=pthread_attr_setstacksize(&attr,1048576);
            if(!error && writer_cancelled(owned))error=ECANCELED;
            if(!error)error=pthread_create(&owned->thread,&attr,synchronous_output,owned);
            pthread_attr_destroy(&attr);
          }
          if(error){CloseHandle(owned->ready);CloseHandle(owned->operation.hEvent);free(owned);return QAPLET_IO_ERROR;}
          uint32_t waited=output_wait(owned->ready,egress_deadline);
          if(!waited)waited=output_wait(owned->operation.hEvent,egress_deadline);
          int stopped=waited==1,aborted=waited!=0;
          if(aborted){
            __atomic_store_n(&owned->cancel_requested,1,__ATOMIC_SEQ_CST);
#if defined(__x86_64__)
            int64_t thread_handle=__atomic_load_n(&owned->thread_handle,__ATOMIC_SEQ_CST);
            if(thread_handle)cancel_synchronous(thread_handle);
#endif
            waited=output_cleanup_wait(owned->operation.hEvent);
          }
          if(waited!=0){retain_output(owned,1);return QAPLET_IO_ERROR;}
          int64_t thread_handle=__atomic_load_n(&owned->thread_handle,__ATOMIC_SEQ_CST);
          if(!thread_handle || output_cleanup_wait(thread_handle)!=0 || pthread_tryjoin_np(owned->thread,NULL)){
            retain_output(owned,0);return QAPLET_IO_ERROR;
          }
          written=owned->written;uint32_t native_error=owned->error;
          if(!CloseHandle(thread_handle) || !CloseHandle(owned->ready) || !CloseHandle(owned->operation.hEvent)){retain_output(owned,0);return QAPLET_IO_ERROR;}
          free(owned);if(stopped)return QAPLET_EXECUTION_STOPPED;if(aborted || native_error)return QAPLET_IO_ERROR;
        }else if(!WriteFile(handle,data,chunk,&written,NULL))return QAPLET_IO_ERROR;
        if(!written || written>chunk)return QAPLET_IO_ERROR;
        data+=written;size-=written;
      }else{
        char16_t wide[1024];uint32_t count=0;size_t used=0;
        while(used<size && count<1022){
          unsigned first=(unsigned char)data[used++],scalar=first,following=0,minimum=0;
          if(first>=128){if(first>=194 && first<=223){scalar=first&31;following=1;minimum=128;}
            else if(first<=239 && first>=224){scalar=first&15;following=2;minimum=2048;}
            else if(first<=244 && first>=240){scalar=first&7;following=3;minimum=65536;}
            else return QAPLET_INVALID_UTF8;}
          if(following>size-used)return QAPLET_INVALID_UTF8;
          for(unsigned i=0;i<following;++i){unsigned next=(unsigned char)data[used++];if((next&192)!=128)return QAPLET_INVALID_UTF8;scalar=(scalar<<6)|(next&63);}
          if(scalar<minimum || scalar>0x10ffff || (scalar>=0xd800 && scalar<=0xdfff))return QAPLET_INVALID_UTF8;
          if(scalar>65535){scalar-=65536;wide[count++]=0xd800+(scalar>>10);wide[count++]=0xdc00+(scalar&1023);}else wide[count++]=scalar;
        }
        uint32_t at=0;
        while(at<count){if(!WriteConsole(handle,wide+at,count-at,&written,NULL) || !written || written>count-at)return QAPLET_IO_ERROR;at+=written;}
        data+=used;size-=used;
      }
    }
    return QAPLET_OK;
  }
  /* The SDK and CLI preserve the same Host signal and descriptor state. */
  int failed=0,flags=fcntl(stream,F_GETFL),changed=0;
  if(flags<0)failed=1;
  else if(!(flags&O_NONBLOCK)){if(fcntl(stream,F_SETFL,flags|O_NONBLOCK)<0)failed=1;else changed=1;}
  while(size && !failed){
    if(output_cancelled() || (stream==1 && __atomic_load_n(&interrupted,__ATOMIC_SEQ_CST))){failed=1;break;}
    ssize_t n=qaplet_pipe_write(stream,data,size);
    if(n<0 && errno==EINTR)continue;
    if(n<0 && (errno==EAGAIN || errno==EWOULDBLOCK)){
      if(relay_started || output_cancelled() || __atomic_load_n(&interrupted,__ATOMIC_SEQ_CST)){failed=1;break;}
      struct pollfd routes[]={{stream,POLLOUT,0},{interrupt_pipe[0],POLLIN,0}};
      int ready;do{ready=poll(routes,interrupt_pipe[0]>=0 ? 2 : 1,-1);}while(ready<0 && errno==EINTR && !output_cancelled() && !__atomic_load_n(&interrupted,__ATOMIC_SEQ_CST));
      if(ready<=0){failed=1;break;}
      /* After relay retirement its explicit shutdown hint may remain. */
      if(routes[1].revents && !output_cancelled() && !__atomic_load_n(&interrupted,__ATOMIC_SEQ_CST)){unsigned char hints[128];read(interrupt_pipe[0],hints,sizeof(hints));}
      continue;
    }
    if(n<=0){failed=1;break;}data+=n;size-=n;
  }
  if(changed && fcntl(stream,F_SETFL,flags)<0)failed=1;
  return failed ? QAPLET_IO_ERROR : QAPLET_OK;
}

static qaplet_code output_result(const qaplet_result *result) {
  char *data=NULL;size_t size=0;qaplet_code code=render_result(result,&data,&size);
  if(!code)code=write_output(1,data,size);free(data);return code;
}
static void report_error(const char *message) {
#if defined(QAPLET_APP_MODES) && defined(QAPLET_PORTABLE_APP) && defined(__x86_64__)
  if (gui_application()) {
    /* A GUI invocation has no stdio contract. Offer one bounded, redacted
     * fallback for failures before the app can diagnose itself. Only main
     * owns this path. Retain the failing exit status even if logging fails. */
    static int attempted;
    static const char hint[] =
        "Qaplet could not start or complete the application. "
        "Verify the original QJB and run the CLI build for details.\n";
    if (!attempted) {
      attempted = 1;
      char path[64];
      snprintf(path, sizeof(path), "qaplet-gui-%ld.log", (long)getpid());
      int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
      if (fd >= 0) {
        ssize_t sent = write(fd, hint, sizeof(hint)-1);
        if (close(fd) || sent != sizeof(hint)-1) host_output_incomplete = 1;
      }
    }
    return;
  }
#endif
  write_output(2,message,strlen(message));
}

#ifdef QAPLET_PORTABLE
static int print_package(const char *text) {
  return write_output(1, text, strlen(text)) != QAPLET_OK;
}

static int describe_package(int argc, char **argv) {
  int inspect = !strcmp(argv[1], "inspect");
  if (!install_interrupts()) { report_error("qaplet: interrupt setup failed\n"); return finish(1); }
  if ((argc != 3 && argc != 4) || !*argv[2] || argv[2][0] == '-' ||
      (argc == 4 && strcmp(argv[3], inspect ? "--json" : "--portable"))) return invalid_arguments();
  qjb_app *app;
  const char *reason;
  qaplet_code status = qjb_app_open(argv[2], 0, &app, &reason);
  if (status) {
    const char *category = status == QAPLET_IO_ERROR ? "ERR_QJB_IO" :
                           status == QAPLET_MODULE_LOAD && !strcmp(reason, "Invalid or unsupported QJB index") ? "ERR_QJB_FORMAT" :
                           status == QAPLET_MODULE_LOAD ? "ERR_QJB_INTEGRITY" :
                           status == QAPLET_UNSUPPORTED ? "ERR_QJB_MANIFEST" : "ERR_QJB_LIMIT";
    report_error(category); report_error(": "); report_error(reason); report_error("\n");
    return finish(1);
  }
  int error = qjb_app_describe(app, inspect, inspect && argc == 4, print_package);
  qjb_app_close(app);
  if (error) report_error("ERR_QJB_IO: cannot read or write package description\n");
  return finish(error ? 1 : 0);
}
#endif

#ifdef QAPLET_BUILDER
static int build_application(int argc, char **argv) {
  if (!install_interrupts()) { report_error("qaplet: interrupt setup failed\n"); return finish(1); }
  int pack = !strcmp(argv[1], "pack");
  int max_args = 13;
#ifdef QAPLET_APP_MODES
  if (!pack) max_args += 2;
#endif
  if ((argc < 5 || argc > max_args || !(argc & 1)) || !*argv[2] || argv[2][0] == '-') return invalid_arguments();
  qjb_options opts = {0};
#ifdef QAPLET_APP_MODES
  const char *mode = NULL;
#endif
  const char *output = NULL;
  for (int i = 3; i < argc; i += 2) {
    if (!*argv[i+1] || argv[i+1][0] == '-') return invalid_arguments();
    if (!strcmp(argv[i], "--entry") && !opts.entry) opts.entry = argv[i+1];
    else if (!strcmp(argv[i], "--npm") && !opts.npm) opts.npm = argv[i+1];
    else if (!strcmp(argv[i], "--npm-cache") && !opts.cache) opts.cache = argv[i+1];
    else if (!strcmp(argv[i], "--tgz") && !opts.tgz) opts.tgz = argv[i+1];
#ifdef QAPLET_APP_MODES
    else if (!pack && !strcmp(argv[i], "--mode") && !mode) {
      mode = argv[i+1];
      if (!strcmp(mode, "gui")) opts.gui_offset = QAPLET_GUI_OFFSET;
      /* Foreground services deliberately use the console host unchanged.
       * The entry owns readiness and shutdown. The supervisor owns restart. */
      else if (strcmp(mode, "cli") && strcmp(mode, "service")) return invalid_arguments();
    }
#endif
    else if (!strcmp(argv[i], "-o") && !output) output = argv[i+1];
    else return invalid_arguments();
  }
  if (!output || (!!opts.npm != !!(opts.cache || opts.tgz))) return invalid_arguments();
  const char *exe = GetProgramExecutableName();
  char *path = exe ? realpath(exe, NULL) : NULL;
  char *base = path ? strrchr(path, '/') : NULL;
  char *host = NULL;
  if (base) {
    *base = 0;
    if (asprintf(&host, "%s/app-host.com", path) < 0) host = NULL;
  }
  free(path);
  const char *error = pack ? qjb_build(argv[2], output, &opts, NULL, NULL) :
                      host ? qjb_build(argv[2], output, &opts, host, &app_template) :
                             "Cannot locate application host";
  free(host);
  if (error) { report_error("qaplet: "); report_error(error); report_error("\n"); }
  return finish(error ? 1 : 0);
}
#endif

/* Inspect the loader-validated header of our own mapped image only. */
static int gui_application(void) {
#if defined(QAPLET_APP_MODES) && defined(QAPLET_PORTABLE_APP) && defined(__x86_64__)
  if (IsWindows()) {
    const unsigned char *image = (const unsigned char *)GetModuleHandleW(NULL);
    if (image && !memcmp(image, "MZ", 2)) {
      uint32_t pe;
      memcpy(&pe, image + 60, sizeof(pe));
      return pe >= 64 && pe <= (1u << 20) - 152 &&
             !memcmp(image + pe, "PE\0\0", 4) && image[pe + 92] == 2 && !image[pe + 93];
    }
  }
#endif
  return 0;
}

static int run_cli(int argc, char **argv, int embedded) {
#ifdef QAPLET_BUILDER
  if (!embedded && argc > 1 && (!strcmp(argv[1], "compile") || !strcmp(argv[1], "pack"))) return build_application(argc, argv);
#endif
#ifdef QAPLET_PORTABLE
  if (!embedded && argc > 1 && (!strcmp(argv[1], "inspect") || !strcmp(argv[1], "verify")))
    return describe_package(argc, argv);
#endif
  /* Static supply is usable without a Runtime or an inherited stdin route. */
  if(argc>1 && !strcmp(argv[1],"capabilities")){
    if(!install_interrupts()){report_error("qaplet: interrupt setup failed\n");return finish(1);}
    if(argc!=3 || strcmp(argv[2],"--json"))return invalid_arguments();
    static char bytes[QAPLET_CAPABILITIES_JSON_SIZE+1];qaplet_result out=QAPLET_RESULT_INIT;
    out.buffer=bytes;out.capacity=sizeof(bytes)-1;
    qaplet_code code=qaplet_get_capabilities(&out,NULL);
    if(!code){bytes[out.length]='\n';code=write_output(1,bytes,out.length+1);}
    return finish(code ? 1 : 0);
  }
  /* Remember actual inherited routes before private relay descriptors can use
   * a vacant standard number. Node ATTACH must not borrow those private fds. */
  int inherited_stdio_valid=1;
  for(int stream=0;stream<3;++stream){
    if(IsWindows()){int64_t handle=GetStdHandle(-10-stream);if(!handle || handle==-1)inherited_stdio_valid=0;}
    else {struct stat status;if(fstat(stream,&status))inherited_stdio_valid=0;}
  }
  if(!install_interrupts()){report_error("qaplet: interrupt setup failed\n");return finish(1);}
  qaplet_config config = QAPLET_CONFIG_INIT;
  int position=1, seen_timeout=0, seen_dispatches=0;
  while (position<argc && (!strcmp(argv[position],"--timeout-ms") || !strcmp(argv[position],"--max-dispatches"))) {
    int timeout=!strcmp(argv[position],"--timeout-ms");
    uint64_t value;
    if (position+1>=argc || !parse_budget(argv[position+1],&value) ||
        (timeout && (seen_timeout++ || value>UINT64_MAX/1000000)) || (!timeout && seen_dispatches++))
      return invalid_arguments();
    if (timeout) config.limits.execution_timeout_ms=value;
    else config.limits.execution_dispatches=value;
    position+=2;
  }
  int is_run=position<argc && !strcmp(argv[position],"run");
  int node_mode=is_run && position+1<argc && !strcmp(argv[position+1],"--compat=node");
  if(node_mode)__atomic_store_n(&node_interrupts,1,__ATOMIC_SEQ_CST);
  if (argc-position==1 && !strcmp(argv[position],"--help")) {
    const char *text="Usage: qaplet [--timeout-ms N] [--max-dispatches N] run [--compat=node] <file> [-- args...]\n"
          "       qaplet [--timeout-ms N] [--max-dispatches N] eval --source <text>\n"
#ifdef QAPLET_PORTABLE
#ifdef QAPLET_BUILDER
          "       qaplet pack <directory> [--entry file] -o <file.qjb>\n"
          "       qaplet compile <directory|file.qjb> [--entry file] -o <app.com>\n"
#ifdef QAPLET_APP_MODES
          "       Compile option: --mode cli|gui|service (foreground, no registration)\n"
#endif
          "       For directories: [--npm name --npm-cache dir] [--tgz locked-archive]\n"
#ifdef QAPLET_RESOURCE_COMMANDS
          "       qaplet pack <directory> --store <file> -o <file.qjb> (also writes assets.qap)\n"
          "       qaplet compile <directory> --store <file> [--external <file>] -o <app.com>\n"
          "       qaplet pack <file> --assets -o assets.qap\n"
          "       qaplet inspect|verify <file.qjb|app.com|assets.qap> --assets\n"
#endif
#endif
          "       qaplet inspect <file.qjb> [--json]\n"
          "       qaplet verify <file.qjb> [--portable]\n"
          "       qaplet run <file.qjb> [-- args...]\n"
#endif
          "       qaplet capabilities --json\n"
          "       qaplet --help | --version\n"
          "run uses ESM; argv contains only args after --. eval uses Script.\n"
          "eval prints scalar values, raw UTF-8 strings, or 0x-prefixed hex bytes, then a newline.\n"
          "Zero budgets use finite SDK defaults. Exit: 0 success, 1 execution, 2 arguments.\n";
    return finish(write_output(1,text,strlen(text)) ? 1 : 0);
  }
  if (argc-position==1 && !strcmp(argv[position],"--version")) {
    static char text[sizeof(QAPLET_RUNTIME_VERSION) + 64];
    snprintf(text,sizeof(text),"qaplet %s (Embed SDK ABI %u)\n",QAPLET_RUNTIME_VERSION,QAPLET_ABI_VERSION);
    return finish(write_output(1,text,strlen(text)) ? 1 : 0);
  }
  if(is_run && position+1<argc && !strncmp(argv[position+1],"--compat=",9)){
    if(!node_mode)return invalid_arguments();
    ++position;
  }
  const char *input=NULL;
  qaplet_string *arguments=NULL;
  if (is_run) {
    if (argc-position<2 || (argc-position>2 && strcmp(argv[position+2],"--"))) return invalid_arguments();
    input=argv[position+1];
    if (!*input) return invalid_arguments();
    if (argc-position>3) {
      config.argc=(size_t)(argc-position-3);
      arguments=calloc(config.argc,sizeof(*arguments));
      if (!arguments) { report_error("qaplet: code=11 MEMORY_LIMIT\n"); return finish(1); }
      for (size_t i=0;i<config.argc;++i) arguments[i]=(qaplet_string){argv[position+3+i],strlen(argv[position+3+i])};
      config.argv=arguments;
    }
  } else {
    if (argc-position!=3 || strcmp(argv[position],"eval") || strcmp(argv[position+1],"--source")) return invalid_arguments();
    input=argv[position+2];
  }
#ifdef QAPLET_PORTABLE
  qjb_app *app=NULL;
  if(is_run && strlen(input)>=4 && !strcmp(input+strlen(input)-4,".qjb")){
    const char *reason;
    qaplet_code status=qjb_app_open(input,embedded,&app,&reason);
    if(status){
      char text[160];snprintf(text,sizeof(text),"qaplet: code=%u %s\n",(unsigned)status,reason);
      report_error(text);free(arguments);return finish(1);
    }
    node_mode=1;
    __atomic_store_n(&node_interrupts,1,__ATOMIC_SEQ_CST);
  }
#endif
  qaplet_runtime *runtime = NULL;
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_result result = QAPLET_RESULT_INIT;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  qaplet_m2_config m2 = QAPLET_M2_CONFIG_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  cli_stdio host={0};
  char message[1024]={0}; diagnostic.message=message; diagnostic.capacity=sizeof(message);
  qaplet_code code=QAPLET_OK;
  if(node_mode){
    int gui=embedded && gui_application();
    if(!gui && !inherited_stdio_valid)code=QAPLET_IO_ERROR;
    qaplet_m3_config node=QAPLET_M3_CONFIG_INIT;
    node.base=config;
    /* The Windows console owns a joiner. Keep room for a pending stdin
     * read, one console write, child wait and both child output readers.
     * A paused readline stream may still own its read until native join. */
    if(IsWindows())for(int stream=0;stream<3;++stream){
      int64_t handle=GetStdHandle(-10-stream);
      uint32_t mode;
      if(GetFileType(handle)==2 && GetConsoleMode(handle,&mode)){
        node.native.limits.helper_threads=6;
        break;
      }
    }
    node.stdio[0]=node.stdio[1]=node.stdio[2]=gui ? QAPLET_NODE_STDIO_IGNORE : QAPLET_NODE_STDIO_ATTACH;
    size_t count=0;qaplet_string *env=NULL;
    if(!code)code=node_environment(&env,&count);
    node.env=env;node.env_count=count;
    const char *image=GetProgramExecutableName();char *native_image=image ? realpath(image,NULL) : NULL;int image_error=errno;
    char *executable=native_image ? node_launch_path(native_image) : NULL,*entry=NULL;
    qaplet_code path_code=QAPLET_OK;
    if(!code){if(!executable)path_code=image_error==ENOMEM?QAPLET_MEMORY_LIMIT:QAPLET_MODULE_RESOLVE;else entry=node_entry_path(embedded?image:input,&path_code);code=path_code;}
    char *raw_arguments=NULL;qaplet_string *application=NULL;
    if(path_code && !*message)strcpy(message,code==QAPLET_MEMORY_LIMIT?"MEMORY_LIMIT (Node path preparation)":"Node path preparation failed");
    if(!code && config.argc>254)code=QAPLET_RESOURCE_LIMIT;
    if(!code){application=calloc(config.argc+2,sizeof(*application));if(!application)code=QAPLET_MEMORY_LIMIT;}
    if(!code){application[0]=(qaplet_string){executable,strlen(executable)};application[1]=(qaplet_string){entry,strlen(entry)};code=embedded ? node_application_arguments(argc-3,argv+3,1,application+2,&raw_arguments)
                    : node_application_arguments(argc,argv,position+3,application+2,&raw_arguments);}
    if(!code){node.base.argv=application;node.base.argc=config.argc+2;node.host_executable=node.launcher=(qaplet_string){executable,strlen(executable)};}
    unsigned leased_stdio=0;
    if(!code && !gui)code=prepare_node_stdio(&host,&leased_stdio);
    if(!code)code=qaplet_create_m3_cli(&node,leased_stdio,&runtime,&diagnostic);
    if(code && !*message)strcpy(message,code==QAPLET_MEMORY_LIMIT ? "MEMORY_LIMIT" : "IO_ERROR (Node standard stream preparation)");
    free(raw_arguments);free(application);free(native_image);free(executable);free(entry);free(env);
    if(!code && !gui)for(uint32_t i=0;i<3;++i){qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;host.pipes[i]=(qaplet_io_endpoint)QAPLET_IO_ENDPOINT_INIT;code=qaplet_stdio_get(runtime,i,&host.pipes[i],&info,&diagnostic);if(code)break;}
  }else{
    code=qaplet_create_m2(&config,&m2,&runtime,&diagnostic);
  }
  /* A failed factory can return a Runtime that has not retired native stdio. */
  runtime_may_own_stdio=runtime!=NULL;
  free(arguments);
  if(!code){
    __atomic_store_n(&relay_runtime,runtime,__ATOMIC_SEQ_CST);
    if(node_mode)route_node_signals(runtime);
    if(__atomic_load_n(&interrupted,__ATOMIC_SEQ_CST)){qaplet_request_stop(runtime,NULL);code=QAPLET_EXECUTION_STOPPED;strcpy(message,"EXECUTION_STOPPED");}
  }
  if(!code && !node_mode)code=connect_stdio(runtime,&host,&diagnostic);
#ifdef QAPLET_PORTABLE
  if(!code && app)input=qjb_app_bind(app,runtime);
#endif
  if (!code) code=is_run ? qaplet_run_entry(runtime,input,strlen(input),&progress,&diagnostic) :
                          qaplet_eval(runtime,input,strlen(input),&progress,&diagnostic);
  int unsettled=0;int32_t application_exit_code=0;int application_finished=0;
  while (!code && !node_mode && progress.phase==QAPLET_PHASE_PENDING) {
    code=qaplet_drive_entry(runtime,&drive,&diagnostic);
    progress.phase=drive.phase;
    if (!code && drive.reason==QAPLET_DRIVE_UNSETTLED_ENTRY) { unsettled=1; break; }
  }
  if (!code && !unsettled && !is_run) code=qaplet_get_result(runtime,&result,&diagnostic);
  if (code==QAPLET_BUFFER_TOO_SMALL) {
    result.buffer=malloc(result.length); result.capacity=result.length;
    if (!result.buffer) { code=QAPLET_MEMORY_LIMIT; strcpy(message,"MEMORY_LIMIT"); }
    else code=qaplet_get_result(runtime,&result,&diagnostic);
  }
  /* Retain the copied entry result before later independent deliveries can
   * replace the SDK's most recent result. */
  if(!code && node_mode){qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
    code=qaplet_get_m3_snapshot(runtime,&app,&diagnostic);
    if(!code)application_finished=app.application==QAPLET_APP_FINISHED;
  }
  if (!code && !unsettled && !application_finished) {
    code=qaplet_run(runtime,&drive,&diagnostic);
    if (drive.reason==QAPLET_DRIVE_UNSETTLED_ENTRY) unsettled=1;
  }
  qaplet_code execution_code=code,cleanup=QAPLET_OK,restoration=QAPLET_OK;
  int application_result=0;
  if(node_mode && runtime){
    qaplet_m3_snapshot app=QAPLET_M3_SNAPSHOT_INIT;
    if(!qaplet_get_m3_snapshot(runtime,&app,NULL) && app.application==QAPLET_APP_FINISHED &&
       app.lifecycle==QAPLET_OPEN && !app.termination_reason){
      application_exit_code=app.exit_code;
      application_result=1;
      if(app.application_reason==QAPLET_APP_REASON_SIGINT)application_signal=QAPLET_SIGNAL_SIGINT;
      if(app.application_reason==QAPLET_APP_REASON_SIGTERM)application_signal=QAPLET_SIGNAL_SIGTERM;
    }
  }
  int failed=execution_code && !application_result;
  stop_relay();
  if (runtime) {
    cleanup=qaplet_close(runtime,NULL);
    if (!cleanup){uint64_t before=begin_native_wait();cleanup=qaplet_quiesce(runtime,remaining_ms(),&drive,NULL);end_native_wait(before,before);}
    if (!cleanup && drive.reason!=QAPLET_DRIVE_QUIESCENT) cleanup=QAPLET_BUSY;
    restoration=restore_stdio(runtime,&host,!cleanup);
    if(!retire_relay() && !cleanup)cleanup=QAPLET_BUSY;
    if(cleanup_clock_failed && !cleanup)cleanup=QAPLET_CONTROL_FAILURE;
    if (!cleanup) cleanup=qaplet_destroy(runtime,NULL);
  }else restoration=restore_stdio(NULL,&host,1);
#ifdef QAPLET_PORTABLE
  if(!cleanup)qjb_app_close(app);
#endif
  /* SDK byte writes have retired before the Host's final result/diagnostics
   * use these same routes. Blocking flags and complete terminal modes have
   * been restored; a large eval result must not silently truncate on EAGAIN. */
  if (!code && !unsettled && !cleanup && !restoration && !is_run){
    code=output_result(&result);
    if(code){failed=1;char text[128];snprintf(text,sizeof(text),"qaplet: code=%u %s (entry result output)\n",code,code==QAPLET_EXECUTION_STOPPED ? "EXECUTION_STOPPED" : code==QAPLET_MEMORY_LIMIT ? "MEMORY_LIMIT" : code==QAPLET_INVALID_UTF8 ? "INVALID_UTF8" : code==QAPLET_UNSUPPORTED ? "UNSUPPORTED" : "IO_ERROR");report_error(text);}
  }
  free(result.buffer);
  if (execution_code){char text[1200];snprintf(text,sizeof(text),"qaplet: code=%u %s\n",(unsigned)execution_code,message);report_error(text);if(execution_code==QAPLET_EXECUTION_STOPPED)interrupt_reported=1;}
  if (unsettled) report_error("qaplet: UNSETTLED_ENTRY\n");
  if(cleanup){char text[128];snprintf(text,sizeof(text),"qaplet: native cleanup incomplete code=%u\n",(unsigned)cleanup);report_error(text);}
  if(restoration){char text[128];snprintf(text,sizeof(text),"qaplet: standard stream restoration incomplete code=%u\n",(unsigned)restoration);report_error(text);}
  if(__atomic_load_n(&interrupted,__ATOMIC_SEQ_CST)){
    failed=1;
    if(execution_code!=QAPLET_EXECUTION_STOPPED){report_error("qaplet: EXECUTION_STOPPED (OS interrupt)\n");interrupt_reported=1;}
  }
  if(__atomic_load_n(&interrupt_error,__ATOMIC_SEQ_CST)){report_error("qaplet: interrupt control failure; native storage retained until process exit\n");failed=1;}
  return finish(failed || cleanup || restoration || (unsettled && !node_mode) ? 1 : application_exit_code);
}


int main(int argc, char **argv) {
#ifdef QAPLET_PORTABLE_APP
#ifndef QAPLET_PORTABLE
#error Application host requires QAPLET_PORTABLE
#endif
  /* Private application host. No user argument can select another entry,
   * CLI verb or runtime option. The M3 launch contract allows 254 args. */
  if(argc<1 || argc>255)return invalid_arguments();
  char *args[259]={argv[0],"run","/zip/qaplet/app.qjb","--"};
  for(int i=1;i<argc;++i)args[3+i]=argv[i];
  return run_cli(argc+3,args,1);
#else
#ifdef QAPLET_RESOURCE_COMMANDS
  /* An explicit builder flag routes to a private, embedded QJB. Pass the
   * original command line as data, just as the standalone application does. */
  if(argc>3 && (!strcmp(argv[3],"--store") || !strcmp(argv[3],"--assets")) &&
     (!strcmp(argv[1],"pack") || !strcmp(argv[1],"compile") ||
      !strcmp(argv[1],"inspect") || !strcmp(argv[1],"verify"))){
    if(argc>255)return invalid_arguments();
#ifndef QAPLET_APP_MODES
    /* Reject disabled modes before the STORE worker reads any inputs.
     * Only option positions count. A resource may be named "--mode". */
    if (!strcmp(argv[3], "--store") && (!strcmp(argv[1], "compile") || !strcmp(argv[1], "pack"))) {
      for (int i = 5; i < argc; i += 2)
        if (!strcmp(argv[i], "--mode")) return invalid_arguments();
    }
#endif
    char *args[259]={argv[0],"run","/zip/tools/resource-cli.qjb","--"};
    for(int i=1;i<argc;++i)args[3+i]=argv[i];
    return run_cli(argc+3,args,1);
  }
#endif
  return run_cli(argc,argv,0);
#endif
}
