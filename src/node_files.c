/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_files.h"
#include "node_resources.h"
#include "node_files_source.h"
#include "node_module_store.h"
#include "node_os_error.h"
#include "node_stream.h"
#include "pipe_write.h"
#include <stdatomic.h>
#include <dirent.h>
#include <limits.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <time.h>
/* Locked Cosmopolitan dispatch ABIs. Numeric Linux and Darwin flags
 * keep kernel semantics; the Windows dispatch still owns its fd table. */
extern int __sys_openat(int,const char *,int,unsigned);
extern int sys_open_nt(int,const char *,uint32_t,int32_t);

/* Private protocol; mirrored by the provider constants in node_files.js. */
enum file_operation {FILE_OPEN=0,FILE_READ=1,FILE_WRITE=2,FILE_CLOSE=3,
  FILE_VALIDATE_FLAGS=4,FILE_REMAINING=5,FILE_VALIDATE_PATH=6,FILE_IS_NATIVE_ERROR=7,
  FILE_OPEN_ASYNC=8,FILE_READ_ASYNC=9,FILE_WRITE_ASYNC=10,FILE_CLOSE_ASYNC=11,FILE_STAT_ASYNC=12,
  FILE_WHOLE_READ=13,FILE_WHOLE_WRITE=14,FILE_CANCEL=15,
  FILE_STAT=16,FILE_LSTAT=17,FILE_MKDIR=18,FILE_RENAME=19,FILE_UNLINK=20,FILE_ACCESS=21,FILE_EXISTS=22,
  FILE_READDIR=23,FILE_MKDIR_RECURSIVE=24,FILE_RM=25,FILE_REALPATH=26,FILE_METADATA_ASYNC=27,
  FILE_STREAM_READ=28,FILE_STREAM_WRITE=29,FILE_STREAM_CLOSE=30,
  FILE_IS_RESOURCE=31,FILE_RESOURCE_READ=32,FILE_RESOURCE_LIST=33,FILE_RESOURCE_STAT=34,FILE_RESOURCE_EXISTS=35,FILE_RESOURCE_OPEN=36,
  FILE_FSYNC=37,FILE_FSYNC_ASYNC=38};
typedef struct {
  uint32_t windows_error;
  int32_t ntstatus;
  int observed,windows_access_denied;
} file_error_origin;
#define FILE_ERROR_ADAPTER ((file_error_origin){0})
#define FILE_ERROR_NATIVE ((file_error_origin){.observed=1})
enum windows_flags {NODE_RDONLY=0,NODE_WRONLY=1,NODE_RDWR=2,NODE_ACCESS=3,
  NODE_APPEND=8,NODE_CREAT=256,NODE_TRUNC=512,NODE_EXCL=1024,NODE_FILEMAP=0x20000000,NODE_TEMPORARY=0x40,
  NODE_SHORT_LIVED=0x1000,NODE_SEQUENTIAL=0x20,NODE_RANDOM=0x10,
  NODE_EXISTING_READ=0x40000000, /* internal route for the zero-valued access mode */
  NODE_PUBLIC_WINDOWS=NODE_FILEMAP|NODE_TEMPORARY|NODE_SHORT_LIVED|NODE_SEQUENTIAL|NODE_RANDOM};
typedef struct file_record {
  struct file_record *next;
  int token,fd,uncertain,streaming,closing,opening,physically_closed;
  unsigned pending;
  /* Extension handles never enter the CRT fd table or escape this owner. */
  uint32_t windows_flags;int held_handles,reserved_handles,directory,view_uncertain,section_uncertain,handle_uncertain;
  int64_t handle,section,cursor,size;
  void *view;size_t view_bytes;
  const void *resource;  /* immutable, borrowed from the bound provider */
  JSValue stream_close_callback;
  int close_error;
  file_error_origin close_origin;
} file_record;
typedef struct {file_record *head;uint64_t count,waiting_closes;int released;} node_files;
/* Tokens are issued once in the process lifetime, never host descriptor values.
 * Exhaustion refuses admission before the open (and possible truncation). */
static _Atomic uint64_t next_token=3;
static int issue(void){uint64_t n=atomic_load(&next_token);while(n<=INT_MAX){if(atomic_compare_exchange_weak(&next_token,&n,n+1))return n;}return -1;}
static JSValue bad(JSContext *c,const char *code,int range){
  if(range)JS_ThrowRangeError(c,"File argument out of range");else JS_ThrowTypeError(c,"Invalid file argument");
  JSValue e=JS_GetException(c);if(JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,code),JS_PROP_C_W_E)<0){JS_FreeValue(c,e);return JS_EXCEPTION;}return JS_Throw(c,e);
}
void qaplet_record_node_file_error(qaplet_runtime *r,int error,uint32_t windows_error,int32_t ntstatus){
  pthread_mutex_lock(&r->mutex);
  r->node_os_file_error=error;
  r->node_os_file_windows_error=windows_error;
  r->node_os_file_ntstatus=ntstatus;
  pthread_mutex_unlock(&r->mutex);
}
static JSValue file_os_error(JSContext *c,int error,const char *syscall,JSValueConst path,JSValueConst dest,file_error_origin origin){
  qaplet_runtime *r=JS_GetContextOpaque(c);const char *name="UNKNOWN";int number=-error;
  qaplet_node_os_identity(error,origin.windows_access_denied,&name,&number);
  if(origin.observed)qaplet_record_node_file_error(r,error,origin.windows_error,origin.ntstatus);
  JSValue e=JS_NewError(c);if(JS_IsException(e))return e;
  JS_DefinePropertyValueStr(c,e,"message",JS_NewString(c,"File operation failed"),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,name),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"syscall",JS_NewString(c,syscall),JS_PROP_C_W_E);
  if(!JS_IsUndefined(path))JS_DefinePropertyValueStr(c,e,"path",JS_DupValue(c,path),JS_PROP_C_W_E);
  if(!JS_IsUndefined(dest))JS_DefinePropertyValueStr(c,e,"dest",JS_DupValue(c,dest),JS_PROP_C_W_E);
  return JS_Throw(c,e);
}
static JSValue os_error(JSContext *c,int error,const char *syscall,JSValueConst path,file_error_origin origin){
  return file_os_error(c,error,syscall,path,JS_UNDEFINED,origin);
}
static int active(qaplet_runtime *r){if(!qaplet_execution_check(r))return 1;JS_ThrowInternalError(r->context,"Runtime execution has terminated");return 0;}
static file_record *find(node_files *s,int token){for(file_record *f=s->head;f;f=f->next)if(f->token==token && !f->opening && !f->closing && (f->pending || !f->uncertain))return f;return NULL;}
/* Windows values are from the fixed original Node v24.21.0 fs.constants
 * and deps/uv/include/uv/win.h, not Cosmopolitan's O_* namespace. */
