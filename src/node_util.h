/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_UTIL_H
#define QAPLET_NODE_UTIL_H
#include "runtime_internal.h"

qaplet_code qaplet_node_util_init(qaplet_runtime *);
void qaplet_node_util_release(qaplet_runtime *);
JSValue qaplet_node_util_value(qaplet_runtime *);
JSModuleDef *qaplet_node_util_load(qaplet_runtime *);

#endif
