/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_READLINE_H
#define QAPLET_NODE_READLINE_H
#include "runtime_internal.h"
qaplet_code qaplet_node_readline_init(qaplet_runtime *);
void qaplet_node_readline_release(qaplet_runtime *);
JSValue qaplet_node_readline_value(qaplet_runtime *, const char *);
JSModuleDef *qaplet_node_readline_load(qaplet_runtime *, const char *);
#endif
