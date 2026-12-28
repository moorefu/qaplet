/* SPDX-License-Identifier: MIT */
typedef struct remove_directory {
  struct remove_directory *parent;
  DIR *handle;
  int64_t windows_handle;
  uint32_t windows_attributes;
  size_t bytes, length, depth, basename;
  char path[];
} remove_directory;

enum remove_option { REMOVE_FORCE = 1, REMOVE_RECURSIVE = 2 };

typedef struct {
  uint64_t device, inode, items;
} archive_owner;

static int archive_matches(const archive_owner *owner, const struct stat *st) {
  return S_ISDIR(st->st_mode) && (uint64_t)st->st_dev == owner->device &&
      (uint64_t)st->st_ino == owner->inode;
}

typedef struct {
  remove_directory *failed_directory;
  size_t original_length;
  const archive_owner *archive;
  qaplet_code code;
  int error, nonrecursive_directory;
#ifdef QAPLET_M4_TLS
  int teardown;
#endif
  file_error_origin origin;
  const char *syscall;
  char failed_name[768];
} file_remove_result;

static int remove_running(qaplet_runtime *runtime, qaplet_work_context *work, const file_remove_result *result) {
#ifdef QAPLET_M4_TLS
  if (result->teardown) return 1;
#else
  (void)result;
#endif
  return file_work_running(runtime, work);
}

/* Each descent is relative to a retained directory fd. O_NOFOLLOW prevents a
 * concurrent replacement by a symlink from redirecting removal to its target. */
