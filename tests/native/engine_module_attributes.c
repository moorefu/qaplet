/* SPDX-License-Identifier: MIT */
/* Controlled QuickJS API probe for the opt-in normalization hook. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "engine JSON attributes line %d: %s\n", __LINE__, #expr); return 1; } } while (0)

typedef struct {
  unsigned ordinary_requests, typed_requests, loads, rejected_requests;
} observations;

static char *ordinary_normalize(JSContext *ctx, const char *base, const char *name, void *opaque) {
  (void)base; (void)name;
  observations *seen = opaque;
  ++seen->ordinary_requests;
  return js_strdup(ctx, "engine:answer");
}

static char *typed_normalize(JSContext *ctx, const char *base, const char *name,
                             JSValueConst attributes, void *opaque) {
  (void)base; (void)name;
  observations *seen = opaque;
  ++seen->typed_requests;
  int valid = 0;
  if (!JS_IsUndefined(attributes)) {
    JSValue type = JS_GetPropertyStr(ctx, attributes, "type");
    if (JS_IsException(type)) return NULL;
    if (JS_IsString(type)) {
      size_t length;
      const char *text = JS_ToCStringLen(ctx, &length, type);
      if (!text) { JS_FreeValue(ctx, type); return NULL; }
      valid = length == 4 && !memcmp(text, "json", 4);
      JS_FreeCString(ctx, text);
    }
    JS_FreeValue(ctx, type);
  }
  if (valid) return js_strdup(ctx, "engine:answer");
  ++seen->rejected_requests;
  JS_ThrowTypeError(ctx, "JSON type attribute required");
  return NULL;
}

static int initialize(JSContext *ctx, JSModuleDef *module) {
  return JS_SetModuleExport(ctx, module, "default", JS_NewInt32(ctx, 42));
}

static JSModuleDef *load(JSContext *ctx, const char *name, void *opaque) {
  observations *seen = opaque;
  ++seen->loads;
  JSModuleDef *module = JS_NewCModule(ctx, name, initialize);
  return module && JS_AddModuleExport(ctx, module, "default") >= 0 ? module : NULL;
}

static JSModuleDef *load_typed(JSContext *ctx, const char *name, void *opaque, JSValueConst attributes) {
  (void)attributes;
  return load(ctx, name, opaque);
}

static int execute(JSContext *ctx, const char *source, const char *filename, int rejected) {
  JSValue promise = JS_Eval(ctx, source, strlen(source), filename, JS_EVAL_TYPE_MODULE);
  int success = 0;
  if (JS_IsException(promise)) {
    JSValue error = JS_GetException(ctx);
    JS_FreeValue(ctx, error);
    return rejected;
  }
  for (unsigned i = 0; i < 64 && JS_PromiseState(ctx, promise) == JS_PROMISE_PENDING; ++i) {
    JSContext *active = NULL;
    if (JS_ExecutePendingJob(JS_GetRuntime(ctx), &active) <= 0) break;
  }
  success = JS_PromiseState(ctx, promise) == (rejected ? JS_PROMISE_REJECTED : JS_PROMISE_FULFILLED);
  JS_FreeValue(ctx, promise);
  return success;
}

int main(void) {
  observations seen = {0};
  JSRuntime *runtime = JS_NewRuntime();
  CHECK(runtime);
  JSContext *ctx = JS_NewContext(runtime);
  CHECK(ctx);
  JS_SetModuleLoaderFunc2(runtime, ordinary_normalize, load_typed, NULL, &seen);
  JS_SetModuleNormalizeFunc2(runtime, typed_normalize);
  const char *warm =
    "import * as first from 'answer' with {type:'json'};"
    "if(first.default!==42)throw Error('default');"
    "for(const options of [undefined,{with:{type:'plain'}}]){"
    "try{await import('answer',options);throw Error('accepted')}catch(e){if(!(e instanceof TypeError))throw e;}}"
    "if(await import('answer',{with:{type:'json'}})!==first)throw Error('split identity');";
  CHECK(execute(ctx, warm, "warm.mjs", 0));
  CHECK(execute(ctx, "import 'answer';", "rejected-static.mjs", 1));
  CHECK(seen.typed_requests == 5 && seen.rejected_requests == 3 && seen.loads == 1 && !seen.ordinary_requests);

  const char *legacy = "if((await import('answer')).default!==42)throw Error('legacy module');";
  JS_SetModuleNormalizeFunc2(runtime, NULL);
  CHECK(execute(ctx, legacy, "uninstalled.mjs", 0));
  JS_SetModuleNormalizeFunc2(runtime, typed_normalize);
  JS_SetModuleLoaderFunc2(runtime, ordinary_normalize, load_typed, NULL, &seen);
  CHECK(execute(ctx, legacy, "loader2-reset.mjs", 0));
  JS_SetModuleNormalizeFunc2(runtime, typed_normalize);
  JS_SetModuleLoaderFunc(runtime, ordinary_normalize, load, &seen);
  CHECK(execute(ctx, legacy, "loader1-reset.mjs", 0));
  CHECK(seen.ordinary_requests == 3 && seen.typed_requests == 5 && seen.loads == 1);
  JS_FreeContext(ctx);
  JS_FreeRuntime(runtime);
  puts("engine JSON attributes: pass");
  return 0;
}
