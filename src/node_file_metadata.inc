/* SPDX-License-Identifier: MIT */
static double stat_milliseconds(struct timespec time) {
  return (double)time.tv_sec * 1000 + (double)time.tv_nsec / 1000000;
}

static JSValue file_stat_fields(JSContext *context, const struct stat *status) {
  /* Field order matches the private Stats factory in node_files.js. */
  const double fields[] = {
    status->st_dev, status->st_mode, status->st_nlink, status->st_uid,
    status->st_gid, status->st_rdev, status->st_blksize, status->st_ino,
    status->st_size, status->st_blocks, stat_milliseconds(status->st_atim),
    stat_milliseconds(status->st_mtim), stat_milliseconds(status->st_ctim),
    stat_milliseconds(status->st_birthtim)
  };
  JSValue result = JS_NewArray(context);
  if (JS_IsException(result)) return result;
  for (uint32_t i = 0; i < sizeof(fields) / sizeof(*fields); ++i) {
    if (JS_DefinePropertyValueUint32(context, result, i, JS_NewFloat64(context, fields[i]), JS_PROP_C_W_E) < 0) {
      JS_FreeValue(context, result);
      return JS_EXCEPTION;
    }
  }
  return result;
}

typedef struct { char *path, *dest; size_t bytes; } file_paths;

static int file_work_running(qaplet_runtime *runtime, qaplet_work_context *work) {
  return work ? !qaplet_work_cancelled(work) : !qaplet_execution_check(runtime);
}

static void file_native_path(char *path) {
  if (IsWindows()) {
    for (char *p = path; *p; ++p) if (*p == '\\') *p = '/';
    if (!strncmp(path, "//?/UNC/", 8)) memmove(path + 2, path + 8, strlen(path + 8) + 1);
    else if (!strncmp(path, "//?/", 4) && path[4] && path[5] == ':') memmove(path, path + 4, strlen(path + 4) + 1);
  }
  qaplet_node_native_path(path);
}

static int copy_file_paths(JSContext *context, qaplet_runtime *runtime, JSValueConst path,
                           JSValueConst dest, file_paths *paths) {
  size_t length = 0, dest_length = 0;
  const char *first = JS_ToCStringLen(context, &length, path);
  if (!first) return -1;
  const char *second = JS_IsUndefined(dest) ? NULL : JS_ToCStringLen(context, &dest_length, dest);
  if (!second && !JS_IsUndefined(dest)) goto fail;
  if (length > runtime->node.limits.path_bytes || dest_length > runtime->node.limits.path_bytes) {
    qaplet_node_limit_error(context);
    goto fail;
  }
  if (memchr(first, 0, length) || !qaplet_utf8_valid(first, length) ||
      (second && (memchr(second, 0, dest_length) || !qaplet_utf8_valid(second, dest_length)))) {
    bad(context, "ERR_INVALID_ARG_VALUE", 0);
    goto fail;
  }
  size_t bytes = length + 1 + (second ? dest_length + 1 : 0);
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code admission = bytes <= runtime->snapshot.limits.native_storage_bytes - runtime->snapshot.native_current_bytes
    ? qaplet_operation_reserve_locked(runtime, bytes) : QAPLET_RESOURCE_LIMIT;
  char *copy = admission ? NULL : qaplet_native_alloc_locked(runtime, bytes);
  if (!admission && !copy) qaplet_operation_retire_locked(runtime, bytes);
  pthread_mutex_unlock(&runtime->mutex);
  if (!copy) {
    if (admission) qaplet_node_limit_error(context); else JS_ThrowOutOfMemory(context);
    goto fail;
  }
  paths->path = copy; paths->dest = second ? copy + length + 1 : NULL; paths->bytes = bytes;
  memcpy(copy, first, length + 1);
  file_native_path(copy);
  if (second) {
    memcpy(paths->dest, second, dest_length + 1);
    file_native_path(paths->dest);
    JS_FreeCString(context, second);
  }
  JS_FreeCString(context, first);
  return 0;
fail:
  if (second) JS_FreeCString(context, second);
  JS_FreeCString(context, first);
  return -1;
}

static void release_file_paths(qaplet_runtime *runtime, file_paths paths) {
  pthread_mutex_lock(&runtime->mutex);
  qaplet_operation_retire_locked(runtime, paths.bytes);
  pthread_mutex_unlock(&runtime->mutex);
  qaplet_native_free(runtime, paths.path, paths.bytes);
}

static qaplet_code windows_lstat_link(qaplet_runtime *, const char *, struct stat *, int *, file_error_origin *);

static qaplet_code read_file_stat(qaplet_runtime *runtime, enum file_operation operation, const char *path,
                                  struct stat *status, int *error, file_error_origin *origin) {
  if (operation == FILE_STAT ? stat(path, status) : lstat(path, status)) {
    *error = errno;
    *origin = windows_error_source(*error, FILE_ERROR_NATIVE);
  } else if (operation == FILE_LSTAT && IsWindows() && !S_ISLNK(status->st_mode))
    return windows_lstat_link(runtime, path, status, error, origin);
  return QAPLET_OK;
}

static JSValue file_stat(JSContext *context, qaplet_runtime *runtime, enum file_operation operation,
                         JSValueConst physical, JSValueConst display, JSValueConst throw_if_missing) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;

  struct stat status;
  int running = active(runtime);
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  qaplet_code code = QAPLET_OK;
  if (running) code = read_file_stat(runtime, operation, paths.path, &status, &error, &origin);
  release_file_paths(runtime, paths);
  if (!running || !active(runtime)) return JS_EXCEPTION;
  if (code == QAPLET_RESOURCE_LIMIT) return qaplet_node_limit_error(context);
  if (!error) return file_stat_fields(context, &status);
  if (error == ENOENT && !JS_ToBool(context, throw_if_missing)) return JS_UNDEFINED;
  return os_error(context, error, operation == FILE_STAT ? "stat" : "lstat", display, origin);
}

