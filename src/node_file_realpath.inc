/* SPDX-License-Identifier: MIT */
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/dll.h"
#include "libc/str/str.h"

static pthread_once_t realpath_name_once = PTHREAD_ONCE_INIT;
static uint32_t (__msabi *realpath_name)(int64_t, char16_t *, uint32_t, uint32_t);

static void realpath_name_init(void) {
  intptr_t module = GetModuleHandleW(u"kernel32.dll");
  if (module) realpath_name = (void *)GetProcAddress(module, "GetFinalPathNameByHandleW");
}

static qaplet_code windows_realpath(qaplet_runtime *runtime, const char *path, char16_t *input,
                                   char16_t *output, uint32_t units, char *text, int *error, int *origin) {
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
#endif

static JSValue realpath_failure_path(qaplet_runtime *runtime, char *path, int failure) {
  if (failure == ENOENT || failure == ENOTDIR || failure == EACCES) {
    size_t root = mkdir_path_root(path);
    for (char *separator = path + root; *separator; ++separator) {
      if (*separator != '/' || separator == path + root) continue;
      *separator = 0;
      struct stat status;
      int failed = lstat(path, &status);
      if (failed && errno == failure) return qaplet_node_filename(runtime, path);
      *separator = '/';
    }
  }
  return qaplet_node_filename(runtime, path);
}

static JSValue file_realpath(JSContext *context, qaplet_runtime *runtime, JSValueConst physical) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  uint32_t units = 32768;
  size_t bytes = IsWindows() ? units * (2 * sizeof(char16_t) + 3) + 1 : PATH_MAX;
  void *memory;
  qaplet_code code = file_data_allocate(runtime, bytes, &memory);
  JSValue result = JS_EXCEPTION;
  int error = 0, origin = FILE_ERROR_NATIVE;
  char *text = memory;
  if (!code && active(runtime)) {
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
    if (IsWindows()) {
      char16_t *input = memory, *output = input + units;
      text = (char *)(output + units);
      if (!*paths.path) error = ENOENT;
      else code = windows_realpath(runtime, paths.path, input, output, units, text, &error, &origin);
    } else
#endif
      if (!realpath(paths.path, text)) error = errno;
  }
  if (active(runtime)) {
    if (code == QAPLET_RESOURCE_LIMIT) result = qaplet_node_limit_error(context);
    else if (code == QAPLET_MEMORY_LIMIT) result = JS_ThrowOutOfMemory(context);
    else if (code == QAPLET_INVALID_UTF8) result = bad(context, "ERR_INVALID_ARG_VALUE", 0);
    else if (error) {
      JSValue display = realpath_failure_path(runtime, paths.path, error);
      if (!JS_IsException(display)) result = os_error(context, error, "lstat", display, origin);
      JS_FreeValue(context, display);
    } else {
      size_t length = strlen(text);
      if (length > runtime->node.limits.path_bytes) result = qaplet_node_limit_error(context);
      else if (!qaplet_utf8_valid(text, length)) result = bad(context, "ERR_INVALID_ARG_VALUE", 0);
      else result = JS_NewStringLen(context, text, length);
    }
  }
  file_data_free(runtime, memory, bytes);
  release_file_paths(runtime, paths);
  return result;
}
