/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_EVENTS_H
#define QAPLET_NODE_EVENTS_H
#include "runtime_internal.h"
JSModuleDef *qaplet_node_events_load(qaplet_runtime *);
void qaplet_node_events_shutdown(qaplet_runtime *);
#endif
