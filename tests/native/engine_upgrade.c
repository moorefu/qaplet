/* SPDX-License-Identifier: MIT */
/* Native sanitizer supplement for the pinned patched engine. */
#include "quickjs.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static JSValue collect(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
  JS_RunGC(JS_GetRuntime(ctx));
  return JS_UNDEFINED;
}

static int resumed;
static JSValue record_resume(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
  resumed++;
  return JS_UNDEFINED;
}

static int interrupt(JSRuntime *rt, void *opaque) {
  int *polls = opaque;
  if (++*polls < 2) return 0;
  JS_RequestTermination(rt, JS_TERMINATION_CORE);
  return 1;
}

static int evaluate(JSContext *ctx, const char *name, const char *code, int expected) {
  JSValue result = JS_Eval(ctx, code, strlen(code), name, JS_EVAL_TYPE_GLOBAL);
  int32_t value = 0;
  int pass = !JS_IsException(result) && !JS_ToInt32(ctx, &value, result) && value == expected;
  if (JS_HasException(ctx)) {
    JSValue error = JS_GetException(ctx);
    const char *message = JS_ToCString(ctx, error);
    fprintf(stderr, "%s: %s\n", name, message ? message : "exception");
    JS_FreeCString(ctx, message);
    JS_FreeValue(ctx, error);
    pass = 0;
  }
  JS_FreeValue(ctx, result);
  printf("%s %s\n", name, pass ? "pass" : "fail");
  return pass;
}

static int script(JSContext *ctx, const char *file, int expected) {
  FILE *in = fopen(file, "rb");
  if (!in) return 0;
  char source[16384];
  size_t n = fread(source, 1, sizeof(source), in);
  int complete = feof(in) && !ferror(in);
  fclose(in);
  if (!complete || !n || n >= sizeof(source)) return 0;
  source[n] = 0;
  return evaluate(ctx, file, source, expected);
}

static int must_throw(JSContext *ctx, const char *name, const char *code, const char *reason) {
  JSValue result = JS_Eval(ctx, code, strlen(code), name, JS_EVAL_TYPE_GLOBAL);
  int pass = JS_IsException(result) && JS_HasException(ctx);
  JS_FreeValue(ctx, result);
  if (pass) {
    JSValue error = JS_GetException(ctx);
    const char *message = JS_ToCString(ctx, error);
    pass = message && strstr(message, reason);
    printf("%s %s\n", name, message ? message : "missing exception");
    JS_FreeCString(ctx, message);
    JS_FreeValue(ctx, error);
  }
  return pass;
}

/* Keep the main test runtime alive while checking collection and OOM in a second one. */
static int weak_keys(void) {
  JSRuntime *rt = JS_NewRuntime();
  if (!rt) return 0;
  JS_SetMemoryLimit(rt, 4 * 1024 * 1024);
  JSContext *ctx = JS_NewContext(rt);
  if (!ctx) { JS_FreeRuntime(rt); return 0; }
  JSValue global = JS_GetGlobalObject(ctx);
  int ok = JS_SetPropertyStr(ctx, global, "collectForTest", JS_NewCFunction(ctx, collect, "collectForTest", 0)) >= 0;
  JS_FreeValue(ctx, global);
  if (ok) ok = script(ctx, "tests/fixtures/dependency-upgrade/weak-keys.js", 42);
  if (ok) {
    JS_RunGC(rt);
    JSContext *owner = NULL;
    ok = JS_ExecutePendingJob(rt, &owner) == 1 && owner == ctx && !JS_IsJobPending(rt);
  }
  /* Fail one large allocation while the map is live. Leaving no space at all
     could also prevent construction of the exception itself. */
  if (ok) ok = must_throw(ctx, "allocation with live weak keys",
      "survivors.map.getOrInsertComputed({}, () => new ArrayBuffer(4 * 1024 * 1024))",
      "out of memory");
  JS_RunGC(rt);
  if (ok) ok = evaluate(ctx, "weak keys after OOM",
      "(()=>{const {live,map,set,finalized}=survivors;"
      "if(finalized.join()!=='dropped'||!live.every(k=>set.has(k)&&map.get(k)===42))return 0;"
      "const key={}; map.set(key,42); return map.get(key)})()", 42);
  JS_FreeContext(ctx);
  JS_FreeRuntime(rt);
  return ok;
}

