/* SPDX-License-Identifier: MIT */
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/dll.h"
#include "libc/nt/enum/io.h"
#include "libc/nt/struct/win32finddata.h"
#include "libc/str/str.h"
extern uint32_t GetFileAttributes(const char16_t *);
extern int64_t FindFirstFile(const char16_t *, struct NtWin32FindData *);
extern bool32 FindClose(int64_t);

static pthread_once_t realpath_name_once = PTHREAD_ONCE_INIT;
static uint32_t (__msabi *realpath_name)(int64_t, char16_t *, uint32_t, uint32_t);

static void realpath_name_init(void) {
  intptr_t module = GetModuleHandleW(u"kernel32.dll");
  if (module) realpath_name = (void *)GetProcAddress(module, "GetFinalPathNameByHandleW");
}

static qaplet_code windows_lstat_link(qaplet_runtime *runtime, const char *path, struct stat *status,
                                    int *error, file_error_origin *origin) {
  char16_t wide[PATH_MAX];
  if (__mkntpathat(AT_FDCWD, path, wide) < 0) {
    *error = errno;
    *origin = windows_error_source(*error, FILE_ERROR_NATIVE);
    return QAPLET_OK;
  }
  uint32_t attributes = GetFileAttributes(wide);
  if (attributes == UINT32_MAX || !(attributes & kNtFileAttributeReparsePoint)) return QAPLET_OK;
  if (!temporary_file_reserve(runtime)) return QAPLET_RESOURCE_LIMIT;
  struct NtWin32FindData found;
  int64_t query = FindFirstFile(wide, &found);
  if (query == -1) *error = windows_error(origin);
  temporary_file_open_complete(runtime, query != -1);
  if (query == -1) return QAPLET_OK;
  int closed = FindClose(query);
  uint32_t close_error = closed ? 0 : GetLastError();
  if (close_error) *error = windows_error(origin);
  temporary_file_close_complete(runtime, close_error, QAPLET_ERROR_DOMAIN_WIN32);
  if (found.dwReserved0 == kNtIoReparseTagSymlink || found.dwReserved0 == kNtIoReparseTagMountPoint)
    status->st_mode = (status->st_mode & ~S_IFMT) | S_IFLNK;
  return QAPLET_OK;
}

static qaplet_code windows_realpath(qaplet_runtime *runtime, const char *path, char16_t *input,
                                   char16_t *output, uint32_t units, char *text, int *error, file_error_origin *origin) {
  pthread_once(&realpath_name_once, realpath_name_init);
  if (!realpath_name) { *error = ENOSYS; return QAPLET_OK; }
  size_t length = strlen(path);
  int unc = path[0] == '/' && path[1] == '/';
  if (length + 8 >= units) return QAPLET_RESOURCE_LIMIT;
  if (!unc && (length < 3 || path[0] != '/' || path[2] != '/')) { *error = EINVAL; return QAPLET_OK; }
  char16_t prefix[] = { '\\', '\\', '?', '\\', 'U', 'N', 'C', '\\' };
  memcpy(input, prefix, (unc ? 8 : 4) * sizeof(char16_t));
  if (unc) tprecode8to16(input + 8, units - 8, path + 2);
  else {
    input[4] = (unsigned char)path[1]; input[5] = ':';
    tprecode8to16(input + 6, units - 6, path + 2);
  }
  for (size_t i = 4; input[i]; ++i) if (input[i] == '/') input[i] = '\\';

  if (!temporary_file_reserve(runtime)) return QAPLET_RESOURCE_LIMIT;
  int64_t handle = CreateFile(input, 0, kNtFileShareRead | kNtFileShareWrite | kNtFileShareDelete,
                              NULL, kNtOpenExisting, kNtFileFlagBackupSemantics, 0);
  if (handle == -1) *error = windows_error(origin);
  temporary_file_open_complete(runtime, handle != -1);
  if (handle == -1) return QAPLET_OK;

  uint32_t count = realpath_name(handle, output, units, 0);
  if (!count) *error = windows_error(origin);
  int closed = CloseHandle(handle);
  uint32_t close_error = closed ? 0 : GetLastError();
  if (close_error && !*error) *error = windows_error(origin);
  temporary_file_close_complete(runtime, close_error, QAPLET_ERROR_DOMAIN_WIN32);
  if (*error) return QAPLET_OK;
  if (count >= units) return QAPLET_RESOURCE_LIMIT;
  for (uint32_t i = 0; i < count; ++i) {
    if (output[i] < 0xd800 || output[i] > 0xdfff) continue;
    if (output[i] > 0xdbff || i + 1 == count || output[i + 1] < 0xdc00 || output[i + 1] > 0xdfff)
      return QAPLET_INVALID_UTF8;
    ++i;
  }
  tprecode16to8(text, (size_t)units * 3 + 1, output);
  if (!strncmp(text, "\\\\?\\UNC\\", 8)) {
    memmove(text + 2, text + 8, strlen(text + 8) + 1);
    text[0] = text[1] = '\\';
  } else if (!strncmp(text, "\\\\?\\", 4)) memmove(text, text + 4, strlen(text + 4) + 1);
  return QAPLET_OK;
}
#else
static qaplet_code windows_lstat_link(qaplet_runtime *runtime, const char *path, struct stat *status,
                                    int *error, file_error_origin *origin) {
  (void)runtime; (void)path; (void)status; (void)error; (void)origin;
  return QAPLET_OK;
}
#endif

