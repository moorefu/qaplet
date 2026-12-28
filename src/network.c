/* SPDX-License-Identifier: MIT */
#include "network.h"
#include "crypto_provider.h"
#include "net_socket.h"
#include "dns_work.h"
#include <string.h>
#include "installer.h"
#include "node_files.h"
#include "node_stream.h"
#include "node_checkpoints.h"
#include "node_crypto.h"

typedef struct {
  const char *id;
  int slot;
  const char *field;
  const char *const *exports;
  int count;
} network_module;
#include "network_source.h"

static const network_module *lookup(const char *id) {
  for (size_t i = 0; i < sizeof modules / sizeof *modules; i++)
    if (!strcmp(id, modules[i].id)) return &modules[i];
  return NULL;
}

int network_builtin(const char *id) { return lookup(id) != NULL; }

JSValue network_value(qaplet_runtime *r, const char *id) {
  const network_module *m = lookup(id);
  if (!m || r->network_slots[m->slot].state != BUILTIN_READY)
    return JS_ThrowInternalError(r->context, "Network module unavailable");
  return JS_GetPropertyStr(r->context, r->network_slots[m->slot].value, m->field);
}

static int initialize(JSContext *c, JSModuleDef *mod) {
  JSAtom atom = JS_GetModuleName(c, mod);
  const char *name = JS_AtomToCString(c, atom);
  JS_FreeAtom(c, atom);
  if (!name) return -1;
  const network_module *m = lookup(name);
  JS_FreeCString(c, name);
  if (!m) return -1;
  JSValue obj = network_value(JS_GetContextOpaque(c), m->id);
  if (JS_IsException(obj)) return -1;
  for (int i = 0; i < m->count; i++) {
    if (qaplet_node_builtin_set_export(c, mod, obj, m->exports[i]) < 0) {
      JS_FreeValue(c, obj);
      return -1;
    }
  }
  return qaplet_node_builtin_set_default(c, mod, obj);
}

JSModuleDef *network_load(qaplet_runtime *r, const char *id) {
  const network_module *m = lookup(id);
  if (!m) return NULL;
  JSModuleDef *mod = JS_NewCModule(r->context, id, initialize);
  if (!mod) return NULL;
  for (int i = 0; i < m->count; i++)
    if (JS_AddModuleExport(r->context, mod, m->exports[i]) < 0) return NULL;
  return JS_AddModuleExport(r->context, mod, "default") < 0 ? NULL : mod;
}

void network_release(qaplet_runtime *r) {
  /* Slots follow factory acquisition order, including partial startup. */
  for (size_t i = sizeof r->network_slots / sizeof *r->network_slots; i; --i)
    builtin_release(r->context, &r->network_slots[i - 1]);
}

static int put(JSContext *c, JSValueConst imports, const char *name, JSValue v) {
  return JS_IsException(v) || JS_SetPropertyStr(c, imports, name, v) < 0;
}

static int install_bindings(JSContext *c, JSValueConst imports, int (*init)(JSContext *, JSValueConst)) {
  JSValue obj = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(obj)) return -1;
  if (init(c, obj) < 0) {
    JS_FreeValue(c, obj);
    return -1;
  }
  return put(c, imports, "bindings", obj);
}

/* Both factories need a fresh, fixed-size identifier from the provider.
 * Keep this binding private and return only an independent copy. */
static JSValue nonce(JSContext *c, JSValueConst self, int argc, JSValueConst *args) {
  (void)self; (void)argc; (void)args;
  unsigned char bytes[16];
  if (qaplet_crypto_random(bytes, sizeof bytes))
    return JS_ThrowInternalError(c, "Random provider unavailable");
  return JS_NewArrayBufferCopy(c, bytes, sizeof bytes);
}

/* Private RFC 6455 inputs only: a fresh nonce/mask or the fixed-size
 * handshake proof. This primitive does not accept arbitrary messages. */
static JSValue ws_primitive(JSContext *c, JSValueConst self, int argc, JSValueConst *a) {
  (void)self;
  unsigned char bytes[20];
  size_t n = 0;
  if (argc != 1) return JS_ThrowTypeError(c, "expected websocket input");
  if (JS_IsString(a[0])) {
    size_t len;
    const char *key = JS_ToCStringLen(c, &len, a[0]);
    if (!key) return JS_EXCEPTION;
    unsigned char proof[60];
    if (len == 24) memcpy(proof, key, 24);
    JS_FreeCString(c, key);
    if (len != 24) return JS_ThrowTypeError(c, "invalid websocket key");
    memcpy(proof + 24, "258EAFA5-E914-47DA-95CA-C5AB0DC85B11", 36);
    if (qaplet_crypto_init() ||
        psa_hash_compute(PSA_ALG_SHA_1, proof, sizeof proof, bytes, sizeof bytes, &n) != PSA_SUCCESS ||
        n != sizeof bytes) return JS_ThrowInternalError(c, "websocket proof unavailable");
  } else {
    if (!JS_IsBool(a[0])) return JS_ThrowTypeError(c, "invalid websocket input");
    if (JS_ToBool(c, a[0])) return nonce(c, self, 0, NULL);
    n = 4;
    if (qaplet_crypto_random(bytes, n)) return JS_ThrowInternalError(c, "websocket random unavailable");
  }
  return JS_NewArrayBufferCopy(c, bytes, n);
}

/* One synchronous provider call. The owner publishes the fresh backing
 * store only on success. No caller-owned data outlives this frame. */
