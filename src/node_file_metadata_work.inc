/* SPDX-License-Identifier: MIT */
typedef struct {
  enum file_operation operation;
  qaplet_code code;
  size_t auxiliary_bytes, created;
  uint32_t mode;
  int error;
  file_error_origin origin;
  union { directory_listing listing; file_realpath_result realpath; file_remove_result removal; } output;
} file_metadata_request;

_Static_assert(sizeof(file_metadata_request) % _Alignof(struct stat) == 0, "metadata result alignment");

static void file_metadata_worker(qaplet_work_context *work, qaplet_runtime *runtime, void *payload) {
  file_metadata_request *request = payload;
  void *auxiliary = (void *)(request + 1);
  char *path = (char *)auxiliary + request->auxiliary_bytes;
  if (qaplet_work_cancelled(work)) return;
  file_native_path(path);
  if (request->operation == FILE_STAT || request->operation == FILE_LSTAT)
    request->code = read_file_stat(runtime, request->operation, path, auxiliary, &request->error, &request->origin);
  else if (request->operation == FILE_READDIR)
    read_directory(runtime, work, path, request->mode, &request->output.listing);
  else if (request->operation == FILE_REALPATH)
    read_realpath(runtime, work, path, &request->output.realpath);
  else if (request->operation == FILE_RM)
    read_file_remove(runtime, work, path, request->mode, &request->output.removal);
  else if (request->operation == FILE_MKDIR_RECURSIVE)
    request->code = mkdir_parents(runtime, work, path, request->mode, &request->created, &request->error, &request->origin);
  else {
    char *target = request->operation == FILE_RENAME ? auxiliary : NULL;
    if (target) file_native_path(target);
    if (simple_file_call(request->operation, (file_paths){ .path = path, .dest = target }, request->mode)) {
      request->error = errno;
      request->origin = windows_error_source(request->error, FILE_ERROR_NATIVE);
    }
  }
}

static int file_metadata_result(qaplet_runtime *runtime, void *payload, JSValueConst display, JSValue *args) {
  file_metadata_request *request = payload;
  JSContext *context = runtime->context;
  int stat = request->operation == FILE_STAT || request->operation == FILE_LSTAT;
  if (request->operation == FILE_READDIR || request->operation == FILE_REALPATH || request->operation == FILE_RM) {
    JSValue value;
    if (request->operation == FILE_READDIR) value = directory_listing_value(context, &request->output.listing, display);
    else if (request->operation == FILE_RM) value = file_remove_value(context, &request->output.removal, display);
    else value = realpath_value(context, runtime, (char *)(request + 1) + request->auxiliary_bytes, &request->output.realpath);
    if (JS_IsException(value)) args[0] = JS_GetException(context); else args[1] = value;
    return 0;
  }
  if (request->code) work_error(runtime, request->code);
  else if (request->error) {
    const char *syscall = stat ? (request->operation == FILE_STAT ? "stat" : "lstat") :
      request->operation == FILE_MKDIR_RECURSIVE ? "mkdir" : simple_file_syscall(request->operation);
    if (request->operation == FILE_RENAME) {
      JSValue from = JS_GetPropertyUint32(context, display, 0);
      JSValue dest = JS_GetPropertyUint32(context, display, 1);
      if (!JS_IsException(from) && !JS_IsException(dest))
        file_os_error(context, request->error, syscall, from, dest, request->origin);
      JS_FreeValue(context, from);
      JS_FreeValue(context, dest);
    } else os_error(context, request->error, syscall, display, request->origin);
  }
  else {
    if (stat) args[1] = file_stat_fields(context, (const void *)(request + 1));
    else if (request->created) {
      char *path = (char *)(request + 1) + request->auxiliary_bytes;
      args[1] = mkdir_created_path(context, runtime, path, request->created, display);
    }
    return JS_IsException(args[1]) ? -1 : 0;
  }
  args[0] = JS_GetException(context);
  return 0;
}

static void file_metadata_discard(qaplet_runtime *runtime, void *payload) {
  file_metadata_request *request = payload;
  if (request->operation == FILE_READDIR) release_directory_listing(runtime, request->output.listing);
  else if (request->operation == FILE_REALPATH)
    file_data_free(runtime, request->output.realpath.memory, request->output.realpath.bytes);
  else if (request->operation == FILE_RM) release_file_remove(runtime, &request->output.removal);
}

static const qaplet_native_work metadata_work = {
  .execute = file_metadata_worker, .result = file_metadata_result, .discard = file_metadata_discard
};

static JSValue submit_file_metadata(JSContext *context, qaplet_runtime *runtime, JSValueConst *arguments) {
  if (!active(runtime)) return JS_EXCEPTION;
  int32_t operation;
  uint32_t mode;
  if (JS_ToInt32(context, &operation, arguments[1]) || JS_ToUint32(context, &mode, arguments[7])) return JS_EXCEPTION;
  size_t length, dest_length = 0;
  const char *path = JS_ToCStringLen(context, &length, arguments[2]);
  if (!path) return JS_EXCEPTION;
  if (length > runtime->node.limits.path_bytes || memchr(path, 0, length) || !qaplet_utf8_valid(path, length)) {
    JS_FreeCString(context, path);
    if (length > runtime->node.limits.path_bytes) return qaplet_node_limit_error(context);
    return bad(context, "ERR_INVALID_ARG_VALUE", 0);
  }
  JSValue display = JS_UNDEFINED;
  const char *dest = NULL;
  if (operation == FILE_RENAME) {
    dest = JS_ToCStringLen(context, &dest_length, arguments[5]);
    if (!dest) goto failed;
    if (dest_length > runtime->node.limits.path_bytes) { qaplet_node_limit_error(context); goto failed; }
    if (memchr(dest, 0, dest_length) || !qaplet_utf8_valid(dest, dest_length)) {
      bad(context, "ERR_INVALID_ARG_VALUE", 0);
      goto failed;
    }
    display = JS_NewArray(context);
    if (JS_IsException(display)) goto failed;
    if (JS_DefinePropertyValueUint32(context, display, 0, JS_DupValue(context, arguments[3]), JS_PROP_C_W_E) < 0 ||
        JS_DefinePropertyValueUint32(context, display, 1, JS_DupValue(context, arguments[6]), JS_PROP_C_W_E) < 0)
      goto failed;
  } else display = JS_DupValue(context, arguments[3]);

  size_t auxiliary = dest ? dest_length + 1 : (operation == FILE_STAT || operation == FILE_LSTAT) ? sizeof(struct stat) : 0;
  file_metadata_request request = {.operation = operation, .mode = mode, .origin = FILE_ERROR_NATIVE,
    .auxiliary_bytes = auxiliary};
  qaplet_native_work_input input = {.provider = &metadata_work, .bytes = dest, .length = auxiliary,
    .path = path, .path_length = length + 1};
  uint64_t id;
  int want_id = JS_ToBool(context, arguments[8]);
  qaplet_code code = qaplet_native_work_submit(runtime, &input, &request, sizeof(request),
                                              arguments[4], display, want_id ? &id : NULL);
  JS_FreeValue(context, display);
  if (dest) JS_FreeCString(context, dest);
  JS_FreeCString(context, path);
  if (code) return work_error(runtime, code);
  return want_id ? JS_NewBigUint64(context, id) : JS_UNDEFINED;
failed:
  JS_FreeValue(context, display);
  if (dest) JS_FreeCString(context, dest);
  JS_FreeCString(context, path);
  return JS_EXCEPTION;
}
