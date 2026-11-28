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
  qaplet_node_native_path(copy);
  if (second) {
    memcpy(paths->dest, second, dest_length + 1);
    qaplet_node_native_path(paths->dest);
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

static JSValue file_stat(JSContext *context, qaplet_runtime *runtime, enum file_operation operation,
                         JSValueConst physical, JSValueConst display, JSValueConst throw_if_missing) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;

  struct stat status;
  int running = active(runtime);
  int error = 0, origin = FILE_ERROR_NATIVE;
  if (running && (operation == FILE_STAT ? stat(paths.path, &status) : lstat(paths.path, &status))) {
    error = errno;
    origin = windows_error_source(error, origin);
  }
  release_file_paths(runtime, paths);
  if (!running || !active(runtime)) return JS_EXCEPTION;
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

static JSValue file_mutation(JSContext *context, qaplet_runtime *runtime, enum file_operation operation,
                             JSValueConst *arguments) {
  static const char *const syscalls[] = {"mkdir", "rename", "unlink", "access", "access"};
  if (!active(runtime)) return JS_EXCEPTION;
  uint32_t mode = 0;
  if (JS_ToUint32(context, &mode, arguments[5])) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, arguments[1], arguments[3], &paths)) return JS_EXCEPTION;
  int running = active(runtime);
  int error = 0, origin = FILE_ERROR_NATIVE;
  if (running && simple_file_call(operation, paths, mode)) {
    error = errno;
    origin = windows_error_source(error, origin);
  }
  release_file_paths(runtime, paths);
  if (!running || !active(runtime)) return JS_EXCEPTION;
  if (operation == FILE_EXISTS) return JS_NewBool(context, !error);
  if (!error) return JS_UNDEFINED;
  return file_os_error(context, error, syscalls[operation - FILE_MKDIR], arguments[2], arguments[4], origin);
}
