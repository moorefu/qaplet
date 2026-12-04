/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "node_stream.h"
#include "node_checkpoints.h"
#include "node_events.h"
#include "node_resources.h"
#include "node_stream_source.h"
#include "js_io.h"
#include "libc/dce.h"
#include <string.h>

enum stream_operation {
  STREAM_CREATE, STREAM_CHECK, STREAM_ACCEPT, STREAM_RELEASE, STREAM_RETIRE, STREAM_REPLACE, STREAM_CHECK_CHAIN
};
typedef struct {
  uint64_t bytes, items;
} stream_queue;

typedef struct {
  qaplet_runtime *runtime;
  stream_queue sides[2];
  int live;
} stream_record;

static pthread_once_t once = PTHREAD_ONCE_INIT;
static JSClassID record_class;

static void allocate_class(void) { JS_NewClassID(&record_class); }

static void retire_locked(stream_record *stream) {
  if (!stream->live) return;
  qaplet_node_resource_snapshot *resources = &stream->runtime->node_resources;
  --resources->stream_objects_current;
  for (unsigned i = 0; i < 2; ++i) {
    resources->stream_queued_current_bytes -= stream->sides[i].bytes;
    resources->stream_queued_current_items -= stream->sides[i].items;
  }
  stream->live = 0;
}

static void finalizer(JSRuntime *engine, JSValue value) {
  stream_record *stream = JS_GetOpaque(value, record_class);
  if (!stream) return;
  pthread_mutex_lock(&stream->runtime->mutex);
  retire_locked(stream);
  pthread_mutex_unlock(&stream->runtime->mutex);
  js_free_rt(engine, stream);
}

static int object_room(qaplet_runtime *r) {
  return r->node_resources.stream_objects_current < r->node_resource_limits.stream_objects;
}

static JSValue make_stream(JSContext *context, qaplet_runtime *r) {
  pthread_mutex_lock(&r->mutex);
  int room = object_room(r);
  pthread_mutex_unlock(&r->mutex);
  if (!room) return qaplet_node_limit_error(context);

  JSValue value = JS_NewObjectClass(context, record_class);
  if (JS_IsException(value)) return value;
  stream_record *stream = js_mallocz(context, sizeof(*stream));
  if (!stream) { JS_FreeValue(context, value); return JS_EXCEPTION; }
  stream->runtime = r;
  JS_SetOpaque(value, stream);

  pthread_mutex_lock(&r->mutex);
  qaplet_node_resource_snapshot *resources = &r->node_resources;
  stream->live = 1;
  if (++resources->stream_objects_current > resources->stream_objects_peak)
    resources->stream_objects_peak = resources->stream_objects_current;
  pthread_mutex_unlock(&r->mutex);
  return value;
}

static int queue_room(qaplet_runtime *r, const stream_queue *side, uint64_t bytes, uint64_t items,
                      int object_mode, uint64_t drop_bytes, uint64_t drop_items) {
  const qaplet_node_resource_limits *limits = &r->node_resource_limits;
  const qaplet_node_resource_snapshot *resources = &r->node_resources;
  if (items > limits->stream_queued_items - (resources->stream_queued_current_items - drop_items) ||
      bytes > limits->stream_queued_bytes - (resources->stream_queued_current_bytes - drop_bytes))
    return 0;
  return object_mode ? items <= limits->stream_side_items - (side->items - drop_items) :
    bytes <= limits->stream_side_bytes - (side->bytes - drop_bytes);
}

static void replace_locked(qaplet_runtime *r, stream_queue *side, uint64_t bytes, uint64_t items,
                           uint64_t drop_bytes, uint64_t drop_items) {
  qaplet_node_resource_snapshot *resources = &r->node_resources;
  side->items = side->items - drop_items + items;
  side->bytes = side->bytes - drop_bytes + bytes;
  resources->stream_queued_current_items = resources->stream_queued_current_items - drop_items + items;
  if (resources->stream_queued_current_items > resources->stream_queued_peak_items)
    resources->stream_queued_peak_items = resources->stream_queued_current_items;
  resources->stream_queued_current_bytes = resources->stream_queued_current_bytes - drop_bytes + bytes;
  if (resources->stream_queued_current_bytes > resources->stream_queued_peak_bytes)
    resources->stream_queued_peak_bytes = resources->stream_queued_current_bytes;
}

