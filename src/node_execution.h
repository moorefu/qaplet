/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_EXECUTION_H
#define QAPLET_NODE_EXECUTION_H
#include "qaplet.h"
#include "quickjs.h"
typedef struct {
  uint64_t created_ns;
  uint64_t total_timeout_ms;
  uint64_t application_started_ns;
} qaplet_node_execution_state;
qaplet_code qaplet_node_execution_init(qaplet_runtime *);
void qaplet_node_execution_dispose(qaplet_runtime *);
JSValue qaplet_node_performance_value(qaplet_runtime *);
JSModuleDef *qaplet_node_performance_load(qaplet_runtime *,const char *);
#endif
