/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "io_internal.h"
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>
#include <termios.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include "libc/dce.h"
#include "pipe_write.h"
#include "libc/nt/console.h"
#include "libc/nt/enum/vk.h"
#include "libc/nt/events.h"
#include "libc/nt/ipc.h"
#include "libc/nt/runtime.h"
#include "libc/nt/process.h"
#include "libc/nt/synchronization.h"
#include "libc/nt/thread.h"
/* Scalar wrappers avoid the pinned files.h duplicate SID declaration. */
extern int64_t CreateFile(const char16_t *,uint32_t,uint32_t,void *,uint32_t,uint32_t,int64_t);
extern bool32 ReadFile(int64_t,void *,uint32_t,uint32_t *,struct NtOverlapped *);
extern bool32 WriteFile(int64_t,const void *,uint32_t,uint32_t *,struct NtOverlapped *);
extern bool32 GetOverlappedResult(int64_t,struct NtOverlapped *,uint32_t *,bool32);
extern bool32 DuplicateHandle(int64_t,int64_t,int64_t,int64_t *,uint32_t,bool32,uint32_t);

typedef struct io_operation io_operation;
typedef struct io_endpoint {
  uint64_t generation, handoffs, prepared_writes;
  uint32_t write_chunk;
  int active, writing, finishing, ended, detached, fd, referenced, standard, regular, sync_pipe,child;
  int64_t handle;
  io_operation *pending;
  qaplet_stdio_info standard_info;
  int terminal,lease_active,restored,original_flags,terminal_helpers,resize_watch,resize_pending,node_raw;
  int node_input_restore_pending;
  int node_resize_watch,node_resize_pending;
  struct termios original_mode;
  uint32_t console_mode;
  uint64_t terminal_device,terminal_inode,terminal_special,terminal_session;
  qaplet_tty_status tty_status;
  qaplet_tty_status node_size;
  struct io_endpoint *lease_next;
  struct io_endpoint *lease_owner,*group_previous,*group_last;
  unsigned char input_utf8[4];
  unsigned input_length,input_offset,input_repeats,high_surrogate,high_repeats;
} io_endpoint;
/* Intrusive records belong to each Runtime's budgeted endpoint table. The
 * process registry allocates nothing and excludes aliases across SDK Runtimes.
 * Lock order is Runtime acceptance mutex, then this registry mutex. */
static pthread_mutex_t terminal_mutex=PTHREAD_MUTEX_INITIALIZER;
static io_endpoint *terminal_leases;
static int terminal_conflict(uint64_t device,uint64_t inode,uint64_t special,uint64_t session) {
  int conflict=0;pthread_mutex_lock(&terminal_mutex);
  for(io_endpoint *p=terminal_leases;p;p=p->lease_next)if(IsWindows() || (p->terminal_device==device && p->terminal_inode==inode && p->terminal_special==special) || (session && session==p->terminal_session)){conflict=1;break;}
  pthread_mutex_unlock(&terminal_mutex);return conflict;
}
static int terminal_claim(io_endpoint *e) {
  int conflict=0;pthread_mutex_lock(&terminal_mutex);
  for(io_endpoint *p=terminal_leases;p;p=p->lease_next)
    if(IsWindows() || (e->terminal_device==p->terminal_device && e->terminal_inode==p->terminal_inode && e->terminal_special==p->terminal_special) || (e->terminal_session && e->terminal_session==p->terminal_session)){conflict=1;break;}
  if(!conflict){e->lease_next=terminal_leases;terminal_leases=e;}
  pthread_mutex_unlock(&terminal_mutex);return !conflict;
}
static void terminal_retire(io_endpoint *e) {
  pthread_mutex_lock(&terminal_mutex);io_endpoint **p=&terminal_leases;
  while(*p && *p!=e)p=&(*p)->lease_next;
  if(*p)*p=e->lease_next;e->lease_next=NULL;pthread_mutex_unlock(&terminal_mutex);
}
struct io_operation {
  qaplet_runtime *runtime;
  io_endpoint *endpoint;
  io_endpoint *native_endpoint;
  /* Immutable stream/route identity survives logical detach, endpoint slot
   * reuse and JS handoff. A retained helper need not have a pending request. */
  int standard, node_child_read;
  const char *standard_backend;
  uint64_t generation;
  unsigned char *data;
  size_t size, length, issued_size;
  size_t input_consumed;
  unsigned scalar,scalar_bytes,continuations;
  uint64_t native_utf16_units;
  uint32_t partial_scalar,console_write;
  int active, writing, released, handoff, physical, helper, exited, join_attempted;
  int prepared, enabled;
  int sync_cancel_sent,sync_counted;
  int64_t sync_thread;
  pthread_t thread;
  struct NtOverlapped overlapped;
  qaplet_io_state state;
  qaplet_code code;
  uint32_t error_domain, eof;
  int error;
};
struct qaplet_io_pool {
  io_endpoint *endpoints;
  io_operation *operations;
  struct pollfd *pollfds;
  size_t endpoint_bytes, operation_bytes, poll_bytes;
  uint64_t cursor, serial;
  uint64_t node_resize_due;
  unsigned node_resize_watches;
  int closing;
  pthread_t terminal_joiner;
  int terminal_joiner_active,terminal_joiner_exited,terminal_joiner_joining;
  qaplet_io_snapshot snapshot;
};
static void peak(uint64_t value,uint64_t *p) { if (value>*p) *p=value; }
static void increment(uint64_t *p) { if (*p!=UINT64_MAX) ++*p; }
/* Do not change the embedding Host's process-wide signal disposition. Consume
 * only a SIGPIPE generated by this thread's failed write, preserving one that
 * was already pending and restoring the exact caller mask. */
static int fits(qaplet_runtime *r,size_t n) { return n<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes; }
static void free_locked(qaplet_runtime *r,void *p,size_t n) { if(p){free(p);r->snapshot.native_current_bytes-=n;} }
static void cleanup_locked(qaplet_runtime *r,int error,uint32_t domain) {
  if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error ? error : EIO;r->process_cleanup_error_domain=domain;}
}
static void handle_closed_locked(qaplet_runtime *r,int64_t *h) {
  if(!*h)return;int64_t old=*h;*h=0;--r->native_handles;
  if(!CloseHandle(old)){++r->native_uncertain_handles;cleanup_locked(r,GetLastError(),QAPLET_ERROR_DOMAIN_WIN32);}
}
static void fd_closed_locked(qaplet_runtime *r,int *fd) {
  if(*fd<0)return;int old=*fd;*fd=-1;--r->native_handles;
  if(close(old)){++r->native_uncertain_handles;cleanup_locked(r,errno,QAPLET_ERROR_DOMAIN_ERRNO);}
}
static int same_mode(const struct termios *a,const struct termios *b) {
  return a->c_iflag==b->c_iflag && a->c_oflag==b->c_oflag && a->c_cflag==b->c_cflag && a->c_lflag==b->c_lflag &&
    !memcmp(a->c_cc,b->c_cc,sizeof(a->c_cc)) && cfgetispeed(a)==cfgetispeed(b) && cfgetospeed(a)==cfgetospeed(b);
}
static int input_mode(io_endpoint *e,int raw) {
  if(IsWindows()){
    uint32_t requested=raw ? (e->console_mode&~7u)|8u : e->console_mode,checked=0;
    if(!SetConsoleMode(e->handle,requested) || !GetConsoleMode(e->handle,&checked))return GetLastError();
    return checked==requested ? 0 : 13;
  }
  struct termios requested=e->lease_owner->original_mode,checked;
  if(raw)cfmakeraw(&requested);
  if(tcsetattr(e->fd,TCSANOW,&requested) || tcgetattr(e->fd,&checked))return errno;
  if(IsXnu() && !(requested.c_lflag&PENDIN) && (checked.c_lflag&PENDIN)){
    int available=0;
    if(ioctl(e->fd,FIONREAD,&available) || tcgetattr(e->fd,&checked))return errno;
  }
  return same_mode(&requested,&checked) ? 0 : EIO;
}
static int restore_terminal_locked(qaplet_runtime *r,io_endpoint *e) {
  e=e->lease_owner ? e->lease_owner : e;
  if(!e->lease_active)return 1;
  int error=0;
  if(IsWindows()){
    for(io_endpoint *p=e->group_last;p && !error;p=p->group_previous){uint32_t mode=0;
      if(!SetConsoleMode(p->handle,p->console_mode) || !GetConsoleMode(p->handle,&mode))error=GetLastError();
      else if(mode!=p->console_mode)error=13;
    }
  }else{
    struct termios checked;
    if(tcsetattr(e->fd,TCSANOW,&e->original_mode) || tcgetattr(e->fd,&checked))error=errno;
    else {
      if(IsXnu() && !(e->original_mode.c_lflag&PENDIN) && (checked.c_lflag&PENDIN)){
        int available=0;if(ioctl(e->fd,FIONREAD,&available) || tcgetattr(e->fd,&checked))error=errno;
      }
      if(!error && !same_mode(&checked,&e->original_mode))error=EIO;
    }
    for(io_endpoint *p=e->group_last;p && !error;p=p->group_previous){
      if(fcntl(p->fd,F_SETFL,p->original_flags))error=errno;
      else {int flags=fcntl(p->fd,F_GETFL);if(flags<0)error=errno;else if(flags!=p->original_flags)error=EIO;}
    }
  }
  for(io_endpoint *p=e->group_last;p;p=p->group_previous){p->tty_status.error=error;p->tty_status.error_domain=error ? (IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO) : 0;}
  if(error){cleanup_locked(r,error,e->tty_status.error_domain);return 0;}
  terminal_retire(e);for(io_endpoint *p=e->group_last;p;p=p->group_previous){p->lease_active=0;p->node_raw=0;p->node_input_restore_pending=0;p->restored=1;p->tty_status.active=0;p->tty_status.restored=1;}return 1;
}
static io_endpoint *terminal_output(io_endpoint *e) {
  if(e->writing && e->handle)return e;
  io_endpoint *root=e->lease_owner ? e->lease_owner : e;
  for(io_endpoint *p=root->group_last;p;p=p->group_previous)if(p->writing && p->handle)return p;
  return NULL;
}
static int terminal_size_locked(io_endpoint *e,qaplet_tty_status *status) {
  int error=0;uint32_t columns=0,rows=0;
  if(IsWindows()){
    struct NtConsoleScreenBufferInfo info;
    io_endpoint *output=terminal_output(e);
    if(!output){error=6;}
    else if(!GetConsoleScreenBufferInfo(output->handle,&info))error=GetLastError();
    else {columns=info.srWindow.Right-info.srWindow.Left+1;rows=info.srWindow.Bottom-info.srWindow.Top+1;}
  }else{
    struct winsize info={0};if(ioctl(e->fd,TIOCGWINSZ,&info))error=errno;else {columns=info.ws_col;rows=info.ws_row;}
  }
  status->error=error;status->error_domain=error ? (IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO) : 0;
  if(!error){status->columns=columns;status->rows=rows;}
  return !error;
}
static io_endpoint *endpoint_locked(qaplet_runtime *r,const qaplet_io_endpoint *t) {
  if(!r->io_pool || !t->generation || t->runtime_id!=r->runtime_id || t->slot>=r->m2_limits.native_handles)return NULL;
  io_endpoint *e=&r->io_pool->endpoints[t->slot];
  return e->active && e->generation==t->generation && !e->detached ? e : NULL;
}
static io_operation *operation_locked(qaplet_runtime *r,const qaplet_io_operation *t) {
  if(!r->io_pool || !r->io_pool->operations || r->snapshot.lifecycle==QAPLET_CLOSED || !t->generation || t->runtime_id!=r->runtime_id || t->slot>=r->m2_limits.operations)return NULL;
  io_operation *o=&r->io_pool->operations[t->slot];
  return o->active && !o->released && o->generation==t->generation ? o : NULL;
}
static qaplet_code storage(qaplet_runtime *r,int operations) {
  if(!r->io_pool){
    if(r->m2_limits.native_handles>SIZE_MAX/sizeof(io_endpoint) || r->m2_limits.native_handles>=SIZE_MAX/sizeof(struct pollfd))return QAPLET_RESOURCE_LIMIT;
    size_t eb=r->m2_limits.native_handles*sizeof(io_endpoint),pb=(r->m2_limits.native_handles+1)*sizeof(struct pollfd);
    if(eb>SIZE_MAX-pb-sizeof(qaplet_io_pool))return QAPLET_RESOURCE_LIMIT;
    pthread_mutex_lock(&r->mutex);int full=!fits(r,eb+pb+sizeof(qaplet_io_pool));pthread_mutex_unlock(&r->mutex);
    if(full)return QAPLET_RESOURCE_LIMIT;
    qaplet_io_pool *p=qaplet_native_alloc(r,sizeof(*p));if(!p)return QAPLET_MEMORY_LIMIT;
    io_endpoint *e=qaplet_native_alloc(r,eb);struct pollfd *fds=e ? qaplet_native_alloc(r,pb) : NULL;
    if(!e || !fds){qaplet_native_free(r,e,eb);qaplet_native_free(r,p,sizeof(*p));return QAPLET_MEMORY_LIMIT;}
    *p=(qaplet_io_pool){.endpoints=e,.pollfds=fds,.endpoint_bytes=eb,.poll_bytes=pb,.snapshot=QAPLET_IO_SNAPSHOT_INIT};
    pthread_mutex_lock(&r->mutex);r->io_pool=p;++r->native_retained;pthread_mutex_unlock(&r->mutex);
  }
  qaplet_io_pool *p=r->io_pool;
  if(operations && !p->operations){
    if(r->m2_limits.operations>SIZE_MAX/sizeof(io_operation))return QAPLET_RESOURCE_LIMIT;
    size_t n=r->m2_limits.operations*sizeof(io_operation);
    pthread_mutex_lock(&r->mutex);int full=!fits(r,n);pthread_mutex_unlock(&r->mutex);if(full)return QAPLET_RESOURCE_LIMIT;
    io_operation *o=qaplet_native_alloc(r,n);if(!o)return QAPLET_MEMORY_LIMIT;
    pthread_mutex_lock(&r->mutex);p->operations=o;p->operation_bytes=n;pthread_mutex_unlock(&r->mutex);
  }
  return QAPLET_OK;
}
static void stop_node_resize_locked(qaplet_runtime *r,io_endpoint *e) {
  if(e->node_resize_watch)--r->io_pool->node_resize_watches;
  e->node_resize_watch=e->node_resize_pending=0;
}
/* Closed/EOF ends the endpoint, but a pending OVERLAPPED still owns its native
 * handle. Never close/reuse that number before GetOverlappedResult and join. */