static JSValue stream_operation(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  qaplet_runtime *r = JS_GetContextOpaque(context);
  int32_t operation;
  if (!argc || JS_ToInt32(context, &operation, argv[0])) return JS_EXCEPTION;
  if (operation == STREAM_CREATE) return make_stream(context, r);
  if (operation == STREAM_CHECK_CHAIN) {
    int64_t length;
    if (argc < 2 || JS_ToInt64(context, &length, argv[1])) return JS_EXCEPTION;
    return (uint64_t)length > r->node_resource_limits.stream_objects ? qaplet_node_limit_error(context) : JS_UNDEFINED;
  }
  stream_record *stream = argc > 1 ? JS_GetOpaque(argv[1], record_class) : NULL;
  if (!stream) return JS_ThrowInternalError(context, "Invalid stream ownership");
  int32_t direction = 0;
  if (argc > 2 && JS_ToInt32(context, &direction, argv[2])) return JS_EXCEPTION;
  if (direction < 0 || direction > 1) return JS_ThrowInternalError(context, "Invalid stream direction");
  stream_queue *side = &stream->sides[direction];
  int64_t bytes = 0;
  if (argc > 3 && JS_ToInt64(context, &bytes, argv[3])) return JS_EXCEPTION;
  int object_mode = argc > 4 && JS_ToBool(context, argv[4]);
  int64_t items = 1, drop_bytes = 0, drop_items = 0;
  if (argc >= 8 && (JS_ToInt64(context, &items, argv[5]) ||
      JS_ToInt64(context, &drop_bytes, argv[6]) || JS_ToInt64(context, &drop_items, argv[7])))
    return JS_EXCEPTION;
  int limit = 0, invalid = 0;
  pthread_mutex_lock(&r->mutex);
  if (operation == STREAM_RETIRE) {
    invalid = stream->sides[0].items || stream->sides[1].items;
    if (!invalid) retire_locked(stream);
  } else if (!stream->live || bytes < 0) invalid = 1;
  else if (operation == STREAM_RELEASE) {
    if (!side->items || (uint64_t)bytes > side->bytes) invalid = 1;
    else replace_locked(r, side, 0, 0, bytes, 1);
  } else if (operation == STREAM_CHECK || operation == STREAM_ACCEPT || operation == STREAM_REPLACE) {
    invalid = items < 0 || drop_bytes < 0 || drop_items < 0 ||
      (uint64_t)drop_bytes > side->bytes || (uint64_t)drop_items > side->items;
    if (!invalid) {
      limit = !queue_room(r, side, bytes, items, object_mode, drop_bytes, drop_items);
      if (!limit && operation != STREAM_CHECK) replace_locked(r, side, bytes, items, drop_bytes, drop_items);
    }
  } else invalid = 1;
  pthread_mutex_unlock(&r->mutex);
  if (invalid) return JS_ThrowInternalError(context, "Invalid stream accounting");
  return limit ? qaplet_node_limit_error(context) : JS_UNDEFINED;
}

static JSValue install_service(JSContext *context, JSValueConst self, int argc, JSValueConst *argv) {
  (void)self;
  (void)argc;
  qaplet_runtime *r = JS_GetContextOpaque(context);
  r->node_stream_service = JS_DupValue(context, argv[0]);
  return JS_UNDEFINED;
}

