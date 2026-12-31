/* SPDX-License-Identifier: MIT */
#include "installer.h"
#ifndef QAPLET_GZIP_ONLY
#include <lzma.h>
#endif
#include <third_party/zlib/zlib.h>

enum { GZIP, GUNZIP, XZ, Z_WRAP, Z_UNWRAP, RAW_WRAP, RAW_UNWRAP };

/* Keep WRITE and FINISH compatible with the archive reader's boolean. */
enum { CODEC_WRITE, CODEC_FINISH, CODEC_SYNC, CODEC_FULL, CODEC_RESET };

static int encoding(int mode) {
  return mode == GZIP || mode == Z_WRAP || mode == RAW_WRAP;
}
enum { BLOCK = 32768, MAX_BYTES = 256 << 20, XZ_MEMORY = 16 << 20 };

struct install_decoder {
  qaplet_runtime *runtime;
  int mode, ended, failed;
  size_t input_left, output_left;
#ifdef QAPLET_GZIP_ONLY
  z_stream z;
#else
  union { z_stream z; lzma_stream x; };
  lzma_allocator allocator;
#endif
  uint8_t output[BLOCK];
};

static JSClassID codec_class;
static pthread_once_t once = PTHREAD_ONCE_INIT;
static void allocate_class(void) { JS_NewClassID(&codec_class); }

/* Both libraries run synchronously on the owner thread. Charge even their
 * internal windows/dictionaries to the engine, including during finish. */
static void *allocate(void *rt, size_t count, size_t size) {
  if (!size || count > SIZE_MAX / size) return NULL;
  return js_malloc_rt(rt, count * size);
}

static void *z_allocate(void *rt, unsigned count, unsigned size) {
  return allocate(rt, count, size);
}

static void deallocate(void *rt, void *p) { js_free_rt(rt, p); }

void install_decoder_close(install_decoder *s) {
  if (!s) return;
#ifndef QAPLET_GZIP_ONLY
  if (s->mode == XZ) lzma_end(&s->x);
  else
#endif
  if (encoding(s->mode)) deflateEnd(&s->z);
  else inflateEnd(&s->z);
  js_free_rt(s->runtime->engine, s);
}

static install_decoder *codec_open(qaplet_runtime *r, int mode, size_t limit, int window,
                                   size_t input, size_t memory, install_codec_limit *failure) {
  *failure = (install_codec_limit){0};
  JSRuntime *rt = r->engine;
  if (qaplet_execution_check(r)) return NULL;
  install_decoder *s = js_mallocz_rt(rt, sizeof(*s));
  if (!s) {
    failure->kind = INSTALL_CODEC_ALLOCATION;
    return NULL;
  }
  s->runtime = r;
  s->mode = mode;
  s->input_left = input;
  s->output_left = limit;
#ifdef QAPLET_GZIP_ONLY
  if (mode == XZ) { js_free_rt(rt, s); return NULL; }
#else
  if (mode == XZ) {
    s->allocator = (lzma_allocator){.alloc = allocate, .free = deallocate, .opaque = rt};
    s->x = (lzma_stream)LZMA_STREAM_INIT;
    s->x.allocator = &s->allocator;
    lzma_ret status = lzma_stream_decoder(&s->x, memory, LZMA_TELL_UNSUPPORTED_CHECK);
    if (status == LZMA_OK) return s;
    if (status == LZMA_MEM_ERROR) failure->kind = INSTALL_CODEC_ALLOCATION;
  } else
#endif
  {
    s->z.opaque = rt;
    s->z.zalloc = z_allocate;
    s->z.zfree = deallocate;
    /* zlib selects the wire wrapper by the signed window size. */
    int bits = mode >= RAW_WRAP ? -window : mode >= Z_WRAP ? window : window + 16;
    int status = encoding(mode) ?
      deflateInit2(&s->z, Z_DEFAULT_COMPRESSION, Z_DEFLATED, bits, 8, Z_DEFAULT_STRATEGY) :
      inflateInit2(&s->z, bits);
    if (status == Z_OK) return s;
    if (status == Z_MEM_ERROR) failure->kind = INSTALL_CODEC_ALLOCATION;
  }
  install_decoder_close(s);
  return NULL;
}

install_decoder *install_decoder_open(qaplet_runtime *r, int xz, size_t max_output,
                                      size_t input, size_t memory, install_codec_limit *failure) {
  return codec_open(r, xz ? XZ : GUNZIP, max_output, 15, input, memory, failure);
}

