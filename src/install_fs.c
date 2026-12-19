/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "installer.h"
#include "node_files.h"
#include "node_module_store.h"
#include "node_os_error.h"
#include "node_process.h"
#include "node_resources.h"
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/createfile.h"
#include "libc/nt/enum/accessmask.h"
#include "libc/nt/enum/creationdisposition.h"
#include "libc/nt/enum/fileflagandattributes.h"
#include "libc/nt/enum/movefileexflags.h"
#include "libc/nt/enum/symboliclink.h"
#include "libc/nt/runtime.h"
#include "libc/str/str.h"
#include "libc/nt/struct/byhandlefileinformation.h"
/* Same locked Cosmopolitan thunks as node_files_windows.inc. */
extern int __mkntpathat(int, const char *, char16_t *);
extern int __winerr(void);
extern bool32 GetFileInformationByHandle(int64_t, struct NtByHandleFileInformation *);
extern bool32 CreateSymbolicLink(const char16_t *, const char16_t *, uint32_t);
extern bool32 MoveFileEx(const char16_t *, const char16_t *, int);
#endif

static int string_field(JSContext *c, JSValueConst error, const char *name, const char *text) {
  JSValue value = JS_NewString(c, text);
  return JS_IsException(value) ? -1 : JS_DefinePropertyValueStr(c, error, name, value, JS_PROP_C_W_E);
}

static JSValue failure(JSContext *c, int error, const char *op, JSValueConst path) {
  const char *code;
  int number;
  qaplet_node_os_identity(error, 0, &code, &number);
  JSValue e = JS_NewError(c);
  if (JS_IsException(e)) return e;
  if (string_field(c, e, "code", code) < 0 ||
      JS_DefinePropertyValueStr(c, e, "errno", JS_NewInt32(c, number), JS_PROP_C_W_E) < 0 ||
      string_field(c, e, "syscall", op) < 0 ||
      JS_DefinePropertyValueStr(c, e, "path", JS_DupValue(c, path), JS_PROP_C_W_E) < 0 ||
      string_field(c, e, "message", code) < 0) {
    JS_FreeValue(c, e);
    return JS_EXCEPTION;
  }
  return JS_Throw(c, e);
}

/* Use the runtime's cwd, including Windows per-drive paths. Link contents
 * stay literal. Every mutable scratch buffer is charged to the JS heap. */
char *install_local_path(JSContext *c, JSValueConst value, int literal, size_t extra) {
  qaplet_runtime *r = JS_GetContextOpaque(c);
  if (!JS_IsString(value)) {
    JS_ThrowTypeError(c, "Expected a string path");
    return NULL;
  }
  size_t n;
  const char *s = JS_ToCStringLen(c, &n, value);
  if (!s) return NULL;
  size_t limit = r->node.limits.path_bytes;
  char *out = NULL;
  if (!n || memchr(s, 0, n) || !qaplet_utf8_valid(s, n)) {
    JS_ThrowTypeError(c, "Invalid path");
  } else if (n + extra > limit) {
    qaplet_node_limit_error(c);
  } else if (!strncasecmp(s, "qjb:", 4) || !strncasecmp(s, "qaplet:", 7)) {
    failure(c, EROFS, "path", value);
  } else if (literal) {
    out = js_strdup(c, s);
  } else {
    JSValue base = qaplet_node_process_path_value(r, -1);
    const char *cwd = JS_IsException(base) ? NULL : JS_ToCString(c, base);
    JS_FreeValue(c, base);
    qaplet_process_context view = {0};
    int drive = IsWindows() && n >= 2 && s[1] == ':' ? (s[0] | 32) - 'a' : -1;
    if (cwd && drive >= 0 && drive < 26) {
      JSValue dir = qaplet_node_process_path_value(r, drive);
      if (JS_IsString(dir)) view.drive_cwd[drive] = (char *)JS_ToCString(c, dir);
      JS_FreeValue(c, dir);
    }
    if (cwd && !JS_HasException(c)) {
      size_t cap = limit < PATH_MAX ? limit + 1 : PATH_MAX;
      out = js_malloc(c, cap);
      if (out && (cap <= extra || !qaplet_node_process_join(&view, cwd, s, out, cap - extra))) {
        js_free(c, out);
        out = NULL;
        qaplet_node_limit_error(c);
      }
      if (out) qaplet_node_native_path(out);
    }
    if (drive >= 0 && drive < 26 && view.drive_cwd[drive]) JS_FreeCString(c, view.drive_cwd[drive]);
    if (cwd) JS_FreeCString(c, cwd);
  }
  JS_FreeCString(c, s);
  return out;
}

