/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NETWORK_H
#define QAPLET_NETWORK_H
#include "runtime_internal.h"

qaplet_code network_init(qaplet_runtime *);
void network_release(qaplet_runtime *);
int network_builtin(const char *);
JSValue network_value(qaplet_runtime *, const char *);
JSModuleDef *network_load(qaplet_runtime *, const char *);
#endif
