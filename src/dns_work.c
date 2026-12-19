/* SPDX-License-Identifier: MIT */
#include "dns_work.h"
#include "dns_lookup.h"

static void dns_execute(qaplet_work_context *work, qaplet_runtime *runtime, void *payload) {
  (void)runtime;
  if (!qaplet_work_cancelled(work)) qaplet_dns_resolve(payload);
}

static int dns_result(qaplet_runtime *runtime, void *payload, JSValueConst data, JSValue *args) {
  (void)data;
  const qaplet_dns_request *request = payload;
  JSContext *ctx = runtime->context;
  JSValue result = JS_NewObjectProto(ctx, JS_NULL);
  if (JS_IsException(result)) return -1;
  if (request->gai) {
    if (JS_DefinePropertyValueStr(ctx, result, "gai", JS_NewInt32(ctx, request->gai), JS_PROP_C_W_E) < 0 ||
        JS_DefinePropertyValueStr(ctx, result, "systemError", JS_NewInt32(ctx, request->system_error), JS_PROP_C_W_E) < 0)
      goto failed;
    args[0] = result;
  } else {
    JSValue address = JS_NewString(ctx, request->address);
    if (JS_IsException(address) ||
        JS_DefinePropertyValueStr(ctx, result, "address", address, JS_PROP_C_W_E) < 0 ||
        JS_DefinePropertyValueStr(ctx, result, "family", JS_NewInt32(ctx, request->family), JS_PROP_C_W_E) < 0)
      goto failed;
    args[1] = result;
  }
  return 0;
failed:
  JS_FreeValue(ctx, result);
  return -1;
}

static void dns_discard(qaplet_runtime *runtime, void *payload) {
  /* The worker freed the addrinfo list. WorkPool owns the whole POD buffer. */
  (void)runtime;
  (void)payload;
}

static const qaplet_native_work dns_work = {
  .execute = dns_execute, .result = dns_result, .discard = dns_discard
};

qaplet_code qaplet_dns_lookup(qaplet_runtime *runtime, const char *host, size_t length, int family,
                              JSValueConst callback, uint64_t *id) {
  qaplet_code code = qaplet_resource_owner(runtime);
  if (code) return code;
  if (!runtime->m2_enabled) return QAPLET_UNSUPPORTED;
  if (qaplet_get_lifecycle(runtime) != QAPLET_OPEN) return QAPLET_BAD_STATE;
  if (!id || !JS_IsFunction(runtime->context, callback)) return QAPLET_INVALID_ARGUMENT;
  qaplet_dns_request request;
  code = qaplet_dns_prepare(&request, host, length, family);
  if (code) return code;
  /* The variable-data region is charged to both operation and native storage. */
  qaplet_native_work_input input = {.provider = &dns_work, .bytes = &request, .length = sizeof(request)};
  return qaplet_native_work_submit(runtime, &input, NULL, 0, callback, JS_UNDEFINED, id);
}