static qaplet_code remove_open_directory(qaplet_runtime *runtime, remove_directory *parent,
                                        const char *name, remove_directory **out, int *error) {
  size_t prefix = parent ? parent->length + 1 : 0;
  size_t length = prefix + strlen(name);
  size_t depth = parent ? parent->depth + 1 : 1;
  if (length > runtime->node.limits.path_bytes || depth > runtime->node_resource_limits.recursive_depth)
    return QAPLET_RESOURCE_LIMIT;
  size_t bytes = sizeof(remove_directory) + length + 1;
  void *memory;
  qaplet_code code = file_data_allocate(runtime, bytes, &memory);
  if (code) return code;
  remove_directory *directory = memory;
  *directory = (remove_directory){.parent = parent, .bytes = bytes, .length = length,
    .depth = depth, .basename = prefix};
  if (parent) {
    memcpy(directory->path, parent->path, prefix - 1);
    directory->path[prefix - 1] = '/';
  }
  memcpy(directory->path + prefix, name, length - prefix + 1);
  if (!temporary_file_reserve(runtime)) {
    file_data_free(runtime, directory, bytes);
    return QAPLET_RESOURCE_LIMIT;
  }
  int base = parent ? dirfd(parent->handle) : AT_FDCWD;
  int descriptor = openat(base, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (descriptor < 0) *error = errno ? errno : EIO;
  temporary_file_open_complete(runtime, descriptor >= 0);
  if (descriptor >= 0) {
    directory->handle = fdopendir(descriptor);
    if (!directory->handle) {
      *error = errno ? errno : EIO;
      int cleanup_error = close(descriptor) ? (errno ? errno : EIO) : 0;
      temporary_file_close_complete(runtime, cleanup_error, QAPLET_ERROR_DOMAIN_ERRNO);
    }
  }
  if (*error) file_data_free(runtime, directory, bytes); else *out = directory;
  return QAPLET_OK;
}

static JSValue remove_error(JSContext *context, JSValueConst root, size_t prefix,
                            const char *path, const char *name, int error, const char *syscall) {
  if (!path) return os_error(context, error, syscall, root, FILE_ERROR_NATIVE);
  path += prefix;
  JSValue display;
  if (name) {
    size_t directory_length = strlen(path), name_length = strlen(name);
    char *text = js_malloc(context, directory_length + name_length + 2);
    if (!text) return JS_EXCEPTION;
    memcpy(text, path, directory_length);
    text[directory_length] = '/';
    memcpy(text + directory_length + 1, name, name_length + 1);
    display = JS_NewStringLen(context, text, directory_length + name_length + 1);
    js_free(context, text);
  } else display = JS_NewString(context, path);
  if (JS_IsException(display)) return display;
  JSValue result = os_error(context, error, syscall, display, FILE_ERROR_NATIVE);
  JS_FreeValue(context, display);
  return result;
}

static void remove_tree(qaplet_runtime *runtime, qaplet_work_context *work, const char *path,
                        file_remove_result *result) {
  remove_directory *current = NULL;
  const char *syscall = "scandir", *error_name = NULL;
  uint64_t visited = 1;
  int error = 0;
  file_error_origin close_origin = FILE_ERROR_NATIVE;
  qaplet_code code = remove_open_directory(runtime, NULL, path, &current, &error);
  if (current && result->archive) {
    struct stat st;
    if (fstat(dirfd(current->handle), &st)) error = errno;
    else if (!archive_matches(result->archive, &st)) error = EIO;
  }
  while (current && !code && !error && remove_running(runtime, work, result)) {
    errno = 0;
    int empty_only = result->archive && result->archive->items == 1;
    struct dirent *child = empty_only ? NULL : readdir(current->handle);
    if (!child) {
      error = errno;
      error_name = NULL;
      syscall = "scandir";
      if (error) break;
      error = directory_close(runtime, current->handle, &close_origin);
      current->handle = NULL;
      if (error) break;
      syscall = "rmdir";
      remove_directory *parent = current->parent;
      if (remove_running(runtime, work, result)) {
        int base = parent ? dirfd(parent->handle) : AT_FDCWD;
        struct stat st;
        if (!parent && result->archive &&
            (lstat(path, &st) || !archive_matches(result->archive, &st))) error = EIO;
        else if (unlinkat(base, current->path + current->basename, AT_REMOVEDIR) && errno != ENOENT) error = errno;
      }
      if (error) break;
      file_data_free(runtime, current, current->bytes);
      current = parent;
      continue;
    }
    if (!strcmp(child->d_name, ".") || !strcmp(child->d_name, "..")) continue;
    if (visited >= (result->archive ? result->archive->items : runtime->node_resource_limits.recursive_items) ||
        current->length + strlen(child->d_name) + 1 > runtime->node.limits.path_bytes) {
      code = QAPLET_RESOURCE_LIMIT;
      break;
    }
    ++visited;
    error_name = child->d_name;
    struct stat attributes;
    if (fstatat(dirfd(current->handle), child->d_name, &attributes, AT_SYMLINK_NOFOLLOW)) {
      syscall = "lstat";
      if (errno != ENOENT) error = errno;
    } else if (S_ISDIR(attributes.st_mode)) {
      syscall = "scandir";
      remove_directory *descendant = NULL;
      code = remove_open_directory(runtime, current, child->d_name, &descendant, &error);
      if (error == ENOENT) error = 0;
      if (descendant) current = descendant;
    } else if (remove_running(runtime, work, result) && unlinkat(dirfd(current->handle), child->d_name, 0) && errno != ENOENT) {
      syscall = "unlink";
      error = errno;
    }
  }

  result->code = code;
  result->error = error;
  result->syscall = syscall;
  if (error && current) {
    result->failed_directory = current;
    if (error_name) memcpy(result->failed_name, error_name, strlen(error_name) + 1);
  }
  while (current) {
    remove_directory *parent = current->parent;
    if (current->handle) directory_close(runtime, current->handle, &close_origin);
    if (current != result->failed_directory) file_data_free(runtime, current, current->bytes);
    current = parent;
  }
}

#include "node_file_remove_windows.inc"

static void read_file_remove(qaplet_runtime *runtime, qaplet_work_context *work, char *path, unsigned options,
                             file_remove_result *result) {
  result->origin = FILE_ERROR_NATIVE;
  result->syscall = "lstat";
  struct stat status;
  /* Removing a symlink with a trailing separator still removes the link
   * itself, without opening the linked directory for removal. */
  size_t length = strlen(path), root = mkdir_path_root(path);
  result->original_length = length;
  while (length > root && path[length - 1] == '/') path[--length] = 0;
  if (lstat(path, &status)) {
    result->error = errno;
    result->origin = windows_error_source(result->error, FILE_ERROR_NATIVE);
  } else {
    int original_directory = S_ISDIR(status.st_mode);
    if (IsWindows() && original_directory)
      result->code = windows_lstat_link(runtime, path, &status, &result->error, &result->origin);
    if (!result->error && !result->code && remove_running(runtime, work, result)) {
      if (result->archive && !archive_matches(result->archive, &status)) result->error = EIO;
      else if (S_ISDIR(status.st_mode)) {
        if (!(options & REMOVE_RECURSIVE)) result->nonrecursive_directory = 1;
        else if (IsWindows()) windows_remove_tree(runtime, work, path, result);
        else remove_tree(runtime, work, path, result);
      } else if ((IsWindows() && original_directory ? rmdir(path) : unlink(path))) {
        result->error = errno;
        result->origin = windows_error_source(result->error, FILE_ERROR_NATIVE);
        result->syscall = "unlink";
      }
    }
  }
  if ((options & REMOVE_FORCE) && result->error == ENOENT) result->error = 0;
}

static void release_file_remove(qaplet_runtime *runtime, const file_remove_result *output) {
  if (output->failed_directory) file_data_free(runtime, output->failed_directory, output->failed_directory->bytes);
}

static JSValue file_remove_value(JSContext *context, const file_remove_result *output, JSValueConst display) {
  if (output->code == QAPLET_RESOURCE_LIMIT) return qaplet_node_limit_error(context);
  if (output->code == QAPLET_MEMORY_LIMIT) return JS_ThrowOutOfMemory(context);
  if (output->code == QAPLET_INVALID_UTF8) return bad(context, "ERR_INVALID_ARG_VALUE", 0);
  if (output->code == QAPLET_UNSUPPORTED) return bad(context, "ERR_QAPLET_UNSUPPORTED", 0);
  if (output->error) {
    if (!output->failed_directory) return os_error(context, output->error, output->syscall, display, output->origin);
    const char *name = *output->failed_name ? output->failed_name : NULL;
    if (IsWindows()) return windows_remove_error(context, output, name);
    size_t length;
    const char *text = JS_ToCStringLen(context, &length, display);
    if (!text) return JS_EXCEPTION;
    JS_FreeCString(context, text);
    size_t prefix = output->original_length >= length ? output->original_length - length : 0;
    return remove_error(context, display, prefix, output->failed_directory->path, name, output->error, output->syscall);
  }
  return output->nonrecursive_directory ? JS_TRUE : JS_UNDEFINED;
}

static JSValue file_rm(JSContext *context, qaplet_runtime *runtime, JSValueConst physical, JSValueConst display,
                       int force, int recursive, const archive_owner *archive) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  unsigned options = (force ? REMOVE_FORCE : 0) | (recursive ? REMOVE_RECURSIVE : 0);
  file_remove_result output = {.archive = archive};
  if (active(runtime)) read_file_remove(runtime, NULL, paths.path, options, &output);
  JSValue result = active(runtime) ? file_remove_value(context, &output, display) : JS_EXCEPTION;
  release_file_remove(runtime, &output);
  release_file_paths(runtime, paths);
  return result;
}

