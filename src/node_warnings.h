/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_WARNINGS_H
#define QAPLET_NODE_WARNINGS_H
#include "runtime_internal.h"
/* Owner only; no user JS, property access or synchronous physical OS write.
 * Ordinary HostNotify hints may dispatch during IO admission; SDK reentry
 * from those hooks remains BUSY as for every existing IO operation.
 * Borrowed intrinsic warning is retained after successful queue admission.
 * Call before accepting the listener when a deterministic precheck may reject.
 * The caller supplies safe text, never a user-coercible error description. */
/* Owner-only behavior default. It never changes immutable listener hard caps. */
double qaplet_node_warning_default_get(qaplet_runtime *);
void qaplet_node_warning_default_set(qaplet_runtime *,double);
qaplet_code qaplet_node_warnings_init(qaplet_runtime *);
qaplet_code qaplet_node_warnings_deliver(qaplet_runtime *,unsigned *,uint64_t *io_budget);
int qaplet_node_warnings_ready(qaplet_runtime *);
qaplet_code qaplet_node_warning(qaplet_runtime *,JSValueConst,const char *,const char *);
/* Format diagnostics may synchronously call public warning listeners. Output
 * still uses the bounded owner pipeline; JS_EXCEPTION remains pending. */
qaplet_code qaplet_node_warning_sync(qaplet_runtime *,JSValueConst,const char *,const char *);
/* Called inside a deferred module-load job, after admission and before body
 * evaluation. Listener exceptions are uncaught application failures. */
qaplet_code qaplet_node_format_warning_deliver(qaplet_runtime *);
qaplet_code qaplet_node_warnings_checkpoint(qaplet_runtime *);
/* Exceptional owner boundary: finish only printers already called. No JS,
 * event delivery or new warning admission; physical ownership stays in IO. */
void qaplet_node_warnings_finish(qaplet_runtime *);
int qaplet_node_warnings_pending(qaplet_runtime *);
void qaplet_node_warnings_shutdown(qaplet_runtime *);
#endif
