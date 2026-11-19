/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CJS_H
#define QAPLET_CJS_H
#include "runtime_internal.h"
/* Shared Node entry reader selects the canonical target's format. CJS require
 * admits exact .cjs/.js requests; package search and interop remain separate. */
int qaplet_cjs_path(const char *,size_t);
JSValue qaplet_cjs_entry(qaplet_runtime *,const char *,size_t);
JSValue qaplet_cjs_create_require(JSContext *,JSValueConst,int,JSValueConst *);
void qaplet_cjs_release(qaplet_runtime *);
void qaplet_cjs_dispose(qaplet_runtime *);
#endif
