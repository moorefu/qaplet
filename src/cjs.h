/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CJS_H
#define QAPLET_CJS_H
#include "runtime_internal.h"
/* Only explicit .cjs roots and exact relative .cjs files are admitted here.
 * Format/package resolution extends this owner in later tickets. */
int qaplet_cjs_path(const char *,size_t);
JSValue qaplet_cjs_entry(qaplet_runtime *,const char *,size_t);
void qaplet_cjs_release(qaplet_runtime *);
void qaplet_cjs_dispose(qaplet_runtime *);
#endif
