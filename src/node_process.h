/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_PROCESS_H
#define QAPLET_NODE_PROCESS_H
#include "runtime_internal.h"
qaplet_code qaplet_node_process_init(qaplet_runtime *);
void qaplet_node_process_release(qaplet_runtime *);
JSValue qaplet_node_process_value(qaplet_runtime *);
JSValue qaplet_node_os_value(qaplet_runtime *);
JSModuleDef *qaplet_node_process_load(qaplet_runtime *,const char *);
#endif
