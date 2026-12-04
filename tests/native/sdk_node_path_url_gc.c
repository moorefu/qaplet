/* SPDX-License-Identifier: MIT */
/* Controlled engine GC probe, never an ordinary SDK/OS result. */
typedef struct JSRuntime JSRuntime;
extern JSRuntime *__real_JS_NewRuntime2(const void *,void *);
extern void __real_JS_FreeRuntime(JSRuntime *);
extern void JS_RunGC(JSRuntime *);
static JSRuntime *observed;
JSRuntime *__wrap_JS_NewRuntime2(const void *functions,void *opaque){observed=__real_JS_NewRuntime2(functions,opaque);return observed;}
void __wrap_JS_FreeRuntime(JSRuntime *engine){if(observed==engine)observed=0;__real_JS_FreeRuntime(engine);}
void qaplet_test_url_collect(void){if(observed)JS_RunGC(observed);}
