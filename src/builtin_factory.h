/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_BUILTIN_FACTORY_H
#define QAPLET_BUILTIN_FACTORY_H
#include "quickjs.h"

/* The descriptor has process lifetime. Only the owning context uses the slot.
 * A slot owns one reference after publication, including a failed evaluation. */
typedef struct {
  enum { BUILTIN_NEW, BUILTIN_LOADING, BUILTIN_READY, BUILTIN_FAILED } state;
  JSValue value;
} builtin_slot;

typedef struct {
  const char *name;
  JSCFunction *function; /* NULL imports a named export from the prerequisite. */
  int arity;
} builtin_argument;

typedef struct {
  const char *id, *filename, *source;
  size_t length;
  const builtin_argument *arguments;
  size_t count;
  const char *const *exports;
  size_t export_count;
} builtin_factory;

static inline void builtin_release(JSContext *c, builtin_slot *slot) {
  if (slot->state == BUILTIN_READY || slot->state == BUILTIN_FAILED)
    JS_FreeValue(c, slot->value);
  *slot = (builtin_slot){BUILTIN_NEW, JS_UNDEFINED};
}

/* Factories run before user code. Arguments are owned until the call returns.
 * Never retry a failed factory within a live instance. */
static inline JSValue builtin_acquire(JSContext *c, builtin_slot *slot,
                                      const builtin_factory *spec, JSValueConst prerequisite) {
  if (slot->state == BUILTIN_READY) return JS_DupValue(c, slot->value);
  if (slot->state == BUILTIN_FAILED) return JS_Throw(c, JS_DupValue(c, slot->value));
  if (slot->state == BUILTIN_LOADING)
    return JS_ThrowInternalError(c, "Builtin cycle: %s -> %s", spec->id, spec->id);
  slot->state = BUILTIN_LOADING;
  JSValue args[12], result = JS_EXCEPTION;
  size_t held = 0;
  JSValue fn = JS_Eval(c, spec->source, spec->length, spec->filename, JS_EVAL_TYPE_GLOBAL);
  if (JS_IsException(fn)) goto done;
  if (spec->count > sizeof args / sizeof *args) {
    JS_ThrowInternalError(c, "Too many arguments for %s", spec->id);
    goto done;
  }
  while (held < spec->count) {
    const builtin_argument *arg = &spec->arguments[held];
    JSValue service = arg->function
        ? JS_NewCFunction(c, arg->function, arg->name, arg->arity)
        : JS_GetPropertyStr(c, prerequisite, arg->name);
    if (JS_IsException(service)) goto done;
    args[held++] = service;
    if (arg->arity < 0 ? !JS_IsObject(service) : !JS_IsFunction(c, service)) {
      JS_ThrowInternalError(c, "Missing %s for %s", arg->name, spec->id);
      goto done;
    }
  }
  result = JS_Call(c, fn, JS_UNDEFINED, (int)held, args);
  if (!JS_IsException(result) && !JS_IsObject(result)) {
    JS_FreeValue(c, result);
    result = JS_ThrowInternalError(c, "Invalid exports from %s", spec->id);
  }
  for (size_t i = 0; i < spec->export_count && !JS_IsException(result); ++i) {
    JSValue field = JS_GetPropertyStr(c, result, spec->exports[i]);
    int failed = JS_IsException(field) || JS_IsUndefined(field);
    if (failed) {
      JS_FreeValue(c, result);
      result = JS_IsException(field) ? JS_EXCEPTION :
          JS_ThrowInternalError(c, "Missing export %s from %s", spec->exports[i], spec->id);
    }
    JS_FreeValue(c, field);
  }
done:
  while (held) JS_FreeValue(c, args[--held]);
  JS_FreeValue(c, fn);
  if (JS_IsException(result)) {
    slot->value = JS_GetException(c);
    slot->state = BUILTIN_FAILED;
    return JS_Throw(c, JS_DupValue(c, slot->value));
  }
  slot->value = JS_DupValue(c, result);
  slot->state = BUILTIN_READY;
  return result;
}
#endif
