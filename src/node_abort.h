/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_ABORT_H
#define QAPLET_NODE_ABORT_H
#include "runtime_internal.h"
qaplet_code qaplet_node_abort_init(qaplet_runtime *);
void qaplet_node_abort_shutdown(qaplet_runtime *);
void qaplet_node_abort_dispose(qaplet_runtime *);
void qaplet_node_abort_release(qaplet_runtime *);
#endif
