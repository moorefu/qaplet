/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_CRYPTO_H
#define QAPLET_NODE_CRYPTO_H
#include "runtime_internal.h"
qaplet_code qaplet_node_crypto_init(qaplet_runtime *);
JSValue qaplet_node_crypto_value(qaplet_runtime *);
JSModuleDef *qaplet_node_crypto_load(qaplet_runtime *, const char *);
#endif
