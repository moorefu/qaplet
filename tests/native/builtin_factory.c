/* SPDX-License-Identifier: MIT */
/* Private test linked against the same portable runtime.a as the CLI. */
#include "node_crypto.h"
#include "crypto_sha256.h"
#include <stdio.h>
#include <stdlib.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "failed at line %d\n", __LINE__); exit(1); } } while (0)

/* Test-only linker wrappers. Limited to the watched allocation windows. */
static int watching, fail_next;
static void *allocation;
static int fail_output;
static JSValue original_error;

#ifdef QAPLET_INSTALLER
#include "installer.h"
#include <string.h>
static const char *fail_field;
JSValue __real_JS_NewStringLen(JSContext *, const char *, size_t);
JSValue __wrap_JS_NewStringLen(JSContext *c, const char *text, size_t length) {
  if (!fail_field || length != strlen(fail_field) || memcmp(text, fail_field, length))
    return __real_JS_NewStringLen(c, text, length);
  fail_field = NULL;
  JS_ThrowOutOfMemory(c);
  original_error = JS_GetException(c);
  return JS_Throw(c, JS_DupValue(c, original_error));
}

/* Fail one real codec allocation, without exhausting the JS heap used to
 * report the error. These wrappers are linked only into the factory probe. */
enum { CODEC_NONE, CODEC_OPEN, CODEC_STEP };
static int fault_phase, active_phase;
void *__real_js_malloc_rt(JSRuntime *, size_t);
void *__wrap_js_malloc_rt(JSRuntime *rt, size_t size) {
  if (fault_phase && fault_phase == active_phase) {
    fault_phase = CODEC_NONE;
    return NULL;
  }
  return __real_js_malloc_rt(rt, size);
}

install_decoder *__real_install_decoder_open(qaplet_runtime *, int, size_t, size_t,
                                             size_t, install_codec_limit *);
install_decoder *__wrap_install_decoder_open(qaplet_runtime *r, int xz, size_t output,
                                             size_t input, size_t memory, install_codec_limit *limit) {
  active_phase = CODEC_OPEN;
  install_decoder *decoder = __real_install_decoder_open(r, xz, output, input, memory, limit);
  active_phase = CODEC_NONE;
  return decoder;
}

const char *__real_install_decoder_step(install_decoder *, const uint8_t *, size_t, int,
                                        size_t *, const uint8_t **, size_t *, int *, install_codec_limit *);
const char *__wrap_install_decoder_step(install_decoder *s, const uint8_t *data, size_t length,
                                        int op, size_t *used, const uint8_t **output, size_t *written,
                                        int *done, install_codec_limit *limit) {
  active_phase = CODEC_STEP;
  const char *error = __real_install_decoder_step(s, data, length, op, used, output, written, done, limit);
  active_phase = CODEC_NONE;
  return error;
}

static void archive_codec_faults(qaplet_runtime *r, JSValueConst inspect, const char *name) {
  JSContext *c = r->context;
  uint64_t files = r->node_files_current, handles = r->native_handles;
  JSValue file = JS_NewString(c, name);
  for (int phase = CODEC_OPEN; phase <= CODEC_STEP; ++phase) {
    fault_phase = phase;
    CHECK(JS_IsException(JS_Call(c, inspect, JS_UNDEFINED, 1, &file)) && !fault_phase);
    JSValue error = JS_GetException(c);
    const char *keys[] = {"code", "reason", "limit", "actual"};
    const char *expected[] = {"ERR_ARCHIVE_LIMIT", "ALLOCATION_FAILED"};
    for (int i = 0; i < 4; ++i) {
      JSValue field = JS_GetPropertyStr(c, error, keys[i]);
      if (i < 2) {
        const char *value = JS_ToCString(c, field);
        CHECK(value && !strcmp(value, expected[i]));
        JS_FreeCString(c, value);
      } else CHECK(JS_IsNull(field));
      JS_FreeValue(c, field);
    }
    JS_FreeValue(c, error);
    CHECK(!r->archive_busy && !r->native_reserved_handles);
    CHECK(r->node_files_current == files && r->native_handles == handles);
    JSValue report = JS_Call(c, inspect, JS_UNDEFINED, 1, &file);
    CHECK(JS_IsObject(report));
    JS_FreeValue(c, report);
    CHECK(r->node_files_current == files && r->native_handles == handles);
  }
  JS_FreeValue(c, file);
  printf("%s allocation failures during open and decode released all handles\\n", name);
}