static void close_endpoint_locked(qaplet_runtime *r,io_endpoint *e) {
  e->ended=1;
  e->resize_watch=0;e->resize_pending=0;
  stop_node_resize_locked(r,e);
  if(e->pending && e->pending->physical)return;
  if(e->terminal){
    if(!pthread_equal(r->owner,pthread_self()))return;
    io_endpoint *root=e->lease_owner ? e->lease_owner : e;
    if(root->lease_active){
      for(io_endpoint *p=root->group_last;p;p=p->group_previous)
        if(!p->ended || p->terminal_helpers || (p->pending && p->pending->physical)){
          /* Node may close stdin while stdout continues. Its worker must join
           * and its raw mode must end before JS sees close. The group still
           * retains all borrowed duplicates and shared flag ownership. */
          if(e->node_input_restore_pending && !e->terminal_helpers){
            int error=input_mode(e,0);
            if(!error)e->node_raw=e->node_input_restore_pending=0;
            else{
              cleanup_locked(r,error,IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO);
              /* A live application's close barrier cannot complete after a
               * failed restore. Enter native cleanup with the lease retained. */
              if(r->node.application==QAPLET_APP_RUNNING && r->snapshot.lifecycle==QAPLET_OPEN)
                qaplet_control_failure_locked(r,error);
            }
          }
          return;
        }
      if(!restore_terminal_locked(r,root))return;
      io_endpoint *p=root->group_last;
      while(p){io_endpoint *previous=p->group_previous;if(IsWindows())handle_closed_locked(r,&p->handle);else fd_closed_locked(r,&p->fd);p->lease_owner=p->group_previous=p->group_last=NULL;p=previous;}
      return;
    }
  }
  if(IsWindows())handle_closed_locked(r,&e->handle);else fd_closed_locked(r,&e->fd);
}
static void cancel_native_locked(qaplet_runtime *r,io_operation *o) {
  if(o->endpoint->sync_pipe && o->physical){
    if(o->sync_thread && !o->sync_cancel_sent){
      if(CancelSynchronousIo(o->sync_thread))o->sync_cancel_sent=1;
      else {int error=GetLastError();if(error!=1168){o->sync_cancel_sent=1;cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_WIN32);}}
    }
    return;
  }
  if(IsWindows() && o->endpoint->terminal && o->overlapped.hEvent){
    if(!SetEvent(o->overlapped.hEvent))cleanup_locked(r,GetLastError(),QAPLET_ERROR_DOMAIN_WIN32);return;
  }
  if(IsWindows() && !o->endpoint->regular && o->physical && !CancelIoEx(o->endpoint->handle,&o->overlapped)){
    int error=GetLastError();
    if(error!=1168)cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_WIN32);
  }
}
static void cancel_locked(qaplet_runtime *r,io_operation *o) {
  if(o->state!=QAPLET_IO_PENDING)return;
  o->state=QAPLET_IO_CANCELLED;o->code=QAPLET_CANCELLED;
  if(o->prepared)--o->endpoint->prepared_writes;
  increment(&r->io_pool->snapshot.cancelled);++r->io_pool->snapshot.retained_results;
  cancel_native_locked(r,o);
  if(!o->physical && o->endpoint->pending==o)o->endpoint->pending=NULL;
  pthread_cond_broadcast(&r->native_condition);
}
static void close_terminal_group_locked(qaplet_runtime *r,io_endpoint *e) {
  io_endpoint *root=e->lease_owner ? e->lease_owner : e;
  if(!root->lease_active){close_endpoint_locked(r,e);return;}
  for(io_endpoint *p=root->group_last;p;p=p->group_previous){p->ended=1;p->resize_watch=p->resize_pending=0;stop_node_resize_locked(r,p);if(p->pending)cancel_locked(r,p->pending);}
  close_endpoint_locked(r,e);
}
static void complete_locked(qaplet_runtime *r,io_operation *o,size_t n,int error,uint32_t domain,int eof) {
  qaplet_io_pool *p=r->io_pool;io_endpoint *e=o->endpoint;
  o->physical=0;o->length+=n;
  if(UINT64_MAX-p->snapshot.transferred_bytes<n)p->snapshot.transferred_bytes=UINT64_MAX;else p->snapshot.transferred_bytes+=n;
  if(o->state==QAPLET_IO_PENDING){
    if(error || eof || !o->writing || o->length==o->size){
      o->code=error ? QAPLET_IO_ERROR : QAPLET_OK;o->state=error ? QAPLET_IO_FAILED : QAPLET_IO_SUCCEEDED;
      if(o->prepared)--e->prepared_writes;
      o->error=error;o->error_domain=error ? domain : 0;o->eof=eof;++p->snapshot.retained_results;increment(&p->snapshot.completed);
    }
  } else if(error && error!=995 && !o->error){o->error=error;o->error_domain=domain;}
  if(o->state!=QAPLET_IO_PENDING){
    if(e->pending==o)e->pending=NULL;
    if(eof || (error && error!=995) || (e->finishing && !e->prepared_writes) || e->ended){if(e->terminal && error && error!=995)close_terminal_group_locked(r,e);else close_endpoint_locked(r,e);}
  }
  qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);
}
static void retire_operation_locked(qaplet_runtime *r,io_operation *o) {
  qaplet_io_pool *p=r->io_pool;
  /* A Console join may be published between owner collection and the full
   * Promise checkpoint. Retirement still owns its completion/cancel event. */
  handle_closed_locked(r,&o->overlapped.hEvent);
  free_locked(r,o->data,o->size);qaplet_operation_retire_locked(r,o->size);
  --p->snapshot.operations;p->snapshot.data_bytes-=o->size;
  if(o->state!=QAPLET_IO_PENDING)--p->snapshot.retained_results;
  o->active=0;o->data=NULL;o->endpoint=NULL;
}
static void *wait_operation(void *opaque) {
  io_operation *o=opaque;qaplet_runtime *r=o->runtime;pthread_mutex_lock(&r->mutex);
  int cleanup_wait=0;
  for(;;){
    while(!o->physical && o->state==QAPLET_IO_PENDING)pthread_cond_wait(&r->native_condition,&r->mutex);
    if(!o->physical)break;
    int64_t event=o->overlapped.hEvent,handle=o->endpoint->handle;
    pthread_mutex_unlock(&r->mutex);
    uint32_t waited=WaitForSingleObject(event,0xffffffffu),n=0;
    int wait_error=waited==0 ? 0 : GetLastError();
    pthread_mutex_lock(&r->mutex);
    /* GetOverlappedResult's byte count is retained on both success and error;
     * previously completed chunks were already charged to length. */
    int ok=waited==0 && GetOverlappedResult(handle,&o->overlapped,&n,false);
    int error=ok ? 0 : wait_error ? wait_error : GetLastError();
    if(waited!=0){
      /* A helper's ordinary I/O wait error is an operation result, not proof
       * that its pending kernel request stopped using the reserved buffer. */
      if(o->state==QAPLET_IO_PENDING){o->state=QAPLET_IO_FAILED;o->code=QAPLET_IO_ERROR;o->error=error;o->error_domain=QAPLET_ERROR_DOMAIN_WIN32;if(o->prepared)--o->endpoint->prepared_writes;++r->io_pool->snapshot.retained_results;increment(&r->io_pool->snapshot.completed);}
      close_endpoint_locked(r,o->endpoint);cancel_native_locked(r,o);
      /* Keep a waiter until cancellation really completes, so an external
       * owner receives a completion wake without periodic collection. A
       * second failed control wait retains uncertain ownership and fails
       * the control path instead of spinning or silently losing that wake. */
      if(!cleanup_wait){cleanup_wait=1;continue;}
      cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_WIN32);qaplet_control_failure_locked(r,EIO);break;
    }
    complete_locked(r,o,n,error==109 && !o->writing ? 0 : error,QAPLET_ERROR_DOMAIN_WIN32,error==109 && !o->writing);
    qaplet_notification notification=qaplet_notify_prepare_locked(r);
    pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);pthread_mutex_lock(&r->mutex);
    if(o->state!=QAPLET_IO_PENDING)break;
  }
  o->exited=1;qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);
  qaplet_notification notification=qaplet_notify_prepare_locked(r);
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return NULL;
}
/* Regular file calls run off the owner thread. No pthread cancellation, hidden
 * close, or pretend rollback: a cancelled syscall owns its copied buffer and
 * duplicate until this helper publishes actual bytes and is joined. */
static void *file_operation(void *opaque) {
  io_operation *o=opaque;qaplet_runtime *r=o->runtime;pthread_mutex_lock(&r->mutex);
  if(o->native_endpoint->sync_pipe && !DuplicateHandle(GetCurrentProcess(),GetCurrentThread(),GetCurrentProcess(),&o->sync_thread,0,false,2)){
    --r->native_handles;o->sync_counted=0;
    if(o->state==QAPLET_IO_PENDING || o->physical)complete_locked(r,o,0,GetLastError(),QAPLET_ERROR_DOMAIN_WIN32,0);
  }
  for(;;){
    while(!o->physical && o->state==QAPLET_IO_PENDING)pthread_cond_wait(&r->native_condition,&r->mutex);
    if(!o->physical)break;
    io_endpoint *e=o->endpoint;size_t size=o->issued_size;int fd=e->fd;int64_t handle=e->handle;
    void *data=o->data+(o->writing ? o->length : 0);int writing=o->writing;
    pthread_mutex_unlock(&r->mutex);size_t length=0;int error=0;
    if(IsWindows()){
      uint32_t n=0;int ok=writing ? WriteFile(handle,data,size,&n,NULL) : ReadFile(handle,data,size,&n,NULL);
      length=n;error=ok ? 0 : GetLastError();
    }else{
      ssize_t n;do{n=writing ? qaplet_pipe_write(fd,data,size) : read(fd,data,size);}while(n<0 && errno==EINTR);
      length=n>0 ? n : 0;error=n<0 ? errno : 0;
    }
    pthread_mutex_lock(&r->mutex);
    int eof=!writing && ((!error && !length) || (IsWindows() && (error==38 || (e->sync_pipe && (error==109 || error==232 || error==233)))));
    if(writing && !length && !error)error=IsWindows() ? 29 : EIO;
    complete_locked(r,o,length,eof ? 0 : error,IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO,eof);
    qaplet_notification notification=qaplet_notify_prepare_locked(r);
    pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);pthread_mutex_lock(&r->mutex);
    if(o->state!=QAPLET_IO_PENDING)break;
  }
  handle_closed_locked(r,&o->sync_thread);
  o->sync_counted=0;
  o->exited=1;qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);
  qaplet_notification notification=qaplet_notify_prepare_locked(r);
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return NULL;
}
/* Console scalar conversion is off-owner and bounded by the issued source-byte
 * budget. UTF-8 was validated before acceptance; decoder state crosses native
 * chunks, and length advances only once the full scalar reached WriteConsoleW.
 * Input waits on an owned cancellation event before touching shared input. */
