/* SPDX-License-Identifier: MIT */
#include "node_util.h"
#include "node_resources.h"
#include "node_util_source.h"

static JSValue text_limit(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  (void)argc;
  (void)argv;
  return qaplet_node_limit_error(context);
}

static JSValue is_promise(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  return JS_NewBool(context, argc && (int)JS_PromiseState(context, argv[0]) >= 0);
}

static JSValue class_id(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  return JS_NewUint32(context, JS_GetClassID(argc ? argv[0] : JS_UNDEFINED));
}

qaplet_code qaplet_node_util_init(qaplet_runtime *r) {
  JSContext *context = r->context;
  JSValue factory = JS_Eval(context, node_util_source, sizeof(node_util_source) - 1,
                           "<qaplet:node-util>", JS_EVAL_TYPE_GLOBAL);
  if (JS_IsException(factory)) return QAPLET_MEMORY_LIMIT;
  JSValue args[] = {
    JS_DupValue(context, r->node_process_value),
    JS_DupValue(context, r->node_buffer_stream),
    JS_DupValue(context, r->node_stream_service),
    JS_NewInt64(context, r->node_resource_limits.text_bytes),
    JS_NewCFunction(context, text_limit, "", 0),
    JS_NewCFunction(context, is_promise, "", 1),
    JS_NewCFunction(context, class_id, "", 1),
  };
  int failed = 0;
  for (unsigned i = 0; i < sizeof(args)/sizeof(*args); ++i) failed |= JS_IsException(args[i]);
  JSValue exports = failed ? JS_EXCEPTION :
    JS_Call(context, factory, JS_UNDEFINED, sizeof(args)/sizeof(*args), args);
  for (unsigned i = 0; i < sizeof(args)/sizeof(*args); ++i) JS_FreeValue(context, args[i]);
  JS_FreeValue(context, factory);
  if (JS_IsException(exports)) return QAPLET_MEMORY_LIMIT;

  r->node_util_value = JS_GetPropertyStr(context, exports, "util");
  JSValue console = JS_GetPropertyStr(context, exports, "console");
  JS_FreeValue(context, exports);
  if (JS_IsException(console)) return QAPLET_MEMORY_LIMIT;
  if (JS_IsException(r->node_util_value)) {
    JS_FreeValue(context, console);
    return QAPLET_MEMORY_LIMIT;
  }
  JSValue global = JS_GetGlobalObject(context);
  failed = JS_DefinePropertyValueStr(context, global, "console", console,
                                    JS_PROP_CONFIGURABLE | JS_PROP_WRITABLE) < 0;
  JS_FreeValue(context, global);
  return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}

void qaplet_node_util_release(qaplet_runtime *r) {
  JS_FreeValue(r->context, r->node_util_value);
  r->node_util_value = JS_UNDEFINED;
}

JSValue qaplet_node_util_value(qaplet_runtime *r) {
  return JS_DupValue(r->context, r->node_util_value);
}

static const char *const names[] = {
  "styleText", "stripVTControlCharacters", "format", "inspect", "inherits",
  "promisify", "callbackify",
#ifdef QAPLET_M4_TLS
  "deprecate",
#endif
  NULL
};

static int initialize(JSContext *context, JSModuleDef *module) {
  JSValue value = qaplet_node_util_value(JS_GetContextOpaque(context));
  for (size_t i = 0; names[i]; ++i) {
    if (qaplet_node_builtin_set_export(context, module, value, names[i]) < 0) {
      JS_FreeValue(context, value);
      return -1;
    }
  }
  return qaplet_node_builtin_set_default(context, module, value);
}

JSModuleDef *qaplet_node_util_load(qaplet_runtime *r) {
  JSContext *context = r->context;
  JSModuleDef *module = JS_NewCModule(context, "node:util", initialize);
  if (!module || JS_AddModuleExport(context, module, "default") < 0) return NULL;
  for (size_t i = 0; names[i]; ++i)
    if (JS_AddModuleExport(context, module, names[i]) < 0) return NULL;
  return module;
}
