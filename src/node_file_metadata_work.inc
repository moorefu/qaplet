/* SPDX-License-Identifier: MIT */
typedef struct {
  enum file_operation operation;
  qaplet_code code;
  int error, origin;
} file_metadata_request;

_Static_assert(sizeof(file_metadata_request) % _Alignof(struct stat) == 0, "metadata result alignment");

static void file_metadata_worker(qaplet_work_context *work, qaplet_runtime *runtime, void *payload) {
  file_metadata_request *request = payload;
  struct stat *status = (void *)(request + 1);
  char *path = (void *)(status + 1);
  if (qaplet_work_cancelled(work)) return;
  file_native_path(path);
  request->code = read_file_stat(runtime, request->operation, path, status, &request->error, &request->origin);
}

static int file_metadata_result(qaplet_runtime *runtime, void *payload, JSValueConst display, JSValue *args) {
  file_metadata_request *request = payload;
  JSContext *context = runtime->context;
  if (request->code) work_error(runtime, request->code);
  else if (request->error) os_error(context, request->error, request->operation == FILE_STAT ? "stat" : "lstat",
                                     display, request->origin);
  else {
    args[1] = file_stat_fields(context, (const void *)(request + 1));
    return JS_IsException(args[1]) ? -1 : 0;
  }
  args[0] = JS_GetException(context);
  return 0;
}

static void file_metadata_discard(qaplet_runtime *runtime, void *payload) {
  /* The shared slot owns the complete POD request and output. */
  (void)runtime;
  (void)payload;
}

static const qaplet_native_work metadata_work = {
  .execute = file_metadata_worker, .result = file_metadata_result, .discard = file_metadata_discard
};

static JSValue submit_file_metadata(JSContext *context, qaplet_runtime *runtime, JSValueConst *arguments) {
  if (!active(runtime)) return JS_EXCEPTION;
  int32_t operation;
  if (JS_ToInt32(context, &operation, arguments[1])) return JS_EXCEPTION;
  size_t length;
  const char *path = JS_ToCStringLen(context, &length, arguments[2]);
  if (!path) return JS_EXCEPTION;
  if (length > runtime->node.limits.path_bytes || memchr(path, 0, length) || !qaplet_utf8_valid(path, length)) {
    JS_FreeCString(context, path);
    if (length > runtime->node.limits.path_bytes) return qaplet_node_limit_error(context);
    return bad(context, "ERR_INVALID_ARG_VALUE", 0);
  }
  file_metadata_request request = {.operation = operation, .origin = FILE_ERROR_NATIVE};
  qaplet_native_work_input input = {.provider = &metadata_work, .length = sizeof(struct stat),
    .path = path, .path_length = length + 1};
  qaplet_code code = qaplet_native_work_submit(runtime, &input, &request, sizeof(request),
                                              arguments[4], arguments[3], NULL);
  JS_FreeCString(context, path);
  return code ? work_error(runtime, code) : JS_UNDEFINED;
}
