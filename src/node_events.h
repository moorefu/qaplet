/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_EVENTS_H
#define QAPLET_NODE_EVENTS_H
#include "runtime_internal.h"
/* Eager owner-only initialization before any user JS; value returns an owned duplicate. */
qaplet_code qaplet_node_events_init(qaplet_runtime *);
JSValue qaplet_node_events_value(qaplet_runtime *);
void qaplet_node_events_release(qaplet_runtime *);
JSModuleDef *qaplet_node_events_load(qaplet_runtime *);
void qaplet_node_events_shutdown(qaplet_runtime *);
#endif
