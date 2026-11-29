/* SPDX-License-Identifier: MIT */
#include "node_readline.h"
#include "node_events.h"
#include "node_resources.h"
#include "node_readline_source.h"

static JSValue limit_error(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self; (void)argc; (void)argv;
  return qaplet_node_limit_error(context);
}

static JSValue unsupported(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self; (void)argc; (void)argv;
  JSValue error = JS_NewError(context);
  if (JS_IsException(error)) return error;
  if (JS_DefinePropertyValueStr(context, error, "message", JS_NewString(context, "Readline terminal mode is unsupported"), JS_PROP_C_W) < 0 ||
      JS_DefinePropertyValueStr(context, error, "code", JS_NewString(context, "ERR_QAPLET_UNSUPPORTED"), JS_PROP_C_W_E) < 0) {
    JS_FreeValue(context, error);
    return JS_EXCEPTION;
  }
  return JS_Throw(context, error);
}

qaplet_code qaplet_node_readline_init(qaplet_runtime *runtime) {
  JSContext *context = runtime->context;
  JSValue factory = JS_Eval(context, node_readline_source, sizeof(node_readline_source) - 1,
                            "<qaplet:node-readline>", JS_EVAL_TYPE_GLOBAL);
  if (JS_IsException(factory)) return QAPLET_MEMORY_LIMIT;
  JSValue args[] = {
    qaplet_node_events_value(runtime), JS_DupValue(context, runtime->node_buffer_stream),
    JS_NewCFunction(context, limit_error, "", 0), JS_NewCFunction(context, unsupported, "", 0),
    JS_NewInt64(context, runtime->node_resource_limits.readline_line_bytes)
  };
  int failed = 0;
  for (size_t i = 0; i < sizeof(args) / sizeof(*args); i++) failed |= JS_IsException(args[i]);
  runtime->node_readline_value = failed ? JS_EXCEPTION :
    JS_Call(context, factory, JS_UNDEFINED, sizeof(args) / sizeof(*args), args);
  for (size_t i = 0; i < sizeof(args) / sizeof(*args); i++) JS_FreeValue(context, args[i]);
  JS_FreeValue(context, factory);
  return JS_IsException(runtime->node_readline_value) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}

void qaplet_node_readline_release(qaplet_runtime *runtime) {
  JS_FreeValue(runtime->context, runtime->node_readline_value);
  runtime->node_readline_value = JS_UNDEFINED;
}

JSValue qaplet_node_readline_value(qaplet_runtime *runtime, const char *name) {
  (void)name;
  return JS_GetPropertyStr(runtime->context, runtime->node_readline_value, "readline");
}

static const char *const exports[] = {"Interface", "createInterface", NULL};

static int initialize(JSContext *context, JSModuleDef *module) {
  JSValue value = qaplet_node_readline_value(JS_GetContextOpaque(context), "node:readline");
  if (JS_IsException(value)) return -1;
  for (size_t i = 0; exports[i]; ++i) {
    if (qaplet_node_builtin_set_export(context, module, value, exports[i]) < 0) {
      JS_FreeValue(context, value);
      return -1;
    }
  }
  return qaplet_node_builtin_set_default(context, module, value);
}

JSModuleDef *qaplet_node_readline_load(qaplet_runtime *runtime, const char *name) {
  JSModuleDef *module = JS_NewCModule(runtime->context, name, initialize);
  if (!module || JS_AddModuleExport(runtime->context, module, "default") < 0) return NULL;
  for (size_t i = 0; exports[i]; ++i)
    if (JS_AddModuleExport(runtime->context, module, exports[i]) < 0) return NULL;
  return module;
}
