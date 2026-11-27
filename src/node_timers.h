/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_TIMERS_H
#define QAPLET_NODE_TIMERS_H
#include "runtime_internal.h"
qaplet_code qaplet_node_timers_init(qaplet_runtime *);
void qaplet_node_timers_shutdown(qaplet_runtime *);
void qaplet_node_timers_release(qaplet_runtime *);
JSValue qaplet_node_timers_value(qaplet_runtime *,const char *);
JSModuleDef *qaplet_node_timers_load(qaplet_runtime *,const char *);
/* Owner-only facade adapter; underlying slots retain their existing C ABI. */
void qaplet_timer_bind(qaplet_runtime *,const qaplet_timer *,JSValueConst);
qaplet_code qaplet_timer_refresh(qaplet_runtime *,const qaplet_timer *,uint64_t);
#endif
