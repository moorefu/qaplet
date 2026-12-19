/* SPDX-License-Identifier: MIT */
/* Private implementation of the NodeFiles owner. Semantics follow the pinned
 * Node 24.21.0 deps/uv/src/win/fs.c; NT calls use the locked Cosmopolitan ABI.
 * No CRT descriptor or native handle is exposed to application JavaScript. */
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/createfile.h"
#include <stdbool.h>
#include "libc/nt/struct/byhandlefileinformation.h"
#include "libc/fmt/wintime.internal.h"
/* Exact locked thunks: files.h itself duplicates the SID authority tag. */
extern bool32 FlushFileBuffers(int64_t);
extern bool32 GetFileInformationByHandle(int64_t,struct NtByHandleFileInformation *);
extern bool32 SetFileTime(int64_t,const struct NtFileTime *,const struct NtFileTime *,const struct NtFileTime *);
#include "libc/nt/memory.h"
#include "libc/nt/runtime.h"
#include "libc/nt/process.h"
#include "libc/nt/ntdll.h"
#include "libc/nt/nt/file.h"
#include "libc/nt/synchronization.h"
#include "libc/sysv/pib.h"
#include "libc/nt/enum/accessmask.h"
#include "libc/nt/enum/creationdisposition.h"
#include "libc/nt/enum/fileflagandattributes.h"
#include "libc/nt/enum/filesharemode.h"
#include "libc/nt/enum/filemapflags.h"
#include "libc/nt/enum/pageflags.h"
extern int __mkntpathat(int,const char *,char16_t *);
extern int __winerr(void);
extern int64_t __fix_enotdir(int64_t,char16_t *);

static int windows_close_handle(int64_t handle){return CloseHandle(handle);}
static file_error_origin windows_error_source(int error,file_error_origin origin){
  origin.windows_access_denied=IsWindows() && origin.observed && error==EACCES && GetLastError()==5;
  return origin;
}
static void reset_windows_open_error(void){
  if(IsWindows())SetLastError(0);
}
static file_error_origin windows_open_error(int error,file_error_origin origin){
  if(IsWindows() && origin.observed)origin.windows_error=GetLastError();
  origin.windows_access_denied=error==EACCES && origin.windows_error==5;
  return origin;
}
static int windows_error(file_error_origin *origin){
  uint32_t raw=GetLastError();
  __winerr();
  if(origin)*origin=(file_error_origin){.windows_error=raw,.observed=1,.windows_access_denied=raw==5};
  return errno;
}
static int windows_sync(file_record *f, file_error_origin *origin) {
  return FlushFileBuffers(f->handle) ? 0 : windows_error(origin);
}
static int windows_status_error(NtStatus status,file_error_origin *origin){
  SetLastError(RtlNtStatusToDosError(status));
  int error=windows_error(origin);
  if(origin){origin->windows_error=0;origin->ntstatus=status;}
  return error;
}
static int windows_extent(file_record *f,int64_t *size,file_error_origin *native){
  struct NtByHandleFileInformation info;
  if(!GetFileInformationByHandle(f->handle,&info)){windows_error(native);return -1;}
  *size=((uint64_t)info.nFileSizeHigh<<32)|info.nFileSizeLow;
  f->directory=!!(info.dwFileAttributes&kNtFileAttributeDirectory);return 0;
}
static int windows_stat(file_record *f,struct stat *st,file_error_origin *native){
  struct NtByHandleFileInformation info;
  if(!GetFileInformationByHandle(f->handle,&info)){windows_error(native);return -1;}
  int directory=info.dwFileAttributes&kNtFileAttributeDirectory;
  int readonly=info.dwFileAttributes&kNtFileAttributeReadonly;
  st->st_mode=(directory ? S_IFDIR|0111 : S_IFREG)|(readonly ? 0444 : 0666);
  st->st_size=(uint64_t)info.nFileSizeHigh<<32|info.nFileSizeLow;
  st->st_ino=(uint64_t)info.nFileIndexHigh<<32|info.nFileIndexLow;
  st->st_dev=info.dwVolumeSerialNumber;
  st->st_nlink=info.nNumberOfLinks;
  st->st_atim=FileTimeToTimeSpec(info.ftLastAccessFileTime);
  st->st_mtim=FileTimeToTimeSpec(info.ftLastWriteFileTime);
  st->st_birthtim=FileTimeToTimeSpec(info.ftCreationFileTime);
  st->st_ctim=st->st_mtim;
  return 0;
}
/* Reservations constrain admission but are not actual handles or peaks. */
static void windows_handle_created(qaplet_runtime *r,file_record *f){
  pthread_mutex_lock(&r->mutex);--r->native_reserved_handles;--f->reserved_handles;
  ++r->native_handles;++f->held_handles;
  if(r->native_handles>r->native_handles_peak)r->native_handles_peak=r->native_handles;
  pthread_mutex_unlock(&r->mutex);
}
/* Count successful native creations. An empty file never retains a section.
 * Resize reuses a successfully closed section's reserved slot. */