static const char *console_edit_key(unsigned key) {
  switch(key){
    case kNtVkUp:return "\033[A";
    case kNtVkDown:return "\033[B";
    case kNtVkRight:return "\033[C";
    case kNtVkLeft:return "\033[D";
    case kNtVkHome:return "\033[H";
    case kNtVkEnd:return "\033[F";
    case kNtVkInsert:return "\033[2~";
    case kNtVkDelete:return "\033[3~";
    case kNtVkPrior:return "\033[5~";
    case kNtVkNext:return "\033[6~";
    default:return NULL;
  }
}
static size_t console_copy_input(io_endpoint *e,unsigned char *data,size_t room) {
  size_t count=0;
  while(room && e->input_repeats){
    size_t available=e->input_length-e->input_offset;
    size_t n=available<room ? available : room;
    memcpy(data+count,e->input_utf8+e->input_offset,n);
    count+=n;room-=n;e->input_offset+=n;
    if(e->input_offset==e->input_length){
      e->input_offset=0;
      --e->input_repeats;
    }
  }
  return count;
}
static void *console_operation(void *opaque) {
  io_operation *o=opaque;qaplet_runtime *r=o->runtime;pthread_mutex_lock(&r->mutex);
  for(;;){
    while(!o->physical && o->state==QAPLET_IO_PENDING)pthread_cond_wait(&r->native_condition,&r->mutex);
    if(!o->physical)break;
    io_endpoint *e=o->endpoint;size_t size=o->issued_size;int64_t handle=e->handle;
    pthread_mutex_unlock(&r->mutex);size_t length=0;int error=0;uint64_t native_units=0;uint32_t partial_scalar=0;
    if(o->writing){
      for(size_t i=0;i<size && !error;++i){
        unsigned byte=o->data[o->input_consumed++];
        if(!o->continuations){o->scalar_bytes=1;if(byte<128)o->scalar=byte;else{o->scalar=byte&(byte<224 ? 31 : byte<240 ? 15 : 7);o->continuations=byte<224 ? 1 : byte<240 ? 2 : 3;}}
        else {o->scalar=(o->scalar<<6)|(byte&63);--o->continuations;++o->scalar_bytes;}
        if(!o->continuations){
          char16_t wide[2];uint32_t count=1,written=0;unsigned scalar=o->scalar;
          if(scalar>65535){scalar-=65536;wide[0]=0xd800+(scalar>>10);wide[1]=0xdc00+(scalar&1023);count=2;}else wide[0]=scalar;
          if(!WriteConsole(handle,wide,count,&written,NULL))error=GetLastError();
          else if(written!=count){
            /* A successful partial call may finish the same scalar. A real
             * error or zero advance ends this operation with its side effect. */
            uint32_t more=0;pthread_mutex_lock(&r->mutex);int cancelled=o->state!=QAPLET_IO_PENDING;pthread_mutex_unlock(&r->mutex);
            if(cancelled)error=995;
            else if(!written || written>count || !WriteConsole(handle,wide+written,count-written,&more,NULL))error=written && written<count ? GetLastError() : 29;
            written+=more;
            if(!error && written!=count)error=29;
          }
          native_units+=written;if(written && written<count)partial_scalar=1;
          if(written==count)length+=o->scalar_bytes;
        }
      }
    }else{
      if(e->input_repeats)length=console_copy_input(e,o->data,size);
      else while(!length && !error){
        int64_t handles[]={o->overlapped.hEvent,handle};uint32_t waited=WaitForMultipleObjects(2,handles,false,0xffffffffu);
        if(waited==0)break;
        if(waited!=1){error=GetLastError();break;}
        /* Host grants exclusive consumption. A zero event count is a spurious
         * native readiness and never EOF. Recheck cancellation first. */
        if(WaitForSingleObject(o->overlapped.hEvent,0)==0)break;
        uint32_t available=0,got=0;struct NtInputRecord record;
        if(!GetNumberOfConsoleInputEvents(handle,&available)){error=GetLastError();break;}
        if(!available)continue;
        if(!ReadConsoleInput(handle,&record,1,&got)){error=GetLastError();break;}
        if(!got || record.EventType!=kNtKeyEvent)continue;
        const struct NtKeyEventRecord *key=&record.Event.KeyEvent;
        unsigned scalar=key->uChar.UnicodeChar,repeats=1;
        int node_raw=0;
        if(o->standard==1 && r->node_enabled){
          pthread_mutex_lock(&r->mutex);
          node_raw=e->node_raw;
          pthread_mutex_unlock(&r->mutex);
          if(node_raw && key->wRepeatCount)repeats=key->wRepeatCount;
        }
        /* ConPTY and Alt+Numpad can deliver text on an Alt release rather
         * than a character key-down. Other key-up events duplicate input. */
        if(!key->bKeyDown && !(node_raw && key->wVirtualKeyCode==kNtVkMenu && scalar))continue;
        if(!scalar){
          const char *sequence=node_raw ? console_edit_key(key->wVirtualKeyCode) : NULL;
          if(!sequence)continue;
          if(e->high_surrogate){error=1113;break;}
          e->input_length=strlen(sequence);
          memcpy(e->input_utf8,sequence,e->input_length);
          e->input_repeats=repeats;
          length=console_copy_input(e,o->data,size);
          continue;
        }
        if(scalar>=0xd800 && scalar<=0xdbff){if(e->high_surrogate){error=1113;break;}e->high_surrogate=scalar;e->high_repeats=repeats;continue;}
        if(scalar>=0xdc00 && scalar<=0xdfff){if(!e->high_surrogate || e->high_repeats!=repeats){error=1113;break;}scalar=0x10000+((e->high_surrogate-0xd800)<<10)+(scalar-0xdc00);e->high_surrogate=0;}
        else if(e->high_surrogate){error=1113;break;}
        unsigned n=0;
        if(scalar<128)e->input_utf8[n++]=scalar;
        else if(scalar<2048){e->input_utf8[n++]=0xc0|(scalar>>6);e->input_utf8[n++]=0x80|(scalar&63);}
        else if(scalar<65536){e->input_utf8[n++]=0xe0|(scalar>>12);e->input_utf8[n++]=0x80|((scalar>>6)&63);e->input_utf8[n++]=0x80|(scalar&63);}
        else{e->input_utf8[n++]=0xf0|(scalar>>18);e->input_utf8[n++]=0x80|((scalar>>12)&63);e->input_utf8[n++]=0x80|((scalar>>6)&63);e->input_utf8[n++]=0x80|(scalar&63);}
        e->input_length=n;e->input_repeats=repeats;
        length=console_copy_input(e,o->data,size);
      }
    }
    pthread_mutex_lock(&r->mutex);o->native_utf16_units+=native_units;o->partial_scalar|=partial_scalar;complete_locked(r,o,length,error,QAPLET_ERROR_DOMAIN_WIN32,0);
    qaplet_notification notification=qaplet_notify_prepare_locked(r);
    pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);pthread_mutex_lock(&r->mutex);
    if(o->state!=QAPLET_IO_PENDING)break;
  }
  o->exited=1;qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);qaplet_notification notification=qaplet_notify_prepare_locked(r);
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return NULL;
}
/* A Console closed barrier includes actual worker exit, including native TLS
 * destructors. One budgeted Runtime control helper blocks in pthread_join and
 * publishes only after that proof. Owner polling or a pre-exit signal cannot
 * substitute for this completion. This helper never restores modes or runs JS. */