#ifdef QAPLET_INSTALLER
#include "installer.h"
/* Keep the full native identity private across callbacks. Public Stats
 * numbers can lose precision for large file indices, notably on NTFS. */
static JSValue rollback_archive(JSContext *c, JSValueConst self, int argc, JSValueConst *argv,
                                int magic, JSValue *data) {
  int64_t device, inode;
  uint64_t items;
  if (argc != 1 || !JS_IsNumber(argv[0]) || JS_ToIndex(c, &items, argv[0]) ||
      items > INSTALL_ARCHIVE_HARD_ENTRIES)
    return JS_ThrowTypeError(c, "Invalid archive cleanup budget");
  if (JS_ToBigInt64(c, &device, data[1]) || JS_ToBigInt64(c, &inode, data[2])) return JS_EXCEPTION;
  const archive_owner owner = {(uint64_t)device, (uint64_t)inode, items + 1};
  return file_rm(c, JS_GetContextOpaque(c), data[0], data[0], 0, 1, &owner);
}

JSValue install_archive_cleanup(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  qaplet_runtime *runtime = JS_GetContextOpaque(c);
  double device, inode;
  if (argc != 3 || !JS_IsString(argv[0]) || !JS_IsNumber(argv[1]) || !JS_IsNumber(argv[2]) ||
      JS_ToFloat64(c, &device, argv[1]) || JS_ToFloat64(c, &inode, argv[2]))
    return JS_ThrowTypeError(c, "Invalid archive cleanup identity");
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(c, runtime, argv[0], JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  struct stat st;
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  qaplet_code code = read_file_stat(runtime, FILE_LSTAT, paths.path, &st, &error, &origin);
  release_file_paths(runtime, paths);
  if (!active(runtime)) return JS_EXCEPTION;
  if (code) return qaplet_node_limit_error(c);
  if (error) return os_error(c, error, "lstat", argv[0], origin);
  if (!S_ISDIR(st.st_mode) || st.st_dev != device || st.st_ino != inode)
    return os_error(c, EIO, "lstat", argv[0], FILE_ERROR_NATIVE);
  JSValue data[] = {argv[0], JS_NewBigUint64(c, st.st_dev), JS_UNDEFINED};
  if (JS_IsException(data[1])) return JS_EXCEPTION;
  data[2] = JS_NewBigUint64(c, st.st_ino);
  JSValue fn = JS_IsException(data[2]) ? JS_EXCEPTION : JS_NewCFunctionData(c, rollback_archive, 1, 0, 3, data);
  JS_FreeValue(c, data[2]);
  JS_FreeValue(c, data[1]);
  return fn;
}
#endif

#ifdef QAPLET_M4_TLS
/* Owner-only temporary directories. A reservation spans mkdir, child use
 * and removal. The last pass after the worker barrier cannot call into JS. */
typedef struct temporary_directory {
  struct temporary_directory *next;
  file_paths paths;
  dev_t device;
  ino_t inode;
} temporary_directory;

static void retire_directory(qaplet_runtime *runtime, temporary_directory **slot, file_remove_result *result) {
  temporary_directory *entry = *slot;
  struct stat status;
  char *path = entry->paths.path;
  if (lstat(path, &status)) {
    if (errno != ENOENT) result->error = errno;
  } else if (!S_ISDIR(status.st_mode) || status.st_dev != entry->device || status.st_ino != entry->inode) {
    /* A replacement is not ours. Do not traverse it. */
    result->code = QAPLET_IO_ERROR;
  } else if (IsWindows()) windows_remove_tree(runtime, NULL, path, result);
  else remove_tree(runtime, NULL, path, result);
  if (!result->teardown && qaplet_execution_check(runtime)) result->code = QAPLET_EXECUTION_STOPPED;
  if (result->code || result->error) return;
  *slot = entry->next;
  release_file_paths(runtime, entry->paths);
  file_data_free(runtime, entry, sizeof(*entry));
}

JSValue qaplet_node_temporary_directory(JSContext *context, JSValueConst self, int argc, JSValueConst *args) {
  (void)self;
  qaplet_runtime *runtime = JS_GetContextOpaque(context);
  if (argc != 2 || !JS_IsString(args[0]) || !JS_IsBool(args[1]))
    return JS_ThrowTypeError(context, "Expected temporary directory path and create flag");
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, args[0], JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  if (paths.path[0] != '/') {
    release_file_paths(runtime, paths);
    return JS_ThrowTypeError(context, "Expected absolute temporary directory path");
  }
  if (!JS_ToBool(context, args[1])) {
    temporary_directory **slot = &runtime->temporary_directories;
    while (*slot && strcmp((*slot)->paths.path, paths.path)) slot = &(*slot)->next;
    release_file_paths(runtime, paths);
    if (!*slot) return JS_ThrowTypeError(context, "Unknown temporary directory");
    file_remove_result result = {.syscall = "rmdir"};
    retire_directory(runtime, slot, &result);
    release_file_remove(runtime, &result);
    if (!active(runtime)) return JS_EXCEPTION;
    if (result.code == QAPLET_MEMORY_LIMIT) return JS_ThrowOutOfMemory(context);
    if (result.code == QAPLET_IO_ERROR)
      return JS_ThrowInternalError(context, "Temporary directory identity changed");
    if (result.code) return qaplet_node_limit_error(context);
    if (result.error) return os_error(context, result.error, "rmdir", args[0], result.origin);
    return JS_UNDEFINED;
  }
  void *memory;
  qaplet_code code = file_data_allocate(runtime, sizeof(temporary_directory), &memory);
  if (code) {
    release_file_paths(runtime, paths);
    return code == QAPLET_MEMORY_LIMIT ? JS_ThrowOutOfMemory(context) : qaplet_node_limit_error(context);
  }
  int error = mkdir(paths.path, 0700) ? errno : 0;
  struct stat status;
  if (!error && lstat(paths.path, &status)) {
    error = errno;
    rmdir(paths.path);
  }
  if (error) {
    release_file_paths(runtime, paths);
    file_data_free(runtime, memory, sizeof(temporary_directory));
    return os_error(context, error, "mkdir", args[0], FILE_ERROR_NATIVE);
  }
  temporary_directory *entry = memory;
  *entry = (temporary_directory){runtime->temporary_directories, paths, status.st_dev, status.st_ino};
  runtime->temporary_directories = entry;
  return JS_UNDEFINED;
}

qaplet_code qaplet_node_retire_directories(qaplet_runtime *runtime) {
  if (!runtime->temporary_directories) return QAPLET_OK;
  if (runtime->cleanup_reason) return runtime->cleanup_reason;
  qaplet_code code = QAPLET_OK;
  /* Descendants of a terminated process can still be closing files. One
   * shared retry budget bounds the additional delay for the entire runtime. */
  unsigned retries = 8;
  temporary_directory **slot = &runtime->temporary_directories;
  while (*slot) {
    file_remove_result result = {.teardown = 1};
    retire_directory(runtime, slot, &result);
    release_file_remove(runtime, &result);
    if (runtime->cleanup_reason) return runtime->cleanup_reason;
    if (!result.code && retries &&
        (result.error == ENOTEMPTY || result.error == EACCES || result.error == EPERM ||
         result.error == ENOENT || result.error == EBUSY)) {
      --retries;
      nanosleep(&(struct timespec){.tv_nsec = 125000000}, NULL);
      continue;
    }
    if (result.code || result.error) {
      if (!code) code = result.code ? result.code : QAPLET_IO_ERROR;
      slot = &(*slot)->next;
    }
  }
  return code ? code : runtime->cleanup_reason;
}
#endif