static JSValue entropy(JSContext *c, JSValueConst self, int argc, JSValueConst *args) {
  (void)self;
  size_t size;
  if (argc != 1) return JS_ThrowTypeError(c, "Expected a buffer");
  uint8_t *data = JS_GetArrayBuffer(c, &size, args[0]);
  if (!data && JS_HasException(c)) return JS_EXCEPTION;
  if (size > 4096) return JS_ThrowRangeError(c, "Random byte limit");
  if (size && qaplet_crypto_random(data, size))
    return JS_ThrowInternalError(c, "Random provider unavailable");
  return JS_UNDEFINED;
}

qaplet_code network_init(qaplet_runtime *r) {
  JSContext *c = r->context;
  JSValue imports = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(imports)) return QAPLET_MEMORY_LIMIT;
  if (install_bindings(c, imports, qaplet_network_bind_dns)) goto fail;
  JSValue v = builtin_acquire(c, r->network_slots, &dns_spec, imports);
  if (JS_IsException(v)) goto fail;
  JS_FreeValue(c, v);
  if (install_bindings(c, imports, qaplet_network_bind_socket) ||
      put(c, imports, "dns", network_value(r, "node:dns")) ||
      put(c, imports, "Buffer", JS_GetPropertyStr(c, r->node_buffer_exports, "Buffer")) ||
      put(c, imports, "EventEmitter", JS_GetPropertyStr(c, r->node_events_value, "EventEmitter")) ||
      put(c, imports, "ownedListeners", JS_GetPropertyStr(c, r->node_events_value, "ownedListeners"))) goto fail;
  v = builtin_acquire(c, r->network_slots + 1, &socket_spec, imports);
  if (JS_IsException(v)) goto fail;
  int transfer = put(c, imports, "renewIdle", JS_GetPropertyStr(c, v, "renewIdle"));
  JS_FreeValue(c, v);
  if (transfer) goto fail;
#ifdef QAPLET_INSTALLER
  JSValue codec = JS_DupValue(c, r->installer[installer_index("qaplet:compression")].value);
#else
  if (install_codec_init(r) ||
      put(c, imports, "fs", qaplet_node_files_value(r, "node:fs"))) goto fail;
  builtin_slot private_codec = {0};
  JSValue codec = builtin_acquire(c, &private_codec, &install_codec_factory, imports);
  builtin_release(c, &private_codec);
#endif
  if (put(c, imports, "compression", codec) ||
      put(c, imports, "URL", JS_GetPropertyStr(c, r->node_url_value, "URL")) ||
      put(c, imports, "net", network_value(r, "node:net")) ||
      put(c, imports, "tls", network_value(r, "node:tls"))) goto fail;
  if (put(c, imports, "entropy", JS_NewCFunction(c, entropy, "entropy", 1)) ||
      put(c, imports, "defer", qaplet_node_internal_defer(c)) ||
      put(c, imports, "crypto", qaplet_node_crypto_value(r)) ||
      put(c, imports, "stream", qaplet_node_stream_value(r, "node:stream")) ||
      put(c, imports, "util", JS_DupValue(c, r->node_util_value)) ||
      put(c, imports, "process", JS_DupValue(c, r->node_process_value))) goto fail;
  v = builtin_acquire(c, r->network_slots + 2, &compat_spec, imports);
  if (JS_IsException(v)) goto fail;
  JS_FreeValue(c, v);
  v = builtin_acquire(c, r->network_slots + 3, &http_spec, imports);
  if (JS_IsException(v)) goto fail;
  if (put(c, imports, "wsPrimitive", JS_NewCFunction(c, ws_primitive, "wsPrimitive", 1))) {
    JS_FreeValue(c, v);
    goto fail;
  }
  JSValue ws = builtin_acquire(c, r->network_slots + 4, &ws_spec, imports);
  if (JS_IsException(ws)) {
    JS_FreeValue(c, v);
    goto fail;
  }
  if (put(c, imports, "http", network_value(r, "node:http")) ||
      put(c, imports, "childProcess", JS_GetPropertyStr(c, r->node_child_process_value, "desktop")) ||
      put(c, imports, "fs", qaplet_node_files_value(r, "node:fs")) ||
      put(c, imports, "os", JS_DupValue(c, r->node_os_value)) ||
      put(c, imports, "path", JS_DupValue(c, r->node_path_value)) ||
      put(c, imports, "temporaryDirectory", JS_NewCFunction(c, qaplet_node_temporary_directory, "temporaryDirectory", 2)) ||
      put(c, imports, "nonce", JS_NewCFunction(c, nonce, "nonce", 0))) {
    JS_FreeValue(c, v);
    JS_FreeValue(c, ws);
    goto fail;
  }
  JSValue desktop = builtin_acquire(c, r->network_slots + 5, &desktop_spec, imports);
  if (JS_IsException(desktop)) {
    JS_FreeValue(c, v);
    JS_FreeValue(c, ws);
    goto fail;
  }
  JS_FreeValue(c, desktop);
  JS_FreeValue(c, imports);
  JSValue global = JS_GetGlobalObject(c);
  int failed = JS_IsException(global);
  for (size_t i = 2; !failed && i < http_spec.export_count; ++i) {
    const char *name = http_spec.exports[i];
    JSValue fn = JS_GetPropertyStr(c, v, name);
    failed = JS_IsException(fn) ||
        JS_DefinePropertyValueStr(c, global, name, fn, JS_PROP_CONFIGURABLE | JS_PROP_WRITABLE) < 0;
  }
  if (!failed) {
    JSValue ctor = JS_GetPropertyStr(c, ws, "WebSocket");
    failed = JS_IsException(ctor) ||
        JS_DefinePropertyValueStr(c, global, "WebSocket", ctor, JS_PROP_CONFIGURABLE | JS_PROP_WRITABLE) < 0;
  }
  JS_FreeValue(c, ws);
  JS_FreeValue(c, global);
  JS_FreeValue(c, v);
  return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
fail:
  JS_FreeValue(c, imports);
  return QAPLET_MEMORY_LIMIT;
}