static void *terminal_joiner(void *opaque) {
  qaplet_runtime *r=opaque;pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  for(;;){
    io_operation *selected=NULL;int pending=0;
    if(p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];
      if(!o->active || !o->helper || o->node_child_read || !o->native_endpoint->terminal)continue;
      pending=1;if(o->exited && !o->join_attempted){selected=o;break;}
    }
    if(!selected){
      if(p->closing && !pending)break;
      int error=pthread_cond_wait(&r->native_condition,&r->mutex);
      if(error){cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_ERRNO);break;}
      continue;
    }
    selected->join_attempted=1;pthread_t thread=selected->thread;pthread_mutex_unlock(&r->mutex);
    int error=pthread_join(thread,NULL);pthread_mutex_lock(&r->mutex);
    if(error)cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_ERRNO);
    else {selected->helper=0;--selected->native_endpoint->terminal_helpers;--r->native_retained;--r->native_handles;--r->helper_threads;r->helper_stack_bytes-=r->m2_limits.helper_stack_bytes;--p->snapshot.helper_threads;p->snapshot.helper_stack_bytes-=r->m2_limits.helper_stack_bytes;}
    qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);qaplet_notification notification=qaplet_notify_prepare_locked(r);
    pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);pthread_mutex_lock(&r->mutex);
  }
  p->terminal_joiner_exited=1;qaplet_wake_locked(r);pthread_cond_broadcast(&r->native_condition);qaplet_notification notification=qaplet_notify_prepare_locked(r);
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return NULL;
}
static int start_terminal_joiner_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;if(p->terminal_joiner_active)return 0;
  pthread_attr_t attr;int error=pthread_attr_init(&attr);
  if(!error){error=pthread_attr_setstacksize(&attr,r->m2_limits.helper_stack_bytes);if(!error)error=pthread_create(&p->terminal_joiner,&attr,terminal_joiner,r);pthread_attr_destroy(&attr);}
  if(!error){p->terminal_joiner_active=1;++r->native_retained;++r->native_handles;peak(r->native_handles,&r->native_handles_peak);++r->helper_threads;r->helper_stack_bytes+=r->m2_limits.helper_stack_bytes;peak(r->helper_threads,&r->helper_threads_peak);peak(r->helper_stack_bytes,&r->helper_stack_bytes_peak);++p->snapshot.helper_threads;p->snapshot.helper_stack_bytes+=r->m2_limits.helper_stack_bytes;}
  return error;
}
qaplet_code qaplet_io_pipe(qaplet_runtime *r,int writing,qaplet_io_endpoint *out,int *child_fd,int64_t *child_handle,qaplet_process_status *failure) {
  qaplet_code code=storage(r,0);if(code)return code;
  qaplet_io_pool *p=r->io_pool;uint64_t index=0;io_endpoint *e=NULL;
  pthread_mutex_lock(&r->mutex);
  if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed)code=QAPLET_BAD_STATE;
  else if(!qaplet_native_handles_room_locked(r,2) || r->reactor_registrations>=r->m2_limits.reactor_registrations)code=QAPLET_RESOURCE_LIMIT;
  else for(;index<r->m2_limits.native_handles;++index)if(!p->endpoints[index].active && p->endpoints[index].generation!=UINT64_MAX){e=&p->endpoints[index];break;}
  if(!e && !code)code=QAPLET_RESOURCE_LIMIT;
  pthread_mutex_unlock(&r->mutex);if(code)return code;
  int fd[2]={-1,-1};int64_t parent=0,child=0;int error=0;uint32_t write_chunk=0;
  if(IsWindows()){
    char text[128];char16_t name[128];
    if(p->serial==UINT64_MAX)return QAPLET_RESOURCE_LIMIT;
    snprintf(text,sizeof(text),"\\\\.\\pipe\\qaplet-%d-%llu-%llu",getpid(),(unsigned long long)r->runtime_id,(unsigned long long)++p->serial);
    for(size_t i=0;i<=strlen(text);++i)name[i]=(unsigned char)text[i];
    parent=CreateNamedPipe(name,(writing ? 2 : 1)|0x40000000u,8,1,4096,4096,0,NULL);
    if(parent==-1){parent=0;error=GetLastError();}
    else {
      pthread_mutex_lock(&r->mutex);++r->native_handles;pthread_mutex_unlock(&r->mutex);
      struct NtSecurityAttributes security={sizeof(security),NULL,true};
      child=CreateFile(name,writing ? 0x80000000u : 0x40000000u,0,&security,3,0,0);
      if(child==-1){child=0;error=GetLastError();}
      else {
        pthread_mutex_lock(&r->mutex);++r->native_handles;pthread_mutex_unlock(&r->mutex);
        struct NtOverlapped connected={0};
        if(!ConnectNamedPipe(parent,&connected) && GetLastError()!=535)error=GetLastError();
        uint32_t output_quota=0;
        /* GetNamedPipeInfo requires the read side's access. Both ends are
         * still owned here; query before the child end is inherited/closed. */
        if(!error && !GetNamedPipeInfo(writing ? child : parent,NULL,&output_quota,NULL,NULL))error=GetLastError();
        if(!error && writing && !output_quota)error=87;
        write_chunk=output_quota;
      }
    }
  } else {
    if(pipe2(fd,O_CLOEXEC))error=errno;
    else {
      pthread_mutex_lock(&r->mutex);r->native_handles+=2;pthread_mutex_unlock(&r->mutex);
      for(int i=0;i<2 && !error;++i)if(fd[i]<3){
        pthread_mutex_lock(&r->mutex);int full=!qaplet_native_handles_room_locked(r,1);pthread_mutex_unlock(&r->mutex);
        int next=full ? -1 : fcntl(fd[i],F_DUPFD_CLOEXEC,3);error=next<0 ? (full ? EMFILE : errno) : 0;
        pthread_mutex_lock(&r->mutex);if(next>=0)++r->native_handles;fd_closed_locked(r,&fd[i]);fd[i]=next;pthread_mutex_unlock(&r->mutex);
      }
      if(!error && fcntl(fd[writing ? 1 : 0],F_SETFL,O_NONBLOCK))error=errno;
    }
  }
  pthread_mutex_lock(&r->mutex);peak(r->native_handles,&r->native_handles_peak);
  if(error){
    if(IsWindows()){handle_closed_locked(r,&parent);handle_closed_locked(r,&child);}else{fd_closed_locked(r,&fd[0]);fd_closed_locked(r,&fd[1]);}
    failure->error=error;failure->error_domain=IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO;code=QAPLET_PROCESS_ERROR;
  } else {
    uint64_t generation=e->generation+1;
    *e=(io_endpoint){.generation=generation,.active=1,.writing=writing,.fd=IsWindows() ? -1 : fd[writing ? 1 : 0],.handle=parent,.write_chunk=write_chunk,.child=1};
    *out=(qaplet_io_endpoint){sizeof(*out),QAPLET_ABI_VERSION,r->runtime_id,index,generation};
    *child_fd=IsWindows() ? -1 : fd[writing ? 0 : 1];*child_handle=child;
    ++p->snapshot.endpoints;peak(p->snapshot.endpoints,&r->io_endpoints_peak);++r->reactor_registrations;peak(r->reactor_registrations,&r->reactor_registrations_peak);
  }
  pthread_mutex_unlock(&r->mutex);return code;
}
int qaplet_io_ended_locked(qaplet_runtime *r,const qaplet_io_endpoint *t) {
  if(!t->generation)return 1;io_endpoint *e=endpoint_locked(r,t);
  return !e || (e->ended && !e->pending && !e->handoffs);
}
int qaplet_io_standard_locked(qaplet_runtime *r,uint32_t stream,qaplet_io_endpoint *out,qaplet_stdio_info *info) {
  if(r->io_pool)for(uint64_t i=0;i<r->m2_limits.native_handles;++i){io_endpoint *e=&r->io_pool->endpoints[i];
    if(e->active && !e->detached && e->standard==(int)stream+1){
      if(out)*out=(qaplet_io_endpoint){sizeof(*out),QAPLET_ABI_VERSION,r->runtime_id,i,e->generation};
      if(info)*info=e->standard_info;return 1;
    }
  }return 0;
}
int qaplet_io_inherit_standard_locked(qaplet_runtime *r,uint32_t stream,int *fd,int64_t *handle) {
  qaplet_io_endpoint token;
  if(!qaplet_io_standard_locked(r,stream,&token,NULL))return 0;
  io_endpoint *e=endpoint_locked(r,&token);
  if(!e || e->ended || e->finishing || e->lease_active || e->terminal)return 0;
  /* Child stdio uses native synchronous handles on Windows. Sharing an
   * overlapped handle would require changing the child's I/O contract. */
  if(IsWindows() && e->standard_info.kind==QAPLET_STDIO_PIPE && !e->sync_pipe)return 0;
  /* A POSIX dup shares status flags. Child I/O must not see a blocking pipe
   * as nonblocking merely because the CLI leased it for its reactor. */
  if(r->node_cli_stdio&(1u<<stream))return 0;
  *fd=e->fd;*handle=e->handle;
  return IsWindows() ? *handle>0 : *fd>=0;
}
static const char *endpoint_backend(io_endpoint *e) {
  return e->terminal ? "terminal-lease" : e->fd>=0 ? "posix-fd" : e->sync_pipe ? "win-synchronous-pipe" : "win-handle";
}
const char *qaplet_io_standard_backend_locked(qaplet_runtime *r,uint32_t stream,qaplet_stdio_info *info,int *physical,int *helper,const char **retained_backend) {
  const char *backend=NULL;
  if(r->io_pool)for(uint64_t i=0;i<r->m2_limits.native_handles;++i){io_endpoint *e=&r->io_pool->endpoints[i];
    if(e->active && !e->detached && !e->ended && e->standard==(int)stream+1){
      *info=e->standard_info;
      backend=endpoint_backend(e);break;
    }
  }
  /* helper is cleared only after a successful physical join. exited merely
   * precedes notification/return/TLS destruction and cannot certify retirement.
   * The immutable association also covers old operations after reattachment. */
  qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];
    if(!o->active || o->standard!=(int)stream+1)continue;
    *physical|=o->physical;*helper|=o->helper;
    if(o->physical || o->helper){
      if(!*retained_backend)*retained_backend=o->standard_backend;
      else if(strcmp(*retained_backend,o->standard_backend))*retained_backend="multiple";
    }
  }
  return backend;
}
static qaplet_code standard_preflight(qaplet_runtime *r,uint32_t stream,qaplet_stdio_info *info,qaplet_io_endpoint *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  if(!code && info)code=qaplet_check_structure(info,sizeof(*info));
  if(!code && out)code=qaplet_check_structure(out,sizeof(*out));
  if(!code && (stream>2 || (info && info->reserved)))code=QAPLET_INVALID_ARGUMENT;
  if(!code)code=qaplet_resource_owner(r);if(code)return code;
  if(!r->m2_enabled)return QAPLET_UNSUPPORTED;
  return qaplet_get_lifecycle(r)==QAPLET_OPEN && !r->loop_closed ? QAPLET_OK : QAPLET_BAD_STATE;
}
qaplet_code qaplet_stdio_get(qaplet_runtime *r,uint32_t stream,qaplet_io_endpoint *out,qaplet_stdio_info *info,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;code=standard_preflight(r,stream,info,out,d);if(!code && (!out || !info))code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  qaplet_stdio_info value;pthread_mutex_lock(&r->mutex);
  if(!qaplet_io_standard_locked(r,stream,out,&value))code=QAPLET_UNSUPPORTED;
  else memcpy((char *)info+8,(char *)&value+8,sizeof(value)-8);
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
static qaplet_code acquire_terminal(qaplet_runtime *r,const qaplet_io_endpoint *joining,uint32_t stream,const qaplet_tty_options *options,qaplet_io_endpoint *out,qaplet_tty_status *status,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=standard_preflight(r,stream,NULL,out,d);
  if(!code && joining)code=qaplet_check_structure(joining,sizeof(*joining));
  if(!code)code=qaplet_check_structure(options,sizeof(*options));
  if(!code)code=qaplet_check_structure(status,sizeof(*status));
  if(!code && (!out || options->reserved || (options->flags&~(QAPLET_TTY_RAW|QAPLET_TTY_VT))))code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  qaplet_stdio_info info;int source,sync_pipe;int64_t source_handle;uint32_t quota;
  qaplet_stdio_classify(stream,&info,&source,&source_handle,&quota,0,&sync_pipe);
  if(info.error){status->error_domain=info.error_domain;status->error=info.error;return qaplet_report(d,QAPLET_UNSUPPORTED);}
  if(info.kind!=QAPLET_STDIO_TTY && info.kind!=QAPLET_STDIO_CONSOLE)return qaplet_report(d,QAPLET_UNSUPPORTED);
  struct stat identity={0};
  if(!IsWindows() && fstat(source,&identity))return qaplet_report(d,QAPLET_IO_ERROR);
  /* Query the terminal named by this descriptor, never the caller's ordinary
   * getsid(0). /dev/tty and the actual pts slave have different device nodes
   * but name one controlling terminal. A noncontrolling PTY has no such ID and
   * retains its full device/inode identity, allowing unrelated PTYs to coexist. */
  pid_t queried_session=IsWindows() ? -1 : tcgetsid(source);uint64_t terminal_session=queried_session>0 ? queried_session : 0;
  io_endpoint *root=NULL,*previous=NULL;pthread_mutex_lock(&r->mutex);
  if(joining){io_endpoint *member=endpoint_locked(r,joining);
    if(!member || !member->terminal)code=QAPLET_INVALID_HANDLE;
    else if(!member->lease_active || member->ended)code=QAPLET_BAD_STATE;
    else {root=member->lease_owner ? member->lease_owner : member;
      if(!IsWindows() && !(root->terminal_device==(uint64_t)identity.st_dev && root->terminal_inode==(uint64_t)identity.st_ino && root->terminal_special==(uint64_t)identity.st_rdev) && !(terminal_session && root->terminal_session==terminal_session))code=QAPLET_UNSUPPORTED;
    }
  }
  qaplet_io_endpoint current=QAPLET_IO_ENDPOINT_INIT;
  if(!code && qaplet_io_standard_locked(r,stream,&current,NULL)){
    previous=endpoint_locked(r,&current);
    /* A restored terminal may be leased again with new raw/VT options. Keep
     * its old token, JS closed/jobs control record and capacity intact. Only
     * a successfully acquired replacement takes over the standard route;
     * quota refusal or an unfinished physical restore changes nothing. */
    if(!previous->terminal || !previous->ended || previous->lease_active ||
       (previous->pending && previous->pending->physical) || previous->handoffs)code=QAPLET_BUSY;
  }
  if(r->io_pool)for(uint64_t i=0;!code && i<r->m2_limits.native_handles;++i){io_endpoint *e=&r->io_pool->endpoints[i];
    if(e->active && e->lease_active && (!root || e->lease_owner!=root) && (IsWindows() || (e->terminal_device==(uint64_t)identity.st_dev && e->terminal_inode==(uint64_t)identity.st_ino && e->terminal_special==(uint64_t)identity.st_rdev) || (terminal_session && terminal_session==e->terminal_session)))code=QAPLET_BUSY;
  }
  if(!code && !root && terminal_conflict(identity.st_dev,identity.st_ino,identity.st_rdev,terminal_session))code=QAPLET_BUSY;
  unsigned control=IsWindows() && (!r->io_pool || !r->io_pool->terminal_joiner_active);
  if(!code && (!qaplet_native_handles_room_locked(r,1+control) || r->reactor_registrations>=r->m2_limits.reactor_registrations || (control && r->helper_threads>=r->m2_limits.helper_threads)))code=QAPLET_RESOURCE_LIMIT;
  pthread_mutex_unlock(&r->mutex);if(code)return qaplet_report(d,code);
  code=storage(r,0);if(code){if(qaplet_get_lifecycle(r)==QAPLET_FAILED)qaplet_process_shutdown(r);return qaplet_report(d,code);}
  pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;io_endpoint *e=NULL;uint64_t index=0;
  if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed)code=QAPLET_BAD_STATE;
  else for(;index<r->m2_limits.native_handles;++index)if(!p->endpoints[index].active && p->endpoints[index].generation!=UINT64_MAX){e=&p->endpoints[index];break;}
  if(!code && !e)code=QAPLET_RESOURCE_LIMIT;
  if(code){pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);}
  int fd=-1,error=0;int64_t handle=0;uint32_t mode=0;struct termios original={0};int flags=0;
  if(IsWindows()){
    if(!DuplicateHandle(GetCurrentProcess(),source_handle,GetCurrentProcess(),&handle,0,false,2))error=GetLastError();
    else if(!GetConsoleMode(handle,&mode))error=GetLastError();
  }else{
    fd=fcntl(source,F_DUPFD_CLOEXEC,3);if(fd<0)error=errno;
    else if(tcgetattr(fd,&original) || (flags=fcntl(fd,F_GETFL))<0)error=errno;
  }
  if(fd>=0 || handle){++r->native_handles;peak(r->native_handles,&r->native_handles_peak);}
  if(error){if(IsWindows())handle_closed_locked(r,&handle);else fd_closed_locked(r,&fd);}
  else {
    uint64_t generation=e->generation+1;info.supported=1;info.attached=1;
    *e=(io_endpoint){.generation=generation,.active=1,.writing=stream!=0,.fd=fd,.handle=handle,.referenced=1,.standard=stream+1,.standard_info=info,
      .terminal=1,.regular=IsWindows(),.lease_active=1,.original_flags=flags,.original_mode=original,.console_mode=mode,
      .terminal_device=identity.st_dev,.terminal_inode=identity.st_ino,.terminal_special=identity.st_rdev,.terminal_session=terminal_session,.tty_status=QAPLET_TTY_STATUS_INIT};
    e->lease_owner=root ? root : e;e->group_previous=root ? root->group_last : NULL;e->group_last=root ? NULL : e;
    if(!root && !terminal_claim(e)){
      e->lease_active=0;e->active=0;if(IsWindows())handle_closed_locked(r,&e->handle);else fd_closed_locked(r,&e->fd);
      pthread_mutex_unlock(&r->mutex);return qaplet_report(d,QAPLET_BUSY);
    }
    if(IsWindows() && (((options->flags&QAPLET_TTY_RAW) && stream!=0) || ((options->flags&QAPLET_TTY_VT) && stream==0))){
      if(!root)terminal_retire(e);e->lease_active=0;e->active=0;handle_closed_locked(r,&e->handle);pthread_mutex_unlock(&r->mutex);return qaplet_report(d,QAPLET_UNSUPPORTED);
    }
    if(IsWindows()){
      uint32_t available=0;struct NtConsoleScreenBufferInfo screen;
      int direction=stream ? GetConsoleScreenBufferInfo(handle,&screen) : GetNumberOfConsoleInputEvents(handle,&available);
      if(!direction){if(!root)terminal_retire(e);e->lease_active=0;e->active=0;handle_closed_locked(r,&e->handle);pthread_mutex_unlock(&r->mutex);return qaplet_report(d,QAPLET_UNSUPPORTED);}
      int start=start_terminal_joiner_locked(r);
      if(start){if(!root)terminal_retire(e);e->lease_active=0;e->active=0;handle_closed_locked(r,&e->handle);status->error_domain=QAPLET_ERROR_DOMAIN_ERRNO;status->error=start;pthread_mutex_unlock(&r->mutex);return qaplet_report(d,QAPLET_IO_ERROR);}
    }
    if(root)root->group_last=e;
    e->tty_status.active=1;++p->snapshot.endpoints;peak(p->snapshot.endpoints,&r->io_endpoints_peak);++r->reactor_registrations;peak(r->reactor_registrations,&r->reactor_registrations_peak);
    if(IsWindows()){
      uint32_t requested=mode,checked=0;
      if(options->flags&QAPLET_TTY_RAW)requested=(requested&~7u)|8u;
      if(options->flags&QAPLET_TTY_VT)requested|=4u;
      if(!SetConsoleMode(handle,requested) || !GetConsoleMode(handle,&checked))error=GetLastError();
      else if(checked!=requested)error=13;
    }else{
      struct termios requested=original,checked;
      if(options->flags&QAPLET_TTY_RAW)cfmakeraw(&requested);
      if(tcsetattr(fd,TCSANOW,&requested) || fcntl(fd,F_SETFL,flags|O_NONBLOCK) || tcgetattr(fd,&checked))error=errno;
      else if(!same_mode(&requested,&checked) || fcntl(fd,F_GETFL)!=(flags|O_NONBLOCK))error=EIO;
    }
    if(error){
      close_terminal_group_locked(r,e);
      if(!e->lease_active){e->active=0;e->standard=0;--p->snapshot.endpoints;--r->reactor_registrations;}
    }
    if(!error && previous)previous->standard=0;
    if(e->active)*out=(qaplet_io_endpoint){sizeof(*out),QAPLET_ABI_VERSION,r->runtime_id,index,generation};
    memcpy((char *)status+8,(char *)&e->tty_status+8,sizeof(*status)-8);
  }
  if(error){status->error=error;status->error_domain=IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO;code=QAPLET_IO_ERROR;}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_tty_acquire(qaplet_runtime *r,uint32_t stream,const qaplet_tty_options *options,qaplet_io_endpoint *out,qaplet_tty_status *status,qaplet_diagnostic *d){return acquire_terminal(r,NULL,stream,options,out,status,d);}