int main(void) {
  JSRuntime *rt = JS_NewRuntime();
  if (!rt) return 1;
  JS_SetMaxStackSize(rt, 512 * 1024);
  JS_SetMemoryLimit(rt, 128 * 1024 * 1024);
  JSContext *ctx = JS_NewContext(rt);
  if (!ctx) { JS_FreeRuntime(rt); return 1; }
  JSValue global = JS_GetGlobalObject(ctx);
  int ok = JS_SetPropertyStr(ctx, global, "collectForTest", JS_NewCFunction(ctx, collect, "collectForTest", 0)) >= 0;
  ok &= JS_SetPropertyStr(ctx, global, "resumed", JS_NewCFunction(ctx, record_resume, "resumed", 0)) >= 0;
  JS_FreeValue(ctx, global);
  ok &= weak_keys();
  ok &= script(ctx, "tests/fixtures/dependency-upgrade/collections.js", 100);
  ok &= script(ctx, "tests/fixtures/dependency-upgrade/iteration.js", 42);
  ok &= must_throw(ctx, "stack", "(function recurse(){return recurse()})()", "stack overflow");
  ok &= must_throw(ctx, "scope", "Function('{let x;}'.repeat(65536))", "too many scopes");
  /* Leave room for both frames so direct eval reaches the closure limit. */
  JS_SetMaxStackSize(rt, 4 * 1024 * 1024);
  ok &= must_throw(ctx, "closures",
      "(()=>{const a=Array.from({length:33000},(_,i)=>'a'+i).join(',');"
      "const b=a.replaceAll('a','b');"
      "Function('let '+a+';return ()=>{let '+b+';return eval(\"1\")}')()()})()", "too many closure variables");
  JS_RunGC(rt);
  JS_SetMemoryLimit(rt, 4 * 1024 * 1024);
  ok &= must_throw(ctx, "array growth",
      "let retained=[], pushed=0; for(;pushed<2000000;pushed++)retained.push(pushed)", "out of memory");
  JS_SetMemoryLimit(rt, 128 * 1024 * 1024);
  JS_RunGC(rt);
  ok &= evaluate(ctx, "after OOM",
      "(()=>{if(!pushed || retained.length!==pushed)return 0;"
      "for(let i=0;i<pushed;i++)if(!Object.hasOwn(retained,i)||retained[i]!==i)return 0;"
      "return retained.push(42)===pushed+1 && retained[pushed]})()", 42);
  /* Leave an asynchronous waiter outstanding through termination and teardown. */
  ok &= evaluate(ctx, "pending waiter",
      "Atomics.waitAsync(new Int32Array(new SharedArrayBuffer(4)),0,0).async ? 42 : 0", 42);
  ok &= JS_AtomicsPollWaiters(ctx) > 0;
  int polls = 0;
  JS_SetInterruptHandler(rt, interrupt, &polls);
  const char *code = "try { new Array(1500000).includes(42) }"
                     " catch(e) { resumed() } finally { resumed() } resumed()";
  JSValue result = JS_Eval(ctx, code, strlen(code), "array interrupt", JS_EVAL_TYPE_GLOBAL);
  ok &= polls >= 2 && JS_IsException(result) && JS_GetTerminationReason(rt) == JS_TERMINATION_CORE;
  ok &= !resumed;
  printf("array interrupt polls=%d reason=%d resumed=%d\n", polls, JS_GetTerminationReason(rt), resumed);
  JS_FreeValue(ctx, result);
  if (JS_HasException(ctx)) JS_FreeValue(ctx, JS_GetException(ctx));
  JS_FreeContext(ctx);
  JS_FreeRuntime(rt);
  return ok ? 0 : 1;
}