/* Reserve before opening. A failed close revokes the token permanently
 * and leaves the same uncertain handle charge as node:fs. */
static int close_file(qaplet_runtime *r, int64_t fd) {
  int error = 0;
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows()) {
    if (!CloseHandle(fd)) { __winerr(); error = errno; }
  } else
#endif
  if (close(fd)) error = errno;
  temporary_file_close_complete(r, error, QAPLET_ERROR_DOMAIN_ERRNO);
  return error;
}

/* The private class prototype is a per-context sentinel. Its list owns
 * no JS references, so dropped handles can finalize before shutdown. */
typedef struct lock_record {
  struct lock_record *prev, *next;
  int64_t fd;
} lock_record;
static JSClassID lock_class;
static pthread_once_t lock_once = PTHREAD_ONCE_INIT;
static void allocate_lock_class(void) { JS_NewClassID(&lock_class); }

static int release_lock(qaplet_runtime *r, lock_record *record) {
  if (!record->prev) return 0;
  record->prev->next = record->next;
  record->next->prev = record->prev;
  record->prev = record->next = NULL;
  return close_file(r, record->fd);
}

static void drain(qaplet_runtime *r, lock_record *head) {
  while (head->next != head) release_lock(r, head->next);
}

static void finalize_lock(JSRuntime *rt, JSValue token) {
  lock_record *record = JS_GetOpaque(token, lock_class);
  if (!record) return;
  qaplet_runtime *r = JS_GetRuntimeOpaque(rt);
  if (record->fd == -1) drain(r, record);
  else release_lock(r, record);
  js_free_rt(rt, record);
}

qaplet_code install_fs_init(qaplet_runtime *r) {
  pthread_once(&lock_once, allocate_lock_class);
  JSClassDef def = {"QapletFileLock", .finalizer = finalize_lock};
  if (JS_IsRegisteredClass(r->engine, lock_class)) return QAPLET_OK;
  if (JS_NewClass(r->engine, lock_class, &def) < 0) return QAPLET_MEMORY_LIMIT;
  JSContext *c = r->context;
  JSValue proto = JS_NewObjectProtoClass(c, JS_NULL, lock_class);
  if (JS_IsException(proto)) return QAPLET_MEMORY_LIMIT;
  lock_record *head = js_malloc(c, sizeof(*head));
  if (!head) { JS_FreeValue(c, proto); return QAPLET_MEMORY_LIMIT; }
  *head = (lock_record){head, head, -1};
  JS_SetOpaque(proto, head);
  JS_SetClassProto(c, lock_class, proto);
  return QAPLET_OK;
}

void install_fs_shutdown(qaplet_runtime *r) {
  if (!r->context || !r->node_enabled) return;
  pthread_once(&lock_once, allocate_lock_class);
  if (!JS_IsRegisteredClass(r->engine, lock_class)) return;
  JSValue proto = JS_GetClassProto(r->context, lock_class);
  lock_record *head = JS_GetOpaque(proto, lock_class);
  if (head) drain(r, head);
  JS_FreeValue(r->context, proto);
}

JSValue install_fs_unlock(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  lock_record *record = JS_GetOpaque2(c, argv[0], lock_class);
  if (!record) return JS_EXCEPTION;
  int error = release_lock(JS_GetContextOpaque(c), record);
  return error ? failure(c, error, "close", JS_UNDEFINED) : JS_UNDEFINED;
}

static int64_t open_lock(const char *path) {
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows()) {
    char16_t wide[PATH_MAX];
    if (__mkntpathat(AT_FDCWD, path, wide) < 0) return -1;
    /* No sharing or inheritance. The OS releases exclusion on process death. */
    int64_t handle = CreateFile(wide, kNtGenericRead | kNtGenericWrite, 0, NULL,
                                kNtOpenAlways, kNtFileFlagOpenReparsePoint, 0);
    if (handle == -1) {
      if (GetLastError() == 32) errno = EBUSY; /* ERROR_SHARING_VIOLATION */
      else __winerr();
    }
    return handle;
  }
#endif
  return open(path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK, 0600);
}

