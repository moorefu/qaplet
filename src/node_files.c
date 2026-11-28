/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_files.h"
#include "node_resources.h"
#include "node_files_source.h"
#include "node_module_store.h"
#include "node_os_error.h"
#include "pipe_write.h"
#include <stdatomic.h>
#include <dirent.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
/* Locked Cosmopolitan dispatch ABIs. Numeric Linux flags keep kernel
 * semantics; the Windows dispatch still owns its fd table. */
extern int __sys_openat(int,const char *,int,unsigned);
extern int sys_open_nt(int,const char *,uint32_t,int32_t);

/* Private protocol; mirrored by the provider constants in node_files.js. */
enum file_operation {FILE_OPEN=0,FILE_READ=1,FILE_WRITE=2,FILE_CLOSE=3,
  FILE_VALIDATE_FLAGS=4,FILE_REMAINING=5,FILE_VALIDATE_PATH=6,FILE_IS_NATIVE_ERROR=7,
  FILE_STAT=16,FILE_LSTAT=17,FILE_MKDIR=18,FILE_RENAME=19,FILE_UNLINK=20,FILE_ACCESS=21,FILE_EXISTS=22,
  FILE_READDIR=23,FILE_MKDIR_RECURSIVE=24,FILE_RM=25,FILE_REALPATH=26};
enum file_error_source {FILE_ERROR_ADAPTER=0,FILE_ERROR_NATIVE=1,FILE_ERROR_WINDOWS_ACCESS_DENIED=2};
enum windows_flags {NODE_RDONLY=0,NODE_WRONLY=1,NODE_RDWR=2,NODE_ACCESS=3,
  NODE_APPEND=8,NODE_CREAT=256,NODE_TRUNC=512,NODE_EXCL=1024,NODE_FILEMAP=0x20000000,NODE_TEMPORARY=0x40,
  NODE_SHORT_LIVED=0x1000,NODE_SEQUENTIAL=0x20,NODE_RANDOM=0x10,
  NODE_PUBLIC_WINDOWS=NODE_FILEMAP|NODE_TEMPORARY|NODE_SHORT_LIVED|NODE_SEQUENTIAL|NODE_RANDOM};
typedef struct file_record {
  struct file_record *next;
  int token,fd,uncertain,streaming;
  /* Extension handles never enter the CRT fd table or escape this owner. */
  uint32_t windows_flags;int held_handles,reserved_handles,directory,view_uncertain,section_uncertain,handle_uncertain;
  int64_t handle,section,cursor,size;
  void *view;size_t view_bytes;
} file_record;
typedef struct {file_record *head;uint64_t count;} node_files;
/* Tokens are issued once in the process lifetime, never host descriptor values.
 * Exhaustion refuses admission before the open (and possible truncation). */