qaplet_code qaplet_tty_join(qaplet_runtime *r,const qaplet_io_endpoint *joining,uint32_t stream,const qaplet_tty_options *options,qaplet_io_endpoint *out,qaplet_tty_status *status,qaplet_diagnostic *d){qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!joining)return qaplet_report(d,QAPLET_INVALID_ARGUMENT);return acquire_terminal(r,joining,stream,options,out,status,d);}
qaplet_code qaplet_get_tty_status(qaplet_runtime *r,const qaplet_io_endpoint *token,qaplet_tty_status *status,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code)code=qaplet_check_structure(status,sizeof(*status));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e || !e->terminal)code=QAPLET_INVALID_HANDLE;
  else memcpy((char *)status+8,(char *)&e->tty_status+8,sizeof(*status)-8);
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
/* Node's input already holds the exclusive standard-terminal lease. Changing
 * raw mode on that lease preserves its identity, flags and restoration owner. */
qaplet_code qaplet_io_node_raw(qaplet_runtime *r,const qaplet_io_endpoint *token,int mode,int *raw,qaplet_tty_status *status) {
  qaplet_code code=QAPLET_OK;
  pthread_mutex_lock(&r->mutex);
  io_endpoint *e=endpoint_locked(r,token);
  if(mode<0)*raw=e && e->lease_active && !e->ended && e->node_raw;
  else if(!e || !e->terminal || e->standard!=1)code=QAPLET_INVALID_HANDLE;
  else if(!e->lease_active || e->ended || r->snapshot.lifecycle!=QAPLET_OPEN ||
          r->snapshot.termination_reason || r->node_exit_requested)code=QAPLET_BAD_STATE;
  else if(mode!=e->node_raw){
    int error=input_mode(e,mode);
    if(!error)e->node_raw=e->node_input_restore_pending=mode;
    else{
      status->error=error;
      status->error_domain=IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO;
      code=QAPLET_IO_ERROR;
      int rollback=input_mode(e,e->node_raw);
      if(rollback){
        /* The failed change may have reached the terminal. Keep input's
         * close barrier until a native readback confirms restoration. */
        e->node_input_restore_pending=1;
        cleanup_locked(r,rollback,status->error_domain);
        close_terminal_group_locked(r,e);
      }
    }
  }
  pthread_mutex_unlock(&r->mutex);
  return code;
}
int qaplet_io_node_terminal_pending(qaplet_runtime *r,const qaplet_io_endpoint *token) {
  pthread_mutex_lock(&r->mutex);
  io_endpoint *e=endpoint_locked(r,token);
  int pending=e && (e->terminal_helpers || (e->pending && e->pending->physical) || e->node_input_restore_pending);
  pthread_mutex_unlock(&r->mutex);
  return pending;
}
qaplet_code qaplet_tty_release(qaplet_runtime *r,const qaplet_io_endpoint *token,qaplet_tty_status *status,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code)code=qaplet_check_structure(status,sizeof(*status));if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e || !e->terminal)code=QAPLET_INVALID_HANDLE;
  else {close_terminal_group_locked(r,e);memcpy((char *)status+8,(char *)&e->tty_status+8,sizeof(*status)-8);if(e->tty_status.error)code=QAPLET_IO_ERROR;else if(e->lease_active)code=QAPLET_BUSY;qaplet_wake_locked(r);}
  pthread_mutex_unlock(&r->mutex);qaplet_io_collect(r);return qaplet_report(d,code);
}
qaplet_code qaplet_tty_get_size(qaplet_runtime *r,const qaplet_io_endpoint *token,qaplet_tty_status *status,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code)code=qaplet_check_structure(status,sizeof(*status));if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e || !e->terminal)code=QAPLET_INVALID_HANDLE;else if(!e->lease_active || e->ended)code=QAPLET_BAD_STATE;
  else if(IsWindows() && !terminal_output(e))code=QAPLET_UNSUPPORTED;
  else {if(!terminal_size_locked(e,&e->tty_status))code=QAPLET_IO_ERROR;memcpy((char *)status+8,(char *)&e->tty_status+8,sizeof(*status)-8);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
/* Node observes native window size while the owner is already running. It
 * needs no global signal handler, extra handle, thread or keepalive. The
 * attached output's existing registration holds one coalesced notification. */
qaplet_code qaplet_io_node_observe_resize(qaplet_runtime *r,const qaplet_io_endpoint *token,qaplet_tty_status *status) {
  qaplet_code code=QAPLET_OK;
  pthread_mutex_lock(&r->mutex);
  qaplet_io_pool *p=r->io_pool;
  io_endpoint *e=endpoint_locked(r,token);
  if(!e || !e->terminal || !e->writing || !e->standard)code=QAPLET_INVALID_HANDLE;
  else if(e->ended || !e->lease_active || r->snapshot.lifecycle!=QAPLET_OPEN ||
          r->snapshot.termination_reason || r->node_exit_requested)code=QAPLET_BAD_STATE;
  else{
    if(!e->node_resize_watch){
      e->node_size=(qaplet_tty_status)QAPLET_TTY_STATUS_INIT;
      terminal_size_locked(e,&e->node_size);
      e->node_resize_watch=1;
      if(!p->node_resize_watches++)p->node_resize_due=0;
    }
    *status=e->node_size;
  }
  pthread_mutex_unlock(&r->mutex);
  return code;
}
uint64_t qaplet_io_node_resize_wait_locked(qaplet_runtime *r,uint64_t now) {
  qaplet_io_pool *p=r->io_pool;
  if(!p || !p->node_resize_watches)return UINT64_MAX;
  return p->node_resize_due>now ? p->node_resize_due-now : 0;
}
static void sample_node_resize_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;
  uint64_t now;
  if(!p || !p->node_resize_watches || r->snapshot.lifecycle!=QAPLET_OPEN ||
     r->snapshot.termination_reason || !qaplet_clock_locked(r,&now) ||
     qaplet_io_node_resize_wait_locked(r,now))return;
  const uint64_t interval=50000000;
  p->node_resize_due=now>UINT64_MAX-interval ? UINT64_MAX : now+interval;
  for(uint64_t i=0;i<r->m2_limits.native_handles;++i){
    io_endpoint *e=&p->endpoints[i];
    if(!e->node_resize_watch)continue;
    qaplet_tty_status size=e->node_size;
    terminal_size_locked(e,&size);
    if(size.error!=e->node_size.error || size.columns!=e->node_size.columns || size.rows!=e->node_size.rows){
      e->node_size=size;
      e->node_resize_pending=1;
    }
  }
}
qaplet_code qaplet_tty_watch_resize(qaplet_runtime *r,const qaplet_io_endpoint *token,uint32_t enabled,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code && enabled>1)code=QAPLET_INVALID_ARGUMENT;if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e || !e->terminal)code=QAPLET_INVALID_HANDLE;else if(r->snapshot.lifecycle!=QAPLET_OPEN || !e->lease_active || e->ended)code=QAPLET_BAD_STATE;
  else if(IsWindows() && !terminal_output(e))code=QAPLET_UNSUPPORTED;
  else {e->resize_watch=enabled;if(!enabled)e->resize_pending=0;qaplet_wake_locked(r);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_tty_notify_resize(qaplet_runtime *r,const qaplet_io_endpoint *token,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  qaplet_notification notification={0};pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e || !e->terminal)code=QAPLET_INVALID_HANDLE;
  else if(r->snapshot.lifecycle!=QAPLET_OPEN || r->snapshot.termination_reason || !e->resize_watch || e->ended)code=QAPLET_BAD_STATE;
  else {e->resize_pending=1;qaplet_wake_locked(r);notification=qaplet_notify_prepare_locked(r);}
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return qaplet_report(d,code);
}
qaplet_code qaplet_tty_inspect(qaplet_runtime *r,uint32_t stream,qaplet_tty_support *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;code=standard_preflight(r,stream,NULL,NULL,d);if(!code)code=qaplet_check_structure(out,sizeof(*out));if(code)return qaplet_report(d,code);
  qaplet_stdio_info info;int fd,sync_pipe;int64_t handle;uint32_t quota;qaplet_stdio_classify(stream,&info,&fd,&handle,&quota,0,&sync_pipe);
  qaplet_tty_support value=QAPLET_TTY_SUPPORT_INIT;value.kind=info.kind;value.lease=info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE;
  if(value.lease && IsWindows()){uint32_t available=0;struct NtConsoleScreenBufferInfo screen;value.lease=stream ? GetConsoleScreenBufferInfo(handle,&screen) : GetNumberOfConsoleInputEvents(handle,&available);}
  if(value.lease){value.raw=!IsWindows() || stream==0;value.vt=stream!=0;value.resize=!IsWindows() || stream!=0;value.utf8_text=IsWindows();value.binary=!IsWindows();value.supplementary_input=!IsWindows();value.raw_invalid_utf8_input=!IsWindows();}
  memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);return qaplet_report(d,QAPLET_OK);
}
qaplet_code qaplet_stdio_attach(qaplet_runtime *r,uint32_t stream,qaplet_io_endpoint *out,qaplet_stdio_info *info,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;code=standard_preflight(r,stream,info,out,d);if(!code && (!out || !info))code=QAPLET_INVALID_ARGUMENT;
  if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);int attached=qaplet_io_standard_locked(r,stream,NULL,NULL);pthread_mutex_unlock(&r->mutex);
  if(attached)return qaplet_report(d,QAPLET_BUSY);
  qaplet_stdio_info value;int source,sync_pipe;int64_t source_handle;uint32_t quota;
  qaplet_stdio_classify(stream,&value,&source,&source_handle,&quota,r->node_cli_stdio,&sync_pipe);
  memcpy((char *)info+8,(char *)&value+8,sizeof(value)-8);
  if(!value.supported)return qaplet_report(d,QAPLET_UNSUPPORTED);
  pthread_mutex_lock(&r->mutex);
  int full=!qaplet_native_handles_room_locked(r,1) || r->reactor_registrations>=r->m2_limits.reactor_registrations;
  pthread_mutex_unlock(&r->mutex);if(full)return qaplet_report(d,QAPLET_RESOURCE_LIMIT);
  code=storage(r,0);if(code){if(qaplet_get_lifecycle(r)==QAPLET_FAILED)qaplet_process_shutdown(r);return qaplet_report(d,code);}
  qaplet_io_pool *p=r->io_pool;uint64_t index=0;io_endpoint *e=NULL;
  pthread_mutex_lock(&r->mutex);
  if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed)code=QAPLET_BAD_STATE;
  else if(!qaplet_native_handles_room_locked(r,1) || r->reactor_registrations>=r->m2_limits.reactor_registrations)code=QAPLET_RESOURCE_LIMIT;
  else for(;index<r->m2_limits.native_handles;++index)if(!p->endpoints[index].active && p->endpoints[index].generation!=UINT64_MAX){e=&p->endpoints[index];break;}
  if(!e && !code)code=QAPLET_RESOURCE_LIMIT;
  pthread_mutex_unlock(&r->mutex);if(code)return qaplet_report(d,code);
  int fd=-1,error=0;int64_t handle=0;
  if(IsWindows()){
    if(!DuplicateHandle(GetCurrentProcess(),source_handle,GetCurrentProcess(),&handle,0,false,2))error=GetLastError();
  }else{fd=fcntl(source,F_DUPFD_CLOEXEC,3);if(fd<0)error=errno;}
  pthread_mutex_lock(&r->mutex);
  if(error){value.error_domain=IsWindows() ? QAPLET_ERROR_DOMAIN_WIN32 : QAPLET_ERROR_DOMAIN_ERRNO;value.error=error;code=QAPLET_IO_ERROR;}
  else{
    ++r->native_handles;peak(r->native_handles,&r->native_handles_peak);
    if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed){if(IsWindows())handle_closed_locked(r,&handle);else fd_closed_locked(r,&fd);code=QAPLET_BAD_STATE;}
    else{
      value.attached=1;uint64_t generation=e->generation+1;
      *e=(io_endpoint){.generation=generation,.active=1,.writing=stream!=0,.fd=fd,.handle=handle,.write_chunk=quota,.referenced=1,.standard=stream+1,.regular=value.kind==QAPLET_STDIO_FILE || (IsWindows() && value.kind==QAPLET_STDIO_OTHER) || sync_pipe,.sync_pipe=sync_pipe,.standard_info=value};
      *out=(qaplet_io_endpoint){sizeof(*out),QAPLET_ABI_VERSION,r->runtime_id,index,generation};
      ++p->snapshot.endpoints;peak(p->snapshot.endpoints,&r->io_endpoints_peak);++r->reactor_registrations;peak(r->reactor_registrations,&r->reactor_registrations_peak);
    }
  }
  pthread_mutex_unlock(&r->mutex);memcpy((char *)info+8,(char *)&value+8,sizeof(value)-8);return qaplet_report(d,code);
}
qaplet_code qaplet_stdio_detach(qaplet_runtime *r,uint32_t stream,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;code=standard_preflight(r,stream,NULL,NULL,d);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);qaplet_io_endpoint token=QAPLET_IO_ENDPOINT_INIT;
  int attached=qaplet_io_standard_locked(r,stream,&token,NULL);pthread_mutex_unlock(&r->mutex);
  if(attached && r->io_js_endpoint_retained && r->io_js_endpoint_retained(r,&token))return qaplet_report(d,QAPLET_BUSY);
  pthread_mutex_lock(&r->mutex);
  if(attached){
    io_endpoint *e=endpoint_locked(r,&token);if(e->pending)cancel_locked(r,e->pending);
    close_endpoint_locked(r,e);e->detached=1;e->standard=0;qaplet_wake_locked(r);
  }
  pthread_mutex_unlock(&r->mutex);qaplet_io_collect(r);return qaplet_report(d,QAPLET_OK);
}
void qaplet_io_detach_locked(qaplet_runtime *r,const qaplet_io_endpoint *t) {
  io_endpoint *e=endpoint_locked(r,t);if(e){close_endpoint_locked(r,e);e->detached=1;}
}
qaplet_code qaplet_io_prepare_owned_write(qaplet_runtime *r,size_t additional) {
  pthread_mutex_lock(&r->mutex);
  size_t metadata=r->io_pool && r->io_pool->operations ? 0 : r->m2_limits.operations>SIZE_MAX/sizeof(io_operation) ? SIZE_MAX : r->m2_limits.operations*sizeof(io_operation);
  qaplet_code code=!r->io_pool ? QAPLET_BAD_STATE : metadata>SIZE_MAX-additional || !fits(r,metadata+additional) ? QAPLET_RESOURCE_LIMIT : QAPLET_OK;
  pthread_mutex_unlock(&r->mutex);
  return code ? code : storage(r,1);
}
static int operation_needs_helper(io_endpoint *e) { return IsWindows() || e->regular; }
static int operation_needs_event(io_endpoint *e) { return IsWindows() && (!e->regular || (e->terminal && !e->writing)); }
static int operation_helper_room(qaplet_runtime *r,io_endpoint *e) {
  return r->helper_threads<r->m2_limits.helper_threads &&
    (!IsWindows() || qaplet_native_handles_room_locked(r,1+operation_needs_event(e)+e->sync_pipe));
}
static int operation_retiring_node_child_read(const io_operation *o) {
  return o->node_child_read && o->helper && !o->physical && o->state!=QAPLET_IO_PENDING && !o->join_attempted;
}
static int operation_helper_can_wait(qaplet_runtime *r,io_endpoint *e,int retiring_child_reads) {
  qaplet_io_pool *p=r->io_pool;
  uint64_t helpers=0,handles=0;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){
    io_operation *o=&p->operations[i];
    if(!o->active || !o->helper || (retiring_child_reads && !operation_retiring_node_child_read(o)))continue;
    ++helpers;handles+=1+(o->overlapped.hEvent!=0)+o->sync_counted;
  }
  if(!helpers || r->helper_threads-helpers>=r->m2_limits.helper_threads)return 0;
  if(!IsWindows())return 1;
  uint64_t used=r->native_handles-handles+r->native_reserved_handles+r->native_uncertain_handles;
  uint64_t needed=1+operation_needs_event(e)+e->sync_pipe;
  return used<=r->m2_limits.native_handles && needed<=r->m2_limits.native_handles-used;
}
static qaplet_code start_operation_helper_locked(qaplet_runtime *r,io_operation *o) {
  io_endpoint *e=o->endpoint;
  if(!operation_needs_helper(e))return QAPLET_OK;
  qaplet_io_snapshot *snapshot=&r->io_pool->snapshot;
  if(operation_needs_event(e)){
    o->overlapped.hEvent=CreateEvent(NULL,true,false,NULL);
    if(!o->overlapped.hEvent){snapshot->start_error_domain=QAPLET_ERROR_DOMAIN_WIN32;snapshot->start_error=GetLastError();return QAPLET_IO_ERROR;}
    ++r->native_handles;
  }
  pthread_attr_t attr;int error=pthread_attr_init(&attr);
  if(!error){
    error=pthread_attr_setstacksize(&attr,r->m2_limits.helper_stack_bytes);
    if(!error)error=pthread_create(&o->thread,&attr,IsWindows() && e->terminal ? console_operation : e->regular ? file_operation : wait_operation,o);
    pthread_attr_destroy(&attr);
  }
  if(error){
    snapshot->start_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;snapshot->start_error=error;
    handle_closed_locked(r,&o->overlapped.hEvent);return QAPLET_IO_ERROR;
  }
  o->helper=1;
  if(e->terminal)++e->terminal_helpers;
  ++r->helper_threads;r->helper_stack_bytes+=r->m2_limits.helper_stack_bytes;
  peak(r->helper_threads,&r->helper_threads_peak);peak(r->helper_stack_bytes,&r->helper_stack_bytes_peak);
  if(IsWindows())r->native_handles+=1+e->sync_pipe;
  o->sync_counted=e->sync_pipe;
  ++r->native_retained;++snapshot->helper_threads;snapshot->helper_stack_bytes+=r->m2_limits.helper_stack_bytes;
  peak(r->native_handles,&r->native_handles_peak);
  return QAPLET_OK;
}
typedef enum io_submission {
  IO_SUBMIT_READ,
  IO_SUBMIT_WRITE,
  IO_SUBMIT_OWNED_WRITE,
  IO_SUBMIT_HELD_OWNED_WRITE,
  IO_SUBMIT_PREPARED_WRITE,
} io_submission;
static qaplet_code submit(qaplet_runtime *r,const qaplet_io_endpoint *token,const void *input,size_t n,io_submission mode,qaplet_io_operation *output,int *retry,qaplet_diagnostic *d) {
  int writing=mode!=IO_SUBMIT_READ;
  int owned=mode==IO_SUBMIT_OWNED_WRITE || mode==IO_SUBMIT_HELD_OWNED_WRITE;
  int prepared=mode==IO_SUBMIT_PREPARED_WRITE;
  int enabled=!prepared && mode!=IO_SUBMIT_HELD_OWNED_WRITE;
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  if(!code)code=qaplet_check_structure(token,sizeof(*token));
  if(!code)code=qaplet_check_structure(output,sizeof(*output));
  if(!code && ((!input && n && writing) || !n))code=QAPLET_INVALID_ARGUMENT;
  if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  if(!r->m2_enabled)return qaplet_report(d,QAPLET_UNSUPPORTED);
  if(!prepared && n>r->m2_limits.io_block_bytes)return qaplet_report(d,QAPLET_VALUE_TOO_LARGE);
  qaplet_io_collect(r);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,token);
  if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed)code=QAPLET_BAD_STATE;
  else if(!e)code=QAPLET_INVALID_HANDLE;
  else if(e->writing!=writing || e->ended || e->finishing)code=QAPLET_BAD_STATE;
  else if(prepared && !e->standard && !e->child)code=QAPLET_INVALID_HANDLE;
  else if(!prepared && (e->pending || e->prepared_writes))code=QAPLET_BUSY;
  else if(IsWindows() && e->terminal && writing && !qaplet_utf8_valid(input,n))code=QAPLET_INVALID_UTF8;
  else if(r->operations_current>=r->m2_limits.operations || (!owned && n>r->m2_limits.operation_data_bytes-r->operation_data_current))code=QAPLET_RESOURCE_LIMIT;
  size_t metadata=r->io_pool && r->io_pool->operations ? 0 : r->m2_limits.operations>SIZE_MAX/sizeof(io_operation) ? SIZE_MAX : r->m2_limits.operations*sizeof(io_operation);
  size_t additional=owned ? 0 : n;
  if(!code && (metadata>SIZE_MAX-additional || !fits(r,metadata+additional)))code=QAPLET_RESOURCE_LIMIT;
  if(!code && operation_needs_helper(e) && !operation_helper_room(r,e) && (!prepared || !operation_helper_can_wait(r,e,0))){
    code=QAPLET_RESOURCE_LIMIT;
    /* A completed Windows child read may still own a helper and its event.
     * Only those retiring reservations can justify deferring this admission. */
    if(retry && IsWindows() && e->child)*retry=operation_helper_can_wait(r,e,1);
  }
  pthread_mutex_unlock(&r->mutex);if(code)return qaplet_report(d,code);
  code=storage(r,1);if(code){if(qaplet_get_lifecycle(r)==QAPLET_FAILED)qaplet_process_shutdown(r);return qaplet_report(d,code);}
  unsigned char *data=owned ? (unsigned char *)input : qaplet_native_alloc(r,n);if(!data){qaplet_process_shutdown(r);return qaplet_report(d,QAPLET_MEMORY_LIMIT);}
  if(writing && !owned)memcpy(data,input,n);
  qaplet_notification notification={0};pthread_mutex_lock(&r->mutex);io_operation *o=NULL;uint64_t index=0;qaplet_io_pool *p=r->io_pool;
  if(r->snapshot.lifecycle!=QAPLET_OPEN || r->loop_closed)code=QAPLET_BAD_STATE;
  else for(;index<r->m2_limits.operations;++index)if(!p->operations[index].active && p->operations[index].generation!=UINT64_MAX){o=&p->operations[index];break;}
  if(!code && !o)code=QAPLET_RESOURCE_LIMIT;
  int reserved=0;
  if(!code){code=qaplet_operation_reserve_locked(r,owned ? 0 : n);reserved=!code;}
  if(!code){
    uint64_t generation=o->generation+1;*o=(io_operation){.runtime=r,.endpoint=e,.native_endpoint=e,.standard=e->standard,.node_child_read=retry && IsWindows() && e->child,.standard_backend=endpoint_backend(e),.generation=generation,.data=data,.size=n,.writing=writing,.prepared=prepared,.enabled=enabled,.console_write=IsWindows() && e->terminal && writing,.state=QAPLET_IO_PENDING};
    if(!prepared)code=start_operation_helper_locked(r,o);
    if(!code){o->active=1;o->handoff=1;if(prepared)++e->prepared_writes;else e->pending=o;++e->handoffs;++p->snapshot.operations;p->snapshot.data_bytes+=n;peak(p->snapshot.operations,&r->io_operations_peak);peak(p->snapshot.data_bytes,&r->io_data_bytes_peak);++p->snapshot.pending_handoffs;increment(&p->snapshot.accepted);output->runtime_id=r->runtime_id;output->slot=index;output->generation=generation;qaplet_wake_locked(r);notification=qaplet_notify_prepare_locked(r);}
  }
  if(code && reserved)qaplet_operation_retire_locked(r,owned ? 0 : n);
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);if(code && !owned)qaplet_native_free(r,data,n);return qaplet_report(d,code);
}
qaplet_code qaplet_io_read(qaplet_runtime *r,const qaplet_io_endpoint *e,size_t n,qaplet_io_operation *o,qaplet_diagnostic *d){return submit(r,e,NULL,n,IO_SUBMIT_READ,o,NULL,d);}
qaplet_code qaplet_io_read_node(qaplet_runtime *r,const qaplet_io_endpoint *e,size_t n,qaplet_io_operation *o,int *retry){
  *retry=0;
  return submit(r,e,NULL,n,IO_SUBMIT_READ,o,retry,NULL);
}
qaplet_code qaplet_io_write(qaplet_runtime *r,const qaplet_io_endpoint *e,const void *p,size_t n,qaplet_io_operation *o,qaplet_diagnostic *d){return submit(r,e,p,n,IO_SUBMIT_WRITE,o,NULL,d);}
qaplet_code qaplet_io_write_owned(qaplet_runtime *r,const qaplet_io_endpoint *e,unsigned char *p,size_t n,int enabled,qaplet_io_operation *o){
  return submit(r,e,p,n,enabled ? IO_SUBMIT_OWNED_WRITE : IO_SUBMIT_HELD_OWNED_WRITE,o,NULL,NULL);
}
qaplet_code qaplet_io_prepare_standard_write(qaplet_runtime *r,const qaplet_io_endpoint *e,const void *p,size_t n,qaplet_io_operation *o){return submit(r,e,p,n,IO_SUBMIT_PREPARED_WRITE,o,NULL,NULL);}
static qaplet_code start_write(qaplet_runtime *r,const qaplet_io_operation *token,int prepared) {
  pthread_mutex_lock(&r->mutex);
  io_operation *o=operation_locked(r,token);
  qaplet_code code=QAPLET_OK;
  if(!o || !o->writing || o->prepared!=prepared)code=QAPLET_INVALID_HANDLE;
  else if(o->state==QAPLET_IO_PENDING){o->enabled=1;qaplet_wake_locked(r);}
  pthread_mutex_unlock(&r->mutex);
  return code;
}
qaplet_code qaplet_io_start_owned_write(qaplet_runtime *r,const qaplet_io_operation *token){return start_write(r,token,0);}
qaplet_code qaplet_io_start_standard_write(qaplet_runtime *r,const qaplet_io_operation *token){return start_write(r,token,1);}
static int prepared_ready(qaplet_runtime *r,io_operation *o) {
  io_endpoint *e=o->endpoint;
  return (!e->pending || e->pending==o) &&
    (e->ended || !operation_needs_helper(e) || o->helper || operation_helper_room(r,e) || !operation_helper_can_wait(r,e,0));
}
static int pending_issue(const io_operation *o) {
  return o->active && o->enabled && o->state==QAPLET_IO_PENDING && !o->physical;
}
static unsigned pump(qaplet_runtime *r,uint64_t *budget,const qaplet_io_operation *only) {
  unsigned progressed=0;pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  if(!only)sample_node_resize_locked(r);
  if(p && p->operations && r->snapshot.lifecycle==QAPLET_OPEN)for(uint64_t i=0;i<r->m2_limits.operations && *budget;++i){
    io_operation *o=&p->operations[(p->cursor+i)%r->m2_limits.operations];
    if(only && o!=operation_locked(r,only))continue;
    if(!pending_issue(o))continue;
    io_endpoint *e=o->endpoint;
    if(o->prepared){
      if(!prepared_ready(r,o))continue;
      if(e->ended){cancel_locked(r,o);progressed=1;continue;}
      if(!e->pending){
        if(operation_needs_helper(e) && !operation_helper_room(r,e)){
          o->state=QAPLET_IO_FAILED;o->code=QAPLET_RESOURCE_LIMIT;
          --e->prepared_writes;
          ++p->snapshot.retained_results;increment(&p->snapshot.completed);
          progressed=1;continue;
        }
        e->pending=o;
        if(start_operation_helper_locked(r,o)){complete_locked(r,o,0,p->snapshot.start_error,p->snapshot.start_error_domain,0);progressed=1;continue;}
      }
    }
    size_t n=o->size-(IsWindows() && e->terminal && o->writing ? o->input_consumed : o->length);
    if(n>r->m2_limits.io_block_bytes)n=r->m2_limits.io_block_bytes;
    if(n>*budget)n=*budget;
    if(e->regular){o->issued_size=n;o->physical=1;*budget-=n;progressed=1;pthread_cond_broadcast(&r->native_condition);continue;}
    if(IsWindows() && o->writing && n>e->write_chunk)n=e->write_chunk;
    if(IsWindows()){
      int64_t event=o->overlapped.hEvent;memset(&o->overlapped,0,sizeof(o->overlapped));o->overlapped.hEvent=event;
      if(!ResetEvent(event)){qaplet_control_failure_locked(r,EIO);break;}
      uint32_t got=0;int ok=o->writing ? WriteFile(e->handle,o->data+o->length,n,&got,&o->overlapped) : ReadFile(e->handle,o->data,n,&got,&o->overlapped);
      int error=ok ? 0 : GetLastError();o->issued_size=n;
      if(!ok && error==997){o->physical=1;*budget-=n;progressed=1;pthread_cond_broadcast(&r->native_condition);}
      else {complete_locked(r,o,got,error==109 && !o->writing ? 0 : error,QAPLET_ERROR_DOMAIN_WIN32,error==109 && !o->writing);*budget-=n;progressed=1;}
    } else {
      ssize_t got=o->writing ? qaplet_pipe_write(e->fd,o->data+o->length,n) : read(e->fd,o->data,n);
      int error=got<0 ? errno : 0;
      if(got<0 && (error==EAGAIN || error==EWOULDBLOCK || error==EINTR))continue;
      complete_locked(r,o,got>0 ? got : 0,error,QAPLET_ERROR_DOMAIN_ERRNO,!o->writing && got==0);
      if(got>0)*budget-=got;progressed=1;
    }
  }
  if(!only && p && r->m2_limits.operations)p->cursor=(p->cursor+1)%r->m2_limits.operations;
  qaplet_notification notification=progressed ? qaplet_notify_prepare_locked(r) : (qaplet_notification){0};
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return progressed;
}
unsigned qaplet_io_pump(qaplet_runtime *r,uint64_t *budget){return pump(r,budget,NULL);}
void qaplet_io_pump_owned_write(qaplet_runtime *r,const qaplet_io_operation *token,uint64_t *budget){
  pump(r,budget,token);
}
qaplet_code qaplet_io_finish_owned_write(qaplet_runtime *r,const qaplet_io_operation *token){
  for(;;){
    qaplet_code code=qaplet_execution_check(r);if(code)return code;
    qaplet_io_collect(r);
    uint64_t budget=r->m2_limits.pump_io_bytes;pump(r,&budget,token);
    pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,token);
    if(!o || !o->writing){pthread_mutex_unlock(&r->mutex);return QAPLET_INVALID_HANDLE;}
    if(o->state!=QAPLET_IO_PENDING && !o->physical && !o->helper){
      /* This token belongs to WarningHost, never the JS completion bridge.
       * Logical handoff does not release a still-owned helper or its data. */
      if(o->handoff==1){o->handoff=0;--r->io_pool->snapshot.pending_handoffs;--o->endpoint->handoffs;o->endpoint=NULL;}
      code=o->code;pthread_mutex_unlock(&r->mutex);return code;
    }
    if(r->cleanup_reason){code=r->cleanup_reason;pthread_mutex_unlock(&r->mutex);return code;}
    uint64_t before;
    if(!qaplet_clock_locked(r,&before)){pthread_mutex_unlock(&r->mutex);return QAPLET_CONTROL_FAILURE;}
    increment(&r->wait_calls);
    int error=0;
    if(!IsWindows() && o->state==QAPLET_IO_PENDING && !o->physical && !o->native_endpoint->regular){
      struct pollfd fd={o->native_endpoint->fd,POLLOUT,0};
      pthread_mutex_unlock(&r->mutex);int ready=poll(&fd,1,10);error=ready<0 && errno!=EINTR ? errno : 0;pthread_mutex_lock(&r->mutex);
    }else{
      uint64_t until=before>UINT64_MAX-10000000 ? UINT64_MAX : before+10000000;
      struct timespec deadline={until/1000000000,until%1000000000};
      error=pthread_cond_timedwait(&r->native_condition,&r->mutex,&deadline);
      if(error==ETIMEDOUT || error==EINTR)error=0;
    }
    if(error)qaplet_control_failure_locked(r,error);
    pthread_mutex_unlock(&r->mutex);
  }
}
struct pollfd *qaplet_io_poll_locked(qaplet_runtime *r,nfds_t *count) {
  qaplet_io_pool *p=r->io_pool;if(!p){*count=0;return NULL;}
  struct pollfd *fds=p->pollfds;*count=1;fds[0]=(struct pollfd){r->wake_fd[0],POLLIN,0};
  if(!IsWindows())for(uint64_t i=0;i<r->m2_limits.native_handles;++i){io_endpoint *e=&p->endpoints[i];
    if(e->active && !e->regular && !e->ended && e->pending && pending_issue(e->pending))fds[(*count)++]=(struct pollfd){e->fd,e->writing ? POLLOUT : POLLIN,0};
  }
  return fds;
}
int qaplet_io_ready_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];if(o->active && o->handoff==1 && o->state!=QAPLET_IO_PENDING && !o->physical)return 1;}
  if(p)for(uint64_t i=0;i<r->m2_limits.native_handles;++i)
    if(p->endpoints[i].active && (p->endpoints[i].resize_pending || p->endpoints[i].node_resize_pending))return 1;
  return r->io_js_control_ready!=0;
}
int qaplet_io_issuable_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];
    if(pending_issue(o) &&
       (o->helper || (o->prepared && !o->endpoint->pending && prepared_ready(r,o))))return 1;
  }return 0;
}
int qaplet_io_cancel_retry_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){
    io_operation *o=&p->operations[i];
    if(!o->active)continue;
    if(o->state==QAPLET_IO_CANCELLED && o->physical && o->native_endpoint->sync_pipe && !o->sync_cancel_sent)return 1;
    /* The exit wake may precede a successful tryjoin. Recheck boundedly
     * even when there are no more pending Win32 reads to wake the owner. */
    if(r->node_enabled && o->helper && o->exited && !o->join_attempted &&
       (o->standard || operation_retiring_node_child_read(o)))return 1;
  }
  return 0;
}
int qaplet_io_referenced_locked(qaplet_runtime *r) {
  qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];
    if(o->active && o->handoff && (o->prepared || o->endpoint->referenced) && (o->state==QAPLET_IO_PENDING || !o->physical))return 1;}
  if(p)for(uint64_t i=0;i<r->m2_limits.native_handles;++i)if(p->endpoints[i].active && p->endpoints[i].resize_watch && p->endpoints[i].referenced)return 1;
  return r->io_js_control_refs!=0;
}
unsigned qaplet_io_handoff(qaplet_runtime *r,uint64_t max) {
  unsigned count=0;pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations && count<max;++i){io_operation *o=&p->operations[i];
    if(!o->active || o->handoff!=1 || o->state==QAPLET_IO_PENDING || o->physical)continue;
    if(r->io_js_deliver){
      qaplet_io_operation token={sizeof(token),QAPLET_ABI_VERSION,r->runtime_id,i,o->generation};
      pthread_mutex_unlock(&r->mutex);int js=r->io_js_deliver(r,&token);pthread_mutex_lock(&r->mutex);
      if(js<0)break;
      if(js){o->handoff=2;++count;continue;}
    }
    if(r->execution_active && qaplet_execution_dispatch_locked(r))break;
    o->handoff=0;--p->snapshot.pending_handoffs;--o->endpoint->handoffs;o->endpoint=NULL;++count;
    if(o->released && !o->helper)retire_operation_locked(r,o);
  }
  pthread_mutex_unlock(&r->mutex);
  while(count<max && r->io_js_control_ready && r->io_js_control_deliver){int delivered=r->io_js_control_deliver(r);if(delivered<=0)break;++count;}
  pthread_mutex_lock(&r->mutex);
  if(p)for(uint64_t i=0;i<r->m2_limits.native_handles && count<max;++i){io_endpoint *e=&p->endpoints[i];
    if(!e->active || !e->resize_pending || !e->resize_watch)continue;
    qaplet_io_endpoint token={sizeof(token),QAPLET_ABI_VERSION,r->runtime_id,i,e->generation};
    terminal_size_locked(e,&e->tty_status);qaplet_tty_status status=e->tty_status;
    if(status.revision!=UINT64_MAX)++status.revision;
    e->resize_pending=0;e->tty_status.revision=status.revision;
    int delivered=0;
    if(r->tty_js_deliver){pthread_mutex_unlock(&r->mutex);delivered=r->tty_js_deliver(r,&token,&status,0);pthread_mutex_lock(&r->mutex);}
    if(delivered<0){if(e->resize_watch)e->resize_pending=1;break;}
    if(!delivered && r->execution_active && qaplet_execution_dispatch_locked(r)){e->resize_pending=1;break;}
    ++count;
  }
  if(p && p->node_resize_watches && r->tty_js_deliver)
    for(uint64_t i=0;i<r->m2_limits.native_handles && count<max;++i){
      io_endpoint *e=&p->endpoints[i];
      if(!e->node_resize_pending)continue;
      qaplet_io_endpoint token={sizeof(token),QAPLET_ABI_VERSION,r->runtime_id,i,e->generation};
      qaplet_tty_status status=e->node_size;
      e->node_resize_pending=0;
      pthread_mutex_unlock(&r->mutex);
      int delivered=r->tty_js_deliver(r,&token,&status,1);
      pthread_mutex_lock(&r->mutex);
      if(delivered<0){if(e->node_resize_watch)e->node_resize_pending=1;break;}
      ++count;
    }
  pthread_mutex_unlock(&r->mutex);
  return count;
}
void qaplet_io_js_checkpoint(qaplet_runtime *r) {
  pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];
    if(!o->active || o->handoff!=2)continue;
    o->handoff=0;--p->snapshot.pending_handoffs;--o->endpoint->handoffs;o->endpoint=NULL;
    if(o->released && !o->helper)retire_operation_locked(r,o);
  }
  pthread_mutex_unlock(&r->mutex);
}
void qaplet_io_collect(qaplet_runtime *r) {
  pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  if(p && p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];if(!o->active)continue;
    if(o->state==QAPLET_IO_CANCELLED && o->physical && o->native_endpoint->sync_pipe)cancel_native_locked(r,o);
    if(IsWindows() && !o->native_endpoint->terminal && !o->native_endpoint->regular && o->physical && o->exited){
      cancel_native_locked(r,o);
      /* Only a signalled native completion proves the kernel stopped using
       * OVERLAPPED/data. A failed or incomplete check retains ownership. */
      uint32_t waited=WaitForSingleObject(o->overlapped.hEvent,0);
      if(waited==0){uint32_t n=0;int ok=GetOverlappedResult(o->endpoint->handle,&o->overlapped,&n,false),error=ok ? 0 : GetLastError();
        if(ok || error!=996)complete_locked(r,o,n,error==109 && !o->writing ? 0 : error,QAPLET_ERROR_DOMAIN_WIN32,error==109 && !o->writing);
      }else if(waited!=258)cleanup_locked(r,GetLastError(),QAPLET_ERROR_DOMAIN_WIN32);
    }
    /* A retained child reader may outlive the logical endpoint slot. Its
     * immutable route still selects the ordinary join after slot reuse. */
    if(o->helper && (o->node_child_read || !o->native_endpoint->terminal) && o->exited && !o->join_attempted){
      o->join_attempted=1;pthread_mutex_unlock(&r->mutex);int error=pthread_tryjoin_np(o->thread,NULL);pthread_mutex_lock(&r->mutex);
      if(error==EBUSY)o->join_attempted=0;
      else if(error)cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_ERRNO);
      else {o->helper=0;--r->native_retained;if(IsWindows())--r->native_handles;--r->helper_threads;r->helper_stack_bytes-=r->m2_limits.helper_stack_bytes;--p->snapshot.helper_threads;p->snapshot.helper_stack_bytes-=r->m2_limits.helper_stack_bytes;}
    }
    if(!o->helper && !o->physical)handle_closed_locked(r,&o->overlapped.hEvent);
    if((o->released || p->closing) && !o->physical && !o->helper && !o->handoff)retire_operation_locked(r,o);
  }
  if(p)for(uint64_t i=0;i<r->m2_limits.native_handles;++i){io_endpoint *e=&p->endpoints[i];
    if(e->active && e->ended && !e->pending){close_endpoint_locked(r,e);if(!e->lease_active && (e->detached || p->closing) && !e->handoffs){e->active=0;--p->snapshot.endpoints;--r->reactor_registrations;}}
  }
  if(p && p->terminal_joiner_active && p->terminal_joiner_exited && !p->terminal_joiner_joining){
    p->terminal_joiner_joining=1;pthread_mutex_unlock(&r->mutex);int error=pthread_tryjoin_np(p->terminal_joiner,NULL);pthread_mutex_lock(&r->mutex);
    if(error==EBUSY)p->terminal_joiner_joining=0;
    else if(error)cleanup_locked(r,error,QAPLET_ERROR_DOMAIN_ERRNO);
    else {p->terminal_joiner_active=0;--r->native_retained;--r->native_handles;--r->helper_threads;r->helper_stack_bytes-=r->m2_limits.helper_stack_bytes;--p->snapshot.helper_threads;p->snapshot.helper_stack_bytes-=r->m2_limits.helper_stack_bytes;}
  }
  if(p && p->closing && !p->snapshot.endpoints && !p->snapshot.operations && !p->snapshot.helper_threads){
    free_locked(r,p->endpoints,p->endpoint_bytes);free_locked(r,p->operations,p->operation_bytes);free_locked(r,p->pollfds,p->poll_bytes);free_locked(r,p,sizeof(*p));r->io_pool=NULL;--r->native_retained;
  }
  if(r->loop_closed && !r->native_retained && !r->notify_inflight && !r->native_handles && !r->native_uncertain_handles)r->native_state=QAPLET_NATIVE_QUIESCENT;
  pthread_mutex_unlock(&r->mutex);
}
void qaplet_io_shutdown(qaplet_runtime *r,int closing) {
  qaplet_js_io_shutdown(r);
  pthread_mutex_lock(&r->mutex);qaplet_io_pool *p=r->io_pool;
  if(p){
    if(closing)p->closing=1;
    if(p->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){io_operation *o=&p->operations[i];if(!o->active)continue;
      cancel_locked(r,o);if(closing)o->released=1;
      if(o->handoff){o->handoff=0;--p->snapshot.pending_handoffs;--o->endpoint->handoffs;/* Keep endpoint pointer for physical completion. */}
    }
    for(uint64_t i=0;i<r->m2_limits.native_handles;++i)if(p->endpoints[i].active)close_endpoint_locked(r,&p->endpoints[i]);
    pthread_cond_broadcast(&r->native_condition);
  }
  pthread_mutex_unlock(&r->mutex);qaplet_io_collect(r);
}
static qaplet_code endpoint_control(qaplet_runtime *r,const qaplet_io_endpoint *t,int finish,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,t);
  if(r->snapshot.lifecycle==QAPLET_CLOSED)code=QAPLET_INVALID_HANDLE;else if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!e)code=QAPLET_INVALID_HANDLE;
  else if(finish && !e->writing)code=QAPLET_BAD_STATE;
  else {
    e->finishing=1;
    if(!finish){
      if(e->pending)cancel_locked(r,e->pending);
      if(e->prepared_writes && r->io_pool->operations)for(uint64_t i=0;i<r->m2_limits.operations;++i){
        io_operation *o=&r->io_pool->operations[i];
        if(o->active && o->prepared && o->endpoint==e)cancel_locked(r,o);
      }
    }
    if((!e->pending && !e->prepared_writes) || !finish)close_endpoint_locked(r,e);
    qaplet_wake_locked(r);
  }
  pthread_mutex_unlock(&r->mutex);qaplet_io_collect(r);return qaplet_report(d,code);
}
qaplet_code qaplet_io_finish(qaplet_runtime *r,const qaplet_io_endpoint *e,qaplet_diagnostic *d){return endpoint_control(r,e,1,d);}
qaplet_code qaplet_io_close(qaplet_runtime *r,const qaplet_io_endpoint *e,qaplet_diagnostic *d){return endpoint_control(r,e,0,d);}
qaplet_code qaplet_io_set_ref(qaplet_runtime *r,const qaplet_io_endpoint *t,uint32_t referenced,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));
  if(!code && referenced>1)code=QAPLET_INVALID_ARGUMENT;if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(r->snapshot.lifecycle!=QAPLET_OPEN)code=QAPLET_BAD_STATE;else if(!e)code=QAPLET_INVALID_HANDLE;else e->referenced=referenced;
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_get_io_endpoint_status(qaplet_runtime *r,const qaplet_io_endpoint *t,qaplet_io_endpoint_status *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code)code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_endpoint *e=endpoint_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(r->snapshot.lifecycle==QAPLET_CLOSED || !e)code=QAPLET_INVALID_HANDLE;
  else {qaplet_io_endpoint_status value={sizeof(value),QAPLET_ABI_VERSION,e->writing,e->ended,e->referenced,(e->pending && e->pending->physical) || (e->ended && e->lease_active),e->handoffs};memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_io_cancel(qaplet_runtime *r,const qaplet_io_operation *t,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  qaplet_notification notification={0};pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!o)code=QAPLET_INVALID_HANDLE;else if(o->state==QAPLET_IO_CANCELLED)code=QAPLET_OK;else if(o->state!=QAPLET_IO_PENDING)code=QAPLET_ALREADY_COMPLETED;
  else {cancel_locked(r,o);qaplet_wake_locked(r);notification=qaplet_notify_prepare_locked(r);}
  pthread_mutex_unlock(&r->mutex);qaplet_notify_dispatch(r,notification);return qaplet_report(d,code);
}
qaplet_code qaplet_get_io_status(qaplet_runtime *r,const qaplet_io_operation *t,qaplet_io_status *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code)code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!o)code=QAPLET_INVALID_HANDLE;
  else {qaplet_io_status value={sizeof(value),QAPLET_ABI_VERSION,o->state,o->code,o->error_domain,o->error,o->length,o->eof,o->physical,o->handoff,o->helper};memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_get_tty_write_status(qaplet_runtime *r,const qaplet_io_operation *token,qaplet_tty_write_status *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(token,sizeof(*token));if(!code)code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,token);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!o)code=QAPLET_INVALID_HANDLE;else if(!o->console_write)code=QAPLET_UNSUPPORTED;
  else {qaplet_tty_write_status value={sizeof(value),QAPLET_ABI_VERSION,o->length,o->native_utf16_units,o->partial_scalar,o->physical};memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_io_copy_result(qaplet_runtime *r,const qaplet_io_operation *t,qaplet_io_result *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code)code=qaplet_check_structure(out,sizeof(*out));if(!code && ((!out->buffer && out->capacity) || out->reserved))code=QAPLET_INVALID_ARGUMENT;if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!o)code=QAPLET_INVALID_HANDLE;else if(o->state==QAPLET_IO_PENDING)code=QAPLET_BAD_STATE;else if(o->physical)code=QAPLET_BUSY;
  else {out->state=o->state;out->code=o->code;out->error_domain=o->error_domain;out->error=o->error;out->length=o->length;out->eof=o->eof;
    if(!o->writing){if(o->length>out->capacity)code=QAPLET_BUFFER_TOO_SMALL;else if(o->length)memcpy(out->buffer,o->data,o->length);}}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_io_release(qaplet_runtime *r,const qaplet_io_operation *t,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(t,sizeof(*t));if(!code)code=qaplet_resource_owner(r);if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);io_operation *o=operation_locked(r,t);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;else if(!o)code=QAPLET_INVALID_HANDLE;else if(o->state==QAPLET_IO_PENDING)code=QAPLET_BAD_STATE;else {o->released=1;if(!o->physical && !o->helper && !o->handoff)retire_operation_locked(r,o);}
  pthread_mutex_unlock(&r->mutex);qaplet_io_collect(r);return qaplet_report(d,code);
}
qaplet_code qaplet_get_io_snapshot(qaplet_runtime *r,qaplet_io_snapshot *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;
  else {qaplet_io_snapshot value=QAPLET_IO_SNAPSHOT_INIT;if(r->io_pool)value=r->io_pool->snapshot;value.pending_handoffs+=r->io_js_control_handoffs;value.shared_operations=r->operations_current;value.shared_operations_peak=r->operations_peak;value.shared_data_bytes=r->operation_data_current;value.shared_data_bytes_peak=r->operation_data_peak;memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);}
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
qaplet_code qaplet_get_resource_snapshot(qaplet_runtime *r,qaplet_resource_snapshot *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;
  code=qaplet_check_structure(out,sizeof(*out));if(!code && !r)code=QAPLET_INVALID_ARGUMENT;if(code)return qaplet_report(d,code);
  pthread_mutex_lock(&r->mutex);
  if(!r->m2_enabled)code=QAPLET_UNSUPPORTED;
  else {
    qaplet_resource_snapshot value=QAPLET_RESOURCE_SNAPSHOT_INIT;
    value.operations=r->operations_current;value.operations_peak=r->operations_peak;
    value.operation_data_bytes=r->operation_data_current;value.operation_data_bytes_peak=r->operation_data_peak;
    if(r->io_pool){value.io_endpoints=r->io_pool->snapshot.endpoints;value.io_operations=r->io_pool->snapshot.operations;value.io_data_bytes=r->io_pool->snapshot.data_bytes;}
    value.io_endpoints_peak=r->io_endpoints_peak;value.io_operations_peak=r->io_operations_peak;value.io_data_bytes_peak=r->io_data_bytes_peak;
    value.helper_threads=r->helper_threads;value.helper_threads_peak=r->helper_threads_peak;
    value.helper_stack_bytes=r->helper_stack_bytes;value.helper_stack_bytes_peak=r->helper_stack_bytes_peak;
    memcpy((char *)out+8,(char *)&value+8,sizeof(value)-8);
  }
  pthread_mutex_unlock(&r->mutex);return qaplet_report(d,code);
}
