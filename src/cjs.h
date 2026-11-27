/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CJS_H
#define QAPLET_CJS_H
#include "runtime_internal.h"
/* Shared Node entry reader selects the canonical target format. Package and
 * require search delegate to the private resolver; interop has its own owner. */
int qaplet_cjs_path(const char *,size_t);
JSValue qaplet_cjs_entry(qaplet_runtime *,const char *,size_t);
/* Unsuffixed ESM JSON reads loaded cache entries or publishes a plain bridge
 * record. The returned cached value is owned, including when it is undefined. */
int qaplet_cjs_json_cached(qaplet_runtime *,const char *,JSValue *);
int qaplet_cjs_json_publish(qaplet_runtime *,const char *,JSValueConst);
JSValue qaplet_cjs_create_require(JSContext *,JSValueConst,int,JSValueConst *);
void qaplet_cjs_release(qaplet_runtime *);
void qaplet_cjs_dispose(qaplet_runtime *);
#endif
