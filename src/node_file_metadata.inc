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

static JSValue file_stat(JSContext *context, qaplet_runtime *runtime, enum file_operation operation,
                         JSValueConst physical, JSValueConst display, JSValueConst throw_if_missing) {
  if (!active(runtime)) return JS_EXCEPTION;
  size_t length;
  const char *text = JS_ToCStringLen(context, &length, physical);
  if (!text) return JS_EXCEPTION;
  if (length > runtime->node.limits.path_bytes) {
    JS_FreeCString(context, text);
    return qaplet_node_limit_error(context);
  }
  if (memchr(text, 0, length) || !qaplet_utf8_valid(text, length)) {
    JS_FreeCString(context, text);
    return bad(context, "ERR_INVALID_ARG_VALUE", 0);
  }
  size_t bytes = length + 1;
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code admission = bytes <= runtime->snapshot.limits.native_storage_bytes - runtime->snapshot.native_current_bytes
    ? qaplet_operation_reserve_locked(runtime, bytes) : QAPLET_RESOURCE_LIMIT;
  char *path = admission ? NULL : qaplet_native_alloc_locked(runtime, bytes);
  if (!admission && !path) qaplet_operation_retire_locked(runtime, bytes);
  pthread_mutex_unlock(&runtime->mutex);
  if (!path) {
    JS_FreeCString(context, text);
    return admission ? qaplet_node_limit_error(context) : JS_ThrowOutOfMemory(context);
  }
  memcpy(path, text, bytes);
  JS_FreeCString(context, text);
  qaplet_node_native_path(path);

  struct stat status;
  int running = active(runtime);
  int error = 0, origin = FILE_ERROR_NATIVE;
  if (running && (operation == FILE_STAT ? stat(path, &status) : lstat(path, &status))) {
    error = errno;
    origin = windows_error_source(error, origin);
  }
  pthread_mutex_lock(&runtime->mutex);
  qaplet_operation_retire_locked(runtime, bytes);
  pthread_mutex_unlock(&runtime->mutex);
  qaplet_native_free(runtime, path, bytes);
  if (!running || !active(runtime)) return JS_EXCEPTION;
  if (!error) return file_stat_fields(context, &status);
  if (error == ENOENT && !JS_ToBool(context, throw_if_missing)) return JS_UNDEFINED;
  return os_error(context, error, operation == FILE_STAT ? "stat" : "lstat", display, origin);
}
