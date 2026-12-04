/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_BUFFER_H
#define QAPLET_NODE_BUFFER_H
#include "runtime_internal.h"
qaplet_code qaplet_engine_backing(qaplet_runtime *,void *,size_t,int);
qaplet_code qaplet_node_buffer_init(qaplet_runtime *);
void qaplet_node_buffer_dispose(qaplet_runtime *);
JSValue qaplet_node_buffer_exports(qaplet_runtime *);
JSModuleDef *qaplet_node_buffer_load(qaplet_runtime *,const char *);
#endif
