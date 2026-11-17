/* SPDX-License-Identifier: MIT */
/* Controlled engine probe only: no private Qaplet headers or state access. */
typedef struct JSRuntime JSRuntime;
typedef struct JSContext JSContext;
extern void JS_RunGC(JSRuntime *runtime);
extern int __real_JS_ExecutePendingJob(JSRuntime *runtime,JSContext **context);
int __wrap_JS_ExecutePendingJob(JSRuntime *runtime,JSContext **context){
  JS_RunGC(runtime);
  return __real_JS_ExecutePendingJob(runtime,context);
}
