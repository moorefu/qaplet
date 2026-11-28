/* SPDX-License-Identifier: MIT */
typedef struct remove_directory {
  struct remove_directory *parent;
  DIR *handle;
  size_t bytes, length, depth, basename;
  char path[];
} remove_directory;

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

static JSValue file_remove_tree(JSContext *context, qaplet_runtime *runtime, const char *path,
                                size_t original_length, JSValueConst display, int force) {
  size_t display_length;
  const char *original = JS_ToCStringLen(context, &display_length, display);
  if (!original) return JS_EXCEPTION;
  size_t prefix = original_length >= display_length ? original_length - display_length : 0;
  JS_FreeCString(context, original);

  remove_directory *current = NULL;
  const char *syscall = "scandir", *error_path = NULL, *error_name = NULL;
  uint64_t visited = 1;
  int error = 0, close_origin = FILE_ERROR_NATIVE;
  qaplet_code code = remove_open_directory(runtime, NULL, path, &current, &error);
  while (current && !code && !error && active(runtime)) {
    errno = 0;
    struct dirent *child = readdir(current->handle);
    if (!child) {
      error = errno;
      error_path = current->path;
      error_name = NULL;
      syscall = "scandir";
      if (error) break;
      error = directory_close(runtime, current->handle, &close_origin);
      current->handle = NULL;
      if (error) break;
      syscall = "rmdir";
      remove_directory *parent = current->parent;
      if (active(runtime)) {
        int base = parent ? dirfd(parent->handle) : AT_FDCWD;
        if (unlinkat(base, current->path + current->basename, AT_REMOVEDIR) && errno != ENOENT) error = errno;
      }
      if (error) break;
      file_data_free(runtime, current, current->bytes);
      current = parent;
      continue;
    }
    if (!strcmp(child->d_name, ".") || !strcmp(child->d_name, "..")) continue;
    if (visited >= runtime->node_resource_limits.recursive_items ||
        current->length + strlen(child->d_name) + 1 > runtime->node.limits.path_bytes) {
      code = QAPLET_RESOURCE_LIMIT;
      break;
    }
    ++visited;
    error_path = current->path;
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
    } else if (active(runtime) && unlinkat(dirfd(current->handle), child->d_name, 0) && errno != ENOENT) {
      syscall = "unlink";
      error = errno;
    }
  }

  JSValue result = JS_UNDEFINED;
  if (!active(runtime)) result = JS_EXCEPTION;
  else if (code == QAPLET_RESOURCE_LIMIT) result = qaplet_node_limit_error(context);
  else if (code == QAPLET_MEMORY_LIMIT) result = JS_ThrowOutOfMemory(context);
  else if (error && !(force && error == ENOENT))
    result = remove_error(context, display, prefix, error_path, error_name, error, syscall);
  while (current) {
    remove_directory *parent = current->parent;
    if (current->handle) directory_close(runtime, current->handle, &close_origin);
    file_data_free(runtime, current, current->bytes);
    current = parent;
  }
  return result;
}

static JSValue file_rm(JSContext *context, qaplet_runtime *runtime, JSValueConst physical, JSValueConst display,
                       int force, int recursive) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  const char *syscall = "lstat";
  int error = 0, origin = FILE_ERROR_NATIVE;
  JSValue result = JS_UNDEFINED;
  struct stat status;
  /* Removing a symlink with a trailing separator still removes the link
   * itself, without opening the linked directory for removal. */
  size_t original_length = strlen(paths.path), length = original_length, root = mkdir_path_root(paths.path);
  while (length > root && paths.path[length - 1] == '/') paths.path[--length] = 0;
  if (lstat(paths.path, &status)) {
    error = errno;
    origin = windows_error_source(error, FILE_ERROR_NATIVE);
  } else if (S_ISDIR(status.st_mode)) {
    if (!recursive) result = JS_TRUE;
    else if (IsWindows()) result = bad(context, "ERR_QAPLET_UNSUPPORTED", 0);
    else result = file_remove_tree(context, runtime, paths.path, original_length, display, force);
  } else if (active(runtime) && unlink(paths.path)) {
    error = errno;
    origin = windows_error_source(error, FILE_ERROR_NATIVE);
    syscall = "unlink";
  }
  release_file_paths(runtime, paths);
  if (JS_IsException(result) || !active(runtime)) return JS_EXCEPTION;
  if (error && !(force && error == ENOENT)) return os_error(context, error, syscall, display, origin);
  return result;
}
