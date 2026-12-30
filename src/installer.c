/* SPDX-License-Identifier: MIT */
#include "installer.h"
#include "node_files.h"
#include "node_crypto.h"
#include <string.h>
#include "installer_source.h"

#define COUNT (sizeof installer_factories / sizeof *installer_factories)
_Static_assert(COUNT == 3, "Match Runtime installer slots");

int installer_index(const char *id) {
  for (int i = 0; i < COUNT; ++i)
    if (!strcmp(id, installer_factories[i]->id)) return i;
  return -1;
}

qaplet_code installer_register(qaplet_runtime *r) {
  for (int i = 0; i < COUNT; ++i) {
    qaplet_code code = qaplet_modules_register_host(r, installer_factories[i]->id);
    if (code) return code;
  }
  return QAPLET_OK;
}

void installer_release(qaplet_runtime *r) {
  install_fs_shutdown(r);
  for (int i = COUNT; i; --i) builtin_release(r->context, &r->installer[i-1]);
}

qaplet_code installer_init(qaplet_runtime *r) {
  JSContext *c = r->context;
  if (install_fs_init(r) || install_codec_init(r))
    return QAPLET_MEMORY_LIMIT;
  JSValue imports = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(imports)) return QAPLET_MEMORY_LIMIT;
  JSValue fs = qaplet_node_files_value(r, "node:fs");
  if (JS_IsException(fs) || JS_SetPropertyStr(c, imports, "fs", fs) < 0) goto fail;
  JSValue buffer = JS_GetPropertyStr(c, r->node_buffer_exports, "Buffer");
  if (JS_IsException(buffer) || JS_SetPropertyStr(c, imports, "Buffer", buffer) < 0) goto fail;
  if (JS_SetPropertyStr(c, imports, "process", JS_DupValue(c, r->node_process_value)) < 0)
    goto fail;
  /* Only the two eager factories see the resource registration table.
   * No descriptor or callback is exposed through the module namespace. */
  JSValue resources = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(resources)) goto fail;
  JSValue crypto = qaplet_node_crypto_value(r);
  if (JS_IsException(crypto) || JS_SetPropertyStr(c, resources, "crypto", crypto) < 0) {
    JS_FreeValue(c, resources);
    goto fail;
  }
  if (JS_SetPropertyStr(c, imports, "resources", resources) < 0) goto fail;
  for (int i = 0; i < COUNT; ++i) {
    JSValue v = builtin_acquire(c, &r->installer[i], installer_factories[i], imports);
    if (JS_IsException(v)) goto fail;
    JS_FreeValue(c, v);
  }
  JS_FreeValue(c, imports);
  return QAPLET_OK;
fail:
  JS_FreeValue(c, imports);
  return QAPLET_MEMORY_LIMIT;
}

static int initialize(JSContext *c, JSModuleDef *module) {
  qaplet_runtime *r = JS_GetContextOpaque(c);
  JSAtom atom = JS_GetModuleName(c, module);
  const char *name = JS_AtomToCString(c, atom);
  JS_FreeAtom(c, atom);
  if (!name) return -1;
  int i = installer_index(name);
  JS_FreeCString(c, name);
  if (i < 0 || r->installer[i].state != BUILTIN_READY) return -1;
  const builtin_factory *spec = installer_factories[i];
  JSValue obj = r->installer[i].value;
  for (size_t n = 0; n < spec->export_count; ++n)
    if (qaplet_node_builtin_set_export(c, module, obj, spec->exports[n]) < 0) return -1;
  return qaplet_node_builtin_set_default(c, module, JS_DupValue(c, obj));
}

JSModuleDef *installer_load(qaplet_runtime *r, const char *name) {
  int i = installer_index(name);
  if (i < 0) return NULL;
  const builtin_factory *spec = installer_factories[i];
  JSModuleDef *m = JS_NewCModule(r->context, name, initialize);
  if (!m) return NULL;
  for (size_t n = 0; n < spec->export_count; ++n)
    if (JS_AddModuleExport(r->context, m, spec->exports[n]) < 0) return NULL;
  return JS_AddModuleExport(r->context, m, "default") < 0 ? NULL : m;
}
