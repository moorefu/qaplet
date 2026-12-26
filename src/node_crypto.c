/* SPDX-License-Identifier: MIT */
#include "node_crypto.h"
#include "crypto_sha256.h"

#if defined(QAPLET_M4_TLS) && defined(QAPLET_PSA_PROVIDER) && \
    defined(QAPLET_NODE_CRYPTO) && defined(QAPLET_TCP_M2)
#define WIDE_HASHES 1
#define HASH_LABEL "Hash"
#else
#define WIDE_HASHES 0
#define HASH_LABEL "SHA-256"
#endif

static JSClassID hash_class;
static pthread_once_t once = PTHREAD_ONCE_INIT;
static void allocate_class(void) { JS_NewClassID(&hash_class); }

/* js_mallocz charges the owning Runtime's engine heap. Detach on
 * completion even if allocating the public result subsequently fails. */
static void release_hash(JSRuntime *rt, JSValue token) {
  qaplet_hash *hash = JS_GetOpaque(token, hash_class);
  if (!hash) return;
  JS_SetOpaque(token, NULL);
  if (hash->active) qaplet_hash_clear(hash);
  js_free_rt(rt, hash);
}

static JSValue start(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  /* start() keeps the SHA-256 default. A null query never initializes PSA. */
  int32_t bits = 256;
  if (argc) {
    if (JS_IsNull(argv[0])) return JS_NewString(c, WIDE_HASHES ? "sha512" : "sha256");
    if (!WIDE_HASHES || !JS_IsString(argv[0]))
      return JS_ThrowTypeError(c, "Invalid hash width");
    if (JS_ToInt32(c, &bits, argv[0])) return JS_EXCEPTION;
    if (bits != 160 && bits != 384 && bits != 512)
      return JS_ThrowTypeError(c, "Invalid hash width");
  }
  JSValue token = JS_NewObjectProtoClass(c, JS_NULL, hash_class);
  if (JS_IsException(token)) return token;
  qaplet_hash *hash = js_mallocz(c, sizeof(*hash));
  if (!hash) { JS_FreeValue(c, token); return JS_EXCEPTION; }
  JS_SetOpaque(token, hash);
  if (qaplet_hash_init(hash, bits)) {
    JS_FreeValue(c, token);
    return JS_ThrowInternalError(c, HASH_LABEL " initialization failed");
  }
  return token;
}

/* Only the private JS factory can pass a token. Borrow the exact typed-array
 * span, without keeping a pointer across a call into JS or a later update. */
static JSValue append(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  qaplet_hash *hash = JS_GetOpaque2(c, argv[0], hash_class);
  if (!hash) return JS_EXCEPTION;
  size_t offset, ignored, element, capacity = 0;
  JSValue backing = JS_GetTypedArrayBuffer(c, argv[1], &offset, &ignored, &element);
  if (JS_IsException(backing)) return JS_EXCEPTION;
  qaplet_runtime *r = JS_GetContextOpaque(c);
  JSValue actual = JS_Call(c, r->typed_array_byte_length, argv[1], 0, NULL);
  int64_t length;
  int failed = JS_IsException(actual) || JS_ToInt64(c, &length, actual);
  JS_FreeValue(c, actual);
  unsigned char *data = failed ? NULL : JS_GetArrayBuffer(c, &capacity, backing);
  JSValue result = JS_UNDEFINED;
  if (failed || (!data && JS_HasException(c))) result = JS_EXCEPTION;
  else if (length < 0 || offset > capacity || (uint64_t)length > capacity - offset ||
           (!data && length)) result = JS_ThrowRangeError(c, "Invalid hash input span");
  else if (qaplet_hash_update(hash, data ? data + offset : NULL, length)) {
    release_hash(JS_GetRuntime(c), argv[0]);
    /* Return the terminal error to JS so it can retire the private field
     * before throwing. Invalid views above leave the hash usable. */
    JS_ThrowInternalError(c, HASH_LABEL " update failed");
    result = JS_GetException(c);
  }
  JS_FreeValue(c, backing);
  return result;
}

static JSValue finish(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  qaplet_hash *hash = JS_GetOpaque2(c, argv[0], hash_class);
  unsigned char out[WIDE_HASHES ? 64 : 32];
  if (!hash) return JS_EXCEPTION;
  int length = qaplet_hash_finish(hash, out, sizeof out);
  release_hash(JS_GetRuntime(c), argv[0]);
  if (length < 0) return JS_ThrowInternalError(c, HASH_LABEL " digest failed");
  return JS_NewArrayBufferCopy(c, out, (size_t)length);
}

#include "node_crypto_source.h"

JSValue qaplet_node_crypto_value(qaplet_runtime *r) {
  if (!r->node_enabled || !r->node_buffer_initialized)
    return JS_ThrowInternalError(r->context, "Unavailable crypto prerequisite");
  return builtin_acquire(r->context, &r->node_crypto, &crypto_factory, r->node_buffer_exports);
}

qaplet_code qaplet_node_crypto_init(qaplet_runtime *r) {
  pthread_once(&once, allocate_class);
  JSClassDef def = {"QapletHash", .finalizer = release_hash};
  if (!JS_IsRegisteredClass(r->engine, hash_class) &&
      JS_NewClass(r->engine, hash_class, &def) < 0) return QAPLET_MEMORY_LIMIT;
  JSValue value = qaplet_node_crypto_value(r);
  if (JS_IsException(value)) return QAPLET_MEMORY_LIMIT;
  JS_FreeValue(r->context, value);
  return QAPLET_OK;
}

static int initialize(JSContext *c, JSModuleDef *m) {
  JSValue value = qaplet_node_crypto_value(JS_GetContextOpaque(c));
  if (JS_IsException(value)) return -1;
  for (size_t i = 0; i < crypto_factory.export_count; ++i) {
    if (qaplet_node_builtin_set_export(c, m, value, crypto_factory.exports[i]) < 0) {
      JS_FreeValue(c, value);
      return -1;
    }
  }
#ifdef QAPLET_M4_TLS
  if (qaplet_node_builtin_set_export(c, m, value, "randomBytes") < 0 ||
      qaplet_node_builtin_set_export(c, m, value, "randomFillSync") < 0) {
    JS_FreeValue(c, value);
    return -1;
  }
#endif
  return qaplet_node_builtin_set_default(c, m, value);
}

JSModuleDef *qaplet_node_crypto_load(qaplet_runtime *r, const char *name) {
  JSModuleDef *m = JS_NewCModule(r->context, name, initialize);
  if (!m) return NULL;
  for (size_t i = 0; i < crypto_factory.export_count; ++i)
    if (JS_AddModuleExport(r->context, m, crypto_factory.exports[i]) < 0) return NULL;
#ifdef QAPLET_M4_TLS
  if (JS_AddModuleExport(r->context, m, "randomBytes") < 0 ||
      JS_AddModuleExport(r->context, m, "randomFillSync") < 0) return NULL;
#endif
  if (JS_AddModuleExport(r->context, m, "default") < 0) return NULL;
  return m;
}
