/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_STREAM_H
#define QAPLET_NODE_STREAM_H
#include "runtime_internal.h"
qaplet_code qaplet_node_stream_init(qaplet_runtime *);
void qaplet_node_stream_release(qaplet_runtime *);
JSValue qaplet_node_stream_value(qaplet_runtime *);
JSModuleDef *qaplet_node_stream_load(qaplet_runtime *);
JSValue qaplet_node_tty_value(qaplet_runtime *);
JSModuleDef *qaplet_node_tty_load(qaplet_runtime *);
#endif