static int windows_section(qaplet_runtime *r,file_record *f,int64_t size,int admitted,file_error_origin *native){
  if(!admitted){
    pthread_mutex_lock(&r->mutex);int room=qaplet_native_handles_room_locked(r,1);
    if(room){++r->native_reserved_handles;++f->reserved_handles;}
    pthread_mutex_unlock(&r->mutex);if(!room)return -2;
  }
  uint32_t protection=(f->windows_flags&NODE_ACCESS)==NODE_RDONLY ? kNtPageReadonly : kNtPageReadwrite;
  f->section=CreateFileMapping(f->handle,NULL,protection,(uint64_t)size>>32,size,NULL);
  if(!f->section){
    int error=windows_error(native);pthread_mutex_lock(&r->mutex);--r->native_reserved_handles;--f->reserved_handles;pthread_mutex_unlock(&r->mutex);errno=error;return -1;
  }
  windows_handle_created(r,f);
  f->size=size;return 0;
}
static int windows_open(qaplet_runtime *r,file_record *f,const char *path,unsigned mode,file_error_origin *native){
  mode&=~__get_pib()->umask;
  uint32_t bits=f->windows_flags,access,attributes=kNtFileFlagBackupSemantics|kNtFileAttributeNormal;
  int kind=bits&NODE_ACCESS,disposition;
  /* Invalid access is selected before the remaining option checks in libuv. */
  if(kind==NODE_ACCESS || ((bits&(NODE_SEQUENTIAL|NODE_RANDOM))==(NODE_SEQUENTIAL|NODE_RANDOM)) || ((bits&NODE_TRUNC)&&!(bits&NODE_CREAT))){*native=FILE_ERROR_ADAPTER;errno=EINVAL;return -1;}
  if(bits&NODE_FILEMAP){if(kind==NODE_WRONLY || (bits&NODE_APPEND))kind=NODE_RDWR;}
  access=kind==NODE_RDONLY ? kNtFileGenericRead : kind==NODE_WRONLY ? kNtFileGenericWrite : kNtFileGenericRead|kNtFileGenericWrite;
  if((bits&NODE_APPEND) && !(bits&NODE_FILEMAP))access=(access&~kNtFileWriteData)|kNtFileAppendData;
  if(bits&NODE_CREAT){disposition=bits&NODE_EXCL ? kNtCreateNew : bits&NODE_TRUNC ? kNtCreateAlways : kNtOpenAlways;}
  else disposition=kNtOpenExisting;
  if((bits&NODE_CREAT) && !(mode&0200))attributes|=kNtFileAttributeReadonly;
  if(bits&NODE_TEMPORARY){access|=kNtDelete;attributes|=kNtFileFlagDeleteOnClose|kNtFileAttributeTemporary;}
  if(bits&NODE_SHORT_LIVED)attributes|=kNtFileAttributeTemporary;
  if(bits&NODE_SEQUENTIAL)attributes|=kNtFileFlagSequentialScan;
  if(bits&NODE_RANDOM)attributes|=kNtFileFlagRandomAccess;
  char16_t wide[PATH_MAX];
  if(__mkntpathat(AT_FDCWD,path,wide)<0)return -1;
  /* NULL security attributes create a non-inheritable native handle. */
  f->handle=CreateFile(wide,access,kNtFileShareRead|kNtFileShareWrite|kNtFileShareDelete,NULL,disposition,attributes,0);
  if(f->handle==-1){
    if(GetLastError()==80 && (bits&NODE_CREAT) && !(bits&NODE_EXCL)){
      *native=(file_error_origin){.windows_error=80,.observed=1};errno=EISDIR;
    }else if(bits==NODE_EXISTING_READ){
      /* Preserve openat's parent classification and capture both errors
       * at the same boundary as the descriptor path. */
      __winerr();
      __fix_enotdir(-1,wide);
      *native=windows_open_error(errno,FILE_ERROR_NATIVE);
    }else windows_error(native);
    return -1;
  }
  windows_handle_created(r,f);
  int64_t size;if(windows_extent(f,&size,native))return -1;
  if((bits&NODE_FILEMAP) && !f->directory && size){int code=windows_section(r,f,size,f->reserved_handles!=0,native);if(code)return code;}
  /* Empty/directory opens retire the unused worst-case section reservation
   * before returning. It never counts as an actual HANDLE or carries into I/O. */
  pthread_mutex_lock(&r->mutex);r->native_reserved_handles-=f->reserved_handles;f->reserved_handles=0;pthread_mutex_unlock(&r->mutex);
  f->size=size;return 0;
}
/* A failed unmap is not a release. Its pointer and charged virtual bytes stay
 * owned; no later operation or shutdown retries an uncertain native resource. */