static void archive_fields(qaplet_runtime *r) {
  JSContext *c = r->context;
  int index = installer_index("qaplet:archive");
  CHECK(index >= 0 && r->installer[index].state == BUILTIN_READY);
  JSValue inspect = JS_GetPropertyStr(c, r->installer[index].value, "inspectSync");
  JSValue file = JS_NewString(c, "archive-error.tar");
  const char *fields[] = {"Unsafe archive path", "ERR_ARCHIVE_PATH", "../bad"};
  for (size_t i = 0; i < sizeof fields / sizeof *fields; ++i) {
    fail_field = fields[i];
    CHECK(JS_IsException(JS_Call(c, inspect, JS_UNDEFINED, 1, &file)) && !fail_field);
    JSValue thrown = JS_GetException(c);
    CHECK(JS_IsError(c, thrown) && JS_StrictEq(c, original_error, thrown));
    JS_FreeValue(c, thrown);
    JS_FreeValue(c, original_error);
  }
  JS_FreeValue(c, file);
  archive_codec_faults(r, inspect, "archive-test.tar.gz");
  archive_codec_faults(r, inspect, "archive-test.tar.xz");
  JS_FreeValue(c, inspect);
  puts("archive field allocation failures preserve exception identity");
}
#endif

JSValue __real_JS_NewArrayBufferCopy(JSContext *, const uint8_t *, size_t);

JSValue __wrap_JS_NewArrayBufferCopy(JSContext *c, const uint8_t *bytes, size_t size) {
  if (!fail_output) return __real_JS_NewArrayBufferCopy(c, bytes, size);
  CHECK(size == 32 && !allocation);
  fail_output = 0;
  JS_ThrowOutOfMemory(c);
  original_error = JS_GetException(c);
  return JS_Throw(c, JS_DupValue(c, original_error));
}

void *__real_js_mallocz(JSContext *, size_t);
void __real_js_free_rt(JSRuntime *, void *);

void *__wrap_js_mallocz(JSContext *c, size_t size) {
  if (!watching || size != sizeof(qaplet_sha256)) return __real_js_mallocz(c, size);
  CHECK(!allocation);
  if (fail_next) {
    fail_next = 0;
    JS_ThrowOutOfMemory(c);
    return NULL;
  }
  allocation = __real_js_mallocz(c, size);
  return allocation;
}

void __wrap_js_free_rt(JSRuntime *rt, void *p) {
  if (p == allocation) allocation = NULL;
  __real_js_free_rt(rt, p);
}

static JSValue hash(qaplet_runtime *r, int fail) {
  JSContext *c = r->context;
  JSValue fn = JS_GetPropertyStr(c, r->node_crypto.value, "createHash");
  JSValue algorithm = JS_NewString(c, "sha256");
  watching = 1;
  fail_next = fail;
  JSValue h = JS_Call(c, fn, JS_UNDEFINED, 1, &algorithm);
  watching = 0;
  JS_FreeValue(c, algorithm);
  JS_FreeValue(c, fn);
  CHECK(!fail_next && (fail ? !allocation : allocation != NULL));
  return h;
}

static void lifecycle(qaplet_runtime *r) {
  JSContext *c = r->context;
  CHECK(JS_IsException(hash(r, 1)));
  JS_FreeValue(c, JS_GetException(c));
  JSValue h = hash(r, 0);
  CHECK(JS_IsObject(h));
  JSValue digest = JS_GetPropertyStr(c, h, "digest");
  JSValue bytes = JS_Call(c, digest, h, 0, NULL);
  CHECK(!allocation && JS_IsObject(bytes));
  JS_FreeValue(c, bytes);
  JS_FreeValue(c, digest);
  JS_FreeValue(c, h);
  /* Simulate the last legal stream position without allocating an enormous
   * input. One more byte must retire the backend and the wrapper together. */
  h = hash(r, 0);
  ((qaplet_sha256 *)allocation)->bytes = UINT64_MAX / 8;
  const char terminal[] =
      "((h, done) => { let seen = done ? 1 : 0;"
      "if (!done) try { h.update('x'); } catch (e) { if (e.name === 'InternalError') ++seen; }"
      "try { h.update('x'); } catch (e) { if (e.code === 'ERR_CRYPTO_HASH_FINALIZED') ++seen; }"
      "try { h.digest(); } catch (e) { if (e.code === 'ERR_CRYPTO_HASH_FINALIZED') ++seen; }"
      "return seen === 3; })";
  JSValue check = JS_Eval(c, terminal, sizeof terminal - 1, "<terminal>", JS_EVAL_TYPE_GLOBAL);
  CHECK(JS_IsFunction(c, check));
  JSValue ok = JS_Call(c, check, JS_UNDEFINED, 1, &h);
  CHECK(JS_IsBool(ok) && JS_ToBool(c, ok) && !allocation);
  JS_FreeValue(c, ok);
  JS_FreeValue(c, h);
  h = hash(r, 0);
  digest = JS_GetPropertyStr(c, h, "digest");
  fail_output = 1;
  CHECK(JS_IsException(JS_Call(c, digest, h, 0, NULL)));
  CHECK(!fail_output && !allocation);
  JSValue thrown = JS_GetException(c);
  CHECK(JS_IsError(c, thrown) && JS_StrictEq(c, original_error, thrown));
  JS_FreeValue(c, thrown);
  JS_FreeValue(c, original_error);
  JS_FreeValue(c, digest);
  JSValue args[] = {h, JS_TRUE};
  ok = JS_Call(c, check, JS_UNDEFINED, 2, args);
  CHECK(JS_IsBool(ok) && JS_ToBool(c, ok));
  JS_FreeValue(c, ok);
  JS_FreeValue(c, check);
  JS_FreeValue(c, h);
  JSValue global = JS_GetGlobalObject(c);
  CHECK(JS_SetPropertyStr(c, global, "unfinished", hash(r, 0)) >= 0);
  JS_FreeValue(c, global);
  CHECK(allocation);
}