static int numeric_flags(JSContext *c,int value,int *out){
  if(!IsWindows()){*out=value;return 0;}
  /* Internal libuv-only modes have no declared implementation here.
   * Node/libuv ignores other bits; never forward them into Cosmo's namespace.
   * Invalid access wins over extension bits in libuv's native open switch. */
  const uint32_t extensions=0x1e000000u;
  uint32_t bits=(uint32_t)value;
  if((bits&NODE_ACCESS)!=NODE_ACCESS && (bits&extensions)){bad(c,"ERR_QAPLET_UNSUPPORTED",0);return -1;}
  int native=bits&NODE_ACCESS;
  if(bits&NODE_APPEND)native|=O_APPEND;
  if(bits&NODE_CREAT)native|=O_CREAT;
  if(bits&NODE_TRUNC)native|=O_TRUNC;
  if(bits&NODE_EXCL)native|=O_EXCL;
  *out=native;return 0;
}
static int open_file(const char *path,int flags,unsigned mode,int numeric,file_error_origin *native_error){
  *native_error=FILE_ERROR_NATIVE;
  if(numeric && IsXnu()){
    /* libuv passes numeric flags directly in the host namespace. Cosmo's
     * open() would reinterpret them, so add XNU's O_CLOEXEC (sys/fcntl.h)
     * and use the native openat dispatch with Cosmo's host AT_FDCWD. */
    const int xnu_cloexec=0x01000000;
    return __sys_openat(AT_FDCWD,path,flags|xnu_cloexec,mode);
  }
  flags|=O_CLOEXEC;
  if(numeric && IsWindows()){
    /* libuv uses TRUNCATE_EXISTING without Cosmo's CREATE_ALWAYS fallback.
     * Windows rejects that disposition. This is an adapter refusal, not an
     * observed OS error; all ordinary admission has already completed. */
    if((flags&O_ACCMODE)==O_ACCMODE || ((flags&O_TRUNC)&&!(flags&O_CREAT))){*native_error=FILE_ERROR_ADAPTER;errno=EINVAL;return -1;}
    if(!(flags&O_CREAT))flags&=~O_EXCL;
    /* Node RDONLY|APPEND grants READ_DATA plus APPEND_DATA. Cosmo's RDWR
     * with O_APPEND requests the same append-only write permission. */
    if((flags&O_ACCMODE)==O_RDONLY && (flags&O_APPEND))flags=(flags&~O_ACCMODE)|O_RDWR;
    if((flags&O_ACCMODE)==O_RDONLY && (flags&O_TRUNC))return sys_open_nt(AT_FDCWD,path,flags,mode);
  }
  /* Preserve the actual Linux kernel numeric namespace, including ignored
   * bits and read-only truncation. The public libc adds rejection policies
   * and its own O_UNLINK extension; neither belongs to Node numeric flags. */
  if(numeric && IsLinux())return __sys_openat(AT_FDCWD,path,flags,mode);
  return open(path,flags,mode);
}
static int flags(JSContext *c,JSValueConst value,int *out){
  if(JS_IsNull(value)||JS_IsUndefined(value)){*out=O_RDONLY;return 0;}
  if(JS_IsNumber(value)){double n;if(JS_ToFloat64(c,&n,value))return -1;if(n!=n||n<INT_MIN||n>INT_MAX || (double)(int)n!=n){bad(c,"ERR_OUT_OF_RANGE",1);return -1;}return numeric_flags(c,(int)n,out);}
  if(!JS_IsString(value)){bad(c,"ERR_INVALID_ARG_VALUE",0);return -1;}
  size_t bytes;const char *text=JS_ToCStringLen(c,&bytes,value);if(!text)return -1;
  if(memchr(text,0,bytes)){JS_FreeCString(c,text);bad(c,"ERR_INVALID_ARG_VALUE",0);return -1;}
  struct {const char *text;int flags;} known[]={
    {"r",O_RDONLY},{"r+",O_RDWR},{"rs",O_RDONLY|O_SYNC},{"sr",O_RDONLY|O_SYNC},{"rs+",O_RDWR|O_SYNC},{"sr+",O_RDWR|O_SYNC},
    {"w",O_WRONLY|O_CREAT|O_TRUNC},{"wx",O_WRONLY|O_CREAT|O_TRUNC|O_EXCL},{"xw",O_WRONLY|O_CREAT|O_TRUNC|O_EXCL},
    {"w+",O_RDWR|O_CREAT|O_TRUNC},{"wx+",O_RDWR|O_CREAT|O_TRUNC|O_EXCL},{"xw+",O_RDWR|O_CREAT|O_TRUNC|O_EXCL},
    {"a",O_WRONLY|O_CREAT|O_APPEND},{"ax",O_WRONLY|O_CREAT|O_APPEND|O_EXCL},{"xa",O_WRONLY|O_CREAT|O_APPEND|O_EXCL},
    {"a+",O_RDWR|O_CREAT|O_APPEND},{"ax+",O_RDWR|O_CREAT|O_APPEND|O_EXCL},{"xa+",O_RDWR|O_CREAT|O_APPEND|O_EXCL},
    {"as",O_WRONLY|O_CREAT|O_APPEND|O_SYNC},{"sa",O_WRONLY|O_CREAT|O_APPEND|O_SYNC},{"as+",O_RDWR|O_CREAT|O_APPEND|O_SYNC},{"sa+",O_RDWR|O_CREAT|O_APPEND|O_SYNC}};
  int found=0;for(size_t i=0;i<sizeof(known)/sizeof(*known);++i)if(!strcmp(text,known[i].text)){*out=known[i].flags;found=1;break;}
  JS_FreeCString(c,text);if(!found){bad(c,"ERR_INVALID_ARG_VALUE",0);return -1;}return 0;
}
#include "node_files_windows.inc"
#include "node_file_metadata.inc"
#include "node_file_directory.inc"
#include "node_file_realpath.inc"
#include "node_file_remove.inc"
static void unlink_record(qaplet_runtime *r,file_record *f){node_files *s=r->node_files_state;file_record **link=&s->head;while(*link!=f)link=&(*link)->next;*link=f->next;--s->count;pthread_mutex_lock(&r->mutex);--r->node_files_current;pthread_mutex_unlock(&r->mutex);qaplet_native_free(r,f,sizeof(*f));if(s->released && !s->head){r->node_files_state=NULL;qaplet_native_free(r,s,sizeof(*s));}}
/* A failed close revokes authority but cannot prove physical retirement. Keep
 * the record and both finite resource responsibilities; never retry the raw fd. */
static int close_physical(qaplet_runtime *r,file_record *f,file_error_origin *native){
  if(f->physically_closed)return 0;
  f->physically_closed=1;
  int error=0,uncertain=0,held=f->held_handles;
  if(f->windows_flags){
    if(f->section && !f->section_uncertain){if(!windows_close_handle(f->section)){error=windows_error(native);++uncertain;f->section_uncertain=1;}else f->section=0;}
    if(f->handle!=-1 && !f->handle_uncertain){if(!windows_close_handle(f->handle)){if(!error)error=windows_error(native);++uncertain;f->handle_uncertain=1;}else f->handle=-1;}
    f->held_handles=0;
  }else if(f->fd>=0){int old=f->fd;f->fd=-1;if(close(old)){error=errno;if(native)*native=windows_error_source(error,*native);++uncertain;}}
  pthread_mutex_lock(&r->mutex);r->native_handles-=held;
  r->native_reserved_handles-=f->reserved_handles;f->reserved_handles=0;
  if(uncertain){f->uncertain=1;r->native_uncertain_handles+=uncertain;}
  if(error && !r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}
  pthread_mutex_unlock(&r->mutex);
  return error;
}
static int close_record(qaplet_runtime *r,file_record *f,file_error_origin *native){
  f->closing=1;
  if(f->pending)return 0;
  f->token=0;
  int error=close_physical(r,f,native);
  if(!f->uncertain)unlink_record(r,f);
  return error;
}

static void retire_file_request(qaplet_runtime *r,file_record *file){
  if(!--file->pending && file->closing && JS_IsUndefined(file->stream_close_callback))
    close_record(r,file,NULL);
}
typedef struct {
  file_record *file;
  int flags,numeric,failed,error;
  int resource;
  file_error_origin origin;
  unsigned mode;
} file_open_request;

static void physical_path(char *path,size_t length){
  if(!IsWindows())return;
  for(size_t i=0;i<length;++i)if(path[i]=='\\')path[i]='/';
  if(length>=3 && path[1]==':' && path[2]=='/'){path[1]=path[0];path[0]='/';}
}