/* Owner thread only. Return a borrowed span until next step or close.
 * A non-NULL error retires the stream. The caller still owns close. */
const char *install_decoder_step(install_decoder *s, const uint8_t *bytes, size_t length,
                                 int operation, size_t *consumed, const uint8_t **output,
                                 size_t *produced, int *done, install_codec_limit *limit) {
  *limit = (install_codec_limit){0};
  *consumed = *produced = 0;
  *output = NULL;
  *done = 0;
  if (s->failed) return "Codec already failed";
  s->failed = 1;
  if (qaplet_execution_check(s->runtime)) return "Codec cancelled";
  if (length && (!bytes || operation != CODEC_WRITE)) return "Invalid codec input";
  if (operation >= CODEC_SYNC && s->mode == XZ) return "Invalid XZ operation";
  if (operation == CODEC_RESET) {
    /* Reset the dictionary, never the lifetime input/output budgets. */
    int status = encoding(s->mode) ? deflateReset(&s->z) : inflateReset(&s->z);
    if (status != Z_OK) return "Codec reset failed";
    s->failed = s->ended = 0;
    *done = 1;
    return NULL;
  }
  /* One probe byte lets a stream at the exact output limit consume its
   * trailer without publishing any excess output. */
  if (length > s->input_left) {
    limit->kind = INSTALL_CODEC_INPUT;
    return "Codec input limit exceeded";
  }
  size_t n = length < BLOCK ? length : BLOCK;
  size_t cap = s->output_left < BLOCK ? s->output_left + 1 : BLOCK;
  size_t read = 0, written = 0;
  /* A flush drains pending output without requiring the final trailer. */
  int finish = operation == CODEC_FINISH;
  int flush = operation == CODEC_SYNC || operation == CODEC_FULL;
  if (!s->ended && (n || finish || flush)) {
#ifndef QAPLET_GZIP_ONLY
    if (s->mode == XZ) {
      lzma_stream *x = &s->x;
      x->next_in = bytes;
      x->avail_in = n;
      x->next_out = s->output;
      x->avail_out = cap;
      lzma_ret status = lzma_code(x, finish ? LZMA_FINISH : LZMA_RUN);
      x->next_in = NULL;
      read = n - x->avail_in;
      written = cap - x->avail_out;
      if (status == LZMA_MEMLIMIT_ERROR) {
        limit->kind = INSTALL_CODEC_XZ;
        limit->memory = lzma_memusage(x);
        return "XZ memory limit exceeded";
      }
      if (status == LZMA_MEM_ERROR) {
        limit->kind = INSTALL_CODEC_ALLOCATION;
        return "Codec allocation failed";
      }
      if (status != LZMA_OK && status != LZMA_STREAM_END)
        return "Invalid or unsupported XZ stream";
      s->ended = status == LZMA_STREAM_END;
    } else
#endif
    {
      z_stream *z = &s->z;
      z->next_in = (uint8_t *)bytes;
      z->avail_in = n;
      z->next_out = s->output;
      z->avail_out = cap;
      int action = operation == CODEC_SYNC ? Z_SYNC_FLUSH : operation == CODEC_FULL ?
                   Z_FULL_FLUSH : finish ? Z_FINISH : Z_NO_FLUSH;
      int status = encoding(s->mode) ? deflate(z, action) : inflate(z, action);
      z->next_in = NULL;
      read = n - z->avail_in;
      written = cap - z->avail_out;
      if (status == Z_MEM_ERROR) {
        limit->kind = INSTALL_CODEC_ALLOCATION;
        return "Codec allocation failed";
      }
      if (status != Z_OK && status != Z_STREAM_END && status != Z_BUF_ERROR)
        return s->mode >= Z_WRAP ? "Deflate processing failed" : "Gzip processing failed";
      s->ended = status == Z_STREAM_END;
    }
    if (!read && !written && !s->ended && !flush)
      return "Truncated or stalled codec stream";
  }
  if (s->ended && read != length) return "Trailing codec data";
  if (written > s->output_left) {
    limit->kind = INSTALL_CODEC_OUTPUT;
    return "Codec output limit exceeded";
  }
  s->input_left -= read;
  s->output_left -= written;
  *consumed = read;
  *output = s->output;
  *produced = written;
  *done = s->ended || (flush && written < cap);
  s->failed = 0;
  return NULL;
}

