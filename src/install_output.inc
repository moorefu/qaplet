/* SPDX-License-Identifier: MIT */
/* Walk one validated component at a time, relative to a live directory
 * handle. Never feed an archive name to a host pathname resolver. */
typedef int64_t output_handle;
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/createfile.h"
#include "libc/nt/struct/byhandlefileinformation.h"
#include "libc/nt/struct/objectattributes.h"
#include "libc/nt/struct/unicodestring.h"
#include "libc/nt/enum/accessmask.h"
#include "libc/nt/enum/creationdisposition.h"
#include "libc/nt/enum/fileflagandattributes.h"
#include "libc/nt/enum/filesharemode.h"
#include "libc/nt/runtime.h"
#include "libc/nt/nt/file.h"
extern int __mkntpathat(int,const char *,char16_t *);
extern bool32 GetFileInformationByHandle(int64_t,struct NtByHandleFileInformation *);
static int directory_handle(int64_t h) {
  struct NtByHandleFileInformation info;
  if (!GetFileInformationByHandle(h, &info) ||
      (info.dwFileAttributes & (kNtFileAttributeDirectory | kNtFileAttributeReparsePoint))
          != kNtFileAttributeDirectory) {
    return 0;
  }
  return 1;
}
static output_handle child_nt(output_handle parent, const char *name, int dir, unsigned *room) {
  char16_t wide[256];
  size_t n = strlen(name);
  if (!n || n >= 256) return -1;
  for (size_t i = 0; i < n; i++) wide[i] = (unsigned char)name[i];
  struct NtUnicodeString file = {2*n, 2*n, wide};
  struct NtObjectAttributes attrs = {sizeof attrs, parent, &file, 0x40 /* case insensitive */, NULL, NULL};
  struct NtIoStatusBlock status;
  int64_t h;
  /* OPEN_IF directories, CREATE files exclusively. No reparse traversal. */
  if (NtCreateFile(&h, kNtGenericWrite | kNtGenericRead | kNtSynchronize,
                   &attrs, &status, NULL, kNtFileAttributeNormal, kNtFileShareRead | kNtFileShareWrite,
                   dir ? (*room ? 3 : 1) : 2, 0x00200000 | 0x20 | (dir ? 1 : 0x40), NULL, 0)) return -1;
  if ((uintptr_t)status.Information == 2) --*room; /* FILE_CREATED */
  return h;
}
#define ARCHIVE_NT 1
#endif

static output_handle open_root(const char *path) {
#ifdef ARCHIVE_NT
  if (IsWindows()) {
    char16_t wide[PATH_MAX];
    if (__mkntpathat(AT_FDCWD, path, wide) < 0) return -1;
    return CreateFile(wide, kNtGenericRead | kNtGenericWrite,
        kNtFileShareRead | kNtFileShareWrite, NULL, kNtOpenExisting,
        kNtFileFlagBackupSemantics | kNtFileFlagOpenReparsePoint, 0);
  }
#endif
  return open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
}

static int close_output(qaplet_runtime *r, output_handle h) {
  int error;
  uint32_t domain = QAPLET_ERROR_DOMAIN_ERRNO;
#ifdef ARCHIVE_NT
  if (IsWindows()) {
    error = CloseHandle(h) ? 0 : (int)GetLastError();
    domain = QAPLET_ERROR_DOMAIN_WIN32;
  } else
#endif
    error = close(h) ? (errno ? errno : EIO) : 0;
  temporary_file_close_complete(r, error, domain);
  return error;
}

static output_handle opened(qaplet_runtime *r, output_handle h, int dir) {
  temporary_file_open_complete(r, h != -1);
#ifdef ARCHIVE_NT
  if (IsWindows() && h != -1 && dir && !directory_handle(h)) {
    close_output(r, h);
    return -1;
  }
#endif
  return h;
}

static int write_output(output_handle h, const unsigned char *p, size_t size) {
  while (size) {
    ssize_t n;
#ifdef ARCHIVE_NT
    if (IsWindows()) {
      struct NtIoStatusBlock status;
      if (NtWriteFile(h, NULL, NULL, NULL, &status, p, size, NULL, NULL)) return -1;
      n = (uintptr_t)status.Information;
    } else
#endif
    {
      n = write(h, p, size);
      if (n < 0 && errno == EINTR) continue;
    }
    if (n <= 0 || (size_t)n > size) return -1;
    p += n;
    size -= n;
  }
  return 0;
}

static output_handle child(output_handle parent, const char *name, int dir, int executable,
                           unsigned *room) {
  /* Even implicit directories consume a physical slot. At zero capacity
   * only open existing directory components. Never create then count. */
  if (!dir && !*room) return -1;
#ifdef ARCHIVE_NT
  if (IsWindows()) return child_nt(parent, name, dir, room);
#endif
  if (!dir) --*room;
  else if (*room) {
    if (!mkdirat(parent, name, 0700)) --*room;
    else if (errno != EEXIST) return -1;
  }
  return openat(parent, name, O_CLOEXEC | O_NOFOLLOW |
                (dir ? O_RDONLY | O_DIRECTORY : O_CREAT | O_EXCL | O_WRONLY), executable ? 0755 : 0644);
}

/* Keep runtime reservations distinct from failures reported by the OS. */
enum { OUTPUT_DESCRIPTOR_LIMIT = -2 };

/* A directory or link does not return a file handle. */
static int materialize(qaplet_runtime *r, output_handle root, char *name, int dir, int executable,
                       const char *link, output_handle *file, unsigned *room) {
  output_handle parent = root;
  int result = -1;
  for (;;) {
    char *slash = strchr(name, '/');
    if (slash) *slash = 0;
    if (!slash && link) {
      if (!*room) break;
      --*room;
      result = IsWindows() ? -1 : symlinkat(link, parent, name);
      break;
    }
    if (!temporary_file_reserve(r)) {
      result = OUTPUT_DESCRIPTOR_LIMIT;
      break;
    }
    output_handle h = opened(r, child(parent, name, slash || dir, executable, room), slash || dir);
    if (h == -1) break;
    if (!slash) {
      if (dir) result = close_output(r, h);
      else { *file = h; result = 0; }
      break;
    }
    if (parent != root && close_output(r, parent)) {
      close_output(r, h);
      return -1;
    }
    parent = h;
    name = slash + 1;
  }
  if (parent != root && close_output(r, parent)) {
    if (*file != -1) { close_output(r, *file); *file = -1; }
    return -1;
  }
  return result;
}