qaplet_code qaplet_node_stream_init(qaplet_runtime *r) {
  JSContext *context = r->context;
  pthread_once(&once, allocate_class);
  const JSClassDef definition = {"NodeStreamRecord", .finalizer = finalizer};
  if (JS_NewClass(r->engine, record_class, &definition) < 0) return QAPLET_MEMORY_LIMIT;
  JSValue factory = JS_Eval(context, node_stream_source, sizeof(node_stream_source)-1,
                            "<qaplet:node-stream>", JS_EVAL_TYPE_GLOBAL);
  if (JS_IsException(factory)) return QAPLET_MEMORY_LIMIT;
  uint64_t input_max=r->m2_limits.io_block_bytes;
  if(input_max>r->m2_limits.operation_data_bytes)input_max=r->m2_limits.operation_data_bytes;
  if(input_max>r->node_resource_limits.stream_side_bytes)input_max=r->node_resource_limits.stream_side_bytes;
  if(input_max>r->node_resource_limits.stream_queued_bytes)input_max=r->node_resource_limits.stream_queued_bytes;
  if(input_max>r->node_resource_limits.buffer_bytes)input_max=r->node_resource_limits.buffer_bytes;
  JSValue args[] = {
    qaplet_node_events_value(r), JS_DupValue(context, r->node_buffer_stream),
    JS_DupValue(context, r->node_abort_service), qaplet_node_internal_defer(context),
    JS_NewCFunction(context, stream_operation, "", 5), JS_NewInt32(context, IsWindows() ? 16384 : 65536),
    JS_NewCFunction(context, install_service, "", 1),
    JS_NewCFunction(context, qaplet_node_stdio_install, "", 1), JS_NewUint32(context, input_max)
  };
  int failed = 0;
  for (unsigned i = 0; i < sizeof(args)/sizeof(*args); ++i) failed |= JS_IsException(args[i]);
  r->node_stream_value = failed ? JS_EXCEPTION : JS_Call(context, factory, JS_UNDEFINED, sizeof(args)/sizeof(*args), args);
  for (unsigned i = 0; i < sizeof(args)/sizeof(*args); ++i) JS_FreeValue(context, args[i]);
  JS_FreeValue(context, factory);
  return JS_IsException(r->node_stream_value) ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}

void qaplet_node_stream_release(qaplet_runtime *r) {
  JS_FreeValue(r->context, r->node_stream_value);
  JS_FreeValue(r->context, r->node_stream_stdio);
  JS_FreeValue(r->context, r->node_stream_service);
  r->node_stream_value = r->node_stream_service = r->node_stream_stdio = JS_UNDEFINED;
}

JSValue qaplet_node_stream_value(qaplet_runtime *r, const char *name) {
  const char *property = "stream";
  if (!strcmp(name, "node:stream/promises")) property = "promises";
  if (!strcmp(name, "node:tty")) property = "tty";
  return JS_GetPropertyStr(r->context, r->node_stream_value, property);
}

static const char *const names[] = {"Writable", "Duplex", "Transform", "PassThrough", "Readable",
  "Stream", "pipeline", "finished", "promises", NULL};
static const char *const promise_names[] = {"pipeline", "finished", NULL};
static const char *const tty_names[] = {"isatty", "ReadStream", "WriteStream", NULL};

static int initialize_exports(JSContext *context, JSModuleDef *module,
                              const char *name, const char *const *exports) {
  JSValue value = qaplet_node_stream_value(JS_GetContextOpaque(context), name);
  if (JS_IsException(value)) return -1;
  for (size_t i = 0; exports[i]; ++i) {
    if (qaplet_node_builtin_set_export(context, module, value, exports[i]) < 0) {
      JS_FreeValue(context, value);
      return -1;
    }
  }
  return qaplet_node_builtin_set_default(context, module, value);
}

static int initialize(JSContext *context, JSModuleDef *module) {
  return initialize_exports(context, module, "node:stream", names);
}

static int initialize_promises(JSContext *context, JSModuleDef *module) {
  return initialize_exports(context, module, "node:stream/promises", promise_names);
}

static int initialize_tty(JSContext *context, JSModuleDef *module) {
  return initialize_exports(context, module, "node:tty", tty_names);
}

JSModuleDef *qaplet_node_stream_load(qaplet_runtime *r, const char *name) {
  int promises = !strcmp(name, "node:stream/promises");
  int terminal = !strcmp(name, "node:tty");
  const char *const *exports = terminal ? tty_names : promises ? promise_names : names;
  JSModuleDef *module = JS_NewCModule(r->context, name,
                                     terminal ? initialize_tty : promises ? initialize_promises : initialize);
  if (!module || JS_AddModuleExport(r->context, module, "default") < 0) return NULL;
  for (size_t i = 0; exports[i]; ++i)
    if (JS_AddModuleExport(r->context, module, exports[i]) < 0) return NULL;
  return module;
}
