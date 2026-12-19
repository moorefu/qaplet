/* SPDX-License-Identifier: MIT */
#include "tcp_client.h"

qaplet_code qaplet_tcp_connect_dns(qaplet_runtime *r, qaplet_tcp_client *client, uint16_t port,
                                    JSValueConst error, JSValueConst result) {
  if (!r || !client || !port) return QAPLET_INVALID_ARGUMENT;
  /* The Loop is driving the completion callback, so the host entry guard
   * would reject this owner as busy. Never reenter the driver here. */
  if (!pthread_equal(r->owner, pthread_self())) return QAPLET_WRONG_THREAD;
  if (qaplet_in_notify || !r->m2_enabled || qaplet_get_lifecycle(r) != QAPLET_OPEN ||
      client->socket.state != QAPLET_TCP_NEW) return QAPLET_BAD_STATE;
  if (!JS_IsNull(error)) return QAPLET_IO_ERROR;
  if (JS_IsUndefined(result)) return QAPLET_CANCELLED;
  if (!JS_IsObject(result)) return QAPLET_INVALID_ARGUMENT;

  JSContext *ctx = r->context;
  JSValue family = JS_GetPropertyStr(ctx, result, "family");
  if (JS_IsException(family)) return QAPLET_JS_EXCEPTION;
  int version = JS_VALUE_GET_TAG(family) == JS_TAG_INT ? JS_VALUE_GET_INT(family) : 0;
  JS_FreeValue(ctx, family);
  if (version != 4 && version != 6) return QAPLET_INVALID_ARGUMENT;
  JSValue address = JS_GetPropertyStr(ctx, result, "address");
  if (JS_IsException(address)) return QAPLET_JS_EXCEPTION;
  if (!JS_IsString(address)) {
    JS_FreeValue(ctx, address);
    return QAPLET_INVALID_ARGUMENT;
  }
  size_t length;
  const char *text = JS_ToCStringLen(ctx, &length, address);
  JS_FreeValue(ctx, address);
  if (!text) return QAPLET_JS_EXCEPTION;

  /* No engine operations under the ledger lock. Admission rechecks OPEN. */
  pthread_mutex_lock(&r->mutex);
  client->owner = qaplet_tcp_m2_locked(r);
  qaplet_code code = qaplet_tcp_connect_address(&client->socket, &client->owner, version, text, length, port);
  pthread_mutex_unlock(&r->mutex);
  JS_FreeCString(ctx, text);
  return code;
}