static builtin_slot probe;
static unsigned calls;
static const builtin_factory recursive;

static JSValue enter(JSContext *c, JSValueConst self, int n, JSValueConst *args) {
  ++calls;
  return builtin_acquire(c, &probe, &recursive, JS_UNDEFINED);
}

static const builtin_argument service[] = {{"enter", enter, 0}};
static const char source[] = "(enter => { enter(); return {}; })";
static const builtin_factory recursive = {
  "probe", "<probe>", source, sizeof source - 1, service, 1, NULL, 0
};

static void rejected(JSContext *c, const builtin_factory *factory) {
  CHECK(JS_IsException(builtin_acquire(c, &probe, factory, JS_UNDEFINED)));
  CHECK(probe.state == BUILTIN_FAILED);
  JSValue error = JS_GetException(c);
  CHECK(JS_IsError(c, error));
  CHECK(JS_IsException(builtin_acquire(c, &probe, factory, JS_UNDEFINED)));
  JSValue second = JS_GetException(c);
  CHECK(JS_StrictEq(c, error, second));
  JS_FreeValue(c, second);
  JS_FreeValue(c, error);
  builtin_release(c, &probe);
  builtin_release(c, &probe);
}

static qaplet_runtime *create(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  qaplet_runtime *r = NULL;
  for (int i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_IGNORE;
  CHECK(qaplet_create_m3(&config, &r, NULL) == QAPLET_OK);
  CHECK(r->node_crypto.state == BUILTIN_READY);
  return r;
}

static void retire(qaplet_runtime *r) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(r->node_crypto.state == BUILTIN_NEW);
  CHECK(qaplet_quiesce(r, 5000, &drive, NULL) == QAPLET_OK);
  CHECK(drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
}

#ifdef QAPLET_INSTALLER
#include "m7_runtimes.inc"
#endif

int main(int argc, char **argv) {
#ifdef QAPLET_INSTALLER
  if (argc == 2 && !strcmp(argv[1], "--resource-runtimes")) return resource_runtimes();
#else
  (void)argc;
  (void)argv;
#endif
  qaplet_runtime *a = create(), *b = create();
  CHECK(JS_VALUE_GET_PTR(a->node_crypto.value) != JS_VALUE_GET_PTR(b->node_crypto.value));
  JSValue first = qaplet_node_crypto_value(a);
  CHECK(qaplet_node_crypto_init(a) == QAPLET_OK);
  CHECK(JS_StrictEq(a->context, first, a->node_crypto.value));
  JS_FreeValue(a->context, first);
  rejected(a->context, &recursive);
  CHECK(calls == 1);
  const builtin_argument partial[] = {{"enter", enter, 0}, {"Buffer", NULL, 0}};
  builtin_factory missing = recursive;
  missing.arguments = partial;
  missing.count = 2;
  rejected(a->context, &missing);
  CHECK(calls == 1);
#ifdef QAPLET_INSTALLER
  archive_fields(a);
#endif
  lifecycle(a);
  retire(a);
  CHECK(!allocation);
  CHECK(b->node_crypto.state == BUILTIN_READY);
  /* QuickJS can reuse already charged arena blocks. Retain live hashes
   * until the first request for another arena hits the real heap limit. */
  JSValue fn = JS_GetPropertyStr(b->context, b->node_crypto.value, "createHash");
  JSValue algorithm = JS_NewString(b->context, "sha256");
  JSValue pending[1024];
  size_t count = 0;
  uint64_t saved = b->snapshot.limits.engine_heap_bytes;
  b->snapshot.limits.engine_heap_bytes = b->snapshot.engine_current_bytes;
  while (count < sizeof pending / sizeof *pending) {
    JSValue h = JS_Call(b->context, fn, JS_UNDEFINED, 1, &algorithm);
    if (JS_IsException(h)) break;
    pending[count++] = h;
  }
  b->snapshot.limits.engine_heap_bytes = saved;
  CHECK(count < sizeof pending / sizeof *pending);
  CHECK(atomic_load(&b->published_core_reason) == QAPLET_MEMORY_LIMIT);
  JS_FreeValue(b->context, JS_GetException(b->context));
  while (count) JS_FreeValue(b->context, pending[--count]);
  JS_FreeValue(b->context, fn);
  JS_FreeValue(b->context, algorithm);
  retire(b);
  puts("factory identity, isolated runtimes, cached failure and teardown ok");
  return 0;
}