static qaplet_code reserve_file(qaplet_runtime *r,file_open_request *request,uint32_t windows_flags,size_t extra,int asynchronous){
  node_files *s=r->node_files_state;
  /* Cosmo 5.1.0 open-nt.c can restrict ReadData on an existing file that
   * appears between its attribute check and OPEN_EXISTING. Use the same
   * non-inheritable native reader for sync, worker and whole-file reads. */
  if(!request->resource && IsWindows() && !windows_flags && (request->flags&~O_SYNC)==O_RDONLY)
    windows_flags=NODE_EXISTING_READ;
  unsigned handles=request->resource ? 0 : (windows_flags&(NODE_TEMPORARY|NODE_FILEMAP))==(NODE_TEMPORARY|NODE_FILEMAP) ? 2 : 1;
  pthread_mutex_lock(&r->mutex);
  qaplet_code code=QAPLET_OK;
  if(r->node_files_current>=r->node_resource_limits.file_descriptors || !qaplet_native_handles_room_locked(r,handles) ||
     sizeof(file_record)+extra>r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes)code=QAPLET_RESOURCE_LIMIT;
  if(!code && !asynchronous)code=qaplet_operation_reserve_locked(r,0);
  file_record *file=code ? NULL : qaplet_native_alloc_locked(r,sizeof(*file));
  if(!code && !file){if(!asynchronous)qaplet_operation_retire_locked(r,0);code=QAPLET_MEMORY_LIMIT;}
  int token=code ? -1 : issue();
  if(!code && token<0){if(!asynchronous)qaplet_operation_retire_locked(r,0);code=QAPLET_RESOURCE_LIMIT;}
  if(!code){
    r->native_reserved_handles+=handles;
    ++r->node_files_current;
    if(r->node_files_current>r->node_files_peak)r->node_files_peak=r->node_files_current;
    ++s->count;
    *file=(file_record){.next=s->head,.token=token,.fd=-1,.handle=-1,.windows_flags=windows_flags,
      .reserved_handles=handles,.opening=asynchronous,.stream_close_callback=JS_UNDEFINED};
    s->head=request->file=file;
  }
  pthread_mutex_unlock(&r->mutex);
  if(code && file)qaplet_native_free(r,file,sizeof(*file));
  return code;
}

static void execute_open(qaplet_runtime *r,file_open_request *request,char *path,size_t length){
  file_record *file=request->file;
  physical_path(path,length);
  file_error_origin origin=FILE_ERROR_NATIVE;int raw;
  if(file->windows_flags)raw=windows_open(r,file,path,request->mode,&origin);
  else {
    reset_windows_open_error();
    raw=open_file(path,request->flags,request->mode,request->numeric,&origin);
    if(raw<0)origin=windows_open_error(errno,origin);
    file->fd=raw;
  }
  request->failed=raw<0;
  request->error=raw==-2 ? -1 : raw<0 ? errno : 0;
  request->origin=origin;
  if(!file->windows_flags){
    pthread_mutex_lock(&r->mutex);
    --r->native_reserved_handles;
    --file->reserved_handles;
    if(raw>=0){++r->native_handles;file->held_handles=1;if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;}
    pthread_mutex_unlock(&r->mutex);
    struct stat status;
    file->streaming=raw>=0 && fstat(raw,&status)==0 && S_ISFIFO(status.st_mode);
  }
}

static void dispose_open(qaplet_runtime *r,file_record *file){
  close_record(r,file,NULL);
}

static void file_open_worker(qaplet_work_context *work,qaplet_runtime *r,void *payload){
  file_open_request *request=payload;
  char *path=(char *)(request+1);
  if(!qaplet_work_cancelled(work))execute_open(r,request,path,strlen(path));
}

static void file_open_discard(qaplet_runtime *r,void *payload){
  file_open_request *request=payload;
  if(!request->file)return;
  --request->file->pending;
  dispose_open(r,request->file);
  request->file=NULL;
}

static int file_open_result(qaplet_runtime *r,void *payload,JSValueConst path,JSValue *args){
  file_open_request *request=payload;
  JSContext *c=r->context;
  if(request->failed){
    if(request->error==-1)qaplet_node_limit_error(c);
    else os_error(c,request->error,"open",path,request->origin);
    args[0]=JS_GetException(c);
    file_open_discard(r,request);
  }else{
    args[1]=JS_NewInt32(c,request->file->token);
    request->file->opening=0;
    --request->file->pending;
    request->file=NULL;
  }
  return 0;
}

static const qaplet_native_work open_work={file_open_worker,file_open_result,file_open_discard};

static JSValue work_error(qaplet_runtime *r,qaplet_code code){
  if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(r->context);
  if(code==QAPLET_MEMORY_LIMIT)return JS_ThrowOutOfMemory(r->context);
  if(code==QAPLET_HOST_ERROR){
    pthread_mutex_lock(&r->mutex);
    qaplet_control_failure_locked(r,r->work_snapshot.start_error);
    pthread_mutex_unlock(&r->mutex);
  }
  return JS_ThrowInternalError(r->context,"Unable to submit file work");
}

#include "node_file_metadata_work.inc"

typedef struct {
  file_record *file;
  int operation,error,stream;
  file_error_origin origin;
  int64_t position;
  size_t offset,length,transferred;
} file_io_request;

static unsigned char *file_span(qaplet_runtime *r,JSValueConst value,size_t offset,size_t length,JSValue *backing,int destination){
  if(JS_IsNull(value) && !length)return NULL;
  JSContext *c=r->context;
  size_t base,bytes,element,storage=0;
  *backing=JS_GetTypedArrayBuffer(c,value,&base,&bytes,&element);
  if(JS_IsException(*backing))return NULL;
  /* Native reads bypass JS element setters. Check both before submission
   * and when copying a completed asynchronous read into its destination. */
  if(destination && JS_IsImmutableArrayBuffer(*backing)==1){
    bad(c,"ERR_INVALID_ARG_VALUE",0);return NULL;
  }
  JSValue size=JS_Call(c,r->typed_array_byte_length,value,0,NULL);
  double actual;
  if(JS_IsException(size) || JS_ToFloat64(c,&actual,size)){JS_FreeValue(c,size);return NULL;}
  JS_FreeValue(c,size);
  unsigned char *data=JS_GetArrayBuffer(c,&storage,*backing);
  if(!data && JS_HasException(c))return NULL;
  if((!data && storage) || base>storage || actual<0 || (uint64_t)actual>storage-base ||
     offset>(uint64_t)actual || length>(uint64_t)actual-offset){bad(c,"ERR_OUT_OF_RANGE",1);return NULL;}
  return data ? data+base+offset : NULL;
}

static int continue_io(qaplet_runtime *r,qaplet_work_context *work){
  return work ? !qaplet_work_cancelled(work) : active(r);
}

static void transfer(qaplet_runtime *r,qaplet_work_context *work,file_io_request *request,unsigned char *data){
  file_record *f=request->file;
  if (request->operation == FILE_FSYNC) {
    request->origin = FILE_ERROR_ADAPTER;
    if (f->uncertain) request->error = EBADF;
    else if (f->resource) request->error = EROFS;
    else {
      request->origin = FILE_ERROR_NATIVE;
      if (f->windows_flags) request->error = windows_sync(f, &request->origin);
      else if (fsync(f->fd)) {
        request->error = errno;
        request->origin = windows_error_source(request->error, request->origin);
      }
    }
    return;
  }
  int writing=request->operation==FILE_WRITE;
  file_error_origin origin=FILE_ERROR_NATIVE;
  int64_t position=request->position;
  size_t length=request->length,done=0;
  if (f->resource) {
    /* Async operations share the existing per-record work key. Synchronous
     * operations have already excluded pending users of the same cursor. */
    if (writing) { request->error = EROFS; request->origin = FILE_ERROR_ADAPTER; return; }
    uint64_t at = position < 0 ? f->cursor : position;
    const qaplet_module_provider *p = r->module_provider;
    while (done < length && at < (uint64_t)f->size && continue_io(r, work)) {
      size_t count = length - done;
      if (count > r->m2_limits.io_block_bytes) count = r->m2_limits.io_block_bytes;
      if (count > (uint64_t)f->size - at) count = (uint64_t)f->size - at;
      int error = p->resource_range(p->data, f->resource, at, data + done, count);
      if (error) { request->error = error; request->origin = FILE_ERROR_ADAPTER; return; }
      at += count;
      done += count;
    }
    if (position < 0) f->cursor = at;
    request->transferred = done;
    return;
  }
  if(!f->windows_flags && writing && position< -1 && IsWindows()){
    position=lseek(f->fd,0,SEEK_CUR);if(position<0)position=-1;
  }
  if(f->uncertain){request->error=EBADF;return;}
  do {
    size_t chunk=length-done;
    if(chunk>r->m2_limits.io_block_bytes)chunk=r->m2_limits.io_block_bytes;
    void *span=data ? data+done : NULL;
    ssize_t got;
    if(position>=0 && done>(uint64_t)(INT64_MAX-position))break;
    int64_t at=position<0 ? ((f->windows_flags&NODE_FILEMAP) ? position : -1) : position+(int64_t)done;
    do {
      if(f->windows_flags)got=windows_io(r,f,span,chunk,at,writing,&origin);
      else if(writing)got=at<0 ? qaplet_pipe_write(f->fd,span,chunk) : pwrite(f->fd,span,chunk,at);
      else got=at<0 ? read(f->fd,span,chunk) : pread(f->fd,span,chunk,at);
    }while(got==-1 && errno==EINTR && continue_io(r,work));
    if(got<0){
      request->error=got==-2 ? -1 : errno;
      request->origin=f->windows_flags || got==-2 ? origin : windows_error_source(request->error,origin);
      break;
    }
    done+=got;
    if(!continue_io(r,work) || (size_t)got<chunk || f->streaming)break;
  }while(done<length);
  request->transferred=done;
}

