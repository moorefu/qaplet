/* SPDX-License-Identifier: MIT */
#include "network.h"
#include "net_socket.h"
#include "dns_work.h"
#include <string.h>
#include "installer.h"
#include "node_files.h"

typedef struct {
  const char *id;
  int slot;
  const char *field;
  const char *const *exports;
  int count;
} network_module;
#include "network_source.h"

static const network_module *lookup(const char *id) {
  for (size_t i = 0; i < sizeof modules / sizeof *modules; i++)
    if (!strcmp(id, modules[i].id)) return &modules[i];
  return NULL;
}

int network_builtin(const char *id) { return lookup(id) != NULL; }

JSValue network_value(qaplet_runtime *r, const char *id) {
  const network_module *m = lookup(id);
  if (!m || r->network_slots[m->slot].state != BUILTIN_READY)
    return JS_ThrowInternalError(r->context, "Network module unavailable");
  return JS_GetPropertyStr(r->context, r->network_slots[m->slot].value, m->field);
}

static int initialize(JSContext *c, JSModuleDef *mod) {
  JSAtom atom = JS_GetModuleName(c, mod);
  const char *name = JS_AtomToCString(c, atom);
  JS_FreeAtom(c, atom);
  if (!name) return -1;
  const network_module *m = lookup(name);
  JS_FreeCString(c, name);
  if (!m) return -1;
  JSValue obj = network_value(JS_GetContextOpaque(c), m->id);
  if (JS_IsException(obj)) return -1;
  for (int i = 0; i < m->count; i++) {
    if (qaplet_node_builtin_set_export(c, mod, obj, m->exports[i]) < 0) {
      JS_FreeValue(c, obj);
      return -1;
    }
  }
  return qaplet_node_builtin_set_default(c, mod, obj);
}

JSModuleDef *network_load(qaplet_runtime *r, const char *id) {
  const network_module *m = lookup(id);
  if (!m) return NULL;
  JSModuleDef *mod = JS_NewCModule(r->context, id, initialize);
  if (!mod) return NULL;
  for (int i = 0; i < m->count; i++)
    if (JS_AddModuleExport(r->context, mod, m->exports[i]) < 0) return NULL;
  return JS_AddModuleExport(r->context, mod, "default") < 0 ? NULL : mod;
}

void network_release(qaplet_runtime *r) {
  for (int i = 3; i; --i) builtin_release(r->context, &r->network_slots[i-1]);
}

static int put(JSContext *c, JSValueConst imports, const char *name, JSValue v) {
  return JS_IsException(v) || JS_SetPropertyStr(c, imports, name, v) < 0;
}

static int install_bindings(JSContext *c, JSValueConst imports, int (*init)(JSContext *, JSValueConst)) {
  JSValue obj = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(obj)) return -1;
  if (init(c, obj) < 0) {
    JS_FreeValue(c, obj);
    return -1;
  }
  return put(c, imports, "bindings", obj);
}

qaplet_code network_init(qaplet_runtime *r) {
  JSContext *c = r->context;
  JSValue imports = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(imports)) return QAPLET_MEMORY_LIMIT;
  if (install_bindings(c, imports, qaplet_network_bind_dns)) goto fail;
  JSValue v = builtin_acquire(c, r->network_slots, &dns_spec, imports);
  if (JS_IsException(v)) goto fail;
  JS_FreeValue(c, v);
  if (install_bindings(c, imports, qaplet_network_bind_socket) ||
      put(c, imports, "dns", network_value(r, "node:dns")) ||
      put(c, imports, "Buffer", JS_GetPropertyStr(c, r->node_buffer_exports, "Buffer")) ||
      put(c, imports, "EventEmitter", JS_GetPropertyStr(c, r->node_events_value, "EventEmitter"))) goto fail;
  v = builtin_acquire(c, r->network_slots + 1, &socket_spec, imports);
  if (JS_IsException(v)) goto fail;
  int transfer = put(c, imports, "renewIdle", JS_GetPropertyStr(c, v, "renewIdle"));
  JS_FreeValue(c, v);
  if (transfer) goto fail;
#ifdef QAPLET_INSTALLER
  JSValue codec = JS_DupValue(c, r->installer[installer_index("qaplet:compression")].value);
#else
  if (install_codec_init(r) ||
      put(c, imports, "fs", qaplet_node_files_value(r, "node:fs"))) goto fail;
  builtin_slot private_codec = {0};
  JSValue codec = builtin_acquire(c, &private_codec, &install_codec_factory, imports);
  builtin_release(c, &private_codec);
#endif
  if (put(c, imports, "compression", codec) ||
      put(c, imports, "URL", JS_GetPropertyStr(c, r->node_url_value, "URL")) ||
      put(c, imports, "net", network_value(r, "node:net")) ||
      put(c, imports, "tls", network_value(r, "node:tls"))) goto fail;
  v = builtin_acquire(c, r->network_slots + 2, &http_spec, imports);
  if (JS_IsException(v)) goto fail;
  JS_FreeValue(c, imports);
  JSValue global = JS_GetGlobalObject(c);
  int failed = JS_IsException(global);
  for (size_t i = 2; !failed && i < http_spec.export_count; ++i) {
    const char *name = http_spec.exports[i];
    JSValue fn = JS_GetPropertyStr(c, v, name);
    failed = JS_IsException(fn) ||
        JS_DefinePropertyValueStr(c, global, name, fn, JS_PROP_CONFIGURABLE | JS_PROP_WRITABLE) < 0;
  }
  JS_FreeValue(c, global);
  JS_FreeValue(c, v);
  return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
fail:
  JS_FreeValue(c, imports);
  return QAPLET_MEMORY_LIMIT;
}