static void realpath_failure_path(char *path, int *error, file_error_origin *origin) {
  if (*error == ENOENT || *error == ENOTDIR || *error == EACCES) {
    size_t root = mkdir_path_root(path);
    for (char *separator = path + root; *separator; ++separator) {
      if (*separator != '/' || separator == path + root) continue;
      *separator = 0;
      struct stat status;
      if (lstat(path, &status)) {
        *error = errno;
        *origin = windows_error_source(*error, FILE_ERROR_NATIVE);
        return;
      }
      *separator = '/';
    }
  }
}

typedef struct {
  void *memory;
  const char *text;
  size_t bytes, length;
  qaplet_code code;
  int error;
  file_error_origin origin;
} file_realpath_result;

static void read_realpath(qaplet_runtime *runtime, qaplet_work_context *work, char *path, file_realpath_result *out) {
  uint32_t units = 32768;
  size_t bytes = IsWindows() ? units * (2 * sizeof(char16_t) + 3) + 1 : PATH_MAX;
  void *memory;
  qaplet_code code = file_data_allocate(runtime, bytes, &memory);
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  char *text = memory;
  if (!code && file_work_running(runtime, work)) {
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
    if (IsWindows()) {
      char16_t *input = memory, *output = input + units;
      text = (char *)(output + units);
      if (!*path) error = ENOENT;
      else code = windows_realpath(runtime, path, input, output, units, text, &error, &origin);
    } else
#endif
      if (!realpath(path, text)) error = errno;
  } else if (!code) code = QAPLET_CANCELLED;
  size_t length = 0;
  if (!code) {
    if (error) realpath_failure_path(path, &error, &origin);
    else {
      length = strlen(text);
      if (length > runtime->node.limits.path_bytes) code = QAPLET_RESOURCE_LIMIT;
      else if (!qaplet_utf8_valid(text, length)) code = QAPLET_INVALID_UTF8;
    }
  }
  *out = (file_realpath_result){.memory = memory, .text = text, .bytes = bytes, .length = length,
    .code = code, .error = error, .origin = origin};
}

static JSValue realpath_value(JSContext *context, qaplet_runtime *runtime, const char *path,
                              const file_realpath_result *out) {
  if (out->code == QAPLET_RESOURCE_LIMIT) return qaplet_node_limit_error(context);
  if (out->code == QAPLET_MEMORY_LIMIT) return JS_ThrowOutOfMemory(context);
  if (out->code == QAPLET_INVALID_UTF8) return bad(context, "ERR_INVALID_ARG_VALUE", 0);
  if (out->code) return JS_ThrowInternalError(context, "Realpath work was cancelled");
  if (out->error) {
    JSValue display = qaplet_node_filename(runtime, path);
    if (JS_IsException(display)) return display;
    JSValue result = os_error(context, out->error, "lstat", display, out->origin);
    JS_FreeValue(context, display);
    return result;
  }
  return JS_NewStringLen(context, out->text, out->length);
}

static JSValue file_realpath(JSContext *context, qaplet_runtime *runtime, JSValueConst physical) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  file_realpath_result output = {0};
  if (active(runtime)) read_realpath(runtime, NULL, paths.path, &output);
  JSValue result = active(runtime) ? realpath_value(context, runtime, paths.path, &output) : JS_EXCEPTION;
  file_data_free(runtime, output.memory, output.bytes);
  release_file_paths(runtime, paths);
  return result;
}