static int acquire_lock(int64_t fd) {
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows()) {
    struct NtByHandleFileInformation info;
    if (!GetFileInformationByHandle(fd, &info)) { __winerr(); return errno; }
    return info.dwFileAttributes & kNtFileAttributeReparsePoint ? ELOOP : 0;
  }
#endif
  struct stat st;
  if (fstat(fd, &st)) return errno;
  if (!S_ISREG(st.st_mode)) return EINVAL;
  if (flock(fd, LOCK_EX | LOCK_NB)) return errno == EWOULDBLOCK ? EBUSY : errno;
  return 0;
}

static JSValue with_file(JSContext *c, const char *path, JSValueConst name, int directory) {
  qaplet_runtime *r = JS_GetContextOpaque(c);
  if (directory && IsWindows()) return failure(c, ENOTSUP, "fsync", name);
  if (!temporary_file_reserve(r)) return qaplet_node_limit_error(c);
  int64_t fd = directory ? open(path, O_DIRECTORY | O_RDONLY | O_CLOEXEC) : open_lock(path);
  int error = fd == -1 ? errno : 0;
  temporary_file_open_complete(r, fd != -1);
  if (fd == -1) return failure(c, error, directory ? "open" : "lock", name);
  if (directory) {
    if (fsync(fd)) error = errno;
  } else {
    error = acquire_lock(fd);
    if (!error) {
      JSValue token = JS_NewObjectProtoClass(c, JS_NULL, lock_class);
      lock_record *record = JS_IsException(token) ? NULL : js_malloc(c, sizeof(*record));
      if (!record) {
        JS_FreeValue(c, token);
        close_file(r, fd);
        return JS_EXCEPTION;
      }
      JSValue proto = JS_GetClassProto(c, lock_class);
      lock_record *head = JS_GetOpaque(proto, lock_class);
      *record = (lock_record){head, head->next, fd};
      head->next->prev = record;
      head->next = record;
      JS_SetOpaque(token, record);
      JS_FreeValue(c, proto);
      return token;
    }
  }
  int closed = close_file(r, fd);
  if (!error) error = closed;
  return error ? failure(c, error, directory ? "fsync" : "lock", name) : JS_UNDEFINED;
}

/* No unlink or cross-volume copy fallback. Publication and persistence
 * are separate: callers fsync the staged file and then sync its parent. */
static int replace_file(const char *source, const char *dest) {
  struct stat st;
  if (lstat(source, &st)) return errno;
  if (!S_ISREG(st.st_mode)) return S_ISDIR(st.st_mode) ? EISDIR : EINVAL;
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows()) {
    char16_t from[PATH_MAX], to[PATH_MAX];
    if (__mkntpathat(AT_FDCWD, source, from) < 0 || __mkntpathat(AT_FDCWD, dest, to) < 0)
      return errno;
    if (MoveFileEx(from, to, kNtMovefileReplaceExisting)) return 0;
    __winerr();
    return errno;
  }
#endif
  return rename(source, dest) ? errno : 0;
}

static int create_link(const char *target, const char *name) {
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
  if (IsWindows()) {
    char16_t link[PATH_MAX], contents[PATH_MAX];
    if (__mkntpathat(AT_FDCWD, name, link) < 0) return errno;
    if (strlen(target) >= PATH_MAX) return ENAMETOOLONG;
    tprecode8to16(contents, PATH_MAX, target);
    for (char16_t *p = contents; *p; ++p) if (*p == '/') *p = '\\';
    /* File links only. Win32 returns BOOLEAN (one byte), even though the
     * locked libc thunk declares a full BOOL. Do not accept stale high bits. */
    if ((uint8_t)CreateSymbolicLink(link, contents, kNtSymbolicLinkFlagAllowUnprivilegedCreate))
      return 0;
    if (GetLastError() == 1314) return EPERM; /* ERROR_PRIVILEGE_NOT_HELD */
    __winerr();
    return errno;
  }
#endif
  return symlink(target, name) ? errno : 0;
}

enum operation { LOCK_FILE, SYNC_DIR, REPLACE, CHMOD, SYMLINK, READLINK, MKDTEMP };