static void release(JSRuntime *rt, JSValue token) {
  install_decoder *s = JS_GetOpaque(token, codec_class);
  if (!s) return;
  JS_SetOpaque(token, NULL);
  install_decoder_close(s);
}

qaplet_code install_codec_init(qaplet_runtime *r) {
  pthread_once(&once, allocate_class);
  JSClassDef def = {"QapletCodec", .finalizer = release};
  if (!JS_IsRegisteredClass(r->engine, codec_class) &&
      JS_NewClass(r->engine, codec_class, &def) < 0) return QAPLET_MEMORY_LIMIT;
  return QAPLET_OK;
}

JSValue install_codec_close(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  if (argc) release(JS_GetRuntime(c), argv[0]);
  return JS_UNDEFINED;
}

JSValue install_codec_create(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  int64_t mode, limit, window;
  if (argc != 3 || !JS_IsNumber(argv[0]) || !JS_IsNumber(argv[1]) || !JS_IsNumber(argv[2]) ||
      JS_ToInt64(c, &mode, argv[0]) || JS_ToInt64(c, &limit, argv[1]) ||
      JS_ToInt64(c, &window, argv[2]) ||
      mode < GZIP || mode > RAW_UNWRAP || limit < 0 || limit > MAX_BYTES ||
      (window < 8 && !(window == 0 && (mode == GUNZIP || mode == Z_UNWRAP))) ||
      window > 15 || (window == 8 && (mode == RAW_WRAP || mode == GZIP)))
    return JS_ThrowRangeError(c, "Invalid codec parameters");
  JSValue token = JS_NewObjectProtoClass(c, JS_NULL, codec_class);
  if (JS_IsException(token)) return token;
  install_decoder *s = codec_open(JS_GetContextOpaque(c), mode, limit, window, MAX_BYTES,
                                  XZ_MEMORY, &(install_codec_limit){0});
  if (!s) {
    JS_FreeValue(c, token);
    return JS_ThrowInternalError(c, "Codec initialization failed");
  }
  JS_SetOpaque(token, s);
  return token;
}

static JSValue step(JSContext *c, install_decoder *s, const uint8_t *bytes,
                    size_t length, int operation) {
  const uint8_t *output;
  size_t read, written;
  int done;
  const char *error = install_decoder_step(s, bytes, length, operation, &read,
                                           &output, &written, &done, &(install_codec_limit){0});
  if (error) return JS_ThrowInternalError(c, "%s", error);
  JSValue result = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(result)) return result;
  if (JS_DefinePropertyValueStr(c, result, "read", JS_NewInt32(c, read), 0) < 0 ||
      JS_DefinePropertyValueStr(c, result, "done", JS_NewBool(c, done), 0) < 0)
    goto fail;
  JSValue data = written ? JS_NewArrayBufferCopy(c, output, written) : JS_NULL;
  if (JS_IsException(data) || JS_DefinePropertyValueStr(c, result, "data", data, 0) < 0)
    goto fail;
  return result;
fail:
  JS_FreeValue(c, result);
  return JS_EXCEPTION;
}

JSValue install_codec_process(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  int64_t offset, operation;
  if (argc != 4 || !JS_IsNumber(argv[2]) || JS_ToInt64(c, &offset, argv[2]) ||
      !JS_IsNumber(argv[3]) || JS_ToInt64(c, &operation, argv[3]) ||
      offset < 0 || operation < CODEC_WRITE || operation > CODEC_RESET)
    return JS_ThrowTypeError(c, "Invalid codec step");
  install_decoder *s = JS_GetOpaque2(c, argv[0], codec_class);
  if (!s) return JS_EXCEPTION;
  size_t start, length, capacity;
  JSValue backing = JS_GetTypedArrayBuffer(c, argv[1], &start, &length, NULL);
  if (JS_IsException(backing)) return backing;
  uint8_t *base = JS_GetArrayBuffer(c, &capacity, backing);
  JSValue result;
  if (!base && JS_HasException(c)) result = JS_EXCEPTION;
  else if (start > capacity || length > capacity - start || (!base && length) ||
           (uint64_t)offset > length || (operation && length))
    result = JS_ThrowRangeError(c, "Invalid codec input span");
  else
    result = step(c, s, base ? base + start + offset : NULL, length - offset, operation);
  JS_FreeValue(c, backing);
  if (JS_IsException(result)) release(JS_GetRuntime(c), argv[0]);
  return result;
}
