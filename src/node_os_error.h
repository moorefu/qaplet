/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_OS_ERROR_H
#define QAPLET_NODE_OS_ERROR_H
#include <errno.h>
#include "libc/dce.h"
#include "qaplet.h"
/* Retain the shim errno independently from an observed Win32 error or NTSTATUS. */
void qaplet_record_node_file_error(qaplet_runtime *,int,uint32_t,int32_t);
/* Public Node identity is independent of the retained native errno. */
static inline void qaplet_node_os_identity(int error,int windows_access_denied,const char **code,int *value) {
  const char *name="UNKNOWN";int number=-error;
#define ERR(e,w) case e:name=#e;if(IsWindows())number=w;break
  switch(error){ERR(EFAULT,-4074);ERR(ENOENT,-4058);ERR(EACCES,-4092);ERR(EPERM,-4048);ERR(EBADF,-4083);ERR(EINVAL,-4071);ERR(EEXIST,-4075);ERR(EISDIR,-4068);ERR(ENOTDIR,-4052);ERR(EMFILE,-4066);ERR(ENFILE,-4061);ERR(ENOSPC,-4055);ERR(EROFS,-4043);ERR(EIO,-4070);ERR(ELOOP,-4067);ERR(ENAMETOOLONG,-4064);ERR(EPIPE,-4047);ERR(EAGAIN,-4088);ERR(EINTR,-4072);ERR(EFBIG,-4036);ERR(ENOMEM,-4057);ERR(ENODEV,-4063);ERR(ENXIO,-4033);ERR(ENOTEMPTY,-4051);ERR(EXDEV,-4037);ERR(ENOTSUP,-4049);ERR(EOVERFLOW,-4026);ERR(ETXTBSY,-4038);ERR(EBUSY,-4082);ERR(ESPIPE,-4040);ERR(ENOSYS,-4054);}
#undef ERR
  /* Node/libuv translates real Win32 ERROR_ACCESS_DENIED to EPERM. The
   * underlying Cosmopolitan errno remains the independent SDK history. */
  if(windows_access_denied){name="EPERM";number=-4048;}
  *code=name;*value=number;
}
#endif