static const char *file_syscall(int operation){
  if(operation==FILE_FSYNC)return "fsync";
  if(operation==FILE_CLOSE)return "close";
  if(operation==FILE_STAT_ASYNC)return "fstat";
  return operation==FILE_READ ? "read" : "write";
}

static void file_io_worker(qaplet_work_context *work,qaplet_runtime *r,void *payload){
  file_io_request *request=payload;
  if(qaplet_work_cancelled(work))return;
  if(request->operation==FILE_CLOSE){
    request->origin=FILE_ERROR_NATIVE;
    request->error=close_physical(r,request->file,&request->origin);
  }else if(request->operation==FILE_STAT_ASYNC){
    file_record *f=request->file;
    struct stat *st=(void *)(request+1);
    request->origin=FILE_ERROR_NATIVE;
    if(f->uncertain){request->error=EBADF;request->origin=FILE_ERROR_ADAPTER;}
    else if(f->resource)*st=(struct stat){.st_mode=S_IFREG|0444,.st_nlink=1,.st_size=f->size};
    else if(f->windows_flags){if(windows_stat(f,st,&request->origin))request->error=errno;}
    else if(fstat(f->fd,st)){request->error=errno;request->origin=windows_error_source(request->error,request->origin);}
  }else transfer(r,work,request,(unsigned char *)(request+1));
}

static void file_io_discard(qaplet_runtime *r,void *payload){
  file_io_request *request=payload;
  retire_file_request(r,request->file);
}


static int file_io_result(qaplet_runtime *r,void *payload,JSValueConst destination,JSValue *args){
  file_io_request *request=payload;
  JSContext *c=r->context;
  if(request->operation==FILE_READ && request->transferred){
    JSValue backing=JS_UNDEFINED;
    unsigned char *target=file_span(r,destination,request->offset,request->transferred,&backing,1);
    if(target)memcpy(target,request+1,request->transferred);
    JS_FreeValue(c,backing);
  }
  if(!JS_HasException(c) && request->error && (!request->transferred || request->stream)){
    if(request->error==-1)qaplet_node_limit_error(c);
    else os_error(c,request->error,file_syscall(request->operation),JS_UNDEFINED,request->origin);
  }
  if(JS_HasException(c))args[0]=JS_GetException(c);
  else if(request->operation==FILE_STAT_ASYNC){
    args[1]=file_stat_fields(c,(const void *)(request+1));
    if(JS_IsException(args[1]))return -1;
  }
  if(request->operation!=FILE_CLOSE && request->operation!=FILE_FSYNC && request->operation!=FILE_STAT_ASYNC &&
     (JS_IsNull(args[0]) || (request->stream && request->transferred)))
    args[1]=JS_NewInt64(c,request->transferred);
  return 0;
}

static const qaplet_native_work io_work={file_io_worker,file_io_result,file_io_discard};

static void stream_close_worker(qaplet_work_context *work,qaplet_runtime *r,void *payload){
  file_record *file=payload;
  if(qaplet_work_cancelled(work))return;
  file->close_origin=FILE_ERROR_NATIVE;
  file->close_error=close_physical(r,file,&file->close_origin);
}

static int stream_close_result(qaplet_runtime *r,void *payload,JSValueConst destination,JSValue *args){
  (void)destination;
  file_record *file=payload;
  if(file->close_error){
    os_error(r->context,file->close_error,"close",JS_UNDEFINED,file->close_origin);
    args[0]=JS_GetException(r->context);
  }
  return 0;
}

static void stream_close_discard(qaplet_runtime *r,void *payload){
  retire_file_request(r,payload);
}

static const qaplet_native_work stream_close_work={stream_close_worker,stream_close_result,stream_close_discard};

static qaplet_code start_stream_close(qaplet_runtime *r,file_record *file,JSValueConst callback){
  qaplet_native_work_input input={.provider=&stream_close_work,.key=file,.retained_data=file};
  qaplet_code code=qaplet_native_work_submit(r,&input,NULL,0,callback,JS_UNDEFINED,NULL);
  if(!code){++file->pending;file->closing=1;}
  return code;
}

int qaplet_node_files_waiting_closes(qaplet_runtime *r){
  node_files *s=r->node_files_state;
  return s && s->waiting_closes;
}

void qaplet_node_files_issue_closes(qaplet_runtime *r){
  node_files *s=r->node_files_state;
  if(!s || !s->waiting_closes)return;
  for(file_record *file=s->head;file;file=file->next){
    JSValue callback=file->stream_close_callback;
    if(file->pending || JS_IsUndefined(callback))continue;
    qaplet_code code=start_stream_close(r,file,callback);
    if(code==QAPLET_RESOURCE_LIMIT || code==QAPLET_BAD_STATE)break;
    if(code){
      work_error(r,code);
      JS_FreeValue(r->context,JS_GetException(r->context));
      break;
    }
    --s->waiting_closes;
    file->stream_close_callback=JS_UNDEFINED;
    JS_FreeValue(r->context,callback);
    if(!s->waiting_closes)break;
  }
}

typedef struct {
  file_open_request open;
  int operation,error;
  file_error_origin origin;
  const char *syscall;
  int temporary;
  size_t path_length,input_length,used,capacity;
  unsigned char *output;
} whole_file_request;

static qaplet_code grow_whole_output(qaplet_runtime *r,whole_file_request *request,size_t minimum,size_t preferred){
  pthread_mutex_lock(&r->mutex);
  size_t native_room=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  size_t data_room=r->m2_limits.operation_data_bytes-r->operation_data_current;
  size_t additional=preferred;
  if(additional>native_room)additional=native_room;
  if(additional>data_room)additional=data_room;
  if(additional<minimum ||
     qaplet_operation_data_reserve_locked(r,additional)){
    pthread_mutex_unlock(&r->mutex);
    return QAPLET_RESOURCE_LIMIT;
  }
  size_t target=request->capacity+additional;
  unsigned char *output=realloc(request->output,target);
  if(!output){
    qaplet_operation_data_retire_locked(r,additional);
    qaplet_record_termination_locked(r,QAPLET_MEMORY_LIMIT);
    pthread_mutex_unlock(&r->mutex);
    return QAPLET_MEMORY_LIMIT;
  }
  r->snapshot.native_current_bytes+=additional;
  if(r->snapshot.native_current_bytes>r->snapshot.native_peak_bytes)r->snapshot.native_peak_bytes=r->snapshot.native_current_bytes;
  r->work_snapshot.data_bytes+=additional;
  if(r->work_snapshot.data_bytes>r->work_snapshot.data_bytes_peak)r->work_snapshot.data_bytes_peak=r->work_snapshot.data_bytes;
  pthread_mutex_unlock(&r->mutex);
  request->output=output;request->capacity=target;
  return QAPLET_OK;
}