static JSValue perform(JSContext *c, enum operation op, JSValueConst *argv,
                       char *path, char *dest, size_t capacity) {
  switch (op) {
    case LOCK_FILE: case SYNC_DIR:
      return with_file(c, path, argv[0], op == SYNC_DIR);
    case REPLACE: {
      int error = replace_file(path, dest);
      return error ? failure(c, error, "replace", argv[0]) : JS_UNDEFINED;
    }
    case CHMOD: {
      double mode;
      if (!JS_IsNumber(argv[1]) || JS_ToFloat64(c, &mode, argv[1]) ||
          !(mode >= 0 && mode <= 0777) || (int)mode != mode)
        return JS_ThrowRangeError(c, "Invalid mode");
      return chmod(path, mode) ? failure(c, errno, "chmod", argv[0]) : JS_UNDEFINED;
    }
    case SYMLINK: {
      int error = create_link(path, dest);
      return error ? failure(c, error, "symlink", argv[1]) : JS_UNDEFINED;
    }
    case READLINK: {
      char *buf = js_malloc(c, capacity);
      if (!buf) return JS_EXCEPTION;
      ssize_t n = readlink(path, buf, capacity);
      JSValue value;
      if (n < 0) value = failure(c, errno, "readlink", argv[0]);
      else if ((size_t)n == capacity) value = qaplet_node_limit_error(c);
      else if (!qaplet_utf8_valid(buf, n)) value = failure(c, EINVAL, "readlink", argv[0]);
      else value = JS_NewStringLen(c, buf, n);
      js_free(c, buf);
      return value;
    }
    case MKDTEMP: {
      char *suffix = path + strlen(path);
      memcpy(suffix, "XXXXXX", 7);
      if (!mkdtemp(path)) return failure(c, errno, "mkdtemp", argv[0]);
      const char *prefix = JS_ToCString(c, argv[0]);
      char *name = prefix ? js_malloc(c, strlen(prefix) + 7) : NULL;
      if (name) memcpy(stpcpy(name, prefix), suffix, 7);
      JSValue result = name ? JS_NewString(c, name) : JS_EXCEPTION;
      if (prefix) JS_FreeCString(c, prefix);
      js_free(c, name);
      if (JS_IsException(result)) rmdir(path);
      return result;
    }
  }
  return JS_ThrowInternalError(c, "Invalid file operation");
}

static JSValue dispatch(JSContext *c, enum operation op, JSValueConst *argv) {
  qaplet_runtime *r = JS_GetContextOpaque(c);
  if (!r->node_enabled || qaplet_execution_check(r))
    return JS_ThrowInternalError(c, "Inactive file service");
  char *path = install_local_path(c, argv[0], op == SYMLINK, op == MKDTEMP ? 6 : 0);
  if (!path) return JS_EXCEPTION;
  char *dest = NULL;
  if (op == REPLACE || op == SYMLINK) {
    dest = install_local_path(c, argv[1], 0, 0);
    if (!dest) { js_free(c, path); return JS_EXCEPTION; }
  }
  size_t capacity = r->node.limits.path_bytes < PATH_MAX ? r->node.limits.path_bytes + 1 : PATH_MAX;
  size_t bytes = strlen(path) + 1 + (dest ? strlen(dest) + 1 : 0) +
                 (op == READLINK ? capacity : op == MKDTEMP ? 6 : 0);
  pthread_mutex_lock(&r->mutex);
  qaplet_code code = qaplet_operation_reserve_locked(r, bytes);
  pthread_mutex_unlock(&r->mutex);
  JSValue result = code ? qaplet_node_limit_error(c) : perform(c, op, argv, path, dest, capacity);
  js_free(c, dest);
  if (!JS_IsException(result) && qaplet_execution_check(r)) {
    if (op == MKDTEMP) rmdir(path);
    JS_FreeValue(c, result);
    result = JS_ThrowInternalError(c, "Runtime execution has terminated");
  }
  js_free(c, path);
  if (!code) {
    pthread_mutex_lock(&r->mutex);
    qaplet_operation_retire_locked(r, bytes);
    pthread_mutex_unlock(&r->mutex);
  }
  return result;
}

#define BIND(name, op) \
  JSValue install_fs_##name(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) { \
    return dispatch(c, op, argv); \
  }
BIND(lock, LOCK_FILE)
BIND(syncDirectory, SYNC_DIR)
BIND(replace, REPLACE)
BIND(chmod, CHMOD)
BIND(symlink, SYMLINK)
BIND(readlink, READLINK)
BIND(mkdtemp, MKDTEMP)
