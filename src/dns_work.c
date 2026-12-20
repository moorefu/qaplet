/* SPDX-License-Identifier: MIT */
#include "dns_work.h"
#include "dns_lookup.h"
#include "node_resources.h"
#include <errno.h>
#include <netdb.h>

static void dns_execute(qaplet_work_context *work, qaplet_runtime *runtime, void *payload) {
  (void)runtime;
  if (!qaplet_work_cancelled(work)) qaplet_dns_resolve(payload);
}

static JSValue dns_address(JSContext *ctx, const qaplet_dns_address *answer, int public_result) {
  JSValue result = public_result ? JS_NewObject(ctx) : JS_NewObjectProto(ctx, JS_NULL);
  if (JS_IsException(result)) return result;
  JSValue address = JS_NewString(ctx, answer->address);
  if (JS_IsException(address) ||
      JS_DefinePropertyValueStr(ctx, result, "address", address, JS_PROP_C_W_E) < 0 ||
      JS_DefinePropertyValueStr(ctx, result, "family", JS_NewInt32(ctx, answer->family), JS_PROP_C_W_E) < 0) {
    JS_FreeValue(ctx, result);
    return JS_EXCEPTION;
  }
  return result;
}

static const char *dns_error(const qaplet_dns_request *request) {
  if (request->gai == EAI_AGAIN) return "EAI_AGAIN";
  if (request->gai == EAI_FAIL) return "EAI_FAIL";
  if (request->gai == EAI_MEMORY) return "ENOMEM";
  if (request->gai == EAI_SYSTEM)
    return request->system_error == EOVERFLOW ? "EOVERFLOW" : "EAI_SYSTEM";
  return "ENOTFOUND";
}

static int dns_result(qaplet_runtime *runtime, void *payload, JSValueConst data, JSValue *args) {
  const qaplet_dns_request *request = payload;
  JSContext *ctx = runtime->context;
  int all = JS_IsBool(data) && JS_ToBool(ctx, data);
  if (request->gai) {
    JSValue result = JS_NewObjectProto(ctx, JS_NULL);
    if (JS_IsException(result)) return -1;
    JSValue code = JS_NewString(ctx, dns_error(request));
    if (JS_IsException(code) ||
        JS_DefinePropertyValueStr(ctx, result, "code", code, JS_PROP_C_W_E) < 0 ||
        JS_DefinePropertyValueStr(ctx, result, "gai", JS_NewInt32(ctx, request->gai), JS_PROP_C_W_E) < 0 ||
        JS_DefinePropertyValueStr(ctx, result, "systemError", JS_NewInt32(ctx, request->system_error), JS_PROP_C_W_E) < 0) {
      JS_FreeValue(ctx, result);
      return -1;
    }
    args[0] = result;
  } else if (!all) {
    args[1] = dns_address(ctx, request->answers, 0);
    if (JS_IsException(args[1])) return -1;
  } else {
    JSValue list = JS_NewArray(ctx);
    if (JS_IsException(list)) return -1;
    for (unsigned i = 0; i < request->count; ++i) {
      JSValue item = dns_address(ctx, &request->answers[i], 1);
      if (JS_IsException(item) || JS_DefinePropertyValueUint32(ctx, list, i, item, JS_PROP_C_W_E) < 0) {
        JS_FreeValue(ctx, list);
        return -1;
      }
    }
    args[1] = list;
  }
  return 0;
}

static void dns_discard(qaplet_runtime *runtime, void *payload) {
  /* The worker freed the addrinfo list. WorkPool owns the whole POD buffer. */
  (void)runtime;
  (void)payload;
}

static const qaplet_native_work dns_work = {
  .execute = dns_execute, .result = dns_result, .discard = dns_discard
};

static qaplet_code dns_submit(qaplet_runtime *runtime, const char *host, size_t length, int family,
                              JSValueConst callback, uint64_t *id, int all) {
  if (!runtime->m2_enabled) return QAPLET_UNSUPPORTED;
  if (qaplet_get_lifecycle(runtime) != QAPLET_OPEN) return QAPLET_BAD_STATE;
  if (!id || !JS_IsFunction(runtime->context, callback)) return QAPLET_INVALID_ARGUMENT;
  qaplet_dns_request request;
  qaplet_code code = qaplet_dns_prepare(&request, host, length, family);
  if (code) return code;
  qaplet_native_work_input input = {.provider = &dns_work, .bytes = &request, .length = sizeof(request)};
  return qaplet_native_work_submit(runtime, &input, NULL, 0, callback, JS_NewBool(runtime->context, all), id);
}

qaplet_code qaplet_dns_lookup(qaplet_runtime *runtime, const char *host, size_t length, int family,
                              JSValueConst callback, uint64_t *id) {
  qaplet_code code = qaplet_resource_owner(runtime);
  return code ? code : dns_submit(runtime, host, length, family, callback, id, 0);
}

/* JS calls already run on the owner, including inside a Loop delivery where
 * the external host entry guard would reject reentry. Keep IDs private. */
static JSValue lookup(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  double family;
  if (argc < 3 || !JS_IsString(argv[0]) || !JS_IsNumber(argv[1]) || !JS_IsFunction(ctx, argv[2]))
    return JS_ThrowTypeError(ctx, "Invalid DNS request");
  if (JS_ToFloat64(ctx, &family, argv[1])) return JS_EXCEPTION;
  if (family != 0 && family != 4 && family != 6) return JS_ThrowTypeError(ctx, "Invalid DNS family");
  size_t length;
  const char *host = JS_ToCStringLen(ctx, &length, argv[0]);
  if (!host) return JS_EXCEPTION;
  uint64_t id;
  qaplet_code code = dns_submit(r, host, length, (int)family, argv[2], &id, 1);
  JS_FreeCString(ctx, host);
  if (code == QAPLET_INVALID_ARGUMENT || code == QAPLET_VALUE_TOO_LARGE) return JS_NULL;
  if (code == QAPLET_RESOURCE_LIMIT) return qaplet_node_limit_error(ctx);
  if (code == QAPLET_MEMORY_LIMIT) return JS_ThrowOutOfMemory(ctx);
  if (code) return JS_ThrowInternalError(ctx, "DNS WorkPool unavailable");
  JSValue token = JS_NewBigUint64(ctx, id);
  if (JS_IsException(token)) qaplet_native_work_cancel(r, id);
  return token;
}

static JSValue cancel(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  int64_t id;
  if (!argc || !JS_IsBigInt(ctx, argv[0])) return JS_ThrowTypeError(ctx, "Invalid DNS request ID");
  if (JS_ToBigInt64(ctx, &id, argv[0])) return JS_EXCEPTION;
  qaplet_native_work_cancel(JS_GetContextOpaque(ctx), (uint64_t)id);
  return JS_UNDEFINED;
}

int qaplet_network_bind_dns(JSContext *ctx, JSValueConst bindings) {
  qaplet_runtime *r = JS_GetContextOpaque(ctx);
  JSValue start = JS_NewCFunction(ctx, lookup, "lookup", 3);
  if (JS_IsException(start) || JS_DefinePropertyValueStr(ctx, bindings, "lookup", start, 0) < 0) return -1;
  JSValue stop = JS_NewCFunction(ctx, cancel, "cancel", 1);
  if (JS_IsException(stop) || JS_DefinePropertyValueStr(ctx, bindings, "cancel", stop, 0) < 0) return -1;
  return JS_DefinePropertyValueStr(ctx, bindings, "abort", JS_DupValue(ctx, r->node_abort_service), 0) < 0 ? -1 : 0;
}