static void read_whole(qaplet_work_context *work,qaplet_runtime *r,whole_file_request *request){
  file_record *file=request->open.file;
  size_t maximum=r->node_resource_limits.whole_file_bytes,block=r->m2_limits.io_block_bytes;
  if(file->uncertain){request->error=EBADF;return;}
  int64_t size=0,cursor=-1;
  if(file->resource){size=file->size;cursor=file->cursor;}
  else if(file->windows_flags==NODE_EXISTING_READ && !file->directory){
    if(windows_extent(file,&size,&request->origin)){
      request->error=errno;request->syscall="fstat";return;
    }
    cursor=file->cursor;
  }else if(!file->windows_flags){
    struct stat status;
    if(fstat(file->fd,&status)){
      request->error=errno;request->origin=windows_error_source(errno,FILE_ERROR_NATIVE);request->syscall="fstat";
      return;
    }
    if(S_ISREG(status.st_mode)){
      size=status.st_size;cursor=lseek(file->fd,0,SEEK_CUR);
    }
  }
  if(cursor>=0 && size>cursor){
    uint64_t remaining=size-cursor;
    if(remaining>maximum){request->error=-1;return;}
    qaplet_code code=grow_whole_output(r,request,remaining,remaining);
    if(code==QAPLET_RESOURCE_LIMIT)request->error=-1;
    if(code)return;
  }
  while(!qaplet_work_cancelled(work)){
    unsigned char excess;
    size_t remaining=maximum-request->used;
    size_t chunk=remaining<block ? remaining : block;
    if(request->used==request->capacity && remaining){
      size_t growth=request->capacity ? request->capacity : block;
      if(growth>remaining)growth=remaining;
      qaplet_code code=grow_whole_output(r,request,1,growth);
      if(code==QAPLET_MEMORY_LIMIT)return;
    }
    if(request->capacity-request->used<chunk)chunk=request->capacity-request->used;
    /* A full quota still permits an EOF check. An allocation failure has
     * already latched the core error and must not start this syscall. */
    file_io_request io={.file=file,.operation=FILE_READ,.position=-1,.length=chunk ? chunk : 1};
    transfer(r,work,&io,chunk ? request->output+request->used : &excess);
    if(io.error){request->error=io.error;request->origin=io.origin;return;}
    if(!io.transferred)return;
    if(!chunk){request->error=-1;return;}
    request->used+=io.transferred;
  }
}

static void write_whole(qaplet_work_context *work,qaplet_runtime *r,whole_file_request *request,unsigned char *input){
  file_record *file=request->open.file;
  if(file->resource){request->error=EROFS;request->origin=FILE_ERROR_ADAPTER;return;}
  size_t remaining=request->input_length;
  while(remaining && !qaplet_work_cancelled(work)){
    file_io_request io={.file=file,.operation=FILE_WRITE,.position=-1,.length=remaining};
    transfer(r,work,&io,input);
    if(io.error){request->error=io.error;request->origin=io.origin;return;}
    if(!io.transferred){request->error=EIO;return;}
    input+=io.transferred;remaining-=io.transferred;
  }
}

static void whole_file_worker(qaplet_work_context *work,qaplet_runtime *r,void *payload){
  whole_file_request *request=payload;
  file_record *file=request->open.file;
  if(qaplet_work_cancelled(work))return;
  unsigned char *input=(void *)(request+1);
  if(request->temporary){
    execute_open(r,&request->open,(char *)input+request->input_length,request->path_length);
    if(request->open.failed){
      request->error=request->open.error;request->origin=request->open.origin;request->syscall="open";
    }
  }
  if(!request->error && !qaplet_work_cancelled(work)){
    request->syscall=request->operation==FILE_WHOLE_READ ? "read" : "write";
    if(request->operation==FILE_WHOLE_READ)read_whole(work,r,request);
    else write_whole(work,r,request,input);
  }
  if(request->temporary){
    file_error_origin origin=FILE_ERROR_NATIVE;
    int error=close_physical(r,file,&origin);
    if(error && !request->error){request->error=error;request->origin=origin;request->syscall="close";}
  }
}

static void whole_file_discard(qaplet_runtime *r,void *payload){
  whole_file_request *request=payload;
  file_record *file=request->open.file;
  qaplet_native_free(r,request->output,request->capacity);
  pthread_mutex_lock(&r->mutex);
  qaplet_operation_data_retire_locked(r,request->capacity);
  r->work_snapshot.data_bytes-=request->capacity;
  pthread_mutex_unlock(&r->mutex);
  retire_file_request(r,file);
}

static int whole_file_result(qaplet_runtime *r,void *payload,JSValueConst owner_data,JSValue *args){
  whole_file_request *request=payload;
  JSContext *c=r->context;
  if(request->error){
    if(request->error==-1)qaplet_node_limit_error(c);
    else {
      JSValue path=request->temporary && request->syscall[0]=='o' ? JS_GetPropertyUint32(c,owner_data,0) : JS_UNDEFINED;
      if(JS_IsException(path))return -1;
      os_error(c,request->error,request->syscall,path,request->origin);
      JS_FreeValue(c,path);
    }
    args[0]=JS_GetException(c);
  }else if(request->operation==FILE_WHOLE_READ){
    JSValue alloc=JS_GetPropertyUint32(c,owner_data,1);
    JSValue size=JS_NewInt64(c,request->used);
    JSValue target=JS_IsException(alloc) ? JS_EXCEPTION : JS_Call(c,alloc,JS_UNDEFINED,1,&size);
    JS_FreeValue(c,alloc);
    if(!JS_IsException(target) && request->used){
      JSValue backing=JS_UNDEFINED;
      unsigned char *bytes=file_span(r,target,0,request->used,&backing,1);
      if(bytes)memcpy(bytes,request->output,request->used);
      JS_FreeValue(c,backing);
    }
    if(JS_HasException(c)){JS_FreeValue(c,target);args[0]=JS_GetException(c);}
    else args[1]=target;
  }
  return 0;
}

static const qaplet_native_work whole_work={whole_file_worker,whole_file_result,whole_file_discard};

static JSValue submit_whole(qaplet_runtime *r,int operation,JSValueConst *argv){
  JSContext *c=r->context;
  whole_file_request request={.operation=operation,.temporary=JS_IsString(argv[1])};
  qaplet_native_work_input input={.provider=&whole_work};
  const char *path=NULL;
  JSValue backing=JS_UNDEFINED;
  if(operation==FILE_WHOLE_WRITE){
    uint64_t length;
    if(JS_ToIndex(c,&length,argv[6]))return JS_EXCEPTION;
    if(length>r->node_resource_limits.whole_file_bytes)return qaplet_node_limit_error(c);
    input.bytes=file_span(r,argv[5],0,length,&backing,0);
    if(JS_HasException(c)){JS_FreeValue(c,backing);return JS_EXCEPTION;}
    request.input_length=input.length=length;
  }
  qaplet_code code=QAPLET_OK;
  if(request.temporary){
    request.open.numeric=JS_IsNumber(argv[3]);
    uint32_t mode,bits=0;
    if(flags(c,argv[3],&request.open.flags) || JS_ToUint32(c,&mode,argv[4]) ||
       (IsWindows() && request.open.numeric && JS_ToUint32(c,&bits,argv[3])))goto invalid;
    request.open.mode=mode;
    path=JS_ToCStringLen(c,&request.path_length,argv[1]);
    if(!path)goto invalid;
    if(request.path_length>r->node.limits.path_bytes){qaplet_node_limit_error(c);goto invalid;}
    if(memchr(path,0,request.path_length) || !qaplet_utf8_valid(path,request.path_length)){bad(c,"ERR_INVALID_ARG_VALUE",0);goto invalid;}
    input.path=path;input.path_length=request.path_length+1;
    code=reserve_file(r,&request.open,bits&NODE_PUBLIC_WINDOWS ? bits : 0,input.length+input.path_length,1);
    if(code){work_error(r,code);goto invalid;}
    request.open.file->closing=1;
  }else{
    int32_t token;
    if(JS_ToInt32(c,&token,argv[1]))goto invalid;
    request.open.file=find(r->node_files_state,token);
    if(!request.open.file){os_error(c,EBADF,operation==FILE_WHOLE_READ ? "fstat" : "write",JS_UNDEFINED,FILE_ERROR_ADAPTER);goto invalid;}
    input.key=request.open.file;
  }
  ++request.open.file->pending;
  uint64_t id;
  code=qaplet_native_work_submit(r,&input,&request,sizeof(request),argv[7],argv[2],&id);
  if(code){whole_file_discard(r,&request);work_error(r,code);goto invalid;}
  if(path)JS_FreeCString(c,path);
  JS_FreeValue(c,backing);
  return JS_NewBigUint64(c,id);
invalid:
  if(path)JS_FreeCString(c,path);
  JS_FreeValue(c,backing);
  return JS_EXCEPTION;
}
/* Package reads keep the mount borrowed on the runtime thread. No native
 * handle, background request or mutable view of the archive escapes. */