static int windows_unmap(qaplet_runtime *r,file_record *f,file_error_origin *native){
  if(!UnmapViewOfFile(f->view)){
    int error=windows_error(native);f->view_uncertain=1;f->uncertain=1;
    pthread_mutex_lock(&r->mutex);++r->native_retained;
    if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}
    pthread_mutex_unlock(&r->mutex);return error;
  }
  pthread_mutex_lock(&r->mutex);r->snapshot.native_current_bytes-=f->view_bytes;pthread_mutex_unlock(&r->mutex);
  f->view=NULL;f->view_bytes=0;return 0;
}
/* Return -2 for an admission refusal, -1/errno for an actual operation error.
 * The mapping object itself consumes one handle. OS file cache storage remains
 * external; the actual rounded mapped address range consumes native storage. */
static ssize_t windows_io(qaplet_runtime *r,file_record *f,void *data,size_t length,int64_t position,int writing,file_error_origin *native){
  uint32_t bits=f->windows_flags;
  if(writing && bits==NODE_EXISTING_READ){*native=FILE_ERROR_ADAPTER;errno=EBADF;return -1;}
  if(f->directory){*native=FILE_ERROR_ADAPTER;errno=EISDIR;return -1;}
  if(bits&NODE_FILEMAP){
    if((writing && (bits&NODE_ACCESS)==NODE_RDONLY) || (!writing && (bits&NODE_ACCESS)==NODE_WRONLY)){*native=FILE_ERROR_ADAPTER;errno=EBADF;return -1;}
    int64_t at=writing && (bits&NODE_APPEND) ? f->size : position==-1 ? f->cursor : position;
    if(!writing){if(at>=f->size)return 0;if((uint64_t)length>(uint64_t)(f->size-at))length=f->size-at;}
    if(!length)return 0;
    if(at<0 || (uint64_t)at>INT64_MAX-length){*native=FILE_ERROR_ADAPTER;errno=EINVAL;return -1;}
    /* Windows allocation granularity is 64 KiB; views are page rounded. The
     * locked Windows x86_64 target has a 4 KiB page. */
    uint64_t offset=(uint64_t)at&65535,base=at-offset;
    size_t charge=(offset+length+4095)&~(size_t)4095;
    int grow=writing && at+(int64_t)length>f->size;
    int create=grow || !f->section,extra=create && !f->section;
    pthread_mutex_lock(&r->mutex);
    int room=charge<=r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes && (!extra || qaplet_native_handles_room_locked(r,1));
    if(room){if(extra){++r->native_reserved_handles;++f->reserved_handles;}r->snapshot.native_current_bytes+=charge;if(r->snapshot.native_current_bytes>r->snapshot.native_peak_bytes)r->snapshot.native_peak_bytes=r->snapshot.native_current_bytes;}
    pthread_mutex_unlock(&r->mutex);
    if(!room)return -2;
    f->view_bytes=charge;
    if(create){
      if(f->section){
        if(!CloseHandle(f->section)){
          int error=windows_error(native);
          /* Preserve the identity; close_record must not retry it. */
          f->section_uncertain=1;f->uncertain=1;
          pthread_mutex_lock(&r->mutex);--r->native_handles;--f->held_handles;++r->native_uncertain_handles;
          if(!r->cleanup_reason){r->cleanup_reason=QAPLET_IO_ERROR;r->cleanup_error=error;r->process_cleanup_error_domain=QAPLET_ERROR_DOMAIN_ERRNO;}
          pthread_mutex_unlock(&r->mutex);errno=error;goto failed_before_view;
        }
        f->section=0;
        pthread_mutex_lock(&r->mutex);--r->native_handles;--f->held_handles;++r->native_reserved_handles;++f->reserved_handles;pthread_mutex_unlock(&r->mutex);
      }
      if(windows_section(r,f,grow ? at+length : f->size,1,native))goto failed_before_view;
    }
    f->view=MapViewOfFileEx(f->section,writing ? kNtFileMapWrite : kNtFileMapRead,base>>32,base,offset+length,NULL);
    if(!f->view){windows_error(native);goto failed_before_view;}
    /* The kernel copies within this process, returning real NT paging/access
     * failures instead of letting an in-page exception escape the C owner. */
    size_t copied=0;
    int status=NtReadVirtualMemory(GetCurrentProcess(),writing ? data : (char *)f->view+offset,
      writing ? (char *)f->view+offset : data,length,&copied);
    int error=0;file_error_origin origin=FILE_ERROR_NATIVE;
    if(status)error=windows_status_error(status,&origin);
    if(!error && writing && !FlushViewOfFile(f->view,0))error=windows_error(&origin);
    file_error_origin unmap_origin=FILE_ERROR_NATIVE;
    int unmap_error=windows_unmap(r,f,&unmap_origin);if(!error){error=unmap_error;origin=unmap_origin;}
    if(error){*native=origin;errno=error;return -1;}
    if(position==-1)f->cursor=at+length;
    if(writing){struct NtFileTime now;GetSystemTimeAsFileTime(&now);SetFileTime(f->handle,NULL,NULL,&now);}
    return copied;
failed_before_view:
    pthread_mutex_lock(&r->mutex);r->snapshot.native_current_bytes-=f->view_bytes;pthread_mutex_unlock(&r->mutex);f->view_bytes=0;return -1;
  }
  int64_t at=position==-1 ? f->cursor : position;
  struct NtOverlapped overlapped={0};overlapped.Pointer=at;
  uint32_t done=0;
  int result=writing ? WriteFile(f->handle,data,length,&done,&overlapped) : ReadFile(f->handle,data,length,&done,&overlapped);
  if(!result && !done){uint32_t error=GetLastError();if(!writing && (error==38 || error==109))return 0;windows_error(native);return -1;}
  if(position<0){if(writing && (bits&NODE_APPEND)){int64_t size;if(!windows_extent(f,&size,native))f->cursor=size;}else f->cursor=at+done;}
  return done;
}
#else
/* Native development checks run on POSIX; the Windows branch is unreachable. */
static int windows_close_handle(int64_t handle){(void)handle;return 0;}
static file_error_origin windows_error_source(int error,file_error_origin origin){(void)error;return origin;}
static void reset_windows_open_error(void){}
static file_error_origin windows_open_error(int error,file_error_origin origin){(void)error;return origin;}
static int windows_error(file_error_origin *native){(void)native;return ENOSYS;}
static int windows_sync(file_record *f,file_error_origin *origin){(void)f;(void)origin;return ENOSYS;}
static int windows_extent(file_record *f,int64_t *size,file_error_origin *native){(void)f;(void)size;(void)native;errno=ENOSYS;return -1;}
static int windows_stat(file_record *f,struct stat *st,file_error_origin *native){(void)f;(void)st;(void)native;errno=ENOSYS;return -1;}
static int windows_open(qaplet_runtime *r,file_record *f,const char *path,unsigned mode,file_error_origin *native){(void)r;(void)f;(void)path;(void)mode;(void)native;errno=ENOSYS;return -1;}
static ssize_t windows_io(qaplet_runtime *r,file_record *f,void *data,size_t length,int64_t position,int writing,file_error_origin *native){(void)r;(void)f;(void)data;(void)length;(void)position;(void)writing;(void)native;errno=ENOSYS;return -1;}
#endif
