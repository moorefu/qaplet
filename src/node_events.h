/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_EVENTS_H
#define QAPLET_NODE_EVENTS_H
#include "runtime_internal.h"
/* Eager owner-only initialization before any user JS; value returns an owned duplicate. */
qaplet_code qaplet_node_events_init(qaplet_runtime *);
JSValue qaplet_node_events_value(qaplet_runtime *);
JSValue qaplet_node_events_admission(qaplet_runtime *);
void qaplet_node_events_release(qaplet_runtime *);
JSModuleDef *qaplet_node_events_load(qaplet_runtime *);
int qaplet_node_events_has_listener(qaplet_runtime *,JSValueConst,const char *,JSValueConst);
/* Owner-only probe of private emitter data. Safe at engine polling boundaries. */
int qaplet_node_signal_listening(qaplet_runtime *,qaplet_signal);
void qaplet_node_events_shutdown(qaplet_runtime *);
#endif