typedef struct {
  qaplet_runtime *runtime;
  JSValue array;
  uint32_t count;
  uint64_t bytes;
} resource_listing;

static int resource_child(void *opaque, const char *name, size_t length, int directory) {
  resource_listing *list = opaque;
  qaplet_runtime *r = list->runtime;
  JSContext *c = r->context;
  if (list->count >= r->node_resource_limits.directory_items ||
      length > r->node_resource_limits.directory_name_bytes - list->bytes)
    return EFBIG;
  JSValue entry = JS_NewArray(c);
  if (JS_IsException(entry)) return -1;
  JSValue bytes = JS_NewArrayBufferCopy(c, (const uint8_t *)name, length);
  if (JS_IsException(bytes) ||
      JS_DefinePropertyValueUint32(c, entry, 0, bytes, JS_PROP_C_W_E) < 0 ||
      JS_DefinePropertyValueUint32(c, entry, 1, JS_NewUint32(c, directory ? S_IFDIR : S_IFREG), JS_PROP_C_W_E) < 0 ||
      JS_DefinePropertyValueUint32(c, entry, 2, JS_UNDEFINED, JS_PROP_C_W_E) < 0) {
    JS_FreeValue(c, entry);
    return -1;
  }
  if (JS_DefinePropertyValueUint32(c, list->array, list->count, entry, JS_PROP_C_W_E) < 0)
    return -1;
  ++list->count;
  list->bytes += length;
  return 0;
}

static int mount_url(const char *s) {
  return !strncasecmp(s, "qjb:", 4) || !strncasecmp(s, "qaplet:", 7);
}

static int check_path_units(qaplet_runtime *r, JSValueConst path) {
  JSContext *c = r->context;
  JSValue units = JS_GetPropertyStr(c, path, "length");
  uint32_t count;
  int failed = JS_IsException(units) || JS_ToUint32(c, &count, units);
  JS_FreeValue(c, units);
  if (failed) return -1;
  if (count <= r->node.limits.path_bytes) return 0;
  qaplet_node_limit_error(c);
  return -1;
}

static JSValue resource_operation(qaplet_runtime *r, JSValueConst url, int op, int optional, int link_stat) {
  JSContext *c = r->context;
  const qaplet_module_provider *p = r->module_provider;
  if (!p) return JS_FALSE;
  if (!active(r)) return JS_EXCEPTION;
  if (check_path_units(r, url)) return JS_EXCEPTION;
  size_t n;
  const char *s = JS_ToCStringLen(c, &n, url);
  if (!s) return JS_EXCEPTION;
  if (n > r->node.limits.path_bytes) {
    JS_FreeCString(c, s);
    return qaplet_node_limit_error(c);
  }
  if (op == FILE_IS_RESOURCE) {
    int yes = mount_url(s);
    JS_FreeCString(c, s);
    return JS_NewBool(c, yes);
  }
  char path[QAPLET_RESOURCE_PATH_CAPACITY];
  struct stat st;
  int error = memchr(s, 0, n) || !qaplet_utf8_valid(s, n) ? EINVAL :
              p->resource_stat(p->data, s, n, path, &st);
  JS_FreeCString(c, s);
  if (op == FILE_RESOURCE_EXISTS) return JS_NewBool(c, !error);
  if (op == FILE_RESOURCE_STAT && optional && error == ENOENT) return JS_UNDEFINED;
  const char *call = op == FILE_RESOURCE_LIST ? "scandir" :
                     op == FILE_RESOURCE_STAT ? (link_stat ? "lstat" : "stat") : "open";
  if (error) return os_error(c, error, call, url, FILE_ERROR_ADAPTER);
  if (op == FILE_RESOURCE_STAT) return file_stat_fields(c, &st);
  if (op == FILE_RESOURCE_LIST) {
    if (!S_ISDIR(st.st_mode)) return os_error(c, ENOTDIR, call, url, FILE_ERROR_ADAPTER);
    resource_listing list = {.runtime = r, .array = JS_NewArray(c)};
    if (JS_IsException(list.array)) return JS_EXCEPTION;
    error = p->resource_each(p->data, path, resource_child, &list);
    if (!error) return list.array;
    JS_FreeValue(c, list.array);
    if (error < 0) return JS_EXCEPTION;
    if (error == EFBIG) return qaplet_node_limit_error(c);
    return os_error(c, error, call, url, FILE_ERROR_ADAPTER);
  }
  if (S_ISDIR(st.st_mode)) return os_error(c, EISDIR, "read", url, FILE_ERROR_ADAPTER);
  if (op == FILE_RESOURCE_OPEN) {
    const void *member = p->resource_file(p->data, path);
    if (!member) return os_error(c, EIO, "open", url, FILE_ERROR_ADAPTER);
    file_open_request req = {.resource = 1};
    qaplet_code code = reserve_file(r, &req, 0, 0, 0);
    if (code) return code == QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : JS_ThrowOutOfMemory(c);
    req.file->resource = member;
    req.file->size = st.st_size;
    pthread_mutex_lock(&r->mutex);
    qaplet_operation_retire_locked(r, 0);
    pthread_mutex_unlock(&r->mutex);
    return JS_NewInt32(c, req.file->token);
  }
  size_t length = st.st_size;
  if (length > r->node_resource_limits.whole_file_bytes ||
      length > r->node_resource_limits.buffer_bytes) return qaplet_node_limit_error(c);
  uint8_t *bytes = js_malloc(c, length ? length : 1);
  if (!bytes) return JS_EXCEPTION;
  error = p->read(p->data, path, (char *)bytes, length);
  JSValue result = error ? os_error(c, error, "read", url, FILE_ERROR_ADAPTER)
                         : JS_NewArrayBufferCopy(c, bytes, length);
  js_free(c, bytes);
  return result;
}

