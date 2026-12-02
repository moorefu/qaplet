/* SPDX-License-Identifier: MIT */
/* Controlled collector for the package-external EventEmitter test Host. */
typedef struct JSRuntime JSRuntime;
extern JSRuntime *__real_JS_NewRuntime2(const void *functions, void *opaque);
extern void __real_JS_FreeRuntime(JSRuntime *runtime);
extern void JS_RunGC(JSRuntime *runtime);

static JSRuntime *observed;

JSRuntime *__wrap_JS_NewRuntime2(const void *functions, void *opaque) {
  observed = __real_JS_NewRuntime2(functions, opaque);
  return observed;
}

void __wrap_JS_FreeRuntime(JSRuntime *runtime) {
  if (observed == runtime) observed = 0;
  __real_JS_FreeRuntime(runtime);
}

int qaplet_test_events_collect(void) {
  if (!observed) return 0;
  JS_RunGC(observed);
  return 1;
}