static int simple_file_call(enum file_operation operation, file_paths paths, uint32_t mode) {
  switch (operation) {
    case FILE_MKDIR: return mkdir(paths.path, mode);
    case FILE_RENAME: return rename(paths.path, paths.dest);
    case FILE_UNLINK: return unlink(paths.path);
    case FILE_ACCESS: return access(paths.path, mode);
    case FILE_EXISTS: return access(paths.path, F_OK);
    default: errno = EINVAL; return -1;
  }
}

static const char *simple_file_syscall(enum file_operation operation) {
  static const char *const syscalls[] = {"mkdir", "rename", "unlink", "access", "access"};
  return syscalls[operation - FILE_MKDIR];
}

static JSValue file_mutation(JSContext *context, qaplet_runtime *runtime, enum file_operation operation,
                             JSValueConst *arguments) {
  if (!active(runtime)) return JS_EXCEPTION;
  uint32_t mode = 0;
  if (JS_ToUint32(context, &mode, arguments[5])) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, arguments[1], arguments[3], &paths)) return JS_EXCEPTION;
  int running = active(runtime);
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  if (running && simple_file_call(operation, paths, mode)) {
    error = errno;
    origin = windows_error_source(error, origin);
  }
  release_file_paths(runtime, paths);
  if (!running || !active(runtime)) return JS_EXCEPTION;
  if (operation == FILE_EXISTS) return JS_NewBool(context, !error);
  if (!error) return JS_UNDEFINED;
  return file_os_error(context, error, simple_file_syscall(operation), arguments[2], arguments[4], origin);
}

static size_t mkdir_path_root(const char *path) {
  if (path[0] != '/') return 0;
  if (!IsWindows()) return 1;
  if (path[1] != '/') return path[1] && path[2] == '/' ? 3 : 1;
  const char *server = strchr(path + 2, '/');
  const char *share = server ? strchr(server + 1, '/') : NULL;
  return share ? (size_t)(share - path + 1) : strlen(path);
}

/* Walk backward to an existing or creatable ancestor, then create the missing
 * descendants in their original spelling. Only one bounded path is retained. */
static qaplet_code mkdir_parents(qaplet_runtime *runtime, qaplet_work_context *work, char *path, uint32_t mode,
                                 size_t *created, int *failure, file_error_origin *origin) {
  size_t root = mkdir_path_root(path), full = strlen(path), end = full;
  uint64_t depth = 0, visited = 0;
  qaplet_code code = QAPLET_OK;
  int reducing = 1;
  for (;;) {
    if (visited == runtime->node_resource_limits.recursive_items || depth >= runtime->node_resource_limits.recursive_depth) {
      code = QAPLET_RESOURCE_LIMIT;
      break;
    }
    code = work ? (qaplet_work_cancelled(work) ? QAPLET_CANCELLED : QAPLET_OK) : qaplet_execution_check(runtime);
    if (code) break;
    ++visited;
    char saved = path[end];
    path[end] = 0;
    int status = mkdir(path, mode);
    int error = status ? errno : 0;
    file_error_origin current_origin = windows_error_source(error, FILE_ERROR_NATIVE);
    if (error == EEXIST) {
      struct stat attributes;
      if (!stat(path, &attributes) && S_ISDIR(attributes.st_mode)) error = 0;
    }
    path[end] = saved;
    if (!error) {
      if (!status && !*created) *created = end;
      if (end == full) break;
      reducing = 0;
      while (end < full && path[end] == '/') ++end;
      while (end < full && path[end] != '/') ++end;
      while (end < full && path[end] == '/' && path[end + 1] == 0) ++end;
      continue;
    }
    if (reducing && error == ENOENT && end > root) {
      while (end > root && path[end - 1] == '/') --end;
      while (end > root && path[end - 1] != '/') --end;
      while (end > root && path[end - 1] == '/') --end;
      ++depth;
      continue;
    }
    *failure = error;
    *origin = current_origin;
    break;
  }
  return code;
}

static JSValue mkdir_created_path(JSContext *context, qaplet_runtime *runtime, char *path, size_t created,
                                 JSValueConst original) {
  if (IsWindows()) {
    path[created] = 0;
    return qaplet_node_filename(runtime, path);
  }
  size_t original_length;
  const char *name = JS_ToCStringLen(context, &original_length, original);
  if (!name) return JS_EXCEPTION;
  size_t prefix = strlen(path) - original_length;
  JSValue result = created > prefix ? JS_NewStringLen(context, name, created - prefix) : JS_UNDEFINED;
  JS_FreeCString(context, name);
  return result;
}

static JSValue file_mkdir_recursive(JSContext *context, qaplet_runtime *runtime, JSValueConst physical,
                                   JSValueConst display, JSValueConst original, JSValueConst mode) {
  if (!active(runtime)) return JS_EXCEPTION;
  uint32_t permissions;
  if (JS_ToUint32(context, &permissions, mode)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  size_t created = 0;
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  qaplet_code code = mkdir_parents(runtime, NULL, paths.path, permissions, &created, &error, &origin);
  JSValue result = JS_UNDEFINED;
  if (!active(runtime)) result = JS_EXCEPTION;
  else if (code == QAPLET_RESOURCE_LIMIT) result = qaplet_node_limit_error(context);
  else if (error) result = os_error(context, error, "mkdir", display, origin);
  else if (created) result = mkdir_created_path(context, runtime, paths.path, created, original);
  release_file_paths(runtime, paths);
  return result;
}
