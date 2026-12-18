/* SPDX-License-Identifier: MIT */
#include "qjb_build.h"
#include "quickjs.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Discover declared direct dependencies only. Do not instantiate an
 * application, evaluate JS, run npm hooks or resolve from host parents. */
static const qjb_input *lookup(const qjb_source *source, const char *name) {
  size_t lo = 3, hi = source->count;
  while (lo < hi) {
    size_t mid = lo + (hi - lo) / 2;
    int order = strcmp(name, source->files[mid].member.name);
    if (!order) return &source->files[mid];
    if (order < 0) hi = mid;
    else lo = mid + 1;
  }
  return NULL;
}

static int simple_text(const char *value, size_t length) {
  if (!value || !length || length > 150) return 0;
  for (size_t i = 0; i < length; ++i)
    if (value[i] < 32 || value[i] > 126) return 0;
  return 1;
}

static const char *check_declarations(JSContext *c, const qjb_source *s,
                                      const qjb_input *file, qjb_options *opts) {
  const char *error = "ERR_QJB_MANIFEST: invalid package.json dependencies";
  size_t size = file->member.length;
  /* Already bounded by the package reader. Only app.json has a 64 KiB cap. */
  char *json = malloc(size + 1);
  if (!json) return "ERR_QJB_LIMIT: package.json allocation";
  memcpy(json, file->bytes, size);
  json[size] = 0;
  JSValue pkg = JS_ParseJSON(c, json, size, "package.json");
  free(json);
  if (!JS_IsObject(pkg) || JS_IsArray(c, pkg)) { JS_FreeValue(c, pkg); return error; }
  JSValue deps = JS_GetPropertyStr(c, pkg, "dependencies");
  JS_FreeValue(c, pkg);
  JSPropertyEnum *keys = NULL;
  uint32_t count = 0;
  if (JS_IsUndefined(deps)) error = NULL;
  else if (JS_IsObject(deps) && !JS_IsArray(c, deps) &&
           !JS_GetOwnPropertyNames(c, &keys, &count, deps, JS_GPN_STRING_MASK | JS_GPN_ENUM_ONLY) &&
           count <= MAX_ITEMS) {
    error = NULL;
    for (uint32_t i = 0; i < count && !error; ++i) {
      JSValue key = JS_AtomToString(c, keys[i].atom);
      JSValue range = JS_GetProperty(c, deps, keys[i].atom);
      size_t a = 0, b = 0;
      const char *name = JS_ToCStringLen(c, &a, key);
      const char *version = JS_IsString(range) ? JS_ToCStringLen(c, &b, range) : NULL;
      if (!simple_text(name, a) || !simple_text(version, b))
        error = "ERR_QJB_MANIFEST: unsupported dependency name or range";
      else {
        char path[QJB_MAX_PATH + 1];
        snprintf(path, sizeof(path), "app/node_modules/%s/package.json", name);
        if (!qjb_index_app_path(path, strlen(path)) || !lookup(s, path)) {
          snprintf(opts->error, sizeof(opts->error),
                   "ERR_QJB_DEPENDENCY: %.100s@%.100s missing offline package.json", name, version);
          error = opts->error;
        }
      }
      JS_FreeCString(c, name);
      JS_FreeCString(c, version);
      JS_FreeValue(c, key);
      JS_FreeValue(c, range);
    }
  }
  if (keys) JS_FreePropertyEnum(c, keys, count);
  JS_FreeValue(c, deps);
  return error;
}

const char *qjb_dependencies(const qjb_source *source, qjb_options *opts) {
  const qjb_input *file = lookup(source, "app/package.json");
  if (!file) return NULL;
  JSRuntime *rt = JS_NewRuntime();
  if (!rt) return "ERR_QJB_LIMIT: dependency reader";
  /* Allow input-sized strings and parser scratch without unbounded expansion. */
  JS_SetMemoryLimit(rt, 4 * QJB_LIMIT);
  JS_SetMaxStackSize(rt, 256 << 10);
  JSContext *ctx = JS_NewContext(rt);
  const char *error = ctx ? check_declarations(ctx, source, file, opts) :
                            "ERR_QJB_LIMIT: dependency context";
  if (ctx) JS_FreeContext(ctx);
  JS_FreeRuntime(rt);
  return error;
}