static JSValue perform(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;qaplet_runtime *r=JS_GetContextOpaque(c);node_files *s=r->node_files_state;int32_t op;
  if(JS_ToInt32(c,&op,argv[0]))return JS_EXCEPTION;
  if(op>=FILE_IS_RESOURCE && op<=FILE_RESOURCE_OPEN)
    return resource_operation(r,argv[1],op,argc>2 && JS_ToBool(c,argv[2]),argc>3 && JS_ToBool(c,argv[3]));
  if(op==FILE_STAT || op==FILE_LSTAT)return file_stat(c,r,op,argv[1],argv[2],argv[3]);
  if(op>=FILE_MKDIR && op<=FILE_EXISTS)return file_mutation(c,r,op,argv);
  if(op==FILE_READDIR){uint32_t flags;if(JS_ToUint32(c,&flags,argv[3]))return JS_EXCEPTION;return file_readdir(c,r,argv[1],argv[2],flags);}
  if(op==FILE_MKDIR_RECURSIVE)return file_mkdir_recursive(c,r,argv[1],argv[2],argv[3],argv[4]);
  if(op==FILE_RM)return file_rm(c,r,argv[1],argv[2],JS_ToBool(c,argv[3]),JS_ToBool(c,argv[4]),0);
  if(op==FILE_REALPATH)return file_realpath(c,r,argv[1]);
  if(op==FILE_METADATA_ASYNC)return submit_file_metadata(c,r,argv);
  if(op==FILE_CANCEL){
    int64_t id;
    if(JS_ToBigInt64(c,&id,argv[1]))return JS_EXCEPTION;
    qaplet_native_work_cancel(r,(uint64_t)id);
    return JS_UNDEFINED;
  }
  if(op==FILE_WHOLE_READ || op==FILE_WHOLE_WRITE){
    if(!active(r))return JS_EXCEPTION;
    return submit_whole(r,op,argv);
  }
  if(op==FILE_IS_NATIVE_ERROR){
    pthread_mutex_lock(&r->mutex);int terminated=r->snapshot.termination_reason!=QAPLET_OK;pthread_mutex_unlock(&r->mutex);
    /* A latched allocation/core failure can never become the empty-view
     * RangeError fallback, even if exception construction was interrupted. */
    return JS_NewBool(c,!terminated && JS_IsError(c,argv[1]));
  }
  if(op==FILE_VALIDATE_PATH){
    if(!active(r))return JS_EXCEPTION;
    if (check_path_units(r, argv[1])) return JS_EXCEPTION;
    size_t bytes;const char *text=JS_ToCStringLen(c,&bytes,argv[1]);if(!text)return JS_EXCEPTION;
    if(bytes>r->node.limits.path_bytes){JS_FreeCString(c,text);return qaplet_node_limit_error(c);}
    /* All unhandled operations on mounted URLs stay read-only. */
    if(r->module_provider && mount_url(text)){
      JS_FreeCString(c,text);
      return os_error(c,EROFS,"open",argv[1],FILE_ERROR_ADAPTER);
    }
    int valid=qaplet_utf8_valid(text,bytes)&&!memchr(text,0,bytes);JS_FreeCString(c,text);
    return valid?JS_UNDEFINED:bad(c,"ERR_INVALID_ARG_VALUE",0);
  }
  if(op==FILE_VALIDATE_FLAGS){int result;if(flags(c,argv[1],&result))return JS_EXCEPTION;return JS_UNDEFINED;}
  if(op==FILE_OPEN || op==FILE_OPEN_ASYNC){
    if(!active(r))return JS_EXCEPTION;
    file_open_request request={.numeric=JS_IsNumber(argv[2])};
    if(flags(c,argv[2],&request.flags))return JS_EXCEPTION;
    uint32_t extension=0,original=0;
    if(IsWindows() && request.numeric){int32_t bits;if(JS_ToInt32(c,&bits,argv[2]))return JS_EXCEPTION;original=bits;extension=original&NODE_PUBLIC_WINDOWS;}
    uint32_t mode;if(JS_ToUint32(c,&mode,argv[3]))return JS_EXCEPTION;request.mode=mode;
    size_t n;const char *text=JS_ToCStringLen(c,&n,argv[1]);if(!text)return JS_EXCEPTION;
    if(n>r->node.limits.path_bytes){JS_FreeCString(c,text);return qaplet_node_limit_error(c);}
    if(memchr(text,0,n)||!qaplet_utf8_valid(text,n)){JS_FreeCString(c,text);return bad(c,"ERR_INVALID_ARG_VALUE",0);}
    int asynchronous=op==FILE_OPEN_ASYNC;
    qaplet_code code=reserve_file(r,&request,extension ? original : 0,n+1,asynchronous);
    if(code){JS_FreeCString(c,text);return code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(c) : JS_ThrowOutOfMemory(c);}
    file_record *file=request.file;
    if(asynchronous){
      file->pending=1;
      qaplet_native_work_input input={.provider=&open_work,.path=text,.path_length=n+1};
      code=qaplet_native_work_submit(r,&input,&request,sizeof(request),argv[5],IsWindows() ? argv[1] : argv[4],NULL);
      JS_FreeCString(c,text);
      if(!code)return JS_UNDEFINED;
      file_open_discard(r,&request);
      return work_error(r,code);
    }
    pthread_mutex_lock(&r->mutex);
    int room=n+1<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
    char *physical=room ? qaplet_native_alloc_locked(r,n+1) : NULL;
    pthread_mutex_unlock(&r->mutex);
    if(physical){memcpy(physical,text,n+1);if(active(r))execute_open(r,&request,physical,n);qaplet_native_free(r,physical,n+1);}
    JS_FreeCString(c,text);
    pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(!physical || !active(r)){dispose_open(r,file);return !room ? qaplet_node_limit_error(c) : !physical ? JS_ThrowOutOfMemory(c) : JS_EXCEPTION;}
    if(request.failed){dispose_open(r,file);return request.error==-1 ? qaplet_node_limit_error(c) : os_error(c,request.error,"open",IsWindows() ? argv[1] : argv[4],request.origin);}
    return JS_NewInt32(c,file->token);
  }
  int32_t token;if(JS_ToInt32(c,&token,argv[1]))return JS_EXCEPTION;
  int asynchronous=op>=FILE_READ_ASYNC && op!=FILE_FSYNC;
  int operation=asynchronous && op!=FILE_STAT_ASYNC ? op-FILE_READ_ASYNC+FILE_READ : op;
  int stream=op==FILE_STREAM_READ || op==FILE_STREAM_WRITE;
  if(op==FILE_FSYNC_ASYNC)operation=FILE_FSYNC;
  else if(stream)operation=op==FILE_STREAM_READ ? FILE_READ : FILE_WRITE;
  else if(op==FILE_STREAM_CLOSE)operation=FILE_CLOSE;
  const char *syscall=op==FILE_REMAINING ? (JS_ToBool(c,argv[2]) ? "read" : "fstat") : file_syscall(operation);
  file_record *f=find(s,token);if(!f)return os_error(c,EBADF,syscall,JS_UNDEFINED,FILE_ERROR_ADAPTER);
  /* Waiting here would block the owner that retires async work. Reject before
   * touching the shared cursor or revoking authority on a synchronous close. */
  if(!asynchronous && f->pending)return os_error(c,EBUSY,syscall,JS_UNDEFINED,FILE_ERROR_ADAPTER);
  if(op==FILE_CLOSE){file_error_origin origin=FILE_ERROR_NATIVE;int error=close_record(r,f,&origin);if(error)return os_error(c,error,"close",JS_UNDEFINED,origin);return active(r) ? JS_UNDEFINED : JS_EXCEPTION;}
  if(!active(r))return JS_EXCEPTION;
  if(op==FILE_STREAM_CLOSE){
    /* A closing descriptor already owns the request storage. Prepare the
     * shared pool before accepting; capacity waits use no additional slot. */
    qaplet_code code=qaplet_native_work_prepare(r);
    if(code)return work_error(r,code);
    code=start_stream_close(r,f,argv[2]);
    if(code==QAPLET_RESOURCE_LIMIT){
      f->closing=1;
      f->stream_close_callback=JS_DupValue(c,argv[2]);
      ++s->waiting_closes;
      return JS_UNDEFINED;
    }
    return code ? work_error(r,code) : JS_UNDEFINED;
  }
  if(op==FILE_REMAINING && f->resource)return JS_NewInt64(c,f->size-f->cursor);
  if(op==FILE_REMAINING){
    pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_reserve_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(code)return qaplet_node_limit_error(c);
    struct stat status;int64_t extent=0;file_error_origin native_error=FILE_ERROR_NATIVE;int failed=f->windows_flags ? windows_extent(f,&extent,&native_error) : fstat(f->fd,&status),error=failed ? errno : 0;
    if(!f->windows_flags&&failed)native_error=windows_error_source(error,native_error);
    if(!f->windows_flags && !failed)extent=status.st_size;
    off_t cursor=f->windows_flags ? (f->directory ? -1 : f->cursor) : !failed && S_ISREG(status.st_mode) ? lseek(f->fd,0,SEEK_CUR) : -1;
    pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(!active(r))return JS_EXCEPTION;if(error)return os_error(c,error,syscall,JS_UNDEFINED,native_error);
    if(cursor<0 || cursor>=extent)return JS_NewInt32(c,0);
    uint64_t remaining=(uint64_t)(extent-cursor);
    if(remaining>r->node_resource_limits.whole_file_bytes)remaining=r->node_resource_limits.whole_file_bytes+1;
    return JS_NewInt64(c,remaining);
  }
  file_io_request request={.file=f,.operation=operation,.position=-1,.stream=stream};
  uint64_t start=0,length=0;
  int transfer_data=operation==FILE_READ || operation==FILE_WRITE;
  if(transfer_data && (JS_ToIndex(c,&start,argv[3]) || JS_ToIndex(c,&length,argv[4]) ||
     (JS_IsBigInt(c,argv[5]) ? JS_ToBigInt64(c,&request.position,argv[5]) : JS_ToInt64(c,&request.position,argv[5]))))return JS_EXCEPTION;
  if(start>SIZE_MAX || length>SIZE_MAX)return bad(c,"ERR_OUT_OF_RANGE",1);
  request.offset=start;request.length=length;
  JSValue ab=JS_UNDEFINED;
  /* An empty write still validates the owned file/OS access mode. Detached
   * zero-byte views need no backing pointer and cannot authorize any bytes. */
  unsigned char *data=transfer_data ? file_span(r,argv[2],start,length,&ab,operation==FILE_READ) : NULL;
  if(JS_HasException(c)){JS_FreeValue(c,ab);return JS_EXCEPTION;}
  if(asynchronous){
    JSValueConst callback=transfer_data ? argv[6] : argv[2];
    JSValueConst owner_data=operation==FILE_READ ? argv[2] : JS_UNDEFINED;
    qaplet_native_work_input input={.provider=&io_work,.key=f,.bytes=operation==FILE_WRITE ? data : NULL,
      .length=operation==FILE_STAT_ASYNC ? sizeof(struct stat) : length};
    uint64_t id;
    qaplet_code code=qaplet_native_work_submit(r,&input,&request,sizeof(request),callback,owner_data,stream ? &id : NULL);
    JS_FreeValue(c,ab);
    if(code)return work_error(r,code);
    ++f->pending;
    if(operation==FILE_CLOSE)f->closing=1;
    return stream ? JS_NewBigUint64(c,id) : JS_UNDEFINED;
  }
  pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_reserve_locked(r,0);pthread_mutex_unlock(&r->mutex);
  if(code){JS_FreeValue(c,ab);return qaplet_node_limit_error(c);}
  /* No application code runs while the borrowed backing is used. The owned JS
   * reference stays alive through the native call. Positive short counts are
   * returned unchanged; only whole-file wrappers retry a short JS result. */
  transfer(r,NULL,&request,data);
  pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);JS_FreeValue(c,ab);
  if(!active(r))return JS_EXCEPTION;
  if(request.error && !request.transferred)return request.error==-1 ? qaplet_node_limit_error(c) : os_error(c,request.error,file_syscall(operation),JS_UNDEFINED,request.origin);
  return JS_NewInt64(c,request.transferred);
}
qaplet_code qaplet_node_files_init(qaplet_runtime *r){
  JSContext *c=r->context;r->node_files_value=JS_UNDEFINED;
  pthread_mutex_lock(&r->mutex);int room=sizeof(node_files)<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  node_files *s=room ? qaplet_native_alloc_locked(r,sizeof(*s)) : NULL;pthread_mutex_unlock(&r->mutex);
  if(!room)return QAPLET_RESOURCE_LIMIT;if(!s)return QAPLET_MEMORY_LIMIT;r->node_files_state=s;
  JSValue factory=JS_Eval(c,node_files_source,sizeof(node_files_source)-1,"<qaplet:node-fs>",JS_EVAL_TYPE_GLOBAL);if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  /* Eager initialization occurs before any application code can mutate the
   * public modules. The factory captures these exact function references. */
  JSValue stream=qaplet_node_stream_value(r,"node:stream");
  if(JS_IsException(stream)){JS_FreeValue(c,factory);return QAPLET_MEMORY_LIMIT;}
  JSValue args[]={JS_NewCFunction(c,perform,"",6),r->node_path_value,r->node_url_value,r->node_buffer_exports,JS_NewInt64(c,r->node_resource_limits.whole_file_bytes),JS_NewBool(c,IsWindows()),JS_NewInt64(c,r->node_resource_limits.buffer_bytes<65536 ? r->node_resource_limits.buffer_bytes : 65536),r->node_abort_service,stream,r->node_stream_service};
  r->node_files_value=JS_Call(c,factory,JS_UNDEFINED,10,args);JS_FreeValue(c,args[0]);JS_FreeValue(c,args[4]);JS_FreeValue(c,args[6]);JS_FreeValue(c,stream);JS_FreeValue(c,factory);
  return JS_IsException(r->node_files_value) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_files_shutdown(qaplet_runtime *r){
  node_files *s=r->node_files_state;
  if(!s)return;
  s->waiting_closes=0;
  for(file_record *f=s->head,*next;f;f=next){
    next=f->next;
    if(r->context)JS_FreeValue(r->context,f->stream_close_callback);
    f->stream_close_callback=JS_UNDEFINED;
    if(f->token)close_record(r,f,NULL);
  }
}
void qaplet_node_files_release(qaplet_runtime *r){qaplet_node_files_shutdown(r);if(r->context){JS_FreeValue(r->context,r->node_files_value);r->node_files_value=JS_UNDEFINED;}node_files *s=r->node_files_state;if(s){s->released=1;if(!s->head){qaplet_native_free(r,s,sizeof(*s));r->node_files_state=NULL;}}}
JSValue qaplet_node_files_value(qaplet_runtime *r,const char *name){
  return JS_GetPropertyStr(r->context,r->node_files_value,!strcmp(name,"node:fs/promises") ? "promises" : "fs");
}
static const char *const names[]={"openSync","readSync","writeSync","closeSync","fsync","fsyncSync","readFileSync","writeFileSync","appendFileSync",
  "open","read","write","close","readFile","writeFile","appendFile","createReadStream","createWriteStream","ReadStream","WriteStream","promises",
  "stat","lstat","statSync","lstatSync","Stats","mkdir","mkdirSync","rename","renameSync","unlink","unlinkSync","access",
  "accessSync","existsSync","constants","readdir","readdirSync","Dirent","rm","rmSync","realpath","realpathSync",NULL};
static const char *const promise_names[]={"open","readFile","writeFile","appendFile","stat","lstat","mkdir","rename","unlink","access","readdir","realpath","rm",NULL};
static int initialize_exports(JSContext *c,JSModuleDef *m,const char *module,const char *const *exports){
  qaplet_runtime *r=JS_GetContextOpaque(c);
  JSValue object=qaplet_node_files_value(r,module);
  if(JS_IsException(object))return -1;
  for(;*exports;++exports)if(qaplet_node_builtin_set_export(c,m,object,*exports)<0){
    JS_FreeValue(c,object);return -1;
  }
  return qaplet_node_builtin_set_default(c,m,object);
}
static int initialize(JSContext *c,JSModuleDef *m){return initialize_exports(c,m,"node:fs",names);}
static int initialize_promises(JSContext *c,JSModuleDef *m){return initialize_exports(c,m,"node:fs/promises",promise_names);}
JSModuleDef *qaplet_node_files_load(qaplet_runtime *r,const char *name){
  int promises=!strcmp(name,"node:fs/promises");
  const char *const *exports=promises ? promise_names : names;
  JSModuleDef *m=JS_NewCModule(r->context,name,promises ? initialize_promises : initialize);
  if(!m || JS_AddModuleExport(r->context,m,"default")<0)return NULL;
  for(;*exports;++exports)if(JS_AddModuleExport(r->context,m,*exports)<0)return NULL;
  return m;
}