static _Atomic uint64_t next_token=3;
static int issue(void){uint64_t n=atomic_load(&next_token);while(n<=INT_MAX){if(atomic_compare_exchange_weak(&next_token,&n,n+1))return n;}return -1;}
static JSValue bad(JSContext *c,const char *code,int range){
  if(range)JS_ThrowRangeError(c,"File argument out of range");else JS_ThrowTypeError(c,"Invalid file argument");
  JSValue e=JS_GetException(c);if(JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,code),JS_PROP_C_W_E)<0){JS_FreeValue(c,e);return JS_EXCEPTION;}return JS_Throw(c,e);
}
static JSValue file_os_error(JSContext *c,int error,const char *syscall,JSValueConst path,JSValueConst dest,int native){
  qaplet_runtime *r=JS_GetContextOpaque(c);const char *name="UNKNOWN";int number=-error;
  qaplet_node_os_identity(error,native==FILE_ERROR_WINDOWS_ACCESS_DENIED,&name,&number);
  JSValue e=JS_NewError(c);if(JS_IsException(e))return e;
  JS_DefinePropertyValueStr(c,e,"message",JS_NewString(c,"File operation failed"),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"code",JS_NewString(c,name),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"errno",JS_NewInt32(c,number),JS_PROP_C_W_E);
  JS_DefinePropertyValueStr(c,e,"syscall",JS_NewString(c,syscall),JS_PROP_C_W_E);
  if(!JS_IsUndefined(path))JS_DefinePropertyValueStr(c,e,"path",JS_DupValue(c,path),JS_PROP_C_W_E);
  if(!JS_IsUndefined(dest))JS_DefinePropertyValueStr(c,e,"dest",JS_DupValue(c,dest),JS_PROP_C_W_E);
  /* Actual native errors stay in their native domain; ordinary OS refusals do
   * not become a core first cause. Queries do not execute application getters. */
  if(native){pthread_mutex_lock(&r->mutex);r->node_os_file_error=error;pthread_mutex_unlock(&r->mutex);}
  return JS_Throw(c,e);
}
static JSValue os_error(JSContext *c,int error,const char *syscall,JSValueConst path,int native){
  return file_os_error(c,error,syscall,path,JS_UNDEFINED,native);
}
static int active(qaplet_runtime *r){if(!qaplet_execution_check(r))return 1;JS_ThrowInternalError(r->context,"Runtime execution has terminated");return 0;}
static file_record *find(node_files *s,int token){for(file_record *f=s->head;f;f=f->next)if(f->token==token && !f->uncertain)return f;return NULL;}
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
static int open_file(const char *path,int flags,unsigned mode,int numeric,int *native_error){
  *native_error=1;
  if(numeric && IsWindows()){
    /* libuv uses TRUNCATE_EXISTING without Cosmo's CREATE_ALWAYS fallback.
     * Windows rejects that disposition. This is an adapter refusal, not an
     * observed OS error; all ordinary admission has already completed. */
    if((flags&O_ACCMODE)==O_ACCMODE || ((flags&O_TRUNC)&&!(flags&O_CREAT))){*native_error=0;errno=EINVAL;return -1;}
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
static void unlink_record(qaplet_runtime *r,file_record *f){node_files *s=r->node_files_state;file_record **link=&s->head;while(*link!=f)link=&(*link)->next;*link=f->next;--s->count;pthread_mutex_lock(&r->mutex);--r->node_files_current;pthread_mutex_unlock(&r->mutex);qaplet_native_free(r,f,sizeof(*f));}
/* A failed close revokes authority but cannot prove physical retirement. Keep
 * the record and both finite resource responsibilities; never retry the raw fd. */
static int close_record(qaplet_runtime *r,file_record *f,int *native){
  f->token=0;int error=0,uncertain=0,held=f->windows_flags ? f->held_handles : 1;
  if(f->windows_flags){
    if(f->section && !f->section_uncertain){if(!windows_close_handle(f->section)){error=windows_error(native);++uncertain;f->section_uncertain=1;}else f->section=0;}
    if(f->handle!=-1 && !f->handle_uncertain){if(!windows_close_handle(f->handle)){if(!error)error=windows_error(native);++uncertain;f->handle_uncertain=1;}else f->handle=-1;}
    f->held_handles=0;
  }else{int old=f->fd;f->fd=-1;if(close(old)){error=errno;if(native)*native=windows_error_source(error,*native);++uncertain;}}
  pthread_mutex_lock(&r->mutex);r->native_handles-=held;
  r->native_reserved_handles-=f->reserved_handles;f->reserved_handles=0;
  if(uncertain){f->uncertain=1;r->native_uncertain_handles+=uncertain;}
  if(error && !r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}
  pthread_mutex_unlock(&r->mutex);
  if(!f->uncertain)unlink_record(r,f);return error;
}
static JSValue perform(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;qaplet_runtime *r=JS_GetContextOpaque(c);node_files *s=r->node_files_state;int32_t op;
  if(JS_ToInt32(c,&op,argv[0]))return JS_EXCEPTION;
  if(op==FILE_STAT || op==FILE_LSTAT)return file_stat(c,r,op,argv[1],argv[2],argv[3]);
  if(op>=FILE_MKDIR && op<=FILE_EXISTS)return file_mutation(c,r,op,argv);
  if(op==FILE_READDIR)return file_readdir(c,r,argv[1],argv[2],JS_ToBool(c,argv[3]));
  if(op==FILE_MKDIR_RECURSIVE)return file_mkdir_recursive(c,r,argv[1],argv[2],argv[3],argv[4]);
  if(op==FILE_RM)return file_rm(c,r,argv[1],argv[2],JS_ToBool(c,argv[3]),JS_ToBool(c,argv[4]));
  if(op==FILE_REALPATH)return file_realpath(c,r,argv[1]);
  if(op==FILE_IS_NATIVE_ERROR){
    pthread_mutex_lock(&r->mutex);int terminated=r->snapshot.termination_reason!=QAPLET_OK;pthread_mutex_unlock(&r->mutex);
    /* A latched allocation/core failure can never become the empty-view
     * RangeError fallback, even if exception construction was interrupted. */
    return JS_NewBool(c,!terminated && JS_IsError(c,argv[1]));
  }
  if(op==FILE_VALIDATE_PATH){
    if(!active(r))return JS_EXCEPTION;
    JSValue units=JS_GetPropertyStr(c,argv[1],"length");uint32_t count;
    if(JS_IsException(units)||JS_ToUint32(c,&count,units)){JS_FreeValue(c,units);return JS_EXCEPTION;}JS_FreeValue(c,units);
    if(count>r->node.limits.path_bytes)return qaplet_node_limit_error(c);
    size_t bytes;const char *text=JS_ToCStringLen(c,&bytes,argv[1]);if(!text)return JS_EXCEPTION;
    int valid=qaplet_utf8_valid(text,bytes)&&!memchr(text,0,bytes);JS_FreeCString(c,text);
    if(bytes>r->node.limits.path_bytes)return qaplet_node_limit_error(c);
    return valid?JS_UNDEFINED:bad(c,"ERR_INVALID_ARG_VALUE",0);
  }
  if(op==FILE_VALIDATE_FLAGS){int result;if(flags(c,argv[1],&result))return JS_EXCEPTION;return JS_UNDEFINED;}
  if(op==FILE_OPEN){
    if(!active(r))return JS_EXCEPTION;int native_flags;if(flags(c,argv[2],&native_flags))return JS_EXCEPTION;
    uint32_t extension=0,original=0;
    if(IsWindows() && JS_IsNumber(argv[2])){int32_t bits;if(JS_ToInt32(c,&bits,argv[2]))return JS_EXCEPTION;original=bits;extension=original&NODE_PUBLIC_WINDOWS;}
    /* FILEMAP|TEMPORARY admits its worst-case file+section responsibility
     * before CREATE/TRUNC or delete-on-close. Unused capacity is not a handle. */
    unsigned handles=extension && (original&(NODE_TEMPORARY|NODE_FILEMAP))==(NODE_TEMPORARY|NODE_FILEMAP) ? 2 : 1;
    uint32_t mode;if(JS_ToUint32(c,&mode,argv[3]))return JS_EXCEPTION;
    size_t n;const char *text=JS_ToCStringLen(c,&n,argv[1]);if(!text)return JS_EXCEPTION;
    if(n>r->node.limits.path_bytes){JS_FreeCString(c,text);return qaplet_node_limit_error(c);}
    if(memchr(text,0,n)||!qaplet_utf8_valid(text,n)){JS_FreeCString(c,text);return bad(c,"ERR_INVALID_ARG_VALUE",0);}
    /* CString storage is engine-accounted. Physical spelling is a bounded
     * native copy, admitted along with the record before any filesystem effect. */
    pthread_mutex_lock(&r->mutex);
    int room=r->node_files_current<r->node_resource_limits.file_descriptors && qaplet_native_handles_room_locked(r,handles) && sizeof(file_record)+n+2<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
    file_record *f=room ? qaplet_native_alloc_locked(r,sizeof(*f)) : NULL;
    char *physical=f ? qaplet_native_alloc_locked(r,n+2) : NULL;
    pthread_mutex_unlock(&r->mutex);
    if(!room || !f || !physical){JS_FreeCString(c,text);if(f)qaplet_native_free(r,f,sizeof(*f));return !room ? qaplet_node_limit_error(c) : JS_ThrowOutOfMemory(c);}
    memcpy(physical,text,n+1);JS_FreeCString(c,text);
    if(IsWindows()){
      for(size_t i=0;i<n;++i)if(physical[i]=='\\')physical[i]='/';
      if(n>=3 && physical[1]==':' && physical[2]=='/'){physical[1]=physical[0];physical[0]='/';}
    }
    int token=issue();if(token<0){qaplet_native_free(r,physical,n+2);qaplet_native_free(r,f,sizeof(*f));return qaplet_node_limit_error(c);}
    if(!active(r)){qaplet_native_free(r,physical,n+2);qaplet_native_free(r,f,sizeof(*f));return JS_EXCEPTION;}
    pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_reserve_locked(r,0);
    if(!code && (r->node_files_current>=r->node_resource_limits.file_descriptors || !qaplet_native_handles_room_locked(r,handles))){qaplet_operation_retire_locked(r,0);code=QAPLET_RESOURCE_LIMIT;}
    if(!code){r->native_reserved_handles+=handles;
      ++r->node_files_current;if(r->node_files_current>r->node_files_peak)r->node_files_peak=r->node_files_current;++s->count;}
    pthread_mutex_unlock(&r->mutex);
    if(code){qaplet_native_free(r,physical,n+2);qaplet_native_free(r,f,sizeof(*f));return qaplet_node_limit_error(c);}
    *f=(file_record){.next=s->head,.token=token,.fd=-1,.handle=-1,.windows_flags=extension ? original : 0,.reserved_handles=handles};s->head=f;
    int native_error=1,raw,error;
    if(extension)raw=windows_open(r,f,physical,mode,&native_error);
    else {raw=open_file(physical,native_flags|O_CLOEXEC,mode,JS_IsNumber(argv[2]),&native_error);f->fd=raw;
      pthread_mutex_lock(&r->mutex);--r->native_reserved_handles;--f->reserved_handles;
      if(raw>=0){++r->native_handles;f->held_handles=1;if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;}
      pthread_mutex_unlock(&r->mutex);}
    error=raw<0 ? errno : 0;if(!extension&&raw<0)native_error=windows_error_source(error,native_error);
    struct stat status;f->streaming=!extension && raw>=0 && fstat(raw,&status)==0 && S_ISFIFO(status.st_mode);qaplet_native_free(r,physical,n+2);
    pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(raw<0){if(extension)close_record(r,f,NULL);else unlink_record(r,f);return raw==-2 ? qaplet_node_limit_error(c) : os_error(c,error,"open",IsWindows() ? argv[1] : argv[4],native_error);}
    if(!active(r)){close_record(r,f,NULL);return JS_EXCEPTION;}return JS_NewInt32(c,token);
  }
  int32_t token;if(JS_ToInt32(c,&token,argv[1]))return JS_EXCEPTION;
  file_record *f=find(s,token);if(!f)return os_error(c,EBADF,op==FILE_CLOSE ? "close" : op==FILE_READ ? "read" : op==FILE_REMAINING ? (JS_ToBool(c,argv[2]) ? "read" : "fstat") : "write",JS_UNDEFINED,0);
  if(op==FILE_CLOSE){int origin=FILE_ERROR_NATIVE;int error=close_record(r,f,&origin);if(error)return os_error(c,error,"close",JS_UNDEFINED,origin);return active(r) ? JS_UNDEFINED : JS_EXCEPTION;}
  if(!active(r))return JS_EXCEPTION;
  if(op==FILE_REMAINING){
    pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_reserve_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(code)return qaplet_node_limit_error(c);
    struct stat status;int64_t extent=0;int native_error=FILE_ERROR_NATIVE;int failed=f->windows_flags ? windows_extent(f,&extent,&native_error) : fstat(f->fd,&status),error=failed ? errno : 0;
    if(!f->windows_flags&&failed)native_error=windows_error_source(error,native_error);
    if(!f->windows_flags && !failed)extent=status.st_size;
    off_t cursor=f->windows_flags ? (f->directory ? -1 : f->cursor) : !failed && S_ISREG(status.st_mode) ? lseek(f->fd,0,SEEK_CUR) : -1;
    pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);
    if(!active(r))return JS_EXCEPTION;if(error)return os_error(c,error,JS_ToBool(c,argv[2]) ? "read" : "fstat",JS_UNDEFINED,native_error);
    if(cursor<0 || cursor>=extent)return JS_NewInt32(c,0);
    uint64_t remaining=(uint64_t)(extent-cursor);
    if(remaining>r->node_resource_limits.whole_file_bytes)remaining=r->node_resource_limits.whole_file_bytes+1;
    return JS_NewInt64(c,remaining);
  }
  uint64_t start,length;int64_t position;
  if(JS_ToIndex(c,&start,argv[3]) || JS_ToIndex(c,&length,argv[4]) || (JS_IsBigInt(c,argv[5]) ? JS_ToBigInt64(c,&position,argv[5]) : JS_ToInt64(c,&position,argv[5])))return JS_EXCEPTION;
  size_t offset=0,stale,element,backing=0;JSValue ab=JS_UNDEFINED;unsigned char *data=NULL;
  /* An empty write still validates the owned file/OS access mode. Detached
   * zero-byte views need no backing pointer and cannot authorize any bytes. */
  if(!JS_IsNull(argv[2]) || length){
    ab=JS_GetTypedArrayBuffer(c,argv[2],&offset,&stale,&element);if(JS_IsException(ab))return ab;
    JSValue size=JS_Call(c,r->typed_array_byte_length,argv[2],0,NULL);double actual;
    if(JS_IsException(size)||JS_ToFloat64(c,&actual,size)){JS_FreeValue(c,ab);JS_FreeValue(c,size);return JS_EXCEPTION;}JS_FreeValue(c,size);
    data=JS_GetArrayBuffer(c,&backing,ab);
    if(!data && JS_HasException(c)){JS_FreeValue(c,ab);return JS_EXCEPTION;}
    if((!data && backing)||offset>backing||actual<0 || (uint64_t)actual>backing-offset || start>(uint64_t)actual || length>(uint64_t)actual-start){JS_FreeValue(c,ab);return bad(c,"ERR_OUT_OF_RANGE",1);}
  }
  pthread_mutex_lock(&r->mutex);qaplet_code code=qaplet_operation_reserve_locked(r,0);pthread_mutex_unlock(&r->mutex);
  if(code){JS_FreeValue(c,ab);return qaplet_node_limit_error(c);}
  /* No application code runs while the borrowed backing is used. The owned JS
   * reference stays alive through the native call. Positive short counts are
   * returned unchanged; only whole-file wrappers retry a short JS result. */
  ssize_t got=0;uint64_t done=0;int error=0,native_error=1;
  if(!f->windows_flags && op==FILE_WRITE && position< -1 && IsWindows()){position=lseek(f->fd,0,SEEK_CUR);if(position<0)position=-1;}
  do {
    size_t chunk=length-done;if(chunk>r->m2_limits.io_block_bytes)chunk=r->m2_limits.io_block_bytes;
    void *span=data ? data+offset+start+done : NULL;
    do {if(f->windows_flags)got=windows_io(r,f,span,chunk,position<0 ? ((f->windows_flags&NODE_FILEMAP) ? position : -1) : position+done,op==FILE_WRITE,&native_error);
        else if(op==FILE_READ)got=position<0 ? read(f->fd,span,chunk) : pread(f->fd,span,chunk,position+done);
        else got=position<0 ? qaplet_pipe_write(f->fd,span,chunk) : pwrite(f->fd,span,chunk,position+done);
    }while(got==-1 && errno==EINTR && active(r));
    if(got<0){error=got==-2 ? -1 : errno;if(!f->windows_flags&&got==-1)native_error=windows_error_source(error,native_error);break;}done+=got;
    if(!active(r) || (uint64_t)got<chunk || f->streaming)break;
  }while(done<length);
  pthread_mutex_lock(&r->mutex);qaplet_operation_retire_locked(r,0);pthread_mutex_unlock(&r->mutex);JS_FreeValue(c,ab);
  if(!active(r))return JS_EXCEPTION;
  return error==-1 && !done ? qaplet_node_limit_error(c) : error && !done ? os_error(c,error,op==FILE_READ ? "read" : "write",JS_UNDEFINED,native_error) : JS_NewInt64(c,done);
}
qaplet_code qaplet_node_files_init(qaplet_runtime *r){
  JSContext *c=r->context;r->node_files_value=JS_UNDEFINED;
  pthread_mutex_lock(&r->mutex);int room=sizeof(node_files)<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes;
  node_files *s=room ? qaplet_native_alloc_locked(r,sizeof(*s)) : NULL;pthread_mutex_unlock(&r->mutex);
  if(!room)return QAPLET_RESOURCE_LIMIT;if(!s)return QAPLET_MEMORY_LIMIT;r->node_files_state=s;
  JSValue factory=JS_Eval(c,node_files_source,sizeof(node_files_source)-1,"<qaplet:node-fs>",JS_EVAL_TYPE_GLOBAL);if(JS_IsException(factory))return QAPLET_MEMORY_LIMIT;
  /* Eager initialization occurs before any application code can mutate the
   * public modules. The factory captures these exact function references. */
  JSValue args[]={JS_NewCFunction(c,perform,"",6),r->node_path_value,r->node_url_value,r->node_buffer_exports,JS_NewInt64(c,r->node_resource_limits.whole_file_bytes),JS_NewBool(c,IsWindows()),JS_NewInt64(c,r->node_resource_limits.buffer_bytes<65536 ? r->node_resource_limits.buffer_bytes : 65536)};
  r->node_files_value=JS_Call(c,factory,JS_UNDEFINED,7,args);JS_FreeValue(c,args[0]);JS_FreeValue(c,args[4]);JS_FreeValue(c,args[6]);JS_FreeValue(c,factory);
  return JS_IsException(r->node_files_value) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_files_shutdown(qaplet_runtime *r){node_files *s=r->node_files_state;if(!s)return;file_record *f=s->head;while(f){file_record *next=f->next;if(f->token)close_record(r,f,NULL);f=next;}}
void qaplet_node_files_release(qaplet_runtime *r){qaplet_node_files_shutdown(r);if(r->context){JS_FreeValue(r->context,r->node_files_value);r->node_files_value=JS_UNDEFINED;}node_files *s=r->node_files_state;if(s && !s->head){qaplet_native_free(r,s,sizeof(*s));r->node_files_state=NULL;}}
JSValue qaplet_node_files_value(qaplet_runtime *r){return JS_DupValue(r->context,r->node_files_value);}
static const char *names[]={"openSync","readSync","writeSync","closeSync","readFileSync","writeFileSync","appendFileSync",
  "statSync","lstatSync","Stats","mkdirSync","renameSync","unlinkSync","accessSync","existsSync","constants","readdirSync","Dirent","rmSync","realpathSync"};
static int initialize(JSContext *c,JSModuleDef *m){
  qaplet_runtime *r=JS_GetContextOpaque(c);
  for(size_t i=0;i<sizeof(names)/sizeof(*names);++i)
    if(qaplet_node_builtin_set_export(c,m,r->node_files_value,names[i])<0)return -1;
  return qaplet_node_builtin_set_default(c,m,qaplet_node_files_value(r));
}
JSModuleDef *qaplet_node_files_load(qaplet_runtime *r,const char *name){JSModuleDef *m=JS_NewCModule(r->context,name,initialize);if(!m||JS_AddModuleExport(r->context,m,"default")<0)return NULL;for(size_t i=0;i<sizeof(names)/sizeof(*names);++i)if(JS_AddModuleExport(r->context,m,names[i])<0)return NULL;return m;}
