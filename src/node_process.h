/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_PROCESS_H
#define QAPLET_NODE_PROCESS_H
#include "runtime_internal.h"
/* Owner-only current native context. One accounted allocation owns all copied
 * strings. A caller accepting an operation keeps this snapshot until retirement.
 * Public env replacement is deliberately separate from native environment state. */
typedef struct qaplet_process_context {
  size_t allocation_bytes,env_count;
  char *cwd,*drive_cwd[26];
  qaplet_string *env;
} qaplet_process_context;
qaplet_code qaplet_node_process_capture(qaplet_runtime *,qaplet_process_context **);
void qaplet_node_process_capture_release(qaplet_runtime *,qaplet_process_context *);
/* Instance-relative join without resolving symlinks or changing the Host cwd.
 * Output points into caller-owned fixed scratch. */
int qaplet_node_process_join(const qaplet_process_context *,const char *,const char *,char *,size_t);
/* Semantic owner access; may call an application getter. Never use for diagnostics
 * or while holding the Runtime mutex. Returned value is an owned duplicate. */
JSValue qaplet_node_process_public_environment(qaplet_runtime *);
/* Owner-only lazy lexical query: -1=current cwd, 0..25=drive cwd. Copies only
 * the selected current string into the engine; never calls application code. */
JSValue qaplet_node_process_path_value(qaplet_runtime *,int);
qaplet_code qaplet_node_process_init(qaplet_runtime *);
void qaplet_node_process_release(qaplet_runtime *);
JSValue qaplet_node_process_exit_hook(qaplet_runtime *, qaplet_application_reason);
JSValue qaplet_node_process_signal(qaplet_runtime *, const char *, int);
/* Returns undefined for a handled exception, integer for an application
 * failure, or the listener's own pending exception. */
JSValue qaplet_node_process_uncaught(qaplet_runtime *, JSValueConst, int from_promise);
JSValue qaplet_node_process_rejection(qaplet_runtime *,JSValueConst promise,JSValueConst reason,
                                      uint64_t sequence,int late);
JSValue qaplet_node_process_wrap_rejection(qaplet_runtime *,JSValueConst);
JSValue qaplet_node_process_value(qaplet_runtime *);
JSValue qaplet_node_os_value(qaplet_runtime *);
JSModuleDef *qaplet_node_process_load(qaplet_runtime *,const char *);
qaplet_code qaplet_node_process_view_init(qaplet_runtime *);
void qaplet_node_process_view_dispose(qaplet_runtime *);
JSValue qaplet_node_process_environment(qaplet_runtime *);
JSValue qaplet_node_process_directory(JSContext *,int);
JSValue qaplet_node_process_os_release(qaplet_runtime *);
JSValue qaplet_node_process_cwd(JSContext *,JSValueConst,int,JSValueConst *,int);
qaplet_code qaplet_node_process_display_path(qaplet_runtime *,const char *,char **);
qaplet_code qaplet_node_process_read(qaplet_runtime *,qaplet_m3_string_kind,size_t,qaplet_result *);
JSValue qaplet_node_process_executable_value(qaplet_runtime *);
#endif
